# import cv2
# import numpy as np
# from scipy.signal import find_peaks
#
# def auto_histogram_threshold(gray):
#     hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten()
#     inv_hist = np.max(hist) - hist
#     peaks, _ = find_peaks(inv_hist, distance=20)
#     if len(peaks) == 0:
#         return 127
#     best = peaks[np.argmin(hist[peaks])]
#     return int(best)
#
#
# def rembg(input_path, output_path):
#     img = cv2.imread(input_path)
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 1. auto threshold
#     th = auto_histogram_threshold(gray)
#     print("Auto threshold =", th)
#     print(input_path)
#
#     # 2. binary mask of lines/symbols
#     _, mask = cv2.threshold(gray, th, 255, cv2.THRESH_BINARY_INV)
#
#     # 3. Create color output (white background)
#     h, w, c = img.shape
#     output = np.full((h, w, 3), 255, dtype=np.uint8)   # pure white
#
#     # 4. copy original colored pixels where mask is white
#     output[mask == 255] = img[mask == 255]
#
#     # 5. save result (normal color image)
#     cv2.imwrite(output_path, output)
#     # print("Saved color-clean result.")
#
#
# def get_difference_percentage(path1, path2):
#     """
#     Compares two images and returns the percentage of pixels that changed significantly.
#     Ignores minor compression noise.
#     """
#     try:
#         # Load images including Alpha channel
#         img1 = cv2.imread(path1, cv2.IMREAD_UNCHANGED)
#         img2 = cv2.imread(path2, cv2.IMREAD_UNCHANGED)
#
#         if img1 is None or img2 is None:
#             return 0.0
#
#         # 1. Normalize both to RGBA (4 channels) to ensure fair comparison
#         if img1.ndim == 3 and img1.shape[2] == 3:
#             img1 = cv2.cvtColor(img1, cv2.COLOR_BGR2BGRA)
#         if img2.ndim == 3 and img2.shape[2] == 3:
#             img2 = cv2.cvtColor(img2, cv2.COLOR_BGR2BGRA)
#
#         # 2. Resize img2 to match img1 if dimensions differ
#         if img1.shape != img2.shape:
#             img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))
#
#         # 3. Calculate absolute difference
#         diff = cv2.absdiff(img1, img2)
#
#         # 4. Filter Noise:
#         # We look at the max difference across channels for each pixel.
#         # If a pixel changed by less than 15 (out of 255), we ignore it.
#         diff_map = np.max(diff, axis=2)
#         _, thresholded = cv2.threshold(diff_map, 15, 255, cv2.THRESH_BINARY)
#
#         # 5. Calculate Percentage
#         changed_pixels = np.count_nonzero(thresholded)
#         total_pixels = thresholded.size
#
#         percent = (changed_pixels / total_pixels) * 100
#         print(f"📊 Image Change Detected: {percent:.2f}%")
#         return percent
#
#     except Exception as e:
#         print(f"Error calculating difference: {e}")
#         return 0.0


# rembg('./page1.png', './output1.png')



# import cv2
# import numpy as np
#
#
# def clean_complex_cad(image_path, output_path):
#     # 1. Read Image
#     img = cv2.imread(image_path)
#     if img is None:
#         print(f"Error: Could not load {image_path}")
#         return
#
#     # 2. Convert to Grayscale
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 3. STRICT COLOR THRESHOLD (Crucial for this drawing)
#     # The grid lines are light gray, the symbols are black.
#     # We only keep pixels darker than 60 (0 is black, 255 is white).
#     # Adjust '60' if symbols are being lost (raise it) or walls remain (lower it).
#     _, binary = cv2.threshold(gray, 60, 255, cv2.THRESH_BINARY_INV)
#
#     # 4. REMOVE LONG LINES using HOUGH TRANSFORM
#     # Instead of blurring the image, we mathematically detect straight lines.
#
#     # Create a copy to draw the lines we want to remove
#     lines_mask = np.zeros_like(binary)
#
#     # Detect lines
#     # minLineLength=100: This is the SECRET SAUCE.
#     # It says: "Only remove a line if it is longer than 100 pixels."
#     # The boxes around your 'A' and 'B' symbols are likely small (<50px), so they are safe.
#     lines = cv2.HoughLinesP(binary,
#                             rho=1,
#                             theta=np.pi / 180,
#                             threshold=80,
#                             minLineLength=100,
#                             maxLineGap=10)
#
#     # Draw the detected long lines onto the mask
#     if lines is not None:
#         for line in lines:
#             x1, y1, x2, y2 = line[0]
#             # Draw a thick line to cover the wall
#             cv2.line(lines_mask, (x1, y1), (x2, y2), (255), 3)
#
#     # 5. SUBTRACT LONG LINES
#     # Remove the lines mask from the original binary image
#     clean_binary = cv2.subtract(binary, lines_mask)
#
#     # 6. REPAIR SYMBOLS (Morphological Closing)
#     # Sometimes removing lines leaves tiny gaps in the text. This fixes that.
#     kernel = np.ones((2, 2), np.uint8)
#     clean_binary = cv2.morphologyEx(clean_binary, cv2.MORPH_CLOSE, kernel)
#
#     # 7. INVERT & SAVE
#     # Make background white, text black
#     final_result = cv2.bitwise_not(clean_binary)
#
#     cv2.imwrite(output_path, final_result)
#     print(f"Saved cleaned image to: {output_path}")
#
#
# # --- RUN IT ---
# clean_complex_cad("./output/floorplan_transparent.png", "./output/cleaned_match.png")














