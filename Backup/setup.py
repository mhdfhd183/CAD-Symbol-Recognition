import sys
from cx_Freeze import setup, Executable

# 1. Define paths
poppler_source = r"C:\Program Files\poppler-25.07.0\Library\bin"
icons_source = r"C:\Users\hpzhe\OneDrive\Desktop\check\icons"

# 2. Build Options
build_exe_options = {
    "packages": ["os", "sys", "pdf2image", "scipy", "PyQt5"],
    # CRITICAL FIX: Exclude QtQml and QtQuick to stop the KeyError
    "excludes": [
        "tkinter",
        "PySide6", "PySide2",
        "PyQt5.QtQml", "PyQt5.QtQuick", "PyQt5.QtQmlModels", "PyQt5.QtQuickWidgets"
    ],
    "include_files": [
        (poppler_source, "poppler_bin"),
        (icons_source, "icons")
    ]
}

# 3. GUI Configuration
base = None
if sys.platform == "win32":
    base = "Win32GUI"

setup(
    name="PDFTool",
    version="1.0",
    description="PDF Processing Tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("final2.py", base=base, target_name="Tool.exe")]
)
