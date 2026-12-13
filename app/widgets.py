from art import DARK, MUTED, WHITE, icon, scenery
from media import stamp
from PyQt5.QtCore import QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

STYLE = """
QWidget {color:#eef6ff; font-size:14px;}
QMainWindow,QDialog,QWidget#shell,QMessageBox {background:#050c19;}
QWidget#bar {background:#091423;}
QWidget#side {background:#0b1728; border-left:1px solid #213247;}
QWidget#bar {border-bottom:1px solid #1b2b40;}
QWidget#bottom QLabel#dim {color:#f1f1f2;}
QWidget#bottom QPushButton:hover,QWidget#bottom QPushButton:checked {background:rgba(255,255,255,48);}
QWidget#bottom QPushButton#chip {background:rgba(255,255,255,22);border:1px solid rgba(255,255,255,49);}
QWidget#bottom QPushButton#chip:hover {background:rgba(255,255,255,49);}
QWidget#bottom QPushButton#go {background:#f6f6f6;}
QWidget#bottom QPushButton#go:hover {background:#dedede;}
QWidget#bottom QSlider::groove:horizontal {background:rgba(255,255,255,64);}
QWidget#bottom QSlider::sub-page:horizontal {background:#f4f4f4;}
QLabel#word {font-size:18px; font-weight:700;}
QLabel#hero {font-size:42px; font-weight:700; letter-spacing:-1px;}
QLabel#hint {font-size:16px; color:#b4c9df;}
QLabel#title {font-size:16px; font-weight:600;}
QLabel#dim {font-size:13px; color:#b4c6de;}
QLabel#count {font-weight:600; font-size:12px; color:#91dcff; padding:4px 8px; background:#123556; border-radius:8px;}
QLabel#toast {font-size:14px; font-weight:600; background:rgba(10,26,46,235); color:#effaff; padding:9px 15px; border-radius:10px; border:1px solid #284763;}
QPushButton {border:0; border-radius:9px; background:transparent; padding:0 8px; font-weight:500;}
QPushButton:hover,QPushButton:checked {background:#1d324c;}
QPushButton:pressed {background:#294b6b;}
QPushButton:disabled {color:#74869b;}
QPushButton#soft,QPushButton#chip {background:#122338; border:1px solid #293f59;}
QPushButton#soft:hover,QPushButton#chip:hover {background:#1d3d5e; border-color:#3778a5;}
QPushButton#ghost {border:1px solid #415b77; color:#e6f3ff; background:rgba(14,29,48,215); padding:0 18px; font-size:15px; font-weight:600;}
QPushButton#ghost:hover {background:#193552; border-color:#69cfff;}
QPushButton#primary,QPushButton#go {background:#65ccff; color:#04192b; font-weight:600; font-size:15px; padding:0 18px;}
QPushButton#go {padding:0; border-radius:23px;}
QPushButton#primary:hover,QPushButton#go:hover {background:#96ddff;}
QPushButton#primary:pressed,QPushButton#go:pressed {background:#42adea;}
QPushButton#item {background:#0e1e33; border:1px solid #192f48; text-align:left; padding:0 14px;}
QPushButton#item:hover {background:#163352; border-color:#316997;}
QPushButton#link {color:#78d2ff; font-size:13px;}
QMenu {background:#0d1c30; border:1px solid #2a415c; padding:6px;}
QMenu::item {padding:7px 24px 7px 12px; border-radius:6px;}
QMenu::item:selected {background:#1b4162; color:#f2fbff;}
QMenu::item:disabled {color:#90a5bf;}
QMenu::separator {height:1px; background:#273c55; margin:5px 8px;}
QToolTip {background:#13283f; color:#effaff; padding:4px; border:1px solid #335276;}
QListWidget {background:transparent; border:0; padding:0; outline:none;}
QListWidget::item {border-radius:7px; padding:11px 7px; margin:2px; color:#d4e3f6;}
QListWidget::item:hover {background:#112b48;}
QListWidget::item:selected {background:#113955; color:#8bddff;}
QLineEdit,QDoubleSpinBox,QSpinBox,QComboBox {background:#061222; color:#f1f7ff; border:1px solid #293e58; border-radius:7px; padding:7px; selection-background-color:#165782;}
QLineEdit:focus {border-color:#55bff9;}
QComboBox QAbstractItemView {background:#0d1c30; color:white; selection-background-color:#155780;}
QScrollBar:vertical {width:8px; background:transparent;}
QScrollBar::handle:vertical {background:#415e7b; border-radius:4px; min-height:24px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QSlider::groove:horizontal {height:4px; border-radius:2px; background:#304661;}
QSlider::sub-page:horizontal {background:#65ccff; border-radius:2px;}
QSlider::handle:horizontal {background:#e6f7ff; width:12px; margin:-4px 0; border-radius:6px;}
QDialog QPushButton {min-height:34px; background:#172c45; padding:0 16px;}
QDialog QPushButton:hover {background:#254769;}
"""


