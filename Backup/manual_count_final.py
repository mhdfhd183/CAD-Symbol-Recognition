import cv2
import numpy as np


def non_max_suppression(boxes, overlapThresh=0.3):
    """
    Standard Non-Maximum Suppression.
    """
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

    return boxes[pick].astype("int")


def isolate_composite_feature(tpl_img):
    """
    Identifies ALL solid components (Text/Shapes) and creates a
    Composite Bounding Box covering them all.
    This ensures we match 'B3' as a whole, not just 'B'.
    """
    _, thresh = cv2.threshold(tpl_img, 127, 255, cv2.THRESH_BINARY_INV)
    cnts, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    h_img, w_img = tpl_img.shape
    total_area = h_img * w_img

    solid_parts = []

    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        c_area = cv2.contourArea(c)

        # 1. Filter: Ignore Noise (<0.5%) and Frames (>95%)
        if c_area < total_area * 0.95 and c_area > total_area * 0.005:
            roi = thresh[y:y + h, x:x + w]
            non_zero = cv2.countNonZero(roi)
            # Fill Ratio Calculation
            fill_ratio = non_zero / (w * h) if (w * h) > 0 else 0

            # 2. Select Solid Components (Text/Filled Shapes)
            # Threshold 0.20 separates thin frames from solid text
            if fill_ratio > 0.20:
                solid_parts.append((x, y, w, h))

    # If no solid parts (e.g. empty box), fallback to whole image
    if not solid_parts:
        return tpl_img, (0, 0)

    # 3. Compute Union Bounding Box of all solids
    min_x, min_y = w_img, h_img
    max_x, max_y = 0, 0

    for (x, y, w, h) in solid_parts:
        min_x = min(min_x, x)
        min_y = min(min_y, y)
        max_x = max(max_x, x + w)
        max_y = max(max_y, y + h)

    # Add a tiny margin to ensure we catch the edges
    margin = 1
    min_x = max(0, min_x - margin)
    min_y = max(0, min_y - margin)
    max_x = min(w_img, max_x + margin)
    max_y = min(h_img, max_y + margin)

    crop = tpl_img[min_y:max_y, min_x:max_x]
    return crop, (min_x, min_y)


def detect_and_verify(main_img_path, template_path, output_name="result.png"):
    # 1. Load Images
    main_img = cv2.imread(main_img_path, 0)
    tpl_img = cv2.imread(template_path, 0)

    if main_img is None or tpl_img is None:
        print(f"Error loading images.")
        return 0, []

    # 2. Extract Composite Feature
    letter_tpl, letter_offset = isolate_composite_feature(tpl_img)

    lx_off, ly_off = letter_offset
    lh, lw = letter_tpl.shape
    th, tw = tpl_img.shape

    print(f"Composite Feature: Size {lw}x{lh} at {letter_offset}")

    # 3. Stage 1: Broad Search (Low Threshold to catch everything)
    res = cv2.matchTemplate(main_img, tpl_img, cv2.TM_CCOEFF_NORMED)
    broad_thresh = 0.65
    locs = np.where(res >= broad_thresh)
    candidates = list(zip(*locs[::-1]))

    print(f"Stage 1: Found {len(candidates)} candidates.")

    verified_boxes = []

    # 4. Stage 2: Strict Verification on Composite Feature
    for (x, y) in candidates:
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

        # STRICT THRESHOLD: 0.85
        # Since we are matching the whole "B3" block, "B2" should score significantly lower.
        if max_val > 0.80:
            verified_boxes.append([x, y, x + tw, y + th, max_val])

    # 5. NMS
    verified_boxes = np.array(verified_boxes)
    final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)

    print(f"Stage 2: Verified {len(final_boxes)} matches.")

    # 6. Visualization
    full_img_color = cv2.imread(main_img_path)
    for (x1, y1, x2, y2, score) in final_boxes:
        cv2.rectangle(full_img_color, (x1, y1), (x2, y2), (0, 0, 255), 2)
    cv2.imwrite(output_name, full_img_color)

    return len(final_boxes), final_boxes

# --- Execution ---
# count, matches = detect_and_verify('./output/page_1.png', './output/selection_5.png', 'result_B3.png')
# print(f"Count: {count}")
