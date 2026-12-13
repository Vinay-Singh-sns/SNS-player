"""Offline GitHub fixtures and real local Debian packages, without administrator privileges."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.environ.get("SNS_APP", str(Path(__file__).resolve().parents[1] / "app")))
import updater as up
from main import Window, create_app
from PyQt5.QtTest import QTest

a = create_app()
root = tempfile.TemporaryDirectory()
work = Path(root.name)
os.environ["XDG_CONFIG_HOME"] = str(work / "config")
current = "1.3.0"
new = "1.3.12"
name = f"sns-player_{new}_all.deb"
url = f"{up.RELEASES}/download/v{new}/"


def build_package(package):
    src = work / package
    (src / "DEBIAN").mkdir(parents=True, exist_ok=True)
    (src / "DEBIAN" / "control").write_text(
        f"Package: {package}\nVersion: {new}\nArchitecture: all\nMaintainer: Local tests <test@localhost>\nDescription: fixture\n"
    )
    output = work / (package + ".deb")
    subprocess.run(
        ["dpkg-deb", "--root-owner-group", "--build", str(src), str(output)],
        check=True,
        capture_output=True,
    )
    return output.read_bytes()


def setUpModule():
    global data, wrong, sha
    data = build_package("sns-player")
    wrong = build_package("wrong-app")
    sha = hashlib.sha256(data).hexdigest()


def fixture(digest=True):
    source = {
        "tag_name": "v" + new,
        "assets": [
            {
                "name": name,
                "browser_download_url": url + name,
                "digest": "sha256:" + sha if digest else None,
            },
            {"name": "SHA256SUMS", "browser_download_url": url + "SHA256SUMS"},
        ],
    }
    return {
        up.LATEST: json.dumps(source).encode(),
        url + name: data,
        url + "SHA256SUMS": (sha + "  " + name + "\n").encode(),
    }


def fetch(sources):
    return lambda link, limit: sources[link]


class TestUpdate(unittest.TestCase):
    def test_latest_stable_and_fallback(self):
        for use_digest in [True, False]:
            with patch.object(up, "download", side_effect=fetch(fixture(use_digest))):
                candidate = up.latest(current)
                self.assertEqual(candidate.data, data)
                self.assertEqual(candidate.version, new)
                self.assertTrue(candidate.online)
                self.assertIsNone(up.latest(new))
                self.assertIsNone(up.latest("2.0.0"))

    def test_invalid_data(self):
        fake = fixture()
        fake[url + name] = data + b"changed"
        with (
            patch.object(up, "download", side_effect=fetch(fake)),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            up.latest(current)
        with self.assertRaisesRegex(ValueError, "version and the release"):
            up.validate(data, current, "GitHub", "1.3.13", sha)
        with self.assertRaises(ValueError):
            up.validate(wrong, current, "local")
        with self.assertRaises(ValueError):
            up.validate(data, new, "local")
        with self.assertRaises(ValueError):
            up.validate(b"not a Debian installer", current, "local")
        for link in ("http://github.com/file", "https://evil.invalid/download", "file:///tmp/file"):
            with self.assertRaises(ValueError):
                up.allow_url(link)

    def test_local_and_system_install_command(self):
        candidate = up.local_update(work / "sns-player.deb", current)
        self.assertFalse(candidate.online)
        runner = subprocess.run

        def simulate(args, **kwargs):
            if args[0] == "/usr/bin/pkexec":
                self.assertEqual(
                    args[1:-1],
                    ["--disable-internal-agent", "/usr/bin/apt-get", "--yes", "--no-remove", "install"],
                )
                self.assertEqual(Path(args[-1]).read_bytes(), candidate.data)
                return subprocess.CompletedProcess(args, 0)
            if args[0] == "/usr/bin/dpkg-query":
                return subprocess.CompletedProcess(args, 0, "install ok installed " + new)
            return runner(args, **kwargs)

        with patch.object(up.subprocess, "run", side_effect=simulate):
            self.assertEqual(up.install(candidate), new)

    def test_authorization_cancelled(self):
        package = up.validate(data, current, "local")
        with (
            patch.object(up, "metadata", return_value=new),
            patch.object(up.subprocess, "run", return_value=subprocess.CompletedProcess([], 126)),
            self.assertRaisesRegex(ValueError, "cancelled"),
        ):
            up.install(package)

    def wait_for(self, condition):
        for _ in range(160):
            QTest.qWait(20)
            if condition():
                return
        self.fail("Timed out waiting for the update dialog")

    def window(self):
        window = Window(silent=True)
        window.show()
        self.addCleanup(window.close)
        return window

    def test_online_update_installs_and_restarts_once(self):
        with (
            patch.object(up, "download", side_effect=fetch(fixture())) as download,
            patch.object(up, "install", return_value=new) as install,
            patch.object(up.QProcess, "startDetached", return_value=True) as restart,
            patch.object(up.QFileDialog, "getOpenFileName") as chooser,
        ):
            window = self.window()
            QTest.qWait(60)
            download.assert_not_called()
            window.path = "/tmp/Clip 2.mp4"
            window.p.playing = True
            dialog = up.UpdateDialog(window, current)
            dialog.show()
            self.assertFalse(dialog.file_btn.isEnabled())
            self.wait_for(lambda: not dialog.isVisible())
            self.assertTrue(dialog.primary.isHidden())
            self.assertFalse(window.isVisible())
            install.assert_called_once()
            package = install.call_args.args[0]
            self.assertEqual(package.data, data)
            self.assertEqual(package.version, new)
            self.assertTrue(package.online)
            restart.assert_called_once_with("/usr/bin/sns-player", [window.path])
            chooser.assert_not_called()

    def test_manual_file_keeps_confirmation(self):
        with (
            patch.object(up, "download", side_effect=fetch(fixture())),
            patch.object(up, "install", return_value=new) as install,
            patch.object(
                up.QFileDialog, "getOpenFileName", return_value=(str(work / "sns-player.deb"), "")
            ),
            patch.object(up.QProcess, "startDetached", return_value=False) as restart,
        ):
            window = self.window()
            with patch.object(up, "latest", return_value=None):
                dialog = up.UpdateDialog(window, current)
                dialog.show()
                self.wait_for(dialog.file_btn.isEnabled)
            install.assert_not_called()
            self.assertIn("up to date", dialog.title.text())
            dialog.file_btn.click()
            self.wait_for(dialog.primary.isVisible)
            self.assertFalse(dialog.candidate.online)
            install.assert_not_called()
            dialog.primary.click()
            self.wait_for(lambda: restart.called)
            install.assert_called_once()
            self.assertIn("Reopen", dialog.explanation.text())
            dialog.close()

    def test_invalid_or_missing_release_never_installs(self):
        bad = fixture()
        bad[url + name] += b"changed"
        with patch.object(up, "install") as install:
            for failure, message in [
                (HTTPError(up.LATEST, 404, "missing", {}, None), "No public release"),
                (fetch(bad), "SHA-256"),
                (TimeoutError(), "Could not reach"),
            ]:
                with patch.object(up, "download", side_effect=failure):
                    dialog = up.UpdateDialog(self.window(), current)
                    dialog.show()
                    self.wait_for(dialog.retry.isVisible)
                    self.assertIn(message, dialog.explanation.text())
                    self.assertFalse(dialog.primary.isVisible())
                    self.assertTrue(dialog.file_btn.isEnabled())
                    dialog.close()
            install.assert_not_called()

    def test_cancel_before_download_completes(self):
        from threading import Event

        gate = Event()
        package = up.validate(data, current, "GitHub", new, sha)

        def delayed(version):
            gate.wait(3)
            return package

        with patch.object(up, "latest", side_effect=delayed), patch.object(up, "install") as install:
            dialog = up.UpdateDialog(self.window(), current)
            completed = []
            dialog.completed.connect(lambda *args: completed.append(args))
            dialog.show()
            dialog.dismiss.click()
            gate.set()
            self.wait_for(lambda: bool(completed))
            self.assertTrue(dialog.isHidden())
            install.assert_not_called()

    def test_declined_permission_stops_until_user_retries(self):
        with (
            patch.object(up, "download", side_effect=fetch(fixture(False))),
            patch.object(
                up, "install", side_effect=[ValueError("Authorization cancelled"), new]
            ) as install,
            patch.object(up.QProcess, "startDetached", return_value=True) as restart,
        ):
            window = self.window()
            dialog = up.UpdateDialog(window, current)
            dialog.show()
            self.wait_for(dialog.retry.isVisible)
            self.assertIn("cancelled", dialog.explanation.text())
            self.assertTrue(window.isVisible())
            restart.assert_not_called()
            install.assert_called_once()
            dialog.retry.click()
            self.wait_for(lambda: not dialog.isVisible())
            self.assertEqual(install.call_count, 2)
            restart.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
