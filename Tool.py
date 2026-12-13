from manual_count_final import detect_and_verify
from PyQt5 import QtCore, QtGui, QtWidgets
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


class CheckSheetDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Check Sheet Review")
        self.setModal(True)
        self.resize(1600, 900)
        self.setStyleSheet("""
            QDialog { background-color: #2b2b2b; }
            QLabel { color: white; font-family: "Segoe UI"; }
            QGroupBox {
                color: #00BFFF;
                font-weight: bold;
                border: 1px solid #555;
                border-radius: 5px;
                margin-top: 1ex;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 3px;
            }
            QPushButton {
                background-color: #555;
                color: white;
                border: 1px solid #666;
                padding: 5px;
                border-radius: 3px;
            }
            QPushButton:hover { background-color: #666; }
            QPushButton#deleteButton { background-color: #992222; }
            QPushButton#deleteButton:hover { background-color: #BB3333; }
            QPushButton#deleteAllButton { background-color: #CC4444; font-weight: bold; padding: 5px 15px; }
            QPushButton#deleteAllButton:hover { background-color: #EE5555; }
            QScrollArea { border: none; }
        """)

        self.main_layout = QtWidgets.QVBoxLayout(self)

        self.scroll_area = QtWidgets.QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_widget = QtWidgets.QWidget()
        self.scroll_layout = QtWidgets.QVBoxLayout(self.scroll_widget)
        self.scroll_layout.setAlignment(QtCore.Qt.AlignTop)
        self.scroll_area.setWidget(self.scroll_widget)

        self.main_layout.addWidget(self.scroll_area)

        self.button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.main_layout.addWidget(self.button_box)

        self.to_be_deleted = []

    def populate_data(self, all_tags_data, full_image_pixmap):
        for tag_name, data in sorted(all_tags_data.items()):
            group_box = QtWidgets.QGroupBox(tag_name)
            group_layout = QtWidgets.QVBoxLayout(group_box)

            template_layout = QtWidgets.QHBoxLayout()
            template_label = QtWidgets.QLabel("<b>Template:</b>")
            template_img_label = QtWidgets.QLabel()

            # Prioritize actual detection as template
            if data['rects']:
                x, y, w, h, _ = data['rects'][0]
                roi_pixmap = full_image_pixmap.copy(x, y, w, h).scaled(64, 64, QtCore.Qt.KeepAspectRatio)
                template_img_label.setPixmap(roi_pixmap)
            elif data['template'] and os.path.exists(data['template']):
                template_img_label.setPixmap(QtGui.QPixmap(data['template']).scaled(64, 64, QtCore.Qt.KeepAspectRatio))

            template_layout.addWidget(template_label)
            template_layout.addWidget(template_img_label)
            template_layout.addStretch()

            # Add "Select All" Button
            delete_all_btn = QtWidgets.QPushButton("Select All for Deletion")
            delete_all_btn.setObjectName("deleteAllButton")
            delete_all_btn.setCursor(QtCore.Qt.PointingHandCursor)
            template_layout.addWidget(delete_all_btn)

            group_layout.addLayout(template_layout)

            detections_label = QtWidgets.QLabel(f"<b>Detected Instances ({len(data['rects'])}):</b>")
            group_layout.addWidget(detections_label)

            detections_scroll = QtWidgets.QScrollArea()
            detections_scroll.setWidgetResizable(True)
            detections_scroll.setFixedHeight(160)
            detections_widget = QtWidgets.QWidget()
            detections_layout = QtWidgets.QHBoxLayout(detections_widget)
            detections_layout.setAlignment(QtCore.Qt.AlignLeft)
            detections_scroll.setWidget(detections_widget)

            # Store references to all widgets in this group for the "Select All" toggle
            delete_buttons = []

            for rect_data in data['rects']:
                x, y, w, h, _ = rect_data
                roi_pixmap = full_image_pixmap.copy(x, y, w, h).scaled(64, 64, QtCore.Qt.KeepAspectRatio)

                item_widget = QtWidgets.QFrame()
                item_widget.setFixedWidth(80)
                item_layout = QtWidgets.QVBoxLayout(item_widget)

                img_label = QtWidgets.QLabel()
                img_label.setPixmap(roi_pixmap)
                img_label.setAlignment(QtCore.Qt.AlignCenter)

                delete_btn = QtWidgets.QPushButton("Delete")
                delete_btn.setObjectName("deleteButton")
                delete_btn.setCursor(QtCore.Qt.PointingHandCursor)

                item_layout.addWidget(img_label)
                item_layout.addWidget(delete_btn)
                detections_layout.addWidget(item_widget)

                delete_buttons.append((item_widget, delete_btn, rect_data))

                # Connect individual button to toggle logic
                delete_btn.clicked.connect(lambda _, w=item_widget, b=delete_btn, r=rect_data, all_btn=delete_all_btn,
                                                  group_items=delete_buttons: self.toggle_deletion(w, b, r, all_btn,
                                                                                                   group_items))

            # Connect master "Select All" button to toggle all logic
            delete_all_btn.clicked.connect(
                lambda _, all_btn=delete_all_btn, items=delete_buttons: self.toggle_all(all_btn, items))

            group_layout.addWidget(detections_scroll)
            self.scroll_layout.addWidget(group_box)

    def toggle_deletion(self, widget, btn, rect_data, all_btn, group_items):
        """Toggles the state of a single detection item."""
        if rect_data not in self.to_be_deleted:
            self.to_be_deleted.append(rect_data)
            widget.setStyleSheet("background-color: #552222;")
            btn.setText("Deselect")
        else:
            self.to_be_deleted.remove(rect_data)
            widget.setStyleSheet("")
            btn.setText("Delete")

        # Update the master button text depending on if everything is now selected
        all_selected = all(r in self.to_be_deleted for _, _, r in group_items)
        if all_selected:
            all_btn.setText("Deselect All")
        else:
            all_btn.setText("Select All for Deletion")

    def toggle_all(self, all_btn, items):
        """Toggles the state of all items in a group simultaneously."""
        all_selected = all(r in self.to_be_deleted for _, _, r in items)

        if all_selected:
            # Deselect Everything
            for w, b, r in items:
                if r in self.to_be_deleted:
                    self.to_be_deleted.remove(r)
                    w.setStyleSheet("")
                    b.setText("Delete")
            all_btn.setText("Select All for Deletion")
        else:
            # Select Everything
            for w, b, r in items:
                if r not in self.to_be_deleted:
                    self.to_be_deleted.append(r)
                    w.setStyleSheet("background-color: #552222;")
                    b.setText("Deselect")
            all_btn.setText("Deselect All")

    def get_deleted_items(self):
        return self.to_be_deleted

