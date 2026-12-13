import cv2
import numpy as np
import os

def non_max_suppression(boxes, overlapThresh):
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

        idxs = np.delete(idxs, np.concatenate(([last],
            np.where(overlap > overlapThresh)[0])))

    return boxes[pick].astype("int")

def get_best_match_in_region(img_gray, template, start_x, start_y, search_range=2):
    """
    Searches around (start_x, start_y) +/- search_range to find the alignment
    that minimizes the pixel difference.
    Returns: (best_score, best_crop, best_x, best_y)
    Score is the 'Bad Pixel Ratio'.
    """
    h, w = template.shape
    best_score = 1.0 # Initialize with worst score (100% bad)
    best_x, best_y = start_x, start_y
    best_crop = None

    for dy in range(-search_range, search_range + 1):
        for dx in range(-search_range, search_range + 1):
            curr_x = start_x + dx
            curr_y = start_y + dy
            
            # Boundary check
            if curr_y < 0 or curr_x < 0 or curr_y + h > img_gray.shape[0] or curr_x + w > img_gray.shape[1]:
                continue
            
            crop = img_gray[curr_y:curr_y+h, curr_x:curr_x+w]
            
            # Metric 1: Pixel Difference (Intensity)
            diff = cv2.absdiff(crop, template)
            _, diff_mask = cv2.threshold(diff, 35, 255, cv2.THRESH_BINARY)
            bad_pixels = cv2.countNonZero(diff_mask)
            total_pixels = w * h
            pixel_score = bad_pixels / total_pixels
            
            if pixel_score < best_score:
                best_score = pixel_score
                best_x = curr_x
                best_y = curr_y
                best_crop = crop
                
    return best_score, best_crop, best_x, best_y

def verify_binary_structure(crop, template, threshold=0.08):
    """
    Final binary check on the *best aligned* crop.
    """
    if crop is None: return False
    
    blur_c = cv2.GaussianBlur(crop, (3,3), 0)
    blur_t = cv2.GaussianBlur(template, (3,3), 0)
    
    _, bin_c = cv2.threshold(blur_c, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, bin_t = cv2.threshold(blur_t, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    xor_diff = cv2.bitwise_xor(bin_c, bin_t)
    diff_count = cv2.countNonZero(xor_diff)
    ratio = diff_count / (crop.shape[0] * crop.shape[1])
    
    return ratio < threshold

def match_templates(target_path, template_paths, output_path, match_threshold=0.45):
    print(f"Processing target: {target_path}")
    
    if not os.path.exists(target_path):
        print(f"Error: Target image not found at {target_path}")
        return

    img_rgb = cv2.imread(target_path)
    img_gray = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2GRAY)
    
    all_boxes = []

    for template_path in template_paths:
        if not os.path.exists(template_path):
            print(f"Warning: Template not found at {template_path}, skipping.")
            continue
            
        template = cv2.imread(template_path, 0)
        if template is None: continue
        w, h = template.shape[::-1]

        # 1. Broad Phase: Very Loose Detection (0.45)
        res = cv2.matchTemplate(img_gray, template, cv2.TM_CCOEFF_NORMED)
        loc = np.where(res >= match_threshold)

        count_raw = 0
        count_verified = 0
        
        for pt in zip(*loc[::-1]):
            x_raw, y_raw = pt[0], pt[1]
            
            # 2. Optimization Phase: Find best alignment locally
            # Search +/- 2 pixels to minimize pixel difference
            score, optimized_crop, x_opt, y_opt = get_best_match_in_region(img_gray, template, x_raw, y_raw, search_range=2)
            
            # 3. Verification Phase: Strict checks on the optimized match
            
            # Check A: Pixel Difference Score (from optimization)
            # Must be very low (e.g., < 0.05) to be a "Valid" match.
            if score > 0.05: 
                continue
                
            # Check B: Binary Structure
            if not verify_binary_structure(optimized_crop, template, threshold=0.08):
                continue

            all_boxes.append([x_opt, y_opt, x_opt + w, y_opt + h])
            count_verified += 1
            count_raw += 1
        
        print(f"  Template {os.path.basename(template_path)}: {count_raw} raw matches -> {count_verified} verified.")

    if not all_boxes:
        print("No matches found after verification.")
        cv2.imwrite(output_path, img_rgb)
        return

    # Convert to numpy array
    boxes = np.array(all_boxes)
    
    # Apply NMS
    print("Applying Non-Maximum Suppression...")
    pk_boxes = non_max_suppression(boxes, 0.3)
    print(f"Final matches after NMS: {len(pk_boxes)}")

    for (x1, y1, x2, y2) in pk_boxes:
        cv2.rectangle(img_rgb, (x1, y1), (x2, y2), (0, 0, 255), 2)

    cv2.imwrite(output_path, img_rgb)
    print(f"Result saved to {output_path}")

if __name__ == "__main__":
    # Task 1
    target1 = './output/final_verified_output.png'
    templates1 = [
        './output/selection.png',
        './output/selection_4.png',
        './output/selection_7.png',
        './output/selection_8.png',
        './symbol_5.png',
        './symbol_10411.png',
        './symbol_11.png'
    ]
    output1 = './output/matched_result_1.png'
    # Use loose detection, strict verification
    match_templates(target1, templates1, output1, match_threshold=0.45)

    print("-" * 30)

    # Task 2
    target2 = './output/page_1.png'
    templates2 = [
        './output/selection_1.png',
        './output/selection_5.png'
    ]
    output2 = './output/matched_result_2.png'
    match_templates(target2, templates2, output2, match_threshold=0.45)
