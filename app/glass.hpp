#pragma once
#include <QtWidgets>
using Task = std::function<void()>;
inline QIcon glyph(QString name, bool dark = false) {
    static const QHash<QString, QString> paths = {
        {"update", "M20 5v5h-5M4 19v-5h5M20 10a8.3 8.3 0 0 0-15.8-1M4 14a8.3 8.3 0 0 0 15.8 1"},
        {"open", "M3 19V6a2 2 0 0 1 2-2h5l2.5 3H19a2 2 0 0 1 2 2v1M3 19l2.6-8h16.5L19 20H4z"},
        {"file", "M5 4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1ZM10 9l5 3-5 3z"},
        {"list", "M3 5h17M3 11h17M3 17h9M16 15l5 3-5 3z"},
        {"more", "M5 12h.1M12 12h.1M19 12h.1"},
        {"plus", "M12 5v14M5 12h14"},
        {"minimize", "M5 17h14"},
        {"maximize", "M5 5h14v14H5z"},
        {"restore", "M5 8h11v11H5zM8 8V5h11v11h-3"},
        {"close", "M6 6l12 12M18 6 6 18"},
        {"back", "M6 8H2V4M2 8a10 10 0 1 1 .8 10"},
        {"forward", "M18 8h4V4M22 8a10 10 0 1 0-.8 10"},
        {"play", "M6.5 4Q6.5 2.6 8 3.5L21 11.2Q22.2 12 21 12.8L8 20.5Q6.5 21.4 6.5 20Z"},
        {"pause", "M6 4h4v16H6zM14 4h4v16h-4z"},
        {"prev", "M5 5v14M19 5 9 12l10 7Z"},
        {"next", "M19 5v14M5 5l10 7-10 7Z"},
        {"sound", "M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8M19 5q7 7 0 14"},
        {"mute", "M3 9h4l5-5v16l-5-5H3zM16 9l6 6M22 9l-6 6"},
        {"full", "M9 4H4v5M15 4h5v5M20 15v5h-5M9 20H4v-5"},
        {"unfull", "M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5"},
        {"cc", "M4 5H20Q22 5 22 7V17Q22 19 20 19H4Q2 19 2 17V7Q2 5 4 5ZM10.3 10Q6 7 6 12Q6 17 10.3 "
               "14M18 10Q13.7 7 13.7 12Q13.7 17 18 14"},
        {"tune", "M4 7h4M13 7h7M4 17h8M17 17h3M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 17a2.5 2.5 0 "
                 "1 1-5 0 2.5 2.5 0 1 1 5 0"},
        {"repeat", "M3 11V9Q3 6 6 6H20l-3-3M20 6l-3 3M21 13v2q0 3-3 3H4l3 3M4 18l3-3"},
        {"shuffle",
         "M3 6h2Q8 6 12 12T19 18h2l-3-3M21 18l-3 3M3 18h2q2 0 5-4M14 10q3-4 5-4h2l-3-3M21 6l-3 3"},
        {"mini", "M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2ZM12 11h7v6h-7z"},
        {"clock", "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2"},
        {"save", "M12 3v11M7 10l5 5 5-5M4 16v4h16v-4"},
        {"camera", "M3 7h5l2-3h4l2 3h5v13H3zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0"},
        {"up", "M5 15l7-7 7 7"},
        {"down", "M5 9l7 7 7-7"},
        {"stop", "M6 6h12v12H6z"},
        {"info", "M12 11v6M12 7h.1M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0"},
        {"left", "M15 5l-7 7 7 7"},
        {"right", "M9 5l7 7-7 7"},
        {"check", "M4 12l5 5L20 6"},
    };
    static QHash<QString, QIcon> cache;
    auto key = name + (dark ? "-dark" : "");
    if (!cache.contains(key)) {
        QString color = dark ? "#202023" : "#fafafa";
        auto filled = QStringList{"play", "pause", "next", "prev", "stop"}.contains(name);
        QString extra;
        if (name == "back" || name == "forward")
            extra = R"(<path d="M6.8 11l2-1v6M14.4 10q-2 0-2 3t2 3q2 0 2-3t-2-3" stroke-width="1.35"/>)";
        QString svg =
            QString(
                R"(<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 24 24" fill="%1" stroke="%2" stroke-width="%3" stroke-linecap="round" stroke-linejoin="round"><path d="%4"/>%5</svg>)")
                .arg(filled ? color : "none", color, name == "more" ? "3.6" : "1.8", paths[name], extra);
        QPixmap pix;
        pix.loadFromData(svg.toUtf8(), "SVG");
        cache[key] = QIcon(pix);
        cache[key].addPixmap(pix, QIcon::Selected);
    }
    return cache[key];
}

