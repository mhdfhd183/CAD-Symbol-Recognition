# import cv2
# import os
# import shutil
#
# # --- CONFIGURATION ---
# INPUT_FILE = "./output/page_1.png"
# OUTPUT_DIR = "./output/auto_counted/"
#
# # Sensitivity: 0.85 = very strict. 0.75 = loose.
# SIMILARITY_THRESHOLD = 0.95
#
# # --- NEW FILTER ---
# # Any object smaller than this (in pixels) will be ignored.
# # Example: 12 means the object must be at least 12px wide OR 12px tall.
# MIN_SYMBOL_DIMENSION = 32
#
# # --- SETUP ---
# shutil.rmtree(OUTPUT_DIR, ignore_errors=True)
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#
# # ==========================================
# # PART 1: Helpers
# # ==========================================
#
# def get_clean_image(gray_img):
#     """
#     Disconnects symbols from wires using morphological operations.
#     """
#     # 1. Adaptive Threshold
#     thresh = cv2.adaptiveThreshold(gray_img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 11, 2)
#
#     # 2. Wire Cutter (Morph Open)
#     kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
#     opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
#     return opened
#
#
# def get_shape_signature(roi):
#     """
#     Normalizes a symbol into a fixed 64x64 square for fast comparison.
#     """
#     # 1. Threshold to binary
#     _, bin_roi = cv2.threshold(roi, 127, 255, cv2.THRESH_BINARY)
#
#     # 2. Find bounding box of the actual ink (remove whitespace)
#     coords = cv2.findNonZero(bin_roi)
#     if coords is None: return None
#     x, y, w, h = cv2.boundingRect(coords)
#     cropped = bin_roi[y:y + h, x:x + w]
#
#     # 3. Resize to fixed signature size (64x64)
#     signature = cv2.resize(cropped, (64, 64), interpolation=cv2.INTER_AREA)
#     return signature
#
#
# def shapes_match(sig1, sig2):
#     """
#     Compares two 64x64 signatures. Returns True if they look alike.
#     """
#     # Simple correlation coefficient
#     res = cv2.matchTemplate(sig1, sig2, cv2.TM_CCOEFF_NORMED)
#     score = res[0][0]
#     return score >= SIMILARITY_THRESHOLD
#
#
# # ==========================================
# # PART 2: Main Logic
# # ==========================================
#
# def main_fast_cluster(image_path):
#     print(f"Reading: {image_path}")
#     img = cv2.imread(image_path)
#     if img is None: return
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 1. ISOLATE COMPONENTS
#     print("Isolating symbols (cutting wires)...")
#     clean_img = get_clean_image(gray)
#
#     # 2. FIND ALL CONTOURS
#     cnts, _ = cv2.findContours(clean_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     print(f"Found {len(cnts)} raw contours. Filtering and Clustering...")
#
#     # 3. CLUSTERING LOOP
#     unique_types = []
#
#     processed_count = 0
#     ignored_count = 0
#
#     height, width = gray.shape
#     total_area_pixels = height * width
#
#     for c in cnts:
#         area = cv2.contourArea(c)
#         x, y, w, h = cv2.boundingRect(c)
#
#         # --- FILTER 1: DIMENSION (NEW) ---
#         # If the object is too small in BOTH width and height, ignore it.
#         # This removes tiny dots/noise.
#         if w < MIN_SYMBOL_DIMENSION and h < MIN_SYMBOL_DIMENSION:
#             ignored_count += 1
#             continue
#
#         # --- FILTER 2: AREA ---
#         # Keep area check for very thin but diagonal lines that might pass dimension check
#         if area < 30:
#             ignored_count += 1
#             continue
#
#         # --- FILTER 3: WALLS ---
#         if area > (total_area_pixels * 0.005):
#             ignored_count += 1
#             continue
#
#         # --- FILTER 4: ASPECT RATIO ---
#         ar = w / float(h)
#         if ar > 8.0 or ar < 0.1:  # Too thin (line)
#             ignored_count += 1
#             continue
#
#         # --- PROCESS CANDIDATE ---
#         processed_count += 1
#
#         # Extract ROI
#         pad = 2
#         y1, y2 = max(0, y - pad), min(height, y + h + pad)
#         x1, x2 = max(0, x - pad), min(width, x + w + pad)
#         roi = gray[y1:y2, x1:x2]
#
#         # Get Signature (64x64 thumbnail)
#         signature = get_shape_signature(roi)
#         if signature is None: continue
#
#         # Compare with known types
#         found_match = False
#         for type_data in unique_types:
#             # type_data = [signature, count, boxes_list, exemplar_roi]
#             known_sig = type_data[0]
#
#             if shapes_match(signature, known_sig):
#                 type_data[1] += 1  # Increment count
#                 type_data[2].append((x, y, w, h))  # Save location
#                 found_match = True
#                 break
#
#         # If no match found, create new type
#         if not found_match:
#             # New Type ID: [signature, count=1, boxes=[(x,y,w,h)], exemplar_roi]
#             unique_types.append([signature, 1, [(x, y, w, h)], roi])
#
#     # 4. RESULTS
#     print(f"Processed {processed_count} candidates.")
#     print(f"Ignored {ignored_count} as noise/walls.")
#     print(f"Identified {len(unique_types)} UNIQUE symbol types.")
#
#     # Sort types by frequency (most common first)
#     unique_types.sort(key=lambda x: x[1], reverse=True)
#
#     vis_img = img.copy()
#     colors = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (255, 255, 0), (0, 255, 255), (255, 0, 255)]
#
#     for idx, data in enumerate(unique_types):
#         count = data[1]
#         boxes = data[2]
#         exemplar = data[3]
#
#         color = colors[idx % len(colors)]
#
#         # Save exemplar image
#         cv2.imwrite(os.path.join(OUTPUT_DIR, f"Type_{idx + 1}_count_{count}.png"), exemplar)
#
#         # Draw boxes
#         print(f"Type {idx + 1}: {count} instances")
#         for (bx, by, bw, bh) in boxes:
#             cv2.rectangle(vis_img, (bx, by), (bx + bw, by + bh), color, 2)
#             cv2.putText(vis_img, str(idx + 1), (bx, by - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
#
#     out_file = os.path.join(OUTPUT_DIR, "fast_clustered_result.png")
#     cv2.imwrite(out_file, vis_img)
#     print(f"Done! Saved to {out_file}")
#
#
# if __name__ == "__main__":
#     if os.path.exists(INPUT_FILE):
#         main_fast_cluster(INPUT_FILE)
#     else:
#         print("Input file not found.")
import shutil

# import os
# import cv2
# import numpy as np
# import shutil
#
# # --- CONFIGURATION ---
# INPUT_FILE = "./output/page_1.png"
# OUTPUT_DIR = "./output/auto_counted/"
#
# # Similarity Threshold (0.85 = 85% pixels must match)
# SIMILARITY_THRESHOLD = 0.80
#
# # --- DIMENSION FILTERS ---
# # MIN_SYMBOL_DIMENSION = 12
# MIN_SYMBOL_DIMENSION = 25
# MAX_SYMBOL_DIMENSION = 400
# MIN_AREA = 50
# MAX_AREA = 20000
# # MAX_AREA = 10000
#
# # Area Tolerance: Only compare symbols if their original size is within 25% of each other
# # AREA_TOLERANCE = 0.001
# AREA_TOLERANCE = 0.01
#
# # --- SETUP ---
# if os.path.exists(OUTPUT_DIR):
#     shutil.rmtree(OUTPUT_DIR)
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#
# def pad_and_resize(img, size=64):
#     """
#     Pads to square and resizes to fixed dimensions.
#     Returns a binary image (0 or 255).
#     """
#     h, w = img.shape
#     if h == w:
#         padded = img
#     elif w > h:
#         top = (w - h) // 2
#         bottom = w - h - top
#         padded = cv2.copyMakeBorder(img, top, bottom, 0, 0, cv2.BORDER_CONSTANT, value=0)
#     else:
#         left = (h - w) // 2
#         right = h - w - left
#         padded = cv2.copyMakeBorder(img, 0, 0, left, right, cv2.BORDER_CONSTANT, value=0)
#
#     resized = cv2.resize(padded, (size, size), interpolation=cv2.INTER_NEAREST)
#
#     # Ensure strict binary (0 or 255) for fast XOR
#     _, binary = cv2.threshold(resized, 127, 255, cv2.THRESH_BINARY)
#     return binary
#
#
# def check_match_fast(candidate_sig, cluster_signatures):
#     """
#     Compares candidate against 4 pre-computed rotations of a cluster using Bitwise XOR.
#     This is significantly faster than matchTemplate for binary images.
#
#     Returns: Best Score (0.0 to 1.0)
#     """
#     best_score = 0.0
#     total_pixels = 64 * 64 * 255  # Normalization factor
#
#     for cluster_sig in cluster_signatures:
#         # XOR gives 255 where pixels are different, 0 where they are same
#         xor_diff = cv2.bitwise_xor(candidate_sig, cluster_sig)
#
#         # Sum the differences
#         mismatch_sum = np.sum(xor_diff)
#
#         # Calculate match percentage
#         match_score = 1.0 - (mismatch_sum / total_pixels)
#
#         if match_score > best_score:
#             best_score = match_score
#
#         # Optimization: If we found a "good enough" match, stop checking other rotations
#         if best_score > 0.95:
#             return best_score
#
#     return best_score
#
#
# def main_fast(image_path):
#     print(f"Reading: {image_path}")
#     img = cv2.imread(image_path)
#     if img is None:
#         print("Error: Image not found.")
#         return
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 1. PREPROCESSING
#     print("Thresholding...")
#     thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 11, 2)
#
#     # 2. FIND CONTOURS
#     print("Finding contours...")
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     print(f"Found {len(cnts)} raw contours.")
#
#     # 3. PREPARE CANDIDATES
#     # We prepare them in a list so we can sort/filter before the heavy loop
#     candidates = []
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = cv2.contourArea(c)
#
#         # Filters
#         if w < MIN_SYMBOL_DIMENSION or h < MIN_SYMBOL_DIMENSION: continue
#         if w > MAX_SYMBOL_DIMENSION or h > MAX_SYMBOL_DIMENSION: continue
#         if area < MIN_AREA or area > MAX_AREA: continue
#
#         roi = thresh[y:y + h, x:x + w]
#         sig = pad_and_resize(roi)
#
#         candidates.append({
#             'rect': (x, y, w, h),
#             'area': area,  # Keep original area for "bucketing"
#             'sig': sig,
#             'roi': roi
#         })
#
#     # Sort by area (descending) - helps clustering stability
#     candidates.sort(key=lambda x: x['area'], reverse=True)
#     print(f"Processing {len(candidates)} valid candidates...")
#
#     # 4. FAST CLUSTERING LOOP
#     # Structure: [ { 'signatures': [0deg, 90deg...], 'area': float, 'count': int, 'boxes': [], 'exemplar': img } ]
#     unique_types = []
#
#     for idx, cand in enumerate(candidates):
#         sig = cand['sig']
#         area = cand['area']
#         rect = cand['rect']
#
#         found_match = False
#
#         # Iterate existing clusters
#         for type_data in unique_types:
#
#             # --- OPTIMIZATION 1: Area Bucketing ---
#             # Don't compare a small letter to a big box.
#             # If size difference is > 25%, skip expensive image check.
#             area_diff = abs(type_data['area'] - area)
#             if area_diff / type_data['area'] > AREA_TOLERANCE:
#                 continue
#
#             # --- OPTIMIZATION 2: Fast XOR Match ---
#             # Compare against the pre-computed rotations
#             score = check_match_fast(sig, type_data['signatures'])
#
#             if score >= SIMILARITY_THRESHOLD:
#                 type_data['count'] += 1
#                 type_data['boxes'].append(rect)
#                 # Update average area for better stability
#                 type_data['area'] = (type_data['area'] * (type_data['count'] - 1) + area) / type_data['count']
#                 found_match = True
#                 break
#
#         if not found_match:
#             # Create NEW type
#             # Pre-compute all 4 rotations NOW (so we don't do it 10,000 times later)
#             sigs = [sig]
#             curr_sig = sig
#             for _ in range(3):
#                 curr_sig = cv2.rotate(curr_sig, cv2.ROTATE_90_CLOCKWISE)
#                 sigs.append(curr_sig)
#
#             unique_types.append({
#                 'signatures': sigs,  # Store all 4 rotations
#                 'area': area,
#                 'count': 1,
#                 'boxes': [rect],
#                 'exemplar': cand['roi']
#             })
#
#         if idx % 500 == 0:
#             print(f"Scanned {idx}/{len(candidates)}...", end='\r')
#
#     # 5. VISUALIZATION
#     print(f"\nIdentified {len(unique_types)} unique symbol types.")
#
#     # Sort types by frequency
#     unique_types.sort(key=lambda x: x['count'], reverse=True)
#
#     vis_img = img.copy()
#     colors = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255), (255, 0, 255), (255, 255, 0)]
#
#     saved_count = 0
#     for idx, data in enumerate(unique_types):
#         count = data['count']
#         if count < 3: continue  # Skip noise
#
#         saved_count += 1
#         color = colors[idx % len(colors)]
#         label = f"T{idx + 1}"
#
#         # Save exemplar
#         cv2.imwrite(os.path.join(OUTPUT_DIR, f"Type_{idx + 1}_count_{count}.png"), data['exemplar'])
#
#         # Draw boxes
#         for (bx, by, bw, bh) in data['boxes']:
#             cv2.rectangle(vis_img, (bx, by), (bx + bw, by + bh), color, 2)
#             cv2.putText(vis_img, label, (bx, by - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
#
#     out_file = os.path.join(OUTPUT_DIR, "fast_result.png")
#     cv2.imwrite(out_file, vis_img)
#     print(f"Done! Saved to {out_file}")
#
#
# if __name__ == "__main__":
#     main_fast(INPUT_FILE)








