"""
CAD Symbol Extractor - Production Version (Improved)
====================================================
A CPU-optimized Python script to clean CAD drawings by removing ceiling grid patterns
while preserving walls, symbols, and text.
"""

import cv2
import numpy as np
import argparse
import os
import sys

# Maximum dimension for processing (larger images are downscaled for speed)
MAX_PROCESS_DIM = 2500

def preprocess_image(img_path):
    """Load and preprocess image."""
    img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Could not read image: {img_path}")

    original_size = (img.shape[1], img.shape[0])

    # Resize if too large for performance
    h, w = img.shape
    if max(h, w) > MAX_PROCESS_DIM:
        scale = MAX_PROCESS_DIM / max(h, w)
        img = cv2.resize(img, (int(w*scale), int(h*scale)), interpolation=cv2.INTER_AREA)
        scale_factor = scale
    else:
        scale_factor = 1.0

    return img, scale_factor, original_size


def get_peaks(array_1d, threshold):
    """Find local maxima in a 1D array above a certain threshold."""
    peaks =[]
    for i in range(1, len(array_1d) - 1):
        if array_1d[i] > threshold and array_1d[i] >= array_1d[i-1] and array_1d[i] >= array_1d[i+1]:
            peaks.append(i)
    return np.array(peaks)


def detect_regular_grid(binary_img):
    """
    Detect regular grid patterns using projection profile analysis.
    Expects foreground lines to be 255 and background to be 0.
    """
    h, w = binary_img.shape

    # Calculate projections (sum of white pixels)
    hor_proj = np.sum(binary_img == 255, axis=1).astype(float)
    ver_proj = np.sum(binary_img == 255, axis=0).astype(float)

    # Smooth projections to handle slight anti-aliasing
    hor_smooth = cv2.GaussianBlur(hor_proj.reshape(-1, 1), (1, 11), 0).flatten()
    ver_smooth = cv2.GaussianBlur(ver_proj.reshape(-1, 1), (11, 1), 0).flatten()

    # Dynamic thresholding based on the image's density
    hor_thresh = np.percentile(hor_smooth, 85)
    ver_thresh = np.percentile(ver_smooth, 85)

    # Find distinct rows/cols
    hor_peaks = get_peaks(hor_smooth, hor_thresh)
    ver_peaks = get_peaks(ver_smooth, ver_thresh)

    # Validate horizontal grid spacing
    grid_rows =[]
    if len(hor_peaks) > 10:
        spacings = np.diff(hor_peaks)
        if len(spacings) > 5:
            hist, bins = np.histogram(spacings, bins=min(30, max(1, len(spacings)//2)))
            idx = np.argmax(hist)
            spacing = int((bins[idx] + bins[idx+1]) / 2)
            if 10 < spacing < 150: # Standard grid limits
                grid_rows = hor_peaks.tolist()

    # Validate vertical grid spacing
    grid_cols =[]
    if len(ver_peaks) > 10:
        spacings = np.diff(ver_peaks)
        if len(spacings) > 5:
            hist, bins = np.histogram(spacings, bins=min(30, max(1, len(spacings)//2)))
            idx = np.argmax(hist)
            spacing = int((bins[idx] + bins[idx+1]) / 2)
            if 10 < spacing < 150:
                grid_cols = ver_peaks.tolist()

    return grid_rows, grid_cols


def create_grid_mask(h, w, grid_rows, grid_cols):
    """Create a slightly thickened mask to ensure aliased grid lines are covered."""
    mask = np.zeros((h, w), dtype=np.uint8)
    for row in grid_rows:
        mask[max(0, row-1):min(h, row+2), :] = 255
    for col in grid_cols:
        mask[:, max(0, col-1):min(w, col+2)] = 255
    return mask


def remove_grid_morphology(binary_img):
    """
    Use morphological operations to extract ONLY thin, long grid lines,
    protecting thicker structural walls and small symbols.
    """
    h, w = binary_img.shape

    # 1. Close gaps in dashed grid lines so they are treated as continuous
    dash_hor_k = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 1))
    connected_hor = cv2.morphologyEx(binary_img, cv2.MORPH_CLOSE, dash_hor_k)

    dash_ver_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 15))
    connected_ver = cv2.morphologyEx(binary_img, cv2.MORPH_CLOSE, dash_ver_k)

    # 2. Extract ALL long lines (this currently includes walls)
    hor_kw = max(40, w // 40)
    hor_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (hor_kw, 1))
    hor_lines = cv2.morphologyEx(connected_hor, cv2.MORPH_OPEN, hor_kernel)

    ver_kh = max(40, h // 40)
    ver_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, ver_kh))
    ver_lines = cv2.morphologyEx(connected_ver, cv2.MORPH_OPEN, ver_kernel)

    # 3. Separate Thick Lines (Walls) from Thin Lines (Grids)
    # Erode vertically to find lines thicker than 2 pixels (walls)
    thick_hor_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 3))
    thick_hor = cv2.morphologyEx(hor_lines, cv2.MORPH_OPEN, thick_hor_kernel)
    thin_hor = cv2.subtract(hor_lines, thick_hor) # Subract thick walls from lines to get grids

    thick_ver_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1))
    thick_ver = cv2.morphologyEx(ver_lines, cv2.MORPH_OPEN, thick_ver_kernel)
    thin_ver = cv2.subtract(ver_lines, thick_ver)

    # Combine horizontal and vertical thin lines
    grid_pattern = cv2.add(thin_hor, thin_ver)

    # Restrict mask to where actual pixels exist in original binary
    grid_pattern = cv2.bitwise_and(grid_pattern, binary_img)

    return grid_pattern


