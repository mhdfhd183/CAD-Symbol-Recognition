import sys
import os
import logging
from pdf2image import convert_from_path
from PyQt5.QtWidgets import QApplication, QMainWindow, QGraphicsScene
from PyQt5.QtGui import QImage, QPixmap
from main import Ui_MainWindow  # generated from Designer


class PDFViewer(QMainWindow, Ui_MainWindow):
    def __init__(self, pdf_path, output_dir):
        super().__init__()
        self.setupUi(self)

        self.pdf_path = pdf_path
        self.output_dir = output_dir
        self.page_num = 0  # start at first page

        # Convert PDF pages to PNG using Poppler
        logging.info(f"Processing PDF: {self.pdf_path}")
        self.pages = convert_from_path(
            self.pdf_path,
            poppler_path=r"C:\Program Files\poppler-25.07.0\Library\bin"
        )

        # Save extracted pages as PNGs
        self.page_paths = []
        for i, page in enumerate(self.pages):
            page_path = os.path.join(self.output_dir, f'page_{i + 1}.png')
            page.save(page_path, 'PNG')
            self.page_paths.append(page_path)

        # Create scene for QGraphicsView
        self.scene = QGraphicsScene()
        self.pdfView.setScene(self.scene)

        # Render first page
        self.display_page(self.page_num)

    def display_page(self, page_num):
        # Load PNG image from saved path
        page_path = self.page_paths[page_num]
        image = QImage(page_path)
        self.scene.clear()
        self.scene.addPixmap(QPixmap.fromImage(image))
        self.pdfView.setScene(self.scene)
        self.pdfView.fitInView(self.scene.itemsBoundingRect(), 1)  # fit to window


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Example usage
    pdf_file = "E1-01CJ___FIRST_FLOOR_PLAN_JACKSON_CLINIC_PART_C_-_LIGHTING.pdf"
    output_folder = "output_pages"
    os.makedirs(output_folder, exist_ok=True)

    window = PDFViewer(pdf_file, output_folder)
    window.show()
    sys.exit(app.exec_())