# import os
# import cv2
# import shutil
# import numpy as np
#
# # --- CONFIGURATION ---
# INPUT_FILE = "./output/remove_transparent.png"
# OUTPUT_DIR = "./output/extracted_symbols/"
#
# # Similarity: 0.85 is standard. Lower it if symbols are "broken" or faint.
# SIMILARITY_THRESHOLD = 0.75
#
# # --- SETUP ---
# if os.path.exists(OUTPUT_DIR):
#     shutil.rmtree(OUTPUT_DIR)
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#
# def auto_tune_parameters(img):
#     """
#     Calculates dimension filters based on the resolution of the input image.
#     This allows the script to work on both low-res screenshots and 8K scans
#     without manual editing.
#     """
#     h, w = img.shape[:2]
#
#     print(f"Image Resolution: {w}x{h}")
#
#     # 1. Define Heuristics (Rule of Thumb)
#     # A symbol is rarely smaller than 0.4% of the image height
#     # A symbol is rarely larger than 10% of the image height
#     min_dim_ratio = 0.006
#     max_dim_ratio = 0.10
#
#     params = {}
#
#     # Calculate Dimensions
#     params['MIN_DIM'] = max(18, int(h * min_dim_ratio))  # Floor at 12px to avoid noise
#     params['MAX_DIM'] = int(h * max_dim_ratio)
#
#     # Calculate Areas (Approximation based on square dimensions)
#     # We allow the area to be smaller than dim*dim because symbols are often hollow/thin lines
#     params['MIN_AREA'] = max(50, int((params['MIN_DIM'] ** 2) * 0.3))
#     params['MAX_AREA'] = int((params['MAX_DIM'] ** 2) * 0.8)
#
#     # Area Tolerance
#     # For high-res images, we can be stricter. For low-res, we must be looser.
#     # If image > 4000px wide, assume high quality scan/export -> 0.05 (5%)
#     # Else -> 0.15 (15%)
#     if w > 4000:
#         params['TOLERANCE'] = 0.001
#     else:
#         params['TOLERANCE'] = 0.01
#
#     print("-" * 30)
#     print("Auto-Calculated Parameters:")
#     print(f"Min Dimension: {params['MIN_DIM']} px")
#     print(f"Max Dimension: {params['MAX_DIM']} px")
#     print(f"Min Area:      {params['MIN_AREA']} px")
#     print(f"Max Area:      {params['MAX_AREA']} px")
#     print(f"Tolerance:     {params['TOLERANCE'] * 100}%")
#     print("-" * 30)
#
#     return params
#
#
# def pad_and_resize(img, size=64):
#     """
#     Pads to square and resizes to fixed dimensions.
#     Returns a binary image (0 or 255).
#     """
#     h, w = img.shape
#     if h == w:
#         padded = img
#     elif w > h:
#         top = (w - h) // 2
#         bottom = w - h - top
#         padded = cv2.copyMakeBorder(img, top, bottom, 0, 0, cv2.BORDER_CONSTANT, value=0)
#     else:
#         left = (h - w) // 2
#         right = h - w - left
#         padded = cv2.copyMakeBorder(img, 0, 0, left, right, cv2.BORDER_CONSTANT, value=0)
#
#     resized = cv2.resize(padded, (size, size), interpolation=cv2.INTER_NEAREST)
#
#     # Ensure strict binary (0 or 255) for fast XOR
#     _, binary = cv2.threshold(resized, 127, 255, cv2.THRESH_BINARY)
#     return binary
#
#
# def check_match_fast(candidate_sig, cluster_signatures):
#     """
#     Compare candidate symbol against cluster signatures using template matching.
#     Assumes all signatures are same size (64x64).
#     Returns best similarity score in [0,1].
#     """
#
#     best_score = -1.0
#
#     for cluster_sig in cluster_signatures:
#         # Template match
#         res = cv2.matchTemplate(candidate_sig, cluster_sig, cv2.TM_CCOEFF_NORMED)
#         score = res[0][0]   # same size → single value
#
#         if score > best_score:
#             best_score = score
#
#         # Early exit for strong match
#         if best_score > 0.85:
#             return best_score
#
#     return best_score
#
#
#
# def main_fast(image_path):
#     print(f"Reading: {image_path}")
#     img = cv2.imread(image_path)
#     if img is None:
#         print("Error: Image not found.")
#         return {}
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # --- AUTO TUNE PARAMETERS HERE ---
#     PARAMS = auto_tune_parameters(gray)
#
#     # 1. PREPROCESSING
#     print("Thresholding...")
#     thresh = cv2.adaptiveThreshold(
#         gray, 255,
#         cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#         cv2.THRESH_BINARY_INV,
#         11, 2
#     )
#
#     # 2. FIND CONTOURS
#     print("Finding contours...")
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     print(f"Found {len(cnts)} raw contours.")
#
#     # 3. PREPARE CANDIDATES
#     candidates = []
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = cv2.contourArea(c)
#
#         if w < PARAMS['MIN_DIM'] or h < PARAMS['MIN_DIM']:
#             continue
#         if w > PARAMS['MAX_DIM'] or h > PARAMS['MAX_DIM']:
#             continue
#         if area < PARAMS['MIN_AREA'] or area > PARAMS['MAX_AREA']:
#             continue
#
#         roi = gray[y:y + h, x:x + w]
#         sig = pad_and_resize(roi)
#
#         candidates.append({
#             'rect': (x, y, w, h),
#             'area': area,
#             'sig': sig,
#             'roi': roi
#         })
#
#     candidates.sort(key=lambda x: x['area'], reverse=True)
#     print(f"Processing {len(candidates)} valid candidates...")
#
#     # 4. FAST CLUSTERING LOOP
#     unique_types = []
#
#     for idx, cand in enumerate(candidates):
#         sig = cand['sig']
#         area = cand['area']
#         rect = cand['rect']
#
#         found_match = False
#
#         for type_data in unique_types:
#             area_diff = abs(type_data['area'] - area)
#             if area_diff / type_data['area'] > PARAMS['TOLERANCE']:
#                 continue
#
#             score = check_match_fast(sig, type_data['signatures'])
#             if score >= SIMILARITY_THRESHOLD:
#                 type_data['count'] += 1
#                 type_data['boxes'].append(rect)
#                 type_data['area'] = (
#                     (type_data['area'] * (type_data['count'] - 1) + area)
#                     / type_data['count']
#                 )
#                 found_match = True
#                 break
#
#         if not found_match:
#             sigs = [sig]
#             # curr_sig = sig
#             # for _ in range(3):
#             #     curr_sig = cv2.rotate(curr_sig, cv2.ROTATE_90_CLOCKWISE)
#             #     sigs.append(curr_sig)
#
#             unique_types.append({
#                 'signatures': sigs,
#                 'area': area,
#                 'count': 1,
#                 'boxes': [rect],
#                 'exemplar': cand['roi']
#             })
#
#         if idx % 500 == 0:
#             print(f"Scanned {idx}/{len(candidates)}...", end='\r')
#
#     print(f"\nIdentified {len(unique_types)} unique symbol types.")
#
#     # 5. RETURN TAGS + BOXES (NO DRAWING)
#     tags_n_boxes = {}
#
#     for idx, data in enumerate(unique_types):
#         if data['count'] < 3:
#             continue   # same logic as before
#
#         group_id = idx + 1
#         tags_n_boxes[group_id] = data['boxes']
#
#         exemplar_path = os.path.join(
#             OUTPUT_DIR, f"Group_{group_id}_exemplar.png"
#         )
#         cv2.imwrite(exemplar_path, data['exemplar'])
#
#         # Save ALL extracted symbols in this group
#         for j, (x, y, w, h) in enumerate(data['boxes']):
#             roi = gray[y:y + h, x:x + w]
#             roi = pad_and_resize(roi)  # normalize shape
#
#             out_path = os.path.join(
#                 OUTPUT_DIR, f"Group_{group_id}_{j:05d}.png"
#             )
#             cv2.imwrite(out_path, roi)
#
#     return tags_n_boxes
#
# main_fast('./output/final_verified_output.png')









# import cv2
# import numpy as np
# import random
#
#
# def preprocess_symbol(img_roi):
#     """
#     Resizes a symbol ROI to a fixed 32x32 grid and normalizes it
#     so we can compare it easily against others.
#     """
#     # Resize to fixed small size for comparison
#     resized = cv2.resize(img_roi, (32, 32))
#     # Threshold to ensure binary (black/white) consistency
#     _, binary = cv2.threshold(resized, 128, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
#     return binary
#
#
# def is_match(symbol_a, symbol_b, similarity_thresh=0.80):
#     """
#     Compares two 32x32 binary images.
#     Returns True if they match.
#     """
#     # Calculate the percentage of matching pixels
#     match_pixels = np.sum(symbol_a == symbol_b)
#     total_pixels = symbol_a.size
#     score = match_pixels / total_pixels
#     return score > similarity_thresh
#
#
# def filter_contour(w, h, area):
#     """
#     Returns True if the contour is valid, False if it is noise/line/block.
#     Adjust these values based on your specific image resolution.
#     """
#     # 1. Ignore very small noise (dust)
#     if area < 400: return False
#
#     # 2. Ignore very large things (frames, borders)
#     if area > 10000: return False
#
#     # 3. Ignore lines (aspect ratio extreme)
#     aspect_ratio = w / float(h)
#     if aspect_ratio > 10 or aspect_ratio < 0.1: return False
#
#     # 4. Ignore solid blocks (optional, assuming symbols have holes/details)
#     # This prevents matching black squares 10,000 times
#     # (Logic handled in main loop by density check if needed)
#
#     return True
#
#
# def fast_symbol_clustering(main_img_path, output_name="fast_result.png"):
#     # 1. Load Image
#     img = cv2.imread(main_img_path)
#     if img is None:
#         print("Error loading image.")
#         return
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 2. Binarize
#     _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)
#
#     # 3. Find All Contours (Potential Symbols)
#     # RETR_EXTERNAL gets outer boundaries only (good for separated symbols)
#     # Use RETR_CCOMP if symbols are inside boxes
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     print(f"Initial raw contours found: {len(cnts)}")
#
#     # Database of unique symbols
#     # Structure: [ {'norm_img': image_data, 'count': int, 'boxes': [], 'id': int} ]
#     unique_classes = []
#
#     # 4. Iterate and Cluster
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = w * h
#
#         # A. Filter Noise
#         if not filter_contour(w, h, area):
#             continue
#
#         # B. Extract ROI
#         roi = thresh[y:y + h, x:x + w]
#
#         # C. Normalize for comparison
#         norm_roi = preprocess_symbol(roi)
#
#         # D. Check against existing classes
#         found_match = False
#         for u_class in unique_classes:
#             if is_match(norm_roi, u_class['norm_img']):
#                 u_class['count'] += 1
#                 u_class['boxes'].append((x, y, w, h))
#                 found_match = True
#                 break
#
#         # E. If no match, create new class
#         if not found_match:
#             unique_classes.append({
#                 'norm_img': norm_roi,
#                 'count': 1,
#                 'boxes': [(x, y, w, h)],
#                 'id': len(unique_classes),
#                 'color': (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
#             })
#
#     print(f"Processing complete. Found {len(unique_classes)} unique symbol types.")
#
#     # 5. Draw Results & Filter Outliers
#     total_symbols_drawn = 0
#
#     for u_class in unique_classes:
#         # Optional: Ignore classes that only appear once (noise)
#         # to clean up the result further.
#         if u_class['count'] < 2:
#             continue
#
#         print(f"ID {u_class['id']}: Count {u_class['count']}")
#         total_symbols_drawn += u_class['count']
#
#         color = u_class['color']
#
#         for (x, y, w, h) in u_class['boxes']:
#             cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
#             # Put ID slightly above box
#             cv2.putText(img, str(u_class['id']), (x, y - 2),
#                         cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
#
#     print(f"Total verified symbols: {total_symbols_drawn}")
#     cv2.imwrite(output_name, img)
#     print(f"Saved visualization to {output_name}")
#
#
# if __name__ == "__main__":
#     # Update path
#     fast_symbol_clustering("./output/final_verified_output.png")
























