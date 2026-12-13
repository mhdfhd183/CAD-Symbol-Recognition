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
# import os
# import shutil
#
# # --- CONFIGURATION ---
# INPUT_FILE = "./output/final_verified_output.png"
# OUTPUT_DIR = "./output/auto_counted_precise/"
# MATCH_CONFIDENCE = 0.80  # High confidence to distinguish B2 from B3
#
# # --- SETUP ---
# if os.path.exists(OUTPUT_DIR):
#     shutil.rmtree(OUTPUT_DIR)
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
#
# def auto_tune_parameters(img):
#     """
#     Calculates dimension filters based on image resolution.
#     """
#     h, w = img.shape[:2]
#     print(f"Image Resolution: {w}x{h}")
#
#     # Heuristics
#     min_dim_ratio = 0.005  # 0.5% of height
#     max_dim_ratio = 0.10  # 10% of height
#
#     params = {}
#     params['MIN_DIM'] = max(16, int(h * min_dim_ratio))
#     params['MAX_DIM'] = int(h * max_dim_ratio)
#     params['MIN_AREA'] = max(50, int((params['MIN_DIM'] ** 2) * 0.4))
#     params['MAX_AREA'] = int((params['MAX_DIM'] ** 2) * 0.9)
#
#     print(f"Auto-Tuned: Min Dim {params['MIN_DIM']}, Max Dim {params['MAX_DIM']}")
#     return params
#
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     """
#     Merges overlapping boxes. boxes = [[x1, y1, x2, y2, score, label_id], ...]
#     """
#     if len(boxes) == 0: return []
#
#     # Convert to float for division
#     boxes = np.array(boxes)
#     if boxes.dtype.kind == "i":
#         boxes = boxes.astype("float")
#
#     pick = []
#     x1 = boxes[:, 0]
#     y1 = boxes[:, 1]
#     x2 = boxes[:, 2]
#     y2 = boxes[:, 3]
#     score = boxes[:, 4]
#
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#
#     # Sort by score (confidence)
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
#
#         # Delete indices that overlap significantly
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))
#
#     return boxes[pick]
#
#
# def pad_and_resize(img, size=64):
#     """
#     Normalize shape for Clustering (Stage 1 only).
#     """
#     h, w = img.shape
#     if h == w:
#         padded = img
#     elif w > h:
#         top = (w - h) // 2
#         bottom = w - h - top
#         padded = cv2.copyMakeBorder(img, top, bottom, 0, 0, cv2.BORDER_CONSTANT, value=255)
#     else:
#         left = (h - w) // 2
#         right = h - w - left
#         padded = cv2.copyMakeBorder(img, 0, 0, left, right, cv2.BORDER_CONSTANT, value=255)
#
#     resized = cv2.resize(padded, (size, size), interpolation=cv2.INTER_AREA)
#     return resized
#
#
# def get_unique_templates(gray_img, params):
#     """
#     Stage 1: Discovery.
#     Finds contours, clusters them, and returns ONE best exemplar per cluster.
#     """
#     print("Stage 1: Discovering Symbol Types...")
#
#     # Threshold
#     thresh = cv2.adaptiveThreshold(gray_img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 11, 2)
#
#     # Find Contours
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     candidates = []
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = cv2.contourArea(c)
#
#         if w < params['MIN_DIM'] or h < params['MIN_DIM']: continue
#         if w > params['MAX_DIM'] or h > params['MAX_DIM']: continue
#         if area < params['MIN_AREA'] or area > params['MAX_AREA']: continue
#
#         # Extract ROI (from grayscale, not threshold)
#         roi = gray_img[y:y + h, x:x + w]
#
#         # Create Signature for clustering
#         sig = pad_and_resize(roi)
#         # Binarize signature for simple correlation
#         _, sig = cv2.threshold(sig, 127, 255, cv2.THRESH_BINARY)
#
#         candidates.append({'roi': roi, 'sig': sig, 'rect': (x, y, w, h)})
#
#     # Sort by area
#     candidates.sort(key=lambda x: x['rect'][2] * x['rect'][3], reverse=True)
#
#     unique_templates = []
#
#     # Simple Greedy Clustering
#     for cand in candidates:
#         sig = cand['sig']
#         found = False
#
#         for template in unique_templates:
#             # Fast check: Match signature
#             res = cv2.matchTemplate(sig, template['sig'], cv2.TM_CCOEFF_NORMED)
#             if res[0][0] > 0.80:  # 85% similar shape
#                 template['count'] += 1
#                 found = True
#                 break
#
#         if not found:
#             # Add as new unique type
#             # We save the original ROI as the Master Template
#             unique_templates.append({
#                 'sig': sig,
#                 'roi': cand['roi'],  # Real image for matching
#                 'count': 1
#             })
#
#     # Filter out rare noise (must appear at least 3 times to be a valid symbol)
#     valid_templates = [t for t in unique_templates if t['count'] >= 3]
#
#     print(f"Found {len(valid_templates)} unique symbol types to search for.")
#
#     # Save templates to disk for debug
#     for i, t in enumerate(valid_templates):
#         cv2.imwrite(os.path.join(OUTPUT_DIR, f"Template_{i}.png"), t['roi'])
#
#     return valid_templates
#
#
# def scan_image_with_templates(main_img_gray, templates):
#     """
#     Stage 2: Accurate Counting.
#     Rotates every template 4 times and scans the whole image.
#     """
#     print("Stage 2: Scanning Image for Precise Matches...")
#
#     all_detections = []  # [x1, y1, x2, y2, score, type_id]
#
#     for type_id, tpl_data in enumerate(templates):
#         template_orig = tpl_data['roi']
#
#         # Create 4 Rotations of the template
#         rotations = [template_orig]
#         curr = template_orig
#         for _ in range(3):
#             curr = cv2.rotate(curr, cv2.ROTATE_90_CLOCKWISE)
#             rotations.append(curr)
#
#         # Scan image with each rotation
#         best_type_matches = []
#
#         for rot_idx, tpl in enumerate(rotations):
#             h, w = tpl.shape
#
#             # Match Template
#             res = cv2.matchTemplate(main_img_gray, tpl, cv2.TM_CCOEFF_NORMED)
#
#             # Find all locations above threshold
#             locs = np.where(res >= MATCH_CONFIDENCE)
#
#             # Add to list
#             for pt in zip(*locs[::-1]):  # pt is (x, y)
#                 score = res[pt[1], pt[0]]
#                 # Format: x1, y1, x2, y2, score, type_id
#                 all_detections.append([pt[0], pt[1], pt[0] + w, pt[1] + h, score, type_id])
#
#         print(f"Scanned Template {type_id}...", end='\r')
#
#     print("\nApplying Non-Max Suppression...")
#
#     # Filter overlapping boxes
#     # We prioritize higher correlation scores
#     final_boxes = non_max_suppression(all_detections, overlapThresh=0.3)
#
#     return final_boxes
#
#
# def main_hybrid(image_path):
#     print(f"Reading: {image_path}")
#     img = cv2.imread(image_path)
#     if img is None:
#         print("Error: Image not found.")
#         return
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 1. Parameter Tuning
#     params = auto_tune_parameters(gray)
#
#     # 2. Discovery Phase (Find what to look for)
#     templates = get_unique_templates(gray, params)
#
#     if not templates:
#         print("No repeating symbols found.")
#         return
#
#     # 3. Scanning Phase (Look everywhere)
#     # This returns [x1, y1, x2, y2, score, type_id]
#     detections = scan_image_with_templates(gray, templates)
#
#     # 4. Group results by Type ID for counting
#     counts = {}
#     vis_img = img.copy()
#
#     # Colors for visualization
#     colors = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255), (255, 0, 255), (255, 255, 0)]
#
#     for detection in detections:
#         x1, y1, x2, y2, score, type_id = detection
#         type_id = int(type_id)
#
#         if type_id not in counts: counts[type_id] = 0
#         counts[type_id] += 1
#
#         # Draw
#         color = colors[type_id % len(colors)]
#         cv2.rectangle(vis_img, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
#         cv2.putText(vis_img, f"T{type_id}", (int(x1), int(y1) - 5),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
#
#     print("\n" + "=" * 30)
#     print("FINAL COUNTS:")
#     print("=" * 30)
#
#     # Sort by count
#     sorted_counts = sorted(counts.items(), key=lambda x: x[1], reverse=True)
#
#     for type_id, count in sorted_counts:
#         print(f"Type {type_id}: {count} instances")
#
#     out_file = os.path.join(OUTPUT_DIR, "hybrid_result.png")
#     cv2.imwrite(out_file, vis_img)
#     print(f"Done! Saved to {out_file}")
#
#
# if __name__ == "__main__":
#     main_hybrid(INPUT_FILE)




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





