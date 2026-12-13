import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim


def count_symbols(image_path, treshold):
    img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)
    gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
    binary = cv2.GaussianBlur(gray, (3, 3), 0)
    tresh = cv2.adaptiveThreshold(binary, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, blockSize=15, C=10)
    contours, _ = cv2.findContours(tresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    symbol_dict = {}
    group_id = 0

    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        if area < 50:
            continue
        aspect_ratio = float(w) / h
        if aspect_ratio < 0.2:
            continue
        symbol = binary[y:y + h, x:x + w]
        # symbol = cv2.resize(symbol, (42, 42))
        symbol = cv2.dilate(symbol, (3, 3), iterations=1)
        mean_val = np.mean(symbol)
        matched = False

        # Compare with existing symbols using SSIM
        for gid, data in symbol_dict.items():
            if abs(mean_val - data["mean"]) > 10:  # skip very different symbols quickly
                continue
            try:
                score = ssim(symbol, data["image"])
                if score >= treshold:
                    symbol_dict[gid]["count"] += 1
                    matched = True
                    break
            except:
                pass

        # Create new group if no match
        if not matched:
            symbol_dict[group_id] = {"image": symbol, "mean": mean_val, "count": 1}
            group_id += 1

    for gid, data in symbol_dict.items():
        # if data['count'] > 12:
        # data["image"] = cv2.resize(data["image"], (42, 42))
        cv2.imwrite(f"./output/symbol_{gid}_count_{data['count']}.png", data["image"])
            # print(f"Symbol {gid}: count = {data['count']}")


    # print(f"✅ Total unique symbols: {len(symbol_dict)}")



count_symbols('remove_transparent.png', 0.1)



# import cv2
# import numpy as np
# import os
#
# os.makedirs('./output_pages', exist_ok=True)
#
# def non_max_suppression(points, min_dist=5):
#     """Removes points that are too close to each other."""
#     filtered = []
#     for pt in points:
#         if all(np.linalg.norm(np.array(pt) - np.array(prev_pt)) > min_dist for prev_pt in filtered):
#             filtered.append(pt)
#     print(len(filtered))
#     return len(filtered)
#
#
# def count_symbols(image_path, template_threshold=0.8, min_distance=5):
#     """
#     Groups and counts repeating symbols in an image using template matching and NMS.
#     """
#     img = cv2.imread(image_path)
#     if img is None:
#         raise ValueError(f"Cannot load image: {image_path}")
#
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     binary = cv2.inRange(gray, 1, 255)
#     thresh = cv2.adaptiveThreshold(
#         binary, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#         cv2.THRESH_BINARY_INV, blockSize=15, C=10
#     )
#
#     contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     symbol_dict = {}
#     group_id = 0
#
#     for cnt in contours:
#         x, y, w, h = cv2.boundingRect(cnt)
#         area = cv2.contourArea(cnt)
#         if area < 50:
#             continue
#
#         aspect_ratio = float(w) / h
#         if aspect_ratio < 0.2:
#             continue
#
#         symbol = binary[y:y + h, x:x + w]
#         # symbol = cv2.resize(symbol, (32, 32))
#
#         res = cv2.matchTemplate(binary, symbol, cv2.TM_CCOEFF_NORMED)
#         loc = np.where(res >= template_threshold)
#         symbol_dict[group_id] = {"image": symbol, "count": non_max_suppression(list(zip(*loc[::-1])))}
#         group_id += 1
#
#
#     # --- Save high-frequency symbols ---
#     for gid, data in symbol_dict.items():
#         if data['count'] > 12:
#             symbol_resized = cv2.resize(data["image"], (42, 42))
#             cv2.imwrite(f"output_pages/symbol_{gid}_count_{data['count']}.png", symbol_resized)
#
#     print(f"✅ Total unique symbols: {len(symbol_dict)}")
#     for gid, data in symbol_dict.items():
#         print(f"Symbol {gid}: count = {data['count']}")
#
# # Example:
# count_symbols('temp1.png')
