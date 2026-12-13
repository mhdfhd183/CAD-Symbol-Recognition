# import cv2
# import numpy as np
#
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
# def isolate_composite_feature(tpl_img):
#     """
#     Identifies ALL solid components (Text/Shapes) and creates a
#     Composite Bounding Box covering them all.
#     This ensures we match 'B3' as a whole, not just 'B'.
#     """
#     _, thresh = cv2.threshold(tpl_img, 127, 255, cv2.THRESH_BINARY_INV)
#     cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#
#     h_img, w_img = tpl_img.shape
#     total_area = h_img * w_img
#
#     solid_parts = []
#
#     for c in cnts:
#         x, y, w, h = cv2.boundingRect(c)
#         c_area = cv2.contourArea(c)
#
#         # 1. Filter: Ignore Noise (<0.5%) and Frames (>95%)
#         if c_area < total_area * 0.95 and c_area > total_area * 0.005:
#             roi = thresh[y:y + h, x:x + w]
#             non_zero = cv2.countNonZero(roi)
#             # Fill Ratio Calculation
#             fill_ratio = non_zero / (w * h) if (w * h) > 0 else 0
#
#             # 2. Select Solid Components (Text/Filled Shapes)
#             # Threshold 0.20 separates thin frames from solid text
#             if fill_ratio > 0.20:
#                 solid_parts.append((x, y, w, h))
#
#     # If no solid parts (e.g. empty box), fallback to whole image
#     if not solid_parts:
#         return tpl_img, (0, 0)
#
#     # 3. Compute Union Bounding Box of all solids
#     min_x, min_y = w_img, h_img
#     max_x, max_y = 0, 0
#
#     for (x, y, w, h) in solid_parts:
#         min_x = min(min_x, x)
#         min_y = min(min_y, y)
#         max_x = max(max_x, x + w)
#         max_y = max(max_y, y + h)
#
#     # Add a tiny margin to ensure we catch the edges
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
# def detect_and_verify(main_img_path, template_path, output_name="result.png"):
#     # 1. Load Images
#     main_img = cv2.imread(main_img_path, 0)
#     tpl_img_base = cv2.imread(template_path, 0) # Load base template
#
#     if main_img is None or tpl_img_base is None:
#         print(f"Error loading images.")
#         return 0,[]
#
#     # Define the 4 orientations
#     rotations =[
#         ("0", None),
#         ("90", cv2.ROTATE_90_CLOCKWISE),
#         ("180", cv2.ROTATE_180),
#         ("270", cv2.ROTATE_90_COUNTERCLOCKWISE)
#     ]
#
#     verified_boxes =[]
#
#     # Loop through each orientation
#     for angle_label, rot_flag in rotations:
#         # Rotate template
#         if rot_flag is not None:
#             tpl_img = cv2.rotate(tpl_img_base, rot_flag)
#         else:
#             tpl_img = tpl_img_base.copy()
#
#         # 2. Extract Composite Feature for current orientation
#         letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#
#         lx_off, ly_off = letter_offset
#         lh, lw = letter_tpl.shape
#         th, tw = tpl_img.shape
#
#         print(f"[{angle_label}°] Composite Feature: Size {lw}x{lh} at {letter_offset}")
#
#         # 3. Stage 1: Broad Search
#         res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
#         broad_thresh = 0.65
#         locs = np.where(res >= broad_thresh)
#         candidates = list(zip(*locs[::-1]))
#
#         print(f"[{angle_label}°] Stage 1: Found {len(candidates)} candidates.")
#
#         # 4. Stage 2: Strict Verification on Composite Feature
#         for (x, y) in candidates:
#             search_margin = 2
#             check_x = x + lx_off - search_margin
#             check_y = y + ly_off - search_margin
#             check_w = lw + (search_margin * 2)
#             check_h = lh + (search_margin * 2)
#
#             if check_x < 0 or check_y < 0 or (check_x + check_w) > main_img.shape[1] or (check_y + check_h) > main_img.shape[0]:
#                 continue
#
#             roi = main_img[check_y:check_y + check_h, check_x:check_x + check_w]
#
#             # Verify
#             res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, _ = cv2.minMaxLoc(res_letter)
#
#             # STRICT THRESHOLD: 0.85
#             if max_val > 0.80:
#                 # Accumulate matches for ALL orientations
#                 verified_boxes.append([x, y, x + tw, y + th, max_val])
#
#     # 5. NMS across all orientations
#     verified_boxes = np.array(verified_boxes)
#     final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#
#     print(f"Stage 2: Verified {len(final_boxes)} total matches across all orientations.")
#
#     # 6. Visualization
#     full_img_color = cv2.imread(main_img_path)
#     if full_img_color is not None:
#         for (x1, y1, x2, y2, score) in final_boxes:
#             cv2.rectangle(full_img_color, (x1, y1), (x2, y2), (0, 0, 255), 2)
#         cv2.imwrite(output_name, full_img_color)
#
#     return len(final_boxes), final_boxes


# import cv2
# import numpy as np
# import concurrent.futures
#
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     """ Standard Non-Maximum Suppression. """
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
#     """ Identifies ALL solid components and creates a Composite Bounding Box """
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
#
#         if c_area < total_area * 0.95 and c_area > total_area * 0.005:
#             roi = thresh[y:y + h, x:x + w]
#             non_zero = cv2.countNonZero(roi)
#             fill_ratio = non_zero / (w * h) if (w * h) > 0 else 0
#
#             if fill_ratio > 0.20:
#                 solid_parts.append((x, y, w, h))
#
#     if not solid_parts:
#         return tpl_img, (0, 0)
#
#     min_x, min_y = w_img, h_img
#     max_x, max_y = 0, 0
#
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
# def process_single_rotation(main_img, tpl_img_base, angle_label, rot_flag):
#     """ Worker function to process one rotation on a single CPU core """
#     # Prevent OpenCV from spawning its own threads, which fights with multiprocessing
#     cv2.setNumThreads(1)
#
#     # 1. Rotate template
#     if rot_flag is not None:
#         tpl_img = cv2.rotate(tpl_img_base, rot_flag)
#     else:
#         tpl_img = tpl_img_base.copy()
#
#     # 2. Extract Composite Feature
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape
#     th, tw = tpl_img.shape
#
#     print(f"[{angle_label}°] Composite Feature: Size {lw}x{lh} at {letter_offset}")
#
#     # 3. Stage 1: Broad Search
#     res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
#     broad_thresh = 0.65
#     locs = np.where(res >= broad_thresh)
#     candidates = list(zip(*locs[::-1]))
#
#     print(f"[{angle_label}°] Stage 1: Found {len(candidates)} candidates.")
#
#     verified_boxes = []
#
#     # 4. Stage 2: Strict Verification on Composite Feature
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
#         # Verify
#         res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#         _, max_val, _, _ = cv2.minMaxLoc(res_letter)
#
#         if max_val > 0.80:
#             verified_boxes.append([x, y, x + tw, y + th, max_val])
#
#     return verified_boxes
#
#
# def detect_and_verify(main_img_path, template_path, output_name="result.png"):
#     main_img = cv2.imread(main_img_path, 0)
#     tpl_img_base = cv2.imread(template_path, 0)
#
#     if main_img is None or tpl_img_base is None:
#         print("Error loading images.")
#         return 0, []
#
#     rotations = [
#         ("0", None),
#         ("90", cv2.ROTATE_90_CLOCKWISE),
#         ("180", cv2.ROTATE_180),
#         ("270", cv2.ROTATE_90_COUNTERCLOCKWISE)
#     ]
#
#     all_verified_boxes = []
#
#     # Launch multiprocessing pool
#     # We use up to 4 workers because we have exactly 4 rotations
#     with concurrent.futures.ProcessPoolExecutor(max_workers=4) as executor:
#         # Submit all 4 tasks to the executor
#         futures = [
#             executor.submit(process_single_rotation, main_img, tpl_img_base, angle_label, rot_flag)
#             for angle_label, rot_flag in rotations
#         ]
#
#         # Gather results as they complete
#         for future in concurrent.futures.as_completed(futures):
#             boxes = future.result()
#             all_verified_boxes.extend(boxes)
#
#     if not all_verified_boxes:
#         print("No matches found.")
#         return 0,
#     return len(all_verified_boxes), all_verified_boxes