# import cv2
# import numpy as np
# import random
#
#
# # ==========================================
# # PART 1: YOUR ORIGINAL HIGH-ACCURACY LOGIC
# # ==========================================
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     """ Standard Non-Maximum Suppression from your original script """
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
# def isolate_composite_feature(tpl_img):
#     """ Your original robust feature extraction """
#     # Handle case if image is already binary or empty
#     if tpl_img is None or tpl_img.size == 0: return tpl_img, (0, 0)
#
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
#             roi = thresh[y:y + h, x:x + w]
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
#         min_x = min(min_x, x)
#         min_y = min(min_y, y)
#         max_x = max(max_x, x + w)
#         max_y = max(max_y, y + h)
#
#     margin = 1
#     min_x = max(0, min_x - margin)
#     min_y = max(0, min_y - margin)
#     max_x = min(w_img, max_x + margin)
#     max_y = min(h_img, max_y + margin)
#
#     crop = tpl_img[min_y:max_y, min_x:max_x]
#     return crop, (min_x, min_y)
#
#
# def detect_single_template_global(main_img, tpl_img):
#     """
#     Adapted from your detect_and_verify.
#     Takes image arrays instead of paths. Returns boxes.
#     """
#     # 1. Isolate Feature
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape
#     th, tw = tpl_img.shape
#
#     if lh < 5 or lw < 5: return []  # Too small to be a symbol
#
#     # 2. Stage 1: Broad Search
#     res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
#     broad_thresh = 0.65
#     locs = np.where(res >= broad_thresh)
#     candidates = list(zip(*locs[::-1]))
#
#     if not candidates: return []
#
#     verified_boxes = []
#
#     # 3. Stage 2: Strict Verification
#     for (x, y) in candidates:
#         search_margin = 2
#         check_x = x + lx_off - search_margin
#         check_y = y + ly_off - search_margin
#         check_w = lw + (search_margin * 2)
#         check_h = lh + (search_margin * 2)
#
#         if check_x < 0 or check_y < 0 or (check_x + check_w) > main_img.shape[1] or (check_y + check_h) > \
#                 main_img.shape[0]:
#             continue
#
#         roi = main_img[check_y:check_y + check_h, check_x:check_x + check_w]
#
#         try:
#             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, _ = cv2.minMaxLoc(res_letter)
#
#             if max_val > 0.80:
#                 verified_boxes.append([x, y, x + tw, y + th, max_val])
#         except:
#             continue
#
#     # 4. NMS
#     if not verified_boxes: return []
#     verified_boxes = np.array(verified_boxes)
#     final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#
#     return final_boxes
#
#
# # ==========================================
# # PART 2: AUTOMATED TEMPLATE DISCOVERY
# # ==========================================
#
# def are_templates_same(img1, img2):
#     """
#     Checks if two candidate templates are the same.
#     Unlike the previous script, this DOES NOT resize to 32x32.
#     It resizes the larger one to match the smaller one slightly
#     to preserve aspect ratio, then runs matchTemplate.
#     """
#     h1, w1 = img1.shape
#     h2, w2 = img2.shape
#
#     # 1. Check Aspect Ratio (Prevent matching "I" with "-")
#     asp1 = w1 / h1
#     asp2 = w2 / h2
#     if abs(asp1 - asp2) > 0.3: return False
#
#     # 2. Resize img2 to match img1 for comparison
#     try:
#         img2_resized = cv2.resize(img2, (w1, h1))
#     except:
#         return False
#
#     # 3. Strict Match
#     res = cv2.matchTemplate(img1, img2_resized, cv2.TM_CCOEFF_NORMED)
#     _, max_val, _, _ = cv2.minMaxLoc(res)
#
#     # If they are 90% similar, they are the same symbol
#     return max_val > 0.90
#
#
# def find_unique_templates(main_img_gray):
#     """
#     Scans the image for contours to find candidate templates.
#     Groups them so we don't have duplicates.
#     """
#     print("Scanning for unique symbols...")
#     _, thresh = cv2.threshold(main_img_gray, 127, 255, cv2.THRESH_BINARY_INV)
#
#     # Use RETR_EXTERNAL to get top-level symbols, or RETR_CCOMP
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     unique_templates = []
#
#     # Sort contours by x-coordinate (optional, just keeps order tidy)
#     cnts = sorted(cnts, key=lambda c: cv2.boundingRect(c)[0])
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = w * h
#
#         # Filter Noise/Frames
#         if area < 100 or area > (main_img_gray.shape[0] * main_img_gray.shape[1] * 0.1):
#             continue
#
#         # Extract ROI
#         roi = main_img_gray[y:y + h, x:x + w]
#
#         # Clean the ROI using your isolation logic immediately
#         # This ensures we compare the 'meat' of the symbol, not the whitespace
#         clean_roi, _ = isolate_composite_feature(roi)
#
#         if clean_roi.shape[0] < 5 or clean_roi.shape[1] < 5:
#             continue
#
#         # Check if this cleaned ROI is already in our unique list
#         is_new = True
#         for existing in unique_templates:
#             if are_templates_same(clean_roi, existing):
#                 is_new = False
#                 break
#
#         if is_new:
#             unique_templates.append(clean_roi)
#
#     print(f"Discovery Phase: Found {len(unique_templates)} unique templates.")
#     return unique_templates
#
#
# # ==========================================
# # PART 3: MAIN EXECUTION
# # ==========================================
#
# def auto_process_image(image_path, output_path="final_auto_result.png"):
#     # 1. Load Image
#     main_img = cv2.imread(image_path, 0)
#     main_img_color = cv2.imread(image_path)
#
#     if main_img is None:
#         print("Error loading image")
#         return
#
#     # 2. Discover Unique Symbols
#     templates = find_unique_templates(main_img)
#
#     total_detections = 0
#
#     # 3. Run Global Detection for each Unique Template
#     print("Starting Global Detection (High Accuracy)...")
#
#     for i, tpl in enumerate(templates):
#         # Run your original robust detection logic
#         boxes = detect_single_template_global(main_img, tpl)
#
#         count = len(boxes)
#         if count == 0: continue
#
#         total_detections += count
#         print(f"Symbol ID {i}: Found {count} occurrences.")
#
#         # Generate random color for this symbol
#         color = (random.randint(0, 200), random.randint(0, 200), random.randint(0, 200))
#
#         # Draw boxes
#         for (x1, y1, x2, y2, score) in boxes:
#             cv2.rectangle(main_img_color, (x1, y1), (x2, y2), color, 2)
#             # Label
#             label = f"ID:{i}"
#             cv2.putText(main_img_color, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
#
#     print(f"Done. Total symbols: {total_detections}")
#     cv2.imwrite('./output/'+output_path, main_img_color)
#     print(f"Result saved to {output_path}")
#
#
# if __name__ == "__main__":
#     # Point this to your image
#     auto_process_image("./output/final_verified_output.png")




