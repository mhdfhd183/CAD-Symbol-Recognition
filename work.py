# Basic PDF operations
# import fitz
#
# pdf_path = "E1-01CJ___FIRST_FLOOR_PLAN_JACKSON_CLINIC_PART_C_-_LIGHTING.pdf"
# doc = fitz.open(pdf_path)
#
# page = doc[0]
# drawings = page.get_drawings()
#
# boxes = []
# for d in drawings:
#     bbox = fitz.Rect(d["rect"])  # bounding box
#     boxes.append(bbox)
#
# print("Total objects:", len(boxes))
# print("Example box:", boxes[0])

# See all drawings at once
# import fitz  # PyMuPDF
# import cv2
# import numpy as np
#
# pdf_path = "E1-01CJ___FIRST_FLOOR_PLAN_JACKSON_CLINIC_PART_C_-_LIGHTING.pdf"
# doc = fitz.open(pdf_path)
#
# page = doc[0]  # first page
# drawings = page.get_drawings()
#
# boxes = []
# for d in drawings:
#     bbox = fitz.Rect(d["rect"])  # bounding box of vector object
#     boxes.append(bbox)
#
# print("Total objects:", len(boxes))
# print("Example box:", boxes[0])
#
# # 🔹 Function to visualize all drawing objects
# def show_drawings(page, boxes, zoom=4):  # higher zoom = clearer
#     pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
#     img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
#
#     # Writable copy
#     img_data = img_data.copy()
#
#     # Draw bounding boxes
#     for box in boxes:
#         x0, y0, x1, y1 = int(box.x0 * zoom), int(box.y0 * zoom), int(box.x1 * zoom), int(box.y1 * zoom)
#         cv2.rectangle(img_data, (x0, y0), (x1, y1), (0, 255, 0), 1)
#
#     cv2.namedWindow("Extracted Drawings", cv2.WINDOW_NORMAL)
#     cv2.imshow("Extracted Drawings", img_data)
#     cv2.waitKey(0)
#     cv2.destroyAllWindows()
#
# show_drawings(page, boxes)


# See all drawings one by one
# import fitz  # PyMuPDF
# import cv2
# import numpy as np
#
# pdf_path = "E1-01CJ___FIRST_FLOOR_PLAN_JACKSON_CLINIC_PART_C_-_LIGHTING.pdf"
# doc = fitz.open(pdf_path)
#
# page = doc[0]  # first page
# drawings = page.get_drawings()
#
# boxes = [fitz.Rect(d["rect"]) for d in drawings]
# print("Total objects:", len(boxes))
#
# def extract_drawings(page, boxes, zoom=4):
#     """Extract each drawing into a separate image."""
#     pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
#     img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
#
#     if pix.n == 4:
#         img_data = cv2.cvtColor(img_data, cv2.COLOR_RGBA2RGB)
#
#     results = []
#     for i, box in enumerate(boxes):
#         x0, y0, x1, y1 = int(box.x0 * zoom), int(box.y0 * zoom), int(box.x1 * zoom), int(box.y1 * zoom)
#
#         # Ensure bounding box is valid
#         if x1 > x0 and y1 > y0:
#             cropped = img_data[y0:y1, x0:x1].copy()
#             results.append(cropped)
#
#     return results
#
# # Extract all drawings
# drawings_imgs = extract_drawings(page, boxes)
#
# # Show them one by one
# for i, drawing in enumerate(drawings_imgs):
#     cv2.imshow("Drawing", drawing)
#     key = cv2.waitKey(0) & 0xFF
#     if key == ord("q"):  # quit early
#         break
# cv2.destroyAllWindows()

# A hybrid pyramidal approach (multi-scale)

import random

print(random.randint(0,1))