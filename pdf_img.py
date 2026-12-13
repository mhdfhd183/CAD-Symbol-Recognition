# from pdf2image import convert_from_path
# import os
# import utils
#
# os.makedirs(utils.Path.dir, exist_ok=True)
#
# def process_pdf():
#     pages = convert_from_path(utils.Path.pdf, poppler_path=r"C:\Program Files\poppler-25.07.0\Library\bin")
#     for i, page in enumerate(pages):
#         page_path = os.path.join(utils.Path.dir, f'page_{i + 1}.png')
#         page.save(page_path, 'PNG')
#         utils.Path.original = page_path




# This works but slow:
# import sys
# import os
# from pdf2image import convert_from_path
# import utils
#
#
# # --- PATH CONFIGURATION ---
# def get_base_path():
#     """Returns the directory where the executable is located."""
#     if getattr(sys, 'frozen', False):
#         # Running as compiled exe
#         return os.path.dirname(sys.executable)
#     else:
#         # Running in PyCharm
#         return os.path.dirname(os.path.abspath(__file__))
#
#
# base_path = get_base_path()
#
# # Define where Poppler is expected to be
# poppler_dir = os.path.join(base_path, "poppler_bin")
#
# # Fallback for Development (PyCharm)
# if not os.path.exists(poppler_dir):
#     poppler_dir = r"C:\Program Files\poppler-25.07.0\Library\bin"
#
# # Define where Icons are expected to be
# icon_dir = os.path.join(base_path, "icons")
# # --------------------------
#
# os.makedirs(utils.Path.dir, exist_ok=True)
#
#
# def process_pdf():
#     try:
#         pages = convert_from_path(utils.Path.pdf, poppler_path=poppler_dir, dpi=600, fmt="png", thread_count=4, paths_only=True)
#     except:
#         pages = convert_from_path(utils.Path.pdf, poppler_path=poppler_dir, dpi=300, fmt="png", thread_count=4, paths_only=True)
#
#     for i, page in enumerate(pages):
#         page_path = os.path.join(utils.Path.dir, f'page_{i + 1}.png')
#         # page.save(page_path, 'PNG')
#         utils.Path.original = page_path


import fitz  # PyMuPDF
from PIL import Image
import os
import gc
import utils

os.makedirs(utils.Path.dir, exist_ok=True)

# def process_pdf():
#     # --- CONFIG ---
#     DPI_HIGH = 600
#     DPI_LOW = 200
#
#     MAX_PIXEL_DIMENSION = 7500
#
#     output_mode = "palette"  # or "rgb"
#     compress_level = 1
#
#     doc = fitz.open(utils.Path.pdf)
#
#     # 1. ADD THIS: Create a list to store generated page paths
#     generated_paths = []
#
#     for i, page in enumerate(doc):
#         zoom_high = DPI_HIGH / 72.0
#         width_at_high = int(page.rect.width * zoom_high)
#         height_at_high = int(page.rect.height * zoom_high)
#
#         if max(width_at_high, height_at_high) > MAX_PIXEL_DIMENSION:
#             dpi = DPI_LOW
#             print(
#                 f"Page {i + 1} is large ({width_at_high}x{height_at_high} at {DPI_HIGH} DPI). Dropping to {DPI_LOW} DPI.")
#         else:
#             dpi = DPI_HIGH
#             print(f"Page {i + 1} is normal size. Using {DPI_HIGH} DPI.")
#
#         zoom = dpi / 72.0
#         mat = fitz.Matrix(zoom, zoom)
#
#         page_path = os.path.join(utils.Path.dir, f"page_{i + 1}.png")
#
#         pix = page.get_pixmap(matrix=mat, alpha=False)
#
#         if output_mode == "rgb":
#             pix.pil_save(
#                 page_path,
#                 format="PNG",
#                 optimize=True,
#                 compress_level=compress_level,
#                 dpi=(dpi, dpi),
#             )
#             del pix
#
#         elif output_mode == "palette":
#             img = Image.frombuffer(
#                 "RGB", [pix.width, pix.height], pix.samples, "raw", "RGB", 0, 1
#             )
#             img_p = img.quantize(method=2)
#             del img
#             del pix
#
#             img_p.save(
#                 page_path,
#                 format="PNG",
#                 optimize=True,
#                 compress_level=compress_level,
#                 dpi=(dpi, dpi),
#             )
#             del img_p
#
#         gc.collect()
#
#         # 2. ADD THIS: Append the path to our list
#         generated_paths.append(page_path)
#
#     doc.close()
#
#     # 3. ADD THIS: Set the default original image to Page 1 and return all page paths
#     if generated_paths:
#         utils.Path.original = generated_paths[0]
#
#     return generated_paths


def process_pdf(progress_callback=None):
    # --- CONFIG ---
    DPI_HIGH = 600
    DPI_LOW = 200

    MAX_PIXEL_DIMENSION = 7500

    output_mode = "palette"  # or "rgb"
    compress_level = 1

    doc = fitz.open(utils.Path.pdf)
    total_pages = len(doc)

    generated_paths = []

    for i, page in enumerate(doc):
        zoom_high = DPI_HIGH / 72.0
        width_at_high = int(page.rect.width * zoom_high)
        height_at_high = int(page.rect.height * zoom_high)

        if max(width_at_high, height_at_high) > MAX_PIXEL_DIMENSION:
            dpi = DPI_LOW
            print(f"Page {i + 1} is large ({width_at_high}x{height_at_high} at {DPI_HIGH} DPI). Dropping to {DPI_LOW} DPI.")
        else:
            dpi = DPI_HIGH
            print(f"Page {i + 1} is normal size. Using {DPI_HIGH} DPI.")

        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)

        page_path = os.path.join(utils.Path.dir, f"page_{i + 1}.png")

        pix = page.get_pixmap(matrix=mat, alpha=False)

        if output_mode == "rgb":
            pix.pil_save(
                page_path,
                format="PNG",
                optimize=True,
                compress_level=compress_level,
                dpi=(dpi, dpi),
            )
            del pix

        elif output_mode == "palette":
            img = Image.frombuffer(
                "RGB", [pix.width, pix.height], pix.samples, "raw", "RGB", 0, 1
            )
            img_p = img.quantize(method=2)
            del img
            del pix

            img_p.save(
                page_path,
                format="PNG",
                optimize=True,
                compress_level=compress_level,
                dpi=(dpi, dpi),
            )
            del img_p

        gc.collect()

        generated_paths.append(page_path)

        # --- STREAM PROGRESS BACK ---
        if progress_callback:
            progress_callback(page_path, i + 1, total_pages)

    doc.close()

    if generated_paths:
        utils.Path.original = generated_paths[0]

    return generated_paths