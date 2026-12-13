from manual_count_final import detect_and_verify
from PyQt5 import QtCore, QtGui, QtWidgets
# from count_auto import main_fast
from removbg import rembg
import hashlib
import utils
import json
import cv2
import os

from PyQt5.QtCore import qInstallMessageHandler

def qt_message_handler(mode, context, message):
    print("QT:", message)

qInstallMessageHandler(qt_message_handler)


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS  # PyInstaller extracts files here
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


class PDFWorker(QtCore.QThread):
    finished = QtCore.pyqtSignal()
    failed = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()

    def run(self):
        try:
            from pdf_img import process_pdf
            process_pdf()
            self.finished.emit()
        except Exception as e:
            self.failed.emit(str(e))


class Worker(QtCore.QThread):
    finished = QtCore.pyqtSignal(str)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, image_path, output_path):
        super().__init__()
        self.image_path = image_path
        self.output_path = output_path

    def run(self):
        try:
            rembg(self.image_path, self.output_path)
            self.finished.emit(self.output_path)
        except Exception as e:
            self.failed.emit(str(e))


import ctypes  # Used to recover the object during drag-drop

class DraggableTagWidget(QtWidgets.QFrame):
    on_merge_request = QtCore.pyqtSignal(object, object)
    on_delete_request = QtCore.pyqtSignal(object)
    on_selected = QtCore.pyqtSignal(object)
    on_name_changed = QtCore.pyqtSignal(str, str)

    def __init__(self, icon_path, tag_name, count, label_text, rect_size=(50, 50), parent=None):
        super().__init__(parent)

        # Store a list of images to handle merging
        self.image_paths = [icon_path] if icon_path else []
        self.tag_name = tag_name
        self.count = count
        self.label_text = label_text
        self.rect_size = rect_size

        self.setAcceptDrops(True)
        self.is_active = False

        self.default_style = """
                    DraggableTagWidget {
                        border-radius: 10px;
                        border-left: 4px solid orange;
                        background-color: #2b2b2b;
                    }
                """
        self.active_style = """
                    DraggableTagWidget {
                        border-radius: 10px;
                        border-left: 4px solid #00FF00;
                        background-color: #3a3a3a;
                        border: 1px solid #00FF00;
                    }
                """
        self.setStyleSheet(self.default_style)

        # --- Styling ---
        self.setStyleSheet("""
            DraggableTagWidget {
                border-radius: 10px;
                border-left: 4px solid orange;
                background-color: #2b2b2b;
            }
        """)
        self.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.setFrameShadow(QtWidgets.QFrame.Raised)

        # --- Layout ---
        self.layout_main = QtWidgets.QHBoxLayout(self)
        self.layout_main.setContentsMargins(4, 0, 8, 0)
        self.layout_main.setSpacing(6)

        # ==========================
        # LEFT SIDE (Icon + Name)
        # ==========================
        frame_left = QtWidgets.QFrame()
        frame_left.setStyleSheet("border: 0;")
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        frame_left.setSizePolicy(sizePolicy)

        layout_left = QtWidgets.QHBoxLayout(frame_left)
        layout_left.setContentsMargins(0, 0, 0, 0)

        # -- Icon Label --
        self.tag_img = QtWidgets.QLabel()
        self.tag_img.setFixedSize(48, 48)
        self.tag_img.setScaledContents(True)
        # Initialize the image
        self.render_collage()
        layout_left.addWidget(self.tag_img)

        # -- Name Label & Edit --
        self.tag_label = QtWidgets.QLabel(tag_name)
        font_bold = QtGui.QFont("Segoe UI", 8, QtGui.QFont.Bold)
        self.tag_label.setFont(font_bold)
        self.tag_label.setAlignment(QtCore.Qt.AlignLeading | QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.tag_label.setStyleSheet("color: white;")
        layout_left.addWidget(self.tag_label)

        self.tag_edit = QtWidgets.QLineEdit(tag_name)
        self.tag_edit.setFont(font_bold)
        self.tag_edit.setStyleSheet(self._get_edit_style())
        self.tag_edit.hide()
        layout_left.addWidget(self.tag_edit)
        self.layout_main.addWidget(frame_left)

        frame_right = QtWidgets.QFrame()
        frame_right.setStyleSheet("border: 0;")
        layout_right = QtWidgets.QVBoxLayout(frame_right)
        layout_right.setContentsMargins(0, 0, 0, 0)
        self.count_label = QtWidgets.QLabel(str(count))
        font_large = QtGui.QFont("Segoe UI", 12, QtGui.QFont.Bold)
        self.count_label.setFont(font_large)
        self.count_label.setStyleSheet("color: white;")
        self.count_label.setAlignment(QtCore.Qt.AlignCenter)
        layout_right.addWidget(self.count_label)
        self.count_edit = QtWidgets.QLineEdit(str(count))
        self.count_edit.setFont(font_large)
        self.count_edit.setAlignment(QtCore.Qt.AlignCenter)
        self.count_edit.setStyleSheet(self._get_edit_style())
        self.count_edit.setValidator(QtGui.QIntValidator(0, 999999))
        self.count_edit.hide()
        layout_right.addWidget(self.count_edit)

        desc_label = QtWidgets.QLabel(label_text)
        desc_label.setStyleSheet("color: #8C94A0;")
        desc_label.setAlignment(QtCore.Qt.AlignCenter)
        layout_right.addWidget(desc_label)

        self.layout_main.addWidget(frame_right)
        self.btn_delete = QtWidgets.QPushButton("✕")
        self.btn_delete.setFixedSize(24, 24)
        self.btn_delete.setCursor(QtCore.Qt.PointingHandCursor)
        self.btn_delete.setToolTip("Delete Tag")
        self.btn_delete.setStyleSheet("""
            QPushButton { background-color: transparent; color: #666; border: none; font-weight: bold; font-size: 14px; }
            QPushButton:hover { color: #ff4444; background-color: rgba(255, 0, 0, 0.1); border-radius: 12px; }
        """)
        self.btn_delete.clicked.connect(self.request_delete_confirmation)
        self.layout_main.addWidget(self.btn_delete)
        self.tag_label.mouseDoubleClickEvent = self.enable_name_edit
        self.tag_edit.editingFinished.connect(self.save_name_edit)
        self.count_label.mouseDoubleClickEvent = self.enable_count_edit
        self.count_edit.editingFinished.connect(self.save_count_edit)

    def _get_edit_style(self):
        return """
            QLineEdit {
                color: white; background-color: #333; border: 1px solid #666; border-radius: 4px; padding: 0px;
            }
        """

    def add_images(self, new_paths):
        self.image_paths.extend(new_paths)
        self.render_collage()

    def render_collage(self):
        canvas = QtGui.QPixmap(48, 48)
        canvas.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(canvas)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        unique_paths = list(dict.fromkeys(self.image_paths))  # Remove duplicates if desired
        count = len(unique_paths)

        if count == 0:
            pass
        elif count == 1:
            img = QtGui.QPixmap(unique_paths[0])
            painter.drawPixmap(0, 0, 48, 48, img)
        else:
            positions = [(0, 0), (24, 0), (0, 24), (24, 24)]
            images_to_draw = unique_paths[:4]
            for i, path in enumerate(images_to_draw):
                img = QtGui.QPixmap(path)
                scaled = img.scaled(24, 24, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                x_pos, y_pos = positions[i]
                x_off = (24 - scaled.width()) // 2
                y_off = (24 - scaled.height()) // 2
                painter.drawPixmap(x_pos + x_off, y_pos + y_off, scaled)
        painter.end()
        self.tag_img.setPixmap(canvas)

    def enable_name_edit(self, event):
        self.tag_label.hide()
        self.tag_edit.show()
        self.tag_edit.setFocus()
        self.tag_edit.selectAll()

    def save_name_edit(self):
        new_text = self.tag_edit.text().strip()
        old_name = self.tag_name
        if new_text:
            self.tag_label.setText(new_text)
            self.tag_name = new_text
            if old_name != new_text:
                self.on_name_changed.emit(old_name, new_text)
        self.tag_edit.hide()
        self.tag_label.show()

    def enable_count_edit(self, event):
        self.count_label.hide()
        self.count_edit.show()
        self.count_edit.setFocus()
        self.count_edit.selectAll()

    def save_count_edit(self):
        new_text = self.count_edit.text().strip()
        if new_text:
            self.count = int(new_text)
            self.count_label.setText(new_text)
            self.flash_effect()
        self.count_edit.hide()
        self.count_label.show()

    def update_count(self, new_count):
        self.count = new_count
        self.count_label.setText(str(new_count))
        self.count_edit.setText(str(new_count))  # Update the hidden edit too
        self.flash_effect()

    def flash_effect(self):
        self.setStyleSheet(self.styleSheet().replace("orange", "#00FF00"))
        QtCore.QTimer.singleShot(400, lambda: self.setStyleSheet(self.styleSheet().replace("#00FF00", "orange")))

    def request_delete_confirmation(self):
        msg = QtWidgets.QMessageBox(self)
        msg.setWindowTitle("Delete Tag")
        msg.setText(f"Are you sure you want to delete '{self.tag_name}'?")
        msg.setIcon(QtWidgets.QMessageBox.Question)
        msg.setStyleSheet("""
            QMessageBox { background-color: #2b2b2b; color: white; }
            QLabel { color: white; }
            QPushButton { background-color: #444; color: white; padding: 5px 15px; }
            QPushButton:hover { background-color: #666; }
        """)
        msg.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        msg.setDefaultButton(QtWidgets.QMessageBox.No)

        if msg.exec_() == QtWidgets.QMessageBox.Yes:
            self.on_delete_request.emit(self)

    def mouseMoveEvent(self, e):
        if e.buttons() == QtCore.Qt.LeftButton:
            drag = QtGui.QDrag(self)
            mime = QtCore.QMimeData()
            mime.setText(str(id(self)))
            drag.setMimeData(mime)
            pixmap = self.grab()
            drag.setPixmap(pixmap)
            drag.setHotSpot(e.pos())
            drag.exec_(QtCore.Qt.MoveAction)

    def dragEnterEvent(self, e):
        source_id = e.mimeData().text()
        if source_id.isdigit() and int(source_id) != id(self):
            e.accept()
            self.setStyleSheet(self.styleSheet().replace("orange", "white"))
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self.setStyleSheet(self.styleSheet().replace("white", "orange"))

    def dropEvent(self, e):
        source_id = int(e.mimeData().text())
        self.setStyleSheet(self.styleSheet().replace("white", "orange"))
        source_widget = ctypes.cast(source_id, ctypes.py_object).value
        self.on_merge_request.emit(source_widget, self)
        e.accept()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.on_selected.emit(self)
        super().mousePressEvent(event)

    def set_active(self, active):
        """Visually toggle the active state of this tag."""
        self.is_active = active
        if active:
            self.setStyleSheet(self.active_style)
        else:
            self.setStyleSheet(self.default_style)


class MovableZoomableSelectableImage(QtWidgets.QLabel):
    selectionChanged = QtCore.pyqtSignal(QtCore.QRect)
    missedSymbolAdded = QtCore.pyqtSignal(tuple)
    symbolRemoved = QtCore.pyqtSignal(tuple, str)
    searchAreaSelected = QtCore.pyqtSignal(int, int, int, int)
    crop_selected = QtCore.pyqtSignal(int, int, int, int)

    manualTagAdded = QtCore.pyqtSignal(str)


    def __init__(self,
                 image_path,
                 parent=None,
                 manual_cnt_btn=None,
                 manual_add=None,
                 auto_cnt_btn=None,
                 manual_cnt_this_sheet_btn=None,
                 erase_tag_btn=None,
                 missed_cnt_btn=None,
                 remove_cnt_btn=None
                ):
        super().__init__(parent)
        self.setScaledContents(True)
        self.setMouseTracking(True)

        self.search_area_mode = False

        # Add variables to store the offset for later calculation
        self.current_search_offset_x = 0
        self.current_search_offset_y = 0

        self.pixmap_original = QtGui.QPixmap(image_path)
        self.scale_factor = 1.0
        self.offset = QtCore.QPoint(0, 0)
        self.last_pos = None

        self.selecting = False
        self.start_point = None
        self.end_point = None
        self.selection_rect = QtCore.QRect()

        self.rectangles = []
        self.active_tag_name = None
        self.json_path = "rectangles.json"

        self.manual_cnt_btn = manual_cnt_btn
        if self.manual_cnt_btn:
            self.manual_cnt_btn.toggled.connect(self.on_manual_cnt_toggled)

        self.auto_cnt_btn = auto_cnt_btn

        self.manual_cnt_this_sheet_btn = manual_cnt_this_sheet_btn
        self.erase_tag_btn = erase_tag_btn

        self.missed_cnt_btn = missed_cnt_btn
        if self.missed_cnt_btn:
            self.missed_cnt_btn.toggled.connect(self.on_missed_cnt_toggled)

        self.manual_add = manual_add
        if self.manual_add:
            self.manual_add.toggled.connect(self.on_manual_add_toggled)

        self.remove_cnt_btn = remove_cnt_btn
        if self.remove_cnt_btn:
            self.remove_cnt_btn.toggled.connect(self.on_remove_cnt_toggled)

        if image_path is not None:
            self.original_img = cv2.imread(image_path)

        self.updatePixmap()

    def set_search_area_mode(self, active):
        """Activates the mode to select a search area."""
        self.search_area_mode = active
        if active:
            self.setCursor(QtCore.Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(QtCore.Qt.CursorShape.ArrowCursor)

    def on_manual_add_toggled(self, checked):
        """Handle toggling of the Manual Add Circle button."""
        if checked:
            self.setCursor(QtCore.Qt.CrossCursor)

            # Turn off other modes to prevent conflicts
            if self.manual_cnt_btn and self.manual_cnt_btn.isChecked():
                self.manual_cnt_btn.setChecked(False)
            if self.auto_cnt_btn and self.auto_cnt_btn.isChecked():
                self.auto_cnt_btn.setChecked(False)
            if self.missed_cnt_btn and self.missed_cnt_btn.isChecked():
                self.missed_cnt_btn.setChecked(False)
            if self.remove_cnt_btn and self.remove_cnt_btn.isChecked():
                self.remove_cnt_btn.setChecked(False)

        else:
            self.setCursor(QtCore.Qt.ArrowCursor)


    def map_to_image_coordinates(self, screen_point):
        if self.pixmap_original.isNull():
            return QtCore.QPoint(0, 0)
        pix_size = self.pixmap_original.size()
        scaled_w = pix_size.width() * self.scale_factor
        scaled_h = pix_size.height() * self.scale_factor
        img_x_start = (self.width() - scaled_w) / 2 + self.offset.x()
        img_y_start = (self.height() - scaled_h) / 2 + self.offset.y()
        img_x = (screen_point.x() - img_x_start) / self.scale_factor
        img_y = (screen_point.y() - img_y_start) / self.scale_factor
        img_x = max(0, min(img_x, pix_size.width()))
        img_y = max(0, min(img_y, pix_size.height()))
        return QtCore.QPoint(int(img_x), int(img_y))

    def detect_symbol_at_click(self, img_point):
        x_click, y_click = img_point.x(), img_point.y()
        img = self.original_img
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img
        _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        found_rect = None
        min_dist = float('inf')
        for cnt in contours:
            dist = cv2.pointPolygonTest(cnt, (x_click, y_click), False)
            if dist >= 0:
                x, y, w, h = cv2.boundingRect(cnt)
                found_rect = (x, y, w, h)
                break
            elif dist > -10:  # -10 means within 10 pixels of the edge
                if abs(dist) < min_dist:
                    min_dist = abs(dist)
                    x, y, w, h = cv2.boundingRect(cnt)
                    found_rect = (x, y, w, h)
        return found_rect

    def get_real_image_rect(self):
        if hasattr(self, "image_selection_rect") and not self.image_selection_rect.isNull():
            return self.image_selection_rect
        return QtCore.QRect()

    def missed_mode(self):
        """Active if missed_cnt_btn is checked."""
        return self.missed_cnt_btn and self.missed_cnt_btn.isChecked()

    def remove_mode(self):
        """Active if remove_cnt_btn is checked."""
        return self.remove_cnt_btn and self.remove_cnt_btn.isChecked()

    def on_missed_cnt_toggled(self, checked):
        if checked:
            self.setCursor(QtCore.Qt.CrossCursor)
            if self.remove_cnt_btn and self.remove_cnt_btn.isChecked():
                self.remove_cnt_btn.setChecked(False)
            if self.auto_cnt_btn: self.auto_cnt_btn.setChecked(False)
            if self.manual_cnt_btn: self.manual_cnt_btn.setChecked(False)
        else:
            if not self.remove_mode():
                self.setCursor(QtCore.Qt.ArrowCursor)

    def manual_mode(self):
        return (
                self.manual_cnt_btn and self.manual_cnt_btn.isChecked()
                and self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked()
                and not (self.auto_cnt_btn and self.auto_cnt_btn.isChecked())
        )

    def set_active_tag_name(self, name):
        self.active_tag_name = name
        self.update_display_from_memory()


    def get_color_for_tag(self, tag_name):
        COLOR_DARK_THRESHOLD = 60
        COLOR_LIGHT_THRESHOLD = 220
        DEFAULT_COLOR_BGR = (255, 0, 0)
        MAX_GENERATION_ATTEMPTS = 10

        if not tag_name:
            return DEFAULT_COLOR_BGR

        current_tag_variant = tag_name
        for attempt in range(MAX_GENERATION_ATTEMPTS):
            hash_object = hashlib.md5(current_tag_variant.encode('utf-8'))
            hex_digest = hash_object.hexdigest()

            r = int(hex_digest[0:2], 16)
            g = int(hex_digest[2:4], 16)
            b = int(hex_digest[4:6], 16)

            is_too_dark = max(r, g, b) < COLOR_DARK_THRESHOLD
            is_too_light = min(r, g, b) > COLOR_LIGHT_THRESHOLD

            if not is_too_dark and not is_too_light:
                return (b, g, r)

            current_tag_variant = f"{tag_name}_{attempt}"

        print(
            f"Warning: Could not generate a valid color for tag '{tag_name}' "
            f"after {MAX_GENERATION_ATTEMPTS} attempts. Returning default color."
        )
        return DEFAULT_COLOR_BGR

    # def update_display_from_memory(self):
    #     """Draws current rectangles with unique tag colors."""
    #     if self.original_img is None: return
    #
    #     canvas_img = self.original_img.copy()
    #
    #     for (x, y, w, h, tag_name) in self.rectangles:
    #         color = self.get_color_for_tag(tag_name)
    #         thickness = 5
    #         cv2.rectangle(canvas_img, (x, y), (x + w, y + h), color, thickness)
    #
    #     canvas_img = cv2.cvtColor(canvas_img, cv2.COLOR_BGR2RGB)
    #     h, w, ch = canvas_img.shape
    #     q_img = QtGui.QImage(canvas_img.data, w, h, ch * w, QtGui.QImage.Format_RGB888)
    #     self.pixmap_original = QtGui.QPixmap.fromImage(q_img)
    #     self.updatePixmap()

    def update_display_from_memory(self):
        """Draws current rectangles and text labels from memory onto a fresh copy."""
        if self.original_img is None: return

        # Always work on a COPY of the original clean image
        canvas_img = self.original_img.copy()

        for (x, y, w, h, tag_name) in self.rectangles:
            color = self.get_color_for_tag(tag_name)
            thickness = 3

            # 1. Draw Rectangle
            cv2.rectangle(canvas_img, (x, y), (x + w, y + h), color, thickness)

            # 2. Draw Text Label (Centered)
            text_str = str(tag_name)
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5  # Slightly larger for readability
            font_thickness = 1

            (text_w, text_h), _ = cv2.getTextSize(text_str, font, font_scale, font_thickness)

            # Calculate center of rectangle
            center_x = x + w // 2
            center_y = y + h // 2

            text_x = int(center_x - (text_w / 2))
            text_y = int(center_y + (text_h / 2))

            # Draw text shadow/outline for better visibility
            cv2.putText(canvas_img, text_str, (text_x + 1, text_y + 1), font, font_scale, (0, 0, 0), font_thickness + 1)
            cv2.putText(canvas_img, text_str, (text_x, text_y), font, font_scale, (255, 255, 255), font_thickness)

        canvas_img = cv2.cvtColor(canvas_img, cv2.COLOR_BGR2RGB)
        h, w, ch = canvas_img.shape
        bytes_per_line = ch * w
        q_img = QtGui.QImage(canvas_img.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        self.pixmap_original = QtGui.QPixmap.fromImage(q_img)
        self.updatePixmap()

    def on_manual_cnt_toggled(self, checked):
        """Change cursor depending on manual select mode."""
        if checked:
            self.setCursor(QtCore.Qt.CrossCursor)
            self.updatePixmap()
        else:
            self.setCursor(QtCore.Qt.ArrowCursor)

    def on_remove_cnt_toggled(self, checked):
        """Handle toggling of the Remove Counts button."""
        if checked:
            self.setCursor(QtCore.Qt.ArrowCursor)
            if self.missed_cnt_btn and self.missed_cnt_btn.isChecked():
                self.missed_cnt_btn.setChecked(False)
            if self.auto_cnt_btn: self.auto_cnt_btn.setChecked(False)
            if self.manual_cnt_btn: self.manual_cnt_btn.setChecked(False)
        else:
            if not self.missed_mode():
                self.setCursor(QtCore.Qt.ArrowCursor)

    def updatePixmap(self):
        if self.pixmap_original.isNull():
            return
        scaled = self.pixmap_original.scaled(
            self.pixmap_original.size() * self.scale_factor,
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation,
        )
        final_pixmap = QtGui.QPixmap(self.size())
        final_pixmap.fill(QtCore.Qt.white)
        painter = QtGui.QPainter(final_pixmap)
        x = int((self.width() - scaled.width()) / 2 + self.offset.x())
        y = int((self.height() - scaled.height()) / 2 + self.offset.y())
        painter.drawPixmap(x, y, scaled)
        painter.end()

        self.setPixmap(final_pixmap)
        self.repaint()

    def update_image(self, new_image_path_or_pixmap):
        """Update the displayed image dynamically."""
        if isinstance(new_image_path_or_pixmap, str):
            self.pixmap_original = QtGui.QPixmap(new_image_path_or_pixmap)
            self.original_img = cv2.imread(new_image_path_or_pixmap)
            self.rectangles = []
        if isinstance(new_image_path_or_pixmap, QtGui.QPixmap):
            self.pixmap_original = new_image_path_or_pixmap

        if not isinstance(new_image_path_or_pixmap, QtGui.QPixmap) and not isinstance(new_image_path_or_pixmap, str):
            raise TypeError("Expected a file path or QPixmap object.")

        self.updatePixmap()
        self.update()

    def wheelEvent(self, event):
        """Zoom in/out with scroll; clear selection."""
        self.clearSelection()
        delta = event.angleDelta().y()
        if delta > 0:
            self.scale_factor *= 1.1
        else:
            self.scale_factor /= 1.1
        self.scale_factor = max(0.1, min(self.scale_factor, 5.0))
        self.updatePixmap()


    def draw_rectangles(self):
        """Draw rectangles on drawn_img."""
        drawn_img = cv2.imread(utils.Path.background)
        for (x, y, w, h, _) in self.rectangles:
            cv2.rectangle(drawn_img, (x, y), (x + w, y + h), (255, 0, 0), 4)
        cv2.imwrite(utils.Path.annotated, drawn_img)

    def update_display(self):
        """Convert cv2 image to pixmap for QLabel."""
        self.update_image(utils.Path.annotated)

    def remove_item_at_point(self, screen_pos):
        img_point = self.map_to_image_coordinates(screen_pos)
        x_click, y_click = img_point.x(), img_point.y()
        found_index = -1
        for i in range(len(self.rectangles) - 1, -1, -1):
            try:
                rx, ry, rw, rh = self.rectangles[i]
                if rx <= x_click <= rx + rw and ry <= y_click <= ry + rh:
                    found_index = i
                    break
            except:
                pass

        if found_index != -1:
            removed_rect = self.rectangles.pop(found_index)
            print(f"Removed rect: {removed_rect}")
            self.symbolRemoved.emit(removed_rect)
            self.update_display_from_memory()
            return True

        return False

    def remove_symbol_at_click(self, img_point):
        # REMOVE THIS CHECK so you can delete without selecting a tag first
        # if not self.active_tag_name:
        #     print("No active tag selected.")
        #     return

        self.load_rectangles()
        x_click, y_click = img_point.x(), img_point.y()
        found = False

        for i in range(len(self.rectangles) - 1, -1, -1):
            x, y, w, h, tag_name = self.rectangles[i]
            if x <= x_click <= x + w and y <= y_click <= y + h:
                # OPTIONAL: If you want to restrict removal to the active tag ONLY when one is actually selected:
                # if self.active_tag_name and tag_name != self.active_tag_name:
                #     continue

                removed = self.rectangles.pop(i)
                print(f"Removed: {removed}")
                self.symbolRemoved.emit((x, y, w, h), tag_name)
                found = True
                break
        if found:
            self.save_rectangles()
            self.update_display_from_memory()

    def start_selection_mode(self):
        """Activates the mode for selecting the Search Area."""
        self.search_area_mode = True
        self.setCursor(QtCore.Qt.CursorShape.CrossCursor)
        # Optional: Clear existing selection to avoid confusion
        self.clearSelection()

    def mousePressEvent(self, event):
        """Handle selection or move start."""
        if event.button() == QtCore.Qt.LeftButton:
            if self.manual_add and self.manual_add.isChecked():
                if not self.active_tag_name:
                    print("No active tag selected.")
                    return

                # --- FIX: Ensure we use the string name, not the widget object ---
                # This prevents the TypeError if the widget instance was assigned to active_tag_name
                tag_name_str = self.active_tag_name
                if hasattr(tag_name_str, 'tag_name'):
                    tag_name_str = tag_name_str.tag_name
                else:
                    tag_name_str = str(tag_name_str)
                # -----------------------------------------------------------------

                img_point = self.map_to_image_coordinates(event.pos())
                cx, cy = img_point.x(), img_point.y()

                # Check boundaries
                if not (0 <= cx < self.pixmap_original.width() and 0 <= cy < self.pixmap_original.height()):
                    return

                square_size = 20
                new_x = cx - square_size
                new_y = cy - square_size
                new_w = square_size * 2
                new_h = square_size * 2

                # --- OVERLAP CHECK ---
                for (rx, ry, rw, rh, rtag) in self.rectangles:
                    if (rx < new_x + new_w and rx + rw > new_x and
                            ry < new_y + new_h and ry + rh > new_y):
                        print("Cannot place tag: Overlaps with existing tag.")
                        return

                # Use tag_name_str here instead of self.active_tag_name
                self.rectangles.append((new_x, new_y, new_w, new_h, tag_name_str))

                # Emit the string name
                self.manualTagAdded.emit(tag_name_str)
                self.update_display_from_memory()

                self.save_rectangles()
                self.load_rectangles()


                return

            if self.manual_mode():
                self.start_point = event.pos()
                self.end_point = event.pos()
                self.selecting = True
                self.selection_rect = QtCore.QRect()  # Clear previous visual rect
                return

            if self.search_area_mode:
                self.start_point = event.pos()
                self.end_point = event.pos()
                self.selecting = True
                self.selection_rect = QtCore.QRect()
                return

            self.clearSelection()
            self.last_pos = event.pos()

            is_remove_mode = (self.remove_cnt_btn and self.remove_cnt_btn.isChecked()) or \
                             (self.erase_tag_btn and self.erase_tag_btn.isChecked())

            if is_remove_mode:
                self.remove_symbol_at_click(self.map_to_image_coordinates(event.pos()))
                return

            if self.erase_tag_btn and self.erase_tag_btn.isChecked():
                pass
                # img_point = self.map_to_image_coordinates(event.pos())
                # x, y = img_point.x(), img_point.y()
                # for i, (rx, ry, rw, rh) in enumerate(self.rectangles):
                #     if rx <= x <= rx + rw and ry <= y <= ry + rh:
                #         print(f"Removing rectangle {i}")
                #         self.rectangles.pop(i)
                #         self.draw_rectangles()
                #         self.update_display()
                #         break

            if self.missed_mode():
                if not self.active_tag_name: return
                img_point = self.map_to_image_coordinates(event.pos())
                if (0 <= img_point.x() < self.pixmap_original.width() and
                        0 <= img_point.y() < self.pixmap_original.height()):
                    detected_rect = self.detect_symbol_at_click(img_point)
                    if detected_rect:
                        x, y, w, h = detected_rect
                        # self.rectangles.append((x, y, w, h, self.active_tag_name))
                        self.missedSymbolAdded.emit(detected_rect)
                        self.update_display_from_memory()
                return

    def mouseMoveEvent(self, event):
        """Handle moving or selection update."""
        is_remove_mode = (self.remove_cnt_btn and self.remove_cnt_btn.isChecked()) or \
                         (self.erase_tag_btn and self.erase_tag_btn.isChecked())

        if is_remove_mode and event.buttons() == QtCore.Qt.LeftButton:
            self.remove_item_at_point(event.pos())
            return

        if self.selecting:
            self.end_point = event.pos()
            self.selection_rect = QtCore.QRect(self.start_point, self.end_point).normalized()
            self.update()  # Triggers paintEvent

        elif self.last_pos is not None and event.buttons() == QtCore.Qt.LeftButton:
            # Pan logic
            self.clearSelection()
            delta = event.pos() - self.last_pos
            self.offset += delta
            self.last_pos = event.pos()
            self.updatePixmap()

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            if self.selecting:
                self.selecting = False
                self.end_point = event.pos()

                # FIX: Now that dragging is done, convert Start and End SCREEN points
                # to IMAGE points to get the actual crop coordinates.
                p1 = self.map_to_image_coordinates(self.start_point)
                p2 = self.map_to_image_coordinates(self.end_point)

                # This is the rectangle on the 100% scale image
                real_image_rect = QtCore.QRect(p1, p2).normalized()

                # Don't process accidental 0-size clicks
                if real_image_rect.width() > 0 and real_image_rect.height() > 0:
                    if self.search_area_mode:
                        x = real_image_rect.x()
                        y = real_image_rect.y()
                        w = real_image_rect.width()
                        h = real_image_rect.height()

                        # Store these for the coordinate math later
                        self.current_search_offset_x = x
                        self.current_search_offset_y = y

                        # Emit the specific signal for search area
                        self.searchAreaSelected.emit(x, y, w, h)

                        # Turn off the mode immediately after selection
                        self.set_search_area_mode(False)
                    else:
                        # This is your existing logic for manual/auto selection
                        self.selectionChanged.emit(real_image_rect)
                        self.crop_and_show(real_image_rect)

                    self.selection_rect = QtCore.QRect()  # Clear visual if invalid
                    self.update()

            self.last_pos = None

    def clear_search_area(self):
        """Resets the search offset to full image."""
        self.current_search_offset_x = 0
        self.current_search_offset_y = 0

    def crop_and_show(self, rect):
        """
        Example of how to grab the crop using the rect from get_real_image_rect
        """
        if rect.isValid() and not rect.isEmpty():
            # Method A: Crop using QPixmap
            cropped_pixmap = self.pixmap_original.copy(rect)
            # Do something with cropped_pixmap...

            # Method B: Crop using OpenCV (if self.original_img exists)
            if hasattr(self, 'original_img') and self.original_img is not None:
                x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
                # Remember numpy slicing is [y:y+h, x:x+w]
                crop_cv2 = self.original_img[y:y + h, x:x + w]
                cv2.imwrite('crop.png', crop_cv2)

    def rename_tag_in_rectangles(self, old_name, new_name):
        """Renames all instances of a tag and refreshes the display."""
        updated = False
        new_list = []
        for (x, y, w, h, tag) in self.rectangles:
            if tag == old_name:
                new_list.append((x, y, w, h, new_name))
                updated = True
            else:
                new_list.append((x, y, w, h, tag))
        print(new_name)
        if updated:
            self.rectangles = new_list
            # Update active tag if it was the one renamed
            if self.active_tag_name == old_name:
                self.active_tag_name = new_name
            self.update_display_from_memory()
            self.save_rectangles()  # Optional: save immediately
            self.load_rectangles()

    def delete_rectangles_by_tag(self, tag_name):
        """Removes all rectangles associated with a specific tag name."""
        initial_count = len(self.rectangles)
        # Filter out the specific tag
        self.rectangles = [r for r in self.rectangles if r[4] != tag_name]

        if len(self.rectangles) < initial_count:
            self.update_display_from_memory()
            self.save_rectangles()  # Optional: save immediately

    def paintEvent(self, event):
        super().paintEvent(event)

        # FIX: Draw the visual rectangle directly using screen coordinates
        # We don't need to convert image_rect -> screen_rect here because
        # we stored screen coords in mouseMoveEvent
        if not self.selection_rect.isNull():
            painter = QtGui.QPainter(self)
            painter.setPen(QtGui.QPen(QtGui.QColor(0, 120, 215), 2, QtCore.Qt.DashLine))
            painter.setBrush(QtGui.QColor(0, 120, 215, 50))
            painter.drawRect(self.selection_rect)
            painter.end()

    def resizeEvent(self, event):
        """Clear selection when resizing."""
        self.clearSelection()
        self.updatePixmap()
        super().resizeEvent(event)

    def clearSelection(self):
        if hasattr(self, "image_selection_rect"):
            if not self.image_selection_rect.isNull():
                self.image_selection_rect = QtCore.QRect()
                self.update()

    def image_to_widget(self, img_point):
        pix_size = self.pixmap_original.size()
        scaled_w = pix_size.width() * self.scale_factor
        scaled_h = pix_size.height() * self.scale_factor
        img_x_start = (self.width() - scaled_w) / 2 + self.offset.x()
        img_y_start = (self.height() - scaled_h) / 2 + self.offset.y()
        w_x = img_point.x() * self.scale_factor + img_x_start
        w_y = img_point.y() * self.scale_factor + img_y_start

        return QtCore.QPoint(int(w_x), int(w_y))

    def load_rectangles(self):
        self.rectangles = []
        if os.path.exists(self.json_path):
            try:
                with open(self.json_path, 'r') as f:
                    data = json.load(f)
                    for item in data:
                        self.rectangles.append((
                            item['x'], item['y'], item['w'], item['h'], item.get('tag')
                        ))
            except Exception as e:
                print(f"Error loading JSON: {e}")

    def save_rectangles(self):
        data = []
        for (x, y, w, h, tag) in self.rectangles:
            data.append({'x': x, 'y': y, 'w': w, 'h': h, 'tag': tag})
        try:
            with open(self.json_path, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Error saving JSON: {e}")


def enable_drag_drop(frame, drop_callback):
    frame.setAcceptDrops(True)

    def dragEnterEvent(event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(event):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            drop_callback(file_path)
        event.acceptProposedAction()

    frame.dragEnterEvent = dragEnterEvent
    frame.dropEvent = dropEvent

name = 0
bg_removed = 0


class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.setEnabled(True)
        MainWindow.resize(1089, 789)
        MainWindow.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
        MainWindow.setDockOptions(QtWidgets.QMainWindow.AllowTabbedDocks|QtWidgets.QMainWindow.AnimatedDocks)
        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")
        self.horizontalLayout = QtWidgets.QHBoxLayout(self.centralwidget)
        self.horizontalLayout.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout.setSpacing(0)
        self.horizontalLayout.setObjectName("horizontalLayout")
        self.stackedWidget = QtWidgets.QStackedWidget(self.centralwidget)
        self.stackedWidget.setStyleSheet("background-color: white;")
        self.stackedWidget.setObjectName("stackedWidget")
        self.page = QtWidgets.QWidget()
        self.page.setStyleSheet("background-color: white;")
        self.page.setObjectName("page")
        self.verticalLayout_3 = QtWidgets.QVBoxLayout(self.page)
        self.verticalLayout_3.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_3.setSpacing(0)
        self.verticalLayout_3.setObjectName("verticalLayout_3")
        self.close_tab = QtWidgets.QFrame(self.page)
        self.close_tab.setMaximumSize(QtCore.QSize(16777215, 85))
        self.close_tab.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.close_tab.setFrameShadow(QtWidgets.QFrame.Raised)
        self.close_tab.setObjectName("close_tab")
        self.horizontalLayout_2 = QtWidgets.QHBoxLayout(self.close_tab)
        self.horizontalLayout_2.setContentsMargins(10, 35, 35, 10)
        self.horizontalLayout_2.setSpacing(6)
        self.horizontalLayout_2.setObjectName("horizontalLayout_2")
        spacerItem = QtWidgets.QSpacerItem(40, 20, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        self.horizontalLayout_2.addItem(spacerItem)
        self.exit_btn = QtWidgets.QPushButton(self.close_tab)
        self.exit_btn.setMinimumSize(QtCore.QSize(100, 42))
        self.exit_btn.setMaximumSize(QtCore.QSize(95, 40))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Symbol")
        font.setPointSize(8)
        font.setBold(False)
        font.setWeight(50)
        self.exit_btn.setFont(font)
        self.exit_btn.setStyleSheet("border: 2px solid orange;\n"
"border-radius: 20px;\n"
"font-size: 8.5px;\n"
" ")
        self.exit_btn.setObjectName("exit_btn")
        self.horizontalLayout_2.addWidget(self.exit_btn)
        self.verticalLayout_3.addWidget(self.close_tab)
        self.welcome_tab = QtWidgets.QFrame(self.page)
        font = QtGui.QFont()
        font.setFamily("Segoe Fluent Icons")
        self.welcome_tab.setFont(font)
        self.welcome_tab.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.welcome_tab.setFrameShadow(QtWidgets.QFrame.Raised)
        self.welcome_tab.setObjectName("welcome_tab")
        self.verticalLayout_4 = QtWidgets.QVBoxLayout(self.welcome_tab)
        self.verticalLayout_4.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_4.setSpacing(0)
        self.verticalLayout_4.setObjectName("verticalLayout_4")
        self.frame = QtWidgets.QFrame(self.welcome_tab)
        self.frame.setMaximumSize(QtCore.QSize(16777215, 16777215))
        self.frame.setStyleSheet("background-color: white;\n"
"")
        self.frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame.setObjectName("frame")
        self.horizontalLayout_5 = QtWidgets.QHBoxLayout(self.frame)
        self.horizontalLayout_5.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_5.setSpacing(0)
        self.horizontalLayout_5.setObjectName("horizontalLayout_5")
        self.welcome_label = QtWidgets.QLabel(self.frame)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Black")
        font.setPointSize(36)
        font.setBold(True)
        font.setWeight(75)
        self.welcome_label.setFont(font)
        self.welcome_label.setCursor(QtGui.QCursor(QtCore.Qt.ArrowCursor))
        self.welcome_label.setStyleSheet("")
        self.welcome_label.setAlignment(QtCore.Qt.AlignCenter)
        self.welcome_label.setObjectName("welcome_label")
        self.horizontalLayout_5.addWidget(self.welcome_label)
        self.verticalLayout_4.addWidget(self.frame)
        self.frame_2 = QtWidgets.QFrame(self.welcome_tab)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_2.sizePolicy().hasHeightForWidth())
        self.frame_2.setSizePolicy(sizePolicy)
        self.frame_2.setMaximumSize(QtCore.QSize(16777215, 16777215))
        self.frame_2.setStyleSheet("")
        self.frame_2.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_2.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_2.setObjectName("frame_2")
        self.verticalLayout_5 = QtWidgets.QVBoxLayout(self.frame_2)
        self.verticalLayout_5.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_5.setSpacing(10)
        self.verticalLayout_5.setObjectName("verticalLayout_5")
        self.frame_4 = QtWidgets.QFrame(self.frame_2)
        self.frame_4.setStyleSheet("margin: 10px 40px;\n"
"margin-bottom: 0;")
        self.frame_4.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_4.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_4.setObjectName("frame_4")
        self.horizontalLayout_6 = QtWidgets.QHBoxLayout(self.frame_4)
        self.horizontalLayout_6.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_6.setSpacing(0)
        self.horizontalLayout_6.setObjectName("horizontalLayout_6")
        self.create_new_btn = QtWidgets.QPushButton(self.frame_4)
        self.create_new_btn.setMinimumSize(QtCore.QSize(300, 60))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.create_new_btn.setFont(font)
        self.create_new_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid orange;\n"
"    border-radius: 20px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: orange;\n"
"    color: white;\n"
"}")
        self.create_new_btn.setObjectName("create_new_btn")
        self.create_new_btn.clicked.connect(self.goto_page2)
        self.horizontalLayout_6.addWidget(self.create_new_btn)
        self.open_existing_btn = QtWidgets.QPushButton(self.frame_4)
        self.open_existing_btn.setMinimumSize(QtCore.QSize(300, 60))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Text Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.open_existing_btn.setFont(font)
        self.open_existing_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid orange;\n"
"    border-radius: 20px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: orange;\n"
"    color: white;\n"
"}")
        self.open_existing_btn.setObjectName("open_existing_btn")
        self.open_existing_btn.clicked.connect(self.goto_page4)
        self.horizontalLayout_6.addWidget(self.open_existing_btn)
        self.verticalLayout_5.addWidget(self.frame_4)
        self.frame_5 = QtWidgets.QFrame(self.frame_2)
        self.frame_5.setMinimumSize(QtCore.QSize(0, 0))
        self.frame_5.setStyleSheet("margin: 10px 40px;\n"
"margin-top: 0;")
        self.frame_5.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_5.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_5.setObjectName("frame_5")
        self.horizontalLayout_7 = QtWidgets.QHBoxLayout(self.frame_5)
        self.horizontalLayout_7.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_7.setSpacing(0)
        self.horizontalLayout_7.setObjectName("horizontalLayout_7")
        self.admin_btn = QtWidgets.QPushButton(self.frame_5)
        self.admin_btn.setMinimumSize(QtCore.QSize(0, 60))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Small Semibol")
        font.setBold(True)
        font.setWeight(75)
        self.admin_btn.setFont(font)
        self.admin_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid orange;\n"
"    border-radius: 20px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: orange;\n"
"    color: white;\n"
"}")
        self.admin_btn.setObjectName("admin_btn")
        self.admin_btn.clicked.connect(self.goto_page6)
        self.horizontalLayout_7.addWidget(self.admin_btn)
        self.verticalLayout_5.addWidget(self.frame_5)
        self.verticalLayout_4.addWidget(self.frame_2, 0, QtCore.Qt.AlignHCenter)
        self.frame_3 = QtWidgets.QFrame(self.welcome_tab)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_3.sizePolicy().hasHeightForWidth())
        self.frame_3.setSizePolicy(sizePolicy)
        self.frame_3.setStyleSheet("background-color: white;\n"
"margin: 0;")
        self.frame_3.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_3.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_3.setObjectName("frame_3")
        self.horizontalLayout_8 = QtWidgets.QHBoxLayout(self.frame_3)
        self.horizontalLayout_8.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_8.setSpacing(125)
        self.horizontalLayout_8.setObjectName("horizontalLayout_8")
        self.frame_6 = QtWidgets.QFrame(self.frame_3)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_6.sizePolicy().hasHeightForWidth())
        self.frame_6.setSizePolicy(sizePolicy)
        self.frame_6.setMaximumSize(QtCore.QSize(16777215, 16777215))
        self.frame_6.setStyleSheet("margin: 0 0px;\n"
"background-color: white;")
        self.frame_6.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_6.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_6.setObjectName("frame_6")
        self.verticalLayout_6 = QtWidgets.QVBoxLayout(self.frame_6)
        self.verticalLayout_6.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_6.setSpacing(10)
        self.verticalLayout_6.setObjectName("verticalLayout_6")
        self.label_4 = QtWidgets.QLabel(self.frame_6)
        self.label_4.setText("")
        # self.label_4.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/school.png"))
        self.label_4.setPixmap(QtGui.QPixmap(resource_path("icons/school.png")))
        self.label_4.setAlignment(QtCore.Qt.AlignCenter)
        self.label_4.setObjectName("label_4")
        self.verticalLayout_6.addWidget(self.label_4)
        self.label_3 = QtWidgets.QLabel(self.frame_6)
        self.label_3.setMaximumSize(QtCore.QSize(16777215, 20))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Text Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_3.setFont(font)
        self.label_3.setStyleSheet("font-weight: bolder;")
        self.label_3.setAlignment(QtCore.Qt.AlignCenter)
        self.label_3.setObjectName("label_3")
        self.verticalLayout_6.addWidget(self.label_3)
        self.label_2 = QtWidgets.QLabel(self.frame_6)
        self.label_2.setMaximumSize(QtCore.QSize(16777215, 80))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semil")
        font.setPointSize(8)
        self.label_2.setFont(font)
        self.label_2.setStyleSheet("margin: 0;")
        self.label_2.setAlignment(QtCore.Qt.AlignCenter)
        self.label_2.setWordWrap(True)
        self.label_2.setObjectName("label_2")
        self.verticalLayout_6.addWidget(self.label_2)
        self.horizontalLayout_8.addWidget(self.frame_6)
        self.frame_7 = QtWidgets.QFrame(self.frame_3)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_7.sizePolicy().hasHeightForWidth())
        self.frame_7.setSizePolicy(sizePolicy)
        self.frame_7.setStyleSheet("background-color: white; margin: 0 0px;")
        self.frame_7.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_7.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_7.setObjectName("frame_7")
        self.verticalLayout_7 = QtWidgets.QVBoxLayout(self.frame_7)
        self.verticalLayout_7.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_7.setSpacing(10)
        self.verticalLayout_7.setObjectName("verticalLayout_7")
        self.label_5 = QtWidgets.QLabel(self.frame_7)
        self.label_5.setText("")
        # self.label_5.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/diversity.png"))
        self.label_5.setPixmap(QtGui.QPixmap(resource_path("icons/diversity.png")))
        self.label_5.setAlignment(QtCore.Qt.AlignCenter)
        self.label_5.setObjectName("label_5")
        self.verticalLayout_7.addWidget(self.label_5)
        self.label_7 = QtWidgets.QLabel(self.frame_7)
        self.label_7.setMaximumSize(QtCore.QSize(16777215, 20))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Text Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_7.setFont(font)
        self.label_7.setStyleSheet("font-weight: bolder;")
        self.label_7.setAlignment(QtCore.Qt.AlignCenter)
        self.label_7.setObjectName("label_7")
        self.verticalLayout_7.addWidget(self.label_7)
        self.label_6 = QtWidgets.QLabel(self.frame_7)
        self.label_6.setMaximumSize(QtCore.QSize(16777215, 80))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semil")
        font.setPointSize(8)
        self.label_6.setFont(font)
        self.label_6.setStyleSheet("margin: 0;")
        self.label_6.setAlignment(QtCore.Qt.AlignCenter)
        self.label_6.setWordWrap(True)
        self.label_6.setObjectName("label_6")
        self.verticalLayout_7.addWidget(self.label_6)
        self.horizontalLayout_8.addWidget(self.frame_7)
        self.frame_8 = QtWidgets.QFrame(self.frame_3)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_8.sizePolicy().hasHeightForWidth())
        self.frame_8.setSizePolicy(sizePolicy)
        self.frame_8.setStyleSheet("background-color: white;\n"
"margin: 0;")
        self.frame_8.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_8.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_8.setObjectName("frame_8")
        self.verticalLayout_8 = QtWidgets.QVBoxLayout(self.frame_8)
        self.verticalLayout_8.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_8.setSpacing(10)
        self.verticalLayout_8.setObjectName("verticalLayout_8")
        self.label_8 = QtWidgets.QLabel(self.frame_8)
        self.label_8.setText("")
        # self.label_8.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/book.png"))
        self.label_8.setPixmap(QtGui.QPixmap(resource_path("icons/book.png")))
        self.label_8.setAlignment(QtCore.Qt.AlignCenter)
        self.label_8.setObjectName("label_8")
        self.verticalLayout_8.addWidget(self.label_8)
        self.label_10 = QtWidgets.QLabel(self.frame_8)
        self.label_10.setMaximumSize(QtCore.QSize(16777215, 20))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Text Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_10.setFont(font)
        self.label_10.setStyleSheet("font-weight: bolder;")
        self.label_10.setAlignment(QtCore.Qt.AlignCenter)
        self.label_10.setObjectName("label_10")
        self.verticalLayout_8.addWidget(self.label_10)
        self.label_9 = QtWidgets.QLabel(self.frame_8)
        self.label_9.setMaximumSize(QtCore.QSize(16777215, 80))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semil")
        font.setPointSize(8)
        self.label_9.setFont(font)
        self.label_9.setStyleSheet("margin: 0;\n"
"padding: 0;")
        self.label_9.setAlignment(QtCore.Qt.AlignCenter)
        self.label_9.setWordWrap(True)
        self.label_9.setObjectName("label_9")
        self.verticalLayout_8.addWidget(self.label_9)
        self.horizontalLayout_8.addWidget(self.frame_8)
        self.verticalLayout_4.addWidget(self.frame_3, 0, QtCore.Qt.AlignHCenter)
        self.verticalLayout_3.addWidget(self.welcome_tab)
        self.stackedWidget.addWidget(self.page)
        self.page_2 = QtWidgets.QWidget()
        self.page_2.setStyleSheet("background-color: white;")
        self.page_2.setObjectName("page_2")
        self.verticalLayout = QtWidgets.QVBoxLayout(self.page_2)
        self.verticalLayout.setContentsMargins(0, 0, 0, 9)
        self.verticalLayout.setSpacing(0)
        self.verticalLayout.setObjectName("verticalLayout")
        self.close_tab_2 = QtWidgets.QFrame(self.page_2)
        self.close_tab_2.setMaximumSize(QtCore.QSize(16777215, 85))
        self.close_tab_2.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.close_tab_2.setFrameShadow(QtWidgets.QFrame.Raised)
        self.close_tab_2.setObjectName("close_tab_2")
        self.horizontalLayout_9 = QtWidgets.QHBoxLayout(self.close_tab_2)
        self.horizontalLayout_9.setContentsMargins(10, 35, 35, 10)
        self.horizontalLayout_9.setSpacing(6)
        self.horizontalLayout_9.setObjectName("horizontalLayout_9")
        spacerItem1 = QtWidgets.QSpacerItem(40, 20, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        self.horizontalLayout_9.addItem(spacerItem1)
        self.exit_btn_2 = QtWidgets.QPushButton(self.close_tab_2)
        self.exit_btn_2.setMinimumSize(QtCore.QSize(100, 42))
        self.exit_btn_2.setMaximumSize(QtCore.QSize(95, 40))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Symbol")
        font.setPointSize(8)
        font.setBold(False)
        font.setWeight(50)
        self.exit_btn_2.setFont(font)
        self.exit_btn_2.setStyleSheet("border: 2px solid orange;\n"
"border-radius: 20px;\n"
"font-size: 8.5px;\n"
" ")
        self.exit_btn_2.setObjectName("exit_btn_2")
        self.horizontalLayout_9.addWidget(self.exit_btn_2)
        self.verticalLayout.addWidget(self.close_tab_2)
        self.frame_9 = QtWidgets.QFrame(self.page_2)
        self.frame_9.setMinimumSize(QtCore.QSize(300, 0))
        self.frame_9.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_9.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_9.setObjectName("frame_9")
        self.verticalLayout_9 = QtWidgets.QVBoxLayout(self.frame_9)
        self.verticalLayout_9.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_9.setSpacing(10)
        self.verticalLayout_9.setObjectName("verticalLayout_9")
        self.frame_11 = QtWidgets.QFrame(self.frame_9)
        self.frame_11.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_11.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_11.setObjectName("frame_11")
        self.verticalLayout_11 = QtWidgets.QVBoxLayout(self.frame_11)
        self.verticalLayout_11.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_11.setSpacing(0)
        self.verticalLayout_11.setObjectName("verticalLayout_11")
        self.label = QtWidgets.QLabel(self.frame_11)
        self.label.setMaximumSize(QtCore.QSize(16777215, 16777215))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setPointSize(17)
        font.setBold(True)
        font.setWeight(75)
        self.label.setFont(font)
        self.label.setStyleSheet("color: gray;")
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setObjectName("label")
        self.verticalLayout_11.addWidget(self.label)
        self.verticalLayout_9.addWidget(self.frame_11)
        self.proj_name_line = QtWidgets.QLineEdit(self.frame_9)
        self.proj_name_line.setMaximumSize(QtCore.QSize(16777215, 16777215))
        self.proj_name_line.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.proj_name_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.proj_name_line.setAlignment(QtCore.Qt.AlignLeading|QtCore.Qt.AlignLeft|QtCore.Qt.AlignVCenter)
        self.proj_name_line.setObjectName("proj_name_line")
        self.verticalLayout_9.addWidget(self.proj_name_line)
        self.company_line = QtWidgets.QLineEdit(self.frame_9)
        self.company_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.company_line.setText("")
        self.company_line.setObjectName("company_line")
        self.verticalLayout_9.addWidget(self.company_line)
        self.customer_line = QtWidgets.QLineEdit(self.frame_9)
        self.customer_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.customer_line.setText("")
        self.customer_line.setObjectName("customer_line")
        self.verticalLayout_9.addWidget(self.customer_line)
        self.location_line = QtWidgets.QLineEdit(self.frame_9)
        self.location_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.location_line.setText("")
        self.location_line.setObjectName("location_line")
        self.verticalLayout_9.addWidget(self.location_line)
        self.date_line = QtWidgets.QLineEdit(self.frame_9)
        self.date_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.date_line.setText("")
        self.date_line.setObjectName("date_line")
        self.verticalLayout_9.addWidget(self.date_line)
        self.reference_line = QtWidgets.QLineEdit(self.frame_9)
        self.reference_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.reference_line.setText("")
        self.reference_line.setObjectName("reference_line")
        self.verticalLayout_9.addWidget(self.reference_line)
        self.proj_sq_ft_line = QtWidgets.QLineEdit(self.frame_9)
        self.proj_sq_ft_line.setStyleSheet("padding: 9px;\n"
"border-radius: 5px;border: 2px solid lightgray;")
        self.proj_sq_ft_line.setText("")
        self.proj_sq_ft_line.setObjectName("proj_sq_ft_line")
        self.verticalLayout_9.addWidget(self.proj_sq_ft_line)
        self.frame_10 = QtWidgets.QFrame(self.frame_9)
        self.frame_10.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_10.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_10.setObjectName("frame_10")
        self.verticalLayout_10 = QtWidgets.QVBoxLayout(self.frame_10)
        self.verticalLayout_10.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_10.setSpacing(0)
        self.verticalLayout_10.setObjectName("verticalLayout_10")
        self.create_proj_btn = QtWidgets.QPushButton(self.frame_10)
        self.create_proj_btn.setMinimumSize(QtCore.QSize(0, 0))
        self.create_proj_btn.setStyleSheet("padding: 10px;\n"
"border-radius: 5px;\n"
"color: white;\n"
"background-color: orange;")
        self.create_proj_btn.setObjectName("create_proj_btn")
        self.create_proj_btn.clicked.connect(self.goto_page3)
        self.verticalLayout_10.addWidget(self.create_proj_btn)
        self.verticalLayout_9.addWidget(self.frame_10)
        self.verticalLayout.addWidget(self.frame_9, 0, QtCore.Qt.AlignHCenter)
        self.stackedWidget.addWidget(self.page_2)
        self.page_3 = QtWidgets.QWidget()
        self.page_3.setStyleSheet("background-color: white;")
        self.page_3.setObjectName("page_3")
        self.verticalLayout_2 = QtWidgets.QVBoxLayout(self.page_3)
        self.verticalLayout_2.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_2.setSpacing(0)
        self.verticalLayout_2.setObjectName("verticalLayout_2")
        self.frame_17 = QtWidgets.QFrame(self.page_3)
        self.frame_17.setStyleSheet("background-color: white;")
        self.frame_17.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_17.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_17.setObjectName("frame_17")
        self.verticalLayout_13 = QtWidgets.QVBoxLayout(self.frame_17)
        self.verticalLayout_13.setContentsMargins(0, 30, 0, 0)
        self.verticalLayout_13.setSpacing(6)
        self.verticalLayout_13.setObjectName("verticalLayout_13")
        self.frame_14 = QtWidgets.QFrame(self.frame_17)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_14.sizePolicy().hasHeightForWidth())
        self.frame_14.setSizePolicy(sizePolicy)
        self.frame_14.setMaximumSize(QtCore.QSize(16777215, 60))
        self.frame_14.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_14.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_14.setObjectName("frame_14")
        self.horizontalLayout_11 = QtWidgets.QHBoxLayout(self.frame_14)
        self.horizontalLayout_11.setContentsMargins(9, 0, 0, 9)
        self.horizontalLayout_11.setSpacing(2)
        self.horizontalLayout_11.setObjectName("horizontalLayout_11")
        self.label_11 = QtWidgets.QLabel(self.frame_14)
        self.label_11.setMinimumSize(QtCore.QSize(20, 20))
        self.label_11.setText("")
        # self.label_11.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/add_photo.png"))
        self.label_11.setPixmap(QtGui.QPixmap(resource_path("icons/add_photo.png")))
        self.label_11.setScaledContents(False)
        self.label_11.setObjectName("label_11")
        self.horizontalLayout_11.addWidget(self.label_11)
        self.label_14 = QtWidgets.QLabel(self.frame_14)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_14.setFont(font)
        self.label_14.setObjectName("label_14")
        self.horizontalLayout_11.addWidget(self.label_14)
        self.verticalLayout_13.addWidget(self.frame_14, 0, QtCore.Qt.AlignBottom)
        self.frame_15 = QtWidgets.QFrame(self.frame_17)
        self.frame_15.setMinimumSize(QtCore.QSize(400, 200))
        self.frame_15.setStyleSheet("background-color: #F8F9FE;\n"
"border: 2px dashed orange;\n"
"border-radius: 20px;")
        self.frame_15.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_15.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_15.setObjectName("frame_15")

        enable_drag_drop(self.frame_15, self.handle_file_drop)

        self.verticalLayout_12 = QtWidgets.QVBoxLayout(self.frame_15)
        self.verticalLayout_12.setContentsMargins(10, 0, 10, 0)
        self.verticalLayout_12.setSpacing(6)
        self.verticalLayout_12.setObjectName("verticalLayout_12")
        self.label_12 = QtWidgets.QLabel(self.frame_15)
        self.label_12.setStyleSheet("border: 0;")
        self.label_12.setText("")
        # self.label_12.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/upload.png"))
        self.label_12.setPixmap(QtGui.QPixmap(resource_path("icons/upload.png")))
        self.label_12.setScaledContents(False)
        self.label_12.setAlignment(QtCore.Qt.AlignCenter)
        self.label_12.setObjectName("label_12")
        self.verticalLayout_12.addWidget(self.label_12)
        self.frame_16 = QtWidgets.QFrame(self.frame_15)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_16.sizePolicy().hasHeightForWidth())
        self.frame_16.setSizePolicy(sizePolicy)
        self.frame_16.setMinimumSize(QtCore.QSize(0, 0))
        self.frame_16.setMaximumSize(QtCore.QSize(16777215, 25))
        self.frame_16.setStyleSheet("border: 0;")
        self.frame_16.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_16.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_16.setObjectName("frame_16")
        self.horizontalLayout_12 = QtWidgets.QHBoxLayout(self.frame_16)
        self.horizontalLayout_12.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_12.setSpacing(0)
        self.horizontalLayout_12.setObjectName("horizontalLayout_12")
        self.label_15 = QtWidgets.QLabel(self.frame_16)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_15.sizePolicy().hasHeightForWidth())
        self.label_15.setSizePolicy(sizePolicy)
        self.label_15.setMaximumSize(QtCore.QSize(16777215, 20))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.label_15.setFont(font)
        self.label_15.setStyleSheet("")
        self.label_15.setObjectName("label_15")
        self.horizontalLayout_12.addWidget(self.label_15)
        self.browse_btn = QtWidgets.QPushButton(self.frame_16)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.browse_btn.sizePolicy().hasHeightForWidth())
        self.browse_btn.setSizePolicy(sizePolicy)
        self.browse_btn.setMinimumSize(QtCore.QSize(0, 0))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setUnderline(True)
        font.setWeight(75)
        self.browse_btn.setFont(font)
        self.browse_btn.setStyleSheet("border: 0;\n"
"background-color: transparent;\n"
"color: darkorange;\n"
"text-decoration: underline;")
        self.browse_btn.setObjectName("browse_btn")
        self.browse_btn.clicked.connect(self.browse_pdf)
        self.horizontalLayout_12.addWidget(self.browse_btn)
        self.verticalLayout_12.addWidget(self.frame_16, 0, QtCore.Qt.AlignHCenter)
        self.label_16 = QtWidgets.QLabel(self.frame_15)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_16.setFont(font)
        self.label_16.setStyleSheet("color: gray;\n"
"border: 0;")
        self.label_16.setAlignment(QtCore.Qt.AlignCenter)
        self.label_16.setObjectName("label_16")
        self.verticalLayout_12.addWidget(self.label_16, 0, QtCore.Qt.AlignTop)
        self.verticalLayout_13.addWidget(self.frame_15)
        self.label_13 = QtWidgets.QLabel(self.frame_17)
        self.label_13.setMinimumSize(QtCore.QSize(0, 30))
        self.label_13.setMaximumSize(QtCore.QSize(16777215, 30))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(62)
        self.label_13.setFont(font)
        self.label_13.setStyleSheet("color: gray;\n"
"font-weight: 500;")
        self.label_13.setObjectName("label_13")
        self.verticalLayout_13.addWidget(self.label_13)
        self.frame_12 = QtWidgets.QFrame(self.frame_17)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_12.sizePolicy().hasHeightForWidth())
        self.frame_12.setSizePolicy(sizePolicy)
        self.frame_12.setStyleSheet("border: 2px solid gray;\n"
"border-radius: 5;")
        self.frame_12.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_12.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_12.setObjectName("frame_12")
        self.horizontalLayout_13 = QtWidgets.QHBoxLayout(self.frame_12)
        self.horizontalLayout_13.setContentsMargins(9, 4, 9, 4)
        self.horizontalLayout_13.setSpacing(0)
        self.horizontalLayout_13.setObjectName("horizontalLayout_13")
        self.doc_name = QtWidgets.QLabel(self.frame_12)
        self.doc_name.setStyleSheet("border: 0;")
        self.doc_name.setObjectName("doc_name")
        self.horizontalLayout_13.addWidget(self.doc_name)
        self.delete_btn = QtWidgets.QPushButton(self.frame_12)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.delete_btn.sizePolicy().hasHeightForWidth())
        self.delete_btn.setSizePolicy(sizePolicy)
        self.delete_btn.setStyleSheet("border: 0;")
        self.delete_btn.setText("")
        icon = QtGui.QIcon()
        # icon.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/delete.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon.addPixmap(QtGui.QPixmap(resource_path("icons/delete.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.delete_btn.setIcon(icon)
        self.delete_btn.clicked.connect(self.remove_up_pg3_file)
        self.delete_btn.setObjectName("delete_btn")
        self.horizontalLayout_13.addWidget(self.delete_btn)
        self.verticalLayout_13.addWidget(self.frame_12)
        self.frame_13 = QtWidgets.QFrame(self.frame_17)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_13.sizePolicy().hasHeightForWidth())
        self.frame_13.setSizePolicy(sizePolicy)
        self.frame_13.setMinimumSize(QtCore.QSize(0, 100))
        self.frame_13.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_13.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_13.setObjectName("frame_13")
        self.horizontalLayout_14 = QtWidgets.QHBoxLayout(self.frame_13)
        self.horizontalLayout_14.setObjectName("horizontalLayout_14")
        self.horizontalLayout_14.setContentsMargins(0, 4, 0, 4)
        self.single_btn = QtWidgets.QPushButton(self.frame_13)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.single_btn.setFont(font)
        self.single_btn.setStyleSheet("padding: 8px;\n"
"border-radius: 5px;\n"
"color: black;\n"
"border: 2px solid orange;\n"
"background-color: white;")
        self.single_btn.setObjectName("single_btn")
        self.horizontalLayout_14.addWidget(self.single_btn)
        self.multiple_btn = QtWidgets.QPushButton(self.frame_13)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.multiple_btn.setFont(font)
        self.multiple_btn.setStyleSheet("padding: 8px;\n"
"border-radius: 5px;\n"
"color: black;\n"
"border: 1px solid black;\n"
"background-color: #F8F9FE;")
        self.multiple_btn.setObjectName("multiple_btn")
        self.horizontalLayout_14.addWidget(self.multiple_btn)
        self.combined_btn = QtWidgets.QPushButton(self.frame_13)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.combined_btn.setFont(font)
        self.combined_btn.setStyleSheet("padding: 8px;\n"
"border-radius: 5px;\n"
"color: black;\n"
"border: 1px solid black;\n"
"background-color: #F8F9FE;")
        self.combined_btn.setObjectName("combined_btn")
        self.horizontalLayout_14.addWidget(self.combined_btn)
        self.upload_btn = QtWidgets.QPushButton(self.frame_13)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.upload_btn.sizePolicy().hasHeightForWidth())
        self.upload_btn.setSizePolicy(sizePolicy)
        self.upload_btn.setMinimumSize(QtCore.QSize(0, 0))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.upload_btn.setFont(font)
        self.upload_btn.setStyleSheet("padding: 10px;\n"
"border-radius: 5px;\n"
"color: black;\n"
"background-color: orange;")
        self.upload_btn.setObjectName("upload_btn")
        self.horizontalLayout_14.addWidget(self.upload_btn)
        self.verticalLayout_13.addWidget(self.frame_13)
        self.move_est_btn = QtWidgets.QPushButton(self.frame_17)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.move_est_btn.setFont(font)
        self.move_est_btn.setStyleSheet("padding: 10px;\n"
"border-radius: 5px;\n"
"color: white;\n"
"background-color: orange;")
        self.move_est_btn.setObjectName("move_est_btn")
        self.move_est_btn.clicked.connect(self.goto_page5)
        self.verticalLayout_13.addWidget(self.move_est_btn)
        self.verticalLayout_2.addWidget(self.frame_17, 0, QtCore.Qt.AlignHCenter|QtCore.Qt.AlignCenter)
        self.stackedWidget.addWidget(self.page_3)
        self.page_4 = QtWidgets.QWidget()
        self.page_4.setObjectName("page_4")
        self.verticalLayout_14 = QtWidgets.QVBoxLayout(self.page_4)
        self.verticalLayout_14.setContentsMargins(-1, -1, -1, 25)
        self.verticalLayout_14.setObjectName("verticalLayout_14")
        self.close_tab_3 = QtWidgets.QFrame(self.page_4)
        self.close_tab_3.setMaximumSize(QtCore.QSize(16777215, 85))
        self.close_tab_3.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.close_tab_3.setFrameShadow(QtWidgets.QFrame.Raised)
        self.close_tab_3.setObjectName("close_tab_3")
        self.horizontalLayout_3 = QtWidgets.QHBoxLayout(self.close_tab_3)
        self.horizontalLayout_3.setContentsMargins(10, 35, 35, 10)
        self.horizontalLayout_3.setSpacing(6)
        self.horizontalLayout_3.setObjectName("horizontalLayout_3")
        spacerItem2 = QtWidgets.QSpacerItem(40, 20, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        self.horizontalLayout_3.addItem(spacerItem2)
        self.exit_btn_4 = QtWidgets.QPushButton(self.close_tab_3)
        self.exit_btn_4.setMinimumSize(QtCore.QSize(100, 42))
        self.exit_btn_4.setMaximumSize(QtCore.QSize(95, 40))
        font = QtGui.QFont()
        font.setFamily("Segoe UI Symbol")
        font.setPointSize(8)
        font.setBold(False)
        font.setWeight(50)
        self.exit_btn_4.setFont(font)
        self.exit_btn_4.setStyleSheet("border: 2px solid orange;\n"
"border-radius: 20px;\n"
"font-size: 8.5px;\n"
" ")
        self.exit_btn_4.setObjectName("exit_btn_4")
        self.horizontalLayout_3.addWidget(self.exit_btn_4)
        self.verticalLayout_14.addWidget(self.close_tab_3)
        self.label_19 = QtWidgets.QLabel(self.page_4)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_19.sizePolicy().hasHeightForWidth())
        self.label_19.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setPointSize(12)
        font.setBold(True)
        font.setWeight(62)
        self.label_19.setFont(font)
        self.label_19.setStyleSheet("font-weight: 500;\n"
"margin-left: 20px;")
        self.label_19.setObjectName("label_19")
        self.verticalLayout_14.addWidget(self.label_19)
        self.frame_18 = QtWidgets.QFrame(self.page_4)
        self.frame_18.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_18.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_18.setObjectName("frame_18")
        self.horizontalLayout_10 = QtWidgets.QHBoxLayout(self.frame_18)
        self.horizontalLayout_10.setContentsMargins(-1, 9, -1, 0)
        self.horizontalLayout_10.setObjectName("horizontalLayout_10")
        self.tableWidget = QtWidgets.QTableWidget(self.frame_18)
        self.tableWidget.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.tableWidget.setStyleSheet("QHeaderView::section {\n"
"    background-color: #F1F4F9;\n"
"    color: black;\n"
"    font-weight: bold;\n"
"    font-size: 12px;\n"
"    border: 0;\n"
"    padding: 6px;\n"
"}\n"
"QHeaderView::section:first {\n"
"    border-top-left-radius: 10px;\n"
"    border-bottom-left-radius: 10px;\n"
"}\n"
"QHeaderView::section:last {\n"
"    border-top-right-radius: 10px;\n"
"    border-bottom-right-radius: 10px;\n"
"}\n"
"QTableWidget {\n"
"   border: none;\n"
"}")
        self.tableWidget.setObjectName("tableWidget")
        self.tableWidget.setColumnCount(7)
        self.tableWidget.setRowCount(1)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setVerticalHeaderItem(0, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(0, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(1, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(2, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(3, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(4, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(5, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setHorizontalHeaderItem(6, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        icon1 = QtGui.QIcon()
        # icon1.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/add_files.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon1.addPixmap(QtGui.QPixmap(resource_path("icons/add_files.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        item.setIcon(icon1)
        self.tableWidget.setItem(0, 0, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setItem(0, 1, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setItem(0, 2, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setItem(0, 3, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setItem(0, 4, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tableWidget.setItem(0, 5, item)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        brush = QtGui.QBrush(QtGui.QColor(255, 255, 255))
        brush.setStyle(QtCore.Qt.NoBrush)
        item.setBackground(brush)
        brush = QtGui.QBrush(QtGui.QColor(0, 0, 0))
        brush.setStyle(QtCore.Qt.SolidPattern)
        item.setForeground(brush)
        self.tableWidget.setItem(0, 6, item)
        self.tableWidget.horizontalHeader().setCascadingSectionResizes(False)
        self.tableWidget.horizontalHeader().setStretchLastSection(False)
        self.tableWidget.verticalHeader().setVisible(False)
        self.horizontalLayout_10.addWidget(self.tableWidget)
        self.verticalLayout_14.addWidget(self.frame_18)
        self.frame_19 = QtWidgets.QFrame(self.page_4)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_19.sizePolicy().hasHeightForWidth())
        self.frame_19.setSizePolicy(sizePolicy)
        self.frame_19.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_19.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_19.setObjectName("frame_19")
        self.horizontalLayout_15 = QtWidgets.QHBoxLayout(self.frame_19)
        self.horizontalLayout_15.setContentsMargins(25, 12, 25, -1)
        self.horizontalLayout_15.setObjectName("horizontalLayout_15")
        self.ok_btn = QtWidgets.QPushButton(self.frame_19)
        self.ok_btn.setMinimumSize(QtCore.QSize(150, 0))
        self.ok_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid #26567C;\n"
"    border-radius: 15px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"    padding: 10px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #26567C;\n"
"    color: white;\n"
"}")
        self.ok_btn.setObjectName("ok_btn")
        self.horizontalLayout_15.addWidget(self.ok_btn)
        self.cancel_btn = QtWidgets.QPushButton(self.frame_19)
        self.cancel_btn.setMinimumSize(QtCore.QSize(150, 0))
        self.cancel_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid #26567C;\n"
"    border-radius: 15px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"    padding: 10px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #26567C;\n"
"    color: white;\n"
"}")
        self.cancel_btn.setObjectName("cancel_btn")
        self.horizontalLayout_15.addWidget(self.cancel_btn)
        self.show_all_btn = QtWidgets.QPushButton(self.frame_19)
        self.show_all_btn.setMinimumSize(QtCore.QSize(150, 0))
        self.show_all_btn.setStyleSheet(" QPushButton {\n"
"    border: 2px solid #26567C;\n"
"    border-radius: 15px;\n"
"    font-size: 8.5px;\n"
"    color: black;\n"
"    background-color: white;\n"
"    padding: 10px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #26567C;\n"
"    color: white;\n"
"}")
        self.show_all_btn.setObjectName("show_all_btn")
        self.horizontalLayout_15.addWidget(self.show_all_btn)
        self.verticalLayout_14.addWidget(self.frame_19, 0, QtCore.Qt.AlignHCenter)
        self.stackedWidget.addWidget(self.page_4)
        self.page_5 = QtWidgets.QWidget()
        self.page_5.setStyleSheet("background-color: black;")
        self.page_5.setObjectName("page_5")
        self.verticalLayout_15 = QtWidgets.QVBoxLayout(self.page_5)
        self.verticalLayout_15.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_15.setSpacing(0)
        self.verticalLayout_15.setObjectName("verticalLayout_15")
        self.frame_21 = QtWidgets.QFrame(self.page_5)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_21.sizePolicy().hasHeightForWidth())
        self.frame_21.setSizePolicy(sizePolicy)
        self.frame_21.setStyleSheet("background-color: black; border-bottom: 2px solid #0E373D;")
        self.frame_21.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_21.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_21.setObjectName("frame_21")
        self.horizontalLayout_4 = QtWidgets.QHBoxLayout(self.frame_21)
        self.horizontalLayout_4.setContentsMargins(9, 9, -1, 9)
        self.horizontalLayout_4.setObjectName("horizontalLayout_4")
        self.label_17 = QtWidgets.QLabel(self.frame_21)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_17.sizePolicy().hasHeightForWidth())
        self.label_17.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(10)
        font.setBold(True)
        font.setWeight(75)
        self.label_17.setFont(font)
        self.label_17.setStyleSheet("color: #20899C; border: 0;")
        self.label_17.setObjectName("label_17")
        self.horizontalLayout_4.addWidget(self.label_17)
        self.delete_btn_2 = QtWidgets.QPushButton(self.frame_21)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.delete_btn_2.setFont(font)
        self.delete_btn_2.setStyleSheet("background-color: red;\n"
"border-radius: 10px;\n"
"color: white;\n"
"padding: 8px;")
        icon2 = QtGui.QIcon()
        # icon2.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/delete_white.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon2.addPixmap(QtGui.QPixmap(resource_path("icons/delete_white.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.delete_btn_2.setIcon(icon2)
        self.delete_btn_2.setIconSize(QtCore.QSize(20, 18))
        self.delete_btn_2.setObjectName("delete_btn_2")
        self.horizontalLayout_4.addWidget(self.delete_btn_2)
        self.rename_btn = QtWidgets.QPushButton(self.frame_21)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.rename_btn.setFont(font)
        self.rename_btn.setStyleSheet("background-color: #CA8A04;\n"
"color: white;\n"
"border-radius: 10px;\n"
"padding: 8px;")
        icon3 = QtGui.QIcon()
        # icon3.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/edit_white.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon3.addPixmap(QtGui.QPixmap(resource_path("icons/edit_white.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.rename_btn.setIcon(icon3)
        self.rename_btn.setIconSize(QtCore.QSize(22, 18))
        self.rename_btn.setObjectName("rename_btn")
        self.horizontalLayout_4.addWidget(self.rename_btn)
        self.select_mv_proj_btn = QtWidgets.QPushButton(self.frame_21)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.select_mv_proj_btn.sizePolicy().hasHeightForWidth())
        self.select_mv_proj_btn.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.select_mv_proj_btn.setFont(font)
        self.select_mv_proj_btn.setStyleSheet("background-color: #21D5E6;\n"
"border-radius: 10px;\n"
"padding: 8px;")
        icon4 = QtGui.QIcon()
        # icon4.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/arrow_right.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon4.addPixmap(QtGui.QPixmap(resource_path("icons/arrow_right.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.select_mv_proj_btn.setIcon(icon4)
        self.select_mv_proj_btn.setIconSize(QtCore.QSize(25, 25))
        self.select_mv_proj_btn.setObjectName("select_mv_proj_btn")
        self.select_mv_proj_btn.clicked.connect(self.goto_page6)
        self.horizontalLayout_4.addWidget(self.select_mv_proj_btn)
        self.verticalLayout_15.addWidget(self.frame_21)
        self.frame_20 = QtWidgets.QFrame(self.page_5)
        self.frame_20.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_20.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_20.setObjectName("frame_20")
        self.horizontalLayout_16 = QtWidgets.QHBoxLayout(self.frame_20)
        self.horizontalLayout_16.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_16.setSpacing(0)
        self.horizontalLayout_16.setObjectName("horizontalLayout_16")
        self.frame_22 = QtWidgets.QFrame(self.frame_20)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_22.sizePolicy().hasHeightForWidth())
        self.frame_22.setSizePolicy(sizePolicy)
        self.frame_22.setStyleSheet("background-color: #1A1A1A;")
        self.frame_22.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_22.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_22.setObjectName("frame_22")
        self.verticalLayout_18 = QtWidgets.QVBoxLayout(self.frame_22)
        self.verticalLayout_18.setContentsMargins(0, -1, 0, 0)
        self.verticalLayout_18.setSpacing(9)
        self.verticalLayout_18.setObjectName("verticalLayout_18")
        self.label_18 = QtWidgets.QLabel(self.frame_22)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_18.setFont(font)
        self.label_18.setStyleSheet("color: #20899C; border-bottom: 1px solid #0E373D; padding-bottom: 10px; padding-left: 10px;")
        self.label_18.setObjectName("label_18")
        self.verticalLayout_18.addWidget(self.label_18)
        self.scrollArea = QtWidgets.QScrollArea(self.frame_22)
        self.scrollArea.setStyleSheet("border: 0;")
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setObjectName("scrollArea")
        self.scrollAreaWidgetContents = QtWidgets.QWidget()
        self.scrollAreaWidgetContents.setGeometry(QtCore.QRect(0, 0, 227, 673))
        self.scrollAreaWidgetContents.setObjectName("scrollAreaWidgetContents")
        self.verticalLayout_40 = QtWidgets.QVBoxLayout(self.scrollAreaWidgetContents)
        self.verticalLayout_40.setContentsMargins(-1, 0, 4, 0)
        self.verticalLayout_40.setSpacing(6)
        self.verticalLayout_40.setObjectName("verticalLayout_40")
        self.frame_65 = QtWidgets.QFrame(self.scrollAreaWidgetContents)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_65.sizePolicy().hasHeightForWidth())
        self.frame_65.setSizePolicy(sizePolicy)
        self.frame_65.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_65.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_65.setObjectName("frame_65")
        self.horizontalLayout_38 = QtWidgets.QHBoxLayout(self.frame_65)
        self.horizontalLayout_38.setObjectName("horizontalLayout_38")
        self.frame_68 = QtWidgets.QFrame(self.frame_65)
        self.frame_68.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_68.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_68.setObjectName("frame_68")
        self.verticalLayout_45 = QtWidgets.QVBoxLayout(self.frame_68)
        self.verticalLayout_45.setObjectName("verticalLayout_45")
        self.label_60 = QtWidgets.QLabel(self.frame_68)
        self.label_60.setStyleSheet("color: white;")
        self.label_60.setObjectName("label_60")
        self.verticalLayout_45.addWidget(self.label_60)
        self.label_61 = QtWidgets.QLabel(self.frame_68)
        self.label_61.setStyleSheet("color: gray;")
        self.label_61.setObjectName("label_61")
        self.verticalLayout_45.addWidget(self.label_61)
        self.horizontalLayout_38.addWidget(self.frame_68)
        self.frame_66 = QtWidgets.QFrame(self.frame_65)
        self.frame_66.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_66.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_66.setObjectName("frame_66")
        self.verticalLayout_43 = QtWidgets.QVBoxLayout(self.frame_66)
        self.verticalLayout_43.setObjectName("verticalLayout_43")
        self.horizontalLayout_38.addWidget(self.frame_66)
        self.frame_67 = QtWidgets.QFrame(self.frame_65)
        self.frame_67.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_67.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_67.setObjectName("frame_67")
        self.verticalLayout_44 = QtWidgets.QVBoxLayout(self.frame_67)
        self.verticalLayout_44.setObjectName("verticalLayout_44")
        self.label_63 = QtWidgets.QLabel(self.frame_67)
        self.label_63.setText("")
        # self.label_63.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/pdf.png"))
        self.label_63.setPixmap(QtGui.QPixmap(resource_path("icons/pdf.png")))
        self.label_63.setAlignment(QtCore.Qt.AlignCenter)
        self.label_63.setObjectName("label_63")
        self.verticalLayout_44.addWidget(self.label_63)
        self.horizontalLayout_38.addWidget(self.frame_67)
        self.verticalLayout_40.addWidget(self.frame_65)
        self.frame_62 = QtWidgets.QFrame(self.scrollAreaWidgetContents)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_62.sizePolicy().hasHeightForWidth())
        self.frame_62.setSizePolicy(sizePolicy)
        self.frame_62.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_62.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_62.setObjectName("frame_62")
        self.horizontalLayout_37 = QtWidgets.QHBoxLayout(self.frame_62)
        self.horizontalLayout_37.setObjectName("horizontalLayout_37")
        self.frame_63 = QtWidgets.QFrame(self.frame_62)
        self.frame_63.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_63.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_63.setObjectName("frame_63")
        self.verticalLayout_41 = QtWidgets.QVBoxLayout(self.frame_63)
        self.verticalLayout_41.setObjectName("verticalLayout_41")
        self.label_57 = QtWidgets.QLabel(self.frame_63)
        self.label_57.setStyleSheet("color: white;")
        self.label_57.setObjectName("label_57")
        self.verticalLayout_41.addWidget(self.label_57)
        self.label_58 = QtWidgets.QLabel(self.frame_63)
        self.label_58.setStyleSheet("color: gray;")
        self.label_58.setObjectName("label_58")
        self.verticalLayout_41.addWidget(self.label_58)
        self.horizontalLayout_37.addWidget(self.frame_63)
        self.frame_64 = QtWidgets.QFrame(self.frame_62)
        self.frame_64.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_64.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_64.setObjectName("frame_64")
        self.verticalLayout_42 = QtWidgets.QVBoxLayout(self.frame_64)
        self.verticalLayout_42.setObjectName("verticalLayout_42")
        self.label_59 = QtWidgets.QLabel(self.frame_64)
        self.label_59.setText("")
        # self.label_59.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/image.png"))
        self.label_59.setPixmap(QtGui.QPixmap(resource_path("icons/image.png")))
        self.label_59.setAlignment(QtCore.Qt.AlignRight|QtCore.Qt.AlignTrailing|QtCore.Qt.AlignVCenter)
        self.label_59.setObjectName("label_59")
        self.verticalLayout_42.addWidget(self.label_59)
        self.horizontalLayout_37.addWidget(self.frame_64)
        self.verticalLayout_40.addWidget(self.frame_62)
        spacerItem3 = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_40.addItem(spacerItem3)
        self.scrollArea.setWidget(self.scrollAreaWidgetContents)
        self.verticalLayout_18.addWidget(self.scrollArea)
        self.horizontalLayout_16.addWidget(self.frame_22)
        self.frame_23 = QtWidgets.QFrame(self.frame_20)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_23.sizePolicy().hasHeightForWidth())
        self.frame_23.setSizePolicy(sizePolicy)
        self.frame_23.setMinimumSize(QtCore.QSize(300, 0))
        self.frame_23.setStyleSheet("background-color: black; border-left: 1px solid #0E373D;")
        self.frame_23.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_23.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_23.setObjectName("frame_23")
        self.verticalLayout_17 = QtWidgets.QVBoxLayout(self.frame_23)
        self.verticalLayout_17.setContentsMargins(0, -1, 0, 0)
        self.verticalLayout_17.setSpacing(9)
        self.verticalLayout_17.setObjectName("verticalLayout_17")
        self.label_20 = QtWidgets.QLabel(self.frame_23)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_20.setFont(font)
        self.label_20.setStyleSheet("color: #20899C; border: 0; border-bottom: 1px solid #0E373D; padding-bottom: 10px; padding-left: 10px;")
        self.label_20.setObjectName("label_20")
        self.verticalLayout_17.addWidget(self.label_20)
        self.scrollArea_2 = QtWidgets.QScrollArea(self.frame_23)
        self.scrollArea_2.setStyleSheet("background-color: black; border: 0;")
        self.scrollArea_2.setWidgetResizable(True)
        self.scrollArea_2.setObjectName("scrollArea_2")
        self.scrollAreaWidgetContents_2 = QtWidgets.QWidget()
        self.scrollAreaWidgetContents_2.setGeometry(QtCore.QRect(0, 0, 298, 673))
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.scrollAreaWidgetContents_2.sizePolicy().hasHeightForWidth())
        self.scrollAreaWidgetContents_2.setSizePolicy(sizePolicy)
        self.scrollAreaWidgetContents_2.setContentsMargins(3, 0, 3, 0)
        self.scrollAreaWidgetContents_2.setObjectName("scrollAreaWidgetContents_2")
        self.verticalLayout_46 = QtWidgets.QVBoxLayout(self.scrollAreaWidgetContents_2)
        self.verticalLayout_46.setObjectName("verticalLayout_46")
        self.frame_69 = QtWidgets.QFrame(self.scrollAreaWidgetContents_2)
        self.frame_69.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_69.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_69.setObjectName("frame_69")
        self.horizontalLayout_40 = QtWidgets.QHBoxLayout(self.frame_69)
        self.horizontalLayout_40.setObjectName("horizontalLayout_40")
        self.label_62 = QtWidgets.QLabel(self.frame_69)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_62.sizePolicy().hasHeightForWidth())
        self.label_62.setSizePolicy(sizePolicy)
        self.label_62.setText("")
        # self.label_62.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/activity_zone_32dp_EEE_FILL0_wght400_GRAD0_opsz40.png"))
        self.label_62.setPixmap(QtGui.QPixmap(resource_path("icons/activity_zone_32dp_EEE_FILL0_wght400_GRAD0_opsz40.png")))
        self.label_62.setObjectName("label_62")
        self.horizontalLayout_40.addWidget(self.label_62)
        self.verticalLayout_46.addWidget(self.frame_69)
        spacerItem4 = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_46.addItem(spacerItem4)
        self.scrollArea_2.setWidget(self.scrollAreaWidgetContents_2)
        self.verticalLayout_17.addWidget(self.scrollArea_2)
        self.horizontalLayout_16.addWidget(self.frame_23)
        self.frame_24 = QtWidgets.QFrame(self.frame_20)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_24.sizePolicy().hasHeightForWidth())
        self.frame_24.setSizePolicy(sizePolicy)
        self.frame_24.setStyleSheet("background-color: black; border-left: 1px solid #0E373D;")
        self.frame_24.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_24.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_24.setObjectName("frame_24")
        self.verticalLayout_16 = QtWidgets.QVBoxLayout(self.frame_24)
        self.verticalLayout_16.setContentsMargins(0, -1, 0, -1)
        self.verticalLayout_16.setSpacing(0)
        self.verticalLayout_16.setObjectName("verticalLayout_16")
        self.frame_25 = QtWidgets.QFrame(self.frame_24)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_25.sizePolicy().hasHeightForWidth())
        self.frame_25.setSizePolicy(sizePolicy)
        self.frame_25.setStyleSheet("border: 0;")
        self.frame_25.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_25.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_25.setObjectName("frame_25")
        self.horizontalLayout_17 = QtWidgets.QHBoxLayout(self.frame_25)
        self.horizontalLayout_17.setContentsMargins(9, 0, -1, 9)
        self.horizontalLayout_17.setObjectName("horizontalLayout_17")
        self.label_21 = QtWidgets.QLabel(self.frame_25)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_21.sizePolicy().hasHeightForWidth())
        self.label_21.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(9)
        font.setBold(True)
        font.setWeight(75)
        self.label_21.setFont(font)
        self.label_21.setStyleSheet("color: #20899C;\n"
"border: 0;")
        self.label_21.setObjectName("label_21")
        self.horizontalLayout_17.addWidget(self.label_21)
        self.zoom_in_btn = QtWidgets.QPushButton(self.frame_25)
        self.zoom_in_btn.setStyleSheet("background-color: #1A1A1A; \n"
"border: 0; \n"
"border-radius: 5px;\n"
"padding: 5px;")
        self.zoom_in_btn.setText("")
        icon5 = QtGui.QIcon()
        # icon5.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/zoom_in.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon5.addPixmap(QtGui.QPixmap(resource_path("icons/zoom_in.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.zoom_in_btn.setIcon(icon5)
        self.zoom_in_btn.setIconSize(QtCore.QSize(20, 20))
        self.zoom_in_btn.setObjectName("zoom_in_btn")
        self.horizontalLayout_17.addWidget(self.zoom_in_btn)
        self.zoom_out_btn = QtWidgets.QPushButton(self.frame_25)
        self.zoom_out_btn.setStyleSheet("background-color: #1A1A1A; \n"
"border: 0; \n"
"border-radius: 5px;\n"
"padding: 5px;")
        self.zoom_out_btn.setText("")
        icon6 = QtGui.QIcon()
        # icon6.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/zoom_out.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon6.addPixmap(QtGui.QPixmap(resource_path("icons/zoom_out.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.zoom_out_btn.setIcon(icon6)
        self.zoom_out_btn.setIconSize(QtCore.QSize(20, 20))
        self.zoom_out_btn.setObjectName("zoom_out_btn")
        self.horizontalLayout_17.addWidget(self.zoom_out_btn)
        self.full_screen_btn = QtWidgets.QPushButton(self.frame_25)
        self.full_screen_btn.setStyleSheet("background-color: #1A1A1A; \n"
"border: 0; \n"
"border-radius: 5px;\n"
"padding: 5px;")
        self.full_screen_btn.setText("")
        icon7 = QtGui.QIcon()
        # icon7.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/fullscreen.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon7.addPixmap(QtGui.QPixmap(resource_path("icons/fullscreen.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.full_screen_btn.setIcon(icon7)
        self.full_screen_btn.setIconSize(QtCore.QSize(20, 20))
        self.full_screen_btn.setObjectName("full_screen_btn")
        self.horizontalLayout_17.addWidget(self.full_screen_btn)
        self.verticalLayout_16.addWidget(self.frame_25)
        self.prew_picture = QtWidgets.QFrame(self.frame_24)
        self.prew_picture.setStyleSheet("border-top: 1px solid #0E373D;")
        self.prew_picture.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.prew_picture.setFrameShadow(QtWidgets.QFrame.Raised)
        self.prew_picture.setObjectName("prew_picture")
        self.horizontalLayout_39 = QtWidgets.QHBoxLayout(self.prew_picture)
        self.horizontalLayout_39.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_39.setObjectName("horizontalLayout_39")
        self.img = QtWidgets.QLabel(self.prew_picture)
        self.img.setStyleSheet("border: 0;")
        self.img.setText("")
        self.img.setObjectName("img")
        self.horizontalLayout_39.addWidget(self.img)
        self.verticalLayout_16.addWidget(self.prew_picture)
        self.horizontalLayout_16.addWidget(self.frame_24)
        self.verticalLayout_15.addWidget(self.frame_20)
        self.stackedWidget.addWidget(self.page_5)
        self.page_6 = QtWidgets.QWidget()
        self.page_6.setStyleSheet("background-color: #111828;")
        self.page_6.setObjectName("page_6")
        self.horizontalLayout_18 = QtWidgets.QHBoxLayout(self.page_6)
        self.horizontalLayout_18.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_18.setSpacing(0)
        self.horizontalLayout_18.setObjectName("horizontalLayout_18")
        self.frame_27 = QtWidgets.QFrame(self.page_6)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_27.sizePolicy().hasHeightForWidth())
        self.frame_27.setSizePolicy(sizePolicy)
        self.frame_27.setStyleSheet("background-color: #111828;")
        self.frame_27.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_27.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_27.setObjectName("frame_27")
        self.verticalLayout_19 = QtWidgets.QVBoxLayout(self.frame_27)
        self.verticalLayout_19.setContentsMargins(4, 0, 0, 0)
        self.verticalLayout_19.setSpacing(0)
        self.verticalLayout_19.setObjectName("verticalLayout_19")
        self.frame_28 = QtWidgets.QFrame(self.frame_27)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_28.sizePolicy().hasHeightForWidth())
        self.frame_28.setSizePolicy(sizePolicy)
        self.frame_28.setStyleSheet("border-bottom: 1px solid #1F2937;")
        self.frame_28.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_28.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_28.setObjectName("frame_28")
        self.horizontalLayout_19 = QtWidgets.QHBoxLayout(self.frame_28)
        self.horizontalLayout_19.setContentsMargins(0, 5, 0, 5)
        self.horizontalLayout_19.setSpacing(0)
        self.horizontalLayout_19.setObjectName("horizontalLayout_19")
        self.frame_31 = QtWidgets.QFrame(self.frame_28)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_31.sizePolicy().hasHeightForWidth())
        self.frame_31.setSizePolicy(sizePolicy)
        self.frame_31.setAutoFillBackground(False)
        self.frame_31.setStyleSheet("background: qlineargradient(\n"
"            x1:0, y1:0, x2:0, y2:1,\n"
"            stop:0 #5571F8, stop:1 #843FD0\n"
"        );\n"
"padding: 2px;\n"
"border-radius: 7px; border-bottom: 0;")
        self.frame_31.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_31.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_31.setObjectName("frame_31")
        self.verticalLayout_20 = QtWidgets.QVBoxLayout(self.frame_31)
        self.verticalLayout_20.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_20.setSpacing(0)
        self.verticalLayout_20.setObjectName("verticalLayout_20")
        self.label_22 = QtWidgets.QLabel(self.frame_31)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_22.sizePolicy().hasHeightForWidth())
        self.label_22.setSizePolicy(sizePolicy)
        self.label_22.setStyleSheet("")
        self.label_22.setText("")
        # self.label_22.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/left_menu.png"))
        self.label_22.setPixmap(QtGui.QPixmap(resource_path("icons/left_menu.png")))
        self.label_22.setScaledContents(False)
        self.label_22.setObjectName("label_22")
        self.verticalLayout_20.addWidget(self.label_22)
        self.horizontalLayout_19.addWidget(self.frame_31)
        self.frame_32 = QtWidgets.QFrame(self.frame_28)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_32.sizePolicy().hasHeightForWidth())
        self.frame_32.setSizePolicy(sizePolicy)
        self.frame_32.setStyleSheet("border-bottom: 0;")
        self.frame_32.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_32.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_32.setObjectName("frame_32")
        self.verticalLayout_21 = QtWidgets.QVBoxLayout(self.frame_32)
        self.verticalLayout_21.setContentsMargins(-1, 0, 0, 0)
        self.verticalLayout_21.setSpacing(0)
        self.verticalLayout_21.setObjectName("verticalLayout_21")
        self.label_23 = QtWidgets.QLabel(self.frame_32)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(10)
        font.setBold(True)
        font.setWeight(75)
        self.label_23.setFont(font)
        self.label_23.setStyleSheet("color: white;\n"
"font-weight: bold;")
        self.label_23.setObjectName("label_23")
        self.verticalLayout_21.addWidget(self.label_23)
        self.label_24 = QtWidgets.QLabel(self.frame_32)
        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        self.label_24.setFont(font)
        self.label_24.setStyleSheet("color: white;")
        self.label_24.setObjectName("label_24")
        self.verticalLayout_21.addWidget(self.label_24)
        self.horizontalLayout_19.addWidget(self.frame_32)
        self.verticalLayout_19.addWidget(self.frame_28)
        self.frame_29 = QtWidgets.QFrame(self.frame_27)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_29.sizePolicy().hasHeightForWidth())
        self.frame_29.setSizePolicy(sizePolicy)
        self.frame_29.setStyleSheet("border-bottom: 1px solid #1F2937;")
        self.frame_29.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_29.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_29.setObjectName("frame_29")
        self.horizontalLayout_20 = QtWidgets.QHBoxLayout(self.frame_29)
        self.horizontalLayout_20.setContentsMargins(0, -1, -1, 0)
        self.horizontalLayout_20.setSpacing(6)
        self.horizontalLayout_20.setObjectName("horizontalLayout_20")
        self.frame_33 = QtWidgets.QFrame(self.frame_29)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_33.sizePolicy().hasHeightForWidth())
        self.frame_33.setSizePolicy(sizePolicy)
        self.frame_33.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.frame_33.setStyleSheet("border-bottom: 2px solid #60A5FA;\n"
"background-color: #1F2937;")
        self.frame_33.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_33.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_33.setObjectName("frame_33")
        self.verticalLayout_22 = QtWidgets.QVBoxLayout(self.frame_33)
        self.verticalLayout_22.setContentsMargins(9, -1, -1, -1)
        self.verticalLayout_22.setObjectName("verticalLayout_22")
        self.label_26 = QtWidgets.QLabel(self.frame_33)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_26.sizePolicy().hasHeightForWidth())
        self.label_26.setSizePolicy(sizePolicy)
        self.label_26.setStyleSheet("border: 0;")
        self.label_26.setText("")
        # self.label_26.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/calculate_selected.png"))
        self.label_26.setPixmap(QtGui.QPixmap(resource_path("icons/calculate_selected.png")))
        self.label_26.setAlignment(QtCore.Qt.AlignCenter)
        self.label_26.setObjectName("label_26")
        self.verticalLayout_22.addWidget(self.label_26)
        self.label_25 = QtWidgets.QLabel(self.frame_33)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_25.sizePolicy().hasHeightForWidth())
        self.label_25.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setPointSize(8)
        font.setBold(True)
        font.setWeight(75)
        self.label_25.setFont(font)
        self.label_25.setStyleSheet("color: #9DA5B0;\n"
"color: #60A5FA;\n"
"border: 0;")
        self.label_25.setAlignment(QtCore.Qt.AlignCenter)
        self.label_25.setObjectName("label_25")
        self.verticalLayout_22.addWidget(self.label_25)
        self.horizontalLayout_20.addWidget(self.frame_33)
        self.frame_34 = QtWidgets.QFrame(self.frame_29)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_34.sizePolicy().hasHeightForWidth())
        self.frame_34.setSizePolicy(sizePolicy)
        self.frame_34.setStyleSheet("border-bottom: 0;")
        self.frame_34.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_34.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_34.setObjectName("frame_34")
        self.verticalLayout_23 = QtWidgets.QVBoxLayout(self.frame_34)
        self.verticalLayout_23.setObjectName("verticalLayout_23")
        self.label_28 = QtWidgets.QLabel(self.frame_34)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_28.sizePolicy().hasHeightForWidth())
        self.label_28.setSizePolicy(sizePolicy)
        self.label_28.setText("")
        # self.label_28.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/map.png"))
        self.label_28.setPixmap(QtGui.QPixmap(resource_path("icons/map.png")))
        self.label_28.setAlignment(QtCore.Qt.AlignCenter)
        self.label_28.setObjectName("label_28")
        self.verticalLayout_23.addWidget(self.label_28)
        self.label_27 = QtWidgets.QLabel(self.frame_34)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_27.sizePolicy().hasHeightForWidth())
        self.label_27.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.label_27.setFont(font)
        self.label_27.setStyleSheet("color: #9DA5B0;")
        self.label_27.setAlignment(QtCore.Qt.AlignCenter)
        self.label_27.setObjectName("label_27")
        self.verticalLayout_23.addWidget(self.label_27)
        self.horizontalLayout_20.addWidget(self.frame_34)
        self.frame_35 = QtWidgets.QFrame(self.frame_29)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_35.sizePolicy().hasHeightForWidth())
        self.frame_35.setSizePolicy(sizePolicy)
        self.frame_35.setStyleSheet("border-bottom: 0;")
        self.frame_35.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_35.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_35.setObjectName("frame_35")
        self.verticalLayout_24 = QtWidgets.QVBoxLayout(self.frame_35)
        self.verticalLayout_24.setObjectName("verticalLayout_24")
        self.label_30 = QtWidgets.QLabel(self.frame_35)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_30.sizePolicy().hasHeightForWidth())
        self.label_30.setSizePolicy(sizePolicy)
        self.label_30.setText("")
        # self.label_30.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/note.png"))
        self.label_30.setPixmap(QtGui.QPixmap(resource_path("icons/note.png")))
        self.label_30.setAlignment(QtCore.Qt.AlignCenter)
        self.label_30.setObjectName("label_30")
        self.verticalLayout_24.addWidget(self.label_30)
        self.label_29 = QtWidgets.QLabel(self.frame_35)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_29.sizePolicy().hasHeightForWidth())
        self.label_29.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.label_29.setFont(font)
        self.label_29.setStyleSheet("color: #9DA5B0;")
        self.label_29.setAlignment(QtCore.Qt.AlignCenter)
        self.label_29.setObjectName("label_29")
        self.verticalLayout_24.addWidget(self.label_29)
        self.horizontalLayout_20.addWidget(self.frame_35)
        self.verticalLayout_19.addWidget(self.frame_29)
        self.frame_30 = QtWidgets.QFrame(self.frame_27)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_30.sizePolicy().hasHeightForWidth())
        self.frame_30.setSizePolicy(sizePolicy)
        self.frame_30.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_30.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_30.setObjectName("frame_30")
        self.verticalLayout_28 = QtWidgets.QVBoxLayout(self.frame_30)
        self.verticalLayout_28.setContentsMargins(0, 6, 0, 0)
        self.verticalLayout_28.setSpacing(0)
        self.verticalLayout_28.setObjectName("verticalLayout_28")
        self.frame_41 = QtWidgets.QFrame(self.frame_30)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_41.sizePolicy().hasHeightForWidth())
        self.frame_41.setSizePolicy(sizePolicy)
        self.frame_41.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_41.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_41.setObjectName("frame_41")
        self.verticalLayout_33 = QtWidgets.QVBoxLayout(self.frame_41)
        self.verticalLayout_33.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_33.setSpacing(16)
        self.verticalLayout_33.setObjectName("verticalLayout_33")

        self.widget = QtWidgets.QWidget(self.frame_41)
        self.widget.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.widget.setObjectName("widget")
        self.horizontalLayout_23 = QtWidgets.QHBoxLayout(self.widget)
        self.horizontalLayout_23.setObjectName("horizontalLayout_23")
        self.frame_42 = QtWidgets.QFrame(self.widget)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_42.sizePolicy().hasHeightForWidth())
        self.frame_42.setSizePolicy(sizePolicy)
        self.frame_42.setStyleSheet("border: 0;")
        self.frame_42.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_42.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_42.setObjectName("frame_42")
        self.verticalLayout_29 = QtWidgets.QVBoxLayout(self.frame_42)
        self.verticalLayout_29.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_29.setSpacing(10)
        self.verticalLayout_29.setObjectName("verticalLayout_29")


        # self.warning_label = QtWidgets.QLabel(self.frame_42)
        # sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        # self.warning_label.setSizePolicy(sizePolicy)
        # font = QtGui.QFont()
        # font.setFamily("Segoe UI Variable Display Semib")
        # font.setBold(True)
        # font.setWeight(75)
        # self.warning_label.setFont(font)
        # self.warning_label.setStyleSheet("color: red; margin: 0; padding: 0;")
        # self.warning_label.setObjectName("warning_label")
        # self.verticalLayout_29.addWidget(self.warning_label)


        self.label_36 = QtWidgets.QLabel(self.frame_42)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_36.sizePolicy().hasHeightForWidth())
        self.label_36.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_36.setFont(font)
        self.label_36.setStyleSheet("color: white;")
        self.label_36.setObjectName("label_36")
        self.verticalLayout_29.addWidget(self.label_36)
        self.label_37 = QtWidgets.QLabel(self.frame_42)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_37.sizePolicy().hasHeightForWidth())
        self.label_37.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_37.setFont(font)
        self.label_37.setStyleSheet("color: white;")
        self.label_37.setObjectName("label_37")
        self.verticalLayout_29.addWidget(self.label_37)
        self.label_38 = QtWidgets.QLabel(self.frame_42)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_38.sizePolicy().hasHeightForWidth())
        self.label_38.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_38.setFont(font)
        self.label_38.setStyleSheet("color: white;")
        self.label_38.setObjectName("label_38")
        self.verticalLayout_29.addWidget(self.label_38)
        self.horizontalLayout_23.addWidget(self.frame_42)

        self.label_34 = QtWidgets.QLabel(self.frame_42)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_34.setFont(font)
        self.label_34.setStyleSheet("color: white;")
        self.label_34.setObjectName("label_34")
        self.verticalLayout_29.addWidget(self.label_34)

        self.label_341 = QtWidgets.QLabel(self.frame_42)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_341.setFont(font)
        self.label_341.setStyleSheet("color: white;")
        self.label_341.setObjectName("label_341")
        self.verticalLayout_29.addWidget(self.label_341)

        self.horizontalLayout_23.addWidget(self.frame_42)

        self.frame_43 = QtWidgets.QFrame(self.widget)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_43.sizePolicy().hasHeightForWidth())
        self.frame_43.setSizePolicy(sizePolicy)
        self.frame_43.setStyleSheet("border: 0;")
        self.frame_43.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_43.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_43.setObjectName("frame_43")

        self.verticalLayout_30 = QtWidgets.QVBoxLayout(self.frame_43)
        self.verticalLayout_30.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_30.setSpacing(10)
        self.verticalLayout_30.setObjectName("verticalLayout_30")

        self.manual_cnt_btn = QtWidgets.QCheckBox(self.frame_43)
        self.manual_cnt_btn.setObjectName("manual_cnt_btn")
        # self.verticalLayout_30.addWidget(QtWidgets.QLabel(self.frame_42)) # with select search area first
        self.verticalLayout_30.addWidget(self.manual_cnt_btn)

        self.manual_cnt_this_sheet_btn = QtWidgets.QCheckBox(self.frame_43)
        self.manual_cnt_this_sheet_btn.setObjectName("manual_cnt_this_sheet_btn")
        self.verticalLayout_30.addWidget(self.manual_cnt_this_sheet_btn)

        self.manual_cnt_ent_draw_btn = QtWidgets.QCheckBox(self.frame_43)
        self.manual_cnt_ent_draw_btn.setObjectName("manual_cnt_ent_draw_btn")
        self.verticalLayout_30.addWidget(self.manual_cnt_ent_draw_btn)

        self.manl_cnt_select_sheet_btn = QtWidgets.QCheckBox(self.frame_43)
        self.manl_cnt_select_sheet_btn.setObjectName("manl_cnt_select_sheet_btn")
        self.verticalLayout_30.addWidget(self.manl_cnt_select_sheet_btn)
        self.horizontalLayout_23.addWidget(self.frame_43)
        self.verticalLayout_33.addWidget(self.widget)

        self.manl_cnt_selection_btn = QtWidgets.QCheckBox(self.frame_43)
        self.manl_cnt_selection_btn.setObjectName("manl_cnt_selection_btn")
        self.verticalLayout_30.addWidget(self.manl_cnt_selection_btn)
        self.horizontalLayout_23.addWidget(self.frame_43)
        self.verticalLayout_33.addWidget(self.widget)

        # self.manl_cnt_selection_btn.clicked.connect(lambda: print('Selection Area'))

        self.drop_area_box = QtWidgets.QComboBox(self.frame_41)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.drop_area_box.sizePolicy().hasHeightForWidth())
        self.drop_area_box.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.drop_area_box.setFont(font)
        self.drop_area_box.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.drop_area_box.setStyleSheet("QComboBox::down-arrow {\n"
                                         "    image: none;\n"
                                         "}\n"
                                         "\n"
                                         "QComboBox::drop-down {\n"
                                         "    width: 0px;  /* removes space for the arrow */\n"
                                         "    border: none;\n"
                                         "    background-color: #1F2937;\n"
                                         "    color: white;\n"
                                         "}\n"
                                         "\n"
                                         "QComboBox {\n"
                                         "    padding: 7px;\n"
                                         "    padding-right: 5px; /* tighten space after removing arrow */\n"
                                         "    padding-left: 9px;\n"
                                         "    border: 2px solid #374151;\n"
                                         "    border-radius: 10px;  /* optional for rounded corners */\n"
                                         "    background-color: #1F2937;\n"
                                         "    color: white;\n"
                                         "    qproperty-alignment: \'AlignCenter\';\n"
                                         "};\n"
                                         "\n"
                                         "QComboBox QAbstractItemView {\n"
                                         "    text-align: center;  /* centers items in the dropdown */\n"
                                         "    background-color: #1F2937;\n"
                                         "    color: white;\n"
                                         "    selection-color: white;\n"
                                         "}")
        self.drop_area_box.setObjectName("drop_area_box")
        self.drop_area_box.addItem("")
        self.drop_area_box.addItem("")
        self.drop_area_box.addItem("")
        self.drop_area_box.addItem("")
        self.verticalLayout_33.addWidget(self.drop_area_box)

        self.drop_down_box = QtWidgets.QComboBox(self.frame_41)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.drop_down_box.sizePolicy().hasHeightForWidth())
        self.drop_down_box.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Semibold")
        font.setBold(True)
        font.setWeight(75)
        self.drop_down_box.setFont(font)
        self.drop_down_box.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.drop_down_box.setStyleSheet("QComboBox::down-arrow {\n"
"    image: none;\n"
"}\n"
"\n"
"QComboBox::drop-down {\n"
"    width: 0px;  /* removes space for the arrow */\n"
"    border: none;\n"
"    background-color: #1F2937;\n"
"    color: white;\n"                                         
"}\n"
"\n"
"QComboBox {\n"
"    padding: 7px;\n"
"    padding-right: 5px; /* tighten space after removing arrow */\n"
"    padding-left: 9px;\n"
"    border: 2px solid #374151;\n"
"    border-radius: 10px;  /* optional for rounded corners */\n"
"    background-color: #1F2937;\n"
"    color: white;\n"
"    qproperty-alignment: \'AlignCenter\';\n"
"};\n"
"\n"
"QComboBox QAbstractItemView {\n"
"    text-align: center;  /* centers items in the dropdown */\n"
"    background-color: #1F2937;\n"
"    color: white;\n"
"    selection-color: white;\n"
"}")
        self.drop_down_box.setObjectName("drop_down_box")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.drop_down_box.addItem("")
        self.verticalLayout_33.addWidget(self.drop_down_box)
        self.frame_48 = QtWidgets.QFrame(self.frame_41)
        self.frame_48.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.frame_48.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_48.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_48.setObjectName("frame_48")
        self.horizontalLayout_27 = QtWidgets.QHBoxLayout(self.frame_48)
        self.horizontalLayout_27.setObjectName("horizontalLayout_27")
        self.label_45 = QtWidgets.QLabel(self.frame_48)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_45.sizePolicy().hasHeightForWidth())
        self.label_45.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_45.setFont(font)
        self.label_45.setStyleSheet("border: 0;\n"
"color: white;")
        self.label_45.setObjectName("label_45")
        self.horizontalLayout_27.addWidget(self.label_45)
        self.pre_cret_tag_btn = QtWidgets.QCheckBox(self.frame_48)
        self.pre_cret_tag_btn.setStyleSheet("border: 0;")
        self.pre_cret_tag_btn.setObjectName("pre_cret_tag_btn")
        self.horizontalLayout_27.addWidget(self.pre_cret_tag_btn)

        self.pre_cret_tag_btn.toggled.connect(self.on_pre_create_tag_toggled)

        self.verticalLayout_33.addWidget(self.frame_48)
        self.frame_49 = QtWidgets.QFrame(self.frame_41)
        self.frame_49.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.frame_49.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_49.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_49.setObjectName("frame_49")
        self.horizontalLayout_28 = QtWidgets.QHBoxLayout(self.frame_49)
        self.horizontalLayout_28.setObjectName("horizontalLayout_28")
        self.label_46 = QtWidgets.QLabel(self.frame_49)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_46.sizePolicy().hasHeightForWidth())
        self.label_46.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_46.setFont(font)
        self.label_46.setStyleSheet("border: 0;\n"
"color: white;")
        self.label_46.setObjectName("label_46")
        self.horizontalLayout_28.addWidget(self.label_46)
        self.auto_cret_tag_btn = QtWidgets.QCheckBox(self.frame_49)
        self.auto_cret_tag_btn.setStyleSheet("border: 0;")
        self.auto_cret_tag_btn.setObjectName("auto_cret_tag_btn")
        self.horizontalLayout_28.addWidget(self.auto_cret_tag_btn)
        self.verticalLayout_33.addWidget(self.frame_49)
        self.frame_46 = QtWidgets.QFrame(self.frame_41)
        self.frame_46.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.frame_46.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_46.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_46.setObjectName("frame_46")
        self.horizontalLayout_25 = QtWidgets.QHBoxLayout(self.frame_46)
        self.horizontalLayout_25.setObjectName("horizontalLayout_25")
        self.label_43 = QtWidgets.QLabel(self.frame_46)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_43.sizePolicy().hasHeightForWidth())
        self.label_43.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_43.setFont(font)
        self.label_43.setStyleSheet("border: 0;\n"
"color: white;")
        self.label_43.setObjectName("label_43")
        self.horizontalLayout_25.addWidget(self.label_43)
        self.background_btn = QtWidgets.QCheckBox(self.frame_46)
        self.background_btn.setStyleSheet("border: 0;")
        self.background_btn.setObjectName("background_btn")
        self.background_btn.toggled.connect(
            lambda checked: self.remove_bg_btn_toggled(
                checked,
                image_path=utils.Path.original,
                output_path=utils.Path.background
            )
        )

        self.horizontalLayout_25.addWidget(self.background_btn)
        self.verticalLayout_33.addWidget(self.frame_46)

        self.frame_36 = QtWidgets.QFrame(self.frame_41)
        self.frame_36.setStyleSheet("background-color: #1F2937;\n"
                                    "border: 2px solid #374151;\n"
                                    "border-radius: 10px;")
        self.frame_36.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_36.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_36.setObjectName("frame_36")

        # Use a Vertical Layout for the main frame to stack the two rows
        self.verticalLayout_merged = QtWidgets.QVBoxLayout(self.frame_36)
        self.verticalLayout_merged.setContentsMargins(0, 5, 0, 5)  # Adjust padding inside the box
        self.verticalLayout_merged.setSpacing(0)
        self.verticalLayout_merged.setObjectName("verticalLayout_merged")

        # ROW 1: Add Missed Counts
        self.row_missed_widget = QtWidgets.QWidget(self.frame_36)
        self.row_missed_widget.setStyleSheet("border: none;")
        self.horizontalLayout_21 = QtWidgets.QHBoxLayout(self.row_missed_widget)
        self.horizontalLayout_21.setContentsMargins(9, 2, 9, 2)
        self.horizontalLayout_21.setObjectName("horizontalLayout_21")

        # self.label_31 = QtWidgets.QLabel(self.row_missed_widget)
        # sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        # sizePolicy.setHorizontalStretch(1)
        # self.label_31.setSizePolicy(sizePolicy)
        # font = QtGui.QFont()
        # font.setFamily("Segoe UI Variable Display Semib")
        # font.setBold(True)
        # font.setWeight(75)
        # self.label_31.setFont(font)
        # self.label_31.setStyleSheet("color: white;")
        # self.label_31.setObjectName("label_31")
        # self.label_31.setText("Add missed counts")
        # self.horizontalLayout_21.addWidget(self.label_31)
        self.missed_cnt_btn = QtWidgets.QCheckBox(self.row_missed_widget)
        self.missed_cnt_btn.setStyleSheet("border: none;")
        self.missed_cnt_btn.setObjectName("missed_cnt_btn")
        # self.horizontalLayout_21.addWidget(self.missed_cnt_btn)
        self.verticalLayout_merged.addWidget(self.row_missed_widget)
        self.row_remove_widget = QtWidgets.QWidget(self.frame_36)
        self.row_remove_widget.setStyleSheet("border: none;")
        self.horizontalLayout_remove = QtWidgets.QHBoxLayout(self.row_remove_widget)
        self.horizontalLayout_remove.setContentsMargins(9, 2, 9, 2)
        self.horizontalLayout_remove.setObjectName("horizontalLayout_remove")
        self.label_remove_cnt = QtWidgets.QLabel(self.row_remove_widget)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        self.label_remove_cnt.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_remove_cnt.setFont(font)
        self.label_remove_cnt.setStyleSheet("color: white;")
        self.label_remove_cnt.setObjectName("label_remove_cnt")
        self.label_remove_cnt.setText("Remove Counts")
        self.horizontalLayout_remove.addWidget(self.label_remove_cnt)
        self.remove_cnt_btn = QtWidgets.QCheckBox(self.row_remove_widget)
        self.remove_cnt_btn.setStyleSheet("border: none;")
        self.remove_cnt_btn.setObjectName("remove_cnt_btn")
        self.horizontalLayout_remove.addWidget(self.remove_cnt_btn)
        self.verticalLayout_merged.addWidget(self.row_remove_widget)
        self.verticalLayout_33.addWidget(self.frame_36)
        self.current_active_tag = None
        self.missed_cnt_btn.toggled.connect(self.check_missed_mode_requirements)
        self.manual_cnt_btn.toggled.connect(self.check_missed_mode_requirements)

        # self.remove_cnt_btn.toggled.connect()

