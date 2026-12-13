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
current = "1.1.0"
new = "1.1.12"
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
            up.validate(data, current, "GitHub", "1.1.13", sha)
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

    def test_update_dialog(self):
        window = Window(silent=True)
        window.show()
        with patch.object(up, "download", side_effect=fetch(fixture())):
            dialog = up.UpdateDialog(window, current)
            dialog.show()
            for _ in range(100):
                QTest.qWait(25)
                if dialog.candidate:
                    break
            self.assertEqual(dialog.candidate.version, new)
            self.assertTrue(dialog.primary.isVisible())
            dialog.close()
        with patch.object(up, "download", side_effect=HTTPError(up.LATEST, 404, "missing", {}, None)):
            dialog = up.UpdateDialog(window, current)
            dialog.show()
            for _ in range(100):
                QTest.qWait(25)
                if dialog.retry.isVisible():
                    break
            self.assertIn("No public release", dialog.explanation.text())
            self.assertFalse(dialog.primary.isVisible())
            dialog.close()
        window.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
