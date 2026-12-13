import cv2
import numpy as np
from scipy.signal import find_peaks

def auto_histogram_threshold(gray):
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten()
    inv_hist = np.max(hist) - hist
    peaks, _ = find_peaks(inv_hist, distance=20)
    if len(peaks) == 0:
        return 127
    best = peaks[np.argmin(hist[peaks])]
    return int(best)


def rembg(input_path, output_path):
    img = cv2.imread(input_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. auto threshold
    th = auto_histogram_threshold(gray)
    print("Auto threshold =", th)
    print(input_path)

    # 2. binary mask of lines/symbols
    _, mask = cv2.threshold(gray, th, 255, cv2.THRESH_BINARY_INV)

    # 3. Create color output (white background)
    h, w, c = img.shape
    output = np.full((h, w, 3), 255, dtype=np.uint8)   # pure white

    # 4. copy original colored pixels where mask is white
    output[mask == 255] = img[mask == 255]

    # 5. save result (normal color image)
    cv2.imwrite(output_path, output)
    # print("Saved color-clean result.")


def get_difference_percentage(path1, path2):
    """
    Compares two images and returns the percentage of pixels that changed significantly.
    Ignores minor compression noise.
    """
    try:
        # Load images including Alpha channel
        img1 = cv2.imread(path1, cv2.IMREAD_UNCHANGED)
        img2 = cv2.imread(path2, cv2.IMREAD_UNCHANGED)

        if img1 is None or img2 is None:
            return 0.0

        # 1. Normalize both to RGBA (4 channels) to ensure fair comparison
        if img1.ndim == 3 and img1.shape[2] == 3:
            img1 = cv2.cvtColor(img1, cv2.COLOR_BGR2BGRA)
        if img2.ndim == 3 and img2.shape[2] == 3:
            img2 = cv2.cvtColor(img2, cv2.COLOR_BGR2BGRA)

        # 2. Resize img2 to match img1 if dimensions differ
        if img1.shape != img2.shape:
            img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

        # 3. Calculate absolute difference
        diff = cv2.absdiff(img1, img2)

        # 4. Filter Noise:
        # We look at the max difference across channels for each pixel.
        # If a pixel changed by less than 15 (out of 255), we ignore it.
        diff_map = np.max(diff, axis=2)
        _, thresholded = cv2.threshold(diff_map, 15, 255, cv2.THRESH_BINARY)

        # 5. Calculate Percentage
        changed_pixels = np.count_nonzero(thresholded)
        total_pixels = thresholded.size

        percent = (changed_pixels / total_pixels) * 100
        print(f"📊 Image Change Detected: {percent:.2f}%")
        return percent

    except Exception as e:
        print(f"Error calculating difference: {e}")
        return 0.0


# rembg('./page1.png', './output1.png')


# for file in os.listdir('./test_pdf'):
#     get_difference_percentage('./test_pdf/'+file, './outs/output_'+file)

# tell gemini to remove scipy and use numpy then convert to exe