# Optimized version:
import cv2
import numpy as np
import concurrent.futures


def non_max_suppression(boxes, overlapThresh=0.3):
    """ Standard Non-Maximum Suppression. """
    if len(boxes) == 0: return []
    if boxes.dtype.kind == "i": boxes = boxes.astype("float")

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

    # OPTIMIZATION: Do not cast to "int" here, otherwise float scores (e.g. 0.85)
    # become 0, breaking cross-rotation NMS later!
    return boxes[pick]


def isolate_composite_feature(tpl_img):
    """ Identifies ALL solid components and creates a Composite Bounding Box """
    _, thresh = cv2.threshold(tpl_img, 127, 255, cv2.THRESH_BINARY_INV)
    cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    h_img, w_img = tpl_img.shape
    total_area = h_img * w_img
    solid_parts = []

    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        c_area = cv2.contourArea(c)

        if total_area * 0.005 < c_area < total_area * 0.95:
            roi = thresh[y:y + h, x:x + w]
            non_zero = cv2.countNonZero(roi)
            fill_ratio = non_zero / (w * h) if (w * h) > 0 else 0

            if fill_ratio > 0.20:
                solid_parts.append((x, y, w, h))

    if not solid_parts:
        return tpl_img, (0, 0)

    min_x, min_y = w_img, h_img
    max_x, max_y = 0, 0

    for (x, y, w, h) in solid_parts:
        min_x = min(min_x, x)
        min_y = min(min_y, y)
        max_x = max(max_x, x + w)
        max_y = max(max_y, y + h)

    margin = 1
    min_x = max(0, min_x - margin)
    min_y = max(0, min_y - margin)
    max_x = min(w_img, max_x + margin)
    max_y = min(h_img, max_y + margin)

    crop = tpl_img[min_y:max_y, min_x:max_x]
    return crop, (min_x, min_y)


def process_single_rotation(main_img, tpl_img_base, angle_label, rot_flag):
    """ Worker function to process one rotation """
    # Keep this: prevents OpenCV threads from fighting Python threads
    cv2.setNumThreads(1)

    if rot_flag is not None:
        tpl_img = cv2.rotate(tpl_img_base, rot_flag)
    else:
        tpl_img = tpl_img_base.copy()

    letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
    lx_off, ly_off = letter_offset
    lh, lw = letter_tpl.shape
    th, tw = tpl_img.shape

    # Stage 1: Broad Search
    res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
    broad_thresh = 0.65
    locs = np.where(res >= broad_thresh)

    # Format candidates as [x1, y1, x2, y2, score] for NMS
    candidates = []
    for pt in zip(*locs[::-1]):
        candidates.append([pt[0], pt[1], pt[0] + tw, pt[1] + th, res[pt[1], pt[0]]])

    candidates = np.array(candidates)

    # OPTIMIZATION: Apply NMS *before* Stage 2 to prevent redundant matching loops
    if len(candidates) > 0:
        candidates = non_max_suppression(candidates, overlapThresh=0.3)

    print(f"[{angle_label}°] Stage 1: Reduced to {len(candidates)} candidates using NMS.")

    verified_boxes = []

    # Stage 2: Strict Verification on Composite Feature
    for box in candidates:
        x, y = int(box[0]), int(box[1])
        search_margin = 2
        check_x = x + lx_off - search_margin
        check_y = y + ly_off - search_margin
        check_w = lw + (search_margin * 2)
        check_h = lh + (search_margin * 2)

        if check_x < 0 or check_y < 0 or (check_x + check_w) > main_img.shape[1] or (check_y + check_h) > \
                main_img.shape[0]:
            continue

        roi = main_img[check_y:check_y + check_h, check_x:check_x + check_w]

        # Verify
        res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, _ = cv2.minMaxLoc(res_letter)

        if max_val > 0.80:
            verified_boxes.append([x, y, x + tw, y + th, max_val])

    return verified_boxes


def detect_and_verify(main_img_path, template_path, output_name="result.png"):
    main_img = cv2.imread(main_img_path, 0)
    tpl_img_base = cv2.imread(template_path, 0)

    if main_img is None or tpl_img_base is None:
        print("Error loading images.")
        return 0, []

    rotations = [
        ("0", None),
        ("90", cv2.ROTATE_90_CLOCKWISE),
        ("180", cv2.ROTATE_180),
        ("270", cv2.ROTATE_90_COUNTERCLOCKWISE)
    ]

    all_verified_boxes = []

    # OPTIMIZATION: Use ThreadPoolExecutor instead of ProcessPoolExecutor
    # Zero IPC memory cost + cv2 releases the GIL during processing.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(process_single_rotation, main_img, tpl_img_base, angle_label, rot_flag)
            for angle_label, rot_flag in rotations
        ]

        for future in concurrent.futures.as_completed(futures):
            boxes = future.result()
            all_verified_boxes.extend(boxes)

    if not all_verified_boxes:
        print("No matches found.")
        return 0,

    return len(all_verified_boxes), all_verified_boxes




