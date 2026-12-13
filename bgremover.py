import cv2
import numpy as np

def remove_background(image_path):
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Contrast enhancement
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Noise reduction with Non-Local Means Denoising
    gray = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)

    # Adaptive thresholding
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, blockSize=15, C=10)

    # _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    binary = cv2.GaussianBlur(binary, (3, 3), 0)

    # Morphological operations to clean the image
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)

    # mask_3ch = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)

    # Apply mask to remove background
    # result = cv2.bitwise_and(img, mask_3ch)

    # Optional: Make background transparent
    result_with_alpha = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    result_with_alpha[:, :, 3] = binary  # Use mask as alpha channel

    # Save results
    # cv2.imwrite('foreground_only.jpg', result)
    cv2.imwrite('temp.png', result_with_alpha)


# remove_background('page_2.png')


def extract(image_path):
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Contrast enhancement
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Noise reduction with Non-Local Means Denoising
    gray = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)

    # Adaptive thresholding
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, blockSize=15, C=10)

    # Morphological operations to clean the image
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)

    img = cv2.imread(image_path)

    # Create 4-channel BGRA output directly
    result_with_alpha = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    result_with_alpha[:, :, 3] = binary  # Mask as alpha channel
    # img = norm_img(result_with_alpha)

    # Save result
    cv2.imwrite('./back1.png', result_with_alpha)


def remove_bg_symbols():
    import cv2
    import numpy as np

    # Load image
    img = cv2.imread("./output/without_background/page_1.png")

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Threshold to isolate black/gray symbols
    # (Anything darker than ~240 becomes black; background becomes white)
    _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)

    # Optional: remove noise
    kernel = np.ones((3,3), np.uint8)
    clean = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)

    # Convert mask to 3-channel
    mask_3ch = cv2.cvtColor(clean, cv2.COLOR_GRAY2BGR)

    # Apply mask to image (keep only the symbols)
    result = cv2.bitwise_and(img, mask_3ch)

    # Save outputs
    cv2.imwrite("symbols_mask.png", clean)
    cv2.imwrite("symbols_only.png", result)

    print("Done!")



def norm_img(img):
    if img.shape[2] == 4:
        b, g, r, a = cv2.split(img)
        alpha = a / 255.0
        bg = np.ones_like(img[:, :, :3], dtype=np.uint8) * 255
        img_rgb = cv2.convertScaleAbs(img[:, :, :3] * alpha[..., None] + bg * (1 - alpha[..., None]))
    else:
        img_rgb = img

    return img_rgb

def remove_background_fast(image_path, output_path='./output/background.png'):
    # Read image in grayscale directly (saves conversion time)
    gray = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)

    # Contrast enhancement (CLAHE)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Faster denoising (reduce h & smaller window sizes)
    binary = cv2.fastNlMeansDenoising(gray, None, h=7, templateWindowSize=5, searchWindowSize=15)

    # Otsu thresholding (fast & adaptive)
    # binary = cv2.inRange(gray, 1, 255)
    # _, binary = cv2.threshold(binary, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    binary = cv2.adaptiveThreshold(binary, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, blockSize=15, C=10)

    # Lightweight morphological cleanup
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)

    # Load original in color
    img = cv2.imread(image_path)

    # Create 4-channel BGRA output directly
    result_with_alpha = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    result_with_alpha[:, :, 3] = binary  # Mask as alpha channel
    img = norm_img(result_with_alpha)

    # Save result
    cv2.imwrite(output_path, img)


# Example
# remove_background_fast('./output/without_background/page_1.png', './back.png')
# extract('./output/without_background/page_1.png')