def remove_small_artifacts(img, min_area=10):
    """Remove tiny specks/noise (Background MUST be 0, Lines MUST be 255)."""
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(img, connectivity=8)
    cleaned = np.zeros_like(img)

    # Start at 1 to skip the background (label 0)
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            cleaned[labels == i] = 255

    return cleaned


def process_cad_drawing(input_path, output_path, verbose=True):
    if verbose:
        print(f"Processing: {input_path}")
        print("=" * 50)

    # Step 1: Load image
    img_orig, scale, orig_size = preprocess_image(input_path)
    h, w = img_orig.shape

    if verbose:
        print(f"Step 1: Loaded size {orig_size[0]}x{orig_size[1]} -> Scaled to {w}x{h}")

    # Step 2: Determine Polarity and Binarize
    # IMPORTANT: Ensure Foreground (Lines) = 255, Background = 0
    dark_pixels = np.sum(img_orig < 127)
    is_dark = dark_pixels > (h * w * 0.5)

    if is_dark:
        # Original has dark background/white lines (Dark mode CAD)
        _, binary = cv2.threshold(img_orig, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        # Original has white background/black lines (Light mode CAD)
        _, binary = cv2.threshold(img_orig, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    if verbose:
        print("Step 2: Binarized successfully (standardized polarity)")

    # Step 3: Detect and remove grid
    if verbose:
        print("Step 3: Finding and masking grids...")

    grid_rows, grid_cols = detect_regular_grid(binary)
    proj_mask = create_grid_mask(h, w, grid_rows, grid_cols)
    morph_mask = remove_grid_morphology(binary)

    # Merge both detection strategies
    grid_mask = cv2.add(proj_mask, morph_mask)

    # Dilate grid mask slightly to catch aliased edges
    if grid_mask.any():
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        grid_mask = cv2.dilate(grid_mask, kernel, iterations=1)

    # Erase the grid from the standardized image
    no_grid = cv2.subtract(binary, grid_mask)
    grid_px = np.sum(grid_mask > 0)

    # Step 4: Clean small artifacts
    if verbose:
        print("Step 4: Cleaning tiny noise artifacts...")
    cleaned = remove_small_artifacts(no_grid, min_area=10)

    # Step 5: Restore Original Background Polarity
    if not is_dark:
        # Re-invert to Black lines on White background if that was the original state
        final = cv2.bitwise_not(cleaned)
    else:
        # Keep White lines on Black background
        final = cleaned

    # Step 6: Resize back to original dimensions
    if scale != 1.0:
        final = cv2.resize(final, orig_size, interpolation=cv2.INTER_NEAREST)

    # Step 7: Save
    cv2.imwrite(output_path, final)

    if verbose:
        print(f"Success! Grid pixels removed: {grid_px:,}")
        print(f"Saved to: {output_path}\n")

    return {'input': input_path, 'output': output_path, 'grid_pixels': int(grid_px)}


if __name__ == "__main__":
    # Directly set input and output paths
    input_path = "./output/floorplan_transparent.png"
    output_path = "./output/cleaned.png"
    verbose = True  # Set False if you want quiet mode

    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if not os.path.exists(input_path):
        print(f"Error: Could not find file '{input_path}'. Please check the path.")
        sys.exit(1)

    try:
        process_cad_drawing(input_path, output_path, verbose=verbose)
    except Exception as e:
        print(f"Error during processing: {e}")
        sys.exit(1)