# import cv2
# import numpy as np
# import random
# import gc  # Garbage Collector for memory management
#
# # ==========================================
# # CONFIGURATION
# # ==========================================
# # Downscale factor for the fast scan (0.5 = 50% size).
# # This reduces the search area by 75%, making it 4x-10x faster.
# SEARCH_SCALE = 0.30
#
# # Filter out noise (tiny dots) and huge things (frames/tables)
# MIN_TEMPLATE_AREA = 300
# MAX_TEMPLATE_AREA = 15000
#
#
# # ==========================================
# # PART 1: YOUR ORIGINAL HIGH-ACCURACY LOGIC
# # ==========================================
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     """ Standard Non-Maximum Suppression from your original script """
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
# def isolate_composite_feature(tpl_img):
#     """ Your original robust feature extraction """
#     if tpl_img is None or tpl_img.size == 0: return tpl_img, (0, 0)
#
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
#             roi = thresh[y:y + h, x:x + w]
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
#         min_x = min(min_x, x)
#         min_y = min(min_y, y)
#         max_x = max(max_x, x + w)
#         max_y = max(max_y, y + h)
#
#     margin = 1
#     min_x = max(0, min_x - margin)
#     min_y = max(0, min_y - margin)
#     max_x = min(w_img, max_x + margin)
#     max_y = min(h_img, max_y + margin)
#
#     crop = tpl_img[min_y:max_y, min_x:max_x]
#     return crop, (min_x, min_y)
#
#
# # ==========================================
# # PART 2: OPTIMIZED SEARCH LOGIC (Coarse-to-Fine)
# # ==========================================
#
# # def detect_single_template_optimized(main_img_full, main_img_small, tpl_img):
# #     """
# #     1. Resizes template to match the small cached background.
# #     2. Scans quickly.
# #     3. Maps results back to the full image.
# #     4. Runs YOUR ORIGINAL High-Accuracy Logic only on the candidates.
# #     """
# #     # Prepare the High-Accuracy Template (from your original code)
# #     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
# #     lx_off, ly_off = letter_offset
# #     lh, lw = letter_tpl.shape
# #     th, tw = tpl_img.shape
# #
# #     if lh < 5 or lw < 5: return []
# #
# #     # --- STAGE 1: COARSE SEARCH (On Small Image) ---
# #     # Resize template to 50% to match the main_img_small
# #     try:
# #         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE)
# #     except:
# #         return []
# #
# #     # If template is too small after resizing, skip resizing and scan full (rare case)
# #     if tpl_small.shape[0] < 8 or tpl_small.shape[1] < 8:
# #         # Fallback to full scan if symbol is tiny
# #         res = cv2.matchTemplate(main_img_full, tpl_img, cv2.TM_CCOEFF_NORMED)
# #         locs = np.where(res >= 0.65)
# #         candidates = list(zip(*locs[::-1]))
# #     else:
# #         # Fast Scan
# #         res = cv2.matchTemplate(main_img_small, tpl_small, cv2.TM_CCOEFF_NORMED)
# #         # Use slightly lower threshold for low-res scan to ensure we don't miss anything
# #         locs = np.where(res >= 0.60)
# #         small_candidates = list(zip(*locs[::-1]))
# #
# #         # Map coordinates back to full size
# #         candidates = []
# #         for (sx, sy) in small_candidates:
# #             big_x = int(sx / SEARCH_SCALE)
# #             big_y = int(sy / SEARCH_SCALE)
# #             candidates.append((big_x, big_y))
# #
# #     if not candidates: return []
# #
# #     verified_boxes = []
# #
# #     # --- STAGE 2: STRICT VERIFICATION (Your Original Logic) ---
# #     # We only verify the specific spots found in Stage 1
# #     for (x, y) in candidates:
# #         search_margin = 4  # Increased slightly to account for resizing rounding errors
# #         check_x = x + lx_off - search_margin
# #         check_y = y + ly_off - search_margin
# #         check_w = lw + (search_margin * 2)
# #         check_h = lh + (search_margin * 2)
# #
# #         # Boundary checks
# #         if check_x < 0 or check_y < 0: continue
# #         if (check_x + check_w) > main_img_full.shape[1]: continue
# #         if (check_y + check_h) > main_img_full.shape[0]: continue
# #
# #         # Crop the ROI from the FULL HIGH-RES image
# #         roi = main_img_full[check_y:check_y + check_h, check_x:check_x + check_w]
# #
# #         try:
# #             # The High Accuracy Match
# #             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
# #             _, max_val, _, _ = cv2.minMaxLoc(res_letter)
# #
# #             if max_val > 0.80:
# #                 verified_boxes.append([x, y, x + tw, y + th, max_val])
# #         except:
# #             continue
# #
# #     if not verified_boxes: return []
# #     verified_boxes = np.array(verified_boxes)
# #     return non_max_suppression(verified_boxes, overlapThresh=0.3)
#
#
# def detect_single_template_optimized(main_img_full, main_img_small, tpl_img):
#     """
#     Updated Logic:
#     1. Finds the 'Ink' (solid part) match.
#     2. Calculates where the 'Original Template' (with whitespace) would be.
#     3. Adds a generous 20% + 5px padding to ensure the box covers the complete symbol.
#     """
#     # 1. Extract the 'Ink' from the template
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape  # Dimensions of the 'Ink'
#     th, tw = tpl_img.shape  # Dimensions of the Original Template
#
#     if lh < 5 or lw < 5: return []
#
#     # --- STAGE 1: COARSE SEARCH (On Small Image) ---
#     try:
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE)
#     except:
#         return []
#
#     # If template is tiny, scan full image
#     if tpl_small.shape[0] < 8 or tpl_small.shape[1] < 8:
#         res = cv2.matchTemplate(main_img_full, tpl_img, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.65)
#         candidates = list(zip(*locs[::-1]))
#         use_small = False
#     else:
#         # Fast Scan
#         res = cv2.matchTemplate(main_img_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.60)
#         small_candidates = list(zip(*locs[::-1]))
#
#         # Map back to full scale
#         candidates = []
#         for (sx, sy) in small_candidates:
#             big_x = int(sx / SEARCH_SCALE)
#             big_y = int(sy / SEARCH_SCALE)
#             candidates.append((big_x, big_y))
#         use_small = True
#
#     if not candidates: return []
#
#     verified_boxes = []
#
#     # --- STAGE 2: STRICT VERIFICATION ---
#     for (cx, cy) in candidates:
#         # Define search area
#         search_margin = 6  # Pixel margin for search
#
#         # We search specifically for the 'Ink' part
#         # cx, cy is the top-left of the ORIGINAL template candidate
#         # We shift to find where the INK should be
#         est_ink_x = cx + lx_off
#         est_ink_y = cy + ly_off
#
#         check_x = est_ink_x - search_margin
#         check_y = est_ink_y - search_margin
#         check_w = lw + (search_margin * 2)
#         check_h = lh + (search_margin * 2)
#
#         # Boundary checks
#         if check_x < 0 or check_y < 0: continue
#         if (check_x + check_w) > main_img_full.shape[1]: continue
#         if (check_y + check_h) > main_img_full.shape[0]: continue
#
#         roi = main_img_full[check_y:check_y + check_h, check_x:check_x + check_w]
#
#         try:
#             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_letter)
#
#             if max_val > 0.80:
#                 # --- FIX: EXACT BOX RECONSTRUCTION ---
#
#                 # 1. Find exact absolute coordinates of the INK match
#                 # check_x/y is the top-left of the ROI
#                 # max_loc is the match position INSIDE the ROI
#                 found_ink_x = check_x + max_loc[0]
#                 found_ink_y = check_y + max_loc[1]
#
#                 # 2. Calculate where the ORIGINAL template starts
#                 # We subtract the offset (whitespace) we removed earlier
#                 orig_x = found_ink_x - lx_off
#                 orig_y = found_ink_y - ly_off
#
#                 # 3. Add Generous Padding (20% + 5px)
#                 # This ensures the box is visually larger than the symbol
#                 pad_w = int(tw * 0.20) + 5
#                 pad_h = int(th * 0.20) + 5
#
#                 x1 = max(0, int(orig_x - pad_w))
#                 y1 = max(0, int(orig_y - pad_h))
#                 x2 = min(main_img_full.shape[1], int(orig_x + tw + pad_w))
#                 y2 = min(main_img_full.shape[0], int(orig_y + th + pad_h))
#
#                 verified_boxes.append([x1, y1, x2, y2, max_val])
#         except:
#             continue
#
#     if not verified_boxes: return []
#     verified_boxes = np.array(verified_boxes)
#     return non_max_suppression(verified_boxes, overlapThresh=0.3)
#
# # ==========================================
# # PART 3: OPTIMIZED DISCOVERY (Filters Junk)
# # ==========================================
#
# def are_templates_same(img1, img2):
#     h1, w1 = img1.shape
#     h2, w2 = img2.shape
#
#     # Fast Filter: Area Difference
#     area1 = h1 * w1
#     area2 = h2 * w2
#     if abs(area1 - area2) / max(area1, area2) > 0.25: return False
#
#     # Fast Filter: Aspect Ratio
#     asp1 = w1 / h1
#     asp2 = w2 / h2
#     if abs(asp1 - asp2) > 0.25: return False
#
#     try:
#         img2_resized = cv2.resize(img2, (w1, h1))
#         res = cv2.matchTemplate(img1, img2_resized, cv2.TM_CCOEFF_NORMED)
#         _, max_val, _, _ = cv2.minMaxLoc(res)
#         return max_val > 0.90
#     except:
#         return False
#
#
# def find_unique_templates(main_img_gray):
#     print("Scanning for meaningful unique symbols...")
#     _, thresh = cv2.threshold(main_img_gray, 127, 255, cv2.THRESH_BINARY_INV)
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     unique_templates = []
#
#     # Sort by area so we process large important symbols first
#     cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = w * h
#         aspect = w / float(h)
#
#         # --- KEY OPTIMIZATION: Filter out junk ---
#         if area < MIN_TEMPLATE_AREA: continue  # Too small (noise/text periods)
#         if area > MAX_TEMPLATE_AREA: continue  # Too big (frames/tables)
#         if aspect > 6 or aspect < 0.15: continue  # Too skinny (grid lines)
#
#         roi = main_img_gray[y:y + h, x:x + w]
#         clean_roi, _ = isolate_composite_feature(roi)
#
#         if clean_roi.shape[0] < 5 or clean_roi.shape[1] < 5:
#             continue
#
#         is_new = True
#         for existing in unique_templates:
#             if are_templates_same(clean_roi, existing):
#                 is_new = False
#                 break
#
#         if is_new:
#             unique_templates.append(clean_roi)
#             # Safety limit to prevent memory crash if image is noisy
#             if len(unique_templates) > 80:
#                 print("Note: Reached limit of 80 unique templates. Proceeding...")
#                 break
#
#     print(f"Discovery Phase: Found {len(unique_templates)} distinct templates.")
#     return unique_templates
#
#
# # ==========================================
# # PART 4: MAIN EXECUTION
# # ==========================================
#
# def auto_process_image(image_path, output_path="final_auto_result.png"):
#     print("1. Loading Image...")
#     # Load Grayscale for processing
#     main_img = cv2.imread(image_path, 0)
#
#     if main_img is None:
#         print("Error loading image")
#         return
#
#     # Create cached small image for fast scanning (RESIZE ONCE)
#     h, w = main_img.shape
#     print(f"2. Creating detection cache ({int(w * SEARCH_SCALE)}x{int(h * SEARCH_SCALE)})...")
#     main_img_small = cv2.resize(main_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE, interpolation=cv2.INTER_NEAREST)
#
#     # 3. Discover Unique Symbols
#     templates = find_unique_templates(main_img)
#
#     total_detections = 0
#
#     # Load color image ONLY when needed for drawing to save RAM
#     main_img_color = cv2.imread(image_path)
#
#     print("3. Starting Optimized Global Detection...")
#
#     for i, tpl in enumerate(templates):
#         # Call the optimized function
#         boxes = detect_single_template_optimized(main_img, main_img_small, tpl)
#
#         count = len(boxes)
#         if count == 0:
#             # Garbage collect to free memory
#             del boxes
#             continue
#
#         total_detections += count
#         print(f"   Symbol ID {i}: Found {count} occurrences.")
#
#         # Draw
#         color = (random.randint(0, 200), random.randint(0, 200), random.randint(0, 200))
#         for (x1, y1, x2, y2, score) in boxes:
#             cv2.rectangle(main_img_color, (x1, y1), (x2, y2), color, 2)
#             cv2.putText(main_img_color, f"ID:{i}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
#
#         # Explicitly free memory
#         del boxes
#         gc.collect()
#
#     print(f"Done. Total symbols: {total_detections}")
#     cv2.imwrite('./output/' + output_path, main_img_color)
#     print(f"Result saved to {output_path}")
#
#
# if __name__ == "__main__":
#     auto_process_image("./output/final_verified_output.png")