# Mine Auto count code
"""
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

# Tree Hierarchy & Geometric Constraints (v6)
WORK_DPI = 200
SYMBOL_PAD = 0.12
MERGE_DISTANCE = 15
MAX_ASPECT = 6.0

LEAF_MIN_DEPTH = 2          # Lowered to keep solid shapes at depth 2-3
PARENT_MIN_TEXT_SIZE = 25   # Combined with fill_ratio to filter text characters
PARENT_MAX_SIZE = 250
MAX_SYMBOL_AREA = 20000     # Maximum symbol area for wiring/grid drawings
MAX_SYMBOL_AREA_LEGEND = 80000  # Maximum symbol area for legend drawings


# ==========================================
# DRAWING CLASSIFICATION & TREE HIERARCHY (v6)
# ==========================================

def normalize_image_size(img, target_longest_side=4000):
    # Upscales small images to ensure they have enough pixel density
    # for the hardcoded geometric heuristics to work.
    
    if img is None:
        return None

    h, w = img.shape[:2]
    longest_side = max(h, w)

    # Only upscale if the image is too small.
    # High-res blueprints (e.g., 6000px+) are left alone.
    if longest_side < target_longest_side:
        scale = target_longest_side / longest_side
        print(f"    [Auto-scaling image by {scale:.2f}x for standard heuristic processing]")

        # Use INTER_CUBIC for high-quality upscaling
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    return img

def get_depth(hier, idx):
    d, p = 0, hier[idx][3]
    while p != -1:
        d += 1
        p = hier[p][3]
    return d


def classify_drawing(binary):
    # Analyze the drawing type by checking contour hierarchy depth distribution.
    # Returns 'grid_wiring' or 'legend'.
    
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return "legend"

    hier = hierarchy[0]
    depth_hist = Counter()
    for i in range(len(contours)):
        area = cv2.contourArea(contours[i])
        if 200 < area < 20000:
            d = get_depth(hier, i)
            depth_hist[d] += 1

    deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
    shallow_count = sum(v for d, v in depth_hist.items() if d < 3)

    if deep_count > shallow_count * 1.5:
        return "grid_wiring"
    return "legend"


def is_text_char(w, h, fill_ratio):
    # Skip small, high-density elements likely to represent alphanumeric text annotations.
    
    return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8


def contour_extent(contour):
    # Ratio of contour area to bounding box area.
    area = cv2.contourArea(contour)
    if area == 0:
        return 0
    x, y, w, h = cv2.boundingRect(contour)
    bbox_area = w * h
    return area / bbox_area if bbox_area > 0 else 0


# ==========================================
# SYMBOL CANDIDATE DETECTION STRATEGY (v6)
# ==========================================

def find_symbols_grid_wiring(binary):
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    # Adaptive leaf depth threshold
    shallow_leaf_count = sum(1 for i in range(n)
                             if hier[i][2] == -1
                             and 200 < cv2.contourArea(contours[i]) < MAX_SYMBOL_AREA
                             and 2 <= depth_map[i] < 4)
    leaf_depth_threshold = 4 if shallow_leaf_count > 500 else LEAF_MIN_DEPTH
    if leaf_depth_threshold != LEAF_MIN_DEPTH:
        print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
            shallow_leaf_count, leaf_depth_threshold))

    symbols = []

    for i in range(n):
        area = cv2.contourArea(contours[i])
        if area < 200 or area > MAX_SYMBOL_AREA:
            continue

        x, y, w, h = cv2.boundingRect(contours[i])
        short, long = min(w, h), max(w, h)
        if short == 0:
            continue

        asp = long / short
        depth = depth_map[i]

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            max_child_area = 0
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                max_child_area = max(max_child_area, ca)
                if child_idx in is_parent:
                    has_parent_child = True
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            # Skip room boundaries (large, has parent children, shallow depth layout)
            if has_parent_child and depth <= 2 and area > 3000:
                continue

            # Skip solid components (walls, filled shapes)
            if fill_ratio > 0.9:
                continue

            if is_text_char(w, h, fill_ratio):
                continue

            real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
            if asp > real_asp_limit:
                continue

            if depth <= 2 and not has_parent_child and asp > 3:
                continue

            if depth >= 2 and short >= 20 and long <= 200:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2),
                    "type": "fixture",
                })

        else:
            # Leaf contour
            if depth < leaf_depth_threshold:
                continue
            if short < 20 or long > 400:
                continue
            if short < 25 and asp > 3:
                continue
            if asp > 3.5 and short < 100:
                continue
            ext = contour_extent(contours[i])
            if ext < 0.25:
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "fixture_solid",
            })

    return symbols


def find_symbols_legend(binary):
    precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    noisy_count = sum(1 for c in precheck if 200 < cv2.contourArea(c) < 80000)
    if noisy_count > 1000:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
        print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)

    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    symbols = []

    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < 200 or area > MAX_SYMBOL_AREA_LEGEND:
            continue

        x, y, w, h = cv2.boundingRect(contour)
        short, long = min(w, h), max(w, h)
        if short == 0:
            continue
        asp = long / short
        depth = depth_map[i]
        if asp > MAX_ASPECT:
            continue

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

            if has_parent_child and area > 5000:
                continue
            if fill_ratio > 0.9:
                continue
            if is_text_char(w, h, fill_ratio):
                continue

            real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
            if asp > real_asp_limit:
                continue

            if short >= 20 and long <= 200:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                })
        else:
            ext = contour_extent(contours[i])
            if ext < 0.25:
                continue
            if short < 25 and asp > 3:
                continue
            if asp > 3.5 and short < 100:
                continue
            if short < 12 or long > 400:
                continue
            if asp > MAX_ASPECT:
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "symbol_solid",
            })

    return symbols


def find_symbols(image_path):
    # Auto-detect drawing classification type and extract symbols.
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    img = normalize_image_size(img)
    if img is None:
        return []
    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dtype = classify_drawing(binary)
    print("    [drawing type: %s]" % dtype)

    if dtype == "grid_wiring":
        return find_symbols_grid_wiring(binary)
    else:
        return find_symbols_legend(binary)


# ==========================================
# BOUNDING REGION MERGING & EXTRACTION (v6)
# ==========================================

def merge_close(symbols, distance=MERGE_DISTANCE):
    # Merge nearby bounding regions of hierarchical sub-elements into composite blocks.
    if not symbols:
        return []
    boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0]+s["bbox"][2],
              s["bbox"][1]+s["bbox"][3], s] for s in symbols]
    merged = True
    while merged:
        merged = False
        new_boxes, used = [], set()
        for i in range(len(boxes)):
            if i in used:
                continue
            bx1, by1, bx2, by2, sym = boxes[i]
            for j in range(i+1, len(boxes)):
                if j in used:
                    continue
                ax1, ay1, ax2, ay2, _ = boxes[j]
                if max(0, max(bx1, ax1)-min(bx2, ax2)) < distance and \
                   max(0, max(by1, ay1)-min(by2, ay2)) < distance:
                    bx1, by1 = min(bx1, ax1), min(by1, ay1)
                    bx2, by2 = max(bx2, ax2), max(by2, ay2)
                    used.add(j)
                    merged = True
            new_boxes.append([bx1, by1, bx2, by2, sym])
            used.add(i)
        boxes = new_boxes

    result = []
    for bx1, by1, bx2, by2, sym in boxes:
        w, h = bx2-bx1, by2-by1
        asp = max(w, h)/min(w, h) if min(w, h) > 0 else 0
        if w < 18 and h < 18:
            continue
        if asp > 5 and (w < 40 or h < 40):
            continue
        result.append({
            "bbox": (bx1, by1, w, h), "area": w*h,
            "depth": sym.get("depth", 0),
            "fill_ratio": sym.get("fill_ratio", 0),
            "type": sym.get("type", "?"),
            "asp": round(asp, 1),
        })
    return result


def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
    saved = []
    ih, iw = img_bgr.shape[:2]
    for idx, sym in enumerate(symbols):
        x, y, w, h = sym["bbox"]
        dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
        x1, y1 = max(0, x-dx), max(0, y-dy)
        x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
        crop = img_bgr[y1:y2, x1:x2]
        name = "%s_symbol_%04d.png" % (page_name, idx)
        cv2.imwrite(os.path.join(output_dir, name), crop)
        saved.append({"file": name, "bbox": [int(x1), int(y1), int(x2-x1), int(y2-y1)]})
    return saved


def draw_debug(img_bgr, symbols, page_name, output_dir):
    if img_bgr is None:
        return ""
    scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
    vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255)]
    for idx, sym in enumerate(symbols):
        x, y, w, h = [int(v*scale) for v in sym["bbox"]]
        c = colors[idx % len(colors)]
        cv2.rectangle(vis, (x, y), (x+w, y+h), c, 2)
        cv2.putText(vis, str(idx), (x, max(y-5, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
    cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)


# ==========================================
# BOX & TABLE DETECTION (Original Pipeline)
# ==========================================

def detect_major_boxes(img):
    # Scans the drawing to identify structural table blocks, schedules,
    # or keynote borders using morphological horizontal/vertical lines.

    if img is None:
        return []

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV, 15, 2
    )

    scale = 50
    h_size = max(15, img.shape[1] // scale)
    v_size = max(15, img.shape[0] // scale)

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
    min_w, min_h = 150, 100

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w > min_w and h > min_h:
            if w < img_w * 0.98 or h < img_h * 0.98:
                boxes.append((x, y, w, h))

    return boxes


def mask_drawing_boxes(img, boxes):
    # Fills detected boxes with solid white to isolate structural frames from the floor plan layout.
    masked_img = img.copy()
    for (x, y, w, h) in boxes:
        cv2.rectangle(masked_img, (x, y), (x + w, y + h), (255, 255, 255), -1)
    return masked_img


# ==========================================
# MATCH-FILTERING & POST-PROCESSING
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


def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png", strict_thresh=0.75):
    start_time = time.time()

    main_img = cv2.imread(main_img_path, 0)
    if main_img is None:
        print("Error loading main image.")
        return {}

    h_orig, w_orig = main_img.shape[:2]
    SCALE = min(1.0, 2000.0 / max(h_orig, w_orig))
    SCALE = max(0.25, SCALE)

    main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)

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

        tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)

        # -------- STAGE 1 BROAD SEARCH --------
        res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
        mask = (res_small >= 0.50).astype(np.uint8)
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)

        candidates = []
        for i in range(1, num_labels):
            x, y, w, h, _ = stats[i]
            blob = res_small[y:y + h, x:x + w]
            _, _, _, max_loc = cv2.minMaxLoc(blob)
            best_x = int((x + max_loc[0]) / SCALE)
            best_y = int((y + max_loc[1]) / SCALE)
            candidates.append((best_x, best_y))

        # -------- STAGE 2 STRICT VERIFY --------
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
                verified_boxes.append([final_x, final_y, final_x + tw, final_y + th, max_val])

        # -------- APPLY NMS --------
        if len(verified_boxes) > 0:
            verified_boxes = np.array(verified_boxes)
            final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
        else:
            final_boxes = []

        gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]

        if gui_boxes:
            tags_n_boxes[group_id] = gui_boxes

            for j, (x, y, w, h) in enumerate(gui_boxes):
                roi = main_img[y:y + h, x:x + w]
                out_path = os.path.join(OUTPUT_DIR_RUN, f"Group_{group_id}_{j:05d}.png")
                cv2.imwrite(out_path, roi)

            print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
            group_id += 1

    print(f"Time: {round(time.time() - start_time, 2)} sec")

    return tags_n_boxes


def deduplicate_templates(template_paths, threshold=4, hash_size=8):
    # Deduplicate templates using a simple image hash (resize + threshold)
    # computed with OpenCV and NumPy, comparing via Hamming distance.

    hashes = {}
    unique_templates = []

    for path in template_paths:
        try:
            # 1. Read image in grayscale using OpenCV
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            # 2. Binarize using Otsu to focus purely on shape structure
            _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # 3. Resize to a tiny standard size to create a structural fingerprint
            resized = cv2.resize(binary, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
            # 4. Flatten to a 1D array of bits (0s and 1s)
            h = (resized > 127).astype(np.uint8).flatten()

            duplicate = False
            for existing_hash in hashes.values():
                # 5. Hamming distance: count of differing bits using NumPy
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


def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=6.0):
    filtered_dict = {}

    for group_id, boxes in tags_n_boxes.items():
        if not boxes:
            continue

        areas = [w * h for (x, y, w, h) in boxes]
        median_area = np.median(areas)
        max_allowed_area = median_area * max_area_multiplier

        valid_boxes = []
        for (x, y, w, h) in boxes:
            area = w * h
            if area <= max_allowed_area:
                valid_boxes.append((x, y, w, h))
            else:
                print(f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Group Median: {median_area})")

        if valid_boxes:
            filtered_dict[group_id] = valid_boxes

    return filtered_dict


def filter_by_black_pixel_ratio(template_paths, min_black_percent=0.2):
    valid_templates = []
    for path in template_paths:
        try:
            # Replaced PIL with OpenCV
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            total_pixels = img.size
            black_pixels = np.sum(img < 240)  # Equivalent to PIL's logic
            black_percent = (black_pixels / total_pixels) * 100

            if black_percent >= min_black_percent:
                valid_templates.append(path)
            else:
                print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
        except Exception as e:
            print(f"Error processing {path}: {e}")

    return valid_templates


def remove_global_duplicates(tags_n_boxes, overlap_thresh=0.20):
    flat_boxes = []
    for group_id, boxes in tags_n_boxes.items():
        for (x, y, w, h) in boxes:
            flat_boxes.append((group_id, x, y, w, h, w * h))

    flat_boxes = sorted(flat_boxes, key=lambda b: b[5], reverse=True)

    accepted_boxes = []
    filtered_dict = {}

    for group_id, x, y, w, h, area in flat_boxes:
        is_duplicate = False

        for (ax, ay, aw, ah) in accepted_boxes:
            ix1 = max(x, ax)
            iy1 = max(y, ay)
            ix2 = min(x + w, ax + aw)
            iy2 = min(y + h, ay + ah)

            iw = max(0, ix2 - ix1)
            ih = max(0, iy2 - iy1)

            if iw > 0 and ih > 0:
                inter_area = iw * ih
                min_area = min(area, aw * ah)

                if min_area > 0 and (inter_area / min_area) > overlap_thresh:
                    is_duplicate = True
                    break

                union_area = area + (aw * ah) - inter_area
                if (inter_area / union_area) > overlap_thresh:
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
    # Extracts symbols and generates visual outputs for a single provided drawing.

    path_obj = Path(image_path)
    if not path_obj.exists():
        print(f"ERROR: Image file not found: {image_path}")
        return None

    image_name = path_obj.stem
    print(f"Processing image: {image_name}")

    image_out_dir = os.path.join(output_dir, image_name)
    os.makedirs(image_out_dir, exist_ok=True)

    raw_symbols = find_symbols(str(path_obj))
    raw_count = len(raw_symbols)

    merged_symbols = merge_close(raw_symbols)
    print(f"  Detected raw structures: {raw_count} | Merged symbols: {len(merged_symbols)}")

    img_bgr = cv2.imread(str(path_obj))
    if img_bgr is None:
        print(f"ERROR: Failed to load color data from image: {image_path}")
        return None

    crops = extract_crops(img_bgr, merged_symbols, SYMBOL_PAD, image_out_dir, image_name)
    draw_debug(img_bgr, merged_symbols, image_name, image_out_dir)

    all_details = []
    for crop_info, sym in zip(crops, merged_symbols):
        detail = dict(crop_info)
        detail["features"] = {k: v for k, v in sym.items()}
        all_details.append(detail)

    manifest = {
        "image_name": image_name,
        "source": str(path_obj),
        "symbols_found": len(all_details),
        "symbols": all_details
    }

    manifest_path = os.path.join(image_out_dir, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"  => Process complete. Saved {len(all_details)} symbols to: {image_out_dir}")
    return manifest


def get_auto_counts(input_path):
    # 1. Identifies and masks major structural details (note blocks, schedules, legends).
    # 2. Runs the hierarchical tree-depth contour search on the isolated layout area.
    # 3. Crops, filters, and matches detected candidate instances across the floor plan.
    img = cv2.imread(input_path)
    if img is None:
        print("❌ Main image not found")
        return {}

    img = normalize_image_size(img)

    print("🔍 Scanning for schedules, tables, and note blocks...")
    detected_boxes = detect_major_boxes(img)
    print(f"   Found {len(detected_boxes)} major structural box(es).")

    masked_img = mask_drawing_boxes(img, detected_boxes)

    masked_path = "./output/masked_floor_plan.png"
    os.makedirs("./output", exist_ok=True)
    cv2.imwrite(masked_path, masked_img)

    try:
        shutil.rmtree(OUTPUT_DIR)
    except Exception:
        pass
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Use the tree-depth contour analyzer to find candidates
    print("🔍 Extracting candidate symbols with tree hierarchy search...")
    raw_symbols = find_symbols(masked_path)
    merged_symbols = merge_close(raw_symbols)

    # Save candidates to output directory
    extract_crops(masked_img, merged_symbols, SYMBOL_PAD, OUTPUT_DIR, "candidate")

    # Read the extracted template paths
    templates = [os.path.join(OUTPUT_DIR, x) for x in os.listdir(OUTPUT_DIR) if x.endswith(".png")]
    templates = deduplicate_templates(templates)
    templates = filter_by_black_pixel_ratio(templates)

    # Apply template matching
    raw_boxes = detect_symbols_ultra_fast(masked_path, templates, "./output/resultant.png", strict_thresh=0.75)
    clean_boxes = remove_global_duplicates(raw_boxes, overlap_thresh=0.20)
    final_filtered_boxes = filter_outlier_huge_boxes(clean_boxes, max_area_multiplier=6.0)

    return final_filtered_boxes

"""










