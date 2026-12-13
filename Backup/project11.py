from PyQt5 import QtCore, QtGui, QtWidgets
from bgremover import remove_background_fast
from auto_count import count_symbols
from manual_count import match_and_count_symbol_template
from pdf_img import process_pdf
import os
import random
import utils


class MovableZoomableSelectableImage(QtWidgets.QLabel):
    selectionChanged = QtCore.pyqtSignal(QtCore.QRect)

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.setMinimumSize(QtCore.QSize(420, 0))
        self.setStyleSheet("border: 0px solid black; background-color: white;")
        self.setScaledContents(True)
        self.setMouseTracking(True)
        self.setAlignment(QtCore.Qt.AlignCenter)

        # Image
        self.pixmap_original = QtGui.QPixmap(image_path)
        self.scale_factor = 1.0
        self.offset = QtCore.QPoint(0, 0)
        self.last_pos = None

        # Selection
        self.selecting = False
        self.start_point = None
        self.end_point = None
        self.selection_rect = QtCore.QRect()

        # Ctrl tracking
        self.ctrl_pressed = False

        self.updatePixmap()

    # ------------------ Image Rendering ------------------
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
            # load from file path
            self.pixmap_original = QtGui.QPixmap(new_image_path_or_pixmap)
        elif isinstance(new_image_path_or_pixmap, QtGui.QPixmap):
            self.pixmap_original = new_image_path_or_pixmap
        else:
            raise TypeError("Expected a file path or QPixmap object.")

        # Reset zoom/translation if you want:
        # self.scale_factor = 1.0
        # self.offset = QtCore.QPointF(0, 0)

        self.updatePixmap()
        self.update()

    # ------------------ Mouse & Keyboard ------------------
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

    def mousePressEvent(self, event):
        """Handle selection or move start."""
        if event.button() == QtCore.Qt.LeftButton:
            if self.ctrl_pressed:
                # Start selection mode
                self.start_point = event.pos()
                self.end_point = self.start_point
                self.selecting = True
            else:
                # Clear selection and start move
                self.clearSelection()
                self.last_pos = event.pos()

        if event.button() == QtCore.Qt.RightButton:
            # --- Reset zoom and offset ---
            self.scale_factor = 1.0
            self.offset = QtCore.QPoint(0, 0)
            self.updatePixmap()
            return

        elif event.button() == QtCore.Qt.LeftButton:
            if self.ctrl_pressed:
                # Start selection mode
                self.start_point = event.pos()
                self.end_point = self.start_point
                self.selecting = True
            else:
                # Clear selection and start move
                self.clearSelection()
                self.last_pos = event.pos()

    def mouseMoveEvent(self, event):
        """Handle moving or selection update."""
        if self.selecting:
            self.end_point = event.pos()
            self.selection_rect = QtCore.QRect(self.start_point, self.end_point).normalized()
            self.update()
        elif self.last_pos is not None and event.buttons() == QtCore.Qt.LeftButton:
            # Clear selection while moving
            self.clearSelection()
            delta = event.pos() - self.last_pos
            self.offset += delta
            self.last_pos = event.pos()
            self.updatePixmap()

    def mouseReleaseEvent(self, event):
        """Finish selection or movement."""
        if event.button() == QtCore.Qt.LeftButton:
            if self.selecting:
                self.selecting = False
                self.selection_rect = QtCore.QRect(self.start_point, self.end_point).normalized()
                self.selectionChanged.emit(self.selection_rect)
                self.update()
            self.last_pos = None

    def keyPressEvent(self, event):
        """Handle Ctrl key (both Left & Right)."""
        if event.key() == QtCore.Qt.Key_Control or event.nativeVirtualKey() in (162, 163):
            self.ctrl_pressed = True
            self.setCursor(QtCore.Qt.CrossCursor)

    def keyReleaseEvent(self, event):
        """Handle release of Ctrl keys."""
        if event.key() == QtCore.Qt.Key_Control or event.nativeVirtualKey() in (162, 163):
            self.ctrl_pressed = False
            self.setCursor(QtCore.Qt.ArrowCursor)

    def paintEvent(self, event):
        """Draw selection rectangle."""
        super().paintEvent(event)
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

    # ------------------ Utility ------------------
    def clearSelection(self):
        """Remove any active selection rectangle."""
        if not self.selection_rect.isNull():
            self.selection_rect = QtCore.QRect()
            self.update()


class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.resize(1025, 719)
        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")

        MainWindow.setWindowFlags(QtCore.Qt.FramelessWindowHint) # to remove main window frame, including close/max/min button

        self.horizontalLayout = QtWidgets.QHBoxLayout(self.centralwidget)
        self.horizontalLayout.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout.setSpacing(0)
        self.horizontalLayout.setObjectName("horizontalLayout")
        self.sideBar = QtWidgets.QFrame(self.centralwidget)
        self.sideBar.setMinimumSize(QtCore.QSize(270, 0))
        self.sideBar.setMaximumSize(QtCore.QSize(400, 16777215))
        self.sideBar.setStyleSheet("background-color: white;\n"
"border: 0px solid orange;")
        self.sideBar.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.sideBar.setFrameShadow(QtWidgets.QFrame.Raised)
        self.sideBar.setObjectName("sideBar")
        self.horizontalLayout_2 = QtWidgets.QHBoxLayout(self.sideBar)
        self.horizontalLayout_2.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_2.setSpacing(0)
        self.horizontalLayout_2.setObjectName("horizontalLayout_2")
        self.tools = QtWidgets.QFrame(self.sideBar)
        self.tools.setMinimumSize(QtCore.QSize(60, 0))
        self.tools.setMaximumSize(QtCore.QSize(170, 16777215))
        self.tools.setStyleSheet("border-left: 2px solid orange;\n"
"border-right: 2px solid orange;\n"
"border-top: 2px solid orange;\n"
"border-bottom: 2px solid orange;\n"
"border: 0;\n"
"background-color: #151820;")
        self.tools.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.tools.setFrameShadow(QtWidgets.QFrame.Raised)
        self.tools.setObjectName("tools")
        self.verticalLayout_2 = QtWidgets.QVBoxLayout(self.tools)
        self.verticalLayout_2.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_2.setSpacing(0)
        self.verticalLayout_2.setObjectName("verticalLayout_2")
        self.cntTool = QtWidgets.QFrame(self.tools)
        self.cntTool.setMinimumSize(QtCore.QSize(0, 60))
        self.cntTool.setMaximumSize(QtCore.QSize(16777215, 60))
        self.cntTool.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.cntTool.setStyleSheet("border: 0;")
        self.cntTool.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.cntTool.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.cntTool.setObjectName("cntTool")
        self.verticalLayout_4 = QtWidgets.QVBoxLayout(self.cntTool)
        self.verticalLayout_4.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_4.setSpacing(0)
        self.verticalLayout_4.setObjectName("verticalLayout_4")
        self.cnticon = QtWidgets.QLabel(self.cntTool)
        self.cnticon.setMinimumSize(QtCore.QSize(0, 0))
        self.cnticon.setMaximumSize(QtCore.QSize(1000, 32))
        self.cnticon.setStyleSheet("border: 0;")
        self.cnticon.setText("")
        self.cnticon.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/grid_3x3_32dp_EEE_FILL0_wght400_GRAD0_opsz40.png"))
        self.cnticon.setScaledContents(False)
        self.cnticon.setAlignment(QtCore.Qt.AlignCenter)
        self.cnticon.setObjectName("cnticon")
        self.verticalLayout_4.addWidget(self.cnticon)
        self.cntlabel = QtWidgets.QLabel(self.cntTool)
        self.cntlabel.setMaximumSize(QtCore.QSize(16777215, 8))
        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        font.setPointSize(6)
        font.setBold(True)
        font.setItalic(False)
        font.setWeight(75)
        self.cntlabel.setFont(font)
        self.cntlabel.setStyleSheet("border: 0;\n"
"color: white;\n"
"font: bold;\n"
"padding: 0;\n"
"margin: 0;")
        self.cntlabel.setScaledContents(True)
        self.cntlabel.setAlignment(QtCore.Qt.AlignCenter)
        self.cntlabel.setObjectName("cntlabel")
        self.verticalLayout_4.addWidget(self.cntlabel)
        self.verticalLayout_2.addWidget(self.cntTool)
        self.tool2 = QtWidgets.QFrame(self.tools)
        self.tool2.setMinimumSize(QtCore.QSize(0, 60))
        self.tool2.setMaximumSize(QtCore.QSize(16777215, 60))
        self.tool2.setStyleSheet("border: 0px solid white;")
        self.tool2.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.tool2.setFrameShadow(QtWidgets.QFrame.Raised)
        self.tool2.setObjectName("tool2")
        self.verticalLayout_5 = QtWidgets.QVBoxLayout(self.tool2)
        self.verticalLayout_5.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_5.setSpacing(0)
        self.verticalLayout_5.setObjectName("verticalLayout_5")
        self.label_4 = QtWidgets.QLabel(self.tool2)
        self.label_4.setMinimumSize(QtCore.QSize(0, 0))
        self.label_4.setMaximumSize(QtCore.QSize(1000, 32))
        self.label_4.setStyleSheet("border: 0;")
        self.label_4.setText("")
        self.label_4.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/activity_zone_32dp_EEE_FILL0_wght400_GRAD0_opsz40.png"))
        self.label_4.setScaledContents(False)
        self.label_4.setAlignment(QtCore.Qt.AlignCenter)
        self.label_4.setObjectName("label_4")
        self.verticalLayout_5.addWidget(self.label_4)
        self.label_5 = QtWidgets.QLabel(self.tool2)
        self.label_5.setMaximumSize(QtCore.QSize(16777215, 8))
        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        font.setPointSize(6)
        font.setBold(True)
        font.setItalic(False)
        font.setWeight(75)
        self.label_5.setFont(font)
        self.label_5.setStyleSheet("border: 0;\n"
"color: white;\n"
"font: bold;\n"
"padding: 0;\n"
"margin: 0;")
        self.label_5.setScaledContents(True)
        self.label_5.setAlignment(QtCore.Qt.AlignCenter)
        self.label_5.setObjectName("label_5")
        self.verticalLayout_5.addWidget(self.label_5)
        self.verticalLayout_2.addWidget(self.tool2)
        self.tool3 = QtWidgets.QFrame(self.tools)
        self.tool3.setMinimumSize(QtCore.QSize(0, 60))
        self.tool3.setMaximumSize(QtCore.QSize(16777215, 60))
        self.tool3.setStyleSheet("border: 0px solid white;")
        self.tool3.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.tool3.setFrameShadow(QtWidgets.QFrame.Raised)
        self.tool3.setObjectName("tool3")
        self.verticalLayout_6 = QtWidgets.QVBoxLayout(self.tool3)
        self.verticalLayout_6.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_6.setSpacing(0)
        self.verticalLayout_6.setObjectName("verticalLayout_6")
        self.label_7 = QtWidgets.QLabel(self.tool3)
        self.label_7.setMinimumSize(QtCore.QSize(0, 0))
        self.label_7.setMaximumSize(QtCore.QSize(1000, 32))
        self.label_7.setStyleSheet("border: 0;")
        self.label_7.setText("")
        self.label_7.setPixmap(QtGui.QPixmap("../../OneDrive/Desktop/check/chat_32dp_EEE_FILL0_wght400_GRAD0_opsz40.png"))
        self.label_7.setScaledContents(False)
        self.label_7.setAlignment(QtCore.Qt.AlignCenter)
        self.label_7.setObjectName("label_7")
        self.verticalLayout_6.addWidget(self.label_7)
        self.label_6 = QtWidgets.QLabel(self.tool3)
        self.label_6.setMaximumSize(QtCore.QSize(16777215, 8))
        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        font.setPointSize(6)
        font.setBold(True)
        font.setItalic(False)
        font.setWeight(75)
        self.label_6.setFont(font)
        self.label_6.setStyleSheet("border: 0;\n"
"color: white;\n"
"font: bold;\n"
"padding: 0;\n"
"margin: 0;")
        self.label_6.setScaledContents(True)
        self.label_6.setAlignment(QtCore.Qt.AlignCenter)
        self.label_6.setObjectName("label_6")
        self.verticalLayout_6.addWidget(self.label_6)
        self.verticalLayout_2.addWidget(self.tool3)
        self.tool4 = QtWidgets.QFrame(self.tools)
        self.tool4.setMinimumSize(QtCore.QSize(0, 60))
        self.tool4.setMaximumSize(QtCore.QSize(16777215, 60))
        self.tool4.setStyleSheet("border: 2px solid white;")
        self.tool4.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.tool4.setFrameShadow(QtWidgets.QFrame.Raised)
        self.tool4.setObjectName("tool4")
        self.verticalLayout_2.addWidget(self.tool4)
        spacerItem = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_2.addItem(spacerItem)
        self.horizontalLayout_2.addWidget(self.tools)
        self.bar = QtWidgets.QStackedWidget(self.sideBar)
        self.bar.setMinimumSize(QtCore.QSize(270, 0))
        self.bar.setMaximumSize(QtCore.QSize(400, 16777215))
        self.bar.setStyleSheet("background-color: #232938;")
        self.bar.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.bar.setFrameShadow(QtWidgets.QFrame.Raised)
        self.bar.setObjectName("bar")
        self.Page1 = QtWidgets.QWidget()
        self.Page1.setObjectName("Page1")
        self.horizontalLayout_6 = QtWidgets.QHBoxLayout(self.Page1)
        self.horizontalLayout_6.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_6.setSpacing(0)
        self.horizontalLayout_6.setObjectName("horizontalLayout_6")
        self.pg1win = QtWidgets.QFrame(self.Page1)
        self.pg1win.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.pg1win.setFrameShadow(QtWidgets.QFrame.Raised)
        self.pg1win.setObjectName("pg1win")
        self.verticalLayout_9 = QtWidgets.QVBoxLayout(self.pg1win)
        self.verticalLayout_9.setContentsMargins(0, 9, 5, 0)
        self.verticalLayout_9.setSpacing(6)
        self.verticalLayout_9.setObjectName("verticalLayout_9")
        self.symtitle = QtWidgets.QLabel(self.pg1win)
        font = QtGui.QFont()
        font.setFamily("Segoe UI")
        font.setPointSize(10)
        font.setBold(True)
        font.setWeight(75)
        self.symtitle.setFont(font)
        self.symtitle.setStyleSheet("color: white;")
        self.symtitle.setAlignment(QtCore.Qt.AlignLeading|QtCore.Qt.AlignLeft|QtCore.Qt.AlignVCenter)
        self.symtitle.setObjectName("symtitle")
        self.verticalLayout_9.addWidget(self.symtitle)
        self.frame_2 = QtWidgets.QFrame(self.pg1win)
        self.frame_2.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.frame_2.setFrameShadow(QtWidgets.QFrame.Raised)
        self.frame_2.setObjectName("frame_2")
        self.horizontalLayout_5 = QtWidgets.QHBoxLayout(self.frame_2)
        self.horizontalLayout_5.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_5.setSpacing(6)
        self.horizontalLayout_5.setObjectName("horizontalLayout_5")
        self.autocntbtn = QtWidgets.QPushButton(self.frame_2)
        self.autocntbtn.setMaximumSize(QtCore.QSize(90, 16777215))
        self.autocntbtn.setStyleSheet("color: white;\n"
"border: 2px solid white;\n"
"border-radius: 5px;\n"
"padding: 5px;")
        self.autocntbtn.clicked.connect(
                lambda: (count_symbols(utils.Path.background), self.add_counts())
        )
        self.autocntbtn.setObjectName("autocntbtn")
        self.horizontalLayout_5.addWidget(self.autocntbtn)
        self.rmbgbtn = QtWidgets.QPushButton(self.frame_2)
        self.rmbgbtn.setMaximumSize(QtCore.QSize(110, 16777215))
        self.rmbgbtn.setStyleSheet("color: white;\n"
"border: 2px solid white;\n"
"border-radius: 5px;\n"
"padding: 5px;")
        self.rmbgbtn.clicked.connect(
                lambda: (remove_background_fast(utils.Path.original), self.image.update_image(utils.Path.background)))
        self.rmbgbtn.setObjectName("rmbgbtn")
        self.horizontalLayout_5.addWidget(self.rmbgbtn)

        from spinner import TransparentGradientSpinner

        # self.loadingbar = QtWidgets.QFrame(self.frame_2)
        # self.loadingbar.setMaximumSize(QtCore.QSize(40, 16777215))
        # self.loadingbar.setStyleSheet("border: 1px solid white;")
        # self.loadingbar.setFrameShape(QtWidgets.QFrame.StyledPanel)
        # self.loadingbar.setFrameShadow(QtWidgets.QFrame.Raised)
        # self.loadingbar.setObjectName("loadingbar")

        self.loadingbar = TransparentGradientSpinner(radius=15, line_width=5)
        self.horizontalLayout_5.addWidget(self.loadingbar)
        self.loadingbar.hide()

        self.verticalLayout_9.addWidget(self.frame_2)
        self.uploadpdf = QtWidgets.QPushButton(self.pg1win)
        self.uploadpdf.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        self.uploadpdf.setStyleSheet("QPushButton {\n"
"        color: white;\n"
"        border: 2px solid white;\n"
"        border-radius: 5px;\n"
"        padding: 3px;\n"
"    }")
        self.uploadpdf.adjustSize()
        # self.uploadpdf.resize(self.uploadpdf.minimumSizeHint())

        self.uploadpdf.setObjectName("uploadpdf")
        self.uploadpdf.clicked.connect(self.upload_pdf)
        self.verticalLayout_9.addWidget(self.uploadpdf)

        self.scrollArea = QtWidgets.QScrollArea(self.pg1win)
        self.scrollArea.setWidgetResizable(True)
        # self.scrollArea.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        self.scrollArea.setObjectName("scrollArea")
        self.scrollAreaWidgetContents_2 = QtWidgets.QWidget()
        # self.scrollAreaWidgetContents_2.setGeometry(QtCore.QRect(0, 0, 270, 613))
        self.scrollAreaWidgetContents_2.setObjectName("scrollAreaWidgetContents_2")
        self.verticalLayout_8 = QtWidgets.QVBoxLayout(self.scrollAreaWidgetContents_2)
        self.verticalLayout_8.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_8.setObjectName("verticalLayout_8")

        spacerItem1 = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_8.addItem(spacerItem1)
        self.scrollArea.setWidget(self.scrollAreaWidgetContents_2)
        self.verticalLayout_9.addWidget(self.scrollArea)
        self.horizontalLayout_6.addWidget(self.pg1win)
        self.bar.addWidget(self.Page1)
        self.Page2 = QtWidgets.QWidget()
        self.Page2.setObjectName("Page2")
        self.bar.addWidget(self.Page2)
        self.Page3 = QtWidgets.QWidget()
        self.Page3.setObjectName("Page3")
        self.bar.addWidget(self.Page3)
        self.Page4 = QtWidgets.QWidget()
        self.Page4.setObjectName("Page4")
        self.bar.addWidget(self.Page4)
        self.horizontalLayout_2.addWidget(self.bar)
        self.horizontalLayout.addWidget(self.sideBar)

        self.image = MovableZoomableSelectableImage(utils.Path.original)
        self.image.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.image.selectionChanged.connect(self.show_selection_info)

        self.horizontalLayout.addWidget(self.image)
        self.imageWin = QtWidgets.QFrame(self.centralwidget)
        self.imageWin.setMaximumSize(QtCore.QSize(270, 16777215))
        self.imageWin.setStyleSheet("border-left: 2px solid orange;\n"
"border-right: 2px solid orange;\n"
"border-top: 2px solid orange;\n"
"border-bottom: 2px solid orange;\n"
"border: 0px solid black;\n"
"margin: 0;\n"
"padding: 0;\n"
"background-color: white;")
        self.imageWin.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.imageWin.setFrameShadow(QtWidgets.QFrame.Raised)
        self.imageWin.setObjectName("imageWin")
        self.horizontalLayout_3 = QtWidgets.QHBoxLayout(self.imageWin)
        self.horizontalLayout_3.setContentsMargins(0, 0, 0, 0)
        self.horizontalLayout_3.setSpacing(0)
        self.horizontalLayout_3.setObjectName("horizontalLayout_3")
        self.legendwin = QtWidgets.QFrame(self.imageWin)
        self.legendwin.setMaximumSize(QtCore.QSize(16777215, 16777215))
        self.legendwin.setStyleSheet("border: 0;\n"
"padding: 0;\n"
"margin: 0;")
        self.legendwin.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.legendwin.setFrameShadow(QtWidgets.QFrame.Raised)
        self.legendwin.setObjectName("legendwin")
        self.verticalLayout_3 = QtWidgets.QVBoxLayout(self.legendwin)
        self.verticalLayout_3.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout_3.setSpacing(0)
        self.verticalLayout_3.setObjectName("verticalLayout_3")
        self.legend = QtWidgets.QFrame(self.legendwin)
        self.legend.setMinimumSize(QtCore.QSize(270, 300))
        self.legend.setMaximumSize(QtCore.QSize(270, 16777215))
        self.legend.setLayoutDirection(QtCore.Qt.LeftToRight)
        self.legend.setStyleSheet("border: 0px solid orange;\n"
"padding: 0;\n"
"margin: 0;\n"
"background-color: white;\n"
"\n"
"")
        self.legend.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.legend.setFrameShadow(QtWidgets.QFrame.Raised)
        self.legend.setObjectName("legend")
        self.verticalLayout = QtWidgets.QVBoxLayout(self.legend)
        self.verticalLayout.setContentsMargins(0, 0, 0, 0)
        self.verticalLayout.setSpacing(0)
        self.verticalLayout.setObjectName("verticalLayout")
        self.title = QtWidgets.QLabel(self.legend)
        self.title.setStyleSheet("font: bold;\n"
"text-decoration: underline;")
        self.title.setAlignment(QtCore.Qt.AlignCenter)
        self.title.setIndent(-4)
        self.title.setObjectName("title")
        self.verticalLayout.addWidget(self.title)
        self.verticalLayout_3.addWidget(self.legend)
        spacerItem2 = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        self.verticalLayout_3.addItem(spacerItem2)
        self.thumbnails = QtWidgets.QFrame(self.legendwin)
        self.thumbnails.setMinimumSize(QtCore.QSize(270, 300))
        self.thumbnails.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.thumbnails.setFrameShadow(QtWidgets.QFrame.Raised)
        self.thumbnails.setObjectName("thumbnails")
        self.verticalLayout_7 = QtWidgets.QVBoxLayout(self.thumbnails)
        self.verticalLayout_7.setObjectName("verticalLayout_7")
        self.label_3 = QtWidgets.QLabel(self.thumbnails)
        self.label_3.setStyleSheet("font: bold;\n"
"text-decoration: underline;")
        self.label_3.setAlignment(QtCore.Qt.AlignCenter)
        self.label_3.setObjectName("label_3")
        self.verticalLayout_7.addWidget(self.label_3)
        self.verticalLayout_3.addWidget(self.thumbnails)
        self.horizontalLayout_3.addWidget(self.legendwin)
        self.horizontalLayout.addWidget(self.imageWin)
        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)
        self.bar.setCurrentIndex(0)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "MainWindow"))
        self.cntlabel.setText(_translate("MainWindow", "COUNT"))
        self.label_5.setText(_translate("MainWindow", "ZONE"))
        self.label_6.setText(_translate("MainWindow", "NOTE"))
        self.symtitle.setText(_translate("MainWindow", "All Symbols"))
        self.autocntbtn.setText(_translate("MainWindow", "Auto Count"))
        self.rmbgbtn.setText(_translate("MainWindow", "Background Off"))
        self.uploadpdf.setText(_translate("MainWindow", "Upload PDF"))
        # self.tagname.setText(_translate("MainWindow", "A"))
        # self.tagcntbtm.setText(_translate("MainWindow", "20"))
        # self.tagcnttop.setText(_translate("MainWindow", "20"))
        self.title.setText(_translate("MainWindow", "LEGEND"))
        self.label_3.setText(_translate("MainWindow", "Thumbnails"))

    def show_selection_info(self, rect):
        # --- Crop and Save Selected Area ---
        if rect.width() > 5 and rect.height() > 5:
            # Get the current displayed pixmap from the image label
            full_pixmap = self.image.pixmap()
            if full_pixmap is not None:
                # Map selection rect to pixmap coordinates (since QLabel may be scaled)
                label_size = self.image.size()
                pixmap_size = full_pixmap.size()

                scale_x = pixmap_size.width() / label_size.width()
                scale_y = pixmap_size.height() / label_size.height()

                mapped_rect = QtCore.QRect(
                    int(rect.x() * scale_x),
                    int(rect.y() * scale_y),
                    int(rect.width() * scale_x),
                    int(rect.height() * scale_y)
                )

                # Extract cropped portion from the pixmap
                cropped_pixmap = full_pixmap.copy(mapped_rect)

                reply = QtWidgets.QMessageBox.question(
                    None,  # 👈 No parent, or you can use a QWidget
                    "Confirm Symbol Count",
                    "Are you sure you want to count this symbol?\nMake sure Zoom is Reset to 0 using Right-click!",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
                )

                # Save cropped image
                save_path = "./output/selection.png"
                utils.Path.selected = save_path
                cropped_pixmap.save(save_path, "PNG")
                utils.Path.selected = save_path
                scaled_pixmap = cropped_pixmap.scaled(42, 42, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                scaled_pixmap.save("./output/temp_cropped_selection.png", "PNG")

                if reply == QtWidgets.QMessageBox.Yes:
                    from auto_crop import auto_crop_adaptive
                    auto_crop_adaptive(
                        input_path=utils.Path.selected,
                        output_path=utils.Path.auto_cropped,
                        block_size=25, C=10, method='gaussian', morph_kernel=5, padding=0, min_area_ratio=0.0005)

                    count = match_and_count_symbol_template(utils.Path.background, utils.Path.auto_cropped)
                    # print(count)
                    # self.manual_count("temp_cropped_selection.png")
                    self.add_tag('Selection', "./output/temp_cropped_selection.png", str(count), str(count))
                # self.tagimg.clear()
                # new_pixmap = QtGui.QPixmap()
                # new_pixmap.load(save_path)  # Forces reload from disk
                # self.tagimg.setPixmap(new_pixmap)
                # self.tagimg.repaint()


    def upload_pdf(self):
        options = QtWidgets.QFileDialog.Options()
        options |= QtWidgets.QFileDialog.ReadOnly  # Optional, read-only mode
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            None,
            "Select PDF File",
            "",
            "PDF Files (*.pdf);;All Files (*)",
            options=options
        )
        utils.Path.pdf = file_path
        process_pdf()
        self.image.update_image(utils.Path.original)


    def add_tag(self, name, img_path, count_top, count_bottom, colors=['orange', 'cyan', 'lime', 'red', 'blue', 'green', 'yellow']):
        rand = random.randint(0, 6)
        color = colors[rand]
        tag = QtWidgets.QFrame(self.pg1win)
        tag.setMinimumSize(QtCore.QSize(0, 110))
        tag.setStyleSheet("background-color: #151820; border: none;")
        tag.setFrameShape(QtWidgets.QFrame.StyledPanel)
        tag.setFrameShadow(QtWidgets.QFrame.Raised)

        # Horizontal layout
        h_layout = QtWidgets.QHBoxLayout(tag)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(8)

        # Left color bar
        tagcolor = QtWidgets.QFrame(tag)
        tagcolor.setMaximumSize(QtCore.QSize(5, 16777215))
        tagcolor.setStyleSheet(f"background-color: {color}; border: none;")
        h_layout.addWidget(tagcolor)

        # Middle content frame
        inner_frame = QtWidgets.QFrame(tag)
        inner_frame.setStyleSheet("border: none;")
        v_layout = QtWidgets.QVBoxLayout(inner_frame)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_layout.setSpacing(4)

        # Tag name
        tagname = QtWidgets.QLabel(inner_frame)
        tagname.setText(name)
        tagname.setFont(QtGui.QFont("Segoe UI", weight=QtGui.QFont.Bold))
        tagname.setStyleSheet("color: white; border: none;")
        v_layout.addWidget(tagname)

        # Tag image
        tagimg = QtWidgets.QLabel(inner_frame)
        tagimg.setMaximumSize(QtCore.QSize(64, 64))
        pixmap = QtGui.QPixmap(img_path)
        # pixmap = pixmap.scaled(64, 64)
        tagimg.setPixmap(pixmap)
        tagimg.setFixedSize(pixmap.width() + 10, pixmap.height() + 10)
        tagimg.setStyleSheet("background-color: white; padding: 5px;")
        tagimg.setScaledContents(False)
        v_layout.addWidget(tagimg)

        # Bottom count
        tagcntbtm = QtWidgets.QLabel(inner_frame)
        tagcntbtm.setText(count_bottom)
        tagcntbtm.setFont(QtGui.QFont("Segoe UI", weight=QtGui.QFont.Bold))
        tagcntbtm.setStyleSheet("color: white; border: none;")
        v_layout.addWidget(tagcntbtm)

        h_layout.addWidget(inner_frame)

        # Right top count
        tagcnttop = QtWidgets.QLabel(tag)
        tagcnttop.setText(count_top)
        tagcnttop.setFont(QtGui.QFont("Segoe UI", weight=QtGui.QFont.Bold))
        tagcnttop.setStyleSheet("color: white;")
        tagcnttop.setMaximumSize(QtCore.QSize(25, 16777215))
        tagcnttop.setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)
        h_layout.addWidget(tagcnttop)

        # Finally, add tag to the layout in pg1win
        # self.verticalLayout_9.insertWidget(self.verticalLayout_9.count() - 1, tag)
        self.verticalLayout_8.insertWidget(self.verticalLayout_8.count() - 1, tag)


    def add_counts(self):
        files = os.listdir('./output_pages')
        number = 0
        for filename in files:
            if 'symbol' in filename:
                number += 1
                count = filename.split('_')[-1].split('.')[0]
                self.add_tag(f"Tag {number}", f"./output_pages/{filename}", f"{count}", f"Count {count}")




if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())
