from PyQt5.QtWidgets import QWidget, QApplication
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPainter, QColor, QPen, QConicalGradient
import sys

class TransparentGradientSpinner(QWidget):
    def __init__(self, parent=None, radius=40, line_width=6):
        super().__init__(parent)
        self.angle = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.rotate)
        self.timer.start(10)  # adjust for speed

        self.radius = int(radius)
        self.line_width = int(line_width)

        size = (radius + line_width) * 2
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def rotate(self):
        self.angle = (self.angle + 3) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.translate(self.width() // 2, self.height() // 2)
        painter.rotate(self.angle)

        # Create gradient with transparency
        gradient = QConicalGradient(0, 0, -90)
        gradient.setColorAt(0.00, QColor(66, 133, 244, 255))  # Deep Blue
        gradient.setColorAt(0.25, QColor(0, 180, 255, 220))  # Cyan-Blue, slightly transparent
        gradient.setColorAt(0.5, QColor(0, 160, 255, 150))  # Soft Cyan, more transparent
        gradient.setColorAt(0.75, QColor(0, 150, 255, 60))  # Fading cyan tail
        gradient.setColorAt(1.00, QColor(66, 133, 244, 0))  # Transparent blue end

        pen = QPen()
        pen.setWidth(self.line_width)
        pen.setBrush(gradient)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)

        # Draw full circular arc
        painter.drawArc(
            int(-self.radius),
            int(-self.radius),
            int(self.radius * 2),
            int(self.radius * 2),
            0,
            360 * 16
        )

    def toggle_visibility(self):
        """Toggles spinner visibility on/off."""
        if self.isVisible():
            self.hide()  # hides the spinner completely
        else:
            self.show()

# if __name__ == "__main__":
#     app = QApplication(sys.argv)
#     spinner = TransparentGradientSpinner(radius=15, line_width=5)
#     spinner.show()
#
#
#     def toggle():
#         spinner.toggle_visibility()

    # QTimer.singleShot(2000, toggle)
    # QTimer.singleShot(4000, toggle)

    # sys.exit(app.exec_())