inline QString clockText(double value) {
    int s = qMax(0, int(value));
    return (s >= 3600 ? QString::number(s / 3600) + ":" : "") +
           QString("%1:%2").arg(s / 60 % 60, 2, 10, QChar('0')).arg(s % 60, 2, 10, QChar('0'));
}
inline QString titleOf(QString file) {
    return QFileInfo(file).fileName();
}
inline QLabel *label(QString text, QString style = "") {
    auto l = new QLabel;
    l->setTextFormat(Qt::PlainText);
    l->setText(text);
    l->setObjectName(style);
    return l;
}
inline QPushButton *button(QString symbol, QString tip, Task fn, QString text = "", QString style = "") {
    auto b = new QPushButton(text);
    b->setAccessibleName(tip);
    b->setToolTip(tip);
    b->setObjectName(style);
    b->setCursor(Qt::PointingHandCursor);
    b->setFocusPolicy(Qt::NoFocus);
    if (!symbol.isEmpty())
        b->setIcon(glyph(symbol, style == "primary"));
    b->setIconSize(QSize(20, 20));
    b->setFixedHeight(36);
    if (text.isEmpty())
        b->setFixedWidth(36);
    QObject::connect(b, &QPushButton::clicked, b, std::move(fn));
    return b;
}
inline QHBoxLayout *row(int gap = 4) {
    auto r = new QHBoxLayout;
    r->setSpacing(gap);
    r->setContentsMargins(0, 0, 0, 0);
    return r;
}
class Glass : public QWidget {
  public:
    explicit Glass(QWidget *parent) : QWidget(parent) { hide(); }
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        QRectF r = QRectF(rect()).adjusted(0.6, 0.6, -0.6, -0.6);
        QLinearGradient g(0, 0, width() * .16, height());
        g.setColorAt(0, QColor(61, 61, 64, 194));
        g.setColorAt(1, QColor(24, 24, 26, 201));
        p.setBrush(g);
        p.setPen(QColor(255, 255, 255, 51));
        p.drawRoundedRect(r, 19, 19);
    }
};
class Scrub : public QSlider {
  public:
    Scrub(int max, QString name) : QSlider(Qt::Horizontal) {
        setRange(0, max);
        setFocusPolicy(Qt::NoFocus);
        setAccessibleName(name);
        setCursor(Qt::PointingHandCursor);
    }
    void slide(QMouseEvent *ev) {
        setSliderPosition(
            QStyle::sliderValueFromPosition(0, maximum(), ev->x() - 6, qMax(1, width() - 12)));
    }
    void mousePressEvent(QMouseEvent *ev) override {
        if (ev->button() == Qt::LeftButton) {
            setSliderDown(true);
            slide(ev);
        }
    }
    void mouseMoveEvent(QMouseEvent *ev) override {
        if (isSliderDown())
            slide(ev);
    }
    void mouseReleaseEvent(QMouseEvent *ev) override {
        if (isSliderDown()) {
            slide(ev);
            setSliderDown(false);
        }
    }
};
inline const char *theme = R"(
QWidget {color: #fafafa; font-size:14px; selection-background-color:#646466; selection-color:white; }
QLabel { background: transparent; }
QLabel#title { font-size:19px; font-weight:600; }
QLabel#hero {font-size:34px;font-weight:700; }
QLabel#muted { color: #d0d0d2; font-size:13px; }
QLabel#eyebrow {color:#ceced0; font-size:11px; font-weight:600; letter-spacing:2px;}
QPushButton { border:1px solid transparent; border-radius:10px; background:transparent; padding:0px; }
QPushButton#row { text-align:left; padding-left:11px; padding-right:8px; }
QPushButton#soft, QLineEdit {background:rgba(255,255,255,24); border:1px solid rgba(255,255,255,36);border-radius:10px; padding:6px 10px;}
QPushButton:hover, QPushButton#row:hover, QPushButton#soft:hover, QPushButton:checked {background:rgba(255,255,255,43);border-color:rgba(255,255,255,34);}
QPushButton:pressed { background:rgba(255,255,255,64); }
QPushButton#primary {background:#f6f6f6; color:#222225; font-weight:600; border-radius:13px;}
QPushButton#primary:hover {background:#d9d9da;}
QPushButton:disabled {color:#aaa;}
QLineEdit:focus { border-color:rgba(255,255,255,110); }
QSlider {min-height:18px; background:transparent;}
QSlider::groove:horizontal{height:4px;background:rgba(255,255,255,53);border-radius:2px;}
QSlider::sub-page:horizontal {background:#f5f5f6;border-radius:2px;}
QSlider::handle:horizontal {width:12px;margin:-4px 0;background:white;border-radius:6px;}
QListWidget,QScrollArea,QScrollArea>QWidget>QWidget,QAbstractScrollArea>QWidget {background: transparent; border:none; outline:none;}
QListWidget::item {padding:11px 6px; border-radius:9px;}
QListWidget::item:hover { background:rgba(255,255,255,22); }
QListWidget::item:selected {background:rgba(255,255,255,40);color:white;}
QScrollBar:vertical {background:transparent;width:7px;margin:1px;}
QScrollBar::handle:vertical {background:rgba(255,255,255,82); border-radius:3px;min-height:24px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QDialog {background:#27272a;}
QToolTip,QMenu {color:white;background:#303032;border:1px solid #575758;padding:5px;}
QMenu::item:selected{background:#505052;}
)";
class Landscape : public QWidget {
  public:
    using QWidget::QWidget;
    QPixmap background, softened;
    void paintEvent(QPaintEvent *) override {
        if (background.size() != size()) {
            background = QPixmap(size());
            draw();
            softened = background.scaled(size() / 24, Qt::IgnoreAspectRatio, Qt::SmoothTransformation);
        }
        QPainter p(this);
        p.drawPixmap(0, 0, background);
        p.setRenderHint(QPainter::SmoothPixmapTransform);
        for (auto pane : findChildren<QWidget *>(QString(), Qt::FindDirectChildrenOnly)) {
            if (pane->isVisible()) {
                QPainterPath clip;
                clip.addRoundedRect(pane->geometry(), 19, 19);
                p.setClipPath(clip);
                p.drawPixmap(rect(), softened);
            }
        }
    }
    void draw() {
        QPainter p(&background);
        p.setRenderHint(QPainter::Antialiasing);
        int w = width(), h = height();
        QLinearGradient sky(0, 0, 0, h);
        sky.setColorAt(0, QColor("#131315"));
        sky.setColorAt(.59, QColor("#99999a"));
        sky.setColorAt(1, QColor("#171719"));
        p.fillRect(rect(), sky);
        QPointF c(w * .73, h * .32);
        double r = qMin(w, h) * .108;
        QRadialGradient glow(c, r * 3);
        glow.setColorAt(0, QColor(255, 255, 245, 164));
        glow.setColorAt(1, Qt::transparent);
        p.fillRect(rect(), glow);
        p.setPen(Qt::NoPen);
        p.setBrush(QColor(244, 243, 238, 208));
        p.drawEllipse(c, r, r);
        for (int i = 0; i < 5; i++) {
            QPainterPath hill;
            hill.moveTo(0, h);
            for (int x = 0; x <= w + 2; x += 2) {
                double a = x / double(w);
                double y = .54 + i * .085 + .09 * sin(7 * a + 1.5 * i) + .055 * cos(15 * a + i) +
                           .021 * sin(43 * a + 4 * i) + .005 * sin(130 * a + i);
                hill.lineTo(x, y * h);
            }
            hill.lineTo(w, h);
            hill.closeSubpath();
            int v = 100 - i * 20;
            QLinearGradient g(0, h * (.38 + i * .085), 0, h);
            g.setColorAt(0, QColor(v, v, v + 2));
            g.setColorAt(1, QColor(12, 12, 13));
            p.fillPath(hill, g);
        }
    }
};
