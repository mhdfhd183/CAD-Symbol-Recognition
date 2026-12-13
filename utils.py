class Path:
    pdf = ''
    background = './output/remove_transparent.png'
    auto_cropped = './output/temp_cropped.png'
    background_dir = './output/without_background/'
    selected = ''
    original = ''
    annotated = './output/annotated.png'
    auto_count = ''
    search_area = ''
    dir = './output'
    temp = './temp'
    poppler_path = r"C:\Program Files\poppler-25.07.0\Library\bin"





# import cv2
# import numpy as np
# import os
#
#
# def process_cad_k3(input_path, output_path, min_debris_area=8):
#     """
#     Advanced K=3 Statistical Pipeline to safely remove both Grids and Walls
#     while fully preserving Pure Black Symbols, Text, and Tables.
#     """
#     print(f"\nProcessing: {os.path.basename(input_path)} ...")
#
#     # ---------------------------------------------------------
#     # STAGE 1: Ink Isolation (Ignore the Paper)
#     # ---------------------------------------------------------
#     img = cv2.imread(input_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         print(f"  [!] Error: Could not read {input_path}")
#         return
#
#     # Keep only pixels darker than 240 (Ignore pure white / empty canvas)
#     ink_mask = img < 240
#     ink_pixels = img[ink_mask]
#
#     if len(ink_pixels) == 0:
#         print("  [!] Error: Image is completely blank.")
#         return
#
#     # ---------------------------------------------------------
#     # STAGE 2: K=3 Multi-Cluster Statistical Analysis
#     # ---------------------------------------------------------
#     # We instruct the CPU to find 3 types of ink:
#     # Cluster 0: Pure Black (Target Data: Symbols, Tables, Text)
#     # Cluster 1: Dark Gray (Secondary Data: Grids)
#     # Cluster 2: Light Gray (Background Data: Walls)
#
#     z = np.float32(ink_pixels).reshape((-1, 1))
#     criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
#
#     K = 3
#     _, _, centers = cv2.kmeans(z, K, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
#
#     # Sort the centers from darkest (0) to lightest (255)
#     centers = np.sort(centers.flatten())
#     c_black = centers[0]
#     c_mid = centers[1]
#     c_light = centers[2]
#
#     print(f"  [*] Ink Clusters Found -> Black: {int(c_black)}, Mid-Tone: {int(c_mid)}, Light: {int(c_light)}")
#
#     # ---------------------------------------------------------
#     # STAGE 3: Smart Threshold Decision Pivot
#     # ---------------------------------------------------------
#     # We must decide where to drop the knife to cut away the grids.
#     # If the middle cluster (c_mid) is darker than ~60, it is definitely a Grid -> DROP IT.
#     # If c_mid is very dark (e.g., 30), the drawing has no grids, and it's just anti-aliased black ink -> KEEP IT.
#
#     if c_mid > 60:
#         # The grid exists. Put the threshold between Pure Black and the Grid.
#         dynamic_threshold = int((c_black + c_mid) / 2.0)
#         print("  [*] Grid detected in mid-tones. Applying strict threshold.")
#     else:
#         # No grid detected (or grid is light gray). Put threshold between Mid and Light.
#         dynamic_threshold = int((c_mid + c_light) / 2.0)
#         print("  [*] Mid-tones are part of symbols. Applying safe threshold.")
#
#     # Hard Cap Fail-Safe: Never let the threshold exceed 85.
#     # This guarantees that dark gray grids (usually ~90-120) are ALWAYS erased.
#     final_threshold = min(dynamic_threshold, 85)
#     print(f"  [*] Final Mathematical Threshold set to: {final_threshold}")
#
#     # Apply the Threshold: Erase Grids and Walls
#     _, binary_ink = cv2.threshold(img, final_threshold, 255, cv2.THRESH_BINARY_INV)
#
#     # ---------------------------------------------------------
#     # STAGE 4: Font Legibility Restoration (Healing)
#     # ---------------------------------------------------------
#     # Strict thresholding can shave the anti-aliased edges off black text,
#     # making it look thin. We apply a microscopic 2x2 dilation to restore font weight.
#     kernel_heal = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
#     healed_ink = cv2.dilate(binary_ink, kernel_heal, iterations=1)
#
#     # ---------------------------------------------------------
#     # STAGE 5: Topological Debris Sweep
#     # ---------------------------------------------------------
#     # Grids drawn with "Dash-Dot" linetypes sometimes use Pure Black for the tiny dots.
#     # We sweep the image to delete surviving floating dots.
#     num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(healed_ink, connectivity=8)
#
#     final_binary = np.zeros_like(healed_ink)
#     debris_count = 0
#
#     for i in range(1, num_labels):
#         area = stats[i, cv2.CC_STAT_AREA]
#         # Keep features larger than 'min_debris_area'
#         if area >= min_debris_area:
#             final_binary[labels == i] = 255
#         else:
#             debris_count += 1
#
#     print(f"  [*] Swept up {debris_count} microscopic grid fragments.")
#
#     # ---------------------------------------------------------
#     # STAGE 6: Output Generation
#     # ---------------------------------------------------------
#     # Invert back to standard format (Pure White paper, Black symbols)
#     final_output = cv2.bitwise_not(final_binary)
#
#     cv2.imwrite(output_path, final_output)
#     print(f"  [+] Saved successfully to: {output_path}")
#
#
#
# if __name__ == "__main__":
#     process_cad_k3('./output/page_20.png', './output/output_removed2.png', min_debris_area=8)
