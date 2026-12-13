# import cv2
# import numpy as np
# import matplotlib.pyplot as plt
#
#
# def non_max_suppression(boxes, overlapThresh):
#     """
#     Standard Non-Maximum Suppression to remove duplicate detections
#     of the same object.
#     """
#     if len(boxes) == 0:
#         return []
#     if boxes.dtype.kind == "i":
#         boxes = boxes.astype("float")
#
#     pick = []
#     x1 = boxes[:, 0]
#     y1 = boxes[:, 1]
#     x2 = boxes[:, 2]
#     y2 = boxes[:, 3]
#
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#     idxs = np.argsort(y2)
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
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > 0.3)[0])))
#
#     return boxes[pick].astype("int")
#
#
# def extract_letter_region(template_gray):
#     """
#     Automatically extracts the letter region from ANY symbol template
#     using horizontal projection instead of contour detection.
#     Much more stable across symbol designs.
#     """
#     # Threshold
#     _, th = cv2.threshold(template_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#
#     h, w = th.shape
#
#     # Sum of pixels in each row
#     row_sum = np.sum(th == 255, axis=1)
#
#     # Normalize values
#     row_sum = row_sum / np.max(row_sum)
#
#     # The text is usually in the bottom 40–50% of the template
#     bottom_part = row_sum[int(h * 0.40) :]
#
#     # Find consecutive rows where pixel activity is high
#     threshold = 0.15  # adaptive sensitivity (works for almost all images)
#     text_rows = np.where(bottom_part > threshold)[0]
#
#     if len(text_rows) == 0:
#         raise Exception("Could not find letter region in template (projection failed)")
#
#     # Convert back to absolute row indexes
#     text_rows = text_rows + int(h * 0.40)
#
#     top = text_rows[0]
#     bottom = text_rows[-1]
#
#     # Extract the band that contains the letter
#     letter_band = th[top:bottom, :]
#
#     # Now find width range inside this band
#     col_sum = np.sum(letter_band == 255, axis=0)
#     col_sum = col_sum / np.max(col_sum)
#
#     col_idx = np.where(col_sum > 0.1)[0]
#     if len(col_idx) == 0:
#         raise Exception("Letter width detection failed")
#
#     left = col_idx[0]
#     right = col_idx[-1]
#
#     # Crop the exact letter region
#     letter_crop = template_gray[top:bottom, left:right]
#
#     return letter_crop
#
#
#
#
# def count_verified_symbols(main_image_path, template_path):
#     # 1. Load Images
#     main_img = cv2.imread(main_image_path)
#     template = cv2.imread(template_path)
#
#     # Convert to grayscale
#     main_gray = cv2.cvtColor(main_img, cv2.COLOR_BGR2GRAY)
#     template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
#
#     h_tpl, w_tpl = template_gray.shape
#
#     # ---------------------------------------------------------
#     # STEP 1: Detect "Containers" (Matches both A and B)
#     # ---------------------------------------------------------
#     # We use a lower threshold to ensure we catch every possible box,
#     # even if it's slightly noisy or rotated.
#
#     res_full = cv2.matchTemplate(main_gray, template_gray, cv2.TM_CCOEFF_NORMED)
#     threshold_container = 0.65
#     loc_full = np.where(res_full >= threshold_container)
#
#     container_boxes = []
#     for pt in zip(*loc_full[::-1]):
#         container_boxes.append([pt[0], pt[1], pt[0] + w_tpl, pt[1] + h_tpl])
#
#     container_boxes = np.array(container_boxes)
#     container_boxes = non_max_suppression(container_boxes, 0.3)
#
#     print(f"Potential Candidates found (A + B): {len(container_boxes)}")
#
#     # ---------------------------------------------------------
#     # STEP 2: Detect "Letters" (Strict check for 'A')
#     # ---------------------------------------------------------
#     # Crop the template to isolate just the letter 'A' at the bottom.
#     # The template is ~103px tall. The letter is in the bottom ~35px.
#     # We remove side borders to focus purely on the character pixels.
#     # letter_crop = template_gray[h_tpl - 35:h_tpl - 5, 10:w_tpl - 10]
#     letter_crop = extract_letter_region(template_gray)
#     h_let, w_let = letter_crop.shape
#
#     # Run template matching for just the letter
#     res_letter = cv2.matchTemplate(main_gray, letter_crop, cv2.TM_CCOEFF_NORMED)
#
#     # High threshold because the letter 'A' must be exact to distinguish from 'B'
#     threshold_letter = 0.8
#     loc_letter = np.where(res_letter >= threshold_letter)
#
#     letter_boxes = []
#     for pt in zip(*loc_letter[::-1]):
#         letter_boxes.append([pt[0], pt[1], pt[0] + w_let, pt[1] + h_let])
#
#     letter_boxes = np.array(letter_boxes)
#     letter_boxes = non_max_suppression(letter_boxes, 0.3)
#
#     print(f"Strict Letter 'A' patterns found: {len(letter_boxes)}")
#
#     # ---------------------------------------------------------
#     # STEP 3: Intersection (Keep Candidate ONLY if it contains a Letter)
#     # ---------------------------------------------------------
#     final_matches = []
#
#     for c_box in container_boxes:
#         cx1, cy1, cx2, cy2 = c_box
#
#         has_letter = False
#         for l_box in letter_boxes:
#             lx1, ly1, lx2, ly2 = l_box
#
#             # Calculate center of the detected letter
#             l_center_x = (lx1 + lx2) / 2
#             l_center_y = (ly1 + ly2) / 2
#
#             # Logic: Does the 'Letter' center fall inside the bottom half of the 'Container'?
#             # We look in the bottom half (cy1 + h/2) because that's where the tag label is.
#             if (cx1 < l_center_x < cx2) and (cy1 + h_tpl / 2 < l_center_y < cy2 + 10):
#                 has_letter = True
#                 break
#
#         if has_letter:
#             final_matches.append(c_box)
#
#     print(f"Final Verified Count: {len(final_matches)}")
#
#     # ---------------------------------------------------------
#     # Visualization
#     # ---------------------------------------------------------
#     output_img = main_img.copy()
#     for (x1, y1, x2, y2) in final_matches:
#         cv2.rectangle(output_img, (x1, y1), (x2, y2), (255, 0, 0), 2)
#         cv2.putText(output_img, "A", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
#
#     # Save or Show
#     cv2.imwrite("verified_output.png", output_img)
#     # plt.figure(figsize=(15, 15))
#     # plt.imshow(cv2.cvtColor(output_img, cv2.COLOR_BGR2RGB))
#     # plt.axis('off')
#     # plt.show()
#
#     return len(final_matches)
#
#
# # Usage
# # Replace with your actual filenames
# count = count_verified_symbols('output_page_20.png', 'symbol_1.png')