# import os
# import cv2
# import shutil
# import imagehash
# import numpy as np
# from PIL import Image
#
# # ==========================================
# # CONFIG
# # ==========================================
# INPUT_IMAGE_PATH = "./output/final_verified_output.png"
# OUTPUT_DIR = "./output/final_symbols"
# SIMILARITY_THRESHOLD = 1500
# DUPLICATE_THRESHOLD = 2
#
# try:
#     shutil.rmtree(OUTPUT_DIR)
# except:
#     pass
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#
# # ==========================================
# # UTILS
# # ==========================================
#
# def get_resolution_based_limits(img):
#     h, w = img.shape[:2]
#     total_pixels = h * w
#
#     # --- DYNAMIC RATIO CALCULATION ---
#     # On a 34MP image, this results in ~0.00001 (0.001%)
#     # On a 20KP (150x150) image, this results in ~0.005 (0.5%)
#     # This formula makes the percentage smaller as the image gets bigger.
#     dynamic_ratio = 1 / (total_pixels ** 0.65)
#
#     # Calculate min_area but clamp it so it never goes to 0 or becomes too huge
#     # max(15, ...) ensures we never ignore a symbol smaller than a 4x4 box
#     min_area = max(15, total_pixels * dynamic_ratio)
#
#     # --- DYNAMIC MAX AREA ---
#     # If the image is a small snippet, allow the symbol to take up most of it.
#     # If it's a giant blueprint, cap it at 2% to ignore tables/frames.
#     if total_pixels < 500000:
#         max_area = total_pixels * 0.9
#     else:
#         max_area = total_pixels * 0.02
#
#     return min_area, max_area
#
#
#
# # ==========================================
# # SHAPE FILTER (TOPOLOGY & CENTEREDNESS)
# # ==========================================
#
# def is_valid_geometric_shape(img):
#     if img is None:
#         return False
#
#     h, w = img.shape
#     if h == 0 or w == 0:
#         return False
#
#     # 1. Thresholding based on background
#     corners = [img[0, 0], img[0, w - 1], img[h - 1, 0], img[h - 1, w - 1]]
#     bg = np.median(corners)
#     if bg > 127:
#         _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     else:
#         _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
#
#     # 2. Extract ALL contours using RETR_TREE
#     contours, hierarchy = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#
#     if not contours or len(contours) < 2:
#         return False
#
#     cnt = max(contours, key=cv2.contourArea)
#     area = cv2.contourArea(cnt)
#     img_area = h * w
#
#     if area < 0.005 * img_area:
#         return False
#
#     x, y, bw, bh = cv2.boundingRect(cnt)
#     ar = bw / bh if bh > 0 else 0
#
#     # ✅ FIX: ASPECT RATIO TIGHTENED
#     # Rejects Lighting Schedules (too wide) and Title Blocks (too tall)
#     if ar > 3.5 or ar < 0.28:
#         return False
#
#     # 5. SOLIDITY & FILL RATIO
#     hull = cv2.convexHull(cnt)
#     hull_area = cv2.contourArea(hull)
#     solidity = area / hull_area if hull_area > 0 else 0
#
#     ink_area = cv2.countNonZero(thresh)
#     fill_ratio = ink_area / (bw * bh) if (bw * bh) > 0 else 0
#
#     if solidity > 0.10 and fill_ratio > 0.01:
#         # 6. CENTEREDNESS CHECK
#         M = cv2.moments(thresh)
#         if M["m00"] != 0:
#             cx = M["m10"] / M["m00"]
#             cy = M["m01"] / M["m00"]
#
#             if abs(cx - bw / 2) < bw * 0.45 and abs(cy - bh / 2) < bh * 0.45:
#                 return True
#
#     return False
#
# # ==========================================
# # MAIN PIPELINE
# # ==========================================
#
# def extract_symbols(image_path):
#     print(f"Processing: {image_path}")
#
#     img = cv2.imread(image_path)
#     if img is None:
#         print("❌ Image not found")
#         return
#
#     original = img.copy()
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     thresh = cv2.adaptiveThreshold(gray, 255,
#                                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 25, 3)
#
#     kernel = np.ones((2, 2), np.uint8)
#     thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
#
#     contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
#
#     # Sort contours by area descending to process largest outermost shapes first
#     contours = sorted(contours, key=cv2.contourArea, reverse=True)
#
#     min_area, max_area = get_resolution_based_limits(img)
#
#     unique_candidates = []  # Store as list of numpy arrays
#     seen_hashes = []
#     accepted_boxes = []  # Track bounding boxes of accepted templates to avoid nesting
#     count = 0
#
#     print(f"Contours found: {len(contours)}")
#     print(f"Area range: {min_area:.1f} → {max_area:.1f}")
#
#     for c in contours:
#         area = cv2.contourArea(c)
#         if area < min_area or area > max_area:
#             continue
#
#         x, y, w, h = cv2.boundingRect(c)
#         ar = w / h
#         if ar > 6 or ar < 0.2:
#             continue
#
#         # Prevent extracting inner components/nested text of already accepted templates
#         is_nested = False
#         for (ax, ay, aw, ah) in accepted_boxes:
#             ix1 = max(x, ax)
#             iy1 = max(y, ay)
#             ix2 = min(x + w, ax + aw)
#             iy2 = min(y + h, ay + ah)
#
#             iw = max(0, ix2 - ix1)
#             ih = max(0, iy2 - iy1)
#
#             if iw > 0 and ih > 0:
#                 inter_area = iw * ih
#                 box_area = w * h
#                 # If more than 80% of this contour is inside an already accepted larger template, skip it
#                 if (inter_area / box_area) > 0.80:
#                     is_nested = True
#                     break
#
#         if is_nested:
#             continue
#
#         pad = 5
#         y1, y2 = max(0, y - pad), min(img.shape[0], y + h + pad)
#         x1, x2 = max(0, x - pad), min(img.shape[1], x + w + pad)
#
#         roi_gray = gray[y1:y2, x1:x2]
#
#         # ===== OPTIMIZATION 1: Check geometric validity FIRST =====
#         if not is_valid_geometric_shape(roi_gray):
#             continue
#
#         try:
#             roi_small = cv2.resize(roi_gray, (64, 64)).astype("float")
#         except:
#             continue
#
#         # ===== OPTIMIZATION 2: Vectorized MSE uniqueness check =====
#         if unique_candidates:
#             diffs = np.mean((np.array(unique_candidates) - roi_small) ** 2, axis=(1, 2))
#             if np.any(diffs < SIMILARITY_THRESHOLD):
#                 continue
#
#         unique_candidates.append(roi_small)
#
#         # ===== OPTIMIZATION 3: Run pHash Last =====
#         roi_color = original[y1:y2, x1:x2]
#         pil_img = Image.fromarray(roi_color)
#         hsh = imagehash.phash(pil_img)
#
#         if any(hsh - s <= DUPLICATE_THRESHOLD for s in seen_hashes):
#             continue
#
#         seen_hashes.append(hsh)
#
#         # SAVE VALID SYMBOL
#         out_path = os.path.join(OUTPUT_DIR, f"symbol_{count}.png")
#         cv2.imwrite(out_path, roi_color)
#         accepted_boxes.append((x, y, w, h))
#         count += 1
#
#     print(f"✅ Saved {count} VALID symbols in {OUTPUT_DIR}")
#
#
# # this works good on auto count
# import cv2
# import numpy as np
# import time
#
#
# def crop_to_ink(tpl_img):
#     """ Crops empty white margins tightly around the symbol. """
#     _, thresh = cv2.threshold(tpl_img, 220, 255, cv2.THRESH_BINARY_INV)
#     coords = cv2.findNonZero(thresh)
#     if coords is None: return tpl_img
#     x, y, w, h = cv2.boundingRect(coords)
#     margin = 2
#     min_x, min_y = max(0, x - margin), max(0, y - margin)
#     max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
#     return tpl_img[min_y:max_y, min_x:max_x]
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     """
#     Standard Non-Maximum Suppression.
#     """
#     if len(boxes) == 0: return []
#     if boxes.dtype.kind == "i": boxes = boxes.astype("float")
#
#     pick = []
#     x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
#     score = boxes[:, 4]
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#     idxs = np.argsort(score)
#
#     while len(idxs) > 0:
#         last = len(idxs) - 1
#         i = idxs[last]
#         pick.append(i)
#
#         xx1 = np.maximum(x1[i], x1[idxs[:last]])
#         yy1 = np.maximum(y1[i], y1[idxs[:last]])
#         xx2 = np.minimum(x2[i], x2[idxs[:last]])
#         yy2 = np.minimum(y2[i], y2[idxs[:last]])
#
#         w = np.maximum(0, xx2 - xx1 + 1)
#         h = np.maximum(0, yy2 - yy1 + 1)
#
#         overlap = (w * h) / area[idxs[:last]]
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))
#
#     return boxes[pick].astype("int")
#
#
# def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png", strict_thresh=0.75):
#     start_time = time.time()
#
#     main_img = cv2.imread(main_img_path, 0)
#     if main_img is None:
#         print("Error loading main image.")
#         return {}
#
#     SCALE = 0.25
#     main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#     tags_n_boxes = {}
#     group_id = 1
#
#     OUTPUT_DIR = "./output/extracted_symbols/"
#     os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#     for template_path in template_paths:
#         tpl_name = os.path.splitext(os.path.basename(template_path))[0]
#         tpl_img = cv2.imread(template_path, 0)
#         if tpl_img is None:
#             continue
#
#         tpl_img = crop_to_ink(tpl_img)
#         th, tw = tpl_img.shape
#
#         # Guard against extremely tiny broken templates
#         if th < 5 or tw < 5:
#             continue
#
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#         # -------- STAGE 1 BROAD SEARCH --------
#         res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         mask = (res_small >= 0.50).astype(np.uint8)  # Loosened broad search
#         num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)
#
#         candidates = []
#         for i in range(1, num_labels):
#             x, y, w, h, _ = stats[i]
#             blob = res_small[y:y + h, x:x + w]
#             _, _, _, max_loc = cv2.minMaxLoc(blob)
#             best_x = int((x + max_loc[0]) / SCALE)
#             best_y = int((y + max_loc[1]) / SCALE)
#             candidates.append((best_x, best_y))
#
#         # -------- STAGE 2 STRICT VERIFY --------
#         verified_boxes = []
#
#         for (x, y) in candidates:
#             margin = 8
#
#             # ✅ FIX 1: Safely slice ROI without going out of bounds
#             # This prevents symbols on the edges of the drawing from being skipped!
#             y1 = max(0, y - margin)
#             y2 = min(main_img.shape[0], y + th + margin)
#             x1 = max(0, x - margin)
#             x2 = min(main_img.shape[1], x + tw + margin)
#
#             roi = main_img[y1:y2, x1:x2]
#
#             # Prevent OpenCV crash if the symbol is cut off by the canvas edge
#             if roi.shape[0] < th or roi.shape[1] < tw:
#                 continue
#
#             res_strict = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_strict)
#
#             # ✅ FIX 2: Lowered strictness from 0.90 to 0.75
#             # Allows big boxes with varying text layouts inside to match successfully
#             if max_val > strict_thresh:
#                 final_x = x1 + max_loc[0]
#                 final_y = y1 + max_loc[1]
#                 verified_boxes.append([final_x, final_y, final_x + tw, final_y + th, max_val])
#
#         # -------- APPLY NMS --------
#         if len(verified_boxes) > 0:
#             verified_boxes = np.array(verified_boxes)
#             final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#         else:
#             final_boxes = []
#
#         # Convert to GUI format (x, y, w, h)
#         gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]
#
#         if gui_boxes:
#             tags_n_boxes[group_id] = gui_boxes
#
#             for j, (x, y, w, h) in enumerate(gui_boxes):
#                 roi = main_img[y:y + h, x:x + w]
#                 out_path = os.path.join(OUTPUT_DIR, f"Group_{group_id}_{j:05d}.png")
#                 cv2.imwrite(out_path, roi)
#
#             print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
#             group_id += 1
#
#     print(f"Time: {round(time.time() - start_time, 2)} sec")
#
#     return tags_n_boxes
#
#
#
# import imagehash
# from PIL import Image
#
# def deduplicate_templates(template_paths, threshold=10):
#     hashes = {}
#     unique_templates = []
#
#     for path in template_paths:
#         img = Image.open(path).convert("L")
#         h = imagehash.phash(img)
#
#         duplicate = False
#         for existing_hash in hashes.values():
#             if abs(h - existing_hash) < threshold:
#                 duplicate = True
#                 break
#
#         if not duplicate:
#             hashes[path] = h
#             unique_templates.append(path)
#
#     return unique_templates
#
#
# from PIL import Image
# import numpy as np
#
#
# def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=6.0):
#     """
#     Calculates the median area of all detected boxes.
#     Removes any box that is unusually large (e.g., 6x larger) compared to the median.
#     """
#     import numpy as np
#
#     all_areas = []
#
#     # 1. Collect the areas of every single detected box
#     for boxes in tags_n_boxes.values():
#         for (x, y, w, h) in boxes:
#             all_areas.append(w * h)
#
#     if not all_areas:
#         return tags_n_boxes
#
#     # 2. Calculate the median (the true "normal" size of a symbol on this drawing)
#     median_area = np.median(all_areas)
#
#     # 3. Set the maximum allowed size (6.0 times the median area is usually very safe)
#     # A box with 6x the area is roughly 2.5x wider AND 2.5x taller than a normal symbol.
#     max_allowed_area = median_area * max_area_multiplier
#
#     filtered_dict = {}
#
#     # 4. Filter the boxes
#     for group_id, boxes in tags_n_boxes.items():
#         valid_boxes = []
#         for (x, y, w, h) in boxes:
#             area = w * h
#             if area <= max_allowed_area:
#                 valid_boxes.append((x, y, w, h))
#             else:
#                 print(f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Median: {median_area})")
#
#         # Only keep the group if it still has valid boxes inside it
#         if valid_boxes:
#             filtered_dict[group_id] = valid_boxes
#
#     return filtered_dict
#
#
# def filter_by_black_pixel_ratio(template_paths, min_black_percent=1.0):
#     """
#     Filters out templates that have a very low percentage of black pixels.
#     Changed to 1.0% so large hollow boxes are not deleted!
#     """
#     valid_templates =[]
#     for path in template_paths:
#         try:
#             img = Image.open(path).convert("L")
#             img_array = np.array(img)
#             total_pixels = img_array.size
#             black_pixels = np.sum(img_array < 128)
#             black_percent = (black_pixels / total_pixels) * 100
#
#             if black_percent >= min_black_percent:
#                 valid_templates.append(path)
#         except Exception as e:
#             print(f"Error processing {path}: {e}")
#
#     return valid_templates
#
#
# def remove_global_duplicates(tags_n_boxes, overlap_thresh=0.4):
#     """
#     Filters out duplicate bounding boxes across ALL groups.
#     Prioritizes larger boxes over smaller nested/inner boxes by sorting by area descending first.
#     """
#     # 1. Flatten all boxes with their group IDs and areas
#     flat_boxes = []
#     for group_id, boxes in tags_n_boxes.items():
#         for (x, y, w, h) in boxes:
#             flat_boxes.append((group_id, x, y, w, h, w * h))
#
#     # 2. Sort by area descending so that larger (whole) boxes are processed and accepted first
#     flat_boxes = sorted(flat_boxes, key=lambda b: b[5], reverse=True)
#
#     accepted_boxes = []  # List of (x, y, w, h)
#     filtered_dict = {}
#
#     # 3. Apply overlap check
#     for group_id, x, y, w, h, area in flat_boxes:
#         is_duplicate = False
#
#         for (ax, ay, aw, ah) in accepted_boxes:
#             # Calculate Intersection coordinates
#             ix1 = max(x, ax)
#             iy1 = max(y, ay)
#             ix2 = min(x + w, ax + aw)
#             iy2 = min(y + h, ay + ah)
#
#             iw = max(0, ix2 - ix1)
#             ih = max(0, iy2 - iy1)
#
#             if iw > 0 and ih > 0:
#                 inter_area = iw * ih
#                 # Use the smaller area to catch symbols inside other symbols
#                 min_area = min(area, aw * ah)
#
#                 if min_area > 0 and (inter_area / min_area) > overlap_thresh:
#                     is_duplicate = True
#                     break
#
#                 union_area = area + (aw * ah) - inter_area
#                 if (inter_area / union_area) > overlap_thresh:
#                     is_duplicate = True
#                     break
#
#         if not is_duplicate:
#             accepted_boxes.append((x, y, w, h))
#             if group_id not in filtered_dict:
#                 filtered_dict[group_id] = []
#             filtered_dict[group_id].append((x, y, w, h))
#
#     return filtered_dict
#
#
# def get_auto_counts(input_path):
#     # extract_symbols("./output/final_verified_output.png")
#     extract_symbols(input_path)
#     templates = ['./output/final_symbols/'+x for x in os.listdir('./output/final_symbols')]
#     templates = deduplicate_templates(templates)
#     templates = filter_by_black_pixel_ratio(templates)
#     # return detect_symbols_ultra_fast("./output/final_verified_output.png", templates, "./output/resultant.png")
#     # return detect_symbols_ultra_fast(input_path, templates, "./output/resultant.png")
#     raw_boxes =  detect_symbols_ultra_fast(input_path, templates, "./output/resultant.png", strict_thresh=0.75)
#     # final_boxes = remove_global_duplicates(box)
#
#     clean_boxes = remove_global_duplicates(raw_boxes, overlap_thresh=0.4)
#
#     final_filtered_boxes = filter_outlier_huge_boxes(clean_boxes, max_area_multiplier=6.0)
#
#     return final_filtered_boxes