# import cv2
# import numpy as np
#
#
# def clean_cad_drawing(image_path, output_path, line_min_length=35):
#     """
#     Universal background remover for CAD drawings.
#
#     Args:
#         image_path: Path to input image.
#         output_path: Path to save result.
#         line_min_length: The minimum length (in pixels) for an object to be
#                          considered a "wall" or "grid" line.
#                          (35-40 is usually the sweet spot).
#     """
#
#     # 1. READ IMAGE
#     # ---------------------------------------------------------
#     img = cv2.imread(image_path)
#     if img is None:
#         print(f"Error: Could not load image {image_path}")
#         return
#
#     # Convert to Grayscale
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 2. INTENSITY FILTER (Removes Light Gray Walls)
#     # ---------------------------------------------------------
#     # Any pixel lighter than 80 (out of 255) is considered background.
#     # This immediately fixes images where walls are gray and symbols are black.
#     # We invert it: Black items become White (255), Background becomes Black (0).
#     _, binary = cv2.threshold(gray, 80, 255, cv2.THRESH_BINARY_INV)
#
#     # 3. MORPHOLOGY FILTER (Removes Black Walls/Grids)
#     # ---------------------------------------------------------
#     # This handles images where walls are the same color as symbols.
#     # We look for structures that look like long lines.
#
#     # A. Detect Horizontal Lines
#     # Kernel shape: [1, 1, 1, ... 1] (Long and thin)
#     horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (line_min_length, 1))
#     detected_horiz = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horiz_kernel)
#
#     # B. Detect Vertical Lines
#     # Kernel shape: Vertical line
#     vert_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, line_min_length))
#     detected_vert = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vert_kernel)
#
#     # C. Combine the detected walls
#     walls = cv2.bitwise_or(detected_horiz, detected_vert)
#
#     # D. Dilate walls slightly
#     # (Makes the walls thicker ensures clean removal if they are slightly jagged)
#     walls = cv2.dilate(walls, np.ones((3, 3), np.uint8), iterations=1)
#
#     # 4. SUBTRACTION
#     # ---------------------------------------------------------
#     # Take the Binary image (Symbols + Walls) and subtract the Walls.
#     # Result = Symbols Only
#     symbols_only = cv2.subtract(binary, walls)
#
#     # 5. NOISE CLEANUP (Optional)
#     # ---------------------------------------------------------
#     # Remove tiny specs (dust) smaller than 2x2 pixels
#     # clean_kernel = np.ones((2,2), np.uint8)
#     # symbols_only = cv2.morphologyEx(symbols_only, cv2.MORPH_OPEN, clean_kernel)
#
#     # 6. INVERT & SAVE
#     # ---------------------------------------------------------
#     # Convert back to Black symbols on White background
#     final_result = cv2.bitwise_not(symbols_only)
#
#     cv2.imwrite(output_path, final_result)
#     print(f"Processed: {image_path} -> Saved to: {output_path}")
#
#
# # --- BATCH PROCESSING (Run on all images) ---
# if __name__ == "__main__":
#     clean_cad_drawing('./output/page_20.png', './output/cleaned20.png', line_min_length=500)








