from art import DARK, MUTED, WHITE, icon, scenery
from media import stamp
from PyQt5.QtCore import QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPixmap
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
QWidget {color:#f8f8f8; font-size:14px;}
QMainWindow,QDialog,QWidget#shell,QMessageBox {background:#000000;}
QWidget#bar,QWidget#bottom {background:#060606;}
QWidget#side {background:#0b0b0b; border-left:1px solid #242424;}
QWidget#bar { border-bottom: 1px solid #222222; }
QWidget#bottom {border-top:1px solid #222222;}
QLabel#word {font-size:18px; font-weight:700;}
QLabel#hero {font-size:42px; font-weight:700; letter-spacing:-1px;}
QLabel#hint {font-size:16px; color:#bdbdbd;}
QLabel#title {font-size:16px; font-weight:600;}
QLabel#dim {font-size:13px; color:#b2b2b2;}
QLabel#count {font-weight:600; font-size:12px; color:#7be6c9; padding:4px 8px; background:#102921;border-radius:7px;}
QLabel#toast {font-size:14px; font-weight:600; background:rgba(20,20,20,228); color:white; padding:9px 15px; border-radius:9px;}
QPushButton {border:0; border-radius:8px; background:transparent; padding:0 8px; font-weight:500;}
QPushButton:hover,QPushButton:checked {background:#202020;}
QPushButton:pressed {background:#353535;}
QPushButton:disabled {color:#757575;}
QPushButton#soft,QPushButton#chip {background:#151515;border:1px solid #303030;}
QPushButton#soft:hover,QPushButton#chip:hover {background:#242424;}
QPushButton#ghost {border:1px solid #444444; color:#f5f5f5; background:rgba(11,11,11,220); padding:0 18px;font-size:15px;font-weight:600;}
QPushButton#ghost:hover {background:#202020;}
QPushButton#primary,QPushButton#go {background:#65e8c5; color:#031912; font-weight:600; font-size:15px; padding:0 18px;}
QPushButton#go {padding:0;border-radius:23px;}
QPushButton#primary:hover,QPushButton#go:hover {background:#8ef3d6;}
QPushButton#primary:pressed,QPushButton#go:pressed {background:#4bc9a8;}
QPushButton#item {background:#121212; text-align:left; padding:0 14px;}
QPushButton#item:hover {background:#232323;}
QPushButton#update {color:#78e8c4; background:#0a1512; border:1px solid #214538; padding:0 12px;}
QPushButton#update:hover {background:#16382c;}
QPushButton#link {color:#74e2c5; font-size:13px;}
QMenu {background:#101010; border:1px solid #303030; padding:6px;}
QMenu::item {padding:7px 25px 7px 12px; border-radius:5px;}
QMenu::item:selected {background:#292929;}
QMenu::item:disabled {color:#909090;}
QMenu::separator {height:1px; background:#333333; margin:5px 8px;}
QToolTip {background:#202020; color:white; padding:4px; border:1px solid #3b3b3b;}
QListWidget {background:transparent; border:0; padding:0; outline:none;}
QListWidget::item {border-radius:6px; padding:11px 7px; margin:2px; color:#dbdbdb;}
QListWidget::item:hover {background:#1c1c1c;}
QListWidget::item:selected {background:#102822; color:#83f3d6;}
QLineEdit,QDoubleSpinBox,QSpinBox,QComboBox {background:#080808; color:white; border:1px solid #333333; border-radius:6px; padding:7px; selection-background-color:#28776c;}
QLineEdit:focus {border-color:#57cdb3;}
QComboBox QAbstractItemView {background:#101010; color:white;selection-background-color:#275755;}
QScrollBar:vertical {width:8px; background:transparent;}
QScrollBar::handle:vertical {background:#494949; border-radius:4px; min-height:24px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QSlider::groove:horizontal {height:4px; border-radius:2px; background:#3b3b3b;}
QSlider::sub-page:horizontal {background:#64e2c1; border-radius:2px;}
QSlider::handle:horizontal {background:#f7f7f7; width:12px; margin:-4px 0; border-radius:6px;}
QDialog QPushButton {min-height:34px; background:#252525; padding:0 16px;}
QDialog QPushButton:hover {background:#373737;}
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


class Screen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.image = None
        self.caption = ""
        self.caption_scale = 1.0
        self.rotation = 0
        self.mode = "Fit"
        self.click = QTimer(self, singleShot=True, interval=240)
        self.click.timeout.connect(window.toggle)
        self.no_click = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.black)
        w, h = self.width(), self.height()
        if self.image is not None:
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.translate(w / 2, h / 2)
            p.rotate(self.rotation)
            if self.rotation % 180:
                w, h = h, w
            ratio = {"16:9": 16 / 9, "4:3": 4 / 3, "Stretch": w / max(1, h)}.get(
                self.mode, self.image.width() / self.image.height()
            )
            rw = (max if self.mode == "Fill" else min)(w, h * ratio)
            rh = rw / ratio
            p.drawImage(QRectF(-rw / 2, -rh / 2, rw, rh), self.image)
            p.restore()
        else:
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, self.window.status)
        if self.caption:
            w, h = self.width(), self.height()
            font = QFont(self.font())
            font.setPixelSize(round(max(15, min(w / 34, h / 17)) * self.caption_scale))
            font.setWeight(QFont.DemiBold)
            p.setFont(font)
            flags = Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap
            b = self.rect().adjusted(round(0.045 * w), 0, -round(0.045 * w), -round(0.064 * h))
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

    def mouseMoveEvent(self, e):
        self.window.show_controls()

    def wheelEvent(self, e):
        v = e.angleDelta().y()
        if v:
            self.window.change_volume(5 if v > 0 else -5)