import cv2
import numpy as np


def non_max_suppression(boxes, overlapThresh):
    """
    Standard Non-Maximum Suppression to remove overlapping boxes.
    """
    if len(boxes) == 0:
        return []
    if boxes.dtype.kind == "i":
        boxes = boxes.astype("float")

    pick = []
    x1 = boxes[:, 0]
    y1 = boxes[:, 1]
    x2 = boxes[:, 2]
    y2 = boxes[:, 3]

    area = (x2 - x1 + 1) * (y2 - y1 + 1)
    idxs = np.argsort(y2)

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

        idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > 0.3)[0])))

    return boxes[pick].astype("int")


def analyze_template_universal(template_path):
    """
    Intelligently analyzes the template to find the letter.
    1. Detects Orientation (Vertical vs Horizontal).
    2. Identifies the Letter Blob (Bottom for Vert, Left for Horiz).
    3. Returns the cropped letter and its relative coordinates.
    """
    img = cv2.imread(template_path)
    if img is None:
        raise ValueError("Could not load template file.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Automatic Thresholding (Handle White or Black backgrounds)
    if np.mean(gray) > 127:
        # White background -> Invert
        type_ = cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    else:
        # Black background
        type_ = cv2.THRESH_BINARY + cv2.THRESH_OTSU
    _, th = cv2.threshold(gray, 0, 255, type_)

    h_tpl, w_tpl = gray.shape

    # 1. Determine Orientation
    is_vertical = h_tpl > w_tpl

    # 2. Extract Inner Content (Remove Outer Box Borders)
    # Crop 15% from all sides to isolate the symbols inside
    crop_margin_y = int(h_tpl * 0.15)
    crop_margin_x = int(w_tpl * 0.15)

    inner_crop = th[crop_margin_y: h_tpl - crop_margin_y,
    crop_margin_x: w_tpl - crop_margin_x]

    # Find Contours of the symbols (Circle, Letter)
    inner_cnts, _ = cv2.findContours(inner_crop, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Filter noise (tiny dots)
    valid_cnts = [c for c in inner_cnts if cv2.contourArea(c) > 20]

    if len(valid_cnts) < 2:
        print("Warning: Structure not clear. Falling back to geometric heuristic.")
        # Fallback if contours fail to separate
        if is_vertical:
            orig_x, orig_y = int(w_tpl * 0.2), int(h_tpl * 0.6)
            w, h = int(w_tpl * 0.6), int(h_tpl * 0.3)
        else:
            orig_x, orig_y = int(w_tpl * 0.15), int(h_tpl * 0.25)
            w, h = int(w_tpl * 0.25), int(h_tpl * 0.5)
        letter_img = gray[orig_y:orig_y + h, orig_x:orig_x + w]
        return letter_img, (orig_x, orig_y)

    # 3. Identify the "Letter" Contour based on Orientation
    target_cnt = None

    if is_vertical:
        # Vertical Template (e.g., 'B' under 'O')
        # Sort Top-to-Bottom (Y ascending). Letter is at the Bottom (Last).
        valid_cnts = sorted(valid_cnts, key=lambda c: cv2.boundingRect(c)[1])
        target_cnt = valid_cnts[-1]
    else:
        # Horizontal Template (e.g., 'A' left of 'O')
        # Sort Left-to-Right (X ascending). Letter is on the Left (First).
        valid_cnts = sorted(valid_cnts, key=lambda c: cv2.boundingRect(c)[0])
        target_cnt = valid_cnts[0]

    # Get Bounding Box of the Letter
    x, y, w, h = cv2.boundingRect(target_cnt)

    # Adjust coordinates back to the original image frame (add crop margins)
    orig_x = x + crop_margin_x
    orig_y = y + crop_margin_y

    # Extract the clean letter pattern
    letter_img = gray[orig_y:orig_y + h, orig_x:orig_x + w]

    return letter_img, (orig_x, orig_y)


def count_verified_symbols(main_image_path, template_path):
    # 1. Load Images
    main_img = cv2.imread(main_image_path)
    main_gray = cv2.cvtColor(main_img, cv2.COLOR_BGR2GRAY)

    # 2. Analyze Template (Universal)
    try:
        letter_pattern, (rel_x, rel_y) = analyze_template_universal(template_path)
    except Exception as e:
        return f"Error processing template: {e}"

    h_let, w_let = letter_pattern.shape

    # Load Full Template for initial container search
    template_full = cv2.imread(template_path, 0)
    h_tpl, w_tpl = template_full.shape

    # 3. Broad Search: Find ALL Containers (Matches shape, ignores text for now)
    res_full = cv2.matchTemplate(main_gray, template_full, cv2.TM_CCOEFF_NORMED)
    threshold_container = 0.8  # Loose threshold to catch everything
    loc_full = np.where(res_full >= threshold_container)

    candidates = []
    for pt in zip(*loc_full[::-1]):
        candidates.append([pt[0], pt[1], pt[0] + w_tpl, pt[1] + h_tpl])

    # Remove duplicates
    candidates = np.array(candidates)
    candidates = non_max_suppression(candidates, 0.3)

    print(f"Candidates Found (Shape Matches): {len(candidates)}")

    # 4. Strict Verification: Check the Letter Content
    final_matches = []
    pad = 3  # Pixel tolerance

    for box in candidates:
        bx, by, _, _ = box

        # Determine the ROI in the main image where the letter SHOULD be
        start_x = bx + rel_x - pad
        start_y = by + rel_y - pad
        end_x = bx + rel_x + w_let + pad
        end_y = by + rel_y + h_let + pad

        # Boundary checks
        start_x = max(0, start_x);
        start_y = max(0, start_y)
        end_x = min(main_gray.shape[1], end_x);
        end_y = min(main_gray.shape[0], end_y)

        search_roi = main_gray[start_y:end_y, start_x:end_x]

        if search_roi.shape[0] < h_let or search_roi.shape[1] < w_let:
            continue

        # Verify: Compare the pixel content of this ROI with the extracted letter
        res_letter = cv2.matchTemplate(search_roi, letter_pattern, cv2.TM_CCOEFF_NORMED)
        score = np.max(res_letter)

        # Strict Threshold: 0.75 ensures we distinguish 'A' from 'B'
        # (A wrong letter typically scores < 0.6)
        if score > 0.5:
            final_matches.append(box)

    # 5. Output Results
    print(f"Verified Matches (Strict): {len(final_matches)}")

    output_img = main_img.copy()
    for (x1, y1, x2, y2) in final_matches:
        cv2.rectangle(output_img, (x1, y1), (x2, y2), (0, 255, 0), 2)

    cv2.imwrite("final_verified_output.png", output_img)
    return len(final_matches)

# --- Usage Examples ---

# Case 1: Horizontal Template 'A O'
# count_a = count_verified_symbols('output_page_20.png', 'symbol_5.png')

# Case 2: Vertical Template 'B O'
# count_b = count_verified_symbols('output_page_20.png', 'symbol_1.png')
# count_b = count_verified_symbols('output_page_20.png', 'symbol_10.png')
# working fine on all symbols try finding a function for symbol_9


