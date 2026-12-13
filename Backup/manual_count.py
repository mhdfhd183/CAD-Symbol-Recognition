import cv2
import numpy as np

def match_and_count_symbol_template(full_image_path, selected_symbol_path, threshold=0.10, save_matches=True, min_distance=5):
    # --- Load images (keep alpha if available) ---
    full_img = cv2.imread(full_image_path)
    symbol_img = cv2.imread(selected_symbol_path)

    if full_img is None:
        raise ValueError(f"Could not load full image: {full_image_path}")
    if symbol_img is None:
        raise ValueError(f"Could not load symbol image: {selected_symbol_path}")

    # --- Convert to grayscale (handle alpha) ---
    # if full_img.shape[-1] == 4:
    #     full_img = cv2.cvtColor(full_img, cv2.COLOR_BGRA2BGR)
    gray_full = cv2.cvtColor(full_img, cv2.COLOR_BGR2GRAY)

    # if symbol_img.shape[-1] == 4:
    #     symbol_img = cv2.cvtColor(symbol_img, cv2.COLOR_BGRA2BGR)
    gray_symbol = cv2.cvtColor(symbol_img, cv2.COLOR_BGR2GRAY)

    # --- Denoise slightly ---
    gray_full = cv2.GaussianBlur(gray_full, (3, 3), 0)
    gray_symbol = cv2.GaussianBlur(gray_symbol, (3, 3), 0)

    # --- Otsu thresholding to get crisp symbol shapes ---
    # _, th_full = cv2.threshold(gray_full, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th_full = cv2.adaptiveThreshold(gray_full, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                          cv2.THRESH_BINARY_INV, blockSize=15, C=10)
    # _, th_symbol = cv2.threshold(gray_symbol, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th_symbol = cv2.adaptiveThreshold(gray_symbol, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                          cv2.THRESH_BINARY_INV, blockSize=15, C=10)

    # --- Optional: Invert if symbol is dark on light background ---
    # if np.mean(th_symbol) > 127:
    #     th_symbol = cv2.bitwise_not(th_symbol)
    # if np.mean(th_full) > 127:
    #     th_full = cv2.bitwise_not(th_full)

    # --- Morphological cleanup (optional but helps) ---
    # kernel = np.ones((3, 3), np.uint8)
    # th_full = cv2.morphologyEx(th_full, cv2.MORPH_CLOSE, kernel)
    # th_symbol = cv2.morphologyEx(th_symbol, cv2.MORPH_CLOSE, kernel)

    # --- Template Matching ---
    result = cv2.matchTemplate(th_full, th_symbol, cv2.TM_CCOEFF_NORMED)
    loc = np.where(result >= threshold)

    h, w = th_symbol.shape
    points = list(zip(*loc[::-1]))  # [(x, y), ...]

    # --- Non-maximum suppression to avoid duplicates ---
    filtered_points = []
    for pt in points:
        if all(np.linalg.norm(np.array(pt) - np.array(prev_pt)) > min_distance for prev_pt in filtered_points):
            filtered_points.append(pt)

    count = len(filtered_points)

    # --- Optional visualization ---
    if save_matches:
        drawn_img = full_img.copy()
        for pt in filtered_points:
            cv2.rectangle(drawn_img, pt, (pt[0] + w, pt[1] + h), (255, 0, 0), 4)
        cv2.imwrite("matched_output_template_nms31.png", drawn_img)

    # print(f"✅ Detected {count} matches.")
    return count


def temp_match_and_count_symbol_template(full_image_path, selected_symbol_path, threshold=0.85, save_matches=True, min_distance=5):
    # --- Load images ---
    full_img = cv2.imread(full_image_path)
    symbol_img = cv2.imread(selected_symbol_path)

    if full_img is None:
        raise ValueError(f"Could not load full image: {full_image_path}")
    if symbol_img is None:
        raise ValueError(f"Could not load symbol image: {selected_symbol_path}")

    gray = cv2.cvtColor(full_img, cv2.COLOR_BGR2GRAY)

    # cv2.imwrite('file.png', gray)
    # gray_full = cv2.inRange(gray_full, 1, 255)
    # gray_full = cv2.dilate(gray.copy(), (3, 3), iterations=1)


    gray_symbol = cv2.cvtColor(symbol_img, cv2.COLOR_BGR2GRAY)
    # gray_symbol = cv2.dilate(gray_symbol, (3, 3), iterations=1)

    # --- Template Matching ---
    result = cv2.matchTemplate(gray, gray_symbol, cv2.TM_CCOEFF_NORMED)
    loc = np.where(result >= threshold)

    h, w = gray_symbol.shape
    points = list(zip(*loc[::-1]))  # [(x, y), ...]

    # --- Non-maximum suppression to remove close duplicates ---
    filtered_points = []
    for pt in points:
        if all(np.linalg.norm(np.array(pt) - np.array(prev_pt)) > min_distance for prev_pt in filtered_points):
            filtered_points.append(pt)

    count = len(filtered_points)

    # --- Draw matches ---
    if save_matches:
        import json

        rectangles = []
        drawn_img = cv2.cvtColor(gray.copy(), cv2.COLOR_GRAY2BGR)
        for pt in filtered_points:
            x, y = pt
            rectangles.append({
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h)
            })
            cv2.rectangle(drawn_img, pt, (pt[0] + w, pt[1] + h), (0, 255, 0), 2)
        cv2.imwrite("matched_output_template_nms32.png", drawn_img)
        with open("./output/rectangles.json", "w") as f:
            json.dump(rectangles, f)

    # print(f"✅ Found {count} unique matches (threshold={threshold}, min_distance={min_distance})")
    # print(f"{count}")
    return count

# match_and_count_symbol_template('output_symbols_clean22.png', 'symbol_921.png')

# img = './output/remove_transparent.png'
# template = './output/temp_cropped.png'
# warp_matrix = np.eye(2, 3, dtype=np.float32)
# (cc, warp_matrix) = cv2.findTransformECC(template, img, warp_matrix, cv2.MOTION_AFFINE)
#
# print(cc)
# print(warp_matrix)

