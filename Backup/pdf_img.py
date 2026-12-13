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


import sys
import os
from pdf2image import convert_from_path
import utils


# --- PATH CONFIGURATION ---
def get_base_path():
    """Returns the directory where the executable is located."""
    if getattr(sys, 'frozen', False):
        # Running as compiled exe
        return os.path.dirname(sys.executable)
    else:
        # Running in PyCharm
        return os.path.dirname(os.path.abspath(__file__))


base_path = get_base_path()

# Define where Poppler is expected to be
poppler_dir = os.path.join(base_path, "poppler_bin")

# Fallback for Development (PyCharm)
if not os.path.exists(poppler_dir):
    poppler_dir = r"C:\Program Files\poppler-25.07.0\Library\bin"

# Define where Icons are expected to be
icon_dir = os.path.join(base_path, "icons")
# --------------------------

os.makedirs(utils.Path.dir, exist_ok=True)


def process_pdf():
    # Use the variable 'poppler_dir' we defined above
    pages = convert_from_path(utils.Path.pdf, poppler_path=poppler_dir)

    for i, page in enumerate(pages):
        page_path = os.path.join(utils.Path.dir, f'page_{i + 1}.png')
        page.save(page_path, 'PNG')
        utils.Path.original = page_path

