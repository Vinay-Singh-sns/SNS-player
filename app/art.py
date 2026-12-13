"""Resolution-independent original artwork and controls for SNS."""

import math
import random
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt5.QtSvg import QSvgRenderer

MINT = "#62e6c2"
MUTED = "#acacac"
WHITE = "#f7f7f7"
DARK = "#071510"
LOGO = str(Path(__file__).with_name("sns-player.svg"))
paths = {
    "update": "M20 5v5h-5M4 19v-5h5M20 10a8.3 8.3 0 0 0-15.8-1M4 14a8.3 8.3 0 0 0 15.8 1",
    "open": "M3 19V6a2 2 0 0 1 2-2h5l2.5 3H19a2 2 0 0 1 2 2v1M3 19l2.6-8h16.5L19 20H4z",
    "file": "M5 4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1ZM10 9l5 3-5 3z",
    "list": "M3 5h17M3 11h17M3 17h9M16 15l5 3-5 3z",
    "more": "M5 12h.1M12 12h.1M19 12h.1",
    "plus": "M12 5v14M5 12h14",
    "close": "M6 6l12 12M18 6 6 18",
    "back": "M6 8H2V4M2 8a10 10 0 1 1 .8 10",
    "forward": "M18 8h4V4M22 8a10 10 0 1 0-.8 10",
    "play": "M6.5 4Q6.5 2.6 8 3.5L21 11.2Q22.2 12 21 12.8L8 20.5Q6.5 21.4 6.5 20Z",
    "pause": "M6 4h4v16H6zM14 4h4v16h-4z",
    "prev": "M5 5v14M19 5 9 12l10 7Z",
    "next": "M19 5v14M5 5l10 7-10 7Z",
    "sound": "M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8M19 5q7 7 0 14",
    "mute": "M3 9h4l5-5v16l-5-5H3zM16 9l6 6M22 9l-6 6",
    "full": "M9 4H4v5M15 4h5v5M20 15v5h-5M9 20H4v-5",
    "unfull": "M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5",
    "cc": "M4 5H20Q22 5 22 7V17Q22 19 20 19H4Q2 19 2 17V7Q2 5 4 5ZM10.3 10Q6 7 6 12Q6 17 10.3 14M18 10Q13.7 7 13.7 12Q13.7 17 18 14",
    "tune": "M4 7h4M13 7h7M4 17h8M17 17h3M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
    "repeat": "M3 11V9Q3 6 6 6H20l-3-3M20 6l-3 3M21 13v2q0 3-3 3H4l3 3M4 18l3-3",
    "shuffle": "M3 6h2Q8 6 12 12T19 18h2l-3-3M21 18l-3 3M3 18h2q2 0 5-4M14 10q3-4 5-4h2l-3-3M21 6l-3 3",
    "mini": "M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2ZM12 11h7v6h-7z",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
    "save": "M12 3v11M7 10l5 5 5-5M4 16v4h16v-4",
    "camera": "M3 7h5l2-3h4l2 3h5v13H3zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "up": "M5 15l7-7 7 7",
    "down": "M5 9l7 7 7-7",
    "stop": "M6 6h12v12H6z",
}


@lru_cache(maxsize=96)
def icon(name, color=WHITE):
    width = 3.6 if name == "more" else 1.8
    fill = color if name in ("play", "pause", "next", "prev", "stop") else "none"
    extra = ""
    if name in ["back", "forward"]:
        extra = '<path d="M6.8 11l2-1v6M14.4 10q-2 0-2 3t2 3q2 0 2-3t-2-3" stroke-width="1.35"/>'
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"><path d="{paths[name]}"/>{extra}</svg>'
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(data.encode()).render(p)
    p.end()
    return QIcon(pix)