def box(parent=None, vertical=False, margin=(0, 0, 0, 0), spacing=6):
    layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(*margin)
    layout.setSpacing(spacing)
    return layout


def label(text, kind=""):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(text)
    w.setObjectName(kind)
    return w


def button(pic, tip, callback, text="", kind="", color=WHITE, size=20, width=36, height=36):
    b = QPushButton()
    b.setObjectName(kind)
    if pic:
        b.setIcon(icon(pic, color))
        b.setIconSize(QSize(size, size))
    if text:
        b.setText(("  " if pic else "") + text.replace("&", "&&"))
    elif width:
        b.setFixedWidth(width)
        b.setStyleSheet("padding:0px;")
    b.setFixedHeight(height)
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setFocusPolicy(Qt.NoFocus)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: callback())
    return b


class LineSlider(QSlider):
    def __init__(self, low, high, value):
        super().__init__(Qt.Horizontal)
        self.setRange(low, high)
        self.setValue(value)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)

    def update_x(self, x):
        v = self.minimum() + (self.maximum() - self.minimum()) * (x - 6) / max(1, self.width() - 12)
        self.setValue(round(v))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.update_x(e.x())

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self.update_x(e.x())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.update_x(e.x())
            self.setSliderDown(False)


class Timeline(LineSlider):
    def __init__(self):
        super().__init__(0, 100000, 0)
        self.setFixedHeight(22)
        self.setMouseTracking(True)
        self.setAccessibleName("Video position")
        self.duration = 0
        self.markers = []

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)
        if self.duration:
            frac = min(1, max(0, (e.x() - 6) / max(1, self.width() - 12)))
            QToolTip.showText(e.globalPos(), stamp(frac * self.duration), self)

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.duration:
            p = QPainter(self)
            p.setPen(QPen(QColor("#ffcc7b"), 2))
            for t in self.markers:
                x = int(6 + (self.width() - 12) * t / self.duration)
                p.drawLine(x, 3, x, self.height() - 3)
            p.end()


class Home(QWidget):
    def __init__(self, window):
        super().__init__()
        self.bg = QPixmap()
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        outer = box(self, True, spacing=0)
        outer.addStretch(9)
        self.content = box(vertical=True, spacing=10)
        outer.addLayout(self.content)
        self.heading = label("Ready to play", "hero")
        self.hint = label("Drop a video or folder here to get started.", "hint")
        self.content.addWidget(self.heading)
        self.content.addWidget(self.hint)
        self.content.addSpacing(13)
        row = box(spacing=12)
        row.addWidget(
            button(
                "play",
                "Open video  ·  Ctrl+O",
                window.browse,
                "Open video",
                "primary",
                DARK,
                17,
                height=46,
            )
        )
        row.addWidget(
            button(
                "open",
                "Open folder  ·  Ctrl+Shift+O",
                window.folder,
                "Open folder",
                "ghost",
                size=20,
                height=46,
            )
        )
        row.addStretch()
        self.content.addLayout(row)
        outer.addStretch(11)

    def resizeEvent(self, event):
        self.content.setContentsMargins(round(self.width() * 0.077), 0, 0, 0)
        self.heading.setStyleSheet("font-size: %dpx;" % max(29, min(46, int(self.width() / 22))))
        self.hint.setStyleSheet("font-size: %dpx;" % max(13, min(16, int(self.width() / 52))))
        super().resizeEvent(event)

    def paintEvent(self, event):
        if self.bg.size() != self.size():
            self.bg = scenery(self.size())
        p = QPainter(self)
        p.drawPixmap(0, 0, self.bg)
        p.end()