# this is current scipt
# import os
# import sys
# import json
# import shutil
# import time
# from pathlib import Path
# from collections import Counter
# import numpy as np
#
# try:
#     import cv2
# except ImportError:
#     print("ERROR: opencv-python-headless or opencv-python is required.")
#     sys.exit(1)
#
# try:
#     import imagehash
#     from PIL import Image
# except ImportError:
#     print("ERROR: imagehash and pillow are required.")
#     sys.exit(1)
#
# # ==========================================
# # CONFIG & TUNING PARAMETERS
# # ==========================================
# INPUT_IMAGE_PATH = "./output/final_verified_output.png"
# OUTPUT_DIR = "./output/final_symbols"
#
# # Tree Hierarchy & Geometric Constraints (v6)
# WORK_DPI = 200
# SYMBOL_PAD = 0.12
# MERGE_DISTANCE = 15
# MAX_ASPECT = 6.0
#
# LEAF_MIN_DEPTH = 2          # Lowered to keep solid shapes at depth 2-3
# PARENT_MIN_TEXT_SIZE = 25   # Combined with fill_ratio to filter text characters
# PARENT_MAX_SIZE = 250
# MAX_SYMBOL_AREA = 20000     # Maximum symbol area for wiring/grid drawings
# MAX_SYMBOL_AREA_LEGEND = 80000  # Maximum symbol area for legend drawings
#
#
# # ==========================================
# # DRAWING CLASSIFICATION & TREE HIERARCHY (v6)
# # ==========================================
#
# def get_depth(hier, idx):
#     d, p = 0, hier[idx][3]
#     while p != -1:
#         d += 1
#         p = hier[p][3]
#     return d
#
#
# def classify_drawing(binary):
#     """
#     Analyze the drawing type by checking contour hierarchy depth distribution.
#     Returns 'grid_wiring' or 'legend'.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return "legend"
#
#     hier = hierarchy[0]
#     depth_hist = Counter()
#     for i in range(len(contours)):
#         area = cv2.contourArea(contours[i])
#         if 200 < area < 20000:
#             d = get_depth(hier, i)
#             depth_hist[d] += 1
#
#     deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
#     shallow_count = sum(v for d, v in depth_hist.items() if d < 3)
#
#     if deep_count > shallow_count * 1.5:
#         return "grid_wiring"
#     return "legend"
#
#
# def is_text_char(w, h, fill_ratio):
#     """
#     Skip small, high-density elements likely to represent alphanumeric text annotations.
#     """
#     return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8
#
#
# def contour_extent(contour):
#     """Ratio of contour area to bounding box area."""
#     area = cv2.contourArea(contour)
#     if area == 0:
#         return 0
#     x, y, w, h = cv2.boundingRect(contour)
#     bbox_area = w * h
#     return area / bbox_area if bbox_area > 0 else 0
#
#
# # ==========================================
# # SYMBOL CANDIDATE DETECTION STRATEGY (v6)
# # ==========================================
#
# def find_symbols_grid_wiring(binary):
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     # Adaptive leaf depth threshold
#     shallow_leaf_count = sum(1 for i in range(n)
#                              if hier[i][2] == -1
#                              and 200 < cv2.contourArea(contours[i]) < MAX_SYMBOL_AREA
#                              and 2 <= depth_map[i] < 4)
#     leaf_depth_threshold = 4 if shallow_leaf_count > 500 else LEAF_MIN_DEPTH
#     if leaf_depth_threshold != LEAF_MIN_DEPTH:
#         print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
#             shallow_leaf_count, leaf_depth_threshold))
#
#     symbols = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area < 200 or area > MAX_SYMBOL_AREA:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#         if short == 0:
#             continue
#
#         asp = long / short
#         depth = depth_map[i]
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             max_child_area = 0
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 max_child_area = max(max_child_area, ca)
#                 if child_idx in is_parent:
#                     has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries (large, has parent children, shallow depth layout)
#             if has_parent_child and depth <= 2 and area > 3000:
#                 continue
#
#             # Skip solid components (walls, filled shapes)
#             if fill_ratio > 0.9:
#                 continue
#
#             if is_text_char(w, h, fill_ratio):
#                 continue
#
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit:
#                 continue
#
#             if depth <= 2 and not has_parent_child and asp > 3:
#                 continue
#
#             if depth >= 2 and short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2),
#                     "type": "fixture",
#                 })
#
#         else:
#             # Leaf contour
#             if depth < leaf_depth_threshold:
#                 continue
#             if short < 20 or long > 400:
#                 continue
#             if short < 25 and asp > 3:
#                 continue
#             if asp > 3.5 and short < 100:
#                 continue
#             ext = contour_extent(contours[i])
#             if ext < 0.25:
#                 continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "fixture_solid",
#             })
#
#     return symbols
#
#
# def find_symbols_legend(binary):
#     precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     noisy_count = sum(1 for c in precheck if 200 < cv2.contourArea(c) < 80000)
#     if noisy_count > 1000:
#         kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
#         binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
#         print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)
#
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     symbols = []
#
#     for i, contour in enumerate(contours):
#         area = cv2.contourArea(contour)
#         if area < 200 or area > MAX_SYMBOL_AREA_LEGEND:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contour)
#         short, long = min(w, h), max(w, h)
#         if short == 0:
#             continue
#         asp = long / short
#         depth = depth_map[i]
#         if asp > MAX_ASPECT:
#             continue
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 if child_idx in is_parent:
#                     has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             if has_parent_child and area > 5000:
#                 continue
#             if fill_ratio > 0.9:
#                 continue
#             if is_text_char(w, h, fill_ratio):
#                 continue
#
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit:
#                 continue
#
#             if short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2), "type": "symbol",
#                 })
#         else:
#             ext = contour_extent(contours[i])
#             if ext < 0.25:
#                 continue
#             if short < 25 and asp > 3:
#                 continue
#             if asp > 3.5 and short < 100:
#                 continue
#             if short < 12 or long > 400:
#                 continue
#             if asp > MAX_ASPECT:
#                 continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "symbol_solid",
#             })
#
#     return symbols
#
#
# def find_symbols(image_path):
#     """Auto-detect drawing classification type and extract symbols."""
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return []
#     _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     dtype = classify_drawing(binary)
#     print("    [drawing type: %s]" % dtype)
#
#     if dtype == "grid_wiring":
#         return find_symbols_grid_wiring(binary)
#     else:
#         return find_symbols_legend(binary)
#
#
# # ==========================================
# # BOUNDING REGION MERGING & EXTRACTION (v6)
# # ==========================================
#
# def merge_close(symbols, distance=MERGE_DISTANCE):
#     """Merge nearby bounding regions of hierarchical sub-elements into composite blocks."""
#     if not symbols:
#         return []
#     boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0]+s["bbox"][2],
#               s["bbox"][1]+s["bbox"][3], s] for s in symbols]
#     merged = True
#     while merged:
#         merged = False
#         new_boxes, used = [], set()
#         for i in range(len(boxes)):
#             if i in used:
#                 continue
#             bx1, by1, bx2, by2, sym = boxes[i]
#             for j in range(i+1, len(boxes)):
#                 if j in used:
#                     continue
#                 ax1, ay1, ax2, ay2, _ = boxes[j]
#                 if max(0, max(bx1, ax1)-min(bx2, ax2)) < distance and \
#                    max(0, max(by1, ay1)-min(by2, ay2)) < distance:
#                     bx1, by1 = min(bx1, ax1), min(by1, ay1)
#                     bx2, by2 = max(bx2, ax2), max(by2, ay2)
#                     used.add(j)
#                     merged = True
#             new_boxes.append([bx1, by1, bx2, by2, sym])
#             used.add(i)
#         boxes = new_boxes
#
#     result = []
#     for bx1, by1, bx2, by2, sym in boxes:
#         w, h = bx2-bx1, by2-by1
#         asp = max(w, h)/min(w, h) if min(w, h) > 0 else 0
#         if w < 18 and h < 18:
#             continue
#         if asp > 5 and (w < 40 or h < 40):
#             continue
#         result.append({
#             "bbox": (bx1, by1, w, h), "area": w*h,
#             "depth": sym.get("depth", 0),
#             "fill_ratio": sym.get("fill_ratio", 0),
#             "type": sym.get("type", "?"),
#             "asp": round(asp, 1),
#         })
#     return result
#
#
# def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
#     saved = []
#     ih, iw = img_bgr.shape[:2]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = sym["bbox"]
#         dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
#         x1, y1 = max(0, x-dx), max(0, y-dy)
#         x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
#         crop = img_bgr[y1:y2, x1:x2]
#         name = "%s_symbol_%04d.png" % (page_name, idx)
#         cv2.imwrite(os.path.join(output_dir, name), crop)
#         saved.append({"file": name, "bbox": [int(x1), int(y1), int(x2-x1), int(y2-y1)]})
#     return saved
#
#
# def draw_debug(img_bgr, symbols, page_name, output_dir):
#     if img_bgr is None:
#         return ""
#     scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
#     vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
#     colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255)]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = [int(v*scale) for v in sym["bbox"]]
#         c = colors[idx % len(colors)]
#         cv2.rectangle(vis, (x, y), (x+w, y+h), c, 2)
#         cv2.putText(vis, str(idx), (x, max(y-5, 10)),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
#     cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)
#
#
# # ==========================================
# # BOX & TABLE DETECTION (Original Pipeline)
# # ==========================================
#
# def detect_major_boxes(img):
#     """
#     Scans the drawing to identify structural table blocks, schedules,
#     or keynote borders using morphological horizontal/vertical lines.
#     """
#     if img is None:
#         return []
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     thresh = cv2.adaptiveThreshold(
#         gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
#         cv2.THRESH_BINARY_INV, 15, 2
#     )
#
#     scale = 50
#     h_size = max(15, img.shape[1] // scale)
#     v_size = max(15, img.shape[0] // scale)
#
#     horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_size, 1))
#     detect_horizontal = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel, iterations=2)
#
#     vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_size))
#     detect_vertical = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel, iterations=2)
#
#     grid_mask = cv2.addWeighted(detect_horizontal, 0.5, detect_vertical, 0.5, 0.0)
#     _, grid_mask = cv2.threshold(grid_mask, 50, 255, cv2.THRESH_BINARY)
#
#     kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
#     grid_mask = cv2.dilate(grid_mask, kernel_dilate, iterations=1)
#
#     contours, _ = cv2.findContours(grid_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     boxes = []
#     img_h, img_w = img.shape[:2]
#     min_w, min_h = 150, 100
#
#     for c in contours:
#         x, y, w, h = cv2.boundingRect(c)
#         if w > min_w and h > min_h:
#             if w < img_w * 0.98 or h < img_h * 0.98:
#                 boxes.append((x, y, w, h))
#
#     return boxes
#
#
# def mask_drawing_boxes(img, boxes):
#     """
#     Fills detected boxes with solid white to isolate structural frames from the floor plan layout.
#     """
#     masked_img = img.copy()
#     for (x, y, w, h) in boxes:
#         cv2.rectangle(masked_img, (x, y), (x + w, y + h), (255, 255, 255), -1)
#     return masked_img
#
#
# # ==========================================
# # MATCH-FILTERING & POST-PROCESSING
# # ==========================================
#
# def crop_to_ink(tpl_img):
#     _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
#     coords = cv2.findNonZero(thresh)
#     if coords is None:
#         return tpl_img
#     x, y, w, h = cv2.boundingRect(coords)
#     margin = 2
#     min_x, min_y = max(0, x - margin), max(0, y - margin)
#     max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
#     return tpl_img[min_y:max_y, min_x:max_x]
#
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     if len(boxes) == 0:
#         return []
#     if boxes.dtype.kind == "i":
#         boxes = boxes.astype("float")
#
#     pick = []
#     x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
#     score = boxes[:, 4]
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#     idxs = np.argsort(score)
#
#     while len(idxs) > 0:
#         last = len(idxs) - 1
#         i = idxs[last]
#         pick.append(i)
#
#         xx1 = np.maximum(x1[i], x1[idxs[:last]])
#         yy1 = np.maximum(y1[i], y1[idxs[:last]])
#         xx2 = np.minimum(x2[i], x2[idxs[:last]])
#         yy2 = np.minimum(y2[i], y2[idxs[:last]])
#
#         w = np.maximum(0, xx2 - xx1 + 1)
#         h = np.maximum(0, yy2 - yy1 + 1)
#
#         overlap = (w * h) / area[idxs[:last]]
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))
#
#     return boxes[pick].astype("int")
#
#
# def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png", strict_thresh=0.75):
#     start_time = time.time()
#
#     main_img = cv2.imread(main_img_path, 0)
#     if main_img is None:
#         print("Error loading main image.")
#         return {}
#
#     h_orig, w_orig = main_img.shape[:2]
#     SCALE = min(1.0, 2000.0 / max(h_orig, w_orig))
#     SCALE = max(0.25, SCALE)
#
#     main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#     tags_n_boxes = {}
#     group_id = 1
#
#     OUTPUT_DIR_RUN = "./output/extracted_symbols/"
#     os.makedirs(OUTPUT_DIR_RUN, exist_ok=True)
#
#     for template_path in template_paths:
#         tpl_name = os.path.splitext(os.path.basename(template_path))[0]
#         tpl_img = cv2.imread(template_path, 0)
#         if tpl_img is None:
#             continue
#
#         tpl_img = crop_to_ink(tpl_img)
#         th, tw = tpl_img.shape
#
#         if th < 5 or tw < 5:
#             continue
#
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#         # -------- STAGE 1 BROAD SEARCH --------
#         res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         mask = (res_small >= 0.50).astype(np.uint8)
#         num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)
#
#         candidates = []
#         for i in range(1, num_labels):
#             x, y, w, h, _ = stats[i]
#             blob = res_small[y:y + h, x:x + w]
#             _, _, _, max_loc = cv2.minMaxLoc(blob)
#             best_x = int((x + max_loc[0]) / SCALE)
#             best_y = int((y + max_loc[1]) / SCALE)
#             candidates.append((best_x, best_y))
#
#         # -------- STAGE 2 STRICT VERIFY --------
#         verified_boxes = []
#
#         for (x, y) in candidates:
#             margin = 8
#
#             y1 = max(0, y - margin)
#             y2 = min(main_img.shape[0], y + th + margin)
#             x1 = max(0, x - margin)
#             x2 = min(main_img.shape[1], x + tw + margin)
#
#             roi = main_img[y1:y2, x1:x2]
#
#             if roi.shape[0] < th or roi.shape[1] < tw:
#                 continue
#
#             res_strict = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_strict)
#
#             if max_val > strict_thresh:
#                 final_x = x1 + max_loc[0]
#                 final_y = y1 + max_loc[1]
#                 verified_boxes.append([final_x, final_y, final_x + tw, final_y + th, max_val])
#
#         # -------- APPLY NMS --------
#         if len(verified_boxes) > 0:
#             verified_boxes = np.array(verified_boxes)
#             final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#         else:
#             final_boxes = []
#
#         gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]
#
#         if gui_boxes:
#             tags_n_boxes[group_id] = gui_boxes
#
#             for j, (x, y, w, h) in enumerate(gui_boxes):
#                 roi = main_img[y:y + h, x:x + w]
#                 out_path = os.path.join(OUTPUT_DIR_RUN, f"Group_{group_id}_{j:05d}.png")
#                 cv2.imwrite(out_path, roi)
#
#             print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
#             group_id += 1
#
#     print(f"Time: {round(time.time() - start_time, 2)} sec")
#
#     return tags_n_boxes
#
#
# def deduplicate_templates(template_paths, threshold=4, hash_size=8):
#     """
#     Deduplicate templates using a simple image hash (resize + threshold)
#     computed with OpenCV and NumPy, comparing via Hamming distance.
#     """
#     hashes = {}
#     unique_templates = []
#
#     for path in template_paths:
#         try:
#             # 1. Read image in grayscale using OpenCV
#             img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#             if img is None:
#                 continue
#
#             # 2. Binarize using Otsu to focus purely on shape structure
#             _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#             # 3. Resize to a tiny standard size to create a structural fingerprint
#             resized = cv2.resize(binary, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
#             # 4. Flatten to a 1D array of bits (0s and 1s)
#             h = (resized > 127).astype(np.uint8).flatten()
#
#             duplicate = False
#             for existing_hash in hashes.values():
#                 # 5. Hamming distance: count of differing bits using NumPy
#                 dist = np.count_nonzero(h != existing_hash)
#                 if dist < threshold:
#                     duplicate = True
#                     break
#
#             if not duplicate:
#                 hashes[path] = h
#                 unique_templates.append(path)
#
#         except Exception as e:
#             print(f"Error deduplicating {path}: {e}")
#
#     return unique_templates
#
#
# def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=6.0):
#     filtered_dict = {}
#
#     for group_id, boxes in tags_n_boxes.items():
#         if not boxes:
#             continue
#
#         areas = [w * h for (x, y, w, h) in boxes]
#         median_area = np.median(areas)
#         max_allowed_area = median_area * max_area_multiplier
#
#         valid_boxes = []
#         for (x, y, w, h) in boxes:
#             area = w * h
#             if area <= max_allowed_area:
#                 valid_boxes.append((x, y, w, h))
#             else:
#                 print(f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Group Median: {median_area})")
#
#         if valid_boxes:
#             filtered_dict[group_id] = valid_boxes
#
#     return filtered_dict
#
#
# def filter_by_black_pixel_ratio(template_paths, min_black_percent=0.2):
#     valid_templates = []
#     for path in template_paths:
#         try:
#             # Replaced PIL with OpenCV
#             img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#             if img is None:
#                 continue
#
#             total_pixels = img.size
#             black_pixels = np.sum(img < 240)  # Equivalent to PIL's logic
#             black_percent = (black_pixels / total_pixels) * 100
#
#             if black_percent >= min_black_percent:
#                 valid_templates.append(path)
#             else:
#                 print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
#         except Exception as e:
#             print(f"Error processing {path}: {e}")
#
#     return valid_templates
#
#
# def remove_global_duplicates(tags_n_boxes, overlap_thresh=0.20):
#     flat_boxes = []
#     for group_id, boxes in tags_n_boxes.items():
#         for (x, y, w, h) in boxes:
#             flat_boxes.append((group_id, x, y, w, h, w * h))
#
#     flat_boxes = sorted(flat_boxes, key=lambda b: b[5], reverse=True)
#
#     accepted_boxes = []
#     filtered_dict = {}
#
#     for group_id, x, y, w, h, area in flat_boxes:
#         is_duplicate = False
#
#         for (ax, ay, aw, ah) in accepted_boxes:
#             ix1 = max(x, ax)
#             iy1 = max(y, ay)
#             ix2 = min(x + w, ax + aw)
#             iy2 = min(y + h, ay + ah)
#
#             iw = max(0, ix2 - ix1)
#             ih = max(0, iy2 - iy1)
#
#             if iw > 0 and ih > 0:
#                 inter_area = iw * ih
#                 min_area = min(area, aw * ah)
#
#                 if min_area > 0 and (inter_area / min_area) > overlap_thresh:
#                     is_duplicate = True
#                     break
#
#                 union_area = area + (aw * ah) - inter_area
#                 if (inter_area / union_area) > overlap_thresh:
#                     is_duplicate = True
#                     break
#
#         if not is_duplicate:
#             accepted_boxes.append((x, y, w, h))
#             if group_id not in filtered_dict:
#                 filtered_dict[group_id] = []
#             filtered_dict[group_id].append((x, y, w, h))
#
#     return filtered_dict
#
#
# # ==========================================
# # ENTRY POINTS
# # ==========================================
#
# def process_image(image_path, output_dir):
#     """
#     Extracts symbols and generates visual outputs for a single provided drawing.
#     """
#     path_obj = Path(image_path)
#     if not path_obj.exists():
#         print(f"ERROR: Image file not found: {image_path}")
#         return None
#
#     image_name = path_obj.stem
#     print(f"Processing image: {image_name}")
#
#     image_out_dir = os.path.join(output_dir, image_name)
#     os.makedirs(image_out_dir, exist_ok=True)
#
#     raw_symbols = find_symbols(str(path_obj))
#     raw_count = len(raw_symbols)
#
#     merged_symbols = merge_close(raw_symbols)
#     print(f"  Detected raw structures: {raw_count} | Merged symbols: {len(merged_symbols)}")
#
#     img_bgr = cv2.imread(str(path_obj))
#     if img_bgr is None:
#         print(f"ERROR: Failed to load color data from image: {image_path}")
#         return None
#
#     crops = extract_crops(img_bgr, merged_symbols, SYMBOL_PAD, image_out_dir, image_name)
#     draw_debug(img_bgr, merged_symbols, image_name, image_out_dir)
#
#     all_details = []
#     for crop_info, sym in zip(crops, merged_symbols):
#         detail = dict(crop_info)
#         detail["features"] = {k: v for k, v in sym.items()}
#         all_details.append(detail)
#
#     manifest = {
#         "image_name": image_name,
#         "source": str(path_obj),
#         "symbols_found": len(all_details),
#         "symbols": all_details
#     }
#
#     manifest_path = os.path.join(image_out_dir, "manifest.json")
#     with open(manifest_path, "w") as f:
#         json.dump(manifest, f, indent=2)
#
#     print(f"  => Process complete. Saved {len(all_details)} symbols to: {image_out_dir}")
#     return manifest
#
#
# def get_auto_counts(input_path):
#     """
#     1. Identifies and masks major structural details (note blocks, schedules, legends).
#     2. Runs the hierarchical tree-depth contour search on the isolated layout area.
#     3. Crops, filters, and matches detected candidate instances across the floor plan.
#     """
#     img = cv2.imread(input_path)
#     if img is None:
#         print("❌ Main image not found")
#         return {}
#
#     print("🔍 Scanning for schedules, tables, and note blocks...")
#     detected_boxes = detect_major_boxes(img)
#     print(f"   Found {len(detected_boxes)} major structural box(es).")
#
#     masked_img = mask_drawing_boxes(img, detected_boxes)
#
#     masked_path = "./output/masked_floor_plan.png"
#     os.makedirs("./output", exist_ok=True)
#     cv2.imwrite(masked_path, masked_img)
#
#     try:
#         shutil.rmtree(OUTPUT_DIR)
#     except Exception:
#         pass
#     os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#     # Use the tree-depth contour analyzer to find candidates
#     print("🔍 Extracting candidate symbols with tree hierarchy search...")
#     raw_symbols = find_symbols(masked_path)
#     merged_symbols = merge_close(raw_symbols)
#
#     # Save candidates to output directory
#     extract_crops(masked_img, merged_symbols, SYMBOL_PAD, OUTPUT_DIR, "candidate")
#
#     # Read the extracted template paths
#     templates = [os.path.join(OUTPUT_DIR, x) for x in os.listdir(OUTPUT_DIR) if x.endswith(".png")]
#     templates = deduplicate_templates(templates)
#     templates = filter_by_black_pixel_ratio(templates)
#
#     # Apply template matching
#     raw_boxes = detect_symbols_ultra_fast(masked_path, templates, "./output/resultant.png", strict_thresh=0.75)
#     clean_boxes = remove_global_duplicates(raw_boxes, overlap_thresh=0.20)
#     final_filtered_boxes = filter_outlier_huge_boxes(clean_boxes, max_area_multiplier=6.0)
#
#     return final_filtered_boxes


# if __name__ == "__main__":
#     final_filtered_boxes = get_auto_counts(INPUT_IMAGE_PATH)
#     print("Execution complete.")




# Z method:
import os
import sys
import json
import shutil
import time
from pathlib import Path
from collections import Counter
import numpy as np

try:
    import cv2
except ImportError:
    print("ERROR: opencv-python-headless or opencv-python is required.")
    sys.exit(1)

try:
    import imagehash
    from PIL import Image
except ImportError:
    print("ERROR: imagehash and pillow are required.")
    sys.exit(1)

# ==========================================
# CONFIG & TUNING PARAMETERS
# ==========================================
INPUT_IMAGE_PATH = "./output/final_verified_output.png"
OUTPUT_DIR = "./output/final_symbols"

# Tree Hierarchy & Geometric Constraints (v8)
WORK_DPI = 200
SYMBOL_PAD = 0.12
MERGE_DISTANCE = 15
MAX_ASPECT = 6.0

LEAF_MIN_DEPTH = 2
PARENT_MIN_TEXT_SIZE = 45
PARENT_MAX_SIZE = 250
MAX_SYMBOL_AREA = 20000
MAX_SYMBOL_AREA_LEGEND = 80000

CALIBRATION_BASELINE = 3000
MAX_UPSCALE_FACTOR = 4.0
MIN_CANONICAL_SIZE = 800