# import cv2
# import numpy as np
# import os
#
#
# def preprocess_image(img):
#     """Convert to binary robustly (works for black/white backgrounds)."""
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     # Adaptive threshold (universal)
#     thresh = cv2.adaptiveThreshold(
#         gray,
#         255,
#         cv2.ADAPTIVE_THRESH_MEAN_C,
#         cv2.THRESH_BINARY_INV,
#         35,
#         5
#     )
#     return thresh
#
#
# def remove_long_lines(binary, min_length_ratio=0.08):
#     """
#     Remove long horizontal and vertical lines (grids + walls)
#     min_length_ratio: percentage of image dimension
#     """
#     h, w = binary.shape
#     min_h_length = int(w * min_length_ratio)
#     min_v_length = int(h * min_length_ratio)
#     # Horizontal line detection
#     horizontal_kernel = cv2.getStructuringElement(
#         cv2.MORPH_RECT, (min_h_length, 1)
#     )
#     detect_horizontal = cv2.morphologyEx(
#         binary, cv2.MORPH_OPEN, horizontal_kernel
#     )
#     # Vertical line detection
#     vertical_kernel = cv2.getStructuringElement(
#         cv2.MORPH_RECT, (1, min_v_length)
#     )
#     detect_vertical = cv2.morphologyEx(
#         binary, cv2.MORPH_OPEN, vertical_kernel
#     )
#     # Combine detected lines
#     lines = cv2.bitwise_or(detect_horizontal, detect_vertical)
#     # Remove from original
#     cleaned = cv2.subtract(binary, lines)
#
#     return cleaned
#
#
# def remove_large_components(binary, min_area_ratio=0.001):
#     """
#     Remove large connected components (thick walls blocks)
#     """
#     h, w = binary.shape
#     min_area = h * w * min_area_ratio
#     num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
#         binary, connectivity=8
#     )
#     output = np.zeros_like(binary)
#     for i in range(1, num_labels):
#         area = stats[i, cv2.CC_STAT_AREA]
#         if area < min_area:
#             output[labels == i] = 255
#
#     return output
#
#
# def postprocess_to_white_background(binary):
#     """Convert back to white background image"""
#     inverted = cv2.bitwise_not(binary)
#     return inverted
#
#
# def process_image(input_path, output_path):
#     img = cv2.imread(input_path)
#     binary = preprocess_image(img)
#     no_lines = remove_long_lines(binary)
#     no_large = remove_large_components(no_lines)
#     final = postprocess_to_white_background(no_large)
#     cv2.imwrite(output_path, final)
#
#
#
# inp = "./output/page_1.png"
# out = "./output/cleaned_drawing1.png"
#
# process_image(inp, out)
#
# print("Processing complete.")


