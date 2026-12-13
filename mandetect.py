import cv2
import numpy as np
import easyocr
from difflib import SequenceMatcher


class SmartTextMatcher:
    def __init__(self, use_gpu=False):
        print("Loading OCR Model...")
        self.reader = easyocr.Reader(['en'], gpu=use_gpu, verbose=False)
        print("OCR Ready.")

    def preprocess_crop(self, img):
        """Standard preprocessing to make text clearer."""
        if img is None or img.size == 0: return None
        h, w = img.shape[:2]
        # Crop 15% borders to remove box lines
        img = img[int(h * 0.15):int(h * 0.85), int(w * 0.15):int(w * 0.85)]
        if img.size == 0: return None
        # Upscale
        img = cv2.resize(img, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
        # Binarize
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # Pad
        return cv2.copyMakeBorder(binary, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=[255, 255, 255])

    def get_text(self, img):
        try:
            processed = self.preprocess_crop(img)
            results = self.reader.readtext(processed, detail=0)
            return " ".join(results).upper()
        except:
            return ""

    def normalize(self, text):
        """
        The Secret Sauce:
        1. Remove all non-alphanumeric noise (dots, dashes).
        2. Convert '0' (zero) to 'O' (letter) so A0 == AO.
        """
        # Keep only A-Z and 0-9
        clean = "".join([c for c in text if c.isalnum()])
        # Replace 0 with O to handle OCR confusion
        return clean.replace('0', 'O')

    def smart_text_compare(self, template_raw, candidate_raw):
        """
        Determines if the candidate text matches the template.
        """
        t = self.normalize(template_raw)
        c = self.normalize(candidate_raw)

        # Case 0: Template has no text? Always a match (Visual only).
        if not t: return True
        # Case 1: Candidate has no text? Fail.
        if not c: return False

        # Case 2: Containment (Handles "TA0" containing "A0")
        if t in c: return True

        # Case 3: Reverse Containment (Handles "A" inside "A0")
        if c in t: return True

        # Case 4: Fuzzy Match (Handles "PUMP" vs "PIMP" typo)
        ratio = SequenceMatcher(None, t, c).ratio()
        if ratio > 0.8: return True

        # Case 5: The "Key Character" Fallback
        # If template is short (like "AO" or "B0"), ensure the LETTER matches.
        # This prevents "AO" from matching "B0" (similarity is high, but key char differs)
        t_letters = [char for char in t if char.isalpha() and char != 'O']
        c_letters = [char for char in c if char.isalpha() and char != 'O']

        # If we found distinct letters (like 'A' or 'B') in both,
        # ensure they overlap.
        if t_letters and c_letters:
            # Check if any strong letter from template exists in candidate
            common = set(t_letters).intersection(set(c_letters))
            return len(common) > 0

        return False

    def match(self, template_path, target_path, threshold=0.7):
        img = cv2.imread(target_path)
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        tpl = cv2.imread(template_path)
        tpl_gray = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
        h, w = tpl_gray.shape

        # 1. Analyze Template
        tpl_text = self.get_text(tpl)
        has_text = len(tpl_text) > 0
        print(f"Template Text: '{tpl_text}' (Normalized: '{self.normalize(tpl_text)}')")

        # 2. Visual Scan
        res = cv2.matchTemplate(img_gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        loc = np.where(res >= threshold)

        boxes = []
        scores = []
        for pt in zip(*loc[::-1]):
            boxes.append([int(pt[0]), int(pt[1]), w, h])
            scores.append(float(res[pt[1], pt[0]]))

        indices = cv2.dnn.NMSBoxes(boxes, scores, score_threshold=threshold, nms_threshold=0.3)

        matches = []
        if len(indices) > 0:
            for i in indices.flatten():
                x, y, w, h = boxes[i]
                score = scores[i]

                # 3. Smart Verification
                if has_text:
                    crop = img[y:y + h, x:x + w]
                    cand_text = self.get_text(crop)

                    if self.smart_text_compare(tpl_text, cand_text):
                        matches.append([x, y, w, h, score, cand_text])
                    else:
                        print(f"Rejected: Expected '{tpl_text}' vs Found '{cand_text}'")
                else:
                    matches.append([x, y, w, h, score, ""])

        return matches


def manual_count(main_img_path, template_path):
    matcher = SmartTextMatcher()
    results = matcher.match(template_path, main_img_path, threshold=0.7)

    img_out = cv2.imread(main_img_path)
    print(f"Final Matches: {len(results)}")

    for (x, y, w, h, score, text) in results:
        cv2.rectangle(img_out, (x, y), (x + w, y + h), (255, 0, 0), 4)
        # cv2.putText(img_out, f"{text}", (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    cv2.imwrite("./output/matched_output_template_nms.png", img_out)
    return len(results)

manual_count('output_page_20.png', 'cropped_3.png')

# we can do without ocr too, using matplotlib