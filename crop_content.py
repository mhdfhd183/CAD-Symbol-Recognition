# import cv2
# import numpy as np
#
# def crop_exact_border(image_path, output_path):
#     # 1. Load Image
#     img = cv2.imread(image_path)
#     if img is None:
#         print(f"Error: Could not load {image_path}")
#         return
#
#     # 2. Convert to Grayscale
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#
#     # 3. Thresholding (Invert)
#     # Background becomes Black (0), Lines become White (255)
#     # This is crucial so findContours sees the box as an 'object'
#     _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
#
#     # 4. Find Contours (RETR_EXTERNAL)
#     # This retrieves only the outermost border, ignoring the 'A' and 'O' inside.
#     contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     if not contours:
#         print("No contours found.")
#         return
#
#     # 5. Get the largest contour (the box itself)
#     # We sort by area just in case there's tiny noise specks. The biggest one is our box.
#     c = max(contours, key=cv2.contourArea)
#
#     # 6. Get Exact Bounding Box
#     x, y, w, h = cv2.boundingRect(c)
#
#     # 7. Crop (No padding added here)
#     cropped_img = img[y:y+h, x:x+w]
#
#     # 8. Save
#     cv2.imwrite(output_path, cropped_img)
#     print(f"Saved: {output_path}")
#
# # --- Run for your files ---
# # crop_exact_border('temp_cropped.png', 'cropped_3.png')


import cv2
import numpy as np

def crop_exact_border(image_path, output_path):
    # 1. Load Image
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not load {image_path}")
        return

    # 2. Convert to Grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 3. Thresholding (Invert)
    # Background becomes Black (0), Content becomes White (255)
    # using 240 to catch anti-aliased edges or slight noise
    _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

    # 4. Find All Non-Zero Pixels
    # This grabs every single pixel that is NOT background.
    points = cv2.findNonZero(thresh)

    if points is None:
        print("No content found.")
        return

    # 5. Get Bounding Box
    # This creates a box around the extreme top, bottom, left, and right pixels found.
    x, y, w, h = cv2.boundingRect(points)

    # 6. Crop
    cropped_img = img[y:y+h, x:x+w]

    # 7. Save
    cv2.imwrite(output_path, cropped_img)
    print(f"Saved: {output_path}")

# Run the function
# crop_exact_content('input_file_1.png', 'cropped_1.png')