# import cv2
# import numpy as np
# # import matplotlib.pyplot as plt
#
#
# def clean_architectural_drawing(image_path):
#     """
#     A multi-stage pipeline to remove grids and walls from CAD drawings
#     while preserving text, symbols, and annotations.
#     """
#     print("Loading image...")
#     # Load original image and convert to grayscale
#     img = cv2.imread(image_path)
#     if img is None:
#         raise ValueError("Image not found. Please check the file path.")
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     rows, cols = gray.shape
#
#     # =========================================================================
#     # STAGE 1: Frequency-Domain Analysis for Grid Pattern Detection (FFT)
#     # =========================================================================
#     print("Stage 1: Removing grid using Fast Fourier Transform (FFT)...")
#     # Convert to float32 and perform 2D FFT
#     dft = cv2.dft(np.float32(gray), flags=cv2.DFT_COMPLEX_OUTPUT)
#     dft_shift = np.fft.fftshift(dft)
#
#     # Create a mask to filter out high-frequency horizontal and vertical streaks (the grid)
#     # The center represents low frequencies (overall image structure) which we must preserve
#     crow, ccol = rows // 2, cols // 2
#     fft_mask = np.ones((rows, cols, 2), np.uint8)
#
#     streak_thickness = 8  # Thickness of the frequency streak to remove
#     center_radius = 50  # Radius of low-frequency data to protect
#
#     # Mask out the vertical and horizontal axes in the frequency domain
#     fft_mask[crow - streak_thickness: crow + streak_thickness, :] = 0
#     fft_mask[:, ccol - streak_thickness: ccol + streak_thickness] = 0
#
#     # Unmask the center to preserve non-periodic structural integrity
#     fft_mask[crow - center_radius: crow + center_radius,
#     ccol - center_radius: ccol + center_radius] = 1
#
#     # Apply the mask and inverse FFT to get the spatial domain image back
#     fshift = dft_shift * fft_mask
#     f_ishift = np.fft.ifftshift(fshift)
#     img_back = cv2.idft(f_ishift)
#     img_back = cv2.magnitude(img_back[:, :, 0], img_back[:, :, 1])
#
#     # Normalize back to an 8-bit image
#     cv2.normalize(img_back, img_back, 0, 255, cv2.NORM_MINMAX)
#     no_grid_img = np.uint8(img_back)
#
#     # =========================================================================
#     # STAGE 2: Foundational Preprocessing and Binarization
#     # =========================================================================
#     print("Stage 2: Adaptive Binarization and Morphological Noise Removal...")
#     # Use Adaptive Thresholding to handle uneven lighting/contrast as recommended
#     thresh = cv2.adaptiveThreshold(no_grid_img, 255,
#                                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 15, 5)
#
#     # Morphological Opening (Erosion followed by Dilation) to remove small artifacts/noise
#     kernel_noise = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
#     opened_mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_noise)
#
#     # =========================================================================
#     # STAGE 3: Algorithmic Identification of Wall Structures
#     # =========================================================================
#     print("Stage 3: Detecting walls using Hough Transform...")
#     # Create an edge map using Canny Edge Detector
#     edges = cv2.Canny(opened_mask, 50, 150, apertureSize=3)
#
#     # Probabilistic Hough Transform to find long, continuous straight lines (walls)
#     # minLineLength filters out short lines (like furniture or text strokes)
#     lines = cv2.HoughLinesP(edges, 1, np.pi / 180,
#                             threshold=100,
#                             minLineLength=120,
#                             maxLineGap=20)
#
#     wall_mask = np.zeros_like(gray)
#     if lines is not None:
#         for line in lines:
#             x1, y1, x2, y2 = line[0]
#             # Draw detected lines onto a blank mask (thickness = 4 to cover wall widths)
#             cv2.line(wall_mask, (x1, y1), (x2, y2), 255, 4)
#
#     # Dilate the wall mask slightly to ensure thick CAD walls are completely enveloped
#     kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
#     wall_mask = cv2.dilate(wall_mask, kernel_dilate, iterations=1)
#
#     # =========================================================================
#     # STAGE 4: Content Preservation and Image Restoration Strategies
#     # =========================================================================
#     print("Stage 4: Restoring image using Navier-Stokes Inpainting...")
#     # Convert our grid-removed image to BGR so we can output standard formatted results
#     no_grid_bgr = cv2.cvtColor(no_grid_img, cv2.COLOR_GRAY2BGR)
#
#     # Apply Navier-Stokes based inpainting using the wall mask to seamlessly remove walls
#     # while preserving the structural continuity of text and symbols left behind
#     restored_img = cv2.inpaint(no_grid_bgr, wall_mask, inpaintRadius=1, flags=cv2.INPAINT_NS)
#
#     # =========================================================================
#     # Visualization Framework
#     # =========================================================================
#     print("Process complete. Rendering results...")
#     # plt.figure(figsize=(20, 12))
#     #
#     # plt.subplot(2, 2, 1)
#     # plt.title('1. Original CAD Floor Plan')
#     # plt.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
#     # plt.axis('off')
#     #
#     # plt.subplot(2, 2, 2)
#     # plt.title('2. Grid Removed (FFT Filtering)')
#     # plt.imshow(no_grid_img, cmap='gray')
#     # plt.axis('off')
#     #
#     # plt.subplot(2, 2, 3)
#     # plt.title('3. Detected Wall Structures (Hough + Morphology)')
#     # plt.imshow(wall_mask, cmap='gray')
#     # plt.axis('off')
#     #
#     # plt.subplot(2, 2, 4)
#     # plt.title('4. Final Restored Image (Inpainted)')
#     # plt.imshow(cv2.cvtColor(restored_img, cv2.COLOR_BGR2RGB))
#     # plt.axis('off')
#     #
#     # plt.tight_layout()
#     # plt.show()
#
#     # Save output (Optional)
#     cv2.imwrite('./output/cleaned_drawing_output.png', restored_img)
#
#
# if __name__ == "__main__":
#     # Replace 'cad_drawing.jpg' with the path to your provided image file
#     clean_architectural_drawing('./output/floorplan_transparent.png')