# import cv2
# import numpy as np
# import random
# import gc
#
# # ==========================================
# # CONFIGURATION
# # ==========================================
# SEARCH_SCALE = 0.5  # 50% scale for speed
# MIN_TEMPLATE_AREA = 400  # Filters out small text/noise
# MAX_TEMPLATE_AREA = 10000
# MIN_DIMENSION = 20  # Minimum width/height in pixels
#
#
# # ==========================================
# # PART 1: HELPER FUNCTIONS
# # ==========================================
#
# def non_max_suppression_global(boxes, overlapThresh=0.3):
#     """ Standard NMS to merge overlapping boxes """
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
# def isolate_composite_feature(tpl_img):
#     """ Extracts the ink (solid pixels) and calculates the offset """
#     if tpl_img is None or tpl_img.size == 0: return tpl_img, (0, 0)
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
#             roi = thresh[y:y + h, x:x + w]
#             non_zero = cv2.countNonZero(roi)
#             if non_zero > 0:
#                 solid_parts.append((x, y, w, h))
#
#     if not solid_parts: return tpl_img, (0, 0)
#
#     min_x, min_y = w_img, h_img
#     max_x, max_y = 0, 0
#     for (x, y, w, h) in solid_parts:
#         min_x = min(min_x, x)
#         min_y = min(min_y, y)
#         max_x = max(max_x, x + w)
#         max_y = max(max_y, y + h)
#
#     # Returns: Cropped Image, (Left_Offset, Top_Offset)
#     return tpl_img[min_y:max_y, min_x:max_x], (min_x, min_y)
#
#
# # ==========================================
# # PART 2: DETECTION LOGIC (Fixed Coordinate Math)
# # ==========================================
#
# def detect_single_template_optimized(main_img_full, main_img_small, tpl_img):
#     # 1. Isolate the 'Ink'
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape  # Size of the INK
#     th, tw = tpl_img.shape  # Size of the ORIGINAL SYMBOL (with whitespace)
#
#     if lh < 5 or lw < 5: return []
#
#     # --- STAGE 1: COARSE SEARCH ---
#     try:
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE)
#     except:
#         return []
#
#     if tpl_small.shape[0] < 8 or tpl_small.shape[1] < 8:
#         # Fallback to full search
#         res = cv2.matchTemplate(main_img_full, tpl_img, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.70)
#         candidates = list(zip(*locs[::-1]))
#         use_small = False
#     else:
#         # Fast Search
#         res = cv2.matchTemplate(main_img_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.65)
#         small_candidates = list(zip(*locs[::-1]))
#
#         candidates = []
#         for (sx, sy) in small_candidates:
#             big_x = int(sx / SEARCH_SCALE)
#             big_y = int(sy / SEARCH_SCALE)
#             candidates.append((big_x, big_y))
#         use_small = True
#
#     if not candidates: return []
#
#     verified_boxes = []
#
#     # --- STAGE 2: STRICT VERIFICATION ---
#     for (cx, cy) in candidates:
#         search_margin = 6
#
#         # We are looking for the INK, so we adjust the search area
#         # based on where the ink is inside the template.
#         est_ink_x = cx + lx_off
#         est_ink_y = cy + ly_off
#
#         check_x = est_ink_x - search_margin
#         check_y = est_ink_y - search_margin
#         check_w = lw + (search_margin * 2)
#         check_h = lh + (search_margin * 2)
#
#         if check_x < 0 or check_y < 0: continue
#         if (check_x + check_w) > main_img_full.shape[1]: continue
#         if (check_y + check_h) > main_img_full.shape[0]: continue
#
#         roi = main_img_full[check_y:check_y + check_h, check_x:check_x + check_w]
#
#         try:
#             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_letter)
#
#             if max_val > 0.80:
#                 # --- FIX: OFFSET SUBTRACTION METHOD ---
#                 # 1. Exact location of the INK top-left in the Full Image
#                 found_ink_x = check_x + max_loc[0]
#                 found_ink_y = check_y + max_loc[1]
#
#                 # 2. Reconstruct the ORIGINAL Template Top-Left
#                 # We subtract the offset (whitespace) that we know existed in the original template
#                 orig_x = found_ink_x - lx_off
#                 orig_y = found_ink_y - ly_off
#
#                 # 3. Apply Padding to the ORIGINAL Template dimensions (tw, th)
#                 # This ensures the box covers the full discovered area + a little extra
#                 padding = 4
#
#                 x1 = max(0, int(orig_x - padding))
#                 y1 = max(0, int(orig_y - padding))
#                 x2 = min(main_img_full.shape[1], int(orig_x + tw + padding))
#                 y2 = min(main_img_full.shape[0], int(orig_y + th + padding))
#
#                 verified_boxes.append([x1, y1, x2, y2, max_val])
#         except:
#             continue
#
#     return verified_boxes
#
#
# # ==========================================
# # PART 3: DISCOVERY
# # ==========================================
#
# def are_templates_same(img1, img2):
#     h1, w1 = img1.shape
#     h2, w2 = img2.shape
#
#     # Area Check
#     if abs((h1 * w1) - (h2 * w2)) / max(h1 * w1, h2 * w2) > 0.20: return False
#
#     # Aspect Ratio Check
#     asp1 = w1 / h1
#     asp2 = w2 / h2
#     if abs(asp1 - asp2) > 0.20: return False
#
#     try:
#         img2_resized = cv2.resize(img2, (w1, h1))
#         res = cv2.matchTemplate(img1, img2_resized, cv2.TM_CCOEFF_NORMED)
#         return res[0][0] > 0.90
#     except:
#         return False
#
#
# def find_unique_templates(main_img_gray):
#     print("Scanning for unique symbols...")
#     _, thresh = cv2.threshold(main_img_gray, 127, 255, cv2.THRESH_BINARY_INV)
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     unique_templates = []
#     cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = w * h
#         aspect = w / float(h)
#
#         if area < MIN_TEMPLATE_AREA: continue
#         if area > MAX_TEMPLATE_AREA: continue
#         if w < MIN_DIMENSION and h < MIN_DIMENSION: continue
#         if aspect > 5 or aspect < 0.2: continue
#
#         roi = main_img_gray[y:y + h, x:x + w]
#         clean_roi, _ = isolate_composite_feature(roi)
#
#         if clean_roi.shape[0] < 5 or clean_roi.shape[1] < 5: continue
#
#         is_new = True
#         for existing in unique_templates:
#             if are_templates_same(clean_roi, existing):
#                 is_new = False
#                 break
#
#         if is_new:
#             unique_templates.append(clean_roi)
#             if len(unique_templates) > 60:
#                 break
#
#     print(f"Discovery Phase: Found {len(unique_templates)} templates.")
#     return unique_templates
#
#
# # ==========================================
# # PART 4: EXECUTION
# # ==========================================
#
# def auto_process_image(image_path, output_path="final_result.png"):
#     print("1. Loading Image...")
#     main_img = cv2.imread(image_path, 0)
#     if main_img is None: return
#
#     # Cache small image
#     h, w = main_img.shape
#     main_img_small = cv2.resize(main_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE, interpolation=cv2.INTER_NEAREST)
#
#     # Discovery
#     templates = find_unique_templates(main_img)
#
#     master_detections = []
#
#     print("2. Running Detection...")
#     for i, tpl in enumerate(templates):
#         boxes = detect_single_template_optimized(main_img, main_img_small, tpl)
#         if boxes:
#             for b in boxes:
#                 master_detections.append(b + [i])
#         gc.collect()
#
#     print(f"3. Processing {len(master_detections)} total candidates...")
#
#     if len(master_detections) > 0:
#         master_array = np.array(master_detections)
#         final_boxes = non_max_suppression_global(master_array, overlapThresh=0.3)
#
#         print(f"   Global NMS reduced to {len(final_boxes)} unique objects.")
#
#         main_img_color = cv2.imread(image_path)
#         colors = {}
#
#         for (x1, y1, x2, y2, score, t_id) in final_boxes:
#             t_id = int(t_id)
#             if t_id not in colors:
#                 colors[t_id] = (random.randint(0, 180), random.randint(0, 180), random.randint(0, 180))
#
#             # Draw rectangle (Thickness 2)
#             cv2.rectangle(main_img_color, (x1, y1), (x2, y2), colors[t_id], 2)
#             cv2.putText(main_img_color, f"ID:{t_id}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, colors[t_id], 1)
#
#         cv2.imwrite('./output/' + output_path, main_img_color)
#         print(f"Result saved to {output_path}")
#     else:
#         print("No detections found.")
#
#
# if __name__ == "__main__":
#     auto_process_image("./output/remove_transparent.png")






