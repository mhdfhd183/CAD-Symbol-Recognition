import cv2
import numpy as np
import sys, os

def _find_contours(mask):
    # OpenCV versions return different tuples for findContours
    contours_info = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = contours_info[0] if len(contours_info) == 2 else contours_info[1]
    return contours

def auto_crop_adaptive(
    input_path,
    output_path,
    block_size=25,
    C=10,
    method='gaussian',       # 'gaussian' or 'mean'
    morph_kernel=5,
    padding=0,
    min_area_ratio=0.0005    # ignore tiny contours (relative to image area)
):
    if not os.path.exists(input_path):
        print("ERROR: input file not found:", input_path)
        return False

    img = cv2.imread(input_path, cv2.IMREAD_UNCHANGED)
    if img is None:
        print("ERROR: cannot read image:", input_path)
        return False

    # If image has alpha channel, drop it for processing (we'll keep full BGR for cropping)
    if img.ndim == 3 and img.shape[2] == 4:
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    else:
        img_bgr = img

    H, W = img_bgr.shape[:2]
    img_area = H * W

    # Gray + slight blur to reduce noise
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    # Ensure block_size is odd and >=3
    if block_size % 2 == 0:
        block_size += 1
    if block_size < 3:
        block_size = 3

    adap = cv2.ADAPTIVE_THRESH_GAUSSIAN_C if method == 'gaussian' else cv2.ADAPTIVE_THRESH_MEAN_C

    # Try both normal and inverted adaptive thresholds and pick the best mask
    masks = []
    for th_type in (cv2.THRESH_BINARY, cv2.THRESH_BINARY_INV):
        mask = cv2.adaptiveThreshold(
            blur, 255, adap, th_type, block_size, C
        )
        # Morphological closing to fill small holes; then remove small noise by opening
        if morph_kernel > 1:
            kernel = np.ones((morph_kernel, morph_kernel), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        masks.append(mask)

    # Evaluate masks: compute total area of contours above min_area
    best_mask = None
    best_area = 0
    min_area = max(1, int(min_area_ratio * img_area))

    for mask in masks:
        contours = _find_contours(mask)
        area_sum = 0
        for c in contours:
            a = cv2.contourArea(c)
            if a >= min_area:
                area_sum += a
        # prefer balanced masks (not the whole image) and with more detected content
        if area_sum > best_area and area_sum < 0.95 * img_area:
            best_area = area_sum
            best_mask = mask.copy()

    # If we didn't get a good adaptive result, fallback to Otsu
    if best_mask is None or best_area == 0:
        _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # try inverted Otsu also
        otsu_inv = cv2.bitwise_not(otsu)
        for mask in (otsu, otsu_inv):
            if morph_kernel > 1:
                kernel = np.ones((morph_kernel, morph_kernel), np.uint8)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            contours = _find_contours(mask)
            area_sum = sum(cv2.contourArea(c) for c in contours if cv2.contourArea(c) >= min_area)
            if area_sum > best_area and area_sum < 0.95 * img_area:
                best_area = area_sum
                best_mask = mask.copy()

    if best_mask is None or best_area == 0:
        # Give up: no reliable content detection -> save original
        print("WARNING: no content detected confidently. Saving original image.")
        cv2.imwrite(output_path, img_bgr)
        return True

    # Find contours on the chosen mask and compute combined bounding box
    contours = _find_contours(best_mask)
    valid_contours = [c for c in contours if cv2.contourArea(c) >= min_area]
    if not valid_contours:
        print("WARNING: no valid contours after filtering. Saving original.")
        cv2.imwrite(output_path, img_bgr)
        return True

    # Stack points from all contours to compute global bounding rect
    all_pts = np.vstack(valid_contours)
    x, y, w, h = cv2.boundingRect(all_pts)

    # Apply padding (in pixels); clip to image boundaries
    pad = int(padding)
    x1 = max(0, x - pad)
    y1 = max(0, y - pad)
    x2 = min(W, x + w + pad)
    y2 = min(H, y + h + pad)

    cropped = img_bgr[y1:y2, x1:x2]

    # Save final cropped image
    cv2.imwrite(output_path, cropped)
    # print(f"Cropped saved -> {output_path}  (x={x1}, y={y1}, w={x2-x1}, h={y2-y1})")
    return True


# if __name__ == "__main__":
#     ok = auto_crop_adaptive(
#         input_path='symbol_1041.png',
#         output_path='cropped1041.png',
#         block_size=25,
#         C=10,
#         method='gaussian',
#         morph_kernel=5,
#         padding=0,
#         min_area_ratio=0.0005
#     )
#     if not ok:
#         sys.exit(1)

