#!/usr/bin/python3
"""SNS Player — local video player for Ubuntu."""

import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from threading import Thread

from art import DARK, LOGO, MINT, MUTED, WHITE, icon
from engine import Player
from media import (
    SUB_FILTER,
    SUBS,
    VIDEO_FILTER,
    Captions,
    Settings,
    collect,
    ext,
    save_bytes,
    seconds,
    siblings,
    stamp,
)
from PyQt5.QtCore import QPoint, QStandardPaths, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QColor, QDesktopServices, QIcon, QPalette, QTransform
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)
from widgets import STYLE, Home, LineSlider, Screen, Timeline, box, button, label

NAME = "SNS Player"
VERSION = "1.1.0"
SPEEDS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0]
MODES = ["Fit", "Fill", "Stretch", "16:9", "4:3"]
DEFAULT_COLOR = {"brightness": 0.0, "contrast": 1.0, "saturation": 1.0}


def action(menu, text, fn, checked=None, enabled=True):
    a = menu.addAction(text)
    a.triggered.connect(lambda unused=False: fn())
    if checked is not None:
        a.setCheckable(True)
        a.setChecked(checked)
    a.setEnabled(enabled)
    return a


def remove_widgets(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()


class Window(QMainWindow):
    scanned = pyqtSignal(int, list, bool, str)
    neighbours = pyqtSignal(int, str, list)

    def __init__(self, silent=False):
        super().__init__()
        self.setWindowTitle(NAME)
        self.setWindowIcon(QIcon(LOGO))
        self.setAcceptDrops(True)
        self.prefs = Settings()
        self.p = Player(silent)
        self.queue = []
        self.path = ""
        self.scan_id = 0
        self.pos = self.total = 0
        self.status = ""
        self.started = self.saved = 0
        self.last_clock = 0
        self.finished = self.muted = self.shuffle = self.mini = False
        self.repeat = 0
        self.shuffle_bag, self.past = [], []
        self.markers = []
        self.cap = self.embedded = None
        self.sidecar = ""
        self.external = False
        self.sub_delay = self.sound_delay = 0
        self.colors = DEFAULT_COLOR.copy()
        self.remember = bool(self.prefs.data.get("remember", True))
        self.saved_geometry = None
        self.return_maximized = False
        self.inhibit_cookie = None
        self.shell = QWidget(objectName="shell")
        self.setCentralWidget(self.shell)
        root = box(self.shell, True, spacing=0)
        self.header = QWidget(objectName="bar")
        root.addWidget(self.header)
        bar = box(self.header, margin=(18, 10, 16, 10), spacing=9)
        logo = label("")
        logo.setPixmap(QIcon(LOGO).pixmap(36, 36))
        bar.addWidget(logo)
        bar.addWidget(label(NAME, "word"))
        bar.addSpacing(11)
        self.open_btn = button("open", "Open video  ·  Ctrl+O", self.browse, "Open", "soft", size=17)
        self.open_btn.hide()
        bar.addWidget(self.open_btn)
        self.name = label("", "dim")
        self.name.setAlignment(Qt.AlignCenter)
        self.name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bar.addWidget(self.name, 1)
        self.update_btn = button(
            "update", "Check for updates", self.check_updates, "Update", "update", MINT, 17
        )
        bar.addWidget(self.update_btn)
        self.recent_btn = button("clock", "Recent videos", self.recents)
        bar.addWidget(self.recent_btn)
        self.list_btn = button("list", "Playlist  ·  P", self.toggle_side, "Playlist", "soft", size=19)
        bar.addWidget(self.list_btn)
        self.more_btn = button("more", "More options", self.more)
        bar.addWidget(self.more_btn)
        middle = box(spacing=0)
        root.addLayout(middle, 1)
        self.stack = QStackedWidget()
        self.stack.setMinimumSize(0, 0)
        middle.addWidget(self.stack, 1)
        self.landing = QWidget()
        column = box(self.landing, True, spacing=0)
        self.home = Home(self)
        column.addWidget(self.home, 1)
        self.recent_area = QWidget()
        rec = box(self.recent_area, True, (22, 9, 22, 20), 8)
        head = box()
        rec.addLayout(head)
        head.addWidget(label("Recent videos", "title"))
        head.addStretch()
        head.addWidget(button(None, "View recent videos", self.recents, "View all", "link"))
        self.cards = box(spacing=9)
        rec.addLayout(self.cards)
        column.addWidget(self.recent_area)
        self.screen = Screen(self)
        self.stack.addWidget(self.landing)
        self.stack.addWidget(self.screen)
        self.make_side(middle)
        self.make_footer(root)
        self.toast = label("", "toast")
        self.toast.setParent(self.shell)
        self.toast.hide()
        self.toast.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.toast_timer = QTimer(self, singleShot=True)
        self.toast_timer.timeout.connect(self.toast.hide)
        self.hide_timer = QTimer(self, singleShot=True, interval=2600)
        self.hide_timer.timeout.connect(self.hide_controls)
        self.tick_timer = QTimer(self, interval=12, timerType=Qt.PreciseTimer)
        self.tick_timer.timeout.connect(self.tick)
        self.scanned.connect(self.got_files)
        self.neighbours.connect(self.apply_neighbours)
        self.setMinimumSize(670, 400)
        self.resize(1080, 660)
        self.rebuild_recents()
        self.update_volume()
        self.sync_buttons()

    def make_side(self, middle):
        self.side = QWidget(objectName="side")
        middle.addWidget(self.side)
        self.side.hide()
        self.side.setFixedWidth(300)
        col = box(self.side, True, (13, 12, 13, 10), 9)
        row = box()
        col.addLayout(row)
        row.addWidget(label("Playlist", "title"))
        self.count = label("0", "count")
        row.addWidget(self.count)
        row.addStretch()
        row.addWidget(button("plus", "Add videos  ·  Ctrl+L", lambda: self.browse(True)))
        row.addWidget(button("close", "Close playlist", self.toggle_side))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search playlist")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_list)
        self.search.returnPressed.connect(self.play_first_match)
        col.addWidget(self.search)
        self.items = QListWidget()
        self.items.setUniformItemSizes(True)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setTextElideMode(Qt.ElideMiddle)
        self.items.setFocusPolicy(Qt.NoFocus)
        self.items.itemClicked.connect(lambda item: self.play_item(item.data(Qt.UserRole)))
        self.items.setContextMenuPolicy(Qt.CustomContextMenu)
        self.items.customContextMenuRequested.connect(self.item_menu)
        self.items.setDragDropMode(QAbstractItemView.InternalMove)
        self.items.setDefaultDropAction(Qt.MoveAction)
        self.items.model().rowsMoved.connect(self.reordered)
        col.addWidget(self.items, 1)
        self.empty = label("Add videos with + or drop a folder.", "dim")
        self.empty.setAlignment(Qt.AlignCenter)
        col.insertWidget(2, self.empty)
        row = box(spacing=3)
        col.addLayout(row)
        self.rand_btn = button("shuffle", "Shuffle", self.shuffle_toggle)
        self.loop_btn = button("repeat", "Repeat off", self.repeat_toggle)
        row.addWidget(self.rand_btn)
        row.addWidget(self.loop_btn)
        row.addStretch()
        row.addWidget(button("save", "Save playlist", self.export))
        row.addWidget(button(None, "Clear playlist", self.clear_queue, "Clear"))

    def make_footer(self, root):
        self.bottom = QWidget(objectName="bottom")
        self.bottom.hide()
        root.addWidget(self.bottom)
        col = box(self.bottom, True, (19, 9, 19, 13), 4)
        row = box(spacing=11)
        col.addLayout(row)
        self.elapsed = label("00:00", "dim")
        self.duration = label("00:00", "dim")
        self.seek = Timeline()
        self.seek.sliderReleased.connect(
            lambda: self.jump(self.total * self.seek.value() / self.seek.maximum())
        )
        self.seek.valueChanged.connect(self.scrubbed)
        row.addWidget(self.elapsed)
        row.addWidget(self.seek, 1)
        row.addWidget(self.duration)
        row = box(spacing=2)
        col.addLayout(row)
        left, right = box(spacing=5), box(spacing=4)
        row.addLayout(left, 1)
        self.speaker = button("sound", "Mute  ·  M", self.mute)
        left.addWidget(self.speaker)
        vol = self.prefs.data.get("volume", 75)
        self.volume = LineSlider(0, 125, int(vol) if isinstance(vol, (int, float)) else 75)
        self.volume.setFixedWidth(96)
        self.volume.setAccessibleName("Volume")
        self.volume.valueChanged.connect(self.on_volume)
        left.addWidget(self.volume)
        self.percent = label("", "dim")
        left.addWidget(self.percent)
        left.addStretch()
        self.prev = button("prev", "Previous  ·  Shift+Left", lambda: self.step(-1), size=18)
        self.next = button("next", "Next  ·  Shift+Right", lambda: self.step(1), size=18)
        self.go = button(
            "play",
            "Play or pause  ·  Space",
            self.toggle,
            kind="go",
            color=DARK,
            size=21,
            width=46,
            height=46,
        )
        row.addWidget(self.prev)
        row.addWidget(
            button("back", "Back 10 seconds  ·  Left", lambda: self.skip(-10), size=22, width=39)
        )
        row.addSpacing(6)
        row.addWidget(self.go)
        row.addSpacing(6)
        row.addWidget(
            button("forward", "Forward 10 seconds  ·  Right", lambda: self.skip(10), size=22, width=39)
        )
        row.addWidget(self.next)
        row.addLayout(right, 1)
        right.addStretch()
        self.rate_btn = button(None, "Playback speed", self.speed_menu, "1×", "chip")
        self.rate_btn.setFixedWidth(63)
        self.cc = button("cc", "Subtitles  ·  V", self.sub_menu)
        self.tune = button("tune", "Audio and video settings", self.options)
        self.full_btn = button("full", "Fullscreen  ·  F", self.full, size=22)
        for b in [self.rate_btn, self.cc, self.tune, self.full_btn]:
            right.addWidget(b)

    def notify(self, text, ms=1900):
        self.toast.setText(
            self.toast.fontMetrics().elidedText(text, Qt.ElideMiddle, max(180, self.width() - 70))
        )
        self.toast.adjustSize()
        self.toast.move((self.width() - self.toast.width()) // 2, 76 if self.header.isVisible() else 18)
        self.toast.show()
        self.toast.raise_()
        self.toast_timer.start(ms)

    def rebuild_recents(self):
        remove_widgets(self.cards)
        self.recent_area.setVisible(bool(self.prefs.recent))
        for path in self.prefs.recent[:3]:
            pos = self.prefs.resume.get(path, 0)
            b = button(
                "play", path, lambda f=path: self.accept_files([f]), " ", "item", MINT, 15, height=48
            )
            b.setProperty("path", path)
            b.setProperty("resumeTime", stamp(pos) if isinstance(pos, (int, float)) and pos > 0 else "")
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.cards.addWidget(b, 1)
        self.layout_titles()

    def layout_titles(self):
        self.name.setText(
            self.name.fontMetrics().elidedText(
                Path(self.path).name, Qt.ElideMiddle, max(0, self.name.width() - 8)
            )
        )
        count = self.cards.count()
        shown = min(count, max(1, self.stack.width() // 255))
        for i in range(count):
            b = self.cards.itemAt(i).widget()
            b.setVisible(i < shown)
            tail = b.property("resumeTime")
            title = b.fontMetrics().elidedText(
                Path(b.property("path")).name,
                Qt.ElideMiddle,
                max(42, (self.stack.width() - 55) // shown - 78 - (65 if tail else 0)),
            )
            b.setText("  " + title.replace("&", "&&") + ("   ·   " + tail if tail else ""))

    def recents(self):
        m = QMenu(self)
        for path in self.prefs.recent:
            text = self.fontMetrics().elidedText(Path(path).name, Qt.ElideMiddle, 400)
            action(m, text.replace("&", "&&"), lambda f=path: self.accept_files([f]))
        if not self.prefs.recent:
            action(m, "No recent videos", lambda: None, enabled=False)
        m.addSeparator()
        action(m, "Remember history and position", self.toggle_history, self.remember)
        action(
            m, "Clear history", self.clear_history, enabled=bool(self.prefs.recent or self.prefs.resume)
        )
        self.popup(m, self.recent_btn)

    def clear_history(self):
        self.prefs.recent.clear()
        self.prefs.resume.clear()
        self.prefs.save()
        self.rebuild_recents()
        self.notify("History cleared")

    def toggle_history(self):
        self.remember = not self.remember
        self.prefs.data["remember"] = self.remember
        if not self.remember:
            self.clear_history()
        self.prefs.save()
        self.notify("Playback history " + ("on" if self.remember else "off"))

    def checkpoint(self):
        if self.remember and self.path and self.p.ready:
            self.prefs.mark(self.path, 0 if self.finished else self.pos, self.total)
        self.prefs.data["volume"] = self.volume.value()
        self.prefs.save()

    def browse(self, append=False):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add videos" if append else "Open videos", self.start_dir(), VIDEO_FILTER
        )
        if paths:
            self.accept_files(paths, append)

    def start_dir(self):
        if self.path:
            return str(Path(self.path).parent)
        return QStandardPaths.writableLocation(QStandardPaths.MoviesLocation) or str(Path.home())

    def folder(self):
        path = QFileDialog.getExistingDirectory(self, "Open video folder", self.start_dir())
        if path:
            self.accept_files([path])

    def dragEnterEvent(self, event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.accept_files(
                paths, self.side.isVisible() and self.side.geometry().contains(event.pos())
            )

    def accept_files(self, paths, append=False):
        sub = next((p for p in paths if ext(p) in SUBS), "")
        if sub and all(ext(p) in SUBS for p in paths):
            self.load_sub(sub)
            return
        self.search.clear()
        self.scan_id += 1
        request = self.scan_id
        if any(Path(f).is_dir() or ext(f) in ("m3u", "m3u8") for f in paths):
            self.notify("Finding videos…", 30000)

            def worker():
                try:
                    found = collect(paths)
                except (OSError, ValueError):
                    found = []
                try:
                    self.scanned.emit(request, found, append, sub)
                except RuntimeError:
                    pass

            Thread(target=worker, daemon=True).start()
        else:
            files = collect(paths)
            self.got_files(request, files, append, sub)
            # Start the selected file immediately, even on a slow external disk.
            if not append and len(files) == 1:
                chosen = files[0]

                def scan_siblings():
                    matches = siblings(chosen)
                    try:
                        self.neighbours.emit(request, chosen, matches)
                    except RuntimeError:
                        pass

                Thread(target=scan_siblings, daemon=True).start()

    def apply_neighbours(self, request, chosen, matches):
        if request != self.scan_id or self.path != chosen or self.queue != [chosen]:
            return
        self.queue = matches
        self.refresh_list()
        self.sync_buttons()
        if len(matches) > 1 and not self.mini and not self.isFullScreen():
            self.set_side(True)
        if self.items.currentItem() is not None:
            self.items.scrollToItem(self.items.currentItem(), QAbstractItemView.PositionAtCenter)

    def got_files(self, request, files, append, sub):
        if request != self.scan_id:
            return
        self.toast.hide()
        if not files:
            self.notify("No playable files found. Check the file or folder path.", 3600)
            return
        self.queue = list(dict.fromkeys((self.queue if append else []) + files))
        self.shuffle_bag.clear()
        if not append or not self.path:
            self.past.clear()
            self.load(files[0], sub=sub)
        else:
            self.refresh_list()
            self.sync_buttons()
        if len(self.queue) > 1 and not self.mini:
            self.set_side(True)

    def refresh_list(self):
        self.items.clear()
        for path in self.queue:
            item = QListWidgetItem(
                icon("play", MINT) if path == self.path else icon("file", MUTED), Path(path).name
            )
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            self.items.addItem(item)
            if path == self.path:
                self.items.setCurrentItem(item)
        self.count.setText(str(len(self.queue)))
        self.empty.setVisible(not self.queue)
        self.filter_list()

    def filter_list(self):
        q = self.search.text().casefold()
        self.items.setDragEnabled(not q)
        for i in range(self.items.count()):
            it = self.items.item(i)
            it.setHidden(q not in it.text().casefold())

    def play_first_match(self):
        for i in range(self.items.count()):
            it = self.items.item(i)
            if not it.isHidden():
                self.play_item(it.data(Qt.UserRole))
                self.shell.setFocus()
                return

    def play_item(self, path):
        self.shuffle_bag.clear()
        self.past.clear()
        self.load(path)

    def reordered(self, *args):
        self.queue = [self.items.item(i).data(Qt.UserRole) for i in range(self.items.count())]
        self.shuffle_bag.clear()
        self.sync_buttons()

    def item_menu(self, point):
        it = self.items.itemAt(point)
        if not it:
            return
        path = it.data(Qt.UserRole)
        m = QMenu(self)
        action(m, "Play", lambda: self.play_item(path))
        action(m, "Show folder", lambda: self.reveal(path))
        action(m, "Remove from playlist", lambda: self.remove(path))
        m.exec_(self.items.mapToGlobal(point))
        m.deleteLater()

    def remove(self, path):
        idx = self.queue.index(path)
        self.queue.remove(path)
        self.shuffle_bag.clear()
        self.past.clear()
        if self.path == path:
            if self.queue:
                self.load(self.queue[min(idx, len(self.queue) - 1)])
            else:
                self.stop()
        self.refresh_list()
        self.sync_buttons()

    def clear_queue(self):
        self.scan_id += 1
        self.stop()
        self.queue.clear()
        self.shuffle_bag.clear()
        self.past.clear()
        self.refresh_list()

    def export(self):
        if not self.queue:
            self.notify("The playlist is empty")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save local playlist",
            str(Path(self.start_dir()) / "Playlist.m3u8"),
            "Playlist (*.m3u8 *.m3u)",
        )
        if path:
            try:
                data = (
                    "#EXTM3U\n"
                    + "\n".join(
                        Path(f).as_uri() if "\n" in f or "\r" in f or f != f.strip() else f
                        for f in self.queue
                    )
                    + "\n"
                )
                save_bytes(path, data.encode())
                self.notify("Playlist saved")
            except OSError as e:
                self.notify(str(e))

    def set_side(self, show):
        if self.mini and show:
            self.toggle_mini()
        self.side.setVisible(show)
        self.list_btn.setIcon(icon("list", MINT if show else WHITE))
        if not show:
            self.search.clear()
            self.shell.setFocus()
        QTimer.singleShot(0, self.layout_titles)

    def toggle_side(self):
        self.set_side(not self.side.isVisible())

    def shuffle_toggle(self):
        self.shuffle = not self.shuffle
        self.shuffle_bag.clear()
        self.past.clear()
        self.rand_btn.setIcon(icon("shuffle", MINT if self.shuffle else WHITE))
        self.notify("Shuffle " + ("on" if self.shuffle else "off"))

    def repeat_toggle(self):
        self.repeat = (self.repeat + 1) % 3
        self.loop_btn.setIcon(icon("repeat", MINT if self.repeat else WHITE))
        self.loop_btn.setText("1" if self.repeat == 2 else "")
        text = ["Repeat off", "Repeat playlist", "Repeat video"][self.repeat]
        self.loop_btn.setToolTip(text)
        self.notify(text)

    def step(self, direction=1, auto=False):
        if not self.queue:
            return
        if auto and self.repeat == 2:
            self.replay()
            return
        idx = self.queue.index(self.path) if self.path in self.queue else -1
        if self.shuffle and len(self.queue) > 1:
            if direction < 0 and self.past:
                target = self.past.pop()
                self.shuffle_bag.append(self.path)
            else:
                if not self.shuffle_bag:
                    if auto and self.repeat == 0 and len(self.past) >= len(self.queue) - 1:
                        self.end()
                        return
                    self.shuffle_bag = [p for p in self.queue if p != self.path]
                    random.shuffle(self.shuffle_bag)
                    self.past.clear()
                if self.path in self.queue:
                    self.past.append(self.path)
                target = self.shuffle_bag.pop()
        else:
            if auto and idx == len(self.queue) - 1 and self.repeat == 0:
                self.end()
                return
            target = self.queue[(idx + direction) % len(self.queue)]
        self.load(target, resume=not auto)

    def end(self):
        self.finished = True
        self.p.play(False)
        self.pos = self.total or self.pos
        self.seek.setValue(self.seek.maximum())
        self.sync_buttons()
        self.checkpoint()
        self.show_controls()
        self.notify("Playback finished  ·  Space to replay")
        self.tick_timer.stop()

    def replay(self):
        self.finished = False
        self.jump(0)
        self.p.play(True)
        self.tick_timer.start()
        self.sync_buttons()

    def load(self, path, sub="", resume=True):
        self.checkpoint()
        self.screen.click.stop()
        self.toast.hide()
        self.path = path
        self.finished = False
        self.pos = self.total = self.seek.duration = 0
        self.cap = self.embedded = None
        self.sidecar = ""
        self.external = False
        self.sound_delay = self.sub_delay = 0
        self.p.delay(0)
        self.screen.rotation = 0
        self.markers.clear()
        self.seek.markers = self.markers
        self.screen.caption = ""
        self.screen.image = None
        self.status = "Opening video…"
        self.screen.update()
        self.stack.setCurrentWidget(self.screen)
        self.open_btn.show()
        self.show_controls()
        self.elapsed.setText("00:00")
        self.duration.setText("00:00")
        self.seek.setValue(0)
        self.setWindowTitle(Path(path).name + "  —  " + NAME)
        self.name.setToolTip(path)
        self.started = self.saved = time.monotonic()
        start = self.prefs.resume.get(path, 0) if self.remember and resume else 0
        if not isinstance(start, (float, int)) or not (0 <= start < 1e8):
            start = 0
        try:
            self.p.open(path, start)
            self.tick_timer.start()
        except RuntimeError as err:
            self.failed(str(err))
        if not sub:
            for suffix in ("srt", "vtt", "ass", "ssa"):
                f = Path(path).with_suffix("." + suffix)
                if f.is_file():
                    sub = str(f)
                    break
        # Offer matching subtitles in CC, leaving every new video caption-free.
        self.sidecar = sub
        self.cc.setIcon(icon("cc", WHITE))
        self.sync_buttons()
        if (
            self.items.count() == len(self.queue)
            and self.items.count()
            and all(self.items.item(i).data(Qt.UserRole) == path for i, path in enumerate(self.queue))
        ):
            for i in range(self.items.count()):
                it = self.items.item(i)
                if it.data(Qt.UserRole) == self.path:
                    it.setIcon(icon("play", MINT))
                    self.items.setCurrentItem(it)
                elif it.icon().cacheKey() != icon("file", MUTED).cacheKey():
                    it.setIcon(icon("file", MUTED))
        else:
            self.refresh_list()
        QTimer.singleShot(0, self.layout_titles)

    def stop(self):
        self.checkpoint()
        self.tick_timer.stop()
        self.screen.click.stop()
        self.p.stop()
        if self.mini:
            self.toggle_mini()
        if self.isFullScreen():
            self.full()
        self.finished = False
        self.path = ""
        self.pos = self.total = 0
        self.cap = None
        self.screen.image = None
        self.stack.setCurrentWidget(self.landing)
        self.header.show()
        self.bottom.hide()
        self.open_btn.hide()
        self.toast.hide()
        self.setWindowTitle(NAME)
        self.name.clear()
        self.name.setToolTip("")
        self.rebuild_recents()
        self.refresh_list()
        self.sync_buttons()
        self.screen.unsetCursor()

    def failed(self, reason):
        self.p.stop()
        self.tick_timer.stop()
        self.screen.caption = ""
        self.screen.image = None
        self.status = (
            "Could not play this file.\n\n"
            + self.fontMetrics().elidedText(
                reason.replace("\n", " "), Qt.ElideRight, max(250, self.screen.width() - 50)
            )
            + "\n\nOpen another file with Ctrl+O."
        )
        self.screen.update()
        self.sync_buttons()
        self.show_controls()

    def tick(self):
        now = time.monotonic()
        for k, v in self.p.events():
            if k == "error":
                self.failed(v)
                return
            if k == "end":
                if len(self.markers) == 2:
                    self.jump(self.markers[0])
                else:
                    self.finished = True
                    self.step(auto=True)
                return
            if k == "warning":
                print("SNS:", v, file=sys.stderr)
                if any(
                    term in v.lower()
                    for term in ("codec", "decoder", "missing a plug-in", "failed to connect")
                ):
                    self.notify(v, 4000)
            if k == "ready":
                self.total = max(0, self.p.duration())
                if self.remember:
                    self.prefs.visit(self.path)
                if self.p.start:
                    self.notify("Resumed at " + stamp(self.p.start) + "  ·  Home to restart", 3400)
                self.status = "No video frame available"
                self.screen.update()
                self.sync_buttons()
        if not self.p.ready and now - self.started > 25:
            self.failed("Opening timed out. Check the file and installed codecs.")
            return
        frame = self.p.frame()
        dirty = frame is not None
        if dirty:
            self.screen.image = frame
        if now - self.last_clock > 0.045 and self.p.ready:
            self.last_clock = now
            if not self.total:
                self.total = max(0, self.p.duration())
            self.seek.duration = self.total
            position = self.p.clock()
            if position >= 0:
                self.pos = position
            if len(self.markers) == 2 and self.pos >= self.markers[1] and self.p.playing:
                self.jump(self.markers[0])
            if not self.seek.isSliderDown():
                self.elapsed.setText(stamp(self.pos))
                self.seek.setValue(
                    round(self.pos / max(self.total, 0.001) * self.seek.maximum()) if self.total else 0
                )
            self.duration.setText(stamp(self.total))
            caption = self.cap.at(self.pos - self.sub_delay / 1000) if self.external and self.cap else ""
            if self.screen.caption != caption:
                self.screen.caption = caption
                dirty = True
            if self.p.playing and now - self.saved > 10:
                self.checkpoint()
                self.saved = now
        if dirty:
            self.screen.update()

    def sync_buttons(self):
        self.go.setIcon(icon("pause" if self.p.playing else "play", DARK))
        self.prev.setEnabled(len(self.queue) > 1)
        self.next.setEnabled(len(self.queue) > 1)
        self.rate_btn.setText(f"{self.p.rate:g}×")
        self.tick_timer.setInterval(12 if self.p.playing else 55)
        self.inhibit(self.p.playing)
        if not self.p.playing:
            self.show_controls()

    def inhibit(self, playing):
        if playing == (self.inhibit_cookie is not None):
            return
        try:
            from PyQt5.QtCore import QVariant
            from PyQt5.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

            bus = QDBusConnection.sessionBus()
            if not bus.isConnected():
                return
            svc = QDBusInterface(
                "org.freedesktop.ScreenSaver",
                "/org/freedesktop/ScreenSaver",
                "org.freedesktop.ScreenSaver",
                bus,
            )
            if not svc.isValid():
                return
            if playing:
                r = svc.call("Inhibit", NAME, "Watching a video")
                if r.type() == QDBusMessage.ReplyMessage and r.arguments():
                    self.inhibit_cookie = r.arguments()[0]
            else:
                cookie = QVariant(self.inhibit_cookie)
                cookie.convert(QVariant.UInt)
                svc.call("UnInhibit", cookie)
                self.inhibit_cookie = None
        except (ImportError, RuntimeError, TypeError):
            pass

    def toggle(self):
        if not self.path:
            if self.queue:
                self.load(self.queue[0])
            else:
                self.browse()
        elif not self.p.active:
            self.load(self.path)
        elif self.finished:
            self.replay()
        else:
            self.p.play(not self.p.playing)
            self.sync_buttons()
            self.notify("Playing" if self.p.playing else "Paused", 850)
            self.show_controls()

    def scrubbed(self, value):
        if self.seek.isSliderDown():
            self.elapsed.setText(stamp(self.total * value / self.seek.maximum()))

    def jump(self, pos):
        if not self.p.active:
            return
        pos = max(0, min(pos, self.total - 0.01)) if self.total else max(0, pos)
        if self.p.jump(pos):
            self.pos = pos
            if self.finished:
                self.finished = False
                self.tick_timer.start()
            if self.total:
                self.seek.setValue(round(pos / self.total * self.seek.maximum()))
        else:
            self.notify("This file does not allow seeking")

    def skip(self, delta):
        if self.p.active:
            self.jump(self.pos + delta)
            self.notify(stamp(self.pos) + "   /   " + stamp(self.total), 950)

    def mark_loop(self):
        if len(self.markers) == 2:
            self.markers.clear()
            self.notify("A–B loop off")
        elif len(self.markers) == 1 and self.pos <= self.markers[0] + 0.25:
            self.notify("Choose B after A")
        else:
            self.markers.append(self.pos)
            self.notify(
                "Point A at " + stamp(self.pos) + "   ·   Press B again to loop"
                if len(self.markers) == 1
                else "Looping A–B   ·   Press B to clear"
            )
        self.seek.update()

    def update_volume(self):
        level = self.volume.value()
        self.speaker.setIcon(icon("mute" if self.muted or level == 0 else "sound"))
        self.percent.setText(str(level) + "%")
        self.p.volume(level, self.muted)

    def on_volume(self):
        self.muted = False
        self.update_volume()

    def change_volume(self, delta):
        self.volume.setValue(self.volume.value() + delta)
        self.notify("Volume  " + str(self.volume.value()) + "%", 900)

    def mute(self):
        self.muted = not self.muted
        self.update_volume()
        self.notify("Muted" if self.muted else "Sound on", 950)

    def set_speed(self, value):
        if self.p.jump(self.pos, value):
            self.notify(f"Speed  {value:g}×")
            self.sync_buttons()
        else:
            self.notify("Speed change unavailable")

    def popup(self, m, btn, above=False, point=None):
        if point is None:
            anchor = btn.mapToGlobal(QPoint(btn.width(), -7 if above else btn.height() + 6))
            point = anchor - QPoint(m.sizeHint().width(), m.sizeHint().height() if above else 0)
        m.exec_(point)
        m.deleteLater()
        self.show_controls()

    def speed_menu(self):
        m = QMenu(self)
        for rate in SPEEDS:
            action(
                m,
                f"{rate:g}×" + ("   Normal" if rate == 1 else ""),
                lambda s=rate: self.set_speed(s),
                self.p.rate == rate,
            )
        self.popup(m, self.rate_btn, True)

    def load_sub(self, path, quiet=False):
        if not self.path:
            self.notify("Open a video before adding subtitles")
            return
        try:
            cap = Captions(path)
        except (OSError, ValueError, OverflowError) as e:
            self.notify("Subtitles: " + str(e), 3800)
            return
        self.cap = cap
        self.select_sub(-1, quiet)

    def select_sub(self, idx, quiet=False):
        self.external = idx == -1
        self.embedded = idx if idx is not None and idx >= 0 else None
        self.p.subtitles(self.embedded, -self.sub_delay)
        self.cc.setIcon(icon("cc", MINT if idx is not None else WHITE))
        self.screen.caption = ""
        self.screen.update()
        if not quiet:
            self.notify(
                "Subtitles off"
                if idx is None
                else (
                    "Subtitles  ·  " + self.cap.path.name
                    if self.external
                    else f"Subtitle track {idx + 1}"
                )
            )

    def browse_sub(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load subtitles", self.start_dir(), SUB_FILTER)
        if path:
            self.load_sub(path)

    def sub_menu(self):
        m = QMenu(self)
        action(
            m,
            "Subtitles off",
            lambda: self.select_sub(None),
            not self.external and self.embedded is None,
        )
        if self.cap:
            action(m, self.cap.path.name.replace("&", "&&"), lambda: self.select_sub(-1), self.external)
        if self.sidecar and (not self.cap or Path(self.sidecar) != self.cap.path):
            action(
                m, Path(self.sidecar).name.replace("&", "&&"), lambda: self.load_sub(self.sidecar), False
            )
        tracks, _ = self.p.tracks("text")
        for i, t in enumerate(tracks):
            action(m, t[:65].replace("&", "&&"), lambda j=i: self.select_sub(j), self.embedded == i)
        action(m, "Load subtitle file…\tCtrl+U", self.browse_sub)
        m.addSeparator()
        action(m, "Subtitle delay…", self.adjustments)
        sub = m.addMenu("External text size")
        for value in (0.75, 1.0, 1.25, 1.5, 2.0):
            action(
                sub,
                f"{int(value * 100)}%",
                lambda v=value: self.text_size(v),
                self.screen.caption_scale == value,
            )
        self.popup(m, self.cc, True)

    def text_size(self, value):
        self.screen.caption_scale = value
        self.screen.update()

    def options(self):
        m = QMenu(self)
        audio = m.addMenu("Audio track")
        tracks, current = self.p.tracks("audio")
        if not tracks:
            action(audio, "No audio tracks", lambda: None, enabled=False)
        for i, t in enumerate(tracks):
            action(audio, t[:60].replace("&", "&&"), lambda j=i: self.p.audio(j), i == current)
        aspect = m.addMenu("Video size")
        for mode in MODES:
            action(aspect, mode, lambda v=mode: self.set_mode(v), mode == self.screen.mode)
        action(m, "Rotate 90°\tR", self.rotate)
        action(m, "Picture and sync…", self.adjustments)
        m.addSeparator()
        action(
            m,
            ["Set loop start A", "Set loop end B", "Clear A–B loop"][len(self.markers)] + "\tB",
            self.mark_loop,
        )
        action(m, "Jump to time…\tCtrl+G", self.go_time)
        action(m, "Save frame…\tS", self.snapshot)
        action(m, "Video details\tI", self.details)
        self.popup(m, self.tune, True)

    def set_mode(self, mode):
        self.screen.mode = mode
        self.screen.update()
        self.notify("Video size  ·  " + mode)

    def rotate(self):
        self.screen.rotation = (self.screen.rotation + 90) % 360
        self.screen.update()
        self.notify("Rotation  " + str(self.screen.rotation) + "°")

    def adjustments(self):
        d = QDialog(self)
        d.setWindowTitle("Picture and sync")
        d.setMinimumWidth(435)
        col = box(d, True, (22, 20, 22, 22), 14)
        col.addWidget(label("Picture", "title"))
        sliders = {}
        for key, default in DEFAULT_COLOR.items():
            row = box()
            col.addLayout(row)
            title = label(key.title())
            title.setFixedWidth(100)
            row.addWidget(title)
            slider = LineSlider(-100, 100, round((self.colors[key] - default) * 100))
            sliders[key] = slider
            num = label(str(slider.value()), "dim")
            num.setFixedWidth(40)
            num.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(slider, 1)
            row.addWidget(num)

            def change(v, k=key, n=num):
                self.colors[k] = DEFAULT_COLOR[k] + v / 100.0
                self.p.color(k, self.colors[k])
                n.setText(str(v))
                if not self.p.playing and self.p.ready:
                    self.jump(self.pos)

            slider.valueChanged.connect(change)
        col.addSpacing(4)
        col.addWidget(label("Sync", "title"))
        form = QFormLayout()
        col.addLayout(form)
        spins = []
        for name, val, cb in [
            ("Audio delay", self.sound_delay, self.audio_delay),
            ("Subtitle delay", self.sub_delay, self.subtitle_delay),
        ]:
            spin = QDoubleSpinBox()
            spin.setRange(-60, 60)
            spin.setSingleStep(0.1)
            spin.setValue(val / 1000)
            spin.setSuffix(" s")
            spin.valueChanged.connect(cb)
            spins.append(spin)
            form.addRow(name, spin)
        col.addWidget(label("Positive values delay the track.", "dim"))
        row = box()
        col.addLayout(row)

        def reset():
            for w in [*sliders.values(), *spins]:
                w.setValue(0)

        row.addWidget(button(None, "Reset adjustments", reset, "Reset"))
        row.addStretch()
        row.addWidget(button(None, "Done", d.accept, "Done", "primary"))
        d.exec_()
        d.deleteLater()

    def audio_delay(self, v):
        self.sound_delay = round(v * 1000)
        self.p.delay(-self.sound_delay)

    def subtitle_delay(self, v):
        self.sub_delay = round(v * 1000)
        self.p.subtitles(self.embedded, -self.sub_delay)

    def go_time(self):
        value, ok = QInputDialog.getText(
            self, "Jump to time", "Seconds, MM:SS or HH:MM:SS", text=stamp(self.pos)
        )
        if ok:
            try:
                t = seconds(value)
                if not 0 <= t <= self.total:
                    raise ValueError
                self.jump(t)
            except (ValueError, OverflowError):
                self.notify("Enter a time within this video")

    def snapshot(self):
        if self.screen.image is None:
            self.notify("No video frame available")
            return
        frame = self.screen.image
        if self.screen.rotation:
            frame = frame.transformed(QTransform().rotate(self.screen.rotation))
        dest = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or str(Path.home())
        name = "SNS-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".png"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save video frame", str(Path(dest) / name), "PNG image (*.png)"
        )
        if path:
            self.notify("Frame saved" if frame.save(path, "PNG") else "Could not write that file")

    def check_updates(self):
        from updater import UpdateDialog

        dialog = UpdateDialog(self, VERSION)
        dialog.exec_()
        dialog.deleteLater()

    def more(self, point=None):
        m = QMenu(self)
        action(m, "Open video…\tCtrl+O", self.browse)
        action(m, "Open folder…\tCtrl+Shift+O", self.folder)
        action(m, "Add to playlist…\tCtrl+L", lambda: self.browse(True))
        if self.path:
            action(m, "Show in folder", lambda: self.reveal(self.path))
            m.addSeparator()
            action(m, "Exit mini player" if self.mini else "Mini player\tCtrl+M", self.toggle_mini)
            action(m, "Fullscreen\tF", self.full)
            action(m, "Save frame…\tS", self.snapshot)
            action(m, "Video details\tI", self.details)
            action(m, "Stop and go home\tX", self.stop)
        m.addSeparator()
        action(m, "Update SNS Player…", self.check_updates)
        action(m, "Keyboard shortcuts\tF1", self.help)
        action(
            m,
            "About SNS Player",
            lambda: self.info(
                "About SNS Player",
                f"SNS Player  {VERSION}\n\nA local video player for Linux.\nBuilt with Python, Qt 5 and GStreamer.\n\nLicense  ·  GPL-3.0-or-later",
            ),
        )
        action(m, "Quit\tCtrl+Q", self.close)
        self.popup(m, self.more_btn, point=point)

    def reveal(self, path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    def info(self, title, text):
        m = QMessageBox(self)
        m.setWindowTitle(title)
        m.setTextFormat(Qt.PlainText)
        m.setText(text)
        m.setTextInteractionFlags(Qt.TextSelectableByMouse)
        m.exec_()
        m.deleteLater()

    def details(self):
        v, _ = self.p.tracks("video")
        a, _ = self.p.tracks("audio")
        t, _ = self.p.tracks("text")
        try:
            size = f"{os.path.getsize(self.path) / 1048576:.1f} MiB"
        except OSError:
            size = "Unavailable"
        lines = [
            self.path,
            "",
            f"{self.p.width} × {self.p.height}    ·    {self.p.fps:.2f} fps    ·    {stamp(self.total)}    ·    {size}",
        ]
        for key, tracks in [("Video", v), ("Audio", a), ("Subtitles", t)]:
            lines.extend(["", key] + (tracks[:8] or ["None"]))
        if self.cap:
            lines.append("External  ·  " + self.cap.path.name)
        self.info("Video details", "\n".join(lines))

    def help(self):
        d = QDialog(self)
        d.setWindowTitle("Keyboard shortcuts")
        col = box(d, True, (24, 18, 24, 18), 13)
        col.addWidget(label("Keyboard shortcuts", "title"))
        layout = QFormLayout()
        layout.setSpacing(8)
        col.addLayout(layout)
        for keys, description in [
            ("Ctrl+O  /  Ctrl+Shift+O", "Open videos  /  folder"),
            ("Ctrl+L  /  P", "Add to playlist  /  show playlist"),
            ("Space  /  K", "Play or pause"),
            ("←  /  →", "Seek 10 seconds"),
            ("Shift+←  /  Shift+→", "Previous  /  next video"),
            ("↑  /  ↓  /  M", "Volume up  /  down  /  mute"),
            ("[  /  ]  /  Backspace", "Slower  /  faster  /  normal"),
            (",  /  .", "Step back  /  forward one frame"),
            ("Home  /  0–9  /  Ctrl+G", "Restart  /  seek by 10%  /  jump to time"),
            ("F  /  F11  /  Esc", "Fullscreen  /  leave fullscreen"),
            ("Ctrl+M", "Toggle mini player"),
            ("V  /  Ctrl+U", "Subtitle menu  /  load subtitles"),
            ("B", "Set loop start, end, then clear"),
            ("R  /  S  /  I", "Rotate  /  save frame  /  video details"),
            ("X  /  Ctrl+Q", "Stop  /  quit"),
        ]:
            layout.addRow(label(keys, "dim"), label(description))
        col.addWidget(button(None, "Done", d.accept, "Done", "primary"))
        d.exec_()
        d.deleteLater()

    def full(self):
        if not self.path:
            return
        if self.mini:
            self.toggle_mini()
        if self.isFullScreen():
            self.showMaximized() if self.return_maximized else self.showNormal()
        else:
            self.return_maximized = self.isMaximized()
            self.set_side(False)
            self.showFullScreen()
        self.full_btn.setIcon(icon("unfull" if self.isFullScreen() else "full"))
        self.show_controls()

    def toggle_mini(self):
        if not self.path:
            return
        if self.isFullScreen():
            self.full()
        self.mini = not self.mini
        if self.mini:
            self.saved_geometry = self.saveGeometry()
            self.set_side(False)
            self.setMinimumSize(300, 169)
            self.header.hide()
            self.bottom.hide()
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            self.showNormal()
            self.resize(448, 252)
            rect = self.screen_area()
            self.move(rect.right() - self.width() - 28, rect.bottom() - self.height() - 60)
            self.notify("Mini player   ·   Esc to return", 2200)
        else:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
            self.setMinimumSize(670, 400)
            self.restoreGeometry(self.saved_geometry)
            self.show()
        self.show_controls()

    def screen_area(self):
        return (
            self.windowHandle().screen().availableGeometry()
            if self.windowHandle()
            else QApplication.primaryScreen().availableGeometry()
        )

    def show_controls(self):
        self.screen.unsetCursor()
        self.header.setVisible(not self.mini)
        self.bottom.setVisible(bool(self.path) and not self.mini)
        if (self.isFullScreen() or self.mini) and self.p.playing:
            self.hide_timer.start()

    def hide_controls(self):
        if (self.isFullScreen() or self.mini) and self.p.playing and not self.side.isVisible():
            if (
                self.header.underMouse()
                or self.bottom.underMouse()
                or QApplication.activePopupWidget()
                or self.seek.isSliderDown()
            ):
                self.hide_timer.start()
            else:
                self.header.hide()
                self.bottom.hide()
                self.screen.setCursor(Qt.BlankCursor)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "cards"):
            self.side.setFixedWidth(min(318, max(238, round(self.width() * 0.285))))
            self.percent.setVisible(self.width() >= 790)
            self.volume.setFixedWidth(96 if self.width() >= 790 else 64)
            QTimer.singleShot(0, self.layout_titles)

    def keyPressEvent(self, e):
        key = e.key()
        ctrl = e.modifiers() & Qt.ControlModifier
        shift = e.modifiers() & Qt.ShiftModifier
        if key == Qt.Key_Escape:
            if self.mini:
                self.toggle_mini()
            elif self.side.isVisible():
                self.set_side(False)
            elif self.isFullScreen():
                self.full()
            return
        if ctrl:
            if key == Qt.Key_O:
                self.folder() if shift else self.browse()
            elif key == Qt.Key_L:
                self.browse(True)
            elif key == Qt.Key_Q:
                self.close()
            elif key == Qt.Key_U and self.path:
                self.browse_sub()
            elif key == Qt.Key_M:
                self.toggle_mini()
            elif key == Qt.Key_G and self.path:
                self.go_time()
            return
        if self.search.hasFocus() and e.text():
            return super().keyPressEvent(e)
        if e.isAutoRepeat() and key not in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            return
        if key == Qt.Key_F1:
            self.help()
        elif key == Qt.Key_P:
            self.toggle_side()
        elif key in (Qt.Key_Space, Qt.Key_K, Qt.Key_MediaTogglePlayPause):
            self.toggle()
        elif key == Qt.Key_MediaPlay:
            if not self.p.playing:
                self.toggle()
        elif key == Qt.Key_MediaPause:
            if self.p.playing:
                self.toggle()
        elif not self.path:
            return
        elif key in (Qt.Key_X, Qt.Key_MediaStop):
            self.stop()
        elif key == Qt.Key_MediaNext or (key == Qt.Key_Right and shift):
            self.step(1)
        elif key == Qt.Key_MediaPrevious or (key == Qt.Key_Left and shift):
            self.step(-1)
        elif key in (Qt.Key_F, Qt.Key_F11):
            self.full()
        elif key == Qt.Key_M:
            self.mute()
        elif key in (Qt.Key_Left, Qt.Key_Right):
            self.skip(-10 if key == Qt.Key_Left else 10)
        elif key in (Qt.Key_Up, Qt.Key_Down):
            self.change_volume(5 if key == Qt.Key_Up else -5)
        elif key == Qt.Key_Home:
            self.jump(0)
        elif Qt.Key_0 <= key <= Qt.Key_9:
            self.jump((key - Qt.Key_0) * self.total / 10)
        elif key in (Qt.Key_BracketLeft, Qt.Key_BracketRight):
            self.set_speed(
                SPEEDS[
                    max(
                        0,
                        min(
                            len(SPEEDS) - 1,
                            SPEEDS.index(self.p.rate) + (1 if key == Qt.Key_BracketRight else -1),
                        ),
                    )
                ]
            )
        elif key in (Qt.Key_Comma, Qt.Key_Period) and self.p.ready:
            if self.p.playing:
                self.toggle()
            delta = (1 if key == Qt.Key_Period else -1) / (self.p.fps or 30)
            self.jump(self.pos + delta)
            self.notify(f"{self.pos:.3f} s", 900)
        elif key == Qt.Key_Backspace:
            self.set_speed(1.0)
        elif key == Qt.Key_B:
            self.mark_loop()
        elif key == Qt.Key_V:
            if self.mini:
                self.toggle_mini()
            self.show_controls()
            self.sub_menu()
        elif key == Qt.Key_R:
            self.rotate()
        elif key == Qt.Key_S:
            self.snapshot()
        elif key == Qt.Key_I:
            self.details()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.tick_timer.stop()
        self.checkpoint()
        self.inhibit(False)
        self.p.close()
        e.accept()


def create_app():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    a = QApplication([sys.argv[0]])
    a.setApplicationName(NAME)
    a.setDesktopFileName("sns-player")
    a.setApplicationVersion(VERSION)
    a.setStyle("Fusion")
    pal = QPalette()
    for role, color in [
        (QPalette.Window, "#060606"),
        (QPalette.WindowText, WHITE),
        (QPalette.Base, "#000000"),
        (QPalette.AlternateBase, "#121212"),
        (QPalette.Text, WHITE),
        (QPalette.Button, "#1c1c1c"),
        (QPalette.ButtonText, WHITE),
        (QPalette.Highlight, "#145544"),
        (QPalette.HighlightedText, WHITE),
        (QPalette.PlaceholderText, MUTED),
        (QPalette.Link, MINT),
    ]:
        pal.setColor(role, QColor(color))
    a.setPalette(pal)
    a.setStyleSheet(STYLE)
    a.setWindowIcon(QIcon(LOGO))
    return a


if __name__ == "__main__":
    if "--version" in sys.argv[1:]:
        print(NAME, VERSION)
        sys.exit(0)
    a = create_app()
    try:
        w = Window()
    except RuntimeError as exc:
        QMessageBox.critical(None, NAME, str(exc))
        sys.exit(1)
    area = w.screen_area()
    w.resize(min(1080, round(area.width() * 0.9)), min(660, round(area.height() * 0.89)))
    w.show()
    if len(sys.argv) > 1:
        files = [
            QUrl(f).toLocalFile() if f.startswith("file://") else f for f in sys.argv[1:] if f != "--"
        ]
        QTimer.singleShot(0, lambda: w.accept_files(files))
    sys.exit(a.exec_())
