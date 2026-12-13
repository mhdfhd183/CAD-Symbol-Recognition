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


def get_circularity(cnt):
    """
    Calculates circularity: 4*pi*Area / Perimeter^2
    Perfect Circle = 1.0
    Square = 0.785
    Complex Letter (A, M, K) = < 0.4
    """
    area = cv2.contourArea(cnt)
    perimeter = cv2.arcLength(cnt, True)
    if perimeter == 0:
        return 0
    return (4 * np.pi * area) / (perimeter * perimeter)


def analyze_template_universal(template_path):
    """
    Analyzes the template to find the 'Letter' component based on shape complexity,
    ignoring position (top/bottom/left/right).
    """
    img = cv2.imread(template_path)
    if img is None:
        raise ValueError("Could not load template file.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. Automatic Thresholding
    # Invert if the background is white (common in CAD symbols)
    if np.mean(gray) > 127:
        type_ = cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    else:
        type_ = cv2.THRESH_BINARY + cv2.THRESH_OTSU

    _, th = cv2.threshold(gray, 0, 255, type_)

    h_tpl, w_tpl = gray.shape

    # 2. Find Contours
    cnts, _ = cv2.findContours(th, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    candidates = []

    for c in cnts:
        area = cv2.contourArea(c)
        # Filter noise (dots) and the massive outer box (if connected to border)
        if area < 30:
            continue

        # Get Bounding Box
        x, y, w, h = cv2.boundingRect(c)

        # Filter out the full Template Frame (approx size of image)
        if w > w_tpl * 0.9 and h > h_tpl * 0.9:
            continue

        # Calculate Circularity (The "Shape Factor")
        circ = get_circularity(c)
        candidates.append({'cnt': c, 'circ': circ, 'bbox': (x, y, w, h)})

    if not candidates:
        raise ValueError("No distinct shapes found inside the template.")

    # 3. Identify the Letter
    # Sort by circularity ASCENDING.
    # The "Letter" (A) is complex -> Low circularity (approx 0.2 - 0.4).
    # The "Anchor" (O) is simple -> High circularity (approx 0.8 - 1.0).
    candidates.sort(key=lambda x: x['circ'])

    # The most complex shape is our target letter
    target = candidates[0]

    x, y, w, h = target['bbox']

    # Extract the letter pattern
    letter_img = th[y:y + h, x:x + w]

    # Return the cropped letter and its relative coordinates in the template
    return letter_img, (x, y)


def count_verified_symbols(main_image_path, template_path):
    # 1. Load Main Image
    main_img = cv2.imread(main_image_path)
    if main_img is None:
        print("Error: Main image not found.")
        return 0
    main_gray = cv2.cvtColor(main_img, cv2.COLOR_BGR2GRAY)

    # 2. Analyze Template Intelligently
    try:
        letter_pattern, (rel_x, rel_y) = analyze_template_universal(template_path)
    except Exception as e:
        print(f"Error processing template: {e}")
        return 0

    h_let, w_let = letter_pattern.shape

    # Load Full Template for the initial "Container" search
    template_full = cv2.imread(template_path, 0)
    h_tpl, w_tpl = template_full.shape

    # 3. Broad Search: Find ALL Containers (Matches the box shape first)
    # This is faster than searching for tiny letters everywhere.
    res_full = cv2.matchTemplate(main_gray, template_full, cv2.TM_CCOEFF_NORMED)
    threshold_container = 0.65  # Moderate threshold to catch rotated/noisy boxes
    loc_full = np.where(res_full >= threshold_container)

    candidates = []
    for pt in zip(*loc_full[::-1]):
        candidates.append([pt[0], pt[1], pt[0] + w_tpl, pt[1] + h_tpl])

    # Remove duplicates
    candidates = np.array(candidates)
    candidates = non_max_suppression(candidates, 0.3)

    print(f"Potential Containers Found: {len(candidates)}")

    # 4. Strict Verification: Check if the 'Letter' exists inside the container
    final_matches = []
    pad = 5  # Allow slight shift

    for box in candidates:
        bx, by, _, _ = box

        # Calculate where the letter SHOULD be inside this box
        start_x = bx + rel_x - pad
        start_y = by + rel_y - pad
        end_x = bx + rel_x + w_let + pad
        end_y = by + rel_y + h_let + pad

        # Boundary checks
        start_x = max(0, start_x)
        start_y = max(0, start_y)
        end_x = min(main_gray.shape[1], end_x)
        end_y = min(main_gray.shape[0], end_y)

        search_roi = main_gray[start_y:end_y, start_x:end_x]

        if search_roi.shape[0] < h_let or search_roi.shape[1] < w_let:
            continue

        # Pre-process ROI to match the binary nature of the letter template
        # (Optional, but helps if lighting varies)
        if np.mean(search_roi) > 127:  # If white background
            _, search_roi_th = cv2.threshold(search_roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        else:
            _, search_roi_th = cv2.threshold(search_roi, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Match the LETTER pattern specifically
        res_letter = cv2.matchTemplate(search_roi_th, letter_pattern, cv2.TM_CCOEFF_NORMED)
        score = np.max(res_letter)

        # Strict Threshold for the Letter (0.5 - 0.6 is usually good for binary shapes)
        if score > 0.3:
            final_matches.append(box)

    # 5. Output Results
    print(f"Verified Matches (Letter Confirmed): {len(final_matches)}")

    output_img = main_img.copy()
    for (x1, y1, x2, y2) in final_matches:
        # Draw green box around the whole symbol
        cv2.rectangle(output_img, (x1, y1), (x2, y2), (0, 255, 0), 2)
        # Draw small red box around where the letter was found
        cv2.rectangle(output_img, (x1 + rel_x, y1 + rel_y), (x1 + rel_x + w_let, y1 + rel_y + h_let), (0, 0, 255), 1)

    cv2.imwrite("final_verified_output.png", output_img)
    return len(final_matches)

count_verified_symbols('output_page_20.png', 'symbol_5.png')

# this script works fine on all symbols, except symbol 5 cos its not clear