# from scipy.signal import find_peaks
# import cv2
# import numpy as np
#
# def get_auto_threshold(gray):
#     """
#     Automatically find a good threshold for line drawings
#     using histogram valley detection.
#     """
#     hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten()
#
#     # invert histogram to find valleys
#     inv_hist = np.max(hist) - hist
#
#     peaks, _ = find_peaks(inv_hist, distance=20)
#
#     if len(peaks) == 0:
#         return 127
#
#     best = peaks[np.argmin(hist[peaks])]
#     return int(best)
#
#
#
#
# import cv2
# import numpy as np
#
#
# def clean_architectural_drawing(image_path):
#     """
#     A multi-stage pipeline to remove grids and walls from CAD drawings
#     while preserving text, symbols, and annotations.
#     """
#     print("Loading image...")
#     # Load original image and convert to grayscale
#     img = cv2.imread(image_path)
#     if img is None:
#         raise ValueError("Image not found. Please check the file path.")
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
#     gray = clahe.apply(gray)
#     rows, cols = gray.shape
#
#     # =========================================================================
#     # STAGE 1: Frequency-Domain Analysis for Grid Pattern Detection (FFT)
#     # =========================================================================
#     print("Stage 1: Removing grid using morphology...")
#
#     # Threshold first
#     # thresh = cv2.adaptiveThreshold(gray, 255,
#     #                                cv2.ADAPTIVE_THRESH_MEAN_C,
#     #                                cv2.THRESH_BINARY_INV, 15, 5)
#
#
#     # get automatic threshold
#     th = get_auto_threshold(gray)
#     print("Auto threshold =", th)
#
#     # apply threshold
#     _, thresh = cv2.threshold(gray, th, 255, cv2.THRESH_BINARY_INV)
#
#
#     # Detect vertical grid lines
#
#     # Compute adaptive kernel sizes
#     vertical_size = rows // 50
#     horizontal_size = cols // 50
#
#     vertical_kernel = cv2.getStructuringElement(
#         cv2.MORPH_RECT, (1, vertical_size))
#
#     horizontal_kernel = cv2.getStructuringElement(
#         cv2.MORPH_RECT, (horizontal_size, 1))
#
#     # vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 60))
#     vertical_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel)
#
#     # Detect horizontal grid lines
#     # horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1))
#     horizontal_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel)
#
#     grid_mask = cv2.bitwise_or(vertical_lines, horizontal_lines)
#
#     # grid_mask = cv2.erode(grid_mask, np.ones((2, 2), np.uint8), iterations=1)
#
#     # grid_mask = cv2.dilate(grid_mask, np.ones((3, 3), np.uint8), iterations=3)
#
#     dist = cv2.distanceTransform(255 - grid_mask, cv2.DIST_L2, 5)
#     thin_grid = dist < 2
#     grid_mask = grid_mask * thin_grid.astype(np.uint8)
#
#     # Remove grid
#     no_grid_img = gray.copy()
#     no_grid_img[grid_mask > 0] = 255
#
#     # =========================================================================
#     # STAGE 2: Foundational Preprocessing and Binarization
#     # =========================================================================
#     print("Stage 2: Adaptive Binarization and Morphological Noise Removal...")
#     # Use Adaptive Thresholding to handle uneven lighting/contrast as recommended
#     thresh = cv2.adaptiveThreshold(no_grid_img, 255,
#                                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 15, 5)
#
#     # Morphological Opening (Erosion followed by Dilation) to remove small artifacts/noise
#     kernel_noise = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
#     opened_mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_noise)
#
#     # =========================================================================
#     # STAGE 3: Algorithmic Identification of Wall Structures
#     # =========================================================================
#     print("Stage 3: Detecting walls using Hough Transform...")
#     # Create an edge map using Canny Edge Detector
#     edges = cv2.Canny(opened_mask, 50, 150, apertureSize=3)
#
#     # Probabilistic Hough Transform to find long, continuous straight lines (walls)
#     # minLineLength filters out short lines (like furniture or text strokes)
#     lines = cv2.HoughLinesP(edges, 1, np.pi / 180,
#                             threshold=100,
#                             minLineLength=120,
#                             maxLineGap=20)
#
#     wall_mask = np.zeros_like(gray)
#     if lines is not None:
#         for line in lines:
#             x1, y1, x2, y2 = line[0]
#             # Draw detected lines onto a blank mask (thickness = 4 to cover wall widths)
#             cv2.line(wall_mask, (x1, y1), (x2, y2), 255, 4)
#
#     # Dilate the wall mask slightly to ensure thick CAD walls are completely enveloped
#     kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
#     wall_mask = cv2.dilate(wall_mask, kernel_dilate, iterations=1)
#
#     # =========================================================================
#     # STAGE 4: Content Preservation and Image Restoration Strategies
#     # =========================================================================
#     print("Stage 4: Restoring image using Direct White Fill...")
#
#     # Convert our grid-removed image to BGR so we can output standard formatted results
#     no_grid_bgr = cv2.cvtColor(no_grid_img, cv2.COLOR_GRAY2BGR)
#
#     # Create a copy to modify
#     restored_img = no_grid_bgr.copy()
#
#     # REPLACED INPAINT WITH PURE WHITE FILL:
#     # Instead of mathematically guessing gradients (which blurs sharp edges),
#     # we simply set the pixels where walls were detected to pure white.
#     # This assumes the drawing background is white.
#     restored_img[wall_mask == 255] = (255, 255, 255)
#
#     # =========================================================================
#     # Visualization Framework
#     # =========================================================================
#     print("Process complete. Rendering results...")
#
#     # Save output
#     cv2.imwrite('./output/cleaned_drawing_output.png', restored_img)