# update of Z:
"""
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

# Tree Hierarchy & Geometric Constraints (v6)
WORK_DPI = 200
SYMBOL_PAD = 0.12
MERGE_DISTANCE = 15
MAX_ASPECT = 6.0

LEAF_MIN_DEPTH = 2          # Lowered to keep solid shapes at depth 2-3
PARENT_MIN_TEXT_SIZE = 25   # Combined with fill_ratio to filter text characters
PARENT_MAX_SIZE = 250
MAX_SYMBOL_AREA = 20000     # Maximum symbol area for wiring/grid drawings
MAX_SYMBOL_AREA_LEGEND = 80000  # Maximum symbol area for legend drawings


CALIBRATION_BASELINE = 3000   # All base thresholds tuned for this longest-side
MAX_UPSCALE_FACTOR = 4.0      # Cap upscaling to prevent interpolation blur
MIN_CANONICAL_SIZE = 800      # Absolute floor for normalized image size


# ==========================================
# DRAWING CLASSIFICATION & TREE HIERARCHY (v6)
# ==========================================

def compute_adaptive_params(img_shape):
    
    # Derives all geometric thresholds from the actual image dimensions.
    # Base values are calibrated for CALIBRATION_BASELINE (~3000px longest side).
    # Area thresholds scale with r²; length thresholds scale with r.
    
    h, w = img_shape[:2]
    longest = max(h, w)
    r = longest / CALIBRATION_BASELINE      # linear ratio
    r2 = r * r                              # area ratio

    return {
        # ---- Contour area bounds ----
        'min_contour_area':             max(30,    int(200 * r2)),
        'max_symbol_area':              max(500,   int(20000 * r2)),
        'max_symbol_area_legend':       max(2000,  int(80000 * r2)),

        # ---- Size bounds (linear) ----
        'parent_min_text_size':         max(6,     int(25 * r)),
        'leaf_min_short':               max(5,     int(20 * r)),
        'leaf_min_short_strict':        max(6,     int(25 * r)),
        'leaf_max_long':                max(50,    int(400 * r)),
        'leaf_min_solid_short':         max(3,     int(12 * r)),
        'asp_short_limit':              max(15,    int(100 * r)),

        # ---- Merge & crop ----
        'merge_distance':               max(3,     int(15 * r)),
        'min_crop_dim':                 max(5,     int(18 * r)),
        'min_crop_short_for_asp':       max(10,    int(40 * r)),

        # ---- Drawing classification ----
        'classify_area_min':            max(50,    int(200 * r2)),
        'classify_area_max':            max(5000,  int(20000 * r2)),

        # ---- Grid-wiring specific ----
        'grid_parent_area_skip':        max(500,   int(3000 * r2)),
        'shallow_leaf_count_thresh':    500,

        # ---- Legend specific ----
        'legend_noisy_count':           max(100,   int(1000 * r2)),
        'legend_noisy_area_min':        max(50,    int(200 * r2)),
        'legend_noisy_area_max':        max(5000,  int(80000 * r2)),
        'legend_parent_area_skip':      max(1500,  int(5000 * r2)),

        # ---- Box / table detection ----
        'box_min_w':                    max(30,    int(150 * r)),
        'box_min_h':                    max(20,    int(100 * r)),
        'box_kernel_scale_div':         50,

        # ---- Dimensionless (kept as-is) ----
        'min_extent':                   0.25,
        'max_aspect':                   MAX_ASPECT,
        'max_aspect_parent_child':      8.0,
        'fill_ratio_text':              0.8,
        'fill_ratio_solid':             0.9,
    }


def normalize_image_size(img, target_longest_side=CALIBRATION_BASELINE):
    
    # Normalizes image to canonical size. Caps upscale to avoid blur.
    # Returns (image, scale_factor) so coordinates can be remapped to original space.
    
    if img is None:
        return None, 1.0

    h, w = img.shape[:2]
    longest_side = max(h, w)
    scale = 1.0

    if longest_side < target_longest_side:
        # Cap the upscale to preserve edge quality
        raw_scale = target_longest_side / longest_side
        scale = min(raw_scale, MAX_UPSCALE_FACTOR)
        # But guarantee a minimum usable size
        if longest_side * scale < MIN_CANONICAL_SIZE:
            scale = MIN_CANONICAL_SIZE / longest_side
    elif longest_side > target_longest_side * 1.5:
        # Also downscale very large images for performance
        scale = target_longest_side / longest_side

    if abs(scale - 1.0) > 0.01:
        new_w = max(100, int(w * scale))
        new_h = max(100, int(h * scale))
        print(f"    [Normalizing {w}×{h} → {new_w}×{new_h} ({scale:.2f}×)]")
        interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        img = cv2.resize(img, (new_w, new_h), interpolation=interp)

    return img, scale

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


def is_text_char(w, h, fill_ratio, params):
    text_size = params['parent_min_text_size']
    return w < text_size and h < text_size and fill_ratio > params['fill_ratio_text']


def contour_extent(contour):
    # Ratio of contour area to bounding box area.
    area = cv2.contourArea(contour)
    if area == 0:
        return 0
    x, y, w, h = cv2.boundingRect(contour)
    bbox_area = w * h
    return area / bbox_area if bbox_area > 0 else 0


# ==========================================
# SYMBOL CANDIDATE DETECTION STRATEGY (v6)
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

    # Adaptive leaf depth threshold
    shallow_leaf_count = sum(1 for i in range(n)
                             if hier[i][2] == -1
                             and a_min < cv2.contourArea(contours[i]) < a_max
                             and 2 <= depth_map[i] < 4)
    leaf_depth_threshold = 4 if shallow_leaf_count > params['shallow_leaf_count_thresh'] else 2
    if leaf_depth_threshold != 2:
        print(f"    [noisy drawing: {shallow_leaf_count} shallow leaves, depth >= {leaf_depth_threshold}]")

    symbols = []

    for i in range(n):
        area = cv2.contourArea(contours[i])
        if area < a_min or area > a_max:
            continue

        x, y, w, h = cv2.boundingRect(contours[i])
        short, long_ = min(w, h), max(w, h)
        if short == 0:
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
                continue
            if fill_ratio > params['fill_ratio_solid']:
                continue
            if is_text_char(w, h, fill_ratio, params):
                continue

            real_asp_limit = params['max_aspect_parent_child'] if has_parent_child else params['max_aspect']
            if asp > real_asp_limit:
                continue
            if depth <= 2 and not has_parent_child and asp > 3:
                continue

            if depth >= 2 and short >= leaf_min_short and long_ <= leaf_max_long:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2),
                    "type": "fixture",
                })
        else:
            if depth < leaf_depth_threshold:
                continue
            if short < leaf_min_short or long_ > leaf_max_long:
                continue
            if short < leaf_min_short_strict and asp > 3:
                continue
            if asp > 3.5 and short < asp_short_limit:
                continue
            ext = contour_extent(contours[i])
            if ext < params['min_extent']:
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "fixture_solid",
            })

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

    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < a_min or area > a_max:
            continue

        x, y, w, h = cv2.boundingRect(contour)
        short, long_ = min(w, h), max(w, h)
        if short == 0:
            continue
        asp = long_ / short
        depth = depth_map[i]
        if asp > params['max_aspect']:
            continue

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

            if has_parent_child and area > legend_parent_area_skip:
                continue
            if fill_ratio > params['fill_ratio_solid']:
                continue
            if is_text_char(w, h, fill_ratio, params):
                continue

            real_asp_limit = params['max_aspect_parent_child'] if has_parent_child else params['max_aspect']
            if asp > real_asp_limit:
                continue

            if short >= leaf_min_short and long_ <= leaf_max_long:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                })
        else:
            ext = contour_extent(contours[i])
            if ext < params['min_extent']:
                continue
            if short < leaf_min_short_strict and asp > 3:
                continue
            if asp > 3.5 and short < asp_short_limit:
                continue
            if short < leaf_min_solid_short or long_ > leaf_max_long:
                continue
            if asp > params['max_aspect']:
                continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "symbol_solid",
            })

    return symbols


def find_symbols(image_input, params=None):
    
    # Auto-detect drawing type and extract symbols.
    # image_input: str (file path) OR ndarray (pre-loaded grayscale image).
    # Returns (symbols, params, scale_factor).
    
    if isinstance(image_input, str):
        img = cv2.imread(image_input, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return [], None, 1.0
    else:
        img = image_input.copy()

    img, scale = normalize_image_size(img)
    if img is None:
        return [], None, 1.0

    if params is None:
        params = compute_adaptive_params(img.shape)

    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dtype = classify_drawing(binary, params)
    print(f"    [drawing type: {dtype}]")

    if dtype == "grid_wiring":
        symbols = find_symbols_grid_wiring(binary, params)
    else:
        symbols = find_symbols_legend(binary, params)

    return symbols, params, scale


# ==========================================
# BOUNDING REGION MERGING & EXTRACTION (v6)
# ==========================================

def merge_close(symbols, params):
    # Merge nearby bounding regions using adaptive merge distance.
    distance = params['merge_distance']
    min_crop_dim = params['min_crop_dim']
    min_crop_short_for_asp = params['min_crop_short_for_asp']

    if not symbols:
        return []
    boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0]+s["bbox"][2],
              s["bbox"][1]+s["bbox"][3], s] for s in symbols]
    merged = True
    while merged:
        merged = False
        new_boxes, used = [], set()
        for i in range(len(boxes)):
            if i in used:
                continue
            bx1, by1, bx2, by2, sym = boxes[i]
            for j in range(i+1, len(boxes)):
                if j in used:
                    continue
                ax1, ay1, ax2, ay2, _ = boxes[j]
                if max(0, max(bx1, ax1)-min(bx2, ax2)) < distance and \
                   max(0, max(by1, ay1)-min(by2, ay2)) < distance:
                    bx1, by1 = min(bx1, ax1), min(by1, ay1)
                    bx2, by2 = max(bx2, ax2), max(by2, ay2)
                    used.add(j)
                    merged = True
            new_boxes.append([bx1, by1, bx2, by2, sym])
            used.add(i)
        boxes = new_boxes

    result = []
    for bx1, by1, bx2, by2, sym in boxes:
        w, h = bx2-bx1, by2-by1
        asp = max(w, h)/min(w, h) if min(w, h) > 0 else 0
        if w < min_crop_dim and h < min_crop_dim:
            continue
        if asp > 5 and (w < min_crop_short_for_asp or h < min_crop_short_for_asp):
            continue
        result.append({
            "bbox": (bx1, by1, w, h), "area": w*h,
            "depth": sym.get("depth", 0),
            "fill_ratio": sym.get("fill_ratio", 0),
            "type": sym.get("type", "?"),
            "asp": round(asp, 1),
        })
    return result

def remap_bbox(bbox, scale):
    # Convert a bbox from normalized space to original image space.
    x, y, w, h = bbox
    return (int(x / scale), int(y / scale), int(w / scale), int(h / scale))

def extract_crops(img_bgr, symbols, pad, output_dir, page_name, scale=1.0):
    
    # Extract symbol crops. Coordinates are remapped to original image space
    # when scale != 1.0. img_bgr should be the ORIGINAL (un-normalized) image.
    
    saved = []
    ih, iw = img_bgr.shape[:2]
    for idx, sym in enumerate(symbols):
        x, y, w, h = remap_bbox(sym["bbox"], scale)
        dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
        x1, y1 = max(0, x-dx), max(0, y-dy)
        x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
        if x2 <= x1 or y2 <= y1:
            continue
        crop = img_bgr[y1:y2, x1:x2]
        name = "%s_symbol_%04d.png" % (page_name, idx)
        cv2.imwrite(os.path.join(output_dir, name), crop)
        saved.append({"file": name, "bbox": [int(x1), int(y1), int(x2-x1), int(y2-y1)]})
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
        cv2.rectangle(vis, (x, y), (x+w, y+h), c, 2)
        cv2.putText(vis, str(idx), (x, max(y-5, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
    debug_path = os.path.join(output_dir, page_name + "_debug.png")
    cv2.imwrite(debug_path, vis)
    return debug_path


# ==========================================
# BOX & TABLE DETECTION (Original Pipeline)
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
    h_size = max(5, img.shape[1] // scale_div)   # was max(15, ...)
    v_size = max(5, img.shape[0] // scale_div)   # was max(15, ...)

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


def mask_drawing_boxes(img, boxes):
    
    # Fills detected boxes with solid white to isolate structural frames from the floor plan layout.
    
    masked_img = img.copy()
    for (x, y, w, h) in boxes:
        cv2.rectangle(masked_img, (x, y), (x + w, y + h), (255, 255, 255), -1)
    return masked_img


# ==========================================
# MATCH-FILTERING & POST-PROCESSING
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


def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png",
                               strict_thresh=0.75, main_scale=1.0):
    
    # Template matching with proper small-image handling.
    # main_scale: normalization scale factor of the main image,
    #             used to remap output coordinates to original image space.
    
    start_time = time.time()

    main_img = cv2.imread(main_img_path, 0)
    if main_img is None:
        print("Error loading main image.")
        return {}

    h_orig, w_orig = main_img.shape[:2]
    longest = max(h_orig, w_orig)

    # FIX: Only downscale if the image is actually large.
    # For small images, keep at native resolution — no forced minimum scale.
    if longest > 2000:
        SCALE = 2000.0 / longest
    else:
        SCALE = 1.0  # Don't upscale or force a floor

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

        # Template must be strictly smaller than search image
        if tpl_small.shape[0] >= main_small.shape[0] or tpl_small.shape[1] >= main_small.shape[1]:
            continue

        # -------- STAGE 1 BROAD SEARCH --------
        # Lower broad threshold for small images where signal is weaker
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

        # -------- STAGE 2 STRICT VERIFY --------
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
                # Remap to original (un-normalized) image coordinates
                rx = int(final_x / main_scale)
                ry = int(final_y / main_scale)
                rw = int(tw / main_scale)
                rh = int(th / main_scale)
                verified_boxes.append([rx, ry, rx + rw, ry + rh, max_val])

        # -------- APPLY NMS --------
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


def deduplicate_templates(template_paths, threshold=4, hash_size=8):
    
    # Deduplicate templates using a simple image hash (resize + threshold)
    # computed with OpenCV and NumPy, comparing via Hamming distance.
    
    hashes = {}
    unique_templates = []

    for path in template_paths:
        try:
            # 1. Read image in grayscale using OpenCV
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            # 2. Binarize using Otsu to focus purely on shape structure
            _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # 3. Resize to a tiny standard size to create a structural fingerprint
            resized = cv2.resize(binary, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
            # 4. Flatten to a 1D array of bits (0s and 1s)
            h = (resized > 127).astype(np.uint8).flatten()

            duplicate = False
            for existing_hash in hashes.values():
                # 5. Hamming distance: count of differing bits using NumPy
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


def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=6.0):
    filtered_dict = {}

    for group_id, boxes in tags_n_boxes.items():
        if not boxes:
            continue

        areas = [w * h for (x, y, w, h) in boxes]
        median_area = np.median(areas)
        max_allowed_area = median_area * max_area_multiplier

        valid_boxes = []
        for (x, y, w, h) in boxes:
            area = w * h
            if area <= max_allowed_area:
                valid_boxes.append((x, y, w, h))
            else:
                print(f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Group Median: {median_area})")

        if valid_boxes:
            filtered_dict[group_id] = valid_boxes

    return filtered_dict


def filter_by_black_pixel_ratio(template_paths, min_black_percent=0.2):
    valid_templates = []
    for path in template_paths:
        try:
            # Replaced PIL with OpenCV
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            total_pixels = img.size
            black_pixels = np.sum(img < 240)  # Equivalent to PIL's logic
            black_percent = (black_pixels / total_pixels) * 100

            if black_percent >= min_black_percent:
                valid_templates.append(path)
            else:
                print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
        except Exception as e:
            print(f"Error processing {path}: {e}")

    return valid_templates


def remove_global_duplicates(tags_n_boxes, overlap_thresh=0.20):
    flat_boxes = []
    for group_id, boxes in tags_n_boxes.items():
        for (x, y, w, h) in boxes:
            flat_boxes.append((group_id, x, y, w, h, w * h))

    flat_boxes = sorted(flat_boxes, key=lambda b: b[5], reverse=True)

    accepted_boxes = []
    filtered_dict = {}

    for group_id, x, y, w, h, area in flat_boxes:
        is_duplicate = False

        for (ax, ay, aw, ah) in accepted_boxes:
            ix1 = max(x, ax)
            iy1 = max(y, ay)
            ix2 = min(x + w, ax + aw)
            iy2 = min(y + h, ay + ah)

            iw = max(0, ix2 - ix1)
            ih = max(0, iy2 - iy1)

            if iw > 0 and ih > 0:
                inter_area = iw * ih
                min_area = min(area, aw * ah)

                if min_area > 0 and (inter_area / min_area) > overlap_thresh:
                    is_duplicate = True
                    break

                union_area = area + (aw * ah) - inter_area
                if (inter_area / union_area) > overlap_thresh:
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

    # Load original for final cropping
    img_orig_bgr = cv2.imread(str(path_obj))
    if img_orig_bgr is None:
        print(f"ERROR: Failed to load image: {image_path}")
        return None

    # Process (find_symbols handles normalization internally)
    raw_symbols, params, scale = find_symbols(str(path_obj))
    raw_count = len(raw_symbols)

    merged_symbols = merge_close(raw_symbols, params)
    print(f"  Detected raw structures: {raw_count} | Merged symbols: {len(merged_symbols)}")

    # Extract crops from ORIGINAL image with remapped coordinates
    crops = extract_crops(img_orig_bgr, merged_symbols, SYMBOL_PAD, image_out_dir, image_name, scale=scale)
    draw_debug(img_orig_bgr, merged_symbols, image_name, image_out_dir, scale=scale)

    all_details = []
    for crop_info, sym in zip(crops, merged_symbols):
        detail = dict(crop_info)
        # Remap bbox for the manifest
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
    
    # Full pipeline: mask structural boxes → find candidates → template match.
    # All coordinates are returned in ORIGINAL image space.
    
    # ---- Load ORIGINAL image (kept for final cropping) ----
    img_orig = cv2.imread(input_path)
    if img_orig is None:
        print("❌ Main image not found")
        return {}

    # ---- Normalize for processing ----
    img_norm, norm_scale = normalize_image_size(img_orig)
    params = compute_adaptive_params(img_norm.shape)

    print("🔍 Scanning for schedules, tables, and note blocks...")
    detected_boxes = detect_major_boxes(img_norm, params)
    print(f"   Found {len(detected_boxes)} major structural box(es).")

    masked_img = mask_drawing_boxes(img_norm, detected_boxes)

    # ---- Save masked image (for template matching later) ----
    masked_path = "./output/masked_floor_plan.png"
    os.makedirs("./output", exist_ok=True)
    cv2.imwrite(masked_path, masked_img)

    try:
        shutil.rmtree(OUTPUT_DIR)
    except Exception:
        pass
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # ---- Find candidates directly on the in-memory image ----
    print("🔍 Extracting candidate symbols with tree hierarchy search...")
    # Pass the grayscale masked image directly — avoid save/re-read cycle
    gray_masked = cv2.cvtColor(masked_img, cv2.COLOR_BGR2GRAY)
    raw_symbols, params, _ = find_symbols(gray_masked, params)
    merged_symbols = merge_close(raw_symbols, params)

    # Save candidate crops (from the normalized masked image)
    extract_crops(masked_img, merged_symbols, SYMBOL_PAD, OUTPUT_DIR, "candidate", scale=1.0)

    # ---- Template matching ----
    templates = [os.path.join(OUTPUT_DIR, x) for x in os.listdir(OUTPUT_DIR) if x.endswith(".png")]
    templates = deduplicate_templates(templates)
    templates = filter_by_black_pixel_ratio(templates)

    # Pass main_scale so coordinates are remapped to original space
    raw_boxes = detect_symbols_ultra_fast(
        masked_path, templates, "./output/resultant.png",
        strict_thresh=0.75, main_scale=norm_scale
    )
    clean_boxes = remove_global_duplicates(raw_boxes, overlap_thresh=0.20)
    final_filtered_boxes = filter_outlier_huge_boxes(clean_boxes, max_area_multiplier=6.0)

    return final_filtered_boxes

"""