# ==========================================
# DRAWING CLASSIFICATION & TREE HIERARCHY (v8)
# ==========================================

def compute_adaptive_params(img_shape):
    h, w = img_shape[:2]
    longest = max(h, w)
    r = longest / CALIBRATION_BASELINE

    # ---- CRITICAL FIX FOR SELECTED/CROPPED AREAS ----
    # If the image is a small crop/selection, do not let 'r' drop below 0.85.
    # This prevents the size and area thresholds from collapsing and
    # extracting tiny noise, lines, or letters as symbols.
    r = max(0.40, r)
    r2 = r * r

    return {
        # ---- Contour area bounds ----
        'min_contour_area': max(5, int(15 * r2)),
        'max_symbol_area': max(500, int(60000 * r2)),
        'max_symbol_area_legend': max(2000, int(200000 * r2)),

        # ---- Size bounds (linear) ----
        'parent_min_text_size': max(15, int(35 * r)),
        'leaf_min_short': max(2, int(10 * r)),
        'leaf_min_short_strict': max(3, int(14 * r)),
        'leaf_max_long': max(50, int(600 * r)),
        'max_enclosing_long_factor': 3.5,
        'leaf_min_solid_short': max(1, int(8 * r)),
        'asp_short_limit': max(15, int(100 * r)),

        # ---- Merge & crop ----
        'merge_distance': max(4, int(12 * r)),
        'min_crop_dim': max(5, int(10 * r)),
        'min_crop_short_for_asp': max(10, int(40 * r)),

        # ---- Drawing classification ----
        'classify_area_min': max(50, int(200 * r2)),
        'classify_area_max': max(5000, int(30000 * r2)),

        # ---- Grid-wiring specific ----
        'grid_parent_area_skip': max(500, int(3000 * r2)),
        'shallow_leaf_count_thresh': 500,

        # ---- Legend specific ----
        'legend_noisy_count': max(100, int(1000 * r2)),
        'legend_noisy_area_min': max(50, int(200 * r2)),
        'legend_noisy_area_max': max(5000, int(80000 * r2)),
        'legend_parent_area_skip': max(1500, int(5000 * r2)),

        # ---- Box / table detection ----
        'box_min_w': max(30, int(150 * r)),
        'box_min_h': max(20, int(100 * r)),
        'box_kernel_scale_div': 50,

        # ---- Dimensionless ----
        'min_extent': 0.20,
        'max_aspect': 15.0,
        'max_aspect_parent_child': 6.0,
        'fill_ratio_text': 0.8,
        'fill_ratio_solid': 0.9,
    }

def auto_adjust_size_thresholds(binary, params):
    """Dynamically adjust BOTH upper and lower size thresholds based on
    actual contour distribution.

    Upper expansion:  if large legitimate symbols exist, raise max size/area
                      limits so they are not rejected.

    Lower contraction: if a coherent cluster of small-but-consistent contours
                      exists (e.g. repeated small circles), lower min size
                      thresholds so they are not rejected as noise/text.
    """
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return params

    img_h, img_w = binary.shape[:2]

    # ------------------------------------------------------------------
    # Phase 1 — Collect measurements from all non-trivial contours
    # ------------------------------------------------------------------
    longs       = []   # longest bbox side
    shorts      = []   # shortest bbox side
    areas       = []   # contour area (cv2)
    fill_ratios = []   # contour_area / bbox_area  (hollow ≈ 0.15-0.45)

    min_ca   = params['min_contour_area']
    min_short = params['leaf_min_solid_short']
    max_asp  = params['max_aspect']

    for c in contours:
        area = cv2.contourArea(c)
        if area < min_ca:
            continue
        x, y, w, h = cv2.boundingRect(c)
        short_side = min(w, h)
        long_side  = max(w, h)
        if short_side < min_short:
            continue
        asp = long_side / short_side if short_side > 0 else 999
        if asp > max_asp:
            continue
        bbox_area  = w * h
        fill       = area / bbox_area if bbox_area > 0 else 0

        longs.append(long_side)
        shorts.append(short_side)
        areas.append(area)
        fill_ratios.append(fill)

    if len(longs) < 3:
        return params

    # ------------------------------------------------------------------
    # Phase 2 — Upper expansion  (existing logic, cleaned up)
    # ------------------------------------------------------------------
    longs_sorted = sorted(longs)
    areas_sorted = sorted(areas)

    p90_idx   = int(len(longs_sorted) * 0.90)
    p90_long  = longs_sorted[min(p90_idx, len(longs_sorted) - 1)]
    p90_area  = areas_sorted[min(p90_idx, len(areas_sorted) - 1)]

    cur_max_long       = params['leaf_max_long']
    cur_max_area_leg   = params['max_symbol_area_legend']
    cur_max_area_grid  = params['max_symbol_area']

    new_max_long      = max(cur_max_long,      int(p90_long * 1.5))
    new_max_area_leg  = max(cur_max_area_leg,  int(p90_area * 2.0))
    new_max_area_grid = max(cur_max_area_grid,  int(p90_area * 1.5))

    params['leaf_max_long']          = new_max_long
    params['max_symbol_area_legend'] = new_max_area_leg
    params['max_symbol_area']        = new_max_area_grid

    ratio = new_max_long / max(cur_max_long, 1)
    if ratio > 1.0:
        params['box_min_w'] = max(params['box_min_w'], int(new_max_long * 0.25))
        params['box_min_h'] = max(params['box_min_h'], int(new_max_long * 0.15))

    if new_max_long > cur_max_long or new_max_area_leg > cur_max_area_leg:
        print(f"    [Auto-adjust ↑: leaf_max_long {cur_max_long}→{new_max_long}, "
              f"max_area_legend {cur_max_area_leg}→{new_max_area_leg}]")

    # ------------------------------------------------------------------
    # Phase 3 — Lower contraction  (NEW)
    # Detect coherent clusters of small symbols and lower min thresholds
    # so they survive filtering.
    # ------------------------------------------------------------------
    _lower_min_thresholds(longs, shorts, areas, fill_ratios, params)

    return params


# -----------------------------------------------------------------
# Helper — cluster-based lower-threshold adjustment
# -----------------------------------------------------------------

def _lower_min_thresholds(longs, shorts, areas, fill_ratios, params):
    """If many contours share a similar small size, they are likely repeated
    symbols (circles, diamonds, etc.).  Lower the minimum short-side and
    minimum-area thresholds proportionally so they are not discarded.

    Two sub-strategies:
      A. General small-symbol cluster  — any contour shape.
      B. Hollow-symbol cluster         — low fill-ratio (rings / circles),
         which are the most commonly missed type.
    """
    if len(shorts) < 5:
        return

    shorts_arr = np.array(shorts)
    longs_arr  = np.array(longs)
    fills_arr  = np.array(fill_ratios)

    # ---- Strategy A: general small-symbol cluster ----
    # Focus on contours whose longest side is < 35 % of leaf_max_long
    # (i.e. definitely "small" relative to the drawing's symbol spectrum).
    small_mask = longs_arr < params['leaf_max_long'] * 0.35
    small_shorts = shorts_arr[small_mask]

    if len(small_shorts) >= 5:
        _apply_cluster_contraction(small_shorts, "small symbols", params)

    # ---- Strategy B: hollow-symbol cluster ----
    # Contours with fill_ratio < 0.50 are hollow (rings, circles, hexagons).
    # They are NEVER text (text is dense).  If there are ≥ 5 of them at a
    # consistent size, aggressively lower thresholds.
    hollow_mask = fills_arr < 0.50
    hollow_shorts = shorts_arr[hollow_mask]

    if len(hollow_shorts) >= 5:
        _apply_cluster_contraction(hollow_shorts, "hollow symbols", params,
                                   extra_factor=0.65)   # even more aggressive

    # ---- Strategy C: very-tiny but numerous contours ----
    # Sometimes the circles are so small that they don't even pass
    # min_contour_area.  If we see many contours just *below* that
    # threshold, lower it.  (We re-scan binary for this.)
    _check_tiny_contour_cluster(binary_param=params)


def _apply_cluster_contraction(short_sides, label, params, extra_factor=0.75):
    """Find the largest tight cluster in `short_sides`, and if it is big
    enough, lower the min-short thresholds so those symbols pass."""
    sorted_s = np.sort(short_sides)
    # Bin into 3-px buckets
    bucket_ids = sorted_s // 3
    # Count per bucket
    unique, counts = np.unique(bucket_ids, return_counts=True)

    if len(unique) == 0:
        return

    best_idx = np.argmax(counts)
    best_count = counts[best_idx]
    if best_count < 5:
        return

    # Median short-side of the dominant cluster
    best_bucket = unique[best_idx]
    in_cluster = sorted_s[(sorted_s // 3) == best_bucket]
    cluster_median = int(np.median(in_cluster))

    # Proposed new minimums — must be strictly lower to matter
    new_min_short       = max(3, int(cluster_median * extra_factor * 0.75))
    new_min_solid_short = max(2, int(cluster_median * extra_factor * 0.55))
    new_min_short_strict = max(2, int(new_min_short * 0.70))

    changed = False

    if new_min_short < params['leaf_min_short']:
        print(f"    [Auto-adjust ↓: leaf_min_short "
              f"{params['leaf_min_short']}→{new_min_short}  "
              f"({best_count} {label}, median short={cluster_median})]")
        params['leaf_min_short'] = new_min_short
        params['leaf_min_short_strict'] = min(
            params['leaf_min_short_strict'], new_min_short_strict)
        changed = True

    if new_min_solid_short < params['leaf_min_solid_short']:
        print(f"    [Auto-adjust ↓: leaf_min_solid_short "
              f"{params['leaf_min_solid_short']}→{new_min_solid_short}  "
              f"({best_count} {label})]")
        params['leaf_min_solid_short'] = new_min_solid_short
        changed = True

    # Also lower classify_area_min so tree-classification sees them
    new_classify_min = max(20, int(cluster_median * cluster_median * 0.5))
    if new_classify_min < params['classify_area_min']:
        print(f"    [Auto-adjust ↓: classify_area_min "
              f"{params['classify_area_min']}→{new_classify_min}]")
        params['classify_area_min'] = new_classify_min

    # Lower min_contour_area so connected-component pass catches them
    new_min_ca = max(3, int(cluster_median * cluster_median * 0.15))
    if new_min_ca < params['min_contour_area']:
        print(f"    [Auto-adjust ↓: min_contour_area "
              f"{params['min_contour_area']}→{new_min_ca}]")
        params['min_contour_area'] = new_min_ca


def _check_tiny_contour_cluster(binary_param):
    """Re-scan the binary image for contours that fall JUST below
    min_contour_area.  If there is a dense cluster, lower the threshold.

    This catches cases where small circles have fewer pixels than the
    calibrated minimum but are clearly repeated meaningful symbols.
    """
    # We don't have the binary image here — we only have params.
    # This function is a stub that the caller can override by passing
    # the binary directly.  For now, the main auto_adjust function
    # handles this by lowering min_contour_area based on cluster size
    # (see _apply_cluster_contraction).
    pass

def get_depth(hier, idx):
    d, p = 0, hier[idx][3]
    while p != -1:
        d += 1
        p = hier[p][3]
    return d


def classify_drawing(binary, params):
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return "legend"

    hier = hierarchy[0]
    depth_hist = Counter()
    a_min = params['classify_area_min']
    a_max = params['classify_area_max']

    for i in range(len(contours)):
        area = cv2.contourArea(contours[i])
        if a_min < area < a_max:
            d = get_depth(hier, i)
            depth_hist[d] += 1

    deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
    shallow_count = sum(v for d, v in depth_hist.items() if d < 3)

    if deep_count > shallow_count * 1.5:
        return "grid_wiring"
    return "legend"


def is_text_like(w, h, fill_ratio, params):
    """Check if a contour looks like text — single char OR multi-char label."""
    text_h = params['parent_min_text_size']

    # Single character: both dimensions small, dense fill
    if w < text_h and h < text_h and fill_ratio > 0.55:
        return True

    # Multi-character label (like "EM", "XEM"):
    if h < text_h * 0.85 and w < text_h * 4.0 and fill_ratio > 0.50:
        return True

    # Very small in both dims — but ONLY if dense (high fill).
    # Hollow shapes (low fill) like small circles/rings are SYMBOLS, not text.
    # Text is dense ink; a thin ring is the opposite of text.
    min_symbol_dim = params['leaf_min_short'] * 1.2
    if w < min_symbol_dim and h < min_symbol_dim and fill_ratio > 0.40:  # ← was unconditional
        return True

    return False


def contour_extent(contour):
    area = cv2.contourArea(contour)
    if area == 0:
        return 0
    x, y, w, h = cv2.boundingRect(contour)
    bbox_area = w * h
    return area / bbox_area if bbox_area > 0 else 0


# ==========================================
# SYMBOL CANDIDATE DETECTION STRATEGY (v8)
# ==========================================

def find_symbols_grid_wiring(binary, params):
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    a_min = params['min_contour_area']
    a_max = params['max_symbol_area']
    leaf_min_short = params['leaf_min_short']
    leaf_min_short_strict = params['leaf_min_short_strict']
    leaf_max_long = params['leaf_max_long']
    asp_short_limit = params['asp_short_limit']
    grid_parent_area_skip = params['grid_parent_area_skip']

    shallow_leaf_count = sum(1 for i in range(n)
                             if hier[i][2] == -1
                             and a_min < cv2.contourArea(contours[i]) < a_max
                             and 2 <= depth_map[i] < 4)
    leaf_depth_threshold = 4 if shallow_leaf_count > params['shallow_leaf_count_thresh'] else 2
    if leaf_depth_threshold != 2:
        print(f"    [noisy drawing: {shallow_leaf_count} shallow leaves, depth >= {leaf_depth_threshold}]")

    symbols = []
    reject_reasons = Counter()

    for i in range(n):
        area = cv2.contourArea(contours[i])

        if area < a_min:
            reject_reasons['area_too_small'] += 1
            continue
        if area > a_max:
            reject_reasons['area_too_large'] += 1
            continue

        x, y, w, h = cv2.boundingRect(contours[i])
        short, long_ = min(w, h), max(w, h)
        if short == 0:
            reject_reasons['zero_short'] += 1
            continue

        asp = long_ / short
        depth = depth_map[i]

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                if child_idx in is_parent:
                    has_parent_child = True
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            if has_parent_child and depth <= 2 and area > grid_parent_area_skip:
                reject_reasons['parent_skip_grid'] += 1
                continue

            if fill_ratio < 0.50 and asp < 2.5:
                hollow_min_short = max(3, params['leaf_min_solid_short'])
                if short >= hollow_min_short and long_ <= leaf_max_long:
                    symbols.append({
                        "bbox": (x, y, w, h), "depth": depth,
                        "fill_ratio": round(fill_ratio, 2),
                        "type": "fixture",
                        "hollow": True,
                    })
                    continue

            if fill_ratio > params['fill_ratio_solid']:
                if short >= leaf_min_short and long_ <= leaf_max_long and asp < 4.0:
                    pass
                else:
                    reject_reasons['parent_too_solid'] += 1
                    continue

            if is_text_like(w, h, fill_ratio, params):
                reject_reasons['parent_is_text'] += 1
                continue

            real_asp_limit = params['max_aspect_parent_child'] if has_parent_child else params['max_aspect']
            if asp > real_asp_limit:
                reject_reasons['parent_bad_aspect'] += 1
                continue
            if depth <= 2 and not has_parent_child and asp > 3:
                reject_reasons['parent_shallow_wide'] += 1
                continue

            if depth >= 2 and short >= leaf_min_short and long_ <= leaf_max_long:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2),
                    "type": "fixture",
                })
            else:
                reject_reasons['parent_fail_size_depth'] += 1
        else:
            if depth < leaf_depth_threshold:
                if short >= leaf_min_short * 1.0 and long_ <= leaf_max_long and area > a_min * 5:
                    pass
                else:
                    reject_reasons['leaf_too_shallow'] += 1
                    continue

            if short < leaf_min_short or long_ > leaf_max_long:
                reject_reasons['leaf_bad_size'] += 1
                continue
            if short < leaf_min_short_strict and asp > 3:
                reject_reasons['leaf_narrow_high_asp'] += 1
                continue
            if asp > 3.5 and short < asp_short_limit:
                reject_reasons['leaf_extreme_asp'] += 1
                continue

            ext = contour_extent(contours[i])
            ext_thresh = max(params['min_extent'], 0.10) if depth >= 3 else params['min_extent']
            if ext < ext_thresh:
                reject_reasons['leaf_low_extent'] += 1
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "fixture_solid",
            })

    print(f"    [Grid Wiring Rejects: {dict(reject_reasons)}]")
    return symbols


