"""Real decoder and Qt integration checks, with no display or audio device."""

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
scratch = tempfile.TemporaryDirectory()
work = Path(scratch.name)
os.environ["XDG_CONFIG_HOME"] = str(work / "config")
sys.path.insert(0, os.environ.get("SNS_APP", str(Path(__file__).resolve().parents[1] / "app")))
from engine import D, read
from main import Window, create_app
from media import Captions, Settings, collect, siblings, stamp
from PyQt5.QtCore import QPoint, Qt, QTimer
from PyQt5.QtGui import QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog

a = create_app()


def waitfor(test, timeout=5):
    limit = time.monotonic() + timeout
    while not test() and time.monotonic() < limit:
        QTest.qWait(25)
    if not test():
        raise AssertionError("Timed out: " + repr(test))


def encode(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", *args], check=True)


def setUpModule():
    global mp4, webm, mkv, srt
    mp4 = work / "Review ★ 2.mp4"
    webm = work / "demo 10.webm"
    mkv = work / "mix.mkv"
    srt = work / "Captions.srt"
    srt.write_text(
        "1\n00:00:00,010 --> 00:00:04,000\n<i>Hello</i> 🌍\n\n2\n00:00:05,000 --> 00:00:08,900\nSecond\n",
        encoding="utf8",
    )
    common = [
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=320x180:r=24",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=340:sample_rate=48000",
        "-t",
        "12",
        "-threads",
        "2",
    ]
    encode(*common, "-c:v", "libx264", "-profile:v", "baseline", "-c:a", "aac", str(mp4))
    encode(*common, "-c:v", "libvpx-vp9", "-speed", "7", "-c:a", "libopus", str(webm))
    encode(
        "-i",
        str(webm),
        "-i",
        str(srt),
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-map",
        "0:a",
        "-map",
        "1:s",
        "-c",
        "copy",
        "-metadata:s:a:0",
        "language=hin",
        "-metadata:s:a:1",
        "language=eng",
        str(mkv),
    )


class LocalFiles(unittest.TestCase):
    def test_subtitles_time(self):
        self.assertEqual(stamp(3661), "1:01:01")
        self.assertEqual(Captions(srt).at(2), "Hello 🌍")
        self.assertEqual(Captions(srt).at(4.5), "")
        vtt = work / "test.vtt"
        vtt.write_text("WEBVTT\n\n00:02.200 --> 00:05.050 align:start\nHi &amp; bye")
        self.assertEqual(Captions(vtt).at(3), "Hi & bye")
        ass = work / "test.ass"
        ass.write_text(r"Dialogue: 0,0:00:00.00,0:00:04.58,Default,,0,0,0,,{\b1}Line 1\NLine 2")
        self.assertEqual(Captions(ass).at(2), "Line 1\nLine 2")

    def test_order_playlist(self):
        folder = work / "episodes"
        folder.mkdir()
        for name in ("e10.mkv", "e2.mkv", ".hidden.mp4", "ignore.txt"):
            (folder / name).touch()
        self.assertEqual([Path(i).name for i in collect([folder])], ["e2.mkv", "e10.mkv"])
        pl = work / "local.m3u8"
        pl.write_text(
            "#EXTM3U\n"
            + mp4.as_uri()
            + "\nhttps://example.org/remote.mp4\n"
            + webm.name
            + "\n"
            + webm.name
            + "\n"
        )
        self.assertEqual(collect([pl]), [str(mp4), str(webm)])
        self.assertEqual(siblings(folder / "e2.mkv"), collect([folder]))


class Playback(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(work / "config", ignore_errors=True)
        self.w = Window(silent=True)
        self.w.show()
        QTest.qWait(40)

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QTest.qWait(60)

    def open(self, *files):
        self.w.accept_files([str(p) for p in files])
        waitfor(lambda: self.w.screen.image is not None and self.w.pos > 0.04)

    def key(self, key, modifier=Qt.NoModifier):
        QTest.keyClick(self.w, key, modifier)
        QTest.qWait(55)

    def test_open_one_and_single_click(self):
        folder = work / "siblings"
        folder.mkdir()
        for name, media in [
            ("Clip 11.MP4", mp4),
            ("Clip 3.mkv", mkv),
            ("Clip 2.webm", webm),
            (".private.mp4", mp4),
        ]:
            (folder / name).symlink_to(media)
        (folder / "nested").mkdir()
        (folder / "nested" / "other.mp4").symlink_to(mp4)
        (folder / "notes.txt").touch()
        (folder / "Clip 3.srt").symlink_to(srt)
        chosen = folder / "Clip 3.mkv"
        self.open(chosen)
        w = self.w
        waitfor(lambda: w.items.count() == 3)
        self.assertEqual([Path(x).name for x in w.queue], ["Clip 2.webm", "Clip 3.mkv", "Clip 11.MP4"])
        self.assertTrue(w.side.isHidden())
        self.assertTrue(w.isMaximized())
        w.playlist_btn.click()
        QTest.qWait(35)
        self.assertTrue(w.playlist_btn.isChecked())
        self.assertTrue(w.side.isVisible())
        self.assertEqual(w.path, str(chosen))
        self.assertEqual(w.items.currentRow(), 1)
        self.assertEqual(w.sidecar, str(folder / "Clip 3.srt"))
        self.assertFalse(w.external)
        self.assertIsNone(w.embedded)
        self.assertFalse(w.screen.caption)
        self.assertFalse(read(w.p.pipe, "flags", ctypes.c_uint) & 4)
        w.load_sub(w.sidecar)
        waitfor(lambda: bool(w.screen.caption))
        point = w.items.visualItemRect(w.items.item(0)).center()
        QTest.mouseClick(w.items.viewport(), Qt.LeftButton, pos=point)
        waitfor(lambda: w.path.endswith("Clip 2.webm") and w.p.ready)
        self.assertFalse(w.screen.caption or w.external or w.embedded is not None)
        self.assertFalse(read(w.p.pipe, "flags", ctypes.c_uint) & 4)
        w.apply_neighbours(w.scan_id - 1, str(chosen), [str(chosen)])
        self.assertEqual(len(w.queue), 3)
        w.step(1)
        waitfor(lambda: w.p.ready and w.path == str(chosen))
        self.assertFalse(w.external or w.screen.caption)
        w.select_sub(0)
        self.assertTrue(read(w.p.pipe, "flags", ctypes.c_uint) & 4)
        w.step(1)
        waitfor(lambda: w.p.ready and w.path.endswith("Clip 11.MP4"))
        self.assertFalse(read(w.p.pipe, "flags", ctypes.c_uint) & 4)
        self.assertIsNone(w.embedded)

    def test_caption_default_on_new_open_and_preserved_multiselect(self):
        self.open(mp4, webm, srt)
        w = self.w
        self.assertEqual(w.queue, [str(mp4), str(webm)])
        self.assertFalse(w.external)
        self.assertFalse(w.screen.caption)
        self.assertEqual(w.sidecar, str(srt))
        w.accept_files([str(srt)])
        waitfor(lambda: bool(w.screen.caption))
        w.step()
        waitfor(lambda: w.p.ready)
        self.assertFalse(w.external)
        self.assertFalse(w.screen.caption)

    def test_history_import(self):
        path = work / "config" / "luma-player" / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"volume":31,"recent":["old.mp4"],"resume":{"old.mp4":54}}')
        cfg = Settings()
        self.assertEqual(cfg.resume.get("old.mp4"), 54)
        self.assertEqual(cfg.data["volume"], 31)
        cfg.recent.clear()
        cfg.save()
        self.assertEqual(cfg.path.parent.name, "sns-player")
        self.assertFalse(Settings().recent)

    def test_transport(self):
        w = self.w
        self.open(mp4)
        self.assertEqual(w.p.width, 320)
        self.assertAlmostEqual(w.total, 12, delta=0.15)
        self.key(Qt.Key_Space)
        self.assertFalse(w.p.playing)
        self.key(Qt.Key_5)
        waitfor(lambda: abs(w.p.clock() - 6) < 0.1)
        self.key(Qt.Key_Period)
        waitfor(lambda: w.p.clock() > 6.022)
        self.key(Qt.Key_Comma)
        waitfor(lambda: abs(w.p.clock() - 6) < 0.022)
        self.key(Qt.Key_BracketRight)
        self.assertEqual(w.p.rate, 1.25)
        self.key(Qt.Key_M)
        self.assertEqual(read(w.p.pipe, "mute"), 1)
        self.key(Qt.Key_Up)
        self.assertAlmostEqual(read(w.p.pipe, "volume", D), 0.8, places=4)
        self.key(Qt.Key_R)
        self.assertEqual(w.screen.rotation, 90)
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(work / "frame.png"), "")):
            w.snapshot()
        self.assertEqual(QImage(str(work / "frame.png")).height(), 320)
        self.key(Qt.Key_Space)
        waitfor(lambda: w.pos > 6.4)
        self.key(Qt.Key_X)
        self.assertFalse(w.p.active)
        self.assertGreater(Settings().resume[str(mp4)], 6)
        w.cards.itemAt(0).widget().click()
        waitfor(lambda: w.p.ready and w.pos >= 6)
        w.toggle_history()
        self.assertEqual(Settings().recent, [])
        self.assertEqual(Settings().resume, {})

    def test_subtitles_tracks(self):
        w = self.w
        self.open(mkv)
        self.assertEqual(len(w.p.tracks("text")[0]), 1)
        self.assertEqual(len(w.p.tracks("audio")[0]), 2)
        w.p.audio(1)
        waitfor(lambda: w.p.tracks("audio")[1] == 1)
        w.load_sub(str(srt))
        waitfor(lambda: w.screen.caption == "Hello 🌍")
        w.subtitle_delay(5.0)
        waitfor(lambda: not w.screen.caption)
        w.subtitle_delay(0)
        w.audio_delay(0.25)
        self.assertEqual(read(w.p.pipe, "av-offset", ctypes.c_int64), -250000000)
        w.select_sub(None)
        w.p.color("brightness", 0.2)
        self.assertAlmostEqual(read(w.p.balance, "brightness", D), 0.2)
        w.set_mode("Fill")
        QTest.qWait(50)

    def test_playlist_and_end(self):
        w = self.w
        self.open(webm, mp4)
        self.assertTrue(w.side.isHidden())
        self.assertTrue(w.isMaximized())
        w.playlist_btn.click()
        QTest.qWait(35)
        self.assertTrue(w.playlist_btn.isChecked())
        self.assertTrue(w.side.isVisible())
        self.assertEqual(w.items.count(), 2)
        w.search.setText("10")
        self.assertTrue(w.items.item(1).isHidden())
        w.search.clear()
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(work / "saved.m3u8"), "")):
            w.export()
        self.assertEqual(collect([work / "saved.m3u8"]), w.queue)
        w.jump(11.6)
        waitfor(lambda: w.path == str(mp4) and w.p.ready)
        w.jump(11.7)
        waitfor(lambda: w.finished)
        self.assertFalse(w.p.playing)
        self.key(Qt.Key_Space)
        waitfor(lambda: w.pos < 2 and w.p.playing and w.pos > 0.05)
        w.remove(str(mp4))
        waitfor(lambda: w.p.ready and w.path == str(webm))
        w.clear_queue()
        self.assertFalse(w.queue)

    def test_embedded_subtitle_selection(self):
        embedded = work / "with-ass.mkv"
        encode("-i", str(mkv), "-map", "0", "-c", "copy", "-c:s", "ass", str(embedded))
        w = self.w
        self.open(embedded)
        w.select_sub(0)
        w.jump(1)
        waitfor(lambda: w.pos > 1.2)
        self.assertEqual(w.p.tracks("text")[1], 0)
        self.assertTrue(read(w.p.pipe, "flags", ctypes.c_uint) & 4)
        w.select_sub(None)
        self.assertFalse(read(w.p.pipe, "flags", ctypes.c_uint) & 4)

    def test_loop_speed(self):
        w = self.w
        self.open(webm)
        w.set_speed(2.0)
        t = w.pos
        QTest.qWait(650)
        self.assertGreater(w.pos - t, 0.91)
        self.key(Qt.Key_B)
        QTest.qWait(270)
        self.key(Qt.Key_B)
        self.assertEqual(len(w.markers), 2)
        QTest.qWait(650)
        self.assertTrue(w.markers[0] - 0.05 <= w.pos <= w.markers[1] + 0.1)
        self.key(Qt.Key_B)
        self.assertFalse(w.markers)
        w.repeat = 2
        w.jump(11.5)
        QTest.qWait(900)
        self.assertTrue(w.p.playing and w.pos < 4)

    def test_fullscreen_idle_over_button_and_resume(self):
        self.open(mp4, webm)
        w = self.w
        self.assertIn(mp4.name, w.windowTitle())
        self.assertTrue(w.header.isHidden())
        self.assertTrue(w.side.isHidden())
        self.assertTrue(w.isMaximized())
        w.playlist_btn.click()
        QTest.qWait(35)
        self.assertTrue(w.playlist_btn.isChecked())
        self.assertTrue(w.side.isVisible())
        QTest.mouseClick(w.full_btn, Qt.LeftButton)
        QTest.qWait(100)
        self.assertTrue(w.isFullScreen())
        self.assertTrue(w.side.isHidden())
        self.assertEqual(w.hide_timer.interval(), 1000)
        screen_size = w.screen.size()
        self.assertEqual(screen_size, w.shell.size())
        QTest.mouseMove(w.full_btn, QPoint(11, 12))
        w.notify("Temporary message", 4000)
        QTest.qWait(750)
        self.assertTrue(w.bottom.isVisible())
        waitfor(w.bottom.isHidden, 0.6)
        self.assertTrue(w.header.isHidden() and w.toast.isHidden())
        self.assertEqual(w.screen.cursor().shape(), Qt.BlankCursor)
        self.assertEqual(screen_size, w.screen.size())
        QTest.mouseMove(w.screen, QPoint(155, 131))
        waitfor(w.bottom.isVisible)
        self.assertNotEqual(w.screen.cursor().shape(), Qt.BlankCursor)
        w.toggle()
        QTest.qWait(1100)
        self.assertTrue(w.bottom.isVisible())
        self.assertFalse(w.hide_timer.isActive())
        w.toggle()
        waitfor(w.bottom.isHidden, 1.5)
        self.key(Qt.Key_Escape)
        self.assertFalse(w.isFullScreen())
        self.assertFalse(w.hide_timer.isActive())
        self.assertTrue(w.bottom.isVisible())
        self.assertTrue(w.header.isHidden())
        self.assertNotEqual(w.screen.cursor().shape(), Qt.BlankCursor)

    def test_fullscreen_drag_playlist_and_next_file(self):
        self.open(mp4, webm)
        w = self.w
        self.key(Qt.Key_F11)
        w.volume.setSliderDown(True)
        w.hide_controls()
        self.assertTrue(w.bottom.isVisible() and w.hide_timer.isActive())
        w.volume.setSliderDown(False)
        self.key(Qt.Key_P)
        self.assertTrue(w.side.isVisible())
        waitfor(w.side.isHidden, 1.5)
        self.assertTrue(w.bottom.isHidden())
        w.step()
        waitfor(lambda: w.p.ready and w.path == str(webm))
        waitfor(w.bottom.isHidden, 1.5)
        self.assertTrue(w.isFullScreen())
        self.assertTrue(w.side.isHidden())
        w.stop()
        self.assertTrue(w.header.isVisible())
        self.assertFalse(w.isFullScreen())
        self.assertFalse(w.hide_timer.isActive())

    def test_menu_actions_and_title(self):
        w = self.w
        for playing in (False, True):
            if playing:
                self.open(webm)
            button = w.more_btn if playing else w.home_menu
            self.assertTrue(button.isVisible())
            with (
                patch.object(w, "popup") as popup,
                patch.object(w, "browse") as browse,
                patch.object(w, "check_updates") as update,
            ):
                button.click()
                menu, anchor = popup.call_args.args
                self.assertIs(anchor, button)
                actions = {item.text().split("\t")[0]: item for item in menu.actions()}
                self.assertTrue(actions["Recent videos"].menu().isWindow())
                self.assertTrue(any("playlist" in name.lower() for name in actions))
                actions["Open video…"].trigger()
                actions["Update SNS Player…"].trigger()
                browse.assert_called_once_with()
                update.assert_called_once_with()
                menu.deleteLater()
        self.assertEqual(w.windowTitle().count(webm.name), 1)
        self.assertTrue(w.header.isHidden())

    def test_source_rate_and_pixel_aspect(self):
        # Exercise a cadence above the old fixed polling limit and non-square pixels.
        clip = work / "high-rate.mp4"
        encode(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=320x180:r=120,setsar=4/3",
            "-frames:v",
            "120",
            "-threads",
            "2",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            str(clip),
        )
        w = self.w
        w.queue = [str(clip)]
        received = []
        original = w.p.frame

        def record(preroll):
            frame = original(preroll)
            if frame is not None and not preroll:
                received.append(frame.size())
            return frame

        with patch.object(w.p, "frame", side_effect=record):
            w.load(str(clip))
            waitfor(lambda: w.finished)
        self.assertEqual(len(received), 120)
        self.assertTrue(all((s.width(), s.height()) == (320, 180) for s in received))
        self.assertAlmostEqual(w.p.fps, 120)
        self.assertAlmostEqual(w.p.pixel_aspect, 4 / 3)
        self.assertEqual(w.p.rate, 1)
        self.assertEqual(read(w.p.sink, "drop"), 0)
        self.assertEqual(read(w.p.sink, "sync"), 1)

    def test_actual_size_pixels_and_paused_seek(self):
        self.open(mp4)
        w = self.w
        w.toggle()
        w.set_side(False)
        w.set_mode("Actual size (1:1)")
        w.resize(951, 581)
        QTest.qWait(120)
        before = w.screen.image
        w.jump(6)
        waitfor(lambda: w.screen.image is not before)
        frame = w.screen.image
        shot = w.screen.grab().toImage()
        x = round((shot.width() - frame.width()) / 2)
        y = round((shot.height() - frame.height()) / 2)
        crop = shot.copy(x, y, frame.width(), frame.height()).convertToFormat(QImage.Format_RGB32)
        self.assertEqual(crop, frame)
        self.assertNotEqual(before, frame)
        self.assertEqual(shot.pixelColor(1, 1).name(), "#000000")

    def test_modes(self):
        w = self.w
        self.open(webm)
        self.key(Qt.Key_F)
        self.assertTrue(w.isFullScreen())
        self.key(Qt.Key_Escape)
        self.assertFalse(w.isFullScreen())
        self.key(Qt.Key_M, Qt.ControlModifier)
        self.assertTrue(w.mini and w.bottom.isHidden())
        self.key(Qt.Key_Escape)
        self.assertTrue(w.bottom.isVisible() and not w.mini)
        QTest.mouseClick(w.seek, Qt.LeftButton, pos=QPoint(w.seek.width() // 2, 9))
        waitfor(lambda: 5.7 < w.pos < 7)
        for popup in (
            w.speed_menu,
            w.sub_menu,
            w.options,
            w.more,
            w.recents,
            w.help,
            w.adjustments,
            w.details,
        ):

            def done():
                widget = QApplication.activePopupWidget() or QApplication.activeModalWidget()
                if widget:
                    widget.close()

            QTimer.singleShot(80, done)
            popup()
        self.assertTrue(w.p.playing)

    def test_bad_file_and_recovery(self):
        bad = work / "broken.mp4"
        bad.write_bytes(b"invalid")
        w = self.w
        w.accept_files([str(bad)])
        waitfor(lambda: not w.p.active)
        self.assertIn("Could not play", w.status)
        self.open(mp4)
        self.assertTrue(w.p.ready)

    def test_async_folder(self):
        folder = work / "library"
        folder.mkdir()
        (folder / "Clip 01.mp4").symlink_to(mp4)
        (folder / "Clip 02.webm").symlink_to(webm)
        self.open(folder)
        self.assertEqual(len(self.w.queue), 2)
        self.assertTrue(self.w.isMaximized())
        self.assertTrue(self.w.side.isHidden())
        self.w.playlist_btn.click()
        self.assertTrue(self.w.side.isVisible())
        self.w.playlist_btn.click()
        self.assertTrue(self.w.side.isHidden())
        self.key(Qt.Key_Right, Qt.ShiftModifier)
        waitfor(lambda: self.w.p.ready and self.w.path.endswith("02.webm"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