# def detect_and_verify(main_img_path, template_path, output_name="result.png"):
#     # 1. Load Images
#     main_img = cv2.imread(main_img_path, 0)
#     tpl_img = cv2.imread(template_path, 0)
#
#     if main_img is None or tpl_img is None:
#         print(f"Error loading images.")
#         return 0, []
#
#     # 2. Extract Composite Feature
#     letter_tpl, letter_offset = isolate_composite_feature(tpl_img)
#
#     lx_off, ly_off = letter_offset
#     lh, lw = letter_tpl.shape
#     th, tw = tpl_img.shape
#
#     print(f"Composite Feature: Size {lw}x{lh} at {letter_offset}")
#
#     # 3. Stage 1: Broad Search (Low Threshold to catch everything)
#     res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
#     broad_thresh = 0.65
#     locs = np.where(res >= broad_thresh)
#     candidates = list(zip(*locs[::-1]))
#
#     print(f"Stage 1: Found {len(candidates)} candidates.")
#
#     verified_boxes = []
#
#     # 4. Stage 2: Strict Verification on Composite Feature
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
#         # Verify
#         res_letter = cv2.matchTemplate(roi, letter_tpl, cv2.TM_CCOEFF_NORMED)
#         _, max_val, _, _ = cv2.minMaxLoc(res_letter)
#
#         # STRICT THRESHOLD: 0.85
#         # Since we are matching the whole "B3" block, "B2" should score significantly lower.
#         if max_val > 0.80:
#             verified_boxes.append([x, y, x + tw, y + th, max_val])
#
#     # 5. NMS
#     verified_boxes = np.array(verified_boxes)
#     final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#
#     print(f"Stage 2: Verified {len(final_boxes)} matches.")
#
#     # 6. Visualization
#     full_img_color = cv2.imread(main_img_path)
#     for (x1, y1, x2, y2, score) in final_boxes:
#         cv2.rectangle(full_img_color, (x1, y1), (x2, y2), (0, 0, 255), 2)
#     cv2.imwrite(output_name, full_img_color)
#
#     return len(final_boxes), final_boxes



# --- Execution ---
# count, matches = detect_and_verify('./output/page_1.png', './output/selection_5.png', 'result_B3.png')
# print(f"Count: {count}")