def scenery(size):
    """Paint a monochrome eclipse over a mountain lake, cached until the window changes size."""
    w, h = size.width(), size.height()
    if w <= 0 or h <= 0:
        return QPixmap()
    pix = QPixmap(size)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    r = random.Random(187)

    def grad(y1, y2, *stops):
        g = QLinearGradient(0, y1, 0, y2)
        for i, c in enumerate(stops):
            g.setColorAt(i / (len(stops) - 1), QColor(c))
        return g

    def polygon(points, color):
        p.setBrush(QColor(color) if isinstance(color, str) else color)
        p.drawPolygon(QPolygonF(QPointF(x, y) for x, y in points))

    p.setPen(Qt.NoPen)
    horizon = 0.76 * h
    p.fillRect(pix.rect(), grad(0, horizon, "#000000", "#080808", "#232323", "#808080"))
    cx, cy = 0.755 * w, 0.333 * h
    radius = min(0.090 * w, 0.168 * h)
    glow = QRadialGradient(cx, cy, radius * 2.9)
    for pct, a in [(0, 235), (0.34, 216), (0.358, 116), (0.395, 60), (0.49, 30), (0.70, 10), (1, 0)]:
        glow.setColorAt(pct, QColor(237, 237, 237, a))
    p.fillRect(pix.rect(), glow)
    for _ in range(245):
        x, y = r.random() * w, r.random() * 0.54 * h
        dot = r.uniform(0.32, 1.32)
        p.setBrush(QColor(250, 250, 250, r.randint(25, 145)))
        p.drawEllipse(QPointF(x, y), dot, dot)
    p.setBrush(grad(cy - radius, cy + radius, "#969696", "#ffffff", "#cdcdcd"))
    p.drawEllipse(QPointF(cx, cy), radius, radius)
    p.setBrush(grad(cy - radius, cy + radius, "#010101", "#060606", "#1b1b1b"))
    p.drawEllipse(QPointF(cx - radius * 0.009, cy - radius * 0.010), radius * 0.976, radius * 0.976)
    flare = QRadialGradient(cx + radius * 0.707, cy + radius * 0.707, max(3.0, radius * 0.34))
    for stop, opacity in [(0, 255), (0.1, 223), (0.33, 68), (1, 0)]:
        flare.setColorAt(stop, QColor(255, 255, 255, opacity))
    p.fillRect(pix.rect(), flare)

    def ridge(outline, top, bottom, jag, lit=None):
        points = []

        def segment(x, y, u, v, n):
            if n:
                mid = (x + u) / 2
                level = (y + v) / 2 + r.uniform(-jag, jag) * abs(u - x) ** 0.70
                segment(x, y, mid, level, n - 1)
                segment(mid, level, u, v, n - 1)
            else:
                points.append((x, y))

        for a, b in pairwise(outline):
            segment(a[0] * w, a[1] * h, b[0] * w, b[1] * h, 5)
        points.append((w, outline[-1][1] * h))
        polygon(points + [(w, horizon), (0, horizon)], grad(0.36 * h, horizon, top, bottom))
        if lit:
            for i in range(0, len(points) - 6, 5):
                x, y = points[i]
                _u, v = points[i + 5]
                if (v - y) * (cx - x) > 0:
                    polygon(
                        points[i : i + 6]
                        + [(x + r.uniform(-0.043, 0.043) * w, y + r.uniform(0.03, 0.19) * h)],
                        lit,
                    )
        return points

    ridge(
        [
            (0, 0.61),
            (0.46, 0.53),
            (0.55, 0.47),
            (0.61, 0.54),
            (0.69, 0.45),
            (0.738, 0.51),
            (0.8, 0.40),
            (0.92, 0.51),
            (1, 0.33),
        ],
        "#333333",
        "#686868",
        0.38,
        QColor(232, 232, 232, 31),
    )
    ridge(
        [
            (0, 0.62),
            (0.34, 0.42),
            (0.44, 0.565),
            (0.52, 0.53),
            (0.59, 0.448),
            (0.655, 0.565),
            (0.73, 0.604),
            (0.8, 0.51),
            (0.9, 0.32),
            (1, 0.51),
        ],
        "#171717",
        "#4c4c4c",
        0.58,
        QColor(197, 197, 197, 35),
    )
    ridge(
        [
            (0, 0.27),
            (0.14, 0.45),
            (0.25, 0.39),
            (0.39, 0.615),
            (0.47, 0.57),
            (0.52, 0.64),
            (0.6, 0.55),
            (0.69, 0.68),
            (0.79, 0.61),
            (0.865, 0.50),
            (0.916, 0.54),
            (1, 0.41),
        ],
        "#0a0a0a",
        "#292929",
        0.36,
        QColor(179, 179, 179, 18),
    )
    ridge(
        [
            (0, 0.55),
            (0.23, 0.59),
            (0.36, 0.69),
            (0.48, 0.62),
            (0.56, 0.70),
            (0.68, 0.749),
            (0.8, 0.686),
            (0.93, 0.54),
            (1, 0.50),
        ],
        "#030303",
        "#121212",
        0.24,
    )
    p.fillRect(
        QRectF(0, horizon - 1, w, h - horizon + 1), grad(horizon, h, "#333333", "#111111", "#000000")
    )
    for _ in range(630):
        x, y = r.uniform(0, w), r.uniform(horizon, h)
        p.setBrush(QColor(168, 168, 168, r.randrange(6, 39)))
        p.drawRect(QRectF(x, y, r.uniform(2, 42), 0.85))
    for _ in range(170):
        a = r.random()
        p.setBrush(QColor(255, 255, 255, int(136 * (1 - a))))
        p.drawRect(
            QRectF(
                r.gauss(cx, 12 + 60 * a), horizon + a * 0.23 * h, r.uniform(3, 33), r.uniform(0.6, 2.4)
            )
        )

    def pine(x, y, z, col):
        pts = [(x, y - z)]
        for i in range(1, 6):
            pts += [
                (x + i * z * 0.041, y - z + (0.2 + i * 0.16) * z),
                (x + i * z * 0.02, y - z + (0.12 + i * 0.16) * z),
            ]
        polygon(pts + [(2 * x - u, v) for u, v in reversed(pts)], col)

    for side, reach, start, height in [
        (-1, 0.385, 0.775, 0.105),
        (1, 0.46, 0.814, 0.195),
        (-1, 0.29, 0.93, 0.35),
    ]:
        line = []
        for i in range(201):
            t = i * 0.005
            x = w * reach * t
            if side < 0:
                x = w - x
            y = h * (start - (1 - t) ** 1.5 * height * 0.83 + 0.006 * math.sin(i * 0.09))
            col = "#050505" if height < 0.3 else "#000000"
            line.append((x, y))
            pine(x, y + 2, (1 - t) ** 1.5 * height * h * r.uniform(0.16, 1.21) + 1, col)
        polygon(line + [(line[0][0], h * start)], col)
    shade = QLinearGradient(0, 0, w, 0)
    for t, a in [(0, 255), (0.26, 241), (0.47, 157), (0.71, 0)]:
        shade.setColorAt(t, QColor(0, 0, 0, a))
    p.fillRect(pix.rect(), shade)
    fade = QLinearGradient(0, 0.78 * h, 0, h)
    fade.setColorAt(0, QColor(0, 0, 0, 0))
    fade.setColorAt(1, QColor(0, 0, 0, 255))
    p.fillRect(pix.rect(), fade)
    p.end()
    return pix