def find_symbols_legend(binary, params):
    a_min = params['min_contour_area']
    a_max = params['max_symbol_area_legend']

    precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    noisy_count = sum(1 for c in precheck
                      if params['legend_noisy_area_min'] < cv2.contourArea(c) < params['legend_noisy_area_max'])
    if noisy_count > params['legend_noisy_count']:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
        print(f"    [noisy legend: {noisy_count} contours, applied opening]")

    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    leaf_min_short = params['leaf_min_short']
    leaf_min_short_strict = params['leaf_min_short_strict']
    leaf_max_long = params['leaf_max_long']
    leaf_min_solid_short = params['leaf_min_solid_short']
    asp_short_limit = params['asp_short_limit']
    legend_parent_area_skip = params['legend_parent_area_skip']

    symbols = []
    accepted_parent_indices = set()
    reject_reasons = Counter()

    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < a_min:
            reject_reasons['area_too_small'] += 1
            continue
        if area > a_max:
            reject_reasons['area_too_large'] += 1
            continue

        x, y, w, h = cv2.boundingRect(contour)
        short, long_ = min(w, h), max(w, h)
        if short == 0:
            reject_reasons['zero_short'] += 1
            continue
        asp = long_ / short
        depth = depth_map[i]
        if asp > params['max_aspect']:
            reject_reasons['bad_aspect'] += 1
            continue

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            child_count = 0
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                if child_idx in is_parent:
                    has_parent_child = True
                child_count += 1
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            max_enclosing_long = int(params['leaf_max_long'] * params.get('max_enclosing_long_factor', 3.5))
            is_enclosing = (
                    1 <= child_count <= 20
                    and total_child_area < 0.75 * area  # children don't dominate
                    and asp <= params['max_aspect']
                    and short >= params['leaf_min_short']
                    and long_ <= max_enclosing_long
                    and area <= a_max
            )

            if is_enclosing and child_count >= 2:
                child_bboxes = []
                child_idx2 = hier[i][2]
                while child_idx2 != -1:
                    cx, cy, cw, ch = cv2.boundingRect(contours[child_idx2])
                    if cv2.contourArea(contours[child_idx2]) > params['min_contour_area']:
                        child_bboxes.append((cx, cy, cw, ch))
                    child_idx2 = hier[child_idx2][0]

                if len(child_bboxes) >= 2:
                    # Check spread: are children clustered or dispersed?
                    child_centers_x = [(cx + cw / 2.0) for cx, cy, cw, ch in child_bboxes]
                    child_centers_y = [(cy + ch / 2.0) for cx, cy, cw, ch in child_bboxes]
                    spread_x = max(child_centers_x) - min(child_centers_x)
                    spread_y = max(child_centers_y) - min(child_centers_y)

                    # If children span >80% of the parent in BOTH dimensions,
                    # they're spread across the entire box — likely multiple
                    # symbols inside a grouping, not one coherent symbol.
                    if w > 0 and h > 0:
                        if spread_x > w * 0.80 and spread_y > h * 0.80:
                            is_enclosing = False

                    # Also: if there are 2+ children that are each large
                    # (>30% of parent area) and far apart, reject.
                    large_children = [
                        (cx, cy, cw, ch) for cx, cy, cw, ch in child_bboxes
                        if cw * ch > 0.30 * w * h
                    ]
                    if len(large_children) >= 2:
                        # Check if the two largest are far apart
                        lcx = [(cx + cw / 2.0, cy + ch / 2.0) for cx, cy, cw, ch in large_children]
                        max_dist = 0
                        for ii in range(len(lcx)):
                            for jj in range(ii + 1, len(lcx)):
                                d = ((lcx[ii][0] - lcx[jj][0]) ** 2 +
                                     (lcx[ii][1] - lcx[jj][1]) ** 2) ** 0.5
                                max_dist = max(max_dist, d)
                        parent_diag = (w ** 2 + h ** 2) ** 0.5
                        if parent_diag > 0 and max_dist > parent_diag * 0.70:
                            is_enclosing = False

            if is_enclosing:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",  # or "fixture" for grid_wiring
                    "enclosing": True,
                })
                accepted_parent_indices.add(i)
                continue

            if fill_ratio < 0.50 and asp < 2.5:
                hollow_min_short = max(3, params['leaf_min_solid_short'])
                if short >= hollow_min_short and long_ <= leaf_max_long:
                    symbols.append({
                        "bbox": (x, y, w, h), "depth": depth,
                        "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                        "hollow": True,
                    })
                    accepted_parent_indices.add(i)
                    continue

            if has_parent_child and area > legend_parent_area_skip:
                reject_reasons['parent_skip_legend'] += 1
                continue

            if fill_ratio > params['fill_ratio_solid']:
                if short >= leaf_min_short and long_ <= leaf_max_long and asp < 4.0:
                    pass
                else:
                    reject_reasons['parent_too_solid'] += 1
                    continue

            if is_text_like(w, h, fill_ratio, params):
                reject_reasons['parent_is_text'] += 1
                continue

            real_asp_limit = params['max_aspect_parent_child'] if has_parent_child else params['max_aspect']
            if asp > real_asp_limit:
                reject_reasons['parent_bad_aspect'] += 1
                continue

            if short >= leaf_min_short and long_ <= leaf_max_long:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                })
            else:
                reject_reasons['parent_fail_size'] += 1
        else:
            parent_idx = hier[i][3]
            is_child_of_accepted = False
            while parent_idx != -1:
                if parent_idx in accepted_parent_indices:
                    is_child_of_accepted = True
                    break
                parent_idx = hier[parent_idx][3]
            if is_child_of_accepted:
                reject_reasons['child_of_accepted_parent'] += 1
                continue
            ext = contour_extent(contours[i])
            ext_thresh = max(params['min_extent'], 0.10) if depth >= 3 else params['min_extent']
            if ext < ext_thresh:
                reject_reasons['leaf_low_extent'] += 1
                continue
            if is_text_like(w, h, ext, params):
                reject_reasons['leaf_is_text'] += 1
                continue
            if short < leaf_min_short_strict and asp > 3:
                reject_reasons['leaf_narrow_high_asp'] += 1
                continue
            if asp > 3.5 and short < asp_short_limit:
                reject_reasons['leaf_extreme_asp'] += 1
                continue
            if short < leaf_min_solid_short or long_ > leaf_max_long:
                reject_reasons['leaf_bad_size'] += 1
                continue
            if asp > params['max_aspect']:
                reject_reasons['leaf_bad_aspect'] += 1
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "symbol_solid",
            })

    print(f"    [Legend Rejects: {dict(reject_reasons)}]")
    return symbols


def bbox_overlap_ratio(a, b):
    """IoU between two (x, y, w, h) bboxes."""
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax1 + aw, bx1 + bw)
    iy2 = min(ay1 + ah, by1 + bh)
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0


def find_symbols_connected_components(binary, params, parent_bboxes=None):
    """Connected-component approach that finds solid/isolated symbols
    that the tree method misses due to depth/parent rules."""
    symbols = []
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary)

    a_min = params['min_contour_area']
    a_max = params['max_symbol_area_legend']
    min_short = params['leaf_min_solid_short']
    max_long = params['leaf_max_long']

    for i in range(1, num_labels):  # Skip background (0)
        area = stats[i, cv2.CC_STAT_AREA]
        if area < a_min or area > a_max:
            continue
        x = stats[i, cv2.CC_STAT_LEFT]
        y = stats[i, cv2.CC_STAT_TOP]
        w = stats[i, cv2.CC_STAT_WIDTH]
        h = stats[i, cv2.CC_STAT_HEIGHT]
        short, long_ = min(w, h), max(w, h)
        if short < min_short or long_ > max_long:
            continue
        asp = long_ / short if short > 0 else 999
        if asp > params['max_aspect']:
            continue

        fill = area / (w * h) if w * h > 0 else 0
        if is_text_like(w, h, fill, params):
            continue

        # ========== NEW: Skip components inside accepted parent symbols ==========
        if parent_bboxes:
            cx = x + w / 2.0
            cy = y + h / 2.0
            inside_parent = False
            for px, py, pw, ph in parent_bboxes:
                if px <= cx <= px + pw and py <= cy <= py + ph:
                    inside_parent = True
                    break
            if inside_parent:
                continue
        # ========== END NEW ==========

        symbols.append({
            "bbox": (x, y, w, h), "depth": 1,
            "fill_ratio": round(area / (w * h), 2) if w * h > 0 else 0,
            "type": "cc_symbol",
        })
    return symbols


def find_symbols_combined(binary, params):
    """Run both tree-hierarchy and connected-component methods, union results."""
    dtype = classify_drawing(binary, params)
    print(f"    [drawing type: {dtype}]")

    if dtype == "grid_wiring":
        symbols_tree = find_symbols_grid_wiring(binary, params)
    else:
        symbols_tree = find_symbols_legend(binary, params)

    print(f"    [Tree hierarchy found: {len(symbols_tree)}]")

    # ========== NEW: Pass parent bboxes to CC so it skips inner components ==========
    parent_bboxes = [s["bbox"] for s in symbols_tree
                     if s.get("type") in ("symbol", "fixture", "symbol_solid", "fixture_solid")]
    symbols_cc = find_symbols_connected_components(binary, params, parent_bboxes=parent_bboxes)
    # ========== END NEW ==========
    print(f"    [Connected Components found: {len(symbols_cc)}]")

    merged = list(symbols_tree)
    for sym_cc in symbols_cc:
        overlap = False
        for sym_tree in symbols_tree:
            if bbox_overlap_ratio(sym_cc["bbox"], sym_tree["bbox"]) > 0.5:
                overlap = True
                break
        if not overlap:
            merged.append(sym_cc)

    # ========== NEW: Remove any inner symbol contained in an enclosing parent ==========
    merged = filter_contained_symbols(merged)
    # ========== END NEW ==========

    print(f"    [Combined total after union: {len(merged)}]")
    return merged


def find_symbols(image_input, params=None):
    if isinstance(image_input, str):
        img = cv2.imread(image_input, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return [], None, 1.0, None
    else:
        img = image_input.copy()

    # img, scale = normalize_image_size(img)
    if img is None:
        return [], None, 1.0, None

    if params is None:
        params = compute_adaptive_params(img.shape)

    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # ===== NEW: Auto-adjust size thresholds based on actual content =====
    params = auto_adjust_size_thresholds(binary, params)
    # ===== END NEW =====

    symbols = find_symbols_combined(binary, params)
    scale = 1
    return symbols, params, scale, binary


# ==========================================
# BOUNDING REGION MERGING & EXTRACTION (v8)
# ==========================================

def _boxes_should_merge(b1, b2, distance, params):
    """Decide whether two boxes belong to the SAME symbol.

    Only merge when one box is a small fragment of the other
    (detached dot, arc, tick mark). NEVER merge two boxes that
    are both independently large enough to be complete symbols.
    """
    gap_x = max(0, max(b1[0], b2[0]) - min(b1[2], b2[2]))
    gap_y = max(0, max(b1[1], b2[1]) - min(b1[3], b2[3]))

    if gap_x >= distance or gap_y >= distance:
        return False

    # Union size guard
    uw = max(b1[2], b2[2]) - min(b1[0], b2[0])
    uh = max(b1[3], b2[3]) - min(b1[1], b2[1])
    if max(uw, uh) > params['leaf_max_long'] * 1.15:
        return False

    a1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    a2 = (b2[2] - b2[0]) * (b2[3] - b2[1])

    # ===== NEW: Two substantial boxes should NOT merge =====
    # If both boxes are independently large enough to be symbols,
    # they are separate symbols — do not glue them together.
    min_independent_area = params.get('classify_area_min', 200)
    if a1 >= min_independent_area and a2 >= min_independent_area:
        # Both are substantial. Only allow merge if one is truly
        # inside the other (overlap > 60% of the smaller box).
        ix1 = max(b1[0], b2[0])
        iy1 = max(b1[1], b2[1])
        ix2 = min(b1[2], b2[2])
        iy2 = min(b1[3], b2[3])
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        smaller = min(a1, a2)
        if smaller > 0 and inter / smaller < 0.60:
            return False  # Two separate symbols, just adjacent
    # ===== END NEW =====

    overlapping = (gap_x == 0 and gap_y == 0)
    # CHANGED: 0.40 → 0.25 — only merge true fragments
    fragment = min(a1, a2) < 0.25 * max(a1, a2)

    return overlapping or fragment


def merge_close(symbols, params):
    distance = params['merge_distance']
    min_crop_dim = params['min_crop_dim']
    min_crop_short_for_asp = params['min_crop_short_for_asp']

    if not symbols:
        return []
    boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0] + s["bbox"][2],
              s["bbox"][1] + s["bbox"][3], s] for s in symbols]
    merged = True
    while merged:
        merged = False
        new_boxes, used = [], set()
        for i in range(len(boxes)):
            if i in used:
                continue
            bx1, by1, bx2, by2, sym = boxes[i]
            for j in range(i + 1, len(boxes)):
                if j in used:
                    continue
                ax1, ay1, ax2, ay2, _ = boxes[j]
                # v8 FIX: smarter merge predicate instead of blind proximity
                if _boxes_should_merge((bx1, by1, bx2, by2),
                                       (ax1, ay1, ax2, ay2),
                                       distance, params):
                    bx1, by1 = min(bx1, ax1), min(by1, ay1)
                    bx2, by2 = max(bx2, ax2), max(by2, ay2)
                    used.add(j)
                    merged = True
            new_boxes.append([bx1, by1, bx2, by2, sym])
            used.add(i)
        boxes = new_boxes

    result = []
    for bx1, by1, bx2, by2, sym in boxes:
        w, h = bx2 - bx1, by2 - by1
        asp = max(w, h) / min(w, h) if min(w, h) > 0 else 0
        if w < min_crop_dim and h < min_crop_dim:
            continue
        if asp > 5 and (w < min_crop_short_for_asp or h < min_crop_short_for_asp):
            continue
        result.append({
            "bbox": (bx1, by1, w, h), "area": w * h,
            "depth": sym.get("depth", 0),
            "fill_ratio": sym.get("fill_ratio", 0),
            "type": sym.get("type", "?"),
            "asp": round(asp, 1),
        })
    return result


