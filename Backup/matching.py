import cv2
import numpy as np


def unique_matches(loc):
    rects = []
    for pt in zip(*loc[::-1]):
        rects.append([int(pt[0]), int(pt[1]), w, h])
    # group overlapping rectangles
    rects, weights = cv2.groupRectangles(rects, groupThreshold=1, eps=0.5)
    print("Unique matches:", len(rects))


# Load images
big_img = cv2.imread("newPDF.png", cv2.IMREAD_COLOR)
template = cv2.imread("newtest.png", cv2.IMREAD_COLOR)
h, w = template.shape[:2]

# Template matching
result = cv2.matchTemplate(big_img, template, cv2.TM_CCOEFF_NORMED)

# Threshold for match quality
threshold = 0.8  # adjust depending on accuracy
loc = np.where(result >= threshold)

# unique_matches(loc)

# Loop through all detected points
for pt in zip(*loc[::-1]):  # (x, y) coordinates
    cv2.rectangle(big_img, pt, (pt[0] + w, pt[1] + h), (0, 255, 0), 2)


cv2.imwrite("multiple_matches10.jpg", big_img)