# if __name__ == "__main__":
#     clean_architectural_drawing('./output/floorplan_transparent.png')





# use this script:
# import cv2
# import numpy as np
#
#
# def remove_grids_v4_fast_perfect(input_path, output_path, global_threshold=100):
#     img = cv2.imread(input_path)
#     if img is None: return False
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     mean_threshold = int(np.mean(gray))
#     mean_threshold *= 0.2
#     # 1. Protection Mask
#     _, binary = cv2.threshold(gray, mean_threshold, 255, cv2.THRESH_BINARY_INV)
#
#     # 2. Vectorized small component protection (Super Fast)
#     num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
#
#     is_small = (stats[:, cv2.CC_STAT_WIDTH] < 300) & (stats[:, cv2.CC_STAT_HEIGHT] < 300)
#     small_indices = np.where(is_small)[0]
#
#     mask_map = np.zeros(num_labels, dtype=np.uint8)
#     mask_map[small_indices] = 255
#     mask_map[0] = 0  # Ensure background is not protected
#     protection_mask = mask_map[labels]
#
#     # 3. Find and Protect Enclosed Tags
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
#     if hierarchy is not None:
#         hierarchy = hierarchy[0]
#         # Fast bounding box extraction for contours
#         for i, cnt in enumerate(contours):
#             if hierarchy[i][2] != -1:
#                 x, y, w, h = cv2.boundingRect(cnt)
#                 if w < 1000 and h < 1000:
#                     cv2.drawContours(protection_mask, [cnt], -1, 255, cv2.FILLED)
#
#     protection_mask = cv2.dilate(protection_mask, np.ones((11, 11), np.uint8))
#
#     # 4a. Detect Horizontal/Vertical Lines (Both grids AND walls)
#     kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (100, 5))
#     grids_h = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_h)
#
#     kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 100))
#     grids_v = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_v)
#
#     # 4b. Detect Diagonal Grid Lines (Vectorized Hough Transform - Super Fast)
#     unprotected_binary = cv2.bitwise_and(binary, cv2.bitwise_not(protection_mask))
#     lines = cv2.HoughLinesP(unprotected_binary, rho=1, theta=np.pi / 180, threshold=80, minLineLength=80, maxLineGap=10)
#     diagonal_mask = np.zeros_like(binary)
#
#     if lines is not None:
#         lines = lines.reshape(-1, 4)
#         x1, y1, x2, y2 = lines[:, 0], lines[:, 1], lines[:, 2], lines[:, 3]
#
#         # Calculate all angles at once using NumPy array math
#         angles = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180.0 / np.pi)
#
#         # Create a boolean mask of lines that are diagonal (NOT horizontal/vertical)
#         is_diagonal = ~((angles < 5) | (angles > 175) | ((angles > 85) & (angles < 95)))
#
#         for dx1, dy1, dx2, dy2 in lines[is_diagonal]:
#             cv2.line(diagonal_mask, (dx1, dy1), (dx2, dy2), 255, 2)
#
#     # Restrict diagonal mask to only cover actual ink (prevents thick erasures)
#     diagonal_mask = cv2.bitwise_and(diagonal_mask, binary)
#
#     # =========================================================================
#     # 5. THE FIX: Classify thick lines (>= 2 pixels) as Walls and protect them!
#     # Grid lines are 1px thick. Title blocks / Borders are 2px to 4px thick.
#     # =========================================================================
#     walls_h = cv2.morphologyEx(grids_h, cv2.MORPH_OPEN, np.ones((2, 1), np.uint8))
#     walls_v = cv2.morphologyEx(grids_v, cv2.MORPH_OPEN, np.ones((1, 2), np.uint8))
#
#     # Combine them into a master protection mask for walls
#     all_walls = cv2.bitwise_or(walls_h, walls_v)
#
#     # Isolate ONLY the 1-pixel thick grid lines to be removed
#     ref_grids_h = cv2.subtract(grids_h, walls_h)
#     ref_grids_v = cv2.subtract(grids_v, walls_v)
#
#     grids_to_remove = cv2.bitwise_or(ref_grids_h, ref_grids_v)
#     grids_to_remove = cv2.bitwise_or(grids_to_remove, diagonal_mask)
#
#     # 6. Apply Protection and Erase
#     grids_to_remove = cv2.bitwise_and(grids_to_remove, cv2.bitwise_not(protection_mask))
#     grids_to_remove = cv2.bitwise_and(grids_to_remove,
#                                       cv2.bitwise_not(all_walls))  # Strictly protect walls/borders from erasure
#
#     final_binary = cv2.subtract(binary, grids_to_remove)
#
#     # 7. Vectorized Noise Cleanup
#     num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(final_binary, connectivity=8)
#
#     cleanup_map = np.zeros(num_labels, dtype=np.uint8)
#     large_indices = np.where(stats[:, cv2.CC_STAT_AREA] >= 15)[0]
#
#     cleanup_map[large_indices] = 255
#     cleanup_map[0] = 0
#
#     final_binary = cleanup_map[labels]
#
#     result_gray = cv2.bitwise_not(final_binary)
#     cv2.imwrite(output_path, result_gray)
#     return True
#
#
#
#
# def rembg(input, output):
#     remove_grids_v4_fast_perfect(input, output)