def split_multi_symbol_boxes(binary, symbols, params):
    """v8 NEW: Split-back pass. If a merged box actually contains 2+ major,
    well-separated ink components, split it into one box per component.
    This is the direct fix for '2 symbols counted as 1'."""
    if binary is None or not symbols:
        return symbols

    result = []
    split_count = 0
    gap_req = max(2, params['merge_distance'] // 3)
    min_short = params['leaf_min_solid_short']

    for sym in symbols:
        if sym.get("enclosing"):
            result.append(sym)
            continue
        x, y, w, h = sym["bbox"]
        x2, y2 = min(binary.shape[1], x + w), min(binary.shape[0], y + h)
        x, y = max(0, x), max(0, y)
        if x2 <= x or y2 <= y:
            result.append(sym)
            continue

        roi = binary[y:y2, x:x2]
        num, labels, stats, _ = cv2.connectedComponentsWithStats(roi)
        if num <= 2:  # background + at most one component
            result.append(sym)
            continue

        comps = [stats[i] for i in range(1, num)]
        total_ink = sum(int(c[cv2.CC_STAT_AREA]) for c in comps)
        if total_ink == 0:
            result.append(sym)
            continue

        # "Major" components: substantial share of the ink AND symbol-sized
        majors = [c for c in comps
                  if c[cv2.CC_STAT_AREA] >= 0.15 * total_ink
                  and min(c[cv2.CC_STAT_WIDTH], c[cv2.CC_STAT_HEIGHT]) >= min_short]

        if len(majors) < 2:
            result.append(sym)
            continue

        # All major components must be mutually separated by a clear gap;
        # otherwise it's one symbol with disjoint strokes — keep it whole.
        separable = True
        for i in range(len(majors)):
            for j in range(i + 1, len(majors)):
                a, b = majors[i], majors[j]
                gx = max(0, max(a[0], b[0]) - min(a[0] + a[2], b[0] + b[2]))
                gy = max(0, max(a[1], b[1]) - min(a[1] + a[3], b[1] + b[3]))
                if gx < gap_req and gy < gap_req:
                    separable = False
                    break
            if not separable:
                break

        if not separable:
            result.append(sym)
            continue

        # Split: one box per major component. Minor components (labels,
        # specks) are absorbed into the nearest major box.
        major_boxes = [[int(c[0]), int(c[1]),
                        int(c[0] + c[2]), int(c[1] + c[3])] for c in majors]
        minors = [c for c in comps if not any(
            c[0] == m[0] and c[1] == m[1] and c[2] == m[2] and c[3] == m[3]
            for m in majors)]
        for c in minors:
            cx = c[0] + c[2] / 2.0
            cy = c[1] + c[3] / 2.0
            best, best_d = 0, float('inf')
            for k, mb in enumerate(major_boxes):
                mx = (mb[0] + mb[2]) / 2.0
                my = (mb[1] + mb[3]) / 2.0
                d = (cx - mx) ** 2 + (cy - my) ** 2
                if d < best_d:
                    best_d, best = d, k
            mb = major_boxes[best]
            mb[0] = min(mb[0], int(c[0]))
            mb[1] = min(mb[1], int(c[1]))
            mb[2] = max(mb[2], int(c[0] + c[2]))
            mb[3] = max(mb[3], int(c[1] + c[3]))

        for mb in major_boxes:
            sw, sh = mb[2] - mb[0], mb[3] - mb[1]
            if sw <= 0 or sh <= 0:
                continue
            result.append({
                "bbox": (x + mb[0], y + mb[1], sw, sh),
                "area": sw * sh,
                "depth": sym.get("depth", 0),
                "fill_ratio": sym.get("fill_ratio", 0),
                "type": sym.get("type", "?") + "_split",
                "asp": round(max(sw, sh) / max(1, min(sw, sh)), 1),
            })
        split_count += 1

    if split_count:
        print(f"    [Split-back: separated {split_count} multi-symbol box(es) "
              f"→ {len(result)} total boxes]")
    return result


def remap_bbox(bbox, scale):
    x, y, w, h = bbox
    return (int(x / scale), int(y / scale), int(w / scale), int(h / scale))


def extract_crops(img_bgr, symbols, pad, output_dir, page_name, scale=1.0):
    saved = []
    ih, iw = img_bgr.shape[:2]
    for idx, sym in enumerate(symbols):
        x, y, w, h = remap_bbox(sym["bbox"], scale)
        dx, dy = max(1, int(w * pad)), max(1, int(h * pad))
        x1, y1 = max(0, x - dx), max(0, y - dy)
        x2, y2 = min(iw, w + x + dx), min(ih, h + y + dy)
        if x2 <= x1 or y2 <= y1:
            continue
        crop = img_bgr[y1:y2, x1:x2]
        name = "%s_symbol_%04d.png" % (page_name, idx)
        cv2.imwrite(os.path.join(output_dir, name), crop)
        saved.append({"file": name, "bbox": [int(x1), int(y1), int(x2 - x1), int(y2 - y1)]})
    return saved


def draw_debug(img_bgr, symbols, page_name, output_dir, scale=1.0):
    if img_bgr is None:
        return ""
    scale_vis = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
    vis = cv2.resize(img_bgr, None, fx=scale_vis, fy=scale_vis) if scale_vis < 1 else img_bgr.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255)]
    for idx, sym in enumerate(symbols):
        x, y, w, h = remap_bbox(sym["bbox"], scale)
        x, y, w, h = [int(v * scale_vis) for v in (x, y, w, h)]
        c = colors[idx % len(colors)]
        cv2.rectangle(vis, (x, y), (x + w, y + h), c, 2)
        cv2.putText(vis, str(idx), (x, max(y - 5, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
    debug_path = os.path.join(output_dir, page_name + "_debug.png")
    cv2.imwrite(debug_path, vis)
    return debug_path


# ==========================================
# BOX & TABLE DETECTION (v8)
# ==========================================

def detect_major_boxes(img, params=None):
    if img is None:
        return []

    if params is None:
        params = compute_adaptive_params(img.shape)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV, 15, 2
    )

    scale_div = params['box_kernel_scale_div']
    h_size = max(5, img.shape[1] // scale_div)
    v_size = max(5, img.shape[0] // scale_div)

    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_size, 1))
    detect_horizontal = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel, iterations=2)

    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_size))
    detect_vertical = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel, iterations=2)

    grid_mask = cv2.addWeighted(detect_horizontal, 0.5, detect_vertical, 0.5, 0.0)
    _, grid_mask = cv2.threshold(grid_mask, 50, 255, cv2.THRESH_BINARY)

    kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    grid_mask = cv2.dilate(grid_mask, kernel_dilate, iterations=1)

    contours, _ = cv2.findContours(grid_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    boxes = []
    img_h, img_w = img.shape[:2]
    min_w = params['box_min_w']
    min_h = params['box_min_h']

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w > min_w and h > min_h:
            if w < img_w * 0.98 or h < img_h * 0.98:
                boxes.append((x, y, w, h))

    return boxes


def mask_drawing_boxes(img, boxes, erosion_px=30):
    """Erode the mask inward so symbols sitting on/near the border survive."""
    masked_img = img.copy()
    for (x, y, w, h) in boxes:
        x1 = x + erosion_px
        y1 = y + erosion_px
        x2 = x + w - erosion_px
        y2 = y + h - erosion_px
        if x2 > x1 and y2 > y1:
            cv2.rectangle(masked_img, (x1, y1), (x2, y2), (255, 255, 255), -1)
    return masked_img


# ==========================================
# MATCH-FILTERING & POST-PROCESSING (v8)
# ==========================================

def crop_to_ink(tpl_img):
    _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
    coords = cv2.findNonZero(thresh)
    if coords is None:
        return tpl_img
    x, y, w, h = cv2.boundingRect(coords)
    margin = 2
    min_x, min_y = max(0, x - margin), max(0, y - margin)
    max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
    return tpl_img[min_y:max_y, min_x:max_x]


def non_max_suppression(boxes, overlapThresh=0.3):
    if len(boxes) == 0:
        return []
    if boxes.dtype.kind == "i":
        boxes = boxes.astype("float")

    pick = []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    score = boxes[:, 4]
    area = (x2 - x1 + 1) * (y2 - y1 + 1)
    idxs = np.argsort(score)

    while len(idxs) > 0:
        last = len(idxs) - 1
        i = idxs[last]
        pick.append(i)

        xx1 = np.maximum(x1[i], x1[idxs[:last]])
        yy1 = np.maximum(y1[i], y1[idxs[:last]])
        xx2 = np.minimum(x2[i], x2[idxs[:last]])
        yy2 = np.minimum(y2[i], y2[idxs[:last]])

        w = np.maximum(0, xx2 - xx1 + 1)
        h = np.maximum(0, yy2 - yy1 + 1)

        overlap = (w * h) / area[idxs[:last]]
        idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))

    return boxes[pick].astype("int")


def validate_match(main_img, x, y, tw, th, tpl_img=None, min_edge_density=0.02):
    """Verify the matched region actually contains ink structure.
    v8: also compares ink density against the template — a region with far
    less or far more ink than the template is a false positive even if the
    normalized correlation is high."""
    if y + th > main_img.shape[0] or x + tw > main_img.shape[1]:
        return False
    roi = main_img[y:y + th, x:x + tw]
    edges = cv2.Canny(roi, 50, 150)
    edge_density = np.sum(edges > 0) / (tw * th)
    if edge_density < min_edge_density:
        return False

    if tpl_img is not None and tpl_img.size > 0:
        tpl_ink = np.mean(tpl_img < 200)
        roi_ink = np.mean(roi < 200)
        if tpl_ink > 0.005:
            ratio = roi_ink / tpl_ink
            if ratio < 0.25 or ratio > 3.0:
                return False

    return True


def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png",
                              strict_thresh=0.62, main_scale=1.0):

    start_time = time.time()

    main_img = cv2.imread(main_img_path, 0)
    if main_img is None:
        print("Error loading main image.")
        return {}

    h_orig, w_orig = main_img.shape[:2]
    longest = max(h_orig, w_orig)

    if longest > 2000:
        SCALE = 2000.0 / longest
    else:
        SCALE = 1.0

    if SCALE < 1.0:
        main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE,
                                interpolation=cv2.INTER_AREA)
    else:
        main_small = main_img

    tags_n_boxes = {}
    group_id = 1

    OUTPUT_DIR_RUN = "./output/extracted_symbols/"
    os.makedirs(OUTPUT_DIR_RUN, exist_ok=True)

    for template_path in template_paths:
        tpl_name = os.path.splitext(os.path.basename(template_path))[0]
        tpl_img = cv2.imread(template_path, 0)
        if tpl_img is None:
            continue

        tpl_img = crop_to_ink(tpl_img)
        th, tw = tpl_img.shape

        if th < 5 or tw < 5:
            continue

        if SCALE < 1.0:
            tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE,
                                   interpolation=cv2.INTER_AREA)
        else:
            tpl_small = tpl_img

        if tpl_small.shape[0] >= main_small.shape[0] or tpl_small.shape[1] >= main_small.shape[1]:
            continue

        broad_thresh = max(0.40, 0.55 - 0.15 * max(0, 1.0 - longest / 2000))
        res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
        mask = (res_small >= broad_thresh).astype(np.uint8)
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)

        candidates = []
        for i in range(1, num_labels):
            x, y, w, h, _ = stats[i]
            blob = res_small[y:y + h, x:x + w]
            _, _, _, max_loc = cv2.minMaxLoc(blob)
            best_x = int((x + max_loc[0]) / SCALE) if SCALE < 1 else (x + max_loc[0])
            best_y = int((y + max_loc[1]) / SCALE) if SCALE < 1 else (y + max_loc[1])
            candidates.append((best_x, best_y))

        verified_boxes = []

        for (x, y) in candidates:
            margin = 8
            y1 = max(0, y - margin)
            y2 = min(main_img.shape[0], y + th + margin)
            x1 = max(0, x - margin)
            x2 = min(main_img.shape[1], x + tw + margin)

            roi = main_img[y1:y2, x1:x2]
            if roi.shape[0] < th or roi.shape[1] < tw:
                continue

            res_strict = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res_strict)

            if max_val > strict_thresh:
                final_x = x1 + max_loc[0]
                final_y = y1 + max_loc[1]

                # v8: structural + ink-density validation against the template
                if not validate_match(main_img, final_x, final_y, tw, th, tpl_img=tpl_img):
                    continue

                rx = int(final_x / main_scale)
                ry = int(final_y / main_scale)
                rw = int(tw / main_scale)
                rh = int(th / main_scale)
                verified_boxes.append([rx, ry, rx + rw, ry + rh, max_val])

        if len(verified_boxes) > 0:
            verified_boxes = np.array(verified_boxes)
            final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
        else:
            final_boxes = []

        gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]

        if gui_boxes:
            tags_n_boxes[group_id] = gui_boxes
            print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
            group_id += 1

    print(f"Time: {round(time.time() - start_time, 2)} sec")
    return tags_n_boxes


def _canonical_mask(img_gray, size=64):
    """Despeckle, crop to ink, binarize, resize to a canonical square mask.
    Returns (mask uint8 0/255, ink_area_px_original, aspect, fill_ratio) or None."""
    _, binary_full = cv2.threshold(img_gray, 0, 255,
                                   cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if not np.any(binary_full):
        return None

    # Despeckle: drop tiny stray components (scan noise / dust) so they
    # don't distort the bounding box and misalign the canonical mask.
    num, labels, stats, _ = cv2.connectedComponentsWithStats(binary_full)
    if num > 2:
        largest = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num))
        min_keep = max(4, int(0.01 * largest))
        clean = np.zeros_like(binary_full)
        for i in range(1, num):
            if stats[i, cv2.CC_STAT_AREA] >= min_keep:
                clean[labels == i] = 255
        binary_full = clean

    coords = cv2.findNonZero(binary_full)
    if coords is None:
        return None
    x, y, w, h = cv2.boundingRect(coords)
    if w < 3 or h < 3:
        return None
    binary = binary_full[y:y + h, x:x + w]

    ink_area = int(np.count_nonzero(binary))
    if ink_area == 0:
        return None

    mask = cv2.resize(binary, (size, size), interpolation=cv2.INTER_AREA)
    _, mask = cv2.threshold(mask, 60, 255, cv2.THRESH_BINARY)
    # 1px dilation tolerates stroke-width / anti-aliasing differences
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)

    aspect = w / float(h)
    fill = ink_area / float(w * h)
    return mask, ink_area, aspect, fill


def _shift(mask, dy, dx):
    h, w = mask.shape
    out = np.zeros_like(mask)
    ys1, ys2 = max(0, dy), min(h, h + dy)
    xs1, xs2 = max(0, dx), min(w, w + dx)
    yd1, yd2 = max(0, -dy), min(h, h - dy)
    xd1, xd2 = max(0, -dx), min(w, w - dx)
    out[ys1:ys2, xs1:xs2] = mask[yd1:yd2, xd1:xd2]
    return out


def _shape_similarity(mask_a, mask_b, max_shift=3):
    """Shift-tolerant shape comparison of two equal-size binary masks.

    Returns (best_iou, best_coverage) where coverage is the MUTUAL ink
    coverage: min(fraction of A's ink inside dilated B,
                  fraction of B's ink inside dilated A).
    Coverage is stroke-width tolerant; IoU is overlap-strict. Using both
    means thicker/thinner renderings of the same symbol still match, while
    genuinely different shapes do not."""
    a = (mask_a > 0)
    kernel = np.ones((5, 5), np.uint8)
    a_dil = cv2.dilate(mask_a, kernel) > 0
    a_ink = np.count_nonzero(a)
    best_iou, best_cov = 0.0, 0.0
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            b = _shift(mask_b, dy, dx) > 0
            inter = np.count_nonzero(a & b)
            union = np.count_nonzero(a | b)
            iou = inter / union if union else 0.0

            b_dil = cv2.dilate(b.astype(np.uint8) * 255, kernel) > 0
            b_ink = np.count_nonzero(b)
            cov_ab = np.count_nonzero(a & b_dil) / a_ink if a_ink else 0.0
            cov_ba = np.count_nonzero(b & a_dil) / b_ink if b_ink else 0.0
            cov = min(cov_ab, cov_ba)

            # track the jointly best alignment
            if iou + cov > best_iou + best_cov:
                best_iou, best_cov = iou, cov
                if best_iou > 0.95 and best_cov > 0.98:
                    return best_iou, best_cov
    return best_iou, best_cov


def remove_duplicate_symbols(template_paths,
                             iou_thresh=0.62,
                             coverage_thresh=0.90,
                             aspect_tol=0.30,
                             fill_tol=0.55,
                             delete_files=False,
                             size=64):
    """Remove visually duplicate symbols from extracted crops.

    Scale-, padding- and stroke-width-tolerant: each crop is reduced to a
    canonical ink mask, and two symbols are duplicates when their masks
    agree (shift-tolerant IoU >= iou_thresh) AND their aspect/fill ratios
    are compatible. The highest-resolution copy of each group is kept.

    Args:
        template_paths: list of image file paths.
        iou_thresh:     min mask IoU (overlap strictness).\n        coverage_thresh: min mutual ink coverage (stroke-width tolerant).
        aspect_tol:     max |log(aspect_a / aspect_b)| allowed.
        fill_tol:       max relative difference in ink fill ratio.
        delete_files:   if True, duplicate files are deleted from disk.
        size:           canonical mask size.

    Returns:
        (unique_paths, duplicate_map) where duplicate_map[kept] = [removed...]
    """
    entries = []  # (path, mask, ink_area, aspect, fill, hash16)
    for path in template_paths:
        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        feat = _canonical_mask(img, size=size)
        if feat is None:
            continue
        mask, ink_area, aspect, fill = feat
        # cheap 16x16 pre-gate hash
        small = cv2.resize(mask, (16, 16), interpolation=cv2.INTER_AREA)
        h16 = (small > 127).astype(np.uint8).flatten()
        entries.append((path, mask, ink_area, aspect, fill, h16))

    # Highest-resolution (most ink pixels) first, so the kept
    # representative of each group is the best-quality crop.
    entries.sort(key=lambda e: e[2], reverse=True)

    kept = []          # indices into entries
    duplicate_map = {}

    for i, (path, mask, ink, asp, fill, h16) in enumerate(entries):
        match_idx = None
        for k in kept:
            kpath, kmask, kink, kasp, kfill, kh16 = entries[k]

            # ---- cheap gates ----
            if abs(np.log(max(asp, 1e-6) / max(kasp, 1e-6))) > aspect_tol:
                continue
            denom = max(fill, kfill, 1e-6)
            if abs(fill - kfill) / denom > fill_tol:
                continue
            if np.count_nonzero(h16 != kh16) > 110:  # >~43% of 256 bits differ
                continue

            # ---- expensive confirmation ----
            iou, cov = _shape_similarity(mask, kmask)
            if iou >= iou_thresh and cov >= coverage_thresh:
                match_idx = k
                break

        if match_idx is None:
            kept.append(i)
        else:
            kpath = entries[match_idx][0]
            duplicate_map.setdefault(kpath, []).append(path)
            if delete_files:
                try:
                    os.remove(path)
                except OSError:
                    pass

    unique_paths = [entries[k][0] for k in kept]
    removed = sum(len(v) for v in duplicate_map.values())
    print(f"    [Dedup: {len(template_paths)} crops → {len(unique_paths)} unique "
          f"({removed} duplicates removed)]")
    return unique_paths, duplicate_map


