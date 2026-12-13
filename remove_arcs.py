import cv2
import numpy as np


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

def filter_by_black_pixel_ratio(template_paths, min_black_percent=15):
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

filter_by_black_pixel_ratio(['./extracted_symbols/symbols/sym_0083_c8.png'])
# filter_by_black_pixel_ratio(['./test_page.png'])