# import cv2
# import numpy as np
# import random
# import gc
#
# # ==========================================
# # CONFIGURATION
# # ==========================================
# SEARCH_SCALE = 0.5  # 50% scale for speed
# MIN_TEMPLATE_AREA = 350  # Slightly lower to catch fainter symbols
# MAX_TEMPLATE_AREA = 20000
# MIN_DIMENSION = 16  # Lowered slightly for thin lines
#
#
# # ==========================================
# # PART 0: NEW PREPROCESSING FUNCTIONS
# # ==========================================
#
# def preprocess_image_robust(img):
#     """
#     Standardizes image contrast.
#     Makes faint lines black and grey backgrounds white.
#     """
#     # 1. Normalize lighting (Contrast stretching)
#     norm_img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX)
#
#     # 2. Adaptive Thresholding (The magic fix for blueprints)
#     # Instead of a fixed '127', this looks at the nearest 21 pixels to decide
#     # if a pixel is ink or background.
#     thresh = cv2.adaptiveThreshold(
#         norm_img, 255,
#         cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#         cv2.THRESH_BINARY_INV,
#         21,  # Block Size (Local area size)
#         10  # Constant (Sensitivity)
#     )
#
#     # 3. Clean up noise (Morphological Opening)
#     # Removes tiny specs of noise found in scans
#     kernel = np.ones((2, 2), np.uint8)
#     clean_thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
#
#     return norm_img, clean_thresh
#
#
# # ==========================================
# # PART 1: HELPER FUNCTIONS (UPDATED)
# # ==========================================
#
# def non_max_suppression_global(boxes, overlapThresh=0.3):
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
# def isolate_composite_feature(tpl_img):
#     """
#     UPDATED: Uses Otsu's thresholding instead of fixed 127.
#     This automatically finds the best separation for this specific symbol.
#     """
#     if tpl_img is None or tpl_img.size == 0: return tpl_img, (0, 0)
#
#     # Use Otsu's Binarization (Automatic thresholding)
#     _, thresh = cv2.threshold(tpl_img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#
#     h_img, w_img = tpl_img.shape
#     total_area = h_img * w_img
#     solid_parts = []
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         c_area = cv2.contourArea(c)
#         # Relaxed constraints for low-contrast images
#         if c_area < total_area * 0.98 and c_area > total_area * 0.005:
#             roi = thresh[y:y + h, x:x + w]
#             non_zero = cv2.countNonZero(roi)
#             if non_zero > 0:
#                 solid_parts.append((x, y, w, h))
#
#     if not solid_parts: return tpl_img, (0, 0)
#
#     min_x, min_y = w_img, h_img
#     max_x, max_y = 0, 0
#     for (x, y, w, h) in solid_parts:
#         min_x = min(min_x, x)
#         min_y = min(min_y, y)
#         max_x = max(max_x, x + w)
#         max_y = max(max_y, y + h)
#
#     return tpl_img[min_y:max_y, min_x:max_x], (min_x, min_y)
#
#
# # ==========================================
# # PART 2: DETECTION LOGIC (UNCHANGED)
# # ==========================================
#
# def detect_single_template_optimized(main_img_full, main_img_small, tpl_img):
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape
#     th, tw = tpl_img.shape
#
#     if lh < 5 or lw < 5: return []
#
#     # --- STAGE 1: COARSE SEARCH ---
#     try:
#         tpl_small = cv2.resize(tpl_img, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE)
#     except:
#         return []
#
#     if tpl_small.shape[0] < 8 or tpl_small.shape[1] < 8:
#         # Fallback to full search
#         res = cv2.matchTemplate(main_img_full, tpl_img, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.70)  # Stricter threshold for raw matching
#         candidates = list(zip(*locs[::-1]))
#         use_small = False
#     else:
#         # Fast Search
#         res = cv2.matchTemplate(main_img_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         locs = np.where(res >= 0.60)  # Lower threshold for low-res match
#         small_candidates = list(zip(*locs[::-1]))
#
#         candidates = []
#         for (sx, sy) in small_candidates:
#             big_x = int(sx / SEARCH_SCALE)
#             big_y = int(sy / SEARCH_SCALE)
#             candidates.append((big_x, big_y))
#         use_small = True
#
#     if not candidates: return []
#
#     verified_boxes = []
#
#     # --- STAGE 2: STRICT VERIFICATION ---
#     for (cx, cy) in candidates:
#         search_margin = 6
#
#         est_ink_x = cx + lx_off
#         est_ink_y = cy + ly_off
#
#         check_x = est_ink_x - search_margin
#         check_y = est_ink_y - search_margin
#         check_w = lw + (search_margin * 2)
#         check_h = lh + (search_margin * 2)
#
#         if check_x < 0 or check_y < 0: continue
#         if (check_x + check_w) > main_img_full.shape[1]: continue
#         if (check_y + check_h) > main_img_full.shape[0]: continue
#
#         roi = main_img_full[check_y:check_y + check_h, check_x:check_x + check_w]
#
#         try:
#             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_letter)
#
#             if max_val > 0.75:  # Slightly relaxed verification for faint lines
#
#                 found_ink_x = check_x + max_loc[0]
#                 found_ink_y = check_y + max_loc[1]
#
#                 orig_x = found_ink_x - lx_off
#                 orig_y = found_ink_y - ly_off
#
#                 padding = 4
#
#                 x1 = max(0, int(orig_x - padding))
#                 y1 = max(0, int(orig_y - padding))
#                 x2 = min(main_img_full.shape[1], int(orig_x + tw + padding))
#                 y2 = min(main_img_full.shape[0], int(orig_y + th + padding))
#
#                 verified_boxes.append([x1, y1, x2, y2, max_val])
#         except:
#             continue
#
#     return verified_boxes
#
#
# # ==========================================
# # PART 3: DISCOVERY (UPDATED)
# # ==========================================
#
# def are_templates_same(img1, img2):
#     h1, w1 = img1.shape
#     h2, w2 = img2.shape
#
#     # Area Check
#     if abs((h1 * w1) - (h2 * w2)) / max(h1 * w1, h2 * w2) > 0.20: return False
#
#     # Aspect Ratio Check
#     asp1 = w1 / h1
#     asp2 = w2 / h2
#     if abs(asp1 - asp2) > 0.20: return False
#
#     try:
#         img2_resized = cv2.resize(img2, (w1, h1))
#         res = cv2.matchTemplate(img1, img2_resized, cv2.TM_CCOEFF_NORMED)
#         return res[0][0] > 0.85  # Relaxed strictness slightly
#     except:
#         return False
#
#
# def find_unique_templates(main_img_norm, main_img_binary):
#     """
#     Uses the Pre-calculated BINARY image to find contours.
#     Uses the NORMALIZED GRAYSCALE image to extract the template pixels.
#     """
#     print("Scanning for unique symbols...")
#
#     # Use the robust adaptive binary image for contour finding
#     cnts, _ = cv2.findContours(main_img_binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     unique_templates = []
#     cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         area = w * h
#         aspect = w / float(h)
#
#         if area < MIN_TEMPLATE_AREA: continue
#         if area > MAX_TEMPLATE_AREA: continue
#         if w < MIN_DIMENSION and h < MIN_DIMENSION: continue
#         if aspect > 5 or aspect < 0.2: continue
#
#         # EXTRACT FROM GRAYSCALE (Normalized), not Binary
#         # We need grayscale for template matching to work best
#         roi = main_img_norm[y:y + h, x:x + w]
#
#         clean_roi, _ = isolate_composite_feature(roi)
#
#         if clean_roi.shape[0] < 5 or clean_roi.shape[1] < 5: continue
#
#         is_new = True
#         for existing in unique_templates:
#             if are_templates_same(clean_roi, existing):
#                 is_new = False
#                 break
#
#         if is_new:
#             unique_templates.append(clean_roi)
#             if len(unique_templates) > 80:
#                 break
#
#     print(f"Discovery Phase: Found {len(unique_templates)} templates.")
#     return unique_templates
#
#
# # ==========================================
# # PART 4: EXECUTION (UPDATED)
# # ==========================================
#
# def auto_process_image(image_path, output_path="final_result.png"):
#     print("1. Loading Image...")
#     raw_img = cv2.imread(image_path, 0)
#     if raw_img is None:
#         print("Error loading image")
#         return
#
#     # --- IMPROVEMENT: ROBUST PREPROCESSING ---
#     print("2. Preprocessing (Normalizing & Thresholding)...")
#     # main_img_norm: Good for template matching (0-255 range stretched)
#     # main_img_binary: Good for finding contours (Solid Black/White)
#     main_img_norm, main_img_binary = preprocess_image_robust(raw_img)
#
#     # Cache small image (Use Normalized Grayscale for this)
#     h, w = main_img_norm.shape
#     main_img_small = cv2.resize(main_img_norm, (0, 0), fx=SEARCH_SCALE, fy=SEARCH_SCALE,
#                                 interpolation=cv2.INTER_NEAREST)
#
#     # 3. Discover (Pass both images)
#     templates = find_unique_templates(main_img_norm, main_img_binary)
#
#     master_detections = []
#
#     print("3. Running Detection...")
#     for i, tpl in enumerate(templates):
#         # Pass NORMALIZED image for detection
#         boxes = detect_single_template_optimized(main_img_norm, main_img_small, tpl)
#         if boxes:
#             for b in boxes:
#                 master_detections.append(b + [i])
#         gc.collect()
#
#     print(f"4. Processing {len(master_detections)} total candidates...")
#
#     if len(master_detections) > 0:
#         master_array = np.array(master_detections)
#         final_boxes = non_max_suppression_global(master_array, overlapThresh=0.2)
#
#         print(f"   Global NMS reduced to {len(final_boxes)} unique objects.")
#
#         main_img_color = cv2.imread(image_path)  # Load original color for drawing
#         colors = {}
#
#         for (x1, y1, x2, y2, score, t_id) in final_boxes:
#             t_id = int(t_id)
#             if t_id not in colors:
#                 colors[t_id] = (random.randint(0, 180), random.randint(0, 180), random.randint(0, 180))
#
#             cv2.rectangle(main_img_color, (x1, y1), (x2, y2), colors[t_id], 2)
#             cv2.putText(main_img_color, f"ID:{t_id}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, colors[t_id], 1)
#
#         cv2.imwrite('./output/' + output_path, main_img_color)
#         print(f"Result saved to {output_path}")
#     else:
#         print("No detections found.")
#
#
# if __name__ == "__main__":
#     auto_process_image("./output/remove_transparent.png")