class HoverSidebar(QtWidgets.QFrame):
    """A sidebar frame that expands on hover and collapses when the mouse leaves."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.collapsed_width = 10
        self.expanded_width = 220
        self.setFixedWidth(self.collapsed_width)

    def enterEvent(self, event):
        self.setFixedWidth(self.expanded_width)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.setFixedWidth(self.collapsed_width)
        super().leaveEvent(event)


class PDFWorker(QtCore.QThread):
    page_converted = QtCore.pyqtSignal(str, int, int)  # (page_path, current_page, total_pages)
    finished = QtCore.pyqtSignal(list)
    failed = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()

    def run(self):
        try:
            from pdf_img import process_pdf

            def handle_page_progress(path, current, total):
                self.page_converted.emit(path, current, total)

            page_paths = process_pdf(progress_callback=handle_page_progress)
            if not isinstance(page_paths, list):
                page_paths = [utils.Path.original]
            self.finished.emit(page_paths)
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


class ManualCountWorker(QtCore.QThread):
    # Signals now send a list of tuples: (page_index, cleaned_matches)
    finished = QtCore.pyqtSignal(list)
    failed = QtCore.pyqtSignal(str)

    def __init__(self, search_sources, template_path):
        """
        search_sources: List of tuples -> [(page_index, image_path), ...]
        """
        super().__init__()
        # Ensure search_sources is formatted as a list
        if not isinstance(search_sources, list):
            search_sources = [(0, search_sources)]
        self.search_sources = search_sources
        self.template_path = template_path

    def run(self):
        try:
            all_results = []
            for page_idx, source_img_path in self.search_sources:
                if not os.path.exists(source_img_path):
                    continue

                res = detect_and_verify(source_img_path, self.template_path)

                # Safely parse the result even if 0 matches are found on a page
                final_matches = []
                if isinstance(res, (tuple, list)):
                    if len(res) >= 2:
                        final_matches = res[1]
                    elif len(res) == 1 and isinstance(res[0], (list, tuple)):
                        final_matches = res[0]

                if final_matches is None:
                    final_matches = []

                if hasattr(final_matches, 'tolist'):
                    final_matches = final_matches.tolist()

                cleaned_matches = []
                if isinstance(final_matches, (list, tuple)):
                    for match in final_matches:
                        if isinstance(match, (list, tuple)) and len(match) >= 5:
                            cleaned_matches.append([
                                int(match[0]),
                                int(match[1]),
                                int(match[2]),
                                int(match[3]),
                                float(match[4])
                            ])

                all_results.append((page_idx, cleaned_matches))

            self.finished.emit(all_results)

        except Exception as e:
            import traceback
            print(traceback.format_exc())
            self.failed.emit(str(e))

import ctypes  # Used to recover the object during drag-drop

class FocusNavLineEdit(QtWidgets.QLineEdit):
    """A QLineEdit that emits signals on up/down arrow key presses."""
    go_to_next = QtCore.pyqtSignal()
    go_to_prev = QtCore.pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Down:
            self.go_to_next.emit()
            event.accept()
        elif event.key() == QtCore.Qt.Key_Up:
            self.go_to_prev.emit()
            event.accept()
        else:
            super().keyPressEvent(event)


def get_tag_hex_color(tag_name):
    """Generates a hex color code (#RRGGBB) matching the image annotation tag color logic."""
    if not tag_name:
        return "#FF0000"

    current_variant = tag_name
    for attempt in range(10):
        hash_obj = hashlib.md5(current_variant.encode('utf-8'))
        hex_dig = hash_obj.hexdigest()
        r = int(hex_dig[0:2], 16)
        g = int(hex_dig[2:4], 16)
        b = int(hex_dig[4:6], 16)

        # Avoid colors that are too dark or too light
        if max(r, g, b) >= 60 and min(r, g, b) <= 220:
            return f"#{r:02x}{g:02x}{b:02x}"
        current_variant = f"{tag_name}_{attempt}"

    return "#FF0000"

class DraggableTagWidget(QtWidgets.QFrame):
    on_merge_request = QtCore.pyqtSignal(object, object)
    on_delete_request = QtCore.pyqtSignal(object)
    on_selected = QtCore.pyqtSignal(object)
    on_name_changed = QtCore.pyqtSignal(str, str)
    on_focus_request = QtCore.pyqtSignal(object, str, str)

    def __init__(self, icon_path, tag_name, count, label_text, rect_size=(50, 50), parent=None):
        super().__init__(parent)

        self.setMaximumHeight(80)  # <--- ADD THIS LINE
        self.setMinimumHeight(50)  # <--- ADD THIS LINE (optional, keeps it from shrinking too much)

        self.is_collapsed = False  # Track state

        # Store a list of images to handle merging
        self.image_paths = [icon_path] if icon_path else []
        self.tag_name = tag_name
        self.count = count
        self.label_text = label_text
        self.rect_size = rect_size

        self.setAcceptDrops(True)
        self.is_active = False

        self.tag_hex_color = get_tag_hex_color(self.tag_name)

        self.default_style = f"""
                    DraggableTagWidget {{
                        border-radius: 10px;
                        border-left: 4px solid {self.tag_hex_color};
                        background-color: #2b2b2b;
                    }}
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
        # self.tag_label = QtWidgets.QLabel(tag_name)
        # font_bold = QtGui.QFont("Segoe UI", 8, QtGui.QFont.Bold)
        # self.tag_label.setFont(font_bold)
        # self.tag_label.setAlignment(QtCore.Qt.AlignLeading | QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        # self.tag_label.setStyleSheet("color: white;")
        # layout_left.addWidget(self.tag_label)
        #
        # # self.tag_edit = QtWidgets.QLineEdit(tag_name)
        # self.tag_edit = FocusNavLineEdit(tag_name)
        # self.tag_edit.setFont(font_bold)
        # self.tag_edit.setStyleSheet(self._get_edit_style())
        # self.tag_edit.hide()
        # layout_left.addWidget(self.tag_edit)
        # self.layout_main.addWidget(frame_left)

        # -- Text Vertical Layout (Name + Group) --
        text_layout = QtWidgets.QVBoxLayout()
        text_layout.setContentsMargins(0, 4, 0, 4)
        text_layout.setSpacing(2)

        # -- Name Label & Edit --
        self.tag_label = QtWidgets.QLabel(tag_name)
        font_bold = QtGui.QFont("Segoe UI", 8, QtGui.QFont.Bold)
        self.tag_label.setFont(font_bold)
        self.tag_label.setAlignment(QtCore.Qt.AlignLeading | QtCore.Qt.AlignLeft | QtCore.Qt.AlignBottom)
        self.tag_label.setStyleSheet("color: white;")

        self.tag_edit = FocusNavLineEdit(tag_name)
        self.tag_edit.setFont(font_bold)
        self.tag_edit.setStyleSheet(self._get_edit_style())
        self.tag_edit.hide()

        # -- Group Label --
        self.group_name = None
        self.group_label = QtWidgets.QLabel("")
        font_group = QtGui.QFont("Segoe UI", 7)
        self.group_label.setFont(font_group)
        self.group_label.setStyleSheet("color: #AAAAAA;")
        self.group_label.setAlignment(QtCore.Qt.AlignLeading | QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.group_label.hide()  # Hidden initially

        text_layout.addWidget(self.tag_label)
        text_layout.addWidget(self.tag_edit)
        text_layout.addWidget(self.group_label)
        text_layout.addStretch()

        layout_left.addLayout(text_layout)
        self.layout_main.addWidget(frame_left)


        self.frame_right = QtWidgets.QFrame()
        self.frame_right.setStyleSheet("border: 0;")
        layout_right = QtWidgets.QVBoxLayout(self.frame_right)
        layout_right.setContentsMargins(0, 0, 0, 0)
        self.count_label = QtWidgets.QLabel(str(count))
        font_large = QtGui.QFont("Segoe UI", 12, QtGui.QFont.Bold)
        self.count_label.setFont(font_large)
        self.count_label.setStyleSheet("color: white;")
        self.count_label.setAlignment(QtCore.Qt.AlignCenter)
        layout_right.addWidget(self.count_label)
        # self.count_edit = QtWidgets.QLineEdit(str(count))
        self.count_edit = FocusNavLineEdit(str(count))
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

        self.layout_main.addWidget(self.frame_right)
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

        self.tag_edit.go_to_next.connect(lambda: self.on_focus_request.emit(self, "next", "name"))
        self.tag_edit.go_to_prev.connect(lambda: self.on_focus_request.emit(self, "prev", "name"))
        self.count_edit.go_to_next.connect(lambda: self.on_focus_request.emit(self, "next", "count"))
        self.count_edit.go_to_prev.connect(lambda: self.on_focus_request.emit(self, "prev", "count"))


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

    def set_group(self, group_name):
        self.group_name = group_name
        if group_name and group_name != "Select Group":
            self.group_label.setText(group_name)
            self.group_label.show()
        else:
            self.group_name = None
            self.group_label.setText("")
            self.group_label.hide()

    def set_collapsed(self, collapsed):
        """Hides the count and description to save space."""
        self.is_collapsed = collapsed
        if collapsed:
            self.frame_right.hide()
            self.btn_delete.hide()
            self.setMinimumHeight(20)
            self.setMaximumHeight(30)
        else:
            self.frame_right.show()
            self.btn_delete.show()
            self.setMinimumHeight(50)  # Original approximate height
            self.setMaximumHeight(80)

    def mousePressEvent(self, event):
        # 1. If user clicks a collapsed tag, expand it
        if self.is_collapsed:
            self.set_collapsed(False)
            # Optional: update the main window's "Collapse All" button if everything is now expanded

        # 2. Existing selection logic
        if event.button() == QtCore.Qt.LeftButton:
            self.on_selected.emit(self)

        super().mousePressEvent(event)

    def enable_name_edit(self, event):
        self.tag_label.hide()
        self.tag_edit.show()
        self.tag_edit.setFocus()
        self.tag_edit.selectAll()

    def save_name_edit(self):
        # Prevent recursive execution when QMessageBox causes focus loss
        if getattr(self, '_is_saving_name', False):
            return
        self._is_saving_name = True
        self.tag_edit.blockSignals(True)

        try:
            new_text = self.tag_edit.text().strip()
            old_name = self.tag_name

            if new_text and new_text != old_name:
                # Check for duplicate names among all tag widgets
                is_duplicate = False
                top_level_win = self.window()
                if top_level_win:
                    for widget in top_level_win.findChildren(DraggableTagWidget):
                        if widget is not self and widget.tag_name.strip().lower() == new_text.lower():
                            is_duplicate = True
                            break

                if is_duplicate:
                    self.tag_edit.setText(old_name)
                    QtWidgets.QMessageBox.warning(
                        self,
                        "Duplicate Tag Name",
                        f"A tag named '{new_text}' already exists. Reverting to original name."
                    )
                else:
                    self.tag_label.setText(new_text)
                    self.tag_name = new_text

                    # Update tag edge color when name changes
                    self.tag_hex_color = get_tag_hex_color(new_text)
                    self.default_style = f"""
                                DraggableTagWidget {{
                                    border-radius: 10px;
                                    border-left: 4px solid {self.tag_hex_color};
                                    background-color: #2b2b2b;
                                }}
                            """
                    if not self.is_active:
                        self.setStyleSheet(self.default_style)

                    if old_name != new_text:
                        self.on_name_changed.emit(old_name, new_text)

            self.tag_edit.hide()
            self.tag_label.show()
        finally:
            self.tag_edit.blockSignals(False)
            self._is_saving_name = False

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
        self.setStyleSheet(self.styleSheet().replace(self.tag_hex_color, "#00FF00"))
        QtCore.QTimer.singleShot(400, lambda: self.setStyleSheet(self.styleSheet().replace("#00FF00", self.tag_hex_color)))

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
            self.setStyleSheet(self.styleSheet().replace(self.tag_hex_color, "white"))
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self.setStyleSheet(self.styleSheet().replace("white", self.tag_hex_color))

    def dropEvent(self, e):
        source_id = int(e.mimeData().text())
        self.setStyleSheet(self.styleSheet().replace("white", self.tag_hex_color))
        source_widget = ctypes.cast(source_id, ctypes.py_object).value
        self.on_merge_request.emit(source_widget, self)
        e.accept()

    def set_active(self, active):
        """Visually toggle the active state of this tag."""
        self.is_active = active
        if active:
            self.setStyleSheet(self.active_style)
        else:
            self.setStyleSheet(self.default_style)


# class AutoCountWorker(QtCore.QThread):
#     finished = QtCore.pyqtSignal(dict)
#     failed = QtCore.pyqtSignal(str)
#
#     def __init__(self, search_img):
#         super().__init__()
#         self.search_img = search_img
#
#     def run(self):
#         try:
#             # Import and run the heavy detection process in the background thread
#             from universal_auto_cnt_final import get_auto_counts
#             tags_n_boxes = get_auto_counts(self.search_img)
#             self.finished.emit(tags_n_boxes)
#         except Exception as e:
#             import traceback
#             print(traceback.format_exc())
#             self.failed.emit(str(e))


from PyQt5 import QtCore, QtGui, QtWidgets


# Note: If you are using PySide2/PySide6 instead of PyQt5,
# change 'pyqtProperty' below to simply 'Property'

class AnimatedToggle(QtWidgets.QCheckBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(35, 22)
        self.setCursor(QtCore.Qt.PointingHandCursor)

        # Colors
        self.bg_off = QtGui.QColor("#cccccc")  # Gray when OFF
        self.bg_on = QtGui.QColor("#4CAF50")  # Green when ON
        self.circle_color = QtGui.QColor("#ffffff")  # White sliding circle

        # Initial position of the circle
        self._position = 3

        # Setup Animation
        self.animation = QtCore.QPropertyAnimation(self, b"position")
        self.animation.setEasingCurve(QtCore.QEasingCurve.InOutCirc)
        self.animation.setDuration(200)  # milliseconds

        # Trigger animation when toggled
        self.stateChanged.connect(self.setup_animation)

    @QtCore.pyqtProperty(float)
    def position(self):
        return self._position

    @position.setter
    def position(self, pos):
        self._position = pos
        self.update()  # Redraw the widget

    def setup_animation(self, value):
        self.animation.stop()
        if value:
            self.animation.setEndValue(self.width() - 18)  # Slide Right (ON)
        else:
            self.animation.setEndValue(3)  # Slide Left (OFF)
        self.animation.start()

    def hitButton(self, pos: QtCore.QPoint):
        # Makes the entire widget clickable
        return self.contentsRect().contains(pos)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)

        # Draw the background pill shape
        p.setPen(QtCore.Qt.NoPen)
        if self.isChecked():
            p.setBrush(self.bg_on)
        else:
            p.setBrush(self.bg_off)

        p.drawRoundedRect(0, 0, self.width(), self.height(), self.height() / 2, self.height() / 2)

        # Draw the sliding circle handle
        p.setBrush(self.circle_color)
        p.drawEllipse(int(self._position), 3, 15, 15)
        p.end()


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
                 remove_cnt_btn=None,
                 manual_cnt_ent_draw_btn=None,
                 manl_cnt_select_sheet_btn=None
                 ):
        super().__init__(parent)
        self.setScaledContents(True)
        self.setMouseTracking(True)

        self.manual_cnt_ent_draw_btn = manual_cnt_ent_draw_btn
        self.manl_cnt_select_sheet_btn = manl_cnt_select_sheet_btn

        self.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)

        self.space_pressed = False

        self.search_area_mode = False

        # Add variables to store the offset for later calculation
        self.current_search_offset_x = 0
        self.current_search_offset_y = 0

        self.current_page_index = 0
        self.json_path = f"rectangles_page_{self.current_page_index}.json"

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
        # self.json_path = "rectangles.json"
        self.json_path = f"rectangles_page_{self.current_page_index}.json"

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

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Space:
            if not self.space_pressed:
                self.space_pressed = True
                self.setCursor(QtCore.Qt.OpenHandCursor)
        super().keyPressEvent(event)

    def set_current_page(self, page_index, image_path):
        """Saves current rectangles, switches the page image, and loads rectangles for the new page."""
        self.save_rectangles()
        self.current_page_index = page_index
        self.json_path = f"rectangles_page_{page_index}.json"
        self.update_image(image_path)
        self.load_rectangles()
        self.update_display_from_memory()

    def keyReleaseEvent(self, event):
        if event.key() == QtCore.Qt.Key_Space:
            self.space_pressed = False
            self.refresh_cursor()  # Restore cursor based on active buttons
        super().keyReleaseEvent(event)

    def refresh_cursor(self):
        """Restores the cursor based on the currently active mode buttons."""
        if self.space_pressed:
            self.setCursor(QtCore.Qt.OpenHandCursor)
            return

        if self.manual_add and self.manual_add.isChecked():
            self.setCursor(QtCore.Qt.CrossCursor)
        elif self.manual_mode():
            self.setCursor(QtCore.Qt.CrossCursor)
        elif self.search_area_mode:
            self.setCursor(QtCore.Qt.CrossCursor)
        elif self.missed_mode():
            self.setCursor(QtCore.Qt.CrossCursor)
        else:
            self.setCursor(QtCore.Qt.ArrowCursor)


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
            # if self.auto_cnt_btn and self.auto_cnt_btn.isChecked():
            #     self.auto_cnt_btn.setChecked(False)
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
          # Imported locally for compatibility

        x_click, y_click = img_point.x(), img_point.y()
        img = self.original_img
        if img is None:
            return None

        img_h, img_w = img.shape[:2]

        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img

        # Threshold the image (inverted: lines/symbols are white, background is black)
        _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

        # Retrieve the complete nested parent-child tree of contours
        contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        if hierarchy is None or len(contours) == 0:
            return None

        # 1. Gather all candidate contours containing or very close to the click point
        candidates = []
        for i in range(len(contours)):
            # dist is positive if inside, 0 on boundary, negative if outside
            dist = cv2.pointPolygonTest(contours[i], (x_click, y_click), True)
            abs_dist = abs(dist)

            # Accept if click is inside the shape, on its boundary, or within 15 pixels
            if dist >= 0 or abs_dist <= 15:
                candidates.append((abs_dist, i))

        # Sort candidates so we evaluate the ones closest to the click first
        candidates.sort(key=lambda x: x[0])

        found_rect = None
        max_symbol_size = 250  # Maximum dimension in pixels for a single valid symbol

        for abs_dist, start_idx in candidates:
            curr_idx = start_idx
            valid_ancestor_idx = curr_idx

            # 2. Traverse up the nested parent-child tree
            while curr_idx != -1:
                cx, cy, cw, ch = cv2.boundingRect(contours[curr_idx])

                # If this ancestor still fits within a standard symbol size, climb up
                if cw <= max_symbol_size and ch <= max_symbol_size:
                    valid_ancestor_idx = curr_idx
                    curr_idx = hierarchy[0][curr_idx][3]  # Move to the parent index
                else:
                    # The parent is too large (e.g. wire network or canvas border), stop climbing
                    break

            if valid_ancestor_idx is not None:
                x, y, w, h = cv2.boundingRect(contours[valid_ancestor_idx])

                # Apply a minor 2-pixel padding to ensure the outer black border line is covered
                padding = 2
                new_x = max(0, x - padding)
                new_y = max(0, y - padding)
                new_w = min(img_w - new_x, w + 2 * padding)
                new_h = min(img_h - new_y, h + 2 * padding)

                found_rect = (int(new_x), int(new_y), int(new_w), int(new_h))
                break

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
            # if self.auto_cnt_btn: self.auto_cnt_btn.setChecked(False)
            if self.manual_cnt_btn: self.manual_cnt_btn.setChecked(False)
        else:
            if not self.remove_mode():
                self.setCursor(QtCore.Qt.ArrowCursor)

    # def manual_mode(self):
    #     # --- FIX: Allow mode if "This Sheet" button is checked on its own ---
    #     if self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked():
    #         return True
    #     # Legacy check (Original logic)
    #     return (
    #             self.manual_cnt_btn and self.manual_cnt_btn.isChecked()
    #             and self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked()
    #             # and not (self.auto_cnt_btn and self.auto_cnt_btn.isChecked())
    #     )

    def manual_mode(self):
        # Allow selection mode if any of the 3 scope options are checked
        if self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked():
            return True
        if hasattr(self,
                   'manl_cnt_select_sheet_btn') and self.manl_cnt_select_sheet_btn and self.manl_cnt_select_sheet_btn.isChecked():
            return True
        if hasattr(self,
                   'manual_cnt_ent_draw_btn') and self.manual_cnt_ent_draw_btn and self.manual_cnt_ent_draw_btn.isChecked():
            return True

        return (
                self.manual_cnt_btn and self.manual_cnt_btn.isChecked()
                and self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked()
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
    #     """Draws current rectangles and text labels from memory onto a fresh copy."""
    #     if self.original_img is None: return
    #
    #     # Always work on a COPY of the original clean image
    #     canvas_img = self.original_img.copy()
    #
    #     if self.erase_tag_btn and self.erase_tag_btn.isChecked():
    #         self.apply_transparency_to_annotations()
    #         return
    #
    #     for (x, y, w, h, tag_name) in self.rectangles:
    #         color = self.get_color_for_tag(tag_name)
    #         thickness = 3
    #
    #         # 1. Draw Rectangle
    #         cv2.rectangle(canvas_img, (x, y), (x + w, y + h), color, thickness)
    #
    #         # 2. Draw Text Label (Centered)
    #         text_str = str(tag_name)
    #         font = cv2.FONT_HERSHEY_SIMPLEX
    #         font_scale = 0.5  # Slightly larger for readability
    #         font_thickness = 1
    #
    #         (text_w, text_h), _ = cv2.getTextSize(text_str, font, font_scale, font_thickness)
    #
    #         # Calculate center of rectangle
    #         center_x = x + w // 2
    #         center_y = y + h // 2
    #
    #         text_x = int(center_x - (text_w / 2))
    #         text_y = int(center_y + (text_h / 2))
    #
    #         # Draw text shadow/outline for better visibility
    #         cv2.putText(canvas_img, text_str, (text_x + 1, text_y + 1), font, font_scale, (0, 0, 0), font_thickness + 1)
    #         cv2.putText(canvas_img, text_str, (text_x, text_y), font, font_scale, (255, 255, 255), font_thickness)
    #
    #     canvas_img = cv2.cvtColor(canvas_img, cv2.COLOR_BGR2RGB)
    #     h, w, ch = canvas_img.shape
    #     bytes_per_line = ch * w
    #     q_img = QtGui.QImage(canvas_img.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
    #     self.pixmap_original = QtGui.QPixmap.fromImage(q_img)
    #     self.updatePixmap()

    def update_display_from_memory(self):
        """Colorizes symbol pixels and draws text labels from memory onto a fresh copy."""
        if self.original_img is None: return

        # Always work on a COPY of the original clean image
        canvas_img = self.original_img.copy()

        if self.erase_tag_btn and self.erase_tag_btn.isChecked():
            self.apply_transparency_to_annotations()
            return

        for (x, y, w, h, tag_name) in self.rectangles:
            color = self.get_color_for_tag(tag_name)

            # --- COLORIZE THE SYMBOL IN-PLACE ---
            img_h, img_w = canvas_img.shape[:2]
            y1, y2 = max(0, y), min(img_h, y + h)
            x1, x2 = max(0, x), min(img_w, x + w)

            if y2 > y1 and x2 > x1:
                roi = canvas_img[y1:y2, x1:x2]
                # Convert the region to grayscale to identify the lines
                gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)

                # Threshold to detect drawing strokes (assuming a light/white background).
                # Pixels darker than 220 are considered part of the symbol.
                # You can adjust this threshold if some lines are too faint or missing.
                symbol_mask = gray_roi < 220

                # Apply the tag's BGR color to the matching pixels
                roi[symbol_mask] = color

            # --- OPTIONAL: DRAW TEXT LABEL ---
            # If you want a clean look like the sample image without text overlays
            # (e.g. "Tag 1" text), you can comment out or remove this block:
            text_str = str(tag_name)
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            font_thickness = 1

            (text_w, text_h), _ = cv2.getTextSize(text_str, font, font_scale, font_thickness)

            # Calculate center of the region
            center_x = x + w // 2
            center_y = y + h // 2

            text_x = int(center_x - (text_w / 2))
            text_y = int(center_y + (text_h / 2))

            # Draw text shadow/outline for visibility
            cv2.putText(canvas_img, text_str, (text_x + 1, text_y + 1), font, font_scale, (0, 0, 0), font_thickness + 1)
            cv2.putText(canvas_img, text_str, (text_x, text_y), font, font_scale, (255, 255, 255), font_thickness)

        # Convert back to QImage for rendering in PyQt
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
            # if self.auto_cnt_btn: self.auto_cnt_btn.setChecked(False)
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

    # def wheelEvent(self, event):
    #     """Zoom in/out with scroll; clear selection."""
    #     self.clearSelection()
    #     delta = event.angleDelta().y()
    #     if delta > 0:
    #         self.scale_factor *= 1.1
    #     else:
    #         self.scale_factor /= 1.1
    #     self.scale_factor = max(0.1, min(self.scale_factor, 5.0))
    #     self.updatePixmap()

    def wheelEvent(self, event):
        """
        Roller = Move Up/Down
        Ctrl + Roller = Zoom
        Shift + Roller = Move Left/Right
        """
        modifiers = QtWidgets.QApplication.keyboardModifiers()
        delta = event.angleDelta().y()

        # 1. Zoom (Ctrl + Wheel)
        if modifiers == QtCore.Qt.ControlModifier:
            self.clearSelection()
            if delta > 0:
                self.scale_factor *= 1.1
            else:
                self.scale_factor /= 1.1
            self.scale_factor = max(0.1, min(self.scale_factor, 5.0))
            self.updatePixmap()

        # 2. Horizontal Scroll (Shift + Wheel)
        elif modifiers == QtCore.Qt.ShiftModifier:
            scroll_speed = 20  # Adjust speed as needed
            move_amount = scroll_speed if delta > 0 else -scroll_speed
            self.offset.setX(self.offset.x() + move_amount)
            self.updatePixmap()

        # 3. Vertical Scroll (Wheel only)
        else:
            scroll_speed = 20  # Adjust speed as needed
            move_amount = scroll_speed if delta > 0 else -scroll_speed
            self.offset.setY(self.offset.y() + move_amount)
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

            if self.space_pressed:
                self.setCursor(QtCore.Qt.ClosedHandCursor)
                self.last_pos = event.pos()
                return  # Stop here, do not trigger tags or selection

            # if self.manual_add and self.manual_add.isChecked():
            #     if not self.active_tag_name:
            #         print("No active tag selected.")
            #         return
            #
            #     # --- FIX: Ensure we use the string name, not the widget object ---
            #     # This prevents the TypeError if the widget instance was assigned to active_tag_name
            #     tag_name_str = self.active_tag_name
            #     if hasattr(tag_name_str, 'tag_name'):
            #         tag_name_str = tag_name_str.tag_name
            #     else:
            #         tag_name_str = str(tag_name_str)
            #     # -----------------------------------------------------------------
            #
            #     img_point = self.map_to_image_coordinates(event.pos())
            #     cx, cy = img_point.x(), img_point.y()
            #
            #     # Check boundaries
            #     if not (0 <= cx < self.pixmap_original.width() and 0 <= cy < self.pixmap_original.height()):
            #         return
            #
            #     square_size = 20
            #     new_x = cx - square_size
            #     new_y = cy - square_size
            #     new_w = square_size * 2
            #     new_h = square_size * 2
            #
            #     # --- OVERLAP CHECK ---
            #     for (rx, ry, rw, rh, rtag) in self.rectangles:
            #         if (rx < new_x + new_w and rx + rw > new_x and
            #                 ry < new_y + new_h and ry + rh > new_y):
            #             print("Cannot place tag: Overlaps with existing tag.")
            #             return
            #
            #     # Use tag_name_str here instead of self.active_tag_name
            #     self.rectangles.append((new_x, new_y, new_w, new_h, tag_name_str))
            #
            #     # Emit the string name
            #     self.manualTagAdded.emit(tag_name_str)
            #     self.update_display_from_memory()
            #
            #     self.save_rectangles()
            #     self.load_rectangles()
            #
            #     return

            if self.manual_add and self.manual_add.isChecked():
                if not self.active_tag_name:
                    print("No active tag selected.")
                    return

                    # Start drawing the selection box
                self.start_point = event.pos()
                self.end_point = event.pos()
                self.selecting = True
                self.selection_rect = QtCore.QRect()
                return
                # if not self.active_tag_name:
                #     print("No active tag selected.")
                #     return
                #
                # # --- Ensure we use the string name, not the widget object ---
                # tag_name_str = self.active_tag_name
                # if hasattr(tag_name_str, 'tag_name'):
                #     tag_name_str = tag_name_str.tag_name
                # else:
                #     tag_name_str = str(tag_name_str)
                # # -----------------------------------------------------------
                #
                # img_point = self.map_to_image_coordinates(event.pos())
                # cx, cy = img_point.x(), img_point.y()
                #
                # # Check boundaries
                # if not (0 <= cx < self.pixmap_original.width() and 0 <= cy < self.pixmap_original.height()):
                #     return
                #
                # # --- NEW: Attempt to detect the entire symbol at the click coordinate ---
                # detected_rect = self.detect_symbol_at_click(img_point)
                #
                # if detected_rect:
                #     new_x, new_y, new_w, new_h = detected_rect
                # else:
                #     # Fallback to the standard fixed-size box if click didn't hit a defined contour
                #     square_size = 20
                #     new_x = cx - square_size
                #     new_y = cy - square_size
                #     new_w = square_size * 2
                #     new_h = square_size * 2
                #
                # # --- OVERLAP CHECK ---
                # for (rx, ry, rw, rh, rtag) in self.rectangles:
                #     if (rx < new_x + new_w and rx + rw > new_x and
                #             ry < new_y + new_h and ry + rh > new_y):
                #         print("Cannot place tag: Overlaps with existing tag.")
                #         return
                #
                # self.rectangles.append((new_x, new_y, new_w, new_h, tag_name_str))
                #
                # # Emit the string name and trigger GUI redraw
                # self.manualTagAdded.emit(tag_name_str)
                # self.update_display_from_memory()
                #
                # self.save_rectangles()
                # self.load_rectangles()
                #
                # return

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

            is_remove_mode = (self.remove_cnt_btn and self.remove_cnt_btn.isChecked())

            if is_remove_mode:
                self.remove_symbol_at_click(self.map_to_image_coordinates(event.pos()))
                return

            if self.erase_tag_btn and self.erase_tag_btn.isChecked():
                pass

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

        if self.space_pressed:
            if self.last_pos is not None:
                # We are actively dragging
                self.setCursor(QtCore.Qt.ClosedHandCursor)
                delta = event.pos() - self.last_pos
                self.offset += delta
                self.last_pos = event.pos()
                self.updatePixmap()
            else:
                # We are just hovering while holding space
                self.setCursor(QtCore.Qt.OpenHandCursor)

            # CRITICAL: Return immediately so no other tool (Delete/Select) activates
            return

        is_remove_mode = (self.remove_cnt_btn and self.remove_cnt_btn.isChecked())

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

    def enterEvent(self, event):
        """Automatically grab focus when mouse enters the image area."""
        self.setFocus()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """Reset space pressed state if mouse leaves the widget to prevent getting stuck."""
        if self.space_pressed:
            self.space_pressed = False
            self.refresh_cursor()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:

            if self.space_pressed:
                self.setCursor(QtCore.Qt.OpenHandCursor)
                self.last_pos = None
                return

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
                if real_image_rect.width() > 10 and real_image_rect.height() > 10:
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
                    elif self.manual_add and self.manual_add.isChecked():
                        # ADD DIRECTLY AS A TAG (Colored box)
                        tag_name_str = self.active_tag_name
                        if hasattr(tag_name_str, 'tag_name'):
                            tag_name_str = tag_name_str.tag_name
                        else:
                            tag_name_str = str(tag_name_str)

                        new_x = real_image_rect.x()
                        new_y = real_image_rect.y()
                        new_w = real_image_rect.width()
                        new_h = real_image_rect.height()

                        self.rectangles.append((new_x, new_y, new_w, new_h, tag_name_str))
                        self.manualTagAdded.emit(tag_name_str)
                        self.update_display_from_memory()
                        self.save_rectangles()
                        self.load_rectangles()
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

    # def show_clean_image(self):
    #     """Reloads the original image and displays it without any annotations."""
    #     if self.original_img is None:
    #         return
    #
    #     # Convert the original OpenCV image to a QPixmap
    #     rgb_image = cv2.cvtColor(self.original_img, cv2.COLOR_BGR2RGB)
    #     h, w, ch = rgb_image.shape
    #     bytes_per_line = ch * w
    #     q_img = QtGui.QImage(rgb_image, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
    #     self.pixmap_original = QtGui.QPixmap.fromImage(q_img)
    #
    #     # Update the display
    #     self.updatePixmap()

    def apply_transparency_to_annotations(self):
        """Makes the regions defined by rectangles 25% opaque (75% transparent)."""
        if self.original_img is None:
            return

        # 1. Ensure rectangles are loaded
        if not hasattr(self, 'rectangles') or not self.rectangles:
            self.load_rectangles()

        # 2. Convert the original BGR image to RGBA (4 channels)
        # This adds an Alpha channel so we can handle transparency
        canvas_rgba = cv2.cvtColor(self.original_img, cv2.COLOR_BGR2RGBA)
        img_h, img_w = canvas_rgba.shape[:2]

        for (x, y, w, h, _) in self.rectangles:
            x1, y1 = max(0, x), max(0, y)
            x2, y2 = min(img_w, x + w), min(img_h, y + h)

            if x2 > x1 and y2 > y1:
                # Access the Alpha channel (index 3) for this specific region
                # Set it to 64 (roughly 25% of 255)
                # 0 is fully invisible, 255 is fully solid
                canvas_rgba[y1:y2, x1:x2, 3] = 64

                # 3. Convert to QImage using the RGBA8888 format
        h, w, ch = canvas_rgba.shape
        bytes_per_line = ch * w  # ch will be 4

        # We create the QImage. Note: .copy() is important to avoid memory issues
        q_img = QtGui.QImage(
            canvas_rgba.data,
            w, h,
            bytes_per_line,
            QtGui.QImage.Format_RGBA8888
        ).copy()

        self.pixmap_original = QtGui.QPixmap.fromImage(q_img)
        self.updatePixmap()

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
        self.frame_22 = HoverSidebar(self.frame_20)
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

        self.manual_cnt_this_sheet_btn.toggled.connect(self.on_manual_sheet_toggled)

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

        # self.drop_area_box = QtWidgets.QComboBox(self.frame_41)
        # sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        # sizePolicy.setHorizontalStretch(0)
        # sizePolicy.setVerticalStretch(0)
        # sizePolicy.setHeightForWidth(self.drop_area_box.sizePolicy().hasHeightForWidth())
        # self.drop_area_box.setSizePolicy(sizePolicy)
        # font = QtGui.QFont()
        # font.setFamily("Segoe UI Semibold")
        # font.setBold(True)
        # font.setWeight(75)
        # self.drop_area_box.setFont(font)
        # self.drop_area_box.setLayoutDirection(QtCore.Qt.LeftToRight)
        # self.drop_area_box.setStyleSheet("QComboBox::down-arrow {\n"
        #                                  "    image: none;\n"
        #                                  "}\n"
        #                                  "\n"
        #                                  "QComboBox::drop-down {\n"
        #                                  "    width: 0px;  /* removes space for the arrow */\n"
        #                                  "    border: none;\n"
        #                                  "    background-color: #1F2937;\n"
        #                                  "    color: white;\n"
        #                                  "}\n"
        #                                  "\n"
        #                                  "QComboBox {\n"
        #                                  "    padding: 7px;\n"
        #                                  "    padding-right: 5px; /* tighten space after removing arrow */\n"
        #                                  "    padding-left: 9px;\n"
        #                                  "    border: 2px solid #374151;\n"
        #                                  "    border-radius: 10px;  /* optional for rounded corners */\n"
        #                                  "    background-color: #1F2937;\n"
        #                                  "    color: white;\n"
        #                                  "    qproperty-alignment: \'AlignCenter\';\n"
        #                                  "};\n"
        #                                  "\n"
        #                                  "QComboBox QAbstractItemView {\n"
        #                                  "    text-align: center;  /* centers items in the dropdown */\n"
        #                                  "    background-color: #1F2937;\n"
        #                                  "    color: white;\n"
        #                                  "    selection-color: white;\n"
        #                                  "}")
        # self.drop_area_box.setObjectName("drop_area_box")
        # self.drop_area_box.addItem("")
        # self.drop_area_box.addItem("")
        # self.drop_area_box.addItem("")
        # self.drop_area_box.addItem("")
        # self.verticalLayout_33.addWidget(self.drop_area_box)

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

        self.filter_group_box = QtWidgets.QComboBox(self.frame_41)
        self.filter_group_box.setSizePolicy(sizePolicy)
        self.filter_group_box.setFont(font)
        self.filter_group_box.setLayoutDirection(QtCore.Qt.LeftToRight)
        # Applying the exact same stylesheet as the previous combo boxes
        self.filter_group_box.setStyleSheet(self.drop_down_box.styleSheet())
        self.filter_group_box.setObjectName("filter_group_box")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.filter_group_box.addItem("")
        self.verticalLayout_33.addWidget(self.filter_group_box)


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

        # self.pre_cret_tag_btn = QtWidgets.QCheckBox(self.frame_48)
        # self.pre_cret_tag_btn.setStyleSheet("border: 0;")
        # self.pre_cret_tag_btn.setObjectName("pre_cret_tag_btn")
        # self.horizontalLayout_27.addWidget(self.pre_cret_tag_btn)
        #
        # self.pre_cret_tag_btn.toggled.connect(self.on_pre_create_tag_toggled)

        self.pre_cret_tag_btn = QtWidgets.QPushButton("+", self.frame_48)

        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.pre_cret_tag_btn.sizePolicy().hasHeightForWidth())
        self.pre_cret_tag_btn.setSizePolicy(sizePolicy)

        # Make it perfectly square
        self.pre_cret_tag_btn.setFixedSize(25, 22)

        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        font.setPointSize(14)  # Bigger for visibility
        font.setBold(True)
        self.pre_cret_tag_btn.setFont(font)

        self.pre_cret_tag_btn.setStyleSheet("""
            QPushButton {
                background-color: #eee;
                color: #FFFFFF;
                border: 1px solid #505055;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:pressed {
                background-color: #2E2E31;
            }
        """)

        icon18 = QtGui.QIcon()
        icon18.addPixmap(QtGui.QPixmap(resource_path("icons/plus.png")), QtGui.QIcon.Normal, QtGui.QIcon.Off)

        self.pre_cret_tag_btn.setIcon(icon18)
        self.pre_cret_tag_btn.setIconSize(QtCore.QSize(20, 20))
        self.pre_cret_tag_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.horizontalLayout_27.addWidget(self.pre_cret_tag_btn)

        self.pre_cret_tag_btn.clicked.connect(self.on_pre_create_tag_clicked)

        self.verticalLayout_33.addWidget(self.frame_48)

        self.frame_checksheet = QtWidgets.QFrame(self.frame_41)
        self.frame_checksheet.setStyleSheet(
            "background-color: #1F2937; border: 2px solid #374151; border-radius: 10px;")
        self.frame_checksheet.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_checksheet.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_checksheet.setObjectName("frame_checksheet")
        self.horizontalLayout_checksheet = QtWidgets.QHBoxLayout(self.frame_checksheet)
        self.check_sheet_btn = QtWidgets.QPushButton("Check Sheet", self.frame_checksheet)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.check_sheet_btn.setFont(font)
        self.check_sheet_btn.setStyleSheet("color: white; border: 0; padding: 5px;")
        self.check_sheet_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.horizontalLayout_checksheet.addWidget(self.check_sheet_btn)
        self.verticalLayout_33.addWidget(self.frame_checksheet)

#         self.frame_49 = QtWidgets.QFrame(self.frame_41)
#         self.frame_49.setStyleSheet("background-color: #1F2937;\n"
# "border: 2px solid #374151;\n"
# "border-radius: 10px;")
#         self.frame_49.setFrameShape(QtWidgets.QFrame.StyledPanel)
#         self.frame_49.setFrameShadow(QtWidgets.QFrame.Raised)
#         self.frame_49.setObjectName("frame_49")
#         self.horizontalLayout_28 = QtWidgets.QHBoxLayout(self.frame_49)
#         self.horizontalLayout_28.setObjectName("horizontalLayout_28")
#         self.label_46 = QtWidgets.QLabel(self.frame_49)
#         sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
#         sizePolicy.setHorizontalStretch(1)
#         sizePolicy.setVerticalStretch(0)
#         sizePolicy.setHeightForWidth(self.label_46.sizePolicy().hasHeightForWidth())
#         self.label_46.setSizePolicy(sizePolicy)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_46.setFont(font)
#         self.label_46.setStyleSheet("border: 0;\n"
# "color: white;")
#         self.label_46.setObjectName("label_46")
#         self.horizontalLayout_28.addWidget(self.label_46)
#         self.auto_cret_tag_btn = QtWidgets.QCheckBox(self.frame_49)
#         self.auto_cret_tag_btn.setStyleSheet("border: 0;")
#         self.auto_cret_tag_btn.setObjectName("auto_cret_tag_btn")
#         self.horizontalLayout_28.addWidget(self.auto_cret_tag_btn)
#         self.verticalLayout_33.addWidget(self.frame_49)

        self.frame_erase = QtWidgets.QFrame(self.frame_41)
        self.frame_erase.setStyleSheet("background-color: #1F2937; border: 2px solid #374151; border-radius: 10px;")
        self.frame_erase.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_erase.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_erase.setObjectName("frame_erase")
        self.horizontalLayout_erase = QtWidgets.QHBoxLayout(self.frame_erase)
        self.horizontalLayout_erase.setObjectName("horizontalLayout_erase")

        self.label_erase_tag = QtWidgets.QLabel(self.frame_erase)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        self.label_erase_tag.setSizePolicy(sizePolicy)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.label_erase_tag.setFont(font)
        self.label_erase_tag.setStyleSheet("border: 0; color: white;")
        self.label_erase_tag.setObjectName("label_erase_tag")
        self.horizontalLayout_erase.addWidget(self.label_erase_tag)

        self.erase_tag_btn = AnimatedToggle(self.frame_erase)
        self.erase_tag_btn.setObjectName("erase_tag_btn")
        self.horizontalLayout_erase.addWidget(self.erase_tag_btn)

        self.erase_tag_btn.toggled.connect(self.handle_erase_toggle)

        self.verticalLayout_33.addWidget(self.frame_erase)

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

        # self.background_btn = QtWidgets.QCheckBox(self.frame_46)
        # self.background_btn.setStyleSheet("border: 0;")
        # self.background_btn.setObjectName("background_btn")
        # self.background_btn.toggled.connect(
        #     lambda checked: self.remove_bg_btn_toggled(
        #         checked,
        #         image_path=utils.Path.original,
        #         output_path=utils.Path.background
        #     )
        # )

        # 1. Change QCheckBox to QPushButton
        self.background_btn = AnimatedToggle(self.frame_46)

        # 2. Add object name and styling (border 0 isn't strictly needed anymore but won't hurt)
        self.background_btn.setObjectName("background_btn")

        # 3. Your existing logic works exactly the same!
        # self.background_btn.toggled.connect(
        #     lambda checked: self.remove_bg_btn_toggled(
        #         checked,
        #         image_path=utils.Path.original,
        #         output_path=utils.Path.background
        #     )
        # )

        # self.background_btn.toggled.connect(
        #     lambda checked:
        #         self.remove_bg_btn_toggled(
        #             checked,
        #             image_path=utils.Path.original,
        #             output_path=utils.Path.background
        #     ) if checked else self.restore_original_image()
        # )

        self.background_btn.toggled.connect(self.on_background_toggle_changed)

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
        # self.missed_cnt_btn.toggled.connect(self.check_missed_mode_requirements)
        # self.manual_cnt_btn.toggled.connect(self.check_missed_mode_requirements)

        self.missed_cnt_btn.toggled.connect(self.check_missed_mode_requirements)
        self.manual_cnt_btn.toggled.connect(self.on_manual_count_toggled)
        self.manl_cnt_selection_btn.toggled.connect(self.on_make_selection_toggled)

        # self.remove_cnt_btn.toggled.connect()

#         self.widget_2 = QtWidgets.QWidget(self.frame_41)
#         self.widget_2.setStyleSheet("background-color: #1F2937;\n"
# "border: 2px solid #374151;\n"
# "border-radius: 10px;")
#         self.widget_2.setObjectName("widget_2")
#         self.horizontalLayout_24 = QtWidgets.QHBoxLayout(self.widget_2)
#         self.horizontalLayout_24.setContentsMargins(9, -1, -1, -1)
#         self.horizontalLayout_24.setSpacing(6)
#         self.horizontalLayout_24.setObjectName("horizontalLayout_24")
#         self.frame_44 = QtWidgets.QFrame(self.widget_2)
#         sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
#         sizePolicy.setHorizontalStretch(1)
#         sizePolicy.setVerticalStretch(0)
#         sizePolicy.setHeightForWidth(self.frame_44.sizePolicy().hasHeightForWidth())
#         self.frame_44.setSizePolicy(sizePolicy)
#         self.frame_44.setStyleSheet("border: 0;")
#         self.frame_44.setFrameShape(QtWidgets.QFrame.StyledPanel)
#         self.frame_44.setFrameShadow(QtWidgets.QFrame.Raised)
#         self.frame_44.setObjectName("frame_44")
#         self.verticalLayout_31 = QtWidgets.QVBoxLayout(self.frame_44)
#         self.verticalLayout_31.setContentsMargins(0, 0, 0, 0)
#         self.verticalLayout_31.setSpacing(10)
#         self.verticalLayout_31.setObjectName("verticalLayout_31")
#         self.label_39 = QtWidgets.QLabel(self.frame_44)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_39.setFont(font)
#         self.label_39.setStyleSheet("color: white;")
#         self.label_39.setObjectName("label_39")
#         self.verticalLayout_31.addWidget(self.label_39)
#         self.label_40 = QtWidgets.QLabel(self.frame_44)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_40.setFont(font)
#         self.label_40.setStyleSheet("color: white;")
#         self.label_40.setObjectName("label_40")
#         self.verticalLayout_31.addWidget(self.label_40)
#         self.label_41 = QtWidgets.QLabel(self.frame_44)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_41.setFont(font)
#         self.label_41.setStyleSheet("color: white;")
#         self.label_41.setObjectName("label_41")
#         self.verticalLayout_31.addWidget(self.label_41)
#         self.label_42 = QtWidgets.QLabel(self.frame_44)
#         font = QtGui.QFont()
#         font.setFamily("Segoe UI Variable Display Semib")
#         font.setBold(True)
#         font.setWeight(75)
#         self.label_42.setFont(font)
#         self.label_42.setStyleSheet("color: white;")
#         self.label_42.setObjectName("label_42")
#         self.verticalLayout_31.addWidget(self.label_42)
#         self.horizontalLayout_24.addWidget(self.frame_44)
        # self.frame_45 = QtWidgets.QFrame(self.widget_2)
        # sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)
        # sizePolicy.setHorizontalStretch(0)
        # sizePolicy.setVerticalStretch(0)
        # sizePolicy.setHeightForWidth(self.frame_45.sizePolicy().hasHeightForWidth())
        # self.frame_45.setSizePolicy(sizePolicy)
        # self.frame_45.setStyleSheet("border: 0;")
        # self.frame_45.setFrameShape(QtWidgets.QFrame.StyledPanel)
        # self.frame_45.setFrameShadow(QtWidgets.QFrame.Raised)
        # self.frame_45.setObjectName("frame_45")
        # self.verticalLayout_32 = QtWidgets.QVBoxLayout(self.frame_45)
        # self.verticalLayout_32.setContentsMargins(0, 0, 0, 0)
        # self.verticalLayout_32.setSpacing(10)
        # self.verticalLayout_32.setObjectName("verticalLayout_32")
        # self.auto_cnt_btn = QtWidgets.QCheckBox(self.frame_45)
        # self.auto_cnt_btn.setObjectName("auto_cnt_btn")
        # self.verticalLayout_32.addWidget(self.auto_cnt_btn)

        # self.auto_cnt_btn.toggled.connect(
        #     lambda checked: checked
        #                     and self.save_auto_count_region()
        # )

        # self.auto_cnt_this_sheet_btn = QtWidgets.QCheckBox(self.frame_45)
        # self.auto_cnt_this_sheet_btn.setObjectName("auto_cnt_this_sheet_btn")
        # self.verticalLayout_32.addWidget(self.auto_cnt_this_sheet_btn)
        # self.auto_cnt_ent_draw_btn = QtWidgets.QCheckBox(self.frame_45)
        # self.auto_cnt_ent_draw_btn.setObjectName("auto_cnt_ent_draw_btn")
        # self.verticalLayout_32.addWidget(self.auto_cnt_ent_draw_btn)
        # self.auto_cnt_select_sheet_btn = QtWidgets.QCheckBox(self.frame_45)
        # self.auto_cnt_select_sheet_btn.setObjectName("auto_cnt_select_sheet_btn")
        # self.verticalLayout_32.addWidget(self.auto_cnt_select_sheet_btn)
        # self.horizontalLayout_24.addWidget(self.frame_45)
        # self.verticalLayout_33.addWidget(self.widget_2)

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
        self.sort_all_btn = QtWidgets.QPushButton(self.frame_57)
        font = QtGui.QFont()
        font.setFamily("Segoe UI Variable Display Semib")
        font.setBold(True)
        font.setWeight(75)
        self.sort_all_btn.setFont(font)
        self.sort_all_btn.setStyleSheet(
            "background-color: #1F2937;\n"
            "border: 2px solid #374151;\n"
            "border-radius: 7px;\n"
            "color: white;\n"
            "padding: 5px;"
        )
        self.sort_all_btn.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.sort_all_btn.setObjectName("sort_all_btn")
        self.sort_all_btn.clicked.connect(self.sort_all_tags)
        self.verticalLayout_37.addWidget(self.sort_all_btn)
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
        self.auto_cnt_btn = None
        self.main_img = MovableZoomableSelectableImage(
            utils.Path.original,
            None,
            self.manl_cnt_selection_btn, # add new self.manual_cnt_btn for manual selection
            self.manual_cnt_btn,
            self.auto_cnt_btn,
            self.manual_cnt_this_sheet_btn,
            self.erase_tag_btn,
            self.missed_cnt_btn,
            self.remove_cnt_btn,
            self.manual_cnt_ent_draw_btn,  # <--- PASS HERE
            self.manl_cnt_select_sheet_btn
        )
        self.main_img.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.main_img.setObjectName("main_img")

        self.manual_cnt_this_sheet_btn.toggled.connect(self.on_manual_sheet_toggled)
        self.manual_cnt_ent_draw_btn.toggled.connect(self.on_manual_sheet_toggled)
        self.manl_cnt_select_sheet_btn.toggled.connect(self.on_manual_sheet_toggled)

        self.drop_down_box.currentIndexChanged.connect(self.on_group_dropdown_changed)
        self.filter_group_box.currentIndexChanged.connect(self.on_filter_group_changed)

        self.main_img.selectionChanged.connect(self.on_selection_changed)
        self.main_img.missedSymbolAdded.connect(self.handle_missed_symbol_click)
        self.main_img.symbolRemoved.connect(self.decrease_tag_count)
        # self.main_img.searchAreaSelected.connect(self.process_crop_selection)
        # self.drop_area_box.currentIndexChanged.connect(self.handle_drop_area_change)
        self.main_img.manualTagAdded.connect(self.update_tag_count_from_manual)

        self.check_sheet_btn.clicked.connect(self.open_check_sheet)

        # In setupUi:
        self.remove_cnt_btn.toggled.connect(self.on_remove_cnt_toggled)

        self.verticalLayout_47.addWidget(self.main_img)
        self.horizontalLayout_33.addWidget(self.main_img_win)
        self.page_sidebar = HoverSidebar(self.frame_50)
        self.page_sidebar.collapsed_width = 10
        self.page_sidebar.setFixedWidth(10)
        self.page_sidebar.setStyleSheet("background-color: #111828; border-left: 1px solid #0E373D;")

        self.page_sidebar_scroll = QtWidgets.QScrollArea(self.page_sidebar)
        self.page_sidebar_scroll.setWidgetResizable(True)
        self.page_sidebar_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.page_sidebar_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.page_sidebar_scroll.setStyleSheet("border: 0; background: transparent;")

        self.page_sidebar_widget = QtWidgets.QWidget()
        self.page_sidebar_layout = QtWidgets.QVBoxLayout(self.page_sidebar_widget)
        self.page_sidebar_layout.setContentsMargins(4, 10, 4, 10)
        self.page_sidebar_layout.setSpacing(6)
        self.page_sidebar_scroll.setWidget(self.page_sidebar_widget)

        sidebar_container_layout = QtWidgets.QVBoxLayout(self.page_sidebar)
        sidebar_container_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_container_layout.addWidget(self.page_sidebar_scroll)

        self.horizontalLayout_33.addWidget(self.page_sidebar)
        self.verticalLayout_34.addWidget(self.frame_50)
        self.horizontalLayout_18.addWidget(self.frame_26)
        self.stackedWidget.addWidget(self.page_6)
        self.horizontalLayout.addWidget(self.stackedWidget)
        MainWindow.setCentralWidget(self.centralwidget)
        self.retranslateUi(MainWindow)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    def on_background_toggle_changed(self, checked):
        """Triggers page-specific background removal or restoration based on toggle state."""
        page_idx = getattr(self.main_img, 'current_page_index', 0)
        page_path = (self.pdf_page_paths[page_idx]
                     if hasattr(self, 'pdf_page_paths') and self.pdf_page_paths and page_idx < len(self.pdf_page_paths)
                     else utils.Path.original)

        os.makedirs("./output", exist_ok=True)
        bg_output_path = f"./output/bg_removed_page_{page_idx}.png"

        if checked:
            self.remove_bg_btn_toggled(True, page_path, bg_output_path)
        else:
            self.restore_original_image()

    def sort_all_tags(self):
        layout = self.verticalLayout_38
        tag_widgets = []
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                tag_widgets.append(widget)

        # Sort tags alphabetically by name (case-insensitive)
        tag_widgets.sort(key=lambda w: w.tag_name.lower())

        # Re-insert sorted widgets into layout
        for index, widget in enumerate(tag_widgets):
            layout.removeWidget(widget)
            layout.insertWidget(index, widget)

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

    def open_check_sheet(self):
        # 1. Gather data
        all_rects = self.main_img.rectangles
        try:
            if not all_rects:
                QtWidgets.QMessageBox.information(self, "Info", "No symbols have been detected yet.")
                return
        except:
            return

        grouped_rects = {}
        for rect in all_rects:
            tag_name = str(rect[4]).strip()  # FIX: Strip whitespace
            if tag_name not in grouped_rects:
                grouped_rects[tag_name] = []
            grouped_rects[tag_name].append(rect)

        tag_widgets = {}
        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                tag_widgets[str(widget.tag_name).strip()] = widget  # FIX: Strip whitespace

        dialog_data = {}
        for tag_name, rects in grouped_rects.items():
            widget = tag_widgets.get(tag_name)
            template_path = ""
            if widget and widget.image_paths:
                template_path = widget.image_paths[-1]  # Grabs the latest recorded image path
            dialog_data[tag_name] = {'template': template_path, 'rects': rects}

        # 2. Create and show dialog
        dialog = CheckSheetDialog(self.centralwidget)
        full_image_pixmap = self.main_img.pixmap_original
        dialog.populate_data(dialog_data, full_image_pixmap)

        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            deleted_items = dialog.get_deleted_items()
            if not deleted_items:
                return

            # 3. Process deletions
            initial_count = len(self.main_img.rectangles)
            deleted_set = set(deleted_items)
            self.main_img.rectangles = [r for r in self.main_img.rectangles if r not in deleted_set]

            if len(self.main_img.rectangles) < initial_count:
                print(f"Deleted {len(deleted_items)} items from Check Sheet.")
                self.main_img.save_rectangles()
                self.main_img.update_display_from_memory()
                remaining_tags = set(str(r[4]).strip() for r in self.main_img.rectangles)

                widgets_to_delete = []
                # Identify widgets in the sidebar that are no longer in the remaining_tags set
                for i in range(self.verticalLayout_38.count()):
                    item = self.verticalLayout_38.itemAt(i)
                    widget = item.widget()
                    if isinstance(widget, DraggableTagWidget):
                        if str(widget.tag_name).strip() not in remaining_tags:
                            widgets_to_delete.append(widget)

                # Execute the delete logic for each 0-count tag
                for widget in widgets_to_delete:
                    print(f"Auto-removing tag with 0 count: {widget.tag_name}")
                    self.perform_delete_tag(widget)
                self.refresh_all_tag_counts()

    def refresh_all_tag_counts(self):
        counts = {}
        for r in self.main_img.rectangles:
            tag_name = r[4]
            counts[tag_name] = counts.get(tag_name, 0) + 1

        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                new_count = counts.get(widget.tag_name, 0)
                widget.update_count(new_count)

    # def restore_original_image(self):
    #     global bg_removed
    #     bg_removed = 0
    #     # 1. Update the base image back to original
    #     # This resets the background but also clears the rectangles list in memory
    #     self.main_img.update_image(utils.Path.original)
    #     # 2. Reload the rectangles from the rectangles.json file
    #     self.main_img.load_rectangles()
    #     # 3. Redraw the loaded rectangles onto the original image
    #     self.main_img.update_display_from_memory()
    #     print("Original image and symbols restored.")

    def restore_original_image(self):
        """Restores the original clean page image for the current page."""
        global bg_removed
        bg_removed = 0

        page_idx = getattr(self.main_img, 'current_page_index', 0)
        page_path = (self.pdf_page_paths[page_idx]
                     if hasattr(self, 'pdf_page_paths') and self.pdf_page_paths and page_idx < len(self.pdf_page_paths)
                     else utils.Path.original)

        self.main_img.update_image(page_path)
        self.main_img.load_rectangles()
        self.main_img.update_display_from_memory()
        print(f"Original image and symbols restored for page {page_idx + 1}.")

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

    def handle_erase_toggle(self, checked):
        """Blurs annotations when toggled ON, restores them when toggled OFF."""
        if checked:
            # When toggled ON, blur the areas where rectangles are
            self.main_img.apply_transparency_to_annotations()
            print("Annotations have been blurred.")
        else:
            # When toggled OFF, reload and redraw normally
            self.main_img.load_rectangles()
            self.main_img.update_display_from_memory()
            print("Annotations have been restored.")

    def on_manual_sheet_toggled(self, checked):
        if checked:
            # 1. Preserve the currently active tag before turning off other buttons
            preserved_tag = self.current_active_tag

            if self.remove_cnt_btn.isChecked():
                self.remove_cnt_btn.setChecked(False)

            # Turn off other buttons
            # if self.missed_cnt_btn.isChecked(): self.missed_cnt_btn.setChecked(False)
            # if hasattr(self, 'manual_cnt_btn') and self.manual_cnt_btn.isChecked(): self.manual_cnt_btn.setChecked(False)
            # if hasattr(self, 'manl_cnt_selection_btn') and self.manl_cnt_selection_btn.isChecked(): self.manl_cnt_selection_btn.setChecked(False)
            # if hasattr(self, 'manual_add') and self.manual_add and self.manual_add.isChecked(): self.manual_add.setChecked(False)

            # 2. Restore the tag if it was lost during the uncheck process
            if preserved_tag:
                self.set_active_tag(preserved_tag)

            # Find tags validation
            layout = self.verticalLayout_38
            valid_tags =[]
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item.widget() and isinstance(item.widget(), DraggableTagWidget):
                    valid_tags.append(item.widget())

            if not valid_tags:
                print('Please Create a Tag First')
                self.manual_cnt_this_sheet_btn.setChecked(False)
                return

            # AUTO-SELECT Logic: If nothing is selected, select the last one
            if not self.current_active_tag:
                last_tag = valid_tags[0]
                self.set_active_tag(last_tag)
        else:
            # Deselect only if everything is off
            any_active = (self.missed_cnt_btn.isChecked() or
                          (hasattr(self, 'manual_cnt_btn') and self.manual_cnt_btn.isChecked()) or
                          (hasattr(self, 'manl_cnt_selection_btn') and self.manl_cnt_selection_btn.isChecked()) or
                          (hasattr(self, 'manual_add') and self.manual_add and self.manual_add.isChecked()))
            if not any_active:
                self.deselect_all_tags()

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
                # FIX: Add .strip() to ensure no hidden spaces cause a mismatch
                if str(widget.tag_name).strip() == str(tag_name).strip():
                    current_val = int(widget.count_label.text())
                    new_val = current_val + 1

                    # FIX: Use update_count() instead of setText()
                    # This safely updates the internal self.count variable AND flashes green!
                    widget.update_count(new_val)

                    print(f"✅ Manual Tag Added: Updated count for '{tag_name}' to {new_val}")
                    break

    def get_existing_tag_names(self):
        """Returns a set of all current lowercased tag names."""
        layout = self.verticalLayout_38
        names = set()
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                names.add(widget.tag_name.strip().lower())
        return names

    def get_unique_tag_name(self, base_prefix="Tag"):
        """Generates a tag name that is guaranteed not to duplicate any existing tag."""
        existing_names = self.get_existing_tag_names()
        count = 1
        while f"{base_prefix} {count}".lower() in existing_names:
            count += 1
        return f"{base_prefix} {count}"

    # def on_pre_create_tag_clicked(self):
    #     """
    #     Creates a new tag when the button is clicked.
    #     """
    #     global name
    #     name += 1
    #     new_tag_name = f"Tag {name}"
    #     layout = self.verticalLayout_38
    #
    #     # 1. Calculate a unique name based on existing tags
    #     existing_count = 0
    #     for i in range(layout.count()):
    #         item = layout.itemAt(i)
    #         if item.widget() and isinstance(item.widget(), DraggableTagWidget):
    #             existing_count += 1
    #
    #     new_tag_name = f"Tag {existing_count + 1}"
    #
    #     selected_group = self.drop_down_box.currentText()
    #     if selected_group == "Select Group":
    #         selected_group = None
    #
    #     # 2. Create the new Tag Widget
    #     self.add_tag_frame(
    #         None,
    #         tag_name=new_tag_name,
    #         count=0,
    #         label_text="Count",
    #         group_name=selected_group
    #     )

    def on_pre_create_tag_clicked(self):
        """
        Creates a new tag when the button is clicked.
        """
        new_tag_name = self.get_unique_tag_name("Tag")

        selected_group = self.drop_down_box.currentText()
        if selected_group == "Select Group":
            selected_group = None

        # Create the new Tag Widget
        self.add_tag_frame(
            None,
            tag_name=new_tag_name,
            count=0,
            label_text="Count",
            group_name=selected_group
        )

    # def handle_drop_area_change(self):
    #     selected_text = self.drop_area_box.currentText()
    #
    #     if selected_text == "New Search Area":
    #         # Change cursor and enable selection mode on the image
    #         self.main_img.start_selection_mode()
    #         print("Please select an area on the image.")
    #
    #     elif selected_text == "Clear Area":
    #         # Reset offsets to 0 (search whole image)
    #         self.main_img.current_search_offset_x = 0
    #         self.main_img.current_search_offset_y = 0
    #         utils.Path.search_area = ''
    #         print("Search area cleared (Whole image selected).")

    def on_group_dropdown_changed(self):
        """Updates the group of the currently selected active tag when the dropdown changes."""
        if hasattr(self, 'current_active_tag') and self.current_active_tag:
            selected_group = self.drop_down_box.currentText()
            if selected_group == "Select Group":
                self.current_active_tag.set_group(None)
            else:
                self.current_active_tag.set_group(selected_group)

    def on_filter_group_changed(self):
        """Hides or shows tag widgets in the scroll area based on the selected filter group."""
        selected_filter = self.filter_group_box.currentText()
        layout = self.verticalLayout_38

        # Loop through all items in the tag layout
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()

            # Verify it is a Tag Widget
            if isinstance(widget, DraggableTagWidget):
                # If "Show Group (All)" is selected, make sure everything is visible
                if selected_filter == "Show Group (All)":
                    widget.show()
                else:
                    # Otherwise, check if the widget's group matches the filter
                    # Note: widgets without a group have self.group_name = None
                    if hasattr(widget, 'group_name') and widget.group_name == selected_filter:
                        widget.show()
                    else:
                        widget.hide()

    # def process_crop_selection(self, x, y, w, h):
    #     """
    #     Receives the coordinates immediately after user finishes drawing the box.
    #     """
    #     print(f"Selected Area: x={x}, y={y}, w={w}, h={h}")
    #
    #     # 1. Load the full background image
    #     # Assuming you have the path stored somewhere
    #     if self.main_img.original_img is None:
    #         return
    #     original_img = self.main_img.original_img.copy()
    #     # original_img = cv2.imread(utils.Path.background)
    #
    #     # 2. Crop the image using numpy slicing [y:y+h, x:x+w]
    #     cropped_img = original_img[y:y + h, x:x + w]
    #
    #     # 3. Save the cropped image to the path your auto_count uses
    #     cv2.imwrite('./output/search_area.png', cropped_img)
    #     utils.Path.search_area = './output/search_area.png'
    #     print("Cropped image saved.")
    #
    #     # Optional: Reset dropdown to "Current Area" so user knows selection is done
    #     index = self.drop_area_box.findText("Current Area")
    #     if index >= 0:
    #         self.drop_area_box.setCurrentIndex(index)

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

    def on_manual_count_toggled(self, checked):
        if checked:
            self.reset_search_area_logic()
        if checked and hasattr(self, 'manl_cnt_selection_btn'):
            self.manl_cnt_selection_btn.setChecked(False)
        self.check_missed_mode_requirements(checked)
        if self.remove_cnt_btn.isChecked():
            self.remove_cnt_btn.setChecked(False)

    def on_make_selection_toggled(self, checked):
        if checked:
            self.reset_search_area_logic()
        if checked and hasattr(self, 'manual_cnt_btn'):
            self.manual_cnt_btn.setChecked(False)
        self.check_missed_mode_requirements(checked)
        if self.remove_cnt_btn.isChecked():
            self.remove_cnt_btn.setChecked(False)

    def check_missed_mode_requirements(self, checked):
        """
        Connected to:
        - self.missed_cnt_btn.toggled
        - self.manual_cnt_btn.toggled
        - self.manl_cnt_selection_btn.toggled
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
                self.missed_cnt_btn.setChecked(False)
                if hasattr(self, 'manual_cnt_btn') and self.manual_cnt_btn:
                    self.manual_cnt_btn.setChecked(False)
                if hasattr(self, 'manl_cnt_selection_btn') and self.manl_cnt_selection_btn:
                    self.manl_cnt_selection_btn.setChecked(False)
                if hasattr(self, 'manual_add') and self.manual_add:
                    self.manual_add.setChecked(False)
                return

            # 2. Select the last valid tag if none is currently active
            if not self.current_active_tag:
                last_tag = valid_tags[-1]
                self.set_active_tag(last_tag)

        else:
            # Button Turned OFF: Deselect everything ONLY if all tagging modes are off

            # --- FIX START: Check ALL buttons, including the Selection Sheet button ---
            missed_on = self.missed_cnt_btn.isChecked()
            manual_on = self.manual_cnt_btn.isChecked() if hasattr(self,
                                                                   'manual_cnt_btn') and self.manual_cnt_btn else False
            selection_on = self.manl_cnt_selection_btn.isChecked() if hasattr(self,
                                                                              'manl_cnt_selection_btn') and self.manl_cnt_selection_btn else False
            sheet_on = (
                    (hasattr(self,
                             'manual_cnt_this_sheet_btn') and self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked()) or
                    (hasattr(self,
                             'manl_cnt_select_sheet_btn') and self.manl_cnt_select_sheet_btn and self.manl_cnt_select_sheet_btn.isChecked()) or
                    (hasattr(self,
                             'manual_cnt_ent_draw_btn') and self.manual_cnt_ent_draw_btn and self.manual_cnt_ent_draw_btn.isChecked())
            )

            circle_on = False
            if hasattr(self, 'manual_add') and self.manual_add:
                circle_on = self.manual_add.isChecked()

            # Only deselect if NO tagging mode is active
            if not missed_on and not manual_on and not selection_on and not circle_on and not sheet_on:
                self.deselect_all_tags()
            # --- FIX END ---

    # def set_active_tag(self, tag_widget):
    #     """
    #     Connected to: tag_widget.on_selected
    #     """
    #     # CONSTRAINT 1: Check if a relevant mode is active
    #     is_missed_mode = self.missed_cnt_btn.isChecked()
    #     is_manual_mode = self.manual_cnt_btn.isChecked() if hasattr(self, 'manual_cnt_btn') else False
    #     is_selection_mode = self.manl_cnt_selection_btn.isChecked() if hasattr(self,
    #                                                                            'manl_cnt_selection_btn') else False
    #     is_sheet_mode = self.manual_cnt_this_sheet_btn.isChecked() if hasattr(self,
    #                                                                           'manual_cnt_this_sheet_btn') else False
    #
    #     is_circle_mode = False
    #     if hasattr(self, 'manual_add') and self.manual_add:
    #         is_circle_mode = self.manual_add.isChecked()
    #
    #     if not is_missed_mode and not is_manual_mode and not is_selection_mode and not is_circle_mode and not is_sheet_mode:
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
    #             if widget is tag_widget:
    #                 widget.set_active(True)
    #             else:
    #                 widget.set_active(False)
    #
    #     # Sync the dropdown menu with the active tag's group without recursively triggering signal
    #     group_to_select = tag_widget.group_name if hasattr(tag_widget,
    #                                                        'group_name') and tag_widget.group_name else "Select Group"
    #     index = self.drop_down_box.findText(group_to_select)
    #     if index >= 0:
    #         self.drop_down_box.blockSignals(True)
    #         self.drop_down_box.setCurrentIndex(index)
    #         self.drop_down_box.blockSignals(False)

    def set_active_tag(self, tag_widget):
        is_missed_mode = self.missed_cnt_btn.isChecked()
        is_manual_mode = self.manual_cnt_btn.isChecked() if hasattr(self, 'manual_cnt_btn') else False
        is_selection_mode = self.manl_cnt_selection_btn.isChecked() if hasattr(self,
                                                                               'manl_cnt_selection_btn') else False

        # Check all three sheet scope buttons
        is_sheet_mode = (
                (self.manual_cnt_this_sheet_btn and self.manual_cnt_this_sheet_btn.isChecked()) or
                (self.manl_cnt_select_sheet_btn and self.manl_cnt_select_sheet_btn.isChecked()) or
                (self.manual_cnt_ent_draw_btn and self.manual_cnt_ent_draw_btn.isChecked())
        )

        is_circle_mode = False
        if hasattr(self, 'manual_add') and self.manual_add:
            is_circle_mode = self.manual_add.isChecked()

        if not is_missed_mode and not is_manual_mode and not is_selection_mode and not is_circle_mode and not is_sheet_mode:
            return

        self.current_active_tag = tag_widget
        self.main_img.active_tag_name = tag_widget.tag_name

        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                widget.set_active(widget is tag_widget)

        group_to_select = tag_widget.group_name if hasattr(tag_widget,
                                                           'group_name') and tag_widget.group_name else "Select Group"
        index = self.drop_down_box.findText(group_to_select)
        if index >= 0:
            self.drop_down_box.blockSignals(True)
            self.drop_down_box.setCurrentIndex(index)
            self.drop_down_box.blockSignals(False)

    def on_selection_changed(self, rect):
        # 1. Check if ANY scope mode is active
        if (self.manual_cnt_this_sheet_btn.isChecked() or
            self.manl_cnt_select_sheet_btn.isChecked() or
            self.manual_cnt_ent_draw_btn.isChecked()):

            # 2. Enforce Active Tag
            if not self.current_active_tag:
                QtWidgets.QMessageBox.warning(None, "No Tag Selected", "Please select a tag from the list first.")
                self.main_img.clearSelection()
                return

            target_tag_name = self.current_active_tag.tag_name
            print(f"Performing Area Count for tag: {target_tag_name}")

            self.show_selection_info(rect)

        else:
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
        if not file_path:
            return
        utils.Path.pdf = file_path

        if self.background_btn.isChecked():
            self.background_btn.setChecked(False)

        self.reset_search_area_logic()

        # Initialize page tracking
        self.pdf_page_paths = []
        self.selected_pdf_pages = getattr(self, 'selected_pdf_pages', set())

        # Setup Progress Bar container in right sidebar
        self.setup_sidebar_loading_ui()

        self.pdf_worker = PDFWorker()
        self.pdf_worker.page_converted.connect(self.on_pdf_page_converted)
        self.pdf_worker.finished.connect(self.on_pdf_processing_finished)
        self.pdf_worker.failed.connect(self.on_pdf_processing_failed)
        self.pdf_worker.start()

    def on_pdf_processing_finished(self, page_paths):
        """Triggered when all PDF pages have finished processing."""
        # Remove loading container from sidebar
        if hasattr(self, 'loading_container') and self.loading_container:
            self.loading_container.deleteLater()
            self.loading_container = None

        self.page_sidebar_layout.addStretch()
        print("✅ All PDF pages successfully converted and loaded.")

    def on_pdf_processing_failed(self, err_msg):
        """Triggered if PDF conversion throws an error."""
        if hasattr(self, 'loading_container') and self.loading_container:
            self.loading_container.deleteLater()
            self.loading_container = None

        print(f"❌ PDF processing failed: {err_msg}")
        QtWidgets.QMessageBox.critical(self, "PDF Error", f"Failed to process PDF file:\n{err_msg}")

    def setup_sidebar_loading_ui(self):
        """Clears the sidebar layout and inserts a loading progress bar container."""
        # Clear existing layout items
        while self.page_sidebar_layout.count() > 0:
            item = self.page_sidebar_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        # Create loading progress bar container widget
        self.loading_container = QtWidgets.QFrame()
        self.loading_container.setStyleSheet("""
            QFrame {
                background-color: #1F2937;
                border: 1px solid #374151;
                border-radius: 8px;
                padding: 6px;
                margin-top: 6px;
            }
        """)
        container_layout = QtWidgets.QVBoxLayout(self.loading_container)
        container_layout.setContentsMargins(8, 8, 8, 8)
        container_layout.setSpacing(6)

        self.loading_label = QtWidgets.QLabel("Converting PDF pages...")
        self.loading_label.setStyleSheet("color: #20899C; font-weight: bold; border: none; font-size: 11px;")
        self.loading_label.setAlignment(QtCore.Qt.AlignCenter)

        self.loading_bar = QtWidgets.QProgressBar()
        self.loading_bar.setRange(0, 100)
        self.loading_bar.setValue(0)
        self.loading_bar.setFixedHeight(12)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setStyleSheet("""
            QProgressBar {
                background-color: #111828;
                border: 1px solid #374151;
                border-radius: 6px;
            }
            QProgressBar::chunk {
                background-color: #20899C;
                border-radius: 5px;
            }
        """)

        container_layout.addWidget(self.loading_label)
        container_layout.addWidget(self.loading_bar)

        # Add loading container to sidebar
        self.page_sidebar_layout.addWidget(self.loading_container)

    def update_active_page_card_style(self, active_page_index):
        """Highlights the active page thumbnail card in the right sidebar."""
        layout = self.page_sidebar_layout
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if widget and widget.property("page_index") is not None:
                card_idx = widget.property("page_index")
                if card_idx == active_page_index:
                    widget.setStyleSheet("""
                        QFrame {
                            background-color: #1F2937;
                            border: 2px solid #00FF00;
                            border-radius: 8px;
                            margin-bottom: 4px;
                        }
                    """)
                else:
                    widget.setStyleSheet("""
                        QFrame {
                            background-color: #1F2937;
                            border: 1px solid #374151;
                            border-radius: 8px;
                            margin-bottom: 4px;
                        }
                        QFrame:hover {
                            border-color: #20899C;
                        }
                    """)

    def create_page_card_widget(self, path, page_index):
        """Creates an individual thumbnail card widget for a converted page."""
        page_card = QtWidgets.QFrame()
        page_card.setProperty("page_index", page_index)
        page_card.setCursor(QtCore.Qt.PointingHandCursor)
        page_card.setStyleSheet("""
            QFrame {
                background-color: #1F2937;
                border: 1px solid #374151;
                border-radius: 8px;
                margin-bottom: 4px;
            }
            QFrame:hover {
                border-color: #20899C;
            }
        """)

        card_layout = QtWidgets.QHBoxLayout(page_card)
        card_layout.setContentsMargins(6, 6, 6, 6)
        card_layout.setSpacing(8)

        # 1. Preview Image Label
        preview_label = QtWidgets.QLabel()
        pixmap = QtGui.QPixmap(path)
        if not pixmap.isNull():
            preview_label.setPixmap(
                pixmap.scaled(100, 120, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            )
        preview_label.setAlignment(QtCore.Qt.AlignCenter)
        preview_label.setStyleSheet("border: none; background: transparent;")

        # 2. Selection Indicator
        circle_btn = QtWidgets.QPushButton()
        circle_btn.setCheckable(True)
        circle_btn.setFixedSize(22, 22)
        circle_btn.setCursor(QtCore.Qt.PointingHandCursor)
        circle_btn.setStyleSheet("""
            QPushButton {
                border: 2px solid #6B7280;
                border-radius: 11px;
                background-color: transparent;
            }
            QPushButton:checked {
                border: 2px solid #22C55E;
                background-color: #22C55E;
            }
        """)

        if path in getattr(self, 'selected_pdf_pages', set()):
            circle_btn.setChecked(True)

        def on_circle_toggled(checked, p=path):
            if checked:
                self.selected_pdf_pages.add(p)
            else:
                self.selected_pdf_pages.discard(p)

        circle_btn.toggled.connect(on_circle_toggled)
        page_card.mousePressEvent = lambda event, p=path, i=page_index: self.switch_pdf_page(p, i)

        card_layout.addWidget(preview_label, stretch=1)
        card_layout.addWidget(circle_btn, alignment=QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        return page_card

    def on_pdf_page_converted(self, page_path, page_num, total_pages):
        """Triggered as each page finishes converting."""
        self.pdf_page_paths.append(page_path)
        page_idx = page_num - 1

        # if page_num == 1:
        #     self.selected_pdf_pages.add(page_path)

        # Create thumbnail card
        card_widget = self.create_page_card_widget(page_path, page_idx)

        # Insert card right BEFORE the loading bar container
        insert_pos = self.page_sidebar_layout.count() - 1
        if insert_pos < 0:
            insert_pos = 0
        self.page_sidebar_layout.insertWidget(insert_pos, card_widget)

        # Update Progress Bar & Text
        progress_val = int((page_num / total_pages) * 100)
        self.loading_bar.setValue(progress_val)
        self.loading_label.setText(f"Loading page {page_num} of {total_pages}...")

        # Display page 1 on main workspace screen as soon as it's ready
        if page_num == 1:
            self.switch_pdf_page(page_path, 0)

    def populate_pdf_pages_sidebar(self, page_paths):
        """Populates the sidebar with PDF page image previews and selection circles."""
        if not page_paths:
            return

        import re
        def natural_sort_key(s):
            return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

        page_paths = sorted(page_paths, key=natural_sort_key)

        # Clear existing items in the sidebar layout
        while self.page_sidebar_layout.count() > 0:
            item = self.page_sidebar_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.pdf_page_paths = page_paths
        self.selected_pdf_pages = getattr(self, 'selected_pdf_pages', set())

        # Add image preview cards for each page
        for idx, path in enumerate(page_paths):
            # Container card for thumbnail + circle
            page_card = QtWidgets.QFrame()
            page_card.setCursor(QtCore.Qt.PointingHandCursor)
            page_card.setStyleSheet("""
                QFrame {
                    background-color: #1F2937;
                    border: 1px solid #374151;
                    border-radius: 8px;
                    margin-bottom: 4px;
                }
                QFrame:hover {
                    border-color: #20899C;
                }
            """)

            card_layout = QtWidgets.QHBoxLayout(page_card)
            card_layout.setContentsMargins(6, 6, 6, 6)
            card_layout.setSpacing(8)

            # 1. Page Preview Image Label
            preview_label = QtWidgets.QLabel()
            pixmap = QtGui.QPixmap(path)
            if not pixmap.isNull():
                preview_label.setPixmap(
                    pixmap.scaled(100, 120, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                )
            preview_label.setAlignment(QtCore.Qt.AlignCenter)
            preview_label.setStyleSheet("border: none; background: transparent;")

            # 2. Circular Selection Indicator (Right side)
            circle_btn = QtWidgets.QPushButton()
            circle_btn.setCheckable(True)
            circle_btn.setFixedSize(22, 22)
            circle_btn.setCursor(QtCore.Qt.PointingHandCursor)
            circle_btn.setStyleSheet("""
                QPushButton {
                    border: 2px solid #6B7280;
                    border-radius: 11px;
                    background-color: transparent;
                }
                QPushButton:checked {
                    border: 2px solid #22C55E;
                    background-color: #22C55E;
                }
            """)

            # Preserve checked state if previously selected
            if path in self.selected_pdf_pages:
                circle_btn.setChecked(True)

            # Toggle selection when circle is clicked
            def on_circle_toggled(checked, p=path):
                if checked:
                    self.selected_pdf_pages.add(p)
                    print(f"Page selected: {p}")
                else:
                    self.selected_pdf_pages.discard(p)
                    print(f"Page deselected: {p}")

            circle_btn.toggled.connect(on_circle_toggled)

            # Clicking anywhere on the card/preview switches to that page
            page_card.mousePressEvent = lambda event, p=path, i=idx: self.switch_pdf_page(p, i)

            # Add widgets to card layout
            card_layout.addWidget(preview_label, stretch=1)
            card_layout.addWidget(circle_btn, alignment=QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

            self.page_sidebar_layout.addWidget(page_card)

        self.page_sidebar_layout.addStretch()

        # Automatically load Page 1 on screen
        if page_paths:
            self.switch_pdf_page(page_paths[0], 0)

    # def switch_pdf_page(self, page_path, page_index):
    #     """Switches the workspace image and annotation context to the selected page."""
    #     print(f"Switching to Page {page_index + 1}: {page_path}")
    #     self.main_img.set_current_page(page_index, page_path)

    def switch_pdf_page(self, page_path, page_index):
        """Switches page while respecting the active background state and per-page cache."""
        print(f"Switching to Page {page_index + 1}: {page_path}")

        os.makedirs("./output", exist_ok=True)
        bg_output_path = f"./output/bg_removed_page_{page_index}.png"

        # If background removal is active, load cached background or trigger computation for this page
        if self.background_btn.isChecked():
            if os.path.exists(bg_output_path):
                utils.Path.background = bg_output_path
                self.main_img.set_current_page(page_index, bg_output_path)
            else:
                self.main_img.set_current_page(page_index, page_path)
                self.remove_bg_btn_toggled(True, page_path, bg_output_path)
        else:
            self.main_img.set_current_page(page_index, page_path)

        self.update_active_page_card_style(page_index)

    def handle_focus_request(self, current_widget, direction, field):
        """Finds the next/prev tag and activates its editor."""
        layout = self.verticalLayout_38
        widgets = []
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                widgets.append(widget)

        try:
            current_index = widgets.index(current_widget)
        except ValueError:
            return  # Should not happen

        # Determine the target index
        if direction == "next":
            target_index = (current_index + 1) % len(widgets)
        elif direction == "prev":
            target_index = (current_index - 1 + len(widgets)) % len(widgets)
        else:
            return

        target_widget = widgets[target_index]
        target_widget.set_collapsed(False)

        # Trigger the appropriate edit function on the target widget
        if field == "name":
            # Ensure any current editing is saved before switching
            current_widget.save_name_edit()
            target_widget.enable_name_edit(None)
        elif field == "count":
            current_widget.save_count_edit()
            target_widget.enable_count_edit(None)

    def add_tag_frame(self, icon_path: str, tag_name: str, count: int, label_text: str, rect_w=50, rect_h=50,
                      group_name=None):
        # Auto-fetch from dropdown if no specific group is passed
        if group_name is None:
            current_text = self.drop_down_box.currentText()
            if current_text != "Select Group":
                group_name = current_text

        tag_widget = DraggableTagWidget(icon_path, tag_name, count, label_text, rect_size=(rect_w, rect_h))
        tag_widget.set_group(group_name)  # Inject the group

        tag_widget.on_selected.connect(self.set_active_tag)
        tag_widget.on_merge_request.connect(self.perform_merge_tags)
        tag_widget.on_delete_request.connect(self.perform_delete_tag)
        tag_widget.on_name_changed.connect(self.main_img.rename_tag_in_rectangles)
        tag_widget.on_focus_request.connect(self.handle_focus_request)
        self.verticalLayout_38.insertWidget(self.verticalLayout_38.count() - 1, tag_widget)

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
        # json_path = "rectangles.json"
        json_path = self.main_img.json_path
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

    def reset_search_area_logic(self):
        """Resets the search area dropdown and image offsets."""
        # 1. Reset the Dropdown UI to "Select Search Area" (index 0)
        # self.drop_area_box.setCurrentIndex(0)

        # 2. Reset the logic in the image widget
        self.main_img.current_search_offset_x = 0
        self.main_img.current_search_offset_y = 0

        # 3. Clear the path reference
        utils.Path.search_area = ''
        print("Search area cleared via mode change.")

    def perform_merge_tags(self, source, target):
        """Logic to merge two tags (Count AND Images)."""
        print(f"Merging '{source.tag_name}' into '{target.tag_name}'")

        # 1. Sum the counts
        new_total = target.count + source.count
        target.update_count(new_total)

        # 2. Merge Images
        # We take the list of images from the source and add them to the target
        target.add_images(source.image_paths)
        # json_path = "rectangles.json"
        json_path = self.main_img.json_path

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

    # def remove_bg_btn_toggled(self, checked, image_path, output_path):
    #     if checked:
    #         global bg_removed
    #         bg_removed = 1
    #         self.worker = Worker(image_path, output_path)
    #
    #         def on_work_finished(processed_path):
    #             # 1. Update the image (this clears the internal rectangles list)
    #             self.main_img.update_image(output_path)
    #
    #             # 2. RE-LOAD symbols from JSON
    #             self.main_img.load_rectangles()
    #
    #             # 3. DRAW symbols on the new background
    #             self.main_img.update_display_from_memory()
    #
    #             print("✅ Background removed and symbols restored.")
    #
    #         self.worker.finished.connect(on_work_finished)
    #         self.worker.failed.connect(lambda err: print(f"❌ Background removal failed: {err}"))
    #         self.worker.start()

    def remove_bg_btn_toggled(self, checked, image_path, output_path):
        """Loads cached background-removed image if it exists; otherwise computes and caches it."""
        if not checked:
            return

        global bg_removed
        bg_removed = 1
        utils.Path.background = output_path
        os.makedirs("./output", exist_ok=True)

        # 1. CHECK CACHE: If already processed for this page, load existing image instantly
        if os.path.exists(output_path):
            self.main_img.update_image(output_path)
            self.main_img.load_rectangles()
            self.main_img.update_display_from_memory()
            print(f"✅ Loaded cached background-removed image: {output_path}")
            return

        # 2. COMPUTE: If not cached, process background removal in background thread
        print(f"⏳ Processing background removal for page image: {image_path}")
        self.worker = Worker(image_path, output_path)

        def on_work_finished(processed_path):
            self.main_img.update_image(output_path)
            self.main_img.load_rectangles()
            self.main_img.update_display_from_memory()
            print(f"✅ Background removed and cached at: {output_path}")

        self.worker.finished.connect(on_work_finished)
        self.worker.failed.connect(lambda err: print(f"❌ Background removal failed: {err}"))
        self.worker.start()

    # def alternative_bg_removal_function(self, image_path, output_path):
    #     from bgremove_new import extract_symbols
    #     extract_symbols(image_path, output_path)
    #     self.main_img.update_image(output_path)

    # def on_auto_count_finished(self, tags_n_boxes):
    #     global name
    #
    #     offset_x = self.main_img.current_search_offset_x
    #     offset_y = self.main_img.current_search_offset_y
    #
    #     json_path = "rectangles.json"
    #     existing_data = []
    #     if os.path.exists(json_path):
    #         try:
    #             with open(json_path, 'r') as f:
    #                 existing_data = json.load(f)
    #         except:
    #             existing_data = []
    #
    #     output_dir = './output/extracted_symbols/'
    #     available_files = []
    #     if os.path.exists(output_dir):
    #         available_files = os.listdir(output_dir)
    #
    #     data_was_modified = False
    #
    #     # Iterate through the groups returned by the background process
    #     for group_id, rects in tags_n_boxes.items():
    #         name += 1
    #         tag_name = f"Tag {name}"
    #         # tag_name = f"Tag {group_id}"
    #
    #         if isinstance(group_id, int) and group_id > name:
    #             name = group_id
    #
    #         for (x, y, w, h) in rects:
    #             global_x = int(x + offset_x)
    #             global_y = int(y + offset_y)
    #             new_area = w * h
    #             is_duplicate = False
    #
    #             for item in existing_data:
    #                 ex_x, ex_y = item['x'], item['y']
    #                 ex_w, ex_h = item['w'], item['h']
    #                 inter_x1 = max(global_x, ex_x)
    #                 inter_y1 = max(global_y, ex_y)
    #                 inter_x2 = min(global_x + w, ex_x + ex_w)
    #                 inter_y2 = min(global_y + h, ex_y + ex_h)
    #                 if inter_x2 > inter_x1 and inter_y2 > inter_y1:
    #                     inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
    #                     if inter_area > (0.5 * new_area):
    #                         is_duplicate = True
    #                         break
    #
    #             if not is_duplicate:
    #                 existing_data.append({
    #                     "x": global_x,
    #                     "y": global_y,
    #                     "w": int(w),
    #                     "h": int(h),
    #                     "tag": tag_name
    #                 })
    #                 data_was_modified = True
    #
    #         total_tag_count = sum(1 for item in existing_data if item.get('tag') == tag_name)
    #
    #         target_prefix = f"Group_{group_id}_"
    #         matching_file = None
    #         for file in available_files:
    #             if file.startswith(target_prefix):
    #                 matching_file = file
    #                 break
    #
    #         icon_path = f"{output_dir}{matching_file}" if matching_file else None
    #
    #         # Find matching sidebar widget to update
    #         found_widget = None
    #         layout = self.verticalLayout_38
    #         for i in range(layout.count()):
    #             item = layout.itemAt(i)
    #             widget = item.widget()
    #             if isinstance(widget, DraggableTagWidget) and widget.tag_name == tag_name:
    #                 found_widget = widget
    #                 break
    #
    #         if found_widget:
    #             found_widget.update_count(total_tag_count)
    #             if icon_path:
    #                 found_widget.add_images([icon_path])
    #         elif total_tag_count > 0 and matching_file:
    #             self.add_tag_frame(icon_path, tag_name, total_tag_count, "Count")
    #
    #     if data_was_modified:
    #         with open(json_path, 'w+') as f:
    #             json.dump(existing_data, f, indent=4)
    #
    #         self.main_img.load_rectangles()
    #         self.main_img.update_display_from_memory()
    #
    #     # Reset status label
    #     self.label_51.setText("Ready")
    #     self.label_51.setStyleSheet("border: 0; color: green;")

    # def on_auto_count_failed(self, error_msg):
    #     print(f"Auto Count Failed: {error_msg}")
    #     self.label_51.setText("Ready")
    #     self.label_51.setStyleSheet("border: 0; color: green;")
    #     QtWidgets.QMessageBox.critical(None, "Error", f"An error occurred during auto counting:\n{error_msg}")

    # def save_auto_count_region(self):
    #     global bg_removed
    #
    #     # Determine which image to use
    #     if utils.Path.search_area != '':
    #         search_img = utils.Path.search_area
    #     else:
    #         if bg_removed == 1:
    #             search_img = utils.Path.background
    #         else:
    #             search_img = utils.Path.original
    #
    #     # Update the UI status to show processing has started
    #     self.label_51.setText("Counting...")
    #     self.label_51.setStyleSheet("border: 0; color: orange;")

        # Start the background worker
        # self.auto_worker = AutoCountWorker(search_img)
        # self.auto_worker.finished.connect(self.on_auto_count_finished)
        # self.auto_worker.failed.connect(self.on_auto_count_failed)
        # self.auto_worker.start()


    # def save_auto_count_region(self):
    #     global name, bg_removed
    #
    #     # ... [Existing setup code remains the same] ...
    #     if utils.Path.search_area != '':
    #         search_img = utils.Path.search_area
    #     else:
    #         if bg_removed == 1:
    #             search_img = utils.Path.background
    #         else:
    #             search_img = utils.Path.original
    #
    #     # 1. Run detection
    #     tags_n_boxes = get_auto_counts(search_img)
    #     offset_x = self.main_img.current_search_offset_x
    #     offset_y = self.main_img.current_search_offset_y
    #
    #     json_path = "rectangles.json"
    #     existing_data = []
    #     if os.path.exists(json_path):
    #         try:
    #             with open(json_path, 'r') as f:
    #                 existing_data = json.load(f)
    #         except:
    #             existing_data = []
    #
    #     output_dir = './output/extracted_symbols/'
    #     available_files = []
    #     if os.path.exists(output_dir):
    #         available_files = os.listdir(output_dir)
    #
    #     data_was_modified = False
    #
    #     # 4. Iterate using the KEYS (group_id)
    #     for group_id, rects in tags_n_boxes.items():
    #         tag_name = f"Tag {group_id}"
    #
    #         # Ensure global name counter doesn't lag behind auto-generated tags
    #         if isinstance(group_id, int) and group_id > name:
    #             name = group_id
    #
    #         # --- Check and Save Rectangles ---
    #         for (x, y, w, h) in rects:
    #             global_x = int(x + offset_x)
    #             global_y = int(y + offset_y)
    #             new_area = w * h
    #             is_duplicate = False
    #
    #             # --- Overlap Detection ---
    #             for item in existing_data:
    #                 # if item.get('tag') == tag_name:
    #                 ex_x, ex_y = item['x'], item['y']
    #                 ex_w, ex_h = item['w'], item['h']
    #                 inter_x1 = max(global_x, ex_x)
    #                 inter_y1 = max(global_y, ex_y)
    #                 inter_x2 = min(global_x + w, ex_x + ex_w)
    #                 inter_y2 = min(global_y + h, ex_y + ex_h)
    #                 if inter_x2 > inter_x1 and inter_y2 > inter_y1:
    #                     inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
    #                     if inter_area > (0.5 * new_area):
    #                         is_duplicate = True
    #                         break
    #
    #             if not is_duplicate:
    #                 existing_data.append({
    #                     "x": global_x,
    #                     "y": global_y,
    #                     "w": int(w),
    #                     "h": int(h),
    #                     "tag": tag_name
    #                 })
    #                 data_was_modified = True
    #
    #         # --- KEY CHANGE: UPDATE UI CORRECTLY ---
    #         # 1. Calculate the TOTAL count for this tag from the database (not just new ones)
    #         total_tag_count = sum(1 for item in existing_data if item.get('tag') == tag_name)
    #
    #         # 2. Find matching image for icon
    #         target_prefix = f"Group_{group_id}_"
    #         matching_file = None
    #         for file in available_files:
    #             if file.startswith(target_prefix):
    #                 matching_file = file
    #                 break
    #
    #         icon_path = f"{output_dir}{matching_file}" if matching_file else None
    #
    #         # 3. Search for EXISTING widget to update
    #         found_widget = None
    #         layout = self.verticalLayout_38
    #         for i in range(layout.count()):
    #             item = layout.itemAt(i)
    #             widget = item.widget()
    #             if isinstance(widget, DraggableTagWidget) and widget.tag_name == tag_name:
    #                 found_widget = widget
    #                 break
    #
    #         if found_widget:
    #             # Update existing
    #             found_widget.update_count(total_tag_count)
    #             if icon_path:
    #                 found_widget.add_images([icon_path])
    #         elif total_tag_count > 0 and matching_file:
    #             # Create new only if it doesn't exist
    #             self.add_tag_frame(icon_path, tag_name, total_tag_count, "Count")
    #
    #     # 5. Write JSON and Update Display
    #     if data_was_modified:
    #         with open(json_path, 'w+') as f:
    #             json.dump(existing_data, f, indent=4)
    #
    #         self.main_img.load_rectangles()
    #         self.main_img.update_display_from_memory()

    def show_selection_info(self, rect):
        global name, bg_removed

        # --- PREVENT PROCESSING OF ALREADY COUNTED SELECTIONS ---
        sel_x, sel_y, sel_w, sel_h = rect.x(), rect.y(), rect.width(), rect.height()
        sel_area = sel_w * sel_h

        if sel_area == 0 or sel_w < 15 or sel_h < 15:
            self.main_img.clearSelection()
            return

        if hasattr(self.main_img, 'original_img') and self.main_img.original_img is not None:
            img_h, img_w = self.main_img.original_img.shape[:2]
            y1, y2 = max(0, sel_y), min(img_h, sel_y + sel_h)
            x1, x2 = max(0, sel_x), min(img_w, sel_x + sel_w)

            crop_cv2 = self.main_img.original_img[y1:y2, x1:x2]

            if crop_cv2.size > 0:
                gray = cv2.cvtColor(crop_cv2, cv2.COLOR_BGR2GRAY)
                _, binary = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
                _, std_dev = cv2.meanStdDev(gray)

                total_pixels = binary.size
                dark_pixels = cv2.countNonZero(binary)

                if std_dev[0][0] < 2.0 or dark_pixels < 5 or dark_pixels > total_pixels - 5:
                    self.main_img.clearSelection()
                    return

        # Check against existing rectangles to ensure it hasn't already been counted on current page
        for (rx, ry, rw, rh, rtag) in self.main_img.rectangles:
            inter_x1 = max(sel_x, rx)
            inter_y1 = max(sel_y, ry)
            inter_x2 = min(sel_x + sel_w, rx + rw)
            inter_y2 = min(sel_y + sel_h, ry + rh)

            inter_w = max(0, inter_x2 - inter_x1)
            inter_h = max(0, inter_y2 - inter_y1)

            if inter_w > 0 and inter_h > 0:
                inter_area = inter_w * inter_h
                min_area = min(sel_area, rw * rh)

                if min_area > 0 and (inter_area / min_area) > 0.5:
                    self.main_img.clearSelection()
                    return

        # --- 1. Determine Tag Name ---
        is_add_to_existing = self.manual_cnt_this_sheet_btn.isChecked() or self.manl_cnt_select_sheet_btn.isChecked() or self.manual_cnt_ent_draw_btn.isChecked()
        target_tag_name = None
        target_widget = None

        if is_add_to_existing:
            if self.current_active_tag:
                target_tag_name = self.current_active_tag.tag_name
                target_widget = self.current_active_tag
            else:
                QtWidgets.QMessageBox.warning(None, "Selection Error", "No active tag selected.")
                return
        else:
            target_tag_name = self.get_unique_tag_name("Tag")

        # --- 2. Crop and Save Image ---
        if rect.width() > 5 and rect.height() > 5:
            source_pixmap = self.main_img.pixmap_original
            if source_pixmap and not source_pixmap.isNull():
                safe_rect = rect.intersected(source_pixmap.rect())
                cropped_pixmap = source_pixmap.copy(safe_rect)

                if is_add_to_existing:
                    name += 1

                save_path = f"./output/selection_{name}.png"
                utils.Path.selected = save_path
                cropped_pixmap.save(save_path, "PNG")

                from crop_content import crop_exact_border
                crop_exact_border(utils.Path.selected, utils.Path.auto_cropped)

                # --- 3. Determine Search Sources for Target Pages ---
                search_sources = []
                current_page_idx = getattr(self.main_img, 'current_page_index', 0)

                # Option A: Selected Sheets Checked
                if self.manl_cnt_select_sheet_btn.isChecked() and hasattr(self, 'pdf_page_paths') and self.pdf_page_paths:
                    selected_pages = getattr(self, 'selected_pdf_pages', set())
                    for idx, page_path in enumerate(self.pdf_page_paths):
                        if page_path in selected_pages:
                            # Use background-removed image if bg option is ON
                            bg_path = f"./output/bg_removed_page_{idx}.png"
                            src = bg_path if (self.background_btn.isChecked() and os.path.exists(bg_path)) else page_path
                            search_sources.append((idx, src))

                # Option B: Entire Drawings Checked
                elif self.manual_cnt_ent_draw_btn.isChecked() and hasattr(self, 'pdf_page_paths') and self.pdf_page_paths:
                    for idx, page_path in enumerate(self.pdf_page_paths):
                        bg_path = f"./output/bg_removed_page_{idx}.png"
                        src = bg_path if (self.background_btn.isChecked() and os.path.exists(bg_path)) else page_path
                        search_sources.append((idx, src))

                # Option C: Fallback to Current Sheet Only
                if not search_sources:
                    if utils.Path.search_area != '':
                        search_source = utils.Path.search_area
                    elif bg_removed == 1:
                        search_source = utils.Path.background
                    else:
                        search_source = utils.Path.original
                    search_sources.append((current_page_idx, search_source))

                offset_x = self.main_img.current_search_offset_x
                offset_y = self.main_img.current_search_offset_y

                self.label_51.setText("Counting...")
                self.label_51.setStyleSheet("border: 0; color: orange;")

                # Start Background Worker
                self.manual_worker = ManualCountWorker(search_sources, utils.Path.auto_cropped)
                self.manual_worker.finished.connect(
                    lambda results, t_name=target_tag_name, s_path=save_path, is_add=is_add_to_existing, ox=offset_x, oy=offset_y, t_widget=target_widget:
                    self.on_manual_count_finished(results, t_name, s_path, is_add, ox, oy, t_widget)
                )
                self.manual_worker.failed.connect(self.on_manual_count_failed)
                self.manual_worker.start()


    def on_manual_count_finished(self, page_results, target_tag_name, save_path, is_add_to_existing, offset_x, offset_y, target_widget=None):
        """
        Callback to handle updating JSONs and UI across processed pages.
        page_results: [(page_index, matches_list), ...]
        """
        current_page_idx = getattr(self.main_img, 'current_page_index', 0)

        for page_idx, final_matches in page_results:
            json_path = f"rectangles_page_{page_idx}.json"
            existing_data = []

            if os.path.exists(json_path):
                try:
                    with open(json_path, 'r') as f:
                        existing_data = json.load(f)
                except Exception as e:
                    print(f"Error loading {json_path}: {e}")
                    existing_data = []

            # Only apply offsets if processing the currently viewed sheet
            ox = offset_x if page_idx == current_page_idx else 0
            oy = offset_y if page_idx == current_page_idx else 0

            for (x1, y1, x2, y2, scr) in final_matches:
                w = x2 - x1
                h = y2 - y1
                global_x = int(x1) + ox
                global_y = int(y1) + oy

                is_duplicate = False
                for item in existing_data:
                    ex_x, ex_y = item['x'], item['y']
                    ex_w, ex_h = item['w'], item['h']

                    inter_x1 = max(global_x, ex_x)
                    inter_y1 = max(global_y, ex_y)
                    inter_x2 = min(global_x + w, ex_x + ex_w)
                    inter_y2 = min(global_y + h, ex_y + ex_h)

                    inter_w = max(0, inter_x2 - inter_x1)
                    inter_h = max(0, inter_y2 - inter_y1)

                    if inter_w > 0 and inter_h > 0:
                        area_intersect = inter_w * inter_h
                        min_area = min(w * h, ex_w * ex_h)
                        if (area_intersect / min_area) > 0.05:
                            is_duplicate = True
                            break

                if not is_duplicate:
                    existing_data.append({
                        "x": global_x,
                        "y": global_y,
                        "w": int(w),
                        "h": int(h),
                        "tag": target_tag_name
                    })

            # Save updated page JSON
            try:
                with open(json_path, 'w+') as f:
                    json.dump(existing_data, f, indent=4)
            except Exception as e:
                print(f"Error saving {json_path}: {e}")

        # Recalculate total symbol count across ALL page JSON files
        grand_total = 0
        import glob
        for json_file in glob.glob("rectangles_page_*.json"):
            try:
                with open(json_file, 'r') as f:
                    data = json.load(f)
                    grand_total += sum(1 for item in data if item.get('tag') == target_tag_name)
            except Exception:
                pass

        # Update Sidebar UI Widget
        if is_add_to_existing and target_widget:
            target_widget.update_count(grand_total)
            target_widget.add_images([save_path])
        else:
            self.add_tag_frame(save_path, target_tag_name, grand_total, "Count")

        # Refresh Current Display
        self.main_img.load_rectangles()
        self.main_img.update_display_from_memory()

        # Restore Status Label
        self.label_51.setText("Ready")
        self.label_51.setStyleSheet("border: 0; color: green;")

    def on_manual_count_failed(self, error_msg):
        """Callback to handle errors in the background worker."""
        print(f"Manual Count Failed: {error_msg}")
        self.label_51.setText("Ready")
        self.label_51.setStyleSheet("border: 0; color: green;")
        QtWidgets.QMessageBox.critical(None, "Error", f"An error occurred during counting:\n{error_msg}")

    def handle_file_drop(self, file_path):
        s = file_path.split('/')[-1]
        self.doc_name.setText(s)

    def toggle_collapse_expand(self):
        """Master toggle for all tags."""
        current_text = self.collapse_expand_btn.text()

        # Determine if we should collapse based on the current button state
        should_collapse = (current_text == "Collapse symbols")

        layout = self.verticalLayout_38
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, DraggableTagWidget):
                widget.set_collapsed(should_collapse)

        # Update button text to the opposite state
        if should_collapse:
            self.collapse_expand_btn.setText("Expand All")
        else:
            self.collapse_expand_btn.setText("Collapse symbols")

    def remove_up_pg3_file(self):
        self.doc_name.setText("document.name.pdf")

    def update_modes(self, sender):
        """Helper to ensure only one mode is active at a time."""
        # List of all mode buttons
        modes = [
            self.manual_cnt_btn,
            self.manl_cnt_selection_btn,
            self.manual_cnt_this_sheet_btn,
            self.remove_cnt_btn,
            self.missed_cnt_btn,
            self.auto_cnt_btn
        ]

        for btn in modes:
            if btn is not None and btn != sender:
                btn.blockSignals(True)  # Prevent infinite loop
                btn.setChecked(False)
                btn.blockSignals(False)

    def on_remove_cnt_toggled(self, checked):
        if checked:
            self.update_modes(self.remove_cnt_btn)
        else:
            self.check_missed_mode_requirements(False)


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

        self.filter_group_box.setItemText(0, _translate("MainWindow", "Show Group (All)"))
        self.filter_group_box.setItemText(1, _translate("MainWindow", "Lighting"))
        self.filter_group_box.setItemText(2, _translate("MainWindow", "Switches"))
        self.filter_group_box.setItemText(3, _translate("MainWindow", "Receptacles"))
        self.filter_group_box.setItemText(4, _translate("MainWindow", "Stub UPS"))
        self.filter_group_box.setItemText(5, _translate("MainWindow", "Fire Alarm"))
        self.filter_group_box.setItemText(6, _translate("MainWindow", "Data"))
        self.filter_group_box.setItemText(7, _translate("MainWindow", "Custom"))

        # self.drop_area_box.setItemText(0, _translate("MainWindow", "Select Search Area"))
        # self.drop_area_box.setItemText(1, _translate("MainWindow", "New Search Area"))
        # self.drop_area_box.setItemText(2, _translate("MainWindow", "Current Area"))
        # self.drop_area_box.setItemText(3, _translate("MainWindow", "Clear Area"))

        self.label_45.setText(_translate("MainWindow", "Pre Create a Tag"))
        self.pre_cret_tag_btn.setText(_translate("MainWindow", ""))
        # self.label_46.setText(_translate("MainWindow", "Auto Create a Tag"))
        # self.auto_cret_tag_btn.setText(_translate("MainWindow", ""))
        self.label_43.setText(_translate("MainWindow", "Background"))
        self.background_btn.setText(_translate("MainWindow", ""))
        # self.label_44.setText(_translate("MainWindow", "EraseTag"))
        # self.erase_tag_btn.setText(_translate("MainWindow", ""))
        self.label_erase_tag.setText(_translate("MainWindow", "Hide Tags"))
        # self.label_39.setText(_translate("MainWindow", "Auto Count"))
        # self.label_40.setText(_translate("MainWindow", "This sheet only"))
        # self.label_41.setText(_translate("MainWindow", "Entire Drawings"))
        # self.label_42.setText(_translate("MainWindow", "Selected Sheets"))
        # self.auto_cnt_btn.setText(_translate("MainWindow", ""))
        # self.auto_cnt_this_sheet_btn.setText(_translate("MainWindow", ""))
        # self.auto_cnt_ent_draw_btn.setText(_translate("MainWindow", ""))
        # self.auto_cnt_select_sheet_btn.setText(_translate("MainWindow", ""))

        self.label_48.setText(_translate("MainWindow", "All Symbols"))
        self.label_49.setText(_translate("MainWindow", "Manage and count engineering drawing symbols"))
        self.label_50.setText(_translate("MainWindow", "Status: "))
        self.label_51.setText(_translate("MainWindow", "Ready"))
        self.open_proj_btn.setText(_translate("MainWindow", " Open Project"))
        self.save_btn.setText(_translate("MainWindow", " Save"))
        self.print_btn.setText(_translate("MainWindow", " Print"))
        self.export_btn.setText(_translate("MainWindow", " Export"))
        self.sort_all_btn.setText(_translate("MainWindow", "Sort All"))
        self.zoom_label.setText(_translate("MainWindow", "100%"))



import glob
import shutil

def cleanup_temp_files():
    """Deletes all generated JSON files, crop images, and the output directory upon exit."""
    print("🧹 Cleaning up temporary files...")

    # 1. Delete all rectangles JSON files (e.g., rectangles.json, rectangles_page_0.json, etc.)
    for json_file in glob.glob("rectangles*.json"):
        try:
            os.remove(json_file)
            print(f"Deleted: {json_file}")
        except Exception as e:
            print(f"Failed to delete {json_file}: {e}")

    # 2. Delete root temporary images (e.g., crop.png)
    for img_file in ["crop.png"]:
        if os.path.exists(img_file):
            try:
                os.remove(img_file)
                print(f"Deleted: {img_file}")
            except Exception as e:
                print(f"Failed to delete {img_file}: {e}")

    # 3. Delete the whole output folder and its contents
    output_dir = "./output"
    if os.path.exists(output_dir):
        try:
            shutil.rmtree(output_dir)
            print(f"Deleted directory: {output_dir}")
        except Exception as e:
            print(f"Failed to delete {output_dir}: {e}")


# if __name__ == "__main__":
#     import sys
#     try:
#         os.remove('./rectangles.json')
#     except:
#         pass
#     app = QtWidgets.QApplication(sys.argv)
#     MainWindow = QtWidgets.QMainWindow()
#     ui = Ui_MainWindow()
#     ui.setupUi(MainWindow)
#     MainWindow.show()
#     sys.exit(app.exec_())


if __name__ == "__main__":
    import sys

    # Optional: Clean up leftover files from previous crashed runs on startup
    cleanup_temp_files()

    app = QtWidgets.QApplication(sys.argv)

    # Register the cleanup function to automatically run when the app closes
    app.aboutToQuit.connect(cleanup_temp_files)

    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.show()

    sys.exit(app.exec_())