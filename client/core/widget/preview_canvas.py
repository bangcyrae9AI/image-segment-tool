from PyQt5.QtCore import Qt, QRectF, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QGraphicsScene, QGraphicsView


class PreviewCanvas(QGraphicsView):
    zoom_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.item = self.scene().addPixmap(QPixmap())
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMinimumSize(320, 240)
        self.setAccessibleName("이미지 미리보기. 마우스 휠로 확대하고 끌어서 이동할 수 있습니다.")
        self.fit_mode = True
        self.empty_text = "이미지를 끌어 놓아 시작하세요"
        self.set_background("checker")

    def set_background(self, name):
        if name == "checker":
            tile = QPixmap(32, 32)
            tile.fill(QColor("#ffffff"))
            painter = QPainter(tile)
            painter.fillRect(0, 0, 16, 16, QColor("#dce2eb"))
            painter.fillRect(16, 16, 16, 16, QColor("#dce2eb"))
            painter.end()
            self.setBackgroundBrush(QBrush(tile))
        else:
            self.setBackgroundBrush(QColor({"white": "#ffffff", "black": "#151a23",
                                           "gray": "#838b99"}[name]))
        self.viewport().update()

    def set_image(self, image, reset=False):
        old_size = self.item.pixmap().size()
        self.item.setPixmap(QPixmap.fromImage(image))
        self.scene().setSceneRect(QRectF(image.rect()))
        if reset or old_size != image.size() or self.fit_mode:
            self.fit_image()
        self.viewport().update()

    def clear_image(self):
        self.item.setPixmap(QPixmap())
        self.scene().setSceneRect(QRectF())
        self.viewport().update()

    def fit_image(self):
        self.fit_mode = True
        if not self.item.pixmap().isNull():
            self.fitInView(self.item, Qt.KeepAspectRatio)
            self.zoom_changed.emit(round(self.transform().m11() * 100))

    def actual_size(self):
        self.fit_mode = False
        self.resetTransform()
        self.zoom_changed.emit(100)

    def zoom_by(self, factor):
        current = self.transform().m11()
        target = min(8.0, max(0.05, current * factor))
        self.fit_mode = False
        self.scale(target / current, target / current)
        self.zoom_changed.emit(round(target * 100))

    def wheelEvent(self, event):
        if not self.item.pixmap().isNull():
            self.zoom_by(1.2 if event.angleDelta().y() > 0 else 1 / 1.2)
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit_mode:
            self.fit_image()

    def drawForeground(self, painter, rect):
        if not self.item.pixmap().isNull():
            return
        painter.save()
        painter.resetTransform()
        painter.fillRect(self.viewport().rect(), QColor("#eef2f7"))
        painter.setPen(QColor("#56647a"))
        painter.drawText(self.viewport().rect(), Qt.AlignCenter, self.empty_text)
        painter.restore()


def comparison_image(original, result, percent):
    canvas = original.convertToFormat(QImage.Format_RGBA8888)
    width = round(canvas.width() * percent / 100)
    painter = QPainter(canvas)
    painter.setCompositionMode(QPainter.CompositionMode_Source)
    painter.setClipRect(width, 0, canvas.width() - width, canvas.height())
    painter.drawImage(0, 0, result)
    painter.setClipping(False)
    painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
    painter.setPen(QPen(QColor("#2f5bea"), max(2, canvas.width() // 500)))
    painter.drawLine(width, 0, width, canvas.height())
    painter.end()
    return canvas