# import os
# import cv2
#
# def extract_unique_symbols(image_path, output_folder='./output/extracted_symbols'):
#     # 1. Load the image
#     img = cv2.imread(image_path)
#     if img is None:
#         print("Error: Could not load image.")
#         return
#
#     # Convert to grayscale
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 2. Binary Thresholding (Invert so shapes are white on black)
#     # 127 is the threshold value; adjust if your image is lighter/darker
#     _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)
#
#     # 3. Find Contours
#     contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     print(f"Found {len(contours)} total contours. Filtering now...")
#
#     # Create output directory
#     if not os.path.exists(output_folder):
#         os.makedirs(output_folder)
#
#     unique_symbols = []
#     saved_count = 0
#
#     # Parameters for filtering (You may need to tune these based on image resolution)
#     MIN_W, MIN_H = 40, 40  # Minimum width/height of a symbol
#     MAX_W, MAX_H = 150, 150  # Maximum width/height (excludes long walls/grids)
#     SIMILARITY_THRESHOLD = 0.95  # 0 to 1 (1 means identical)
#
#     for cnt in contours:
#         x, y, w, h = cv2.boundingRect(cnt)
#
#         # Filter out noise (too small) and structural lines (too big/long)
#         if w < MIN_W or h < MIN_H or w > MAX_W or h > MAX_H:
#             continue
#
#         # Extract the Region of Interest (ROI)
#         # We add a small padding so we don't cut the edge
#         pad = 2
#         roi = thresh[max(0, y - pad):min(thresh.shape[0], y + h + pad),
#         max(0, x - pad):min(thresh.shape[1], x + w + pad)]
#
#         # 4. Deduplication Logic
#         is_unique = True
#
#         # Resize current ROI to a fixed size for comparison (e.g., 32x32)
#         roi_resized = cv2.resize(roi, (32, 32))
#
#         for idx, known_symbol in enumerate(unique_symbols):
#             # Compare using Template Matching (Normalized Correlation)
#             res = cv2.matchTemplate(roi_resized, known_symbol['img'], cv2.TM_CCOEFF_NORMED)
#             similarity = res[0][0]
#
#             # Also check for 90-degree rotations (architectural symbols often rotate)
#             # Rotate known symbol 90 degrees
#             rot_90 = cv2.rotate(known_symbol['img'], cv2.ROTATE_90_CLOCKWISE)
#             res_90 = cv2.matchTemplate(roi_resized, rot_90, cv2.TM_CCOEFF_NORMED)
#
#             if similarity > SIMILARITY_THRESHOLD or res_90[0][0] > SIMILARITY_THRESHOLD:
#                 is_unique = False
#                 # Increment a counter or store location if you want to count them
#                 known_symbol['count'] += 1
#                 break
#
#         if is_unique:
#             # Save the original (non-resized) crop for quality
#             original_crop = img[max(0, y - pad):min(img.shape[0], y + h + pad),
#             max(0, x - pad):min(img.shape[1], x + w + pad)]
#
#             unique_symbols.append({
#                 'img': roi_resized,
#                 'original': original_crop,
#                 'count': 1
#             })
#
#             # Save to disk
#             filename = f"{output_folder}/symbol_{saved_count}.png"
#             cv2.imwrite(filename, original_crop)
#             saved_count += 1
#
#     print(f"Processing complete. Found {saved_count} unique symbols.")
#     print(f"Saved to folder: {output_folder}")
#
#
# # --- Usage ---
# # Replace 'plan.jpg' with the actual path to your downloaded image
# extract_unique_symbols('./output/final_verified_output.png')


