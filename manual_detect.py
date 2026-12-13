import cv2
import numpy as np
from PIL import Image
import imagehash


class TemplateMatcher:
    def __init__(self):
        pass

    def phash_similarity(self, img1, img2, threshold=0.9):
        """
        Compute perceptual hash similarity between two images.
        90% similarity = Hamming Distance ≤ 6 (for 64-bit hash)
        """
        hash1 = imagehash.phash(Image.fromarray(img1))
        hash2 = imagehash.phash(Image.fromarray(img2))

        diff = hash1 - hash2
        max_bits = 64
        similarity = 1 - (diff / max_bits)

        return similarity, diff

    def match(self, template_path, target_path, threshold=0.7):
        img = cv2.imread(target_path)
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        tpl = cv2.imread(template_path)
        tpl_gray = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)

        h, w = tpl_gray.shape

        # 1. Template Matching
        res = cv2.matchTemplate(img_gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        loc = np.where(res >= threshold)

        boxes = []
        scores = []

        for pt in zip(*loc[::-1]):
            x, y = pt
            boxes.append([x, y, w, h])
            scores.append(float(res[y, x]))

        # 2. NMS
        indices = cv2.dnn.NMSBoxes(boxes, scores, score_threshold=threshold, nms_threshold=0.1)

        matches = []
        if len(indices) > 0:
            for i in indices.flatten():
                x, y, w, h = boxes[i]
                score = scores[i]

                # Extract matched region for similarity evaluation
                matched_patch = img[y:y+h, x:x+w]

                # pHash similarity between template and patch
                sim, diff = self.phash_similarity(
                    cv2.resize(matched_patch, (w, h)),
                    cv2.resize(tpl, (w, h)),
                    threshold=0.9
                )

                matches.append({
                    "box": [x, y, w, h],
                    "template_score": score,
                    "phash_similarity": sim,
                    "phash_diff": diff
                })

        return matches


def manual_count(main_img_path, template_path):
    matcher = TemplateMatcher()
    results = matcher.match(template_path, main_img_path, threshold=0.8)

    img_out = cv2.imread(main_img_path)
    print(f"Final Matches: {len(results)}")

    for item in results:
        x, y, w, h = item["box"]
        score = item["template_score"]
        sim = item["phash_similarity"]

        cv2.rectangle(img_out, (x, y), (x + w, y + h), (255, 0, 0), 4)
        cv2.putText(img_out, f"T:{score:.2f} S:{sim:.2f}",
                    (x, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (0, 255, 0), 2)

    cv2.imwrite("matched_output_template.png", img_out)

    return len(results), results

manual_count('output_page_20.png', 'symbol_1.png')