# this works for most images:
import cv2
import numpy as np


def remove_grids_v4_fast_perfect(input_path, output_path, global_threshold=100):
    img = cv2.imread(input_path)
    if img is None: return False

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Use a slightly higher threshold multiplier (0.9) to ensure faint grids are caught
    mean_threshold = int(np.mean(gray)) * 0.9
    _, binary = cv2.threshold(gray, mean_threshold, 255, cv2.THRESH_BINARY_INV)

    h, w = binary.shape
    scale = max(h, w) / 3000

    # 1. Dynamically size small component protection
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)

    max_text_size = int(80 * scale)
    is_small = (stats[:, cv2.CC_STAT_WIDTH] < max_text_size) & (stats[:, cv2.CC_STAT_HEIGHT] < max_text_size)
    small_indices = np.where(is_small)[0]

    mask_map = np.zeros(num_labels, dtype=np.uint8)
    mask_map[small_indices] = 255
    mask_map[0] = 0
    protection_mask = mask_map[labels]

    # 2. Find and Protect Enclosed Tags & Large Blocks (like the schedule)
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is not None:
        hierarchy = hierarchy[0]
        for i, cnt in enumerate(contours):
            if hierarchy[i][2] != -1:
                cx, cy, cw, ch = cv2.boundingRect(cnt)
                if cw < 1000 and ch < 1000:
                    cv2.drawContours(protection_mask, [cnt], -1, 255, cv2.FILLED)

    protection_mask = cv2.dilate(protection_mask, np.ones((5, 5), np.uint8))

    # 3. Detect Grid lines
    kernel_len = int(50 * scale)

    kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_len, 1))
    grids_h = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_h)

    kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, kernel_len))
    grids_v = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_v)

    # Detect Diagonal lines (HoughLinesP)
    unprotected_binary = cv2.bitwise_and(binary, cv2.bitwise_not(protection_mask))
    lines = cv2.HoughLinesP(unprotected_binary, rho=1, theta=np.pi / 180, threshold=80, minLineLength=80, maxLineGap=10)
    diagonal_mask = np.zeros_like(binary)

    if lines is not None:
        lines = lines.reshape(-1, 4)
        x1, y1, x2, y2 = lines[:, 0], lines[:, 1], lines[:, 2], lines[:, 3]
        angles = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180.0 / np.pi)
        is_diagonal = ~((angles < 5) | (angles > 175) | ((angles > 85) & (angles < 95)))

        for dx1, dy1, dx2, dy2 in lines[is_diagonal]:
            cv2.line(diagonal_mask, (dx1, dy1), (dx2, dy2), 255, 2)

    diagonal_mask = cv2.bitwise_and(diagonal_mask, binary)

    # 4. Classify and protect thick walls
    wall_thickness = max(2, int(2 * scale))

    walls_h = cv2.morphologyEx(grids_h, cv2.MORPH_OPEN, np.ones((wall_thickness, 1), np.uint8))
    walls_v = cv2.morphologyEx(grids_v, cv2.MORPH_OPEN, np.ones((1, wall_thickness), np.uint8))

    all_walls = cv2.bitwise_or(walls_h, walls_v)

    # Isolate ONLY the thin grid lines to be removed
    ref_grids_h = cv2.subtract(grids_h, walls_h)
    ref_grids_v = cv2.subtract(grids_v, walls_v)

    grids_to_remove = cv2.bitwise_or(ref_grids_h, ref_grids_v)
    grids_to_remove = cv2.bitwise_or(grids_to_remove, diagonal_mask)

    # Apply Protections
    grids_to_remove = cv2.bitwise_and(grids_to_remove, cv2.bitwise_not(protection_mask))
    grids_to_remove = cv2.bitwise_and(grids_to_remove, cv2.bitwise_not(all_walls))

    # =========================================================
    # THE FIX IS HERE: Keep the Inpainted Grayscale Image!
    # =========================================================
    # Inpaint the grids directly on the original gray image
    inpainted_gray = cv2.inpaint(gray, grids_to_remove, 3, cv2.INPAINT_TELEA)

    # Threshold only temporarily to find the tiny noise specks
    _, cleanup_binary = cv2.threshold(inpainted_gray, mean_threshold, 255, cv2.THRESH_BINARY_INV)

    # Noise Cleanup mask generation
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(cleanup_binary, connectivity=8)

    # Find small noise specks (Area < 15 pixels)
    noise_indices = np.where(stats[:, cv2.CC_STAT_AREA] < 15)[0]

    noise_map = np.zeros(num_labels, dtype=np.uint8)
    noise_map[noise_indices] = 255  # Mark noise as white (255)
    noise_map[0] = 0  # Ensure background is safely ignored

    noise_mask = noise_map[labels]

    # Create final image by taking the INPAINTED GRAYSCALE and painting only the noise specks pure white
    final_result = inpainted_gray.copy()
    final_result[noise_mask == 255] = 255

    # Save the preserved grayscale image!
    cv2.imwrite(output_path, final_result)
    return True


def remove_gray_text(input_path, output_path, threshold_factor=0.2, min_area=15):
    """
    Applies aggressive mean-fraction thresholding and size filtering
    to remove gray text and background artifacts while keeping dark black text.

    Parameters:
    - threshold_factor (float): Multiplier for the mean grayscale intensity (e.g., 0.2).
                                Lowering this makes the filter stricter, leaving only very dark ink.
    - min_area (int): The minimum size (in pixels) for preserved components.
    """
    gray = cv2.imread(input_path, cv2.IMREAD_GRAYSCALE)
    if gray is None:
        return False

    # 1. Define low threshold value based on image mean
    mean_threshold = int(np.mean(gray)) * threshold_factor

    # 2. Extract only the darkest pixels (black ink)
    _, binary = cv2.threshold(gray, mean_threshold, 255, cv2.THRESH_BINARY_INV)

    # 3. Clean up small noise components (less than min_area)
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
        binary, connectivity=8
    )

    cleanup_map = np.zeros(num_labels, dtype=np.uint8)
    large_indices = np.where(stats[:, cv2.CC_STAT_AREA] >= min_area)[0]

    cleanup_map[large_indices] = 255
    cleanup_map[0] = 0  # Ignore background component

    final_binary = cleanup_map[labels]

    # 4. Invert the binary mask to output dark ink on a clean white background
    result_gray = cv2.bitwise_not(final_binary)

    cv2.imwrite(output_path, result_gray)
    return True


def rembg(input, output):
    remove_gray_text(input, output, threshold_factor=0.2, min_area=15)
    remove_grids_v4_fast_perfect(output, output)