# import os
# import cv2
# import numpy as np
#
#
# def is_thick_text(binary_roi):
#     """
#     Determines if a shape is made of thick strokes (Text) or thin lines (Symbols).
#     Returns True if it's likely thick text.
#     """
#     # Count total white pixels (the object)
#     total_pixels = cv2.countNonZero(binary_roi)
#
#     if total_pixels == 0: return False
#
#     # Create a kernel for erosion (3x3 square)
#     kernel = np.ones((3, 3), np.uint8)
#
#     # Erode: This "peels" 1 layer of pixels off the object
#     # Thin lines (1-2px thick) will vanish or break apart.
#     # Thick text (5-10px thick) will just get slightly thinner but remain solid.
#     eroded = cv2.erode(binary_roi, kernel, iterations=1)
#
#     # Count pixels remaining after erosion
#     remaining_pixels = cv2.countNonZero(eroded)
#
#     # Calculate ratio of survival
#     survival_ratio = remaining_pixels / total_pixels
#
#     # DEBUG: You can uncomment this to see the values for tuning
#     # print(f"Ratio: {survival_ratio:.2f}")
#
#     # Threshold:
#     # Wireframe symbols usually have a ratio < 0.30 (most pixels are edges)
#     # Bold Text usually has a ratio > 0.45 (has a solid 'core')
#     if survival_ratio > 0.45:
#         return True  # It is thick text
#     return False  # It is a thin symbol
#
#
# def extract_unique_symbols(image_path, output_folder='./output/extracted_symbols'):
#     # 1. Load the image
#     img = cv2.imread(image_path)
#     if img is None:
#         print("Error: Could not load image.")
#         return
#
#     # Convert to grayscale
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 2. Binary Thresholding
#     _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)
#
#     # 3. Find Contours
#     contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     print(f"Found {len(contours)} total contours. Filtering now...")
#
#     if not os.path.exists(output_folder):
#         os.makedirs(output_folder)
#
#     unique_symbols = []
#     saved_count = 0
#
#     # Parameters
#     MIN_W, MIN_H = 30, 30  # Slightly reduced to ensure we catch the Box-A
#     MAX_W, MAX_H = 180, 180  # Kept high enough to include the Box-A
#     SIMILARITY_THRESHOLD = 0.95
#
#     for cnt in contours:
#         x, y, w, h = cv2.boundingRect(cnt)
#
#         # 1. Size Filter (Basic)
#         if w < MIN_W or h < MIN_H or w > MAX_W or h > MAX_H:
#             continue
#
#         # Extract ROI
#         pad = 2
#         # Ensure padding doesn't go out of bounds
#         y1 = max(0, y - pad)
#         y2 = min(thresh.shape[0], y + h + pad)
#         x1 = max(0, x - pad)
#         x2 = min(thresh.shape[1], x + w + pad)
#
#         roi = thresh[y1:y2, x1:x2]
#
#         # --- NEW FILTER: THICKNESS CHECK ---
#         if is_thick_text(roi):
#             # If it's thick text, skip it immediately
#             continue
#         # -----------------------------------
#
#         # 4. Deduplication Logic
#         is_unique = True
#
#         # Resize for comparison
#         roi_resized = cv2.resize(roi, (32, 32))
#
#         for known_symbol in unique_symbols:
#             res = cv2.matchTemplate(roi_resized, known_symbol['img'], cv2.TM_CCOEFF_NORMED)
#             similarity = res[0][0]
#
#             rot_90 = cv2.rotate(known_symbol['img'], cv2.ROTATE_90_CLOCKWISE)
#             res_90 = cv2.matchTemplate(roi_resized, rot_90, cv2.TM_CCOEFF_NORMED)
#
#             if similarity > SIMILARITY_THRESHOLD or res_90[0][0] > SIMILARITY_THRESHOLD:
#                 is_unique = False
#                 known_symbol['count'] += 1
#                 break
#
#         if is_unique:
#             # Get original crop (colored/grayscale) for saving
#             original_crop = img[y1:y2, x1:x2]
#
#             unique_symbols.append({
#                 'img': roi_resized,
#                 'original': original_crop,
#                 'count': 1
#             })
#
#             filename = f"{output_folder}/symbol_{saved_count}.png"
#             cv2.imwrite(filename, original_crop)
#             saved_count += 1
#
#     print(f"Processing complete. Found {saved_count} unique symbols (Text removed).")
#     print(f"Saved to folder: {output_folder}")
#
#
# # --- Usage ---
# extract_unique_symbols('./output/page_1.png')


import cv2
import numpy as np
import os
import glob


def mse(imageA, imageB):
    """Calculates the 'Mean Squared Error' between two images."""
    err = np.sum((imageA.astype("float") - imageB.astype("float")) ** 2)
    err /= float(imageA.shape[0] * imageA.shape[1])
    return err


def get_resolution_based_limits(img):
    """
    Calculates limits based purely on image resolution.
    Adjusts the sensitivity so high-res images don't require huge symbols.
    """
    h, w = img.shape[:2]
    total_pixels = h * w

    # Base configuration
    # For a standard 1080p image (approx 2MP)
    base_pixels = 2073600

    # Calculate a scaling factor
    # If image is 4x larger, we don't necessarily want symbols 4x larger.
    # We scale slightly less than linear to be safe.
    # scale_factor = (total_pixels / base_pixels) ** 0.5
    scale_factor = (total_pixels / base_pixels) ** 1.25

    # Define base limits for a standard 1080p image
    base_min = 20
    base_max = 2000

    # Apply scale
    min_area = base_min * scale_factor
    max_area = base_max * scale_factor

    return min_area, max_area


def extract_unique_symbols(input_folder, output_folder, similarity_threshold=1000):
    """
    Extracts unique symbols from engineering drawings.

    similarity_threshold: Controls how different two symbols must be to be considered 'unique'.
                          Lower (e.g., 500) = Stricter (more duplicates).
                          Higher (e.g., 2000) = Looser (fewer unique symbols, might group similar things).
    """

    # 1. Setup Folders
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    types = ('*.png', '*.jpg', '*.jpeg', '*.tif')
    files = []
    for ext in types:
        files.extend(glob.glob(os.path.join(input_folder, ext)))

    print(f"Found {len(files)} drawing files.")

    for file_path in files:
        filename = os.path.basename(file_path)
        name_no_ext = os.path.splitext(filename)[0]

        # Create a folder for this drawing's symbols
        save_path = os.path.join(output_folder, name_no_ext)
        if not os.path.exists(save_path):
            os.makedirs(save_path)

        print(f"Processing {filename}...")

        # 2. Load Image
        img = cv2.imread(file_path)
        if img is None:
            continue

        original = img.copy()
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 3. Adaptive Thresholding (Crucial for blueprints)
        # Converts to binary (black/white) handling lighting variations
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 25, 3)

        # Optional: Connect broken lines (like dashed text)
        kernel = np.ones((2, 2), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        # 4. Find Contours (Using RETR_LIST to get EVERYTHING, inside and out)
        contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        unique_candidates = []  # Stores the (resized_img, original_crop) tuples
        count = 0

        # Calculate dynamic area limits based on image size
        img_area = img.shape[0] * img.shape[1]
        # min_area = 50  # Minimum pixel area (removes dust)
        # min_area = img_area * 0.00010  # Minimum pixel area (removes dust)
        min_area = img_area * 0.00001  # Minimum pixel area (removes dust)
        max_area = img_area * 0.0015  # Max 5% of image (removes walls/borders)

        min_area, max_area = get_resolution_based_limits(original)

        print(f"File: {filename} | Dynamic Range: {min_area:.1f} to {max_area:.1f} pixels")

        for c in contours:
            area = cv2.contourArea(c)

            # Filter by size
            if area < min_area or area > max_area:
                continue

            x, y, w, h = cv2.boundingRect(c)

            # Filter by Aspect Ratio (removes long lines/wires)
            aspect_ratio = float(w) / h
            if aspect_ratio > 6 or aspect_ratio < 0.2:
                continue

            # 5. Extract Candidate
            # Add padding
            pad = 5
            y1 = max(0, y - pad)
            y2 = min(img.shape[0], y + h + pad)
            x1 = max(0, x - pad)
            x2 = min(img.shape[1], x + w + pad)

            roi_original = original[y1:y2, x1:x2]
            roi_gray = gray[y1:y2, x1:x2]

            # 6. Deduplication Check
            # Resize to fixed size for comparison (e.g., 64x64)
            try:
                roi_small = cv2.resize(roi_gray, (64, 64))
            except:
                continue  # Skip if resize fails (0 dimension)

            is_unique = True

            # Compare against existing unique symbols found IN THIS FILE
            # (If you want unique across ALL files, move 'unique_candidates' outside the file loop)
            for existing_small, _ in unique_candidates:
                error = mse(roi_small, existing_small)
                if error < similarity_threshold:
                    is_unique = False
                    break

            if is_unique:
                unique_candidates.append((roi_small, roi_original))

                # Save the unique symbol
                out_name = f"{save_path}/symbol_{count}.png"
                cv2.imwrite(out_name, roi_original)
                count += 1

        print(f"--> Extracted {count} unique symbols from {len(contours)} contours.")


# ==========================================
# CONFIGURATION
# ==========================================

input_dir = "./blueprints"  # Folder containing your drawings
output_dir = "./output/unique_symbols"  # Folder to save results

# TWEAK THIS IF YOU GET DUPLICATES
# Higher = Less unique symbols (groups similar items).
# Lower = More unique symbols (slight variations are kept).
SIMILARITY_THRESHOLD = 1500

# if __name__ == "__main__":
#     extract_unique_symbols(input_dir, output_dir, SIMILARITY_THRESHOLD)
















import os
import shutil
import cv2
import numpy as np
import imagehash
from PIL import Image

# ==========================================
# CONFIGURATION
# ==========================================
# UPDATE THIS PATH TO YOUR FOLDER
FOLDER_PATH = r"./output/unique_symbols/final_verified_output"

# Hash difference tolerance for duplicates (0 = exact match, <= 4 = visually very similar)
DUPLICATE_THRESHOLD = 2


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def setup_directories(base_folder):
    """Create directories to move rejected images into."""
    out_dir = os.path.join(base_folder, "Filtered_Out")
    dirs = {
        "duplicates": os.path.join(out_dir, "Duplicates"),
        "trash": os.path.join(out_dir, "Trash_Lines_Letters_Noise")
    }
    for path in dirs.values():
        os.makedirs(path, exist_ok=True)
    return dirs


def is_valid_geometric_shape(img_path):
    """
    Fast geometric check.
    Returns True ONLY if the shape is a complete geometric primitive
    (Circle, Square, Rectangle, solid Polygon).
    Returns False for lines, arcs, letters, and irregular blobs.
    """
    # Read image in grayscale
    img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return False

    h, w = img.shape

    # Safety check for empty images
    if h == 0 or w == 0:
        return False

    # 1. Auto-detect background color using the 4 corners
    # Access pixels as [y, x]
    corners = [
        img[0, 0],  # Top-Left
        img[0, w - 1],  # Top-Right
        img[h - 1, 0],  # Bottom-Left
        img[h - 1, w - 1]  # Bottom-Right
    ]
    bg_color = np.median(corners)

    # Apply Thresholding (make symbol White, background Black)
    if bg_color > 127:
        # Light background -> Invert
        _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    else:
        # Dark background -> Normal
        _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Find contours
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return False

    # Get largest contour (assume it's the symbol)
    cnt = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(cnt)
    img_area = h * w

    # 2. Reject Noise: If symbol is too small (< 0.5% of image)
    if area < 0.005 * img_area:
        return False

    # Get Bounding Box
    x, y, bw, bh = cv2.boundingRect(cnt)
    aspect_ratio = float(bw) / bh if bh > 0 else 0
    rect_area = bw * bh

    # 3. Reject Lines: Extreme Aspect Ratio
    # Real shapes are usually between 0.2 and 5.0. Lines are very thin/long.
    if aspect_ratio > 5.0 or aspect_ratio < 0.2:
        return False

    # 4. Check Solidity and Extent (Crucial for filtering Letters)
    # Solidity = Contour Area / Convex Hull Area
    #   - Square, Circle, Triangle, Hexagon ≈ 1.0 (Convex)
    #   - Letters (A, L, T, V, S, C) < 0.8 (Concave/Have dents)
    hull = cv2.convexHull(cnt)
    hull_area = cv2.contourArea(hull)

    if hull_area == 0:
        return False

    solidity = area / float(hull_area)

    # Extent = Contour Area / Bounding Box Area
    #   - Square = 1.0, Circle = 0.78
    #   - Line drawings / Open arcs < 0.3
    extent = area / float(rect_area)

    # If it's not solid (lots of dents/holes like letters) AND not filled enough
    if solidity < 0.85:
        # It might be a letter or squiggle.
        # Check if it's at least a valid drawn polygon (like a star or cross)
        pass
    else:
        # High solidity implies a convex shape (Circle, Box)
        # We assume this is good, but let's double check vertices.
        pass

    # 5. Check Vertices & Circularity
    perimeter = cv2.arcLength(cnt, True)
    if perimeter == 0:
        return False

    # Approximate the shape to polygons
    epsilon = 0.03 * perimeter
    approx = cv2.approxPolyDP(cnt, epsilon, True)
    vertices = len(approx)

    # Circularity: 4*pi*Area / Perimeter^2 (1.0 = perfect circle)
    circularity = 4 * np.pi * (area / (perimeter * perimeter))

    # FINAL DECISION LOGIC:

    # Keep if it looks like a Circle
    if circularity > 0.75 and solidity > 0.8:
        return True

    # Keep if it looks like a Square/Rect/Polygon (3 to 8 sides)
    # And is "Solid" (not a letter like 'L' or 'V')
    if (3 <= vertices <= 8) and solidity > 0.85:
        return True

    # Otherwise, it is likely a letter, line, arc, or messy drawing
    return False


# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    if not os.path.exists(FOLDER_PATH):
        print(f"Error: Folder '{FOLDER_PATH}' does not exist.")
        return

    out_dirs = setup_directories(FOLDER_PATH)
    seen_hashes = []

    valid_extensions = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff')

    # Get list of files
    try:
        files = [f for f in os.listdir(FOLDER_PATH) if f.lower().endswith(valid_extensions)]
    except Exception as e:
        print(f"Error reading directory: {e}")
        return

    print(f"Found {len(files)} images to process...")

    for filename in files:
        file_path = os.path.join(FOLDER_PATH, filename)

        try:
            # --- STEP 1: DUPLICATE CHECK ---
            img = Image.open(file_path)
            img_hash = imagehash.phash(img)

            is_duplicate = False
            for seen_hash in seen_hashes:
                if img_hash - seen_hash <= DUPLICATE_THRESHOLD:
                    is_duplicate = True
                    break

            if is_duplicate:
                print(f"[DUPLICATE] {filename}")
                shutil.move(file_path, os.path.join(out_dirs['duplicates'], filename))
                continue

            seen_hashes.append(img_hash)

            # --- STEP 2: SHAPE/LETTER CHECK ---
            if not is_valid_geometric_shape(file_path):
                print(f"[TRASH] {filename} (Letter/Line/Odd Shape)")
                shutil.move(file_path, os.path.join(out_dirs['trash'], filename))
                continue

            print(f"[KEEP] {filename}")

        except Exception as e:
            print(f"Error processing {filename}: {e}")

    print("\nProcessing Complete.")
    print(f"Check the 'Filtered_Out' folder inside your symbols folder.")


if __name__ == "__main__":
    main()

