import os

import cv2
import numpy as np

def extract_symbols(input_path, output_path, line_min_length=150):
    # 1. Load the image
    img = cv2.imread(input_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2. Create a binary mask (Thresholding)
    # 200 is the cutoff; pixels darker than 200 become "foreground" (255)
    _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

    # 3. Detect Horizontal Lines
    # "Open" operation with a kernel of (length, 1) keeps only horizontal features of that length
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (line_min_length, 1))
    h_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, h_kernel)

    # 4. Detect Vertical Lines
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, line_min_length))
    v_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, v_kernel)

    # 5. Combine and Dilate
    # Combine both line masks
    lines = cv2.bitwise_or(h_lines, v_lines)
    # Slightly thicken the detected lines to ensure we remove their anti-aliased edges
    lines = cv2.dilate(lines, np.ones((3,3), np.uint8), iterations=1)

    # 6. Subtract Lines from Original
    # Keep pixels that are in 'binary' but NOT in 'lines'
    symbols_mask = cv2.bitwise_and(binary, cv2.bitwise_not(lines))

    # 7. Create Final Output
    output = np.full_like(img, 255) # White background
    output[symbols_mask == 255] = img[symbols_mask == 255] # Copy original color of symbols

    cv2.imwrite(output_path, output)
    print(f"Processed: {output_path}")

# Run the function

# files = os.listdir('./outs')

# for file in files:
#     extract_symbols('./outs/'+file, './outs1/'+file)

# extract_symbols('page1.png', 'output_symbols_extracted.png')