class GlassBar(QWidget):
    """Render a frosted strip from the visible video, without capturing the desktop."""

    def __init__(self, parent, screen):
        super().__init__(parent, objectName="bottom")
        self.video = screen

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(bounds, 23, 23)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipPath(shape)
        video = self.video
        if video.image is not None and video.target is not None:
            # Sample just the strip at quarter resolution. A second area average
            # and bilinear enlargement soften details without filtering the video.
            sample = QImage(max(1, w // 4), max(1, h // 4), QImage.Format_RGB32)
            sample.fill(Qt.black)
            q = QPainter(sample)
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            q.scale(sample.width() / w, sample.height() / h)
            q.translate(-self.x(), -self.y())
            q.setClipRect(video.rect())
            q.translate(video.width() / 2, video.height() / 2)
            q.rotate(video.rotation)
            q.drawImage(video.target, video.image)
            q.end()
            soft = sample.scaled(
                max(1, w // 23), max(1, h // 23), Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            )
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self.rect(), soft)
        tint = QLinearGradient(0, 0, 0, h)
        tint.setColorAt(0, QColor(48, 49, 52, 193))
        tint.setColorAt(1, QColor(23, 24, 26, 213))
        p.fillRect(self.rect(), tint)
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 55), 1))
        p.drawPath(shape)
        p.end()


class Screen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.image = None
        self.target = None
        self.caption = ""
        self.caption_scale = 1.0
        self.rotation = 0
        self.mode = "Fit"
        self.click = QTimer(self, singleShot=True, interval=240)
        self.click.timeout.connect(window.toggle)
        self.no_click = False

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        if self.image is not None:
            p.save()
            p.translate(w / 2, h / 2)
            p.rotate(self.rotation)
            if self.rotation % 180:
                w, h = h, w
            iw, ih = self.image.width(), self.image.height()
            scale = self.devicePixelRatioF()
            if self.mode == "Actual size (1:1)":
                rw, rh = iw / scale, ih / scale
            else:
                ratio = {"16:9": 16 / 9, "4:3": 4 / 3, "Stretch": w / max(1, h)}.get(
                    self.mode, iw * self.window.p.pixel_aspect / ih
                )
                rw = (max if self.mode == "Fill" else min)(w, h * ratio)
                rh = rw / ratio
            native = round(rw * scale) == iw and round(rh * scale) == ih
            if native:
                # Align both edges to physical pixels, including on HiDPI displays.
                x = round((w * scale - iw) / 2) / scale - w / 2
                y = round((h * scale - ih) / 2) / scale - h / 2
                target = QRectF(x, y, iw / scale, ih / scale)
            else:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                target = QRectF(-rw / 2, -rh / 2, rw, rh)
            # Skip the background fill whenever the picture covers the viewport.
            if rw < w or rh < h:
                p.save()
                p.resetTransform()
                p.fillRect(self.rect(), Qt.black)
                p.restore()
            self.target = target
            p.drawImage(target, self.image)
            p.restore()
        else:
            p.fillRect(self.rect(), Qt.black)
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, self.window.status)
        if self.caption:
            w, h = self.width(), self.height()
            font = QFont(self.font())
            font.setPixelSize(round(max(15, min(w / 34, h / 17)) * self.caption_scale))
            font.setWeight(QFont.DemiBold)
            p.setFont(font)
            flags = Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap
            margin = round(0.064 * h)
            if self.window.bottom.isVisible():
                margin = max(margin, h - self.window.bottom.y() + 14)
            b = self.rect().adjusted(round(0.045 * w), 0, -round(0.045 * w), -margin)
            r = p.boundingRect(b, flags, self.caption)
            p.fillRect(r.adjusted(-9, -3, 9, 4), QColor(0, 0, 0, 166))
            p.setPen(Qt.white)
            p.drawText(b, flags, self.caption)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.no_click = False
        elif e.button() == Qt.RightButton:
            self.window.more(e.globalPos())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and not self.no_click:
            self.click.start()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.no_click = True
            self.click.stop()
            self.window.full()

    def wheelEvent(self, e):
        v = e.angleDelta().y()
        if v:
            self.window.change_volume(5 if v > 0 else -5)