#         self.frame_47 = QtWidgets.QFrame(self.frame_41)
#         self.frame_47.setStyleSheet("background-color: #1F2937;\n"
# "border: 2px solid #374151;\n"
# "border-radius: 10px;")
#         self.frame_47.setFrameShape(QtWidgets.QFrame.StyledPanel)
#         self.frame_47.setFrameShadow(QtWidgets.QFrame.Raised)
#         self.frame_47.setObjectName("frame_47")
#         self.horizontalLayout_26 = QtWidgets.QHBoxLayout(self.frame_47)
#         self.horizontalLayout_26.setObjectName("horizontalLayout_26")
#         self.label_44 = QtWidgets.QLabel(self.frame_47)
#         sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
#         sizePolicy.setHorizontalStretch(1)
#         sizePolicy.setVerticalStretch(0)
#         sizePolicy.setHeightForWidth(self.label_44.sizePolicy().hasHeightForWidth())
#         self.label_44.setSizePolicy(sizePolicy)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_44.setFont(font)
#         self.label_44.setStyleSheet("border: 0;\n"
# "color: white;")
#         self.label_44.setObjectName("label_44")
#         self.horizontalLayout_26.addWidget(self.label_44)
        # self.erase_tag_btn = QtWidgets.QCheckBox(self.frame_47)
        # self.erase_tag_btn.setStyleSheet("border: 0;")
        # self.erase_tag_btn.setObjectName("erase_tag_btn")
        # self.horizontalLayout_26.addWidget(self.erase_tag_btn)
        # self.verticalLayout_33.addWidget(self.frame_47)

        self.widget_2 = QtWidgets.QWidget(self.frame_41)
        self.widget_2.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.widget_2.setObjectName("widget_2")
        self.horizontalLayout_24 = QtWidgets.QHBoxLayout(self.widget_2)
        self.horizontalLayout_24.setContentsMargins(9, -1, -1, -1)
        self.horizontalLayout_24.setSpacing(6)
        self.horizontalLayout_24.setObjectName("horizontalLayout_24")
        self.frame_44 = QtWidgets.QFrame(self.widget_2)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_44.sizePolicy().hasHeightForWidth())
        self.frame_44.setSizePolicy(sizePolicy)
        self.frame_44.setStyleSheet("border: 0;")
        self.frame_44.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_44.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_44.setObjectName("frame_44")
        self.verticalLayout_31 = QtWidgets.QVBoxLayout(self.frame_44)
        self.verticalLayout_31.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_31.setSpacing(10)
        self.verticalLayout_31.setObjectName("verticalLayout_31")
        self.label_39 = QtWidgets.QLabel(self.frame_44)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_39.setFont(font)
        self.label_39.setStyleSheet("color: white;")
        self.label_39.setObjectName("label_39")
        self.verticalLayout_31.addWidget(self.label_39)
        self.label_40 = QtWidgets.QLabel(self.frame_44)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_40.setFont(font)
        self.label_40.setStyleSheet("color: white;")
        self.label_40.setObjectName("label_40")
        self.verticalLayout_31.addWidget(self.label_40)
        self.label_41 = QtWidgets.QLabel(self.frame_44)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_41.setFont(font)
        self.label_41.setStyleSheet("color: white;")
        self.label_41.setObjectName("label_41")
        self.verticalLayout_31.addWidget(self.label_41)
        self.label_42 = QtWidgets.QLabel(self.frame_44)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_42.setFont(font)
        self.label_42.setStyleSheet("color: white;")
        self.label_42.setObjectName("label_42")
        self.verticalLayout_31.addWidget(self.label_42)
        self.horizontalLayout_24.addWidget(self.frame_44)
        self.frame_45 = QtWidgets.QFrame(self.widget_2)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_45.sizePolicy().hasHeightForWidth())
        self.frame_45.setSizePolicy(sizePolicy)
        self.frame_45.setStyleSheet("border: 0;")
        self.frame_45.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_45.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_45.setObjectName("frame_45")
        self.verticalLayout_32 = QtWidgets.QVBoxLayout(self.frame_45)
        self.verticalLayout_32.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_32.setSpacing(10)
        self.verticalLayout_32.setObjectName("verticalLayout_32")
        self.auto_cnt_btn = QtWidgets.QCheckBox(self.frame_45)
        self.auto_cnt_btn.setObjectName("auto_cnt_btn")
        self.verticalLayout_32.addWidget(self.auto_cnt_btn)

        self.auto_cnt_btn.toggled.connect(
            lambda checked: checked
                            and self.save_auto_count_region()
        )

        self.auto_cnt_this_sheet_btn = QtWidgets.QCheckBox(self.frame_45)
        self.auto_cnt_this_sheet_btn.setObjectName("auto_cnt_this_sheet_btn")
        self.verticalLayout_32.addWidget(self.auto_cnt_this_sheet_btn)
        self.auto_cnt_ent_draw_btn = QtWidgets.QCheckBox(self.frame_45)
        self.auto_cnt_ent_draw_btn.setObjectName("auto_cnt_ent_draw_btn")
        self.verticalLayout_32.addWidget(self.auto_cnt_ent_draw_btn)
        self.auto_cnt_select_sheet_btn = QtWidgets.QCheckBox(self.frame_45)
        self.auto_cnt_select_sheet_btn.setObjectName("auto_cnt_select_sheet_btn")
        self.verticalLayout_32.addWidget(self.auto_cnt_select_sheet_btn)
        self.horizontalLayout_24.addWidget(self.frame_45)
        self.verticalLayout_33.addWidget(self.widget_2)
        # self.frame_59 = QtWidgets.QFrame(self.frame_41)
        # sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        # sizePolicy.setHorizontalStretch(0)
        # sizePolicy.setVerticalStretch(0)
        # sizePolicy.setHeightForWidth(self.frame_59.sizePolicy().hasHeightForWidth())
        # self.frame_59.setSizePolicy(sizePolicy)
        # self.frame_59.setMinimumSize(QtCore.QSize(0, 0))
        # self.frame_59.setFrameShape(QtWidgets.QFrame.StyledPanel)
        # self.frame_59.setFrameShadow(QtWidgets.QFrame.Raised)
        # self.frame_59.setObjectName("frame_59")
        # self.horizontalLayout_42 = QtWidgets.QHBoxLayout(self.frame_59)
        # self.horizontalLayout_42.setContentsMargins(-1, 0, -1, 0)
        # self.horizontalLayout_42.setObjectName("horizontalLayout_42")
        # self.auto_thresh = QtWidgets.QSlider(self.frame_59)
        # self.auto_thresh.setMinimum(1)
        # self.auto_thresh.setMaximum(100)
        # self.auto_thresh.setSingleStep(10)
        # self.auto_thresh.setProperty("value", 1)
        # self.auto_thresh.setOrientation(QtCore.Qt.Horizontal)
        # self.auto_thresh.setObjectName("auto_thresh")
        # self.auto_thresh.valueChanged.connect(self.on_auto_value_changed)
        # self.horizontalLayout_42.addWidget(self.auto_thresh)
        # self.label_47 = QtWidgets.QLabel(self.frame_59)
        # font = QtGui.QFont()
        # font.setFamily("Segoe UI Variable Display Semib")
        # font.setBold(True)
        # font.setWeight(75)
        # self.label_47.setFont(font)
        # self.label_47.setStyleSheet("color: white;")
        # self.label_47.setObjectName("label_47")
        # self.horizontalLayout_42.addWidget(self.label_47)
        # self.verticalLayout_33.addWidget(self.frame_59)
        self.verticalLayout_28.addWidget(self.frame_41, 0, QtCore.Qt.AlignHCenter)
        self.verticalLayout_19.addWidget(self.frame_30, 0, QtCore.Qt.AlignHCenter|QtCore.Qt.AlignTop)
        self.horizontalLayout_18.addWidget(self.frame_27)
        self.frame_26 = QtWidgets.QFrame(self.page_6)
        self.frame_26.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.frame_26.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_26.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_26.setObjectName("frame_26")
        self.verticalLayout_34 = QtWidgets.QVBoxLayout(self.frame_26)
        self.verticalLayout_34.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_34.setSpacing(0)
        self.verticalLayout_34.setObjectName("verticalLayout_34")
        self.frame_51 = QtWidgets.QFrame(self.frame_26)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_51.sizePolicy().hasHeightForWidth())
        self.frame_51.setSizePolicy(sizePolicy)
        self.frame_51.setStyleSheet("background-color: #111828;")
        self.frame_51.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_51.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_51.setObjectName("frame_51")
        self.horizontalLayout_29 = QtWidgets.QHBoxLayout(self.frame_51)
        self.horizontalLayout_29.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_29.setSpacing(0)
        self.horizontalLayout_29.setObjectName("horizontalLayout_29")
        self.frame_52 = QtWidgets.QFrame(self.frame_51)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_52.sizePolicy().hasHeightForWidth())
        self.frame_52.setSizePolicy(sizePolicy)
        self.frame_52.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_52.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_52.setObjectName("frame_52")
        self.horizontalLayout_30 = QtWidgets.QHBoxLayout(self.frame_52)
        self.horizontalLayout_30.setContentsMargins(0, 0, -1, 0)
        self.horizontalLayout_30.setSpacing(4)
        self.horizontalLayout_30.setObjectName("horizontalLayout_30")
        self.frame_54 = QtWidgets.QFrame(self.frame_52)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_54.sizePolicy().hasHeightForWidth())
        self.frame_54.setSizePolicy(sizePolicy)
        self.frame_54.setStyleSheet("")
        self.frame_54.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_54.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_54.setObjectName("frame_54")
        self.verticalLayout_35 = QtWidgets.QVBoxLayout(self.frame_54)
        self.verticalLayout_35.setObjectName("verticalLayout_35")
        self.label_48 = QtWidgets.QLabel(self.frame_54)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.label_48.sizePolicy().hasHeightForWidth())
        self.label_48.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setPointSize(10)
        font.setBold(True)
        font.setWeight(75)
        self.label_48.setFont(font)
        self.label_48.setStyleSheet("color: white;")
        self.label_48.setObjectName("label_48")
        self.verticalLayout_35.addWidget(self.label_48)
        self.label_49 = QtWidgets.QLabel(self.frame_54)
        self.label_49.setStyleSheet("color: white;")
        self.label_49.setObjectName("label_49")
        self.verticalLayout_35.addWidget(self.label_49)
        self.horizontalLayout_30.addWidget(self.frame_54)
        self.frame_55 = QtWidgets.QFrame(self.frame_52)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_55.sizePolicy().hasHeightForWidth())
        self.frame_55.setSizePolicy(sizePolicy)
        self.frame_55.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_55.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_55.setObjectName("frame_55")
        self.verticalLayout_36 = QtWidgets.QVBoxLayout(self.frame_55)
        self.verticalLayout_36.setObjectName("verticalLayout_36")
        self.frame_56 = QtWidgets.QFrame(self.frame_55)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_56.sizePolicy().hasHeightForWidth())
        self.frame_56.setSizePolicy(sizePolicy)
        self.frame_56.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 10px;")
        self.frame_56.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_56.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_56.setObjectName("frame_56")
        self.horizontalLayout_31 = QtWidgets.QHBoxLayout(self.frame_56)
        self.horizontalLayout_31.setObjectName("horizontalLayout_31")
        self.label_50 = QtWidgets.QLabel(self.frame_56)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_50.setFont(font)
        self.label_50.setStyleSheet("border: 0;\n"
"color: white;")
        self.label_50.setObjectName("label_50")
        self.horizontalLayout_31.addWidget(self.label_50)
        self.label_51 = QtWidgets.QLabel(self.frame_56)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_51.setFont(font)
        self.label_51.setStyleSheet("border: 0;\n"
"color: green;")
        self.label_51.setObjectName("label_51")
        self.horizontalLayout_31.addWidget(self.label_51)
        self.verticalLayout_36.addWidget(self.frame_56)
        self.horizontalLayout_30.addWidget(self.frame_55)
        self.horizontalLayout_29.addWidget(self.frame_52)
        self.frame_53 = QtWidgets.QFrame(self.frame_51)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_53.sizePolicy().hasHeightForWidth())
        self.frame_53.setSizePolicy(sizePolicy)
        self.frame_53.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_53.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_53.setObjectName("frame_53")
        self.horizontalLayout_32 = QtWidgets.QHBoxLayout(self.frame_53)
        self.horizontalLayout_32.setContentsMargins(0, 0, 9, 0)
        self.horizontalLayout_32.setSpacing(15)
        self.horizontalLayout_32.setObjectName("horizontalLayout_32")
        self.open_proj_btn = QtWidgets.QPushButton(self.frame_53)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.open_proj_btn.setFont(font)
        self.open_proj_btn.setStyleSheet("color: white;\n"
"background-color: none;\n"
"border: 0;")
        icon8 = QtGui.QIcon()
        # icon8.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/folder_open.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon8.addPixmap(QtGui.QPixmap(resource_path("icons/folder_open.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.open_proj_btn.setIcon(icon8)
        self.open_proj_btn.setObjectName("open_proj_btn")
        self.open_proj_btn.clicked.connect(self.open_proj_pdf)
        self.horizontalLayout_32.addWidget(self.open_proj_btn)
        self.save_btn = QtWidgets.QPushButton(self.frame_53)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.save_btn.setFont(font)
        self.save_btn.setStyleSheet("color: white;\n"
"background-color: none;\n"
"border: 0;")
        icon9 = QtGui.QIcon()
        # icon9.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/save.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon9.addPixmap(QtGui.QPixmap(resource_path("icons/save.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.save_btn.setIcon(icon9)
        self.save_btn.setObjectName("save_btn")
        self.horizontalLayout_32.addWidget(self.save_btn)
        self.print_btn = QtWidgets.QPushButton(self.frame_53)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.print_btn.setFont(font)
        self.print_btn.setStyleSheet("color: white;\n"
"background-color: none;\n"
"border: 0;")
        icon10 = QtGui.QIcon()
        # icon10.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/print.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon10.addPixmap(QtGui.QPixmap(resource_path("icons/print.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.print_btn.setIcon(icon10)
        self.print_btn.setObjectName("print_btn")
        self.horizontalLayout_32.addWidget(self.print_btn)
        self.export_btn = QtWidgets.QPushButton(self.frame_53)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.export_btn.setFont(font)
        self.export_btn.setStyleSheet("color: white;\n"
"background-color: #202224;\n"
"border: 0;\n"
"padding: 6px;\n"
"border-radius: 7px;")
        icon11 = QtGui.QIcon()
        # icon11.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/export.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon11.addPixmap(QtGui.QPixmap(resource_path("icons/export.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.export_btn.setIcon(icon11)
        self.export_btn.setObjectName("export_btn")
        self.horizontalLayout_32.addWidget(self.export_btn)
        self.horizontalLayout_29.addWidget(self.frame_53)
        self.verticalLayout_34.addWidget(self.frame_51)
        self.frame_50 = QtWidgets.QFrame(self.frame_26)
        self.frame_50.setStyleSheet("background-color: black;")
        self.frame_50.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_50.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_50.setObjectName("frame_50")
        self.horizontalLayout_33 = QtWidgets.QHBoxLayout(self.frame_50)
        self.horizontalLayout_33.setContentsMargins(9, -1, -1, -1)
        self.horizontalLayout_33.setObjectName("horizontalLayout_33")
        self.frame_57 = QtWidgets.QFrame(self.frame_50)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame_57.sizePolicy().hasHeightForWidth())
        self.frame_57.setSizePolicy(sizePolicy)
        self.frame_57.setMinimumSize(QtCore.QSize(220, 0))
        self.frame_57.setStyleSheet("background-color: #111828;\n"
"border-radius: 10px;\n"
"padding: 2px;")
        self.frame_57.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_57.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_57.setObjectName("frame_57")
        self.verticalLayout_37 = QtWidgets.QVBoxLayout(self.frame_57)
        self.verticalLayout_37.setContentsMargins(4, 9, 4, -1)
        self.verticalLayout_37.setSpacing(6)
        self.verticalLayout_37.setObjectName("verticalLayout_37")
        self.group_name = QtWidgets.QLabel(self.frame_57)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.group_name.setFont(font)
        self.group_name.setStyleSheet("background-color: #1F2937;\n"
"border: 2px solid #374151;\n"
"border-radius: 7px;\n"
"color: white;\n"
"padding: 5px;")
        self.group_name.setAlignment(QtCore.Qt.AlignCenter)
        self.group_name.setObjectName("group_name")
        self.verticalLayout_37.addWidget(self.group_name)
        self.collapse_expand_btn = QtWidgets.QPushButton(self.frame_57)
        self.collapse_expand_btn.setStyleSheet("background-color: #1F2937;\n"
                                               "border: 2px solid #374151;\n"
                                               "border-radius: 7px;\n"
                                               "color: white;\n"
                                               "padding: 5px;")
        icon12 = QtGui.QIcon()
        # icon12.addPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/icons/expand.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        icon12.addPixmap(QtGui.QPixmap(resource_path("icons/expand.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        self.collapse_expand_btn.setIcon(icon12)
        self.collapse_expand_btn.clicked.connect(self.toggle_collapse_expand)
        self.collapse_expand_btn.setObjectName("collapse_expand_btn")
        self.verticalLayout_37.addWidget(self.collapse_expand_btn)
        self.scrollArea_3 = QtWidgets.QScrollArea(self.frame_57)
        self.scrollArea_3.setStyleSheet("border-radius: 0;")
        self.scrollArea_3.setWidgetResizable(True)
        self.scrollArea_3.setObjectName("scrollArea_3")
        self.scrollAreaWidgetContents_3 = QtWidgets.QWidget()
        self.scrollAreaWidgetContents_3.setGeometry(QtCore.QRect(0, 0, 204, 622))
        self.scrollAreaWidgetContents_3.setContentsMargins(0, 0, 0, 0)
        self.scrollAreaWidgetContents_3.setObjectName("scrollAreaWidgetContents_3")
        self.verticalLayout_38 = QtWidgets.QVBoxLayout(self.scrollAreaWidgetContents_3)
        self.verticalLayout_38.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_38.setObjectName("verticalLayout_38")
        spacerItem5 = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_38.addItem(spacerItem5)
        self.scrollArea_3.setWidget(self.scrollAreaWidgetContents_3)
        self.verticalLayout_37.addWidget(self.scrollArea_3)
        self.horizontalLayout_33.addWidget(self.frame_57)
        self.main_img_win = QtWidgets.QFrame(self.frame_50)
        self.main_img_win.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.main_img_win.setFrameShadow(QtWidgets.QFrame.Raised)
        self.main_img_win.setObjectName("main_img_win")
        self.verticalLayout_47 = QtWidgets.QVBoxLayout(self.main_img_win)
        self.verticalLayout_47.setContentsMargins(4, 0, 4, 4)
        self.verticalLayout_47.setObjectName("verticalLayout_47")
        self.zoom_frame = QtWidgets.QFrame(self.main_img_win)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.zoom_frame.sizePolicy().hasHeightForWidth())
        self.zoom_frame.setSizePolicy(sizePolicy)
        self.zoom_frame.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.zoom_frame.setFrameShadow(QtWidgets.QFrame.Raised)
        self.zoom_frame.setObjectName("zoom_frame")
        self.horizontalLayout_34 = QtWidgets.QHBoxLayout(self.zoom_frame)
        self.horizontalLayout_34.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_34.setObjectName("horizontalLayout_34")
        self.zoom_out_btn_2 = QtWidgets.QPushButton(self.zoom_frame)
        self.zoom_out_btn_2.setStyleSheet("background-color: #27303F;\n"
"border-radius: 5px;\n"
"padding: 4px;")
        self.zoom_out_btn_2.setText("")
        self.zoom_out_btn_2.setIcon(icon6)
        self.zoom_out_btn_2.setObjectName("zoom_out_btn_2")
        self.horizontalLayout_34.addWidget(self.zoom_out_btn_2)
        self.zoom_label = QtWidgets.QLabel(self.zoom_frame)
        self.zoom_label.setStyleSheet("color: gray;")
        self.zoom_label.setObjectName("zoom_label")
        self.horizontalLayout_34.addWidget(self.zoom_label)
        self.zoom_in_btn_2 = QtWidgets.QPushButton(self.zoom_frame)
        self.zoom_in_btn_2.setStyleSheet("background-color: #27303F;\n"
"border-radius: 5px;\n"
"padding: 4px;")
        self.zoom_in_btn_2.setText("")
        self.zoom_in_btn_2.setIcon(icon5)
        self.zoom_in_btn_2.setObjectName("zoom_in_btn_2")
        self.horizontalLayout_34.addWidget(self.zoom_in_btn_2)
        self.verticalLayout_47.addWidget(self.zoom_frame, 0, QtCore.Qt.AlignHCenter)

        # self.main_img = QtWidgets.QLabel(self.main_img_win)
        # self.main_img.setText("")
        # self.main_img.setObjectName("main_img")


        self.main_img = MovableZoomableSelectableImage(
            utils.Path.original,
            None,
            self.manl_cnt_selection_btn, # add new self.manual_cnt_btn for manual selection
            self.manual_cnt_btn,
            self.auto_cnt_btn,
            self.manual_cnt_this_sheet_btn,
            None,
            self.missed_cnt_btn,
            self.remove_cnt_btn
        )
        self.main_img.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.main_img.setObjectName("main_img")

        self.main_img.selectionChanged.connect(self.on_selection_changed)
        self.main_img.missedSymbolAdded.connect(self.handle_missed_symbol_click)
        self.main_img.symbolRemoved.connect(self.decrease_tag_count)
        self.main_img.searchAreaSelected.connect(self.process_crop_selection)
        self.drop_area_box.currentIndexChanged.connect(self.handle_drop_area_change)
        self.main_img.manualTagAdded.connect(self.update_tag_count_from_manual)

        self.verticalLayout_47.addWidget(self.main_img)
        self.horizontalLayout_33.addWidget(self.main_img_win)
        self.verticalLayout_34.addWidget(self.frame_50)
        self.horizontalLayout_18.addWidget(self.frame_26)
        self.stackedWidget.addWidget(self.page_6)
        self.horizontalLayout.addWidget(self.stackedWidget)
        MainWindow.setCentralWidget(self.centralwidget)
        self.retranslateUi(MainWindow)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    def goto_page2(self):
        self.stackedWidget.setCurrentWidget(self.page_2)
    def goto_page3(self):
        data = [
            # self.name_input.text(),
            # self.age_input.text(),
            # self.email_input.text(),
            "Active",
            "Active",
            "Active",
            "Active",
            "Active",
            "Active",  # or any static/default value
            "2025-11-09"
        ]
        self.add_table_row(data)
        self.stackedWidget.setCurrentWidget(self.page_3)

    def goto_page4(self):
        self.stackedWidget.setCurrentWidget(self.page_4)
    def goto_page5(self):
        self.stackedWidget.setCurrentWidget(self.page_5)
    def goto_page6(self):
        self.stackedWidget.setCurrentWidget(self.page_6)

    def upload_pdf(self):
        options = QtWidgets.QFileDialog.Options()
        options |= QtWidgets.QFileDialog.ReadOnly
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            None,
            "Select PDF File",
            "",
            "PDF Files (*.pdf);;All Files (*)",
            options=options
        )
        return file_path

    def update_tag_count_from_manual(self, tag_name):
        """
        Slot connected to self.main_img.manualTagAdded
        """
        layout = self.verticalLayout_38

        # Loop through all widgets in the tag layout
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()

            # Check if it is a Tag Widget
            if widget and isinstance(widget, DraggableTagWidget):
                if widget.tag_name == tag_name:
                    # Logic to increase the count.
                    # Assuming your DraggableTagWidget has a count variable or label:

                    # OPTION A: If you have a method like increment_count():
                    # widget.increment_count()

                    # OPTION B: Manually update the label (Example implementation):
                    current_val = int(widget.count_label.text())  # Adjust '.count_label' to your actual label name
                    new_val = current_val + 1
                    widget.count_label.setText(str(new_val))

                    # print(f"Updated count for {tag_name} to {new_val}")
                    break

    def on_pre_create_tag_toggled(self, checked):
        """
        Creates a new tag when the button is toggled.
        """
        if checked:
            layout = self.verticalLayout_38

            # 1. Calculate a unique name based on existing tags
            existing_count = 0
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item.widget() and isinstance(item.widget(), DraggableTagWidget):
                    existing_count += 1

            new_tag_name = f"Tag {existing_count + 1}"

            # 2. Create the new Tag Widget
            self.add_tag_frame(
                None,
                tag_name=new_tag_name,
                count=0,
                label_text="Count"
            )

            # 3. Connect the selection signal
            # Use set_active_tag (which expects a widget), not set_active_tag_name
            # new_tag_widget.on_selected.connect(self.main_img.set_active_tag_name)
            #
            # # 4. Connect the delete signal
            # new_tag_widget.on_name_changed.connect(self.main_img.rename_tag_in_rectangles)
            # new_tag_widget.on_delete_request.connect(lambda t: self.main_img.delete_rectangles_by_tag(t.tag_name))
            #
            # new_tag_widget.on_delete_request.connect(self.perform_delete_tag)

            # 5. Insert at the TOP of the layout (Index 0)
            # self.verticalLayout_38.insertWidget(0, new_tag_widget)

            # 6. Reset the button
            # self.pre_cret_tag_btn.blockSignals(True)
            # self.pre_cret_tag_btn.setChecked(False)
            # self.pre_cret_tag_btn.blockSignals(False)

            # 7. Automatically select the new tag
            # self.main_img.set_active_tag_name(new_tag_widget)


    def handle_drop_area_change(self):
        selected_text = self.drop_area_box.currentText()

        if selected_text == "New Search Area":
            # Change cursor and enable selection mode on the image
            self.main_img.start_selection_mode()
            print("Please select an area on the image.")

        elif selected_text == "Clear Area":
            # Reset offsets to 0 (search whole image)
            self.main_img.current_search_offset_x = 0
            self.main_img.current_search_offset_y = 0
            utils.Path.search_area = ''
            print("Search area cleared (Whole image selected).")


    def process_crop_selection(self, x, y, w, h):
        """
        Receives the coordinates immediately after user finishes drawing the box.
        """
        print(f"Selected Area: x={x}, y={y}, w={w}, h={h}")

        # 1. Load the full background image
        # Assuming you have the path stored somewhere
        original_img = cv2.imread(utils.Path.background)

        # 2. Crop the image using numpy slicing [y:y+h, x:x+w]
        cropped_img = original_img[y:y + h, x:x + w]

        # 3. Save the cropped image to the path your auto_count uses
        cv2.imwrite('./output/search_area.png', cropped_img)
        utils.Path.search_area = './output/search_area.png'
        print("Cropped image saved.")

        # Optional: Reset dropdown to "Current Area" so user knows selection is done
        index = self.drop_area_box.findText("Current Area")
        if index >= 0:
            self.drop_area_box.setCurrentIndex(index)

    # def decrease_tag_count(self, rect_tuple, tag_name):
    #     """
    #     Updates the count of the specific tag that was removed.
    #     """
    #     # Find the widget with this tag_name
    #     target_widget = None
    #     layout = self.verticalLayout_38
    #     for i in range(layout.count()):
    #         item = layout.itemAt(i)
    #         if item.widget() and isinstance(item.widget(), DraggableTagWidget):
    #             if item.widget().tag_name == tag_name:
    #                 target_widget = item.widget()
    #                 break
    #
    #     # Update the count
    #     if target_widget:
    #         current_count = target_widget.count
    #         if current_count > 0:
    #             new_count = current_count - 1
    #             target_widget.update_count(new_count)
    #             print(f"Decreased count for {tag_name} to {new_count}")

    def decrease_tag_count(self, rect_tuple, tag_name):
        """
        Updates the count of the specific tag that was removed.
        Includes debugging to find why the widget is missed.
        """
        # Clean the search string (remove potential whitespace)
        search_tag = str(tag_name).strip()
        print(f"DEBUG: Search started for tag: '{search_tag}'")

        target_widget = None
        layout = self.verticalLayout_38

        if not layout:
            print("ERROR: verticalLayout_38 not found.")
            return

        # Loop through layout items
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()

            # 1. Check if it's a widget (not a spacer or nested layout)
            if widget is None:
                # If your widgets are inside nested layouts (like QHBoxLayout),
                # item.widget() returns None. You might need recursion here.
                # print(f"  Index {i}: Not a top-level widget (Spacer or Layout)")
                continue

            # 2. Check if it's the correct Class
            if isinstance(widget, DraggableTagWidget):
                # Safely get the tag name from the widget
                widget_tag_raw = getattr(widget, 'tag_name', None)
                widget_tag = str(widget_tag_raw).strip() if widget_tag_raw else "None"

                # print(f"  Index {i}: Found TagWidget with name '{widget_tag}'")

                if widget_tag == search_tag:
                    target_widget = widget
                    break
            else:
                # Useful to see if we are iterating over what we think we are
                pass
                # print(f"  Index {i}: Found different widget type: {type(widget).__name__}")

        # Update the count
        if target_widget:
            current_count = int(target_widget.count_label.text())  # Or target_widget.count if you use a variable
            if current_count > 0:
                new_count = current_count - 1
                # Check your widget method name. Is it update_count or manual set text?
                if hasattr(target_widget, 'update_count'):
                    target_widget.update_count(new_count)
                else:
                    target_widget.count_label.setText(str(new_count))
                    # Ensure you update internal variable if exists
                    if hasattr(target_widget, 'count'):
                        target_widget.count = new_count

                print(f"SUCCESS: Decreased count for '{search_tag}' to {new_count}")
        else:
            print(f"FAILED: Could not find widget for tag '{search_tag}' in layout.")

    # def check_missed_mode_requirements(self, checked):
    #     """
    #     Connected to: self.missed_cnt_btn.toggled
    #     """
    #     if checked:
    #         layout = self.verticalLayout_38
    #
    #         # --- FIX: Collect only valid Tag widgets (Ignore Spacers) ---
    #         valid_tags = []
    #         for i in range(layout.count()):
    #             item = layout.itemAt(i)
    #             # item.widget() is None for Spacers
    #             if item.widget() and isinstance(item.widget(), DraggableTagWidget):
    #                 valid_tags.append(item.widget())
    #
    #         # 1. Check if we actually found any tags
    #         if not valid_tags:
    #             print('Please Create a Tag First')
    #             # QtWidgets.QMessageBox.warning(self, "No Tags", "Please create a tag first.")
    #             self.missed_cnt_btn.setChecked(False)
    #             return
    #
    #         # 2. Select the last valid tag if none is currently active
    #         if not self.current_active_tag:
    #             last_tag = valid_tags[-1]
    #             self.set_active_tag(last_tag)
    #
    #     else:
    #         # Button Turned OFF: Deselect everything
    #         self.deselect_all_tags()

    def check_missed_mode_requirements(self, checked):
        """
        Connected to:
        - self.missed_cnt_btn.toggled
        - self.manual_cnt_btn.toggled
        """
        if checked:
            layout = self.verticalLayout_38

            # --- FIX: Collect only valid Tag widgets (Ignore Spacers) ---
            valid_tags = []
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item.widget() and isinstance(item.widget(), DraggableTagWidget):
                    valid_tags.append(item.widget())

            # 1. Check if we actually found any tags
            if not valid_tags:
                print('Please Create a Tag First')

                # Without sender(), we simply ensure all tagging buttons are turned off
                # This safely handles whichever button was just clicked
                self.missed_cnt_btn.setChecked(False)
                if self.manual_cnt_btn:
                    self.manual_cnt_btn.setChecked(False)

                # If you want to include the circle button too:
                if hasattr(self, 'manual_add') and self.manual_add:
                    self.manual_add.setChecked(False)

                return

            # 2. Select the last valid tag if none is currently active
            if not self.current_active_tag:
                last_tag = valid_tags[-1]
                self.set_active_tag(last_tag)

        else:
            # Button Turned OFF: Deselect everything ONLY if all tagging modes are off
            missed_on = self.missed_cnt_btn.isChecked()
            manual_on = self.manual_cnt_btn.isChecked() if self.manual_cnt_btn else False
            # Check circle mode if it exists
            circle_on = False
            if hasattr(self, 'manual_add') and self.manual_add:
                circle_on = self.manual_add.isChecked()
            # Only deselect if NO mode is active
            if not missed_on and not manual_on and not circle_on:
                self.deselect_all_tags()

    # def set_active_tag(self, tag_widget):
    #     """
    #     Connected to: tag_widget.on_selected
    #     """
    #     # CONSTRAINT 1: Do not select if the button is OFF
    #     if not self.missed_cnt_btn.isChecked():
    #         return
    #
    #     self.current_active_tag = tag_widget
    #     self.main_img.active_tag_name = tag_widget.tag_name
    #
    #     # Update UI: Highlight the selected one, dim others
    #     layout = self.verticalLayout_38
    #     for i in range(layout.count()):
    #         item = layout.itemAt(i)
    #         widget = item.widget()
    #         if isinstance(widget, DraggableTagWidget):
    #             # Using object identity to check if it's the specific clicked widget
    #             if widget is tag_widget:
    #                 widget.set_active(True)
    #             else:
    #                 widget.set_active(False)

    def set_active_tag(self, tag_widget):
        """
        Connected to: tag_widget.on_selected
        """
        # CONSTRAINT 1: Check if a relevant mode is active
        # We allow selecting a tag if Missed Count OR Manual Count is checked.
        # (If you have self.manual_add for circles in this class, you should check it here too)

        is_missed_mode = self.missed_cnt_btn.isChecked()
        is_manual_mode = self.manual_cnt_btn.isChecked()

        # Assuming you also want to select tags for the Circle mode you just added:
        is_circle_mode = False
        if hasattr(self, 'manual_add') and self.manual_add:
            is_circle_mode = self.manual_add.isChecked()

        # If NO tagging mode is active, return early
        if not is_missed_mode and not is_manual_mode and not is_circle_mode:
            return

        self.current_active_tag = tag_widget
        self.main_img.active_tag_name = tag_widget.tag_name

        # Update UI: Highlight the selected one, dim others
        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                # Using object identity to check if it's the specific clicked widget
                if widget is tag_widget:
                    widget.set_active(True)
                else:
                    widget.set_active(False)

    def on_selection_changed(self, rect):
        self.main_img.selectionChanged.disconnect()
        try:
            self.show_selection_info(rect)
        finally:
            self.main_img.selectionChanged.connect(self.on_selection_changed)

    def auto_count_toggled(self, checked):
        if checked:
            self.setCursor(QtCore.Qt.CrossCursor)
            self.scale_factor = 1.0
            self.updatePixmap()
        else:
            self.setCursor(QtCore.Qt.ArrowCursor)

    def browse_pdf(self):
        s = self.upload_pdf().split('/')[-1]
        self.doc_name.setText(s)

    def open_proj_pdf(self):
        file_path = self.upload_pdf()
        utils.Path.pdf = file_path
        self.pdf_worker = PDFWorker()
        self.pdf_worker.finished.connect(lambda: self.main_img.update_image(utils.Path.original))
        self.pdf_worker.failed.connect(lambda err: print(f"❌ PDF processing failed: {err}"))
        self.pdf_worker.start()

    def add_tag_frame(self, icon_path: str, tag_name: str, count: int, label_text: str, rect_w=50, rect_h=50):
        tag_widget = DraggableTagWidget(icon_path, tag_name, count, label_text, rect_size=(rect_w, rect_h))

        # Connect the new selection signal
        tag_widget.on_selected.connect(self.set_active_tag)

        # [Keep existing connections]
        tag_widget.on_merge_request.connect(self.perform_merge_tags)
        tag_widget.on_delete_request.connect(self.perform_delete_tag)
        tag_widget.on_name_changed.connect(self.main_img.rename_tag_in_rectangles)

        self.verticalLayout_38.insertWidget(self.verticalLayout_38.count() - 1, tag_widget)

        # Auto-select the newly created tag
        # self.set_active_tag(tag_widget)

    def deselect_all_tags(self):
        self.current_active_tag = None
        self.main_img.active_tag_name = None
        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                widget.set_active(False)


    def handle_missed_symbol_click(self, rect_data):
        # 1. Safety Checks
        if not self.missed_cnt_btn.isChecked() or not self.current_active_tag:
            return

        x, y, w, h = rect_data

        if w < 5 and h < 5:
            return

        # 4. Save and Update
        new_rect = (x, y, w, h, self.main_img.active_tag_name)
        self.main_img.rectangles.append(new_rect)

        self.main_img.save_rectangles()
        self.main_img.load_rectangles()
        self.main_img.update_display_from_memory()

        self.current_active_tag.update_count(self.current_active_tag.count + 1)
        print(f"Success! Added symbol at {new_rect}")

    def perform_delete_tag(self, widget_to_delete):
        # ... (Same as before) ...
        json_path = "rectangles.json"
        if os.path.exists(json_path):
            try:
                # A. Load existing data
                with open(json_path, 'r') as f:
                    data = json.load(f)

                # B. Filter data
                # Keep only items where the 'tag' does NOT match the deleted widget's name
                original_count = len(data)
                new_data = [item for item in data if item.get("tag") != widget_to_delete.tag_name]

                # C. Save back if changes occurred
                if len(new_data) < original_count:
                    with open(json_path, 'w') as f:
                        json.dump(new_data, f, indent=4)
                    print(
                        f"Updated rectangles.json: Removed {original_count - len(new_data)} items for {widget_to_delete.tag_name}")

            except Exception as e:
                print(f"Error updating JSON during delete: {e}")

        self.verticalLayout_38.removeWidget(widget_to_delete)
        widget_to_delete.close()
        widget_to_delete.deleteLater()

        self.main_img.load_rectangles()
        self.main_img.update_display_from_memory()

    def perform_merge_tags(self, source, target):
        """Logic to merge two tags (Count AND Images)."""
        print(f"Merging '{source.tag_name}' into '{target.tag_name}'")

        # 1. Sum the counts
        new_total = target.count + source.count
        target.update_count(new_total)

        # 2. Merge Images
        # We take the list of images from the source and add them to the target
        target.add_images(source.image_paths)
        json_path = "rectangles.json"

        if os.path.exists(json_path):
            try:
                # A. Load the data
                with open(json_path, 'r') as f:
                    data = json.load(f)

                # B. Update the tags in the list
                # We search for any rectangle belonging to the source and give it to the target
                items_updated = False
                for item in data:
                    if item.get("tag") == source.tag_name:
                        item["tag"] = target.tag_name
                        items_updated = True

                # C. Save back to file only if changes were made
                if items_updated:
                    with open(json_path, 'w') as f:
                        json.dump(data, f, indent=4)
                        print(f"Updated rectangles.json: Reassigned items from {source.tag_name} to {target.tag_name}")

            except Exception as e:
                print(f"Error updating JSON during merge: {e}")

        # 3. Remove the source widget
        self.verticalLayout_38.removeWidget(source)
        source.close()
        source.deleteLater()

        self.main_img.load_rectangles()
        self.main_img.update_display_from_memory()

    def add_table_row(self, col_values):
        row_position = self.tableWidget.rowCount()
        self.tableWidget.insertRow(row_position)
        for col, value in enumerate(col_values):
            item = QtWidgets.QTableWidgetItem(str(value))
            item.setTextAlignment(QtCore.Qt.AlignCenter)
            self.tableWidget.setItem(row_position, col, item)

    def get_difference_percentage(self, path1, path2):
        import numpy as np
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
            return percent

        except Exception as e:
            print(f"Error calculating difference: {e}")
            return 0.0


    def remove_bg_btn_toggled(self, checked, image_path, output_path):
        if checked:
            global bg_removed
            bg_removed = 1
            self.worker = Worker(image_path, output_path)
            # We define a small internal function to handle the logic
            def on_work_finished(processed_path):
                # Check if transparency exists in the output
                diff_percent = self.get_difference_percentage(image_path, output_path)
                print(f"📊 Image Change Detected: {diff_percent:.2f}%")
                # 2. Decide based on threshold (e.g., if > 0.5% of image changed)
                if diff_percent > 1:
                    print("✅ Background removed successfully.")
                    self.main_img.update_image(output_path)
                else:
                    # FAILURE: Call your alternative function here
                    print("Background not removed. Switching to alternative method...")
                    self.alternative_bg_removal_function(image_path, output_path)
            self.worker.finished.connect(on_work_finished)
            self.worker.failed.connect(lambda err: print(f"❌ Background removal failed: {err}"))
            self.worker.start()

    def alternative_bg_removal_function(self, image_path, output_path):
        from bgremove_new import extract_symbols
        extract_symbols(image_path, output_path)
        self.main_img.update_image(output_path)

    def save_auto_count_region(self):
        global name, bg_removed
        if utils.Path.search_area != '':
            search_img = utils.Path.search_area
        else:
            if bg_removed == 1:
                search_img = utils.Path.background
            else:
                search_img = utils.Path.original
        # 1. Run detection
        tags_n_boxes = main_fast(search_img)
        offset_x = self.main_img.current_search_offset_x
        offset_y = self.main_img.current_search_offset_y
        json_path = "rectangles.json"
        existing_data = []
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r') as f:
                    existing_data = json.load(f)
            except:
                existing_data = []
        output_dir = './output/extracted_symbols/'
        available_files = []
        if os.path.exists(output_dir):
            available_files = os.listdir(output_dir)
            # print(available_files)
        # Track if we actually modified the JSON to avoid unnecessary writes
        data_was_modified = False
        # 4. Iterate using the KEYS (group_id) from the dictionary
        for group_id, rects in tags_n_boxes.items():
            tag_name = f"Tag {group_id}"
            if isinstance(group_id, int) and group_id > name:
                name = group_id
            unique_group_count = 0
            # --- Check and Save Rectangles ---
            for (x, y, w, h) in rects:
                global_x = int(x + offset_x)
                global_y = int(y + offset_y)
                new_area = w * h
                is_duplicate = False
                # --- Overlap Detection ---
                for item in existing_data:
                    # Optimization: Only check overlap against items with the same Tag Name
                    # This speeds up the loop and prevents cross-tag confusion
                    if item.get('tag') == tag_name:
                        ex_x, ex_y = item['x'], item['y']
                        ex_w, ex_h = item['w'], item['h']
                        inter_x1 = max(global_x, ex_x)
                        inter_y1 = max(global_y, ex_y)
                        inter_x2 = min(global_x + w, ex_x + ex_w)
                        inter_y2 = min(global_y + h, ex_y + ex_h)
                        if inter_x2 > inter_x1 and inter_y2 > inter_y1:
                            inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
                            if inter_area > (0.5 * new_area):
                                is_duplicate = True
                                break
                if not is_duplicate:
                    existing_data.append({
                        "x": global_x,
                        "y": global_y,
                        "w": int(w),
                        "h": int(h),
                        "tag": tag_name
                    })
                    unique_group_count += 1
                    data_was_modified = True
            # --- Find the Matching Image File ---
            target_prefix = f"Group_{group_id}_"
            matching_file = None
            for file in available_files:
                if file.startswith(target_prefix):
                    matching_file = file
                    break
                    # --- CORRECTION IS HERE ---
            # Only add the tag frame to the UI if we actually found NEW unique items.
            # This prevents "Tag X (0)" from appearing and messing up your delete logic.
            if matching_file and unique_group_count > 0:
                full_path = f"{output_dir}{matching_file}"
                self.add_tag_frame(full_path, tag_name, unique_group_count, "Count")
        # 5. Write JSON and Update Display (Only if changes happened)
        if data_was_modified:
            with open(json_path, 'w+') as f:
                json.dump(existing_data, f, indent=4)

            self.main_img.load_rectangles()
            self.main_img.update_display_from_memory()

    def show_selection_info(self, rect):
        global name, bg_removed
        # --- Crop and Save Selected Area ---
        if rect.width() > 5 and rect.height() > 5:
            source_pixmap = self.main_img.pixmap_original
            if source_pixmap and not source_pixmap.isNull():
                safe_rect = rect.intersected(source_pixmap.rect())
                cropped_pixmap = source_pixmap.copy(safe_rect)

                name += 1
                new_tag_name = f"Tag {name}"

                save_path = f"./output/selection_{name}.png"
                utils.Path.selected = save_path
                cropped_pixmap.save(save_path, "PNG")

                from crop_content import crop_exact_border
                crop_exact_border(
                    utils.Path.selected,
                    utils.Path.auto_cropped
                )

                # Perform the template matching
                if utils.Path.search_area != '':
                    raw_count, final_matches = detect_and_verify(utils.Path.search_area, utils.Path.auto_cropped)
                else:
                    if bg_removed == 1:
                        raw_count, final_matches = detect_and_verify(utils.Path.background, utils.Path.auto_cropped)
                    else:
                        raw_count, final_matches = detect_and_verify(utils.Path.original, utils.Path.auto_cropped)

                offset_x = self.main_img.current_search_offset_x
                offset_y = self.main_img.current_search_offset_y

                # --- PERSISTENCE & DUPLICATE CHECK LOGIC ---
                json_path = "rectangles.json"
                existing_data = []

                # 1. Load existing data
                if os.path.exists(json_path):
                    try:
                        with open(json_path, 'r') as f:
                            existing_data = json.load(f)
                    except:
                        existing_data = []

                # 2. Filter matches to prevent duplicates
                unique_matches_added = 0

                for (x1, y1, x2, y2, scr) in final_matches:
                    w = x2 - x1
                    h = y2 - y1
                    global_x = int(x1) + offset_x
                    global_y = int(y1) + offset_y

                    is_duplicate = False

                    # Check against ALL existing rectangles
                    for item in existing_data:
                        # Get existing rect coordinates
                        ex_x, ex_y = item['x'], item['y']
                        ex_w, ex_h = item['w'], item['h']

                        # Calculate Intersection Rectangle
                        inter_x1 = max(global_x, ex_x)
                        inter_y1 = max(global_y, ex_y)
                        inter_x2 = min(global_x + w, ex_x + ex_w)
                        inter_y2 = min(global_y + h, ex_y + ex_h)

                        # Check if they actually intersect
                        # STRICT NO OVERLAP: If the intersection box has positive width and height
                        # (even 1 pixel), we consider it a duplicate.
                        # if inter_x2 > inter_x1 and inter_y2 > inter_y1:
                        #     is_duplicate = True
                        #     break

                        inter_w = max(0, inter_x2 - inter_x1)
                        inter_h = max(0, inter_y2 - inter_y1)

                        # Check if they actually intersect
                        if inter_w > 0 and inter_h > 0:
                            # Calculate Areas
                            intersection_area = inter_w * inter_h
                            new_area = w * h
                            existing_area = ex_w * ex_h

                            # Pick the area to compare against.
                            # Usually, we check if the overlap covers a significant portion
                            # of the *smaller* box (to avoid small boxes hiding inside big ones).
                            min_area = min(new_area, existing_area)

                            # Calculate Overlap Percentage
                            overlap_percentage = intersection_area / min_area

                            # If overlap is greater than 3% (0.03), mark as duplicate
                            if overlap_percentage > 0.05:
                                is_duplicate = True
                                break

                    # Only append if it's NOT a duplicate
                    if not is_duplicate:
                        existing_data.append({
                            "x": global_x,
                            "y": global_y,
                            "w": int(w),
                            "h": int(h),
                            "tag": new_tag_name
                        })
                        unique_matches_added += 1

                # 3. Save updated data
                with open(json_path, 'w+') as f:
                    json.dump(existing_data, f, indent=4)

                # 4. Update UI
                self.add_tag_frame(f"./output/selection_{name}.png", new_tag_name, int(unique_matches_added), "Count")

                self.main_img.load_rectangles()
                self.main_img.update_display_from_memory()


    def handle_file_drop(self, file_path):
        s = file_path.split('/')[-1]
        self.doc_name.setText(s)

    def toggle_collapse_expand(self):
        current_text = self.collapse_expand_btn.text()
        if current_text == "Collapse symbols":
            self.collapse_expand_btn.setText("Expand")
        else:
            self.collapse_expand_btn.setText("Collapse symbols")

    def remove_up_pg3_file(self):
        self.doc_name.setText("document.name.pdf")

    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "MainWindow"))
        self.exit_btn.setText(_translate("MainWindow", "Exit"))
        self.welcome_label.setText(_translate("MainWindow", "Welcome back"))
        self.create_new_btn.setText(_translate("MainWindow", "Create new"))
        self.open_existing_btn.setText(_translate("MainWindow", "Open existing"))
        self.admin_btn.setText(_translate("MainWindow", "Admin"))
        self.label_3.setText(_translate("MainWindow", "Enhancing Education"))
        self.label_2.setText(_translate("MainWindow", "The focus on enhancing education through AI"))
        self.label_7.setText(_translate("MainWindow", "Strategic Partnership"))
        self.label_6.setText(_translate("MainWindow", "Strategic partnerships that supports the platform"))
        self.label_10.setText(_translate("MainWindow", "Strategic Partnership"))
        self.label_9.setText(_translate("MainWindow", "Strategic partnerships that supports the platform"))
        self.exit_btn_2.setText(_translate("MainWindow", "Exit"))
        self.label.setText(_translate("MainWindow", "Create New Project"))
        self.proj_name_line.setPlaceholderText(_translate("MainWindow", "Project Name"))
        self.company_line.setPlaceholderText(_translate("MainWindow", "Company"))
        self.customer_line.setPlaceholderText(_translate("MainWindow", "Customer"))
        self.location_line.setPlaceholderText(_translate("MainWindow", "Location"))
        self.date_line.setPlaceholderText(_translate("MainWindow", "Date"))
        self.reference_line.setPlaceholderText(_translate("MainWindow", "Reference"))
        self.proj_sq_ft_line.setPlaceholderText(_translate("MainWindow", "Project Square Feet"))
        self.create_proj_btn.setText(_translate("MainWindow", "Create Project"))
        self.label_14.setText(_translate("MainWindow", "Upload image or pdf"))
        self.label_15.setText(_translate("MainWindow", "Drag & drop files or "))
        self.browse_btn.setText(_translate("MainWindow", "Browse"))
        self.label_16.setText(_translate("MainWindow", "text or pdf upto 4mb"))
        self.label_13.setText(_translate("MainWindow", "  Uploaded"))
        self.doc_name.setText(_translate("MainWindow", "document.name.pdf"))
        self.single_btn.setText(_translate("MainWindow", "Single"))
        self.multiple_btn.setText(_translate("MainWindow", "Multiple"))
        self.combined_btn.setText(_translate("MainWindow", "combined"))
        self.upload_btn.setText(_translate("MainWindow", "Upload"))
        self.collapse_expand_btn.setText(_translate("MainWindow", "Collapse symbols"))
        self.move_est_btn.setText(_translate("MainWindow", "Move to estimate"))
        self.exit_btn_4.setText(_translate("MainWindow", "Exit"))
        self.label_19.setText(_translate("MainWindow", "select Projects"))
        item = self.tableWidget.horizontalHeaderItem(0)
        item.setText(_translate("MainWindow", "Company"))
        item = self.tableWidget.horizontalHeaderItem(1)
        item.setText(_translate("MainWindow", "Project Name"))
        item = self.tableWidget.horizontalHeaderItem(2)
        item.setText(_translate("MainWindow", "Date - Time"))
        item = self.tableWidget.horizontalHeaderItem(3)
        item.setText(_translate("MainWindow", "User Action"))
        item = self.tableWidget.horizontalHeaderItem(4)
        item.setText(_translate("MainWindow", "Subscribtion"))
        item = self.tableWidget.horizontalHeaderItem(5)
        item.setText(_translate("MainWindow", "customer"))
        item = self.tableWidget.horizontalHeaderItem(6)
        item.setText(_translate("MainWindow", "Status"))
        __sortingEnabled = self.tableWidget.isSortingEnabled()
        self.tableWidget.setSortingEnabled(False)
        item = self.tableWidget.item(0, 0)
        item.setText(_translate("MainWindow", "Ivan"))
        item = self.tableWidget.item(0, 1)
        item.setText(_translate("MainWindow", "ivan@gmail.com"))
        item = self.tableWidget.item(0, 2)
        item.setText(_translate("MainWindow", "12.09.2019 - 12:53 PM"))
        item = self.tableWidget.item(0, 3)
        item.setText(_translate("MainWindow", "Uploaded File"))
        item = self.tableWidget.item(0, 4)
        item.setText(_translate("MainWindow", "Pro Plan"))
        item = self.tableWidget.item(0, 5)
        item.setText(_translate("MainWindow", "Teacher"))
        item = self.tableWidget.item(0, 6)
        item.setText(_translate("MainWindow", "Active"))
        self.tableWidget.setSortingEnabled(__sortingEnabled)
        self.ok_btn.setText(_translate("MainWindow", "OK"))
        self.cancel_btn.setText(_translate("MainWindow", "Cancel"))
        self.show_all_btn.setText(_translate("MainWindow", "Show all"))
        self.label_17.setText(_translate("MainWindow", "Drawing Management"))
        self.delete_btn_2.setText(_translate("MainWindow", "Delete"))
        self.rename_btn.setText(_translate("MainWindow", "Rename"))
        self.select_mv_proj_btn.setText(_translate("MainWindow", "Select to Move to Project"))
        self.label_18.setText(_translate("MainWindow", "List of Drawings Imported   "))
        self.label_60.setText(_translate("MainWindow", "Floor Plan - Level 1"))
        self.label_61.setText(_translate("MainWindow", "PDF - 2.4 MB"))
        self.label_57.setText(_translate("MainWindow", "Evaluation - Front View"))
        self.label_58.setText(_translate("MainWindow", "Image - 1.8 MB"))
        self.label_20.setText(_translate("MainWindow", "Thumbnails                        "))
        self.label_21.setText(_translate("MainWindow", "Preview"))
        self.label_23.setText(_translate("MainWindow", "Symbol Counter"))
        self.label_24.setText(_translate("MainWindow", "Engineering Tool"))
        self.label_25.setText(_translate("MainWindow", "COUNT"))
        self.label_27.setText(_translate("MainWindow", "ZONE"))
        self.label_29.setText(_translate("MainWindow", "NOTE"))
        # self.label_31.setText(_translate("MainWindow", "Add Missed Symbols"))

        self.label_36.setText(_translate("MainWindow", "Manual Count"))
        # self.warning_label.setText(_translate("MainWindow", "Select Search Area First!"))
        self.label_37.setText(_translate("MainWindow", "This sheet only"))
        self.label_38.setText(_translate("MainWindow", "Entire Drawings"))
        self.label_34.setText(_translate("MainWindow", "Selected Sheets"))
        self.label_341.setText(_translate("MainWindow", "Make Selection"))
        self.manual_cnt_btn.setText(_translate("MainWindow", ""))
        self.manual_cnt_this_sheet_btn.setText(_translate("MainWindow", ""))
        self.manual_cnt_ent_draw_btn.setText(_translate("MainWindow", ""))

        self.drop_down_box.setItemText(0, _translate("MainWindow", "Select Group"))
        self.drop_down_box.setItemText(1, _translate("MainWindow", "Lighting"))
        self.drop_down_box.setItemText(2, _translate("MainWindow", "Switches"))
        self.drop_down_box.setItemText(3, _translate("MainWindow", "Receptacles"))
        self.drop_down_box.setItemText(4, _translate("MainWindow", "Stub UPS"))
        self.drop_down_box.setItemText(5, _translate("MainWindow", "Fire Alarm"))
        self.drop_down_box.setItemText(6, _translate("MainWindow", "Data"))
        self.drop_down_box.setItemText(7, _translate("MainWindow", "Custom"))

        self.drop_area_box.setItemText(0, _translate("MainWindow", "Select Search Area"))
        self.drop_area_box.setItemText(1, _translate("MainWindow", "New Search Area"))
        self.drop_area_box.setItemText(2, _translate("MainWindow", "Current Area"))
        self.drop_area_box.setItemText(3, _translate("MainWindow", "Clear Area"))

        self.label_45.setText(_translate("MainWindow", "Pre Create a Tag"))
        self.pre_cret_tag_btn.setText(_translate("MainWindow", ""))
        self.label_46.setText(_translate("MainWindow", "Auto Create a Tag"))
        self.auto_cret_tag_btn.setText(_translate("MainWindow", ""))
        self.label_43.setText(_translate("MainWindow", "Background"))
        self.background_btn.setText(_translate("MainWindow", ""))
        # self.label_44.setText(_translate("MainWindow", "EraseTag"))
        # self.erase_tag_btn.setText(_translate("MainWindow", ""))
        self.label_39.setText(_translate("MainWindow", "Auto Count"))
        self.label_40.setText(_translate("MainWindow", "This sheet only"))
        self.label_41.setText(_translate("MainWindow", "Entire Drawings"))
        self.label_42.setText(_translate("MainWindow", "Selected Sheets"))
        self.auto_cnt_btn.setText(_translate("MainWindow", ""))
        self.auto_cnt_this_sheet_btn.setText(_translate("MainWindow", ""))
        self.auto_cnt_ent_draw_btn.setText(_translate("MainWindow", ""))
        self.auto_cnt_select_sheet_btn.setText(_translate("MainWindow", ""))

        self.label_48.setText(_translate("MainWindow", "All Symbols"))
        self.label_49.setText(_translate("MainWindow", "Manage and count engineering drawing symbols"))
        self.label_50.setText(_translate("MainWindow", "Status: "))
        self.label_51.setText(_translate("MainWindow", "Ready"))
        self.open_proj_btn.setText(_translate("MainWindow", " Open Project"))
        self.save_btn.setText(_translate("MainWindow", " Save"))
        self.print_btn.setText(_translate("MainWindow", " Print"))
        self.export_btn.setText(_translate("MainWindow", " Export"))
        self.group_name.setText(_translate("MainWindow", "Group Name"))
        self.zoom_label.setText(_translate("MainWindow", "100%"))


if __name__ == "__main__":
    import sys
    try:
        os.remove('./rectangles.json')
    except:
        pass
    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())