def deduplicate_templates(template_paths, threshold=10, hash_size=16):
    hashes = {}
    unique_templates = []

    for path in template_paths:
        try:
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            resized = cv2.resize(binary, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
            h = (resized > 127).astype(np.uint8).flatten()

            duplicate = False
            for existing_hash in hashes.values():
                dist = np.count_nonzero(h != existing_hash)
                if dist < threshold:
                    duplicate = True
                    break

            if not duplicate:
                hashes[path] = h
                unique_templates.append(path)

        except Exception as e:
            print(f"Error deduplicating {path}: {e}")

    return unique_templates


def filter_by_black_pixel_ratio(template_paths, min_black_percent=0.5):
    valid_templates = []
    for path in template_paths:
        try:
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            img = crop_to_ink(img)
            if img.size == 0:
                continue

            total_pixels = img.size
            black_pixels = np.sum(img < 240)
            black_percent = (black_pixels / total_pixels) * 100

            if black_percent >= min_black_percent:
                valid_templates.append(path)
            else:
                print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
        except Exception as e:
            print(f"Error processing {path}: {e}")

    return valid_templates


def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=10.0):
    """Uses IQR for robustness against legitimate large symbols."""
    filtered_dict = {}

    for group_id, boxes in tags_n_boxes.items():
        if not boxes:
            continue

        areas = [w * h for (x, y, w, h) in boxes]
        median_area = np.median(areas)

        q75 = np.percentile(areas, 75)
        q25 = np.percentile(areas, 25)
        iqr = q75 - q25

        max_allowed_area = (q75 + 3.0 * iqr) if iqr > 0 else (median_area * max_area_multiplier)
        if max_allowed_area < median_area * max_area_multiplier:
            max_allowed_area = median_area * max_area_multiplier

        valid_boxes = []
        for (x, y, w, h) in boxes:
            area = w * h
            if area <= max_allowed_area:
                valid_boxes.append((x, y, w, h))
            else:
                print(
                    f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Max Allowed: {max_allowed_area})")

        if valid_boxes:
            filtered_dict[group_id] = valid_boxes

    return filtered_dict


def filter_contained_symbols(symbols, containment_thresh=0.70):
    """Remove symbols whose bbox is mostly inside a larger symbol's bbox.

    When an enclosing symbol (rectangular box with circle + letter) is
    detected, inner elements should NOT appear as separate symbols.
    """
    if len(symbols) <= 1:
        return symbols

    symbols_with_area = [(s, s["bbox"][2] * s["bbox"][3]) for s in symbols]
    symbols_with_area.sort(key=lambda x: x[1], reverse=True)

    kept = []
    for sym, sym_area in symbols_with_area:
        sx, sy, sw, sh = sym["bbox"]
        contained = False
        for kept_sym in kept:
            kx, ky, kw, kh = kept_sym["bbox"]
            ix1 = max(sx, kx)
            iy1 = max(sy, ky)
            ix2 = min(sx + sw, kx + kw)
            iy2 = min(sy + sh, ky + kh)
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                if sym_area > 0 and inter / sym_area > containment_thresh:
                    contained = True
                    break
        if not contained:
            kept.append(sym)

    removed = len(symbols) - len(kept)
    if removed > 0:
        print(f"    [filter_contained: removed {removed} inner symbols, kept {len(kept)} outer symbols]")
    return kept

def filter_small_symbols(symbols, params=None, min_short_multiplier=1.0, min_area_multiplier=3):
    """Remove symbols that are too small to be meaningful standalone symbols.

    Filters out:
      - Symbols whose shorter bbox dimension is below threshold (dots, dashes)
      - Symbols whose area is below threshold (specks, tiny marks)
    """
    if not symbols:
        return symbols

    if params is not None:
        min_short = params.get('leaf_min_short', 10) * min_short_multiplier
        min_area = params.get('min_contour_area', 15) * min_area_multiplier
    else:
        min_short = 15
        min_area = 120
        text_h = 35

    result = []
    for sym in symbols:
        x, y, w, h = sym["bbox"]
        short = min(w, h)
        area = w * h
        if short < min_short:
            continue
        if area < min_area:
            continue

        fill = sym.get("fill_ratio", 1.0)
        text_h = 35
        if h < text_h * 0.85 and w < text_h * 4.0 and fill > 0.45:
            continue

        result.append(sym)

    removed = len(symbols) - len(result)
    if removed > 0:
        print(f"    [filter_small: removed {removed} tiny symbols, kept {len(result)}]")
    return result

def remove_global_duplicates(tags_n_boxes, iou_thresh=0.40, containment_thresh=0.65):
    """v8 FIX: Smallest-first priority + containment rule.

    Old version sorted LARGEST first, so a box covering TWO symbols (from a
    bad double-template) would be accepted and then delete the two correct
    single-symbol boxes underneath it. Now:
      - Smaller boxes are accepted first (single-symbol detections win).
      - A box is a duplicate if IoU > iou_thresh OR if it mostly CONTAINS
        already-accepted boxes (intersection / smaller-area > containment_thresh)
        — which kills double-symbol boxes instead of the singles."""
    flat_boxes = []
    for group_id, boxes in tags_n_boxes.items():
        for (x, y, w, h) in boxes:
            flat_boxes.append((group_id, x, y, w, h, w * h))

    # Smallest first → single-symbol boxes take priority
    flat_boxes = sorted(flat_boxes, key=lambda b: b[5])

    accepted_boxes = []
    filtered_dict = {}

    for group_id, x, y, w, h, area in flat_boxes:
        is_duplicate = False
        contained_hits = 0

        for (ax, ay, aw, ah) in accepted_boxes:
            ix1 = max(x, ax)
            iy1 = max(y, ay)
            ix2 = min(x + w, ax + aw)
            iy2 = min(y + h, ay + ah)

            iw = max(0, ix2 - ix1)
            ih = max(0, iy2 - iy1)

            if iw > 0 and ih > 0:
                inter_area = iw * ih
                a_area = aw * ah
                union_area = area + a_area - inter_area

                if union_area > 0 and (inter_area / union_area) > iou_thresh:
                    is_duplicate = True
                    break

                # Containment: candidate swallows an accepted (smaller) box
                min_area = min(area, a_area)
                if min_area > 0 and (inter_area / min_area) > containment_thresh:
                    contained_hits += 1
                    if contained_hits >= 1 and area > a_area:
                        # Big box covering already-counted symbol(s) → reject
                        is_duplicate = True
                        break

        if not is_duplicate:
            accepted_boxes.append((x, y, w, h))
            if group_id not in filtered_dict:
                filtered_dict[group_id] = []
            filtered_dict[group_id].append((x, y, w, h))

    return filtered_dict


# ==========================================
# ENTRY POINTS
# ==========================================

def process_image(image_path, output_dir):
    path_obj = Path(image_path)
    if not path_obj.exists():
        print(f"ERROR: Image file not found: {image_path}")
        return None

    image_name = path_obj.stem
    print(f"Processing image: {image_name}")

    image_out_dir = os.path.join(output_dir, image_name)
    os.makedirs(image_out_dir, exist_ok=True)

    img_orig_bgr = cv2.imread(str(path_obj))
    if img_orig_bgr is None:
        print(f"ERROR: Failed to load image: {image_path}")
        return None

    raw_symbols, params, scale, binary = find_symbols(str(path_obj))
    raw_count = len(raw_symbols)

    merged_symbols = merge_close(raw_symbols, params)
    # v8: split back any box that swallowed two distinct symbols
    merged_symbols = split_multi_symbol_boxes(binary, merged_symbols, params)
    merged_symbols = filter_contained_symbols(merged_symbols)
    merged_symbols = filter_small_symbols(merged_symbols, params)
    print(f"  Detected raw structures: {raw_count} | Merged symbols: {len(merged_symbols)}")

    crops = extract_crops(img_orig_bgr, merged_symbols, SYMBOL_PAD, image_out_dir, image_name, scale=scale)
    draw_debug(img_orig_bgr, merged_symbols, image_name, image_out_dir, scale=scale)

    all_details = []
    for crop_info, sym in zip(crops, merged_symbols):
        detail = dict(crop_info)
        detail["bbox_original"] = list(remap_bbox(sym["bbox"], scale))
        detail["features"] = {k: v for k, v in sym.items()}
        all_details.append(detail)

    manifest = {
        "image_name": image_name,
        "source": str(path_obj),
        "normalization_scale": scale,
        "symbols_found": len(all_details),
        "symbols": all_details
    }

    manifest_path = os.path.join(image_out_dir, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"  => Process complete. Saved {len(all_details)} symbols to: {image_out_dir}")
    return manifest


def get_auto_counts(input_path):
    img_orig = cv2.imread(input_path)
    if img_orig is None:
        print("❌ Main image not found")
        return {}
    img_norm = img_orig
    norm_scale = 1
    # img_norm, norm_scale = normalize_image_size(img_orig)
    params = compute_adaptive_params(img_norm.shape)

    print("🔍 Scanning for schedules, tables, and note blocks...")
    detected_boxes = detect_major_boxes(img_norm, params)
    print(f"   Found {len(detected_boxes)} major structural box(es).")

    masked_img = mask_drawing_boxes(img_norm, detected_boxes, erosion_px=30)

    masked_path = "./output/masked_floor_plan.png"
    os.makedirs("./output", exist_ok=True)
    cv2.imwrite(masked_path, masked_img)

    try:
        shutil.rmtree(OUTPUT_DIR)
    except Exception:
        pass
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("🔍 Extracting candidate symbols with combined tree + connected-component search...")
    gray_masked = cv2.cvtColor(masked_img, cv2.COLOR_BGR2GRAY)
    _, binary_masked = cv2.threshold(gray_masked, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # ===== NEW: Auto-adjust before symbol search =====
    params = auto_adjust_size_thresholds(binary_masked, params)
    # ===== END NEW =====

    raw_symbols, params, _, binary = find_symbols(gray_masked, params)

    merged_symbols = merge_close(raw_symbols, params)
    # v8: split back any box that swallowed two distinct symbols —
    # this stops double-symbol templates from being created in the first place
    merged_symbols = split_multi_symbol_boxes(binary, merged_symbols, params)
    merged_symbols = filter_contained_symbols(merged_symbols)
    merged_symbols = filter_small_symbols(merged_symbols, params)
    extract_crops(masked_img, merged_symbols, SYMBOL_PAD, OUTPUT_DIR, "candidate", scale=1.0)

    templates = [os.path.join(OUTPUT_DIR, x) for x in os.listdir(OUTPUT_DIR) if x.endswith(".png")]
    # v8.1: shape-based duplicate removal (scale / padding / stroke-width /
    # speck tolerant) instead of the raw resize-hash deduplicate_templates
    templates, _dup_map = remove_duplicate_symbols(templates, delete_files=True)
    templates = filter_by_black_pixel_ratio(templates)

    raw_boxes = detect_symbols_ultra_fast(
        masked_path, templates, "./output/resultant.png",
        strict_thresh=0.70, main_scale=norm_scale
    )

    # v8: smallest-first dedup with containment rule — kills any remaining
    # double-symbol boxes in favor of the two single-symbol detections
    clean_boxes = remove_global_duplicates(raw_boxes, iou_thresh=0.40)

    final_filtered_boxes = filter_outlier_huge_boxes(clean_boxes, max_area_multiplier=10.0)

    return final_filtered_boxes

















# get_auto_counts('./output/remove_transparent.png')


# import cv2
# import numpy as np
# import time
# import os
#
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     if len(boxes) == 0:
#         return []
#
#     if boxes.dtype.kind == "i":
#         boxes = boxes.astype("float")
#
#     pick = []
#     x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
#     score = boxes[:, 4]
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#     idxs = np.argsort(score)
#
#     while len(idxs) > 0:
#         last = len(idxs) - 1
#         i = idxs[last]
#         pick.append(i)
#
#         xx1 = np.maximum(x1[i], x1[idxs[:last]])
#         yy1 = np.maximum(y1[i], y1[idxs[:last]])
#         xx2 = np.minimum(x2[i], x2[idxs[:last]])
#         yy2 = np.minimum(y2[i], y2[idxs[:last]])
#
#         w = np.maximum(0, xx2 - xx1 + 1)
#         h = np.maximum(0, yy2 - yy1 + 1)
#         overlap = (w * h) / area[idxs[:last]]
#
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))
#
#     return boxes[pick].astype("int")
#
#
# def isolate_composite_feature(tpl_img):
#     _, thresh = cv2.threshold(tpl_img, 127, 255, cv2.THRESH_BINARY_INV)
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#
#     h_img, w_img = tpl_img.shape
#     total_area = h_img * w_img
#     solid_parts = []
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         c_area = cv2.contourArea(c)
#         if c_area < total_area * 0.95 and c_area > total_area * 0.005:
#             roi = thresh[y:y+h, x:x+w]
#             non_zero = cv2.countNonZero(roi)
#             fill_ratio = non_zero / (w * h) if (w * h) > 0 else 0
#             if fill_ratio > 0.20:
#                 solid_parts.append((x, y, w, h))
#
#     if not solid_parts:
#         return tpl_img, (0, 0)
#
#     min_x, min_y = w_img, h_img
#     max_x, max_y = 0, 0
#     for (x, y, w, h) in solid_parts:
#         min_x, min_y = min(min_x, x), min(min_y, y)
#         max_x, max_y = max(max_x, x + w), max(max_y, y + h)
#
#     margin = 1
#     min_x, min_y = max(0, min_x - margin), max(0, min_y - margin)
#     max_x, max_y = min(w_img, max_x + margin), min(h_img, max_y + margin)
#
#     return tpl_img[min_y:max_y, min_x:max_x], (min_x, min_y)
#
#
# # ==========================================================
# # MAIN FUNCTION
# # ==========================================================
# def process_multiple_templates(main_img_path, template_paths, output_name="result.png"):
#     start_time = time.time()
#
#     main_img = cv2.imread(main_img_path, 0)
#     main_color = cv2.imread(main_img_path)
#
#     if main_img is None:
#         print("❌ Error loading main image.")
#         return {}
#
#     SCALE = 0.5
#     main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#     results = {}          # template -> bounding boxes
#     symbol_counts = {}    # template -> count
#
#     for tpl_path in template_paths:
#         tpl_name = os.path.basename(tpl_path)
#         clean_name = os.path.splitext(tpl_name)[0]
#
#         tpl_img = cv2.imread(tpl_path, 0)
#         if tpl_img is None:
#             symbol_counts[clean_name] = 0
#             continue
#
#         th, tw = tpl_img.shape
#         letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#         lx_off, ly_off = letter_offset
#         lh, lw = letter_tpl.shape
#
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
#
#         # ---------------- STAGE 1 ----------------
#         res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         mask = (res_small >= 0.60).astype(np.uint8)
#         num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
#
#         candidates = []
#         for i in range(1, num_labels):
#             x, y, w, h, _ = stats[i]
#             blob_res = res_small[y:y+h, x:x+w]
#             _, _, _, max_loc = cv2.minMaxLoc(blob_res)
#             orig_x = int((x + max_loc[0]) / SCALE)
#             orig_y = int((y + max_loc[1]) / SCALE)
#             candidates.append((orig_x, orig_y))
#
#         verified_boxes = []
#
#         # ---------------- STAGE 2 + 3 ----------------
#         for (cx, cy) in candidates:
#             anchor_margin = 6
#             ax, ay = max(0, cx - anchor_margin), max(0, cy - anchor_margin)
#             aw, ah = tw + 2*anchor_margin, th + 2*anchor_margin
#
#             if ax+aw > main_img.shape[1] or ay+ah > main_img.shape[0]:
#                 continue
#
#             roi_anchor = main_img[ay:ay+ah, ax:ax+aw]
#             res_anchor = cv2.matchTemplate(roi_anchor, tpl_img, cv2.TM_CCOEFF_NORMED)
#             _, anchor_val, _, anchor_loc = cv2.minMaxLoc(res_anchor)
#             if anchor_val < 0.65:
#                 continue
#
#             exact_x = ax + anchor_loc[0]
#             exact_y = ay + anchor_loc[1]
#
#             search_margin = 2
#             check_x = exact_x + lx_off - search_margin
#             check_y = exact_y + ly_off - search_margin
#             check_w = lw + 2*search_margin
#             check_h = lh + 2*search_margin
#
#             if check_x < 0 or check_y < 0 or check_x+check_w > main_img.shape[1] or check_y+check_h > main_img.shape[0]:
#                 continue
#
#             roi_letter = main_img[check_y:check_y+check_h, check_x:check_x+check_w]
#             res_letter = cv2.matchTemplate(roi_letter, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, letter_val, _, _ = cv2.minMaxLoc(res_letter)
#
#             if letter_val > 0.80:
#                 verified_boxes.append([exact_x, exact_y, exact_x+tw, exact_y+th, letter_val])
#
#         # ---------------- FINAL NMS ----------------
#         if len(verified_boxes) > 0:
#             verified_boxes = np.array(verified_boxes)
#             final_boxes = non_max_suppression(verified_boxes, 0.3)
#         else:
#             final_boxes = np.array([])
#
#         # SAVE RESULTS
#         results[clean_name] = final_boxes
#         symbol_counts[clean_name] = len(final_boxes)
#
#         # DRAW
#         for (x1, y1, x2, y2, _) in final_boxes:
#             cv2.rectangle(main_color, (x1, y1), (x2, y2), (0, 0, 255), 2)
#             cv2.putText(main_color, clean_name, (x1, y1-5),
#                         cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
#
#     cv2.imwrite(output_name, main_color)
#     print(f"✅ Done in {time.time() - start_time:.2f}s")
#
#     return symbol_counts, results
#
#
# templates = ['./output/final_symbols/' + x for x in os.listdir('./output/final_symbols')]
#
# symbol_counts, symbol_boxes = process_multiple_templates(
#     "./output/final_verified_output.png",
#     templates,
#     "./output/resultant.png"
# )
#
# print(symbol_counts)