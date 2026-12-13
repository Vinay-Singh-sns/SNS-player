"""On-demand updates from SNS Player's public GitHub Releases.

Only the system package manager requests administrator privileges. Network
and validation work happen in an unprivileged worker, outside Qt's GUI loop.
"""

import hashlib
import json
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from threading import Thread

from PyQt5.QtCore import QProcess, QStandardPaths, Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QDialog, QFileDialog
from widgets import box, button, label

REPO = "Vinay-Singh-sns/SNS-player"
RELEASES = "https://github.com/" + REPO + "/releases"
LATEST = "https://api.github.com/repos/" + REPO + "/releases/latest"
LIMIT = 32 * 1024**2
VERSION_PATTERN = r"(?:0|[1-9]\d{0,8})\.(?:0|[1-9]\d{0,8})\.(?:0|[1-9]\d{0,8})"


@dataclass(frozen=True)
class Update:
    version: str
    data: bytes
    sha256: str
    source: str
    online: bool


def number(value):
    if not isinstance(value, str) or not re.fullmatch(VERSION_PATTERN, value, re.ASCII):
        raise ValueError("The release has an invalid version number.")
    return tuple(map(int, value.split(".")))


def allow_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {
        "github.com",
        "api.github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
        "github-releases.githubusercontent.com",
    }:
        raise ValueError("The download did not come from a GitHub release.")
    return url


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, allow_url(newurl))


def download(url, limit):
    request = urllib.request.Request(
        allow_url(url),
        headers={
            "User-Agent": "SNS-Player-Updater",
            "Accept": "application/vnd.github+json" if url == LATEST else "application/octet-stream",
        },
    )
    with urllib.request.build_opener(GitHubRedirect()).open(request, timeout=15) as response:
        allow_url(response.geturl())
        payload = response.read(limit + 1)
    if not payload or len(payload) > limit:
        raise ValueError("The release file is empty or too large.")
    return payload


def metadata(path):
    result = subprocess.run(
        ["/usr/bin/dpkg-deb", "--field", str(path), "Package", "Version", "Architecture"],
        capture_output=True,
        timeout=10,
        text=True,
        errors="replace",
    )
    fields = dict(line.split(": ", 1) for line in result.stdout.splitlines() if ": " in line)
    if result.returncode or fields.get("Package") != "sns-player" or fields.get("Architecture") != "all":
        raise ValueError("Choose an SNS Player .deb package for Ubuntu.")
    ver = fields.get("Version")
    number(ver)
    return ver


def validate(data, current, source, expected=None, digest=None):
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Invalid installer size.")
    actual = hashlib.sha256(data).hexdigest()
    if expected is not None and actual != digest:
        raise ValueError("The SHA-256 checksum did not match. Nothing was installed.")
    with tempfile.TemporaryDirectory(prefix="sns-verify-") as folder:
        path = Path(folder) / "check.deb"
        path.write_bytes(data)
        version = metadata(path)
    if expected is not None and version != expected:
        raise ValueError("The package version and the release tag differ.")
    if number(version) <= number(current):
        raise ValueError("This installer is the same version or older.")
    return Update(version, data, actual, source, expected is not None)


def latest(current):
    release = json.loads(download(LATEST, 2 * 1024**2))
    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        raise ValueError("No stable release is available.")
    tag = release.get("tag_name", "")
    version = tag.removeprefix("v")
    if number(version) <= number(current):
        return None
    filename = f"sns-player_{version}_all.deb"
    assets = {a.get("name"): a for a in release.get("assets", []) if isinstance(a, dict)}

    def asset(name):
        url = f"{RELEASES}/download/{tag}/{name}"
        item = assets.get(name, {})
        found = item.get("browser_download_url", "")
        if not isinstance(found, str) or found.lower() != url.lower():
            raise ValueError(f"Missing release file: {name}")
        return found

    url = asset(filename)
    checksum = (assets[filename].get("digest") or "").removeprefix("sha256:")
    if not checksum:
        lines = download(asset("SHA256SUMS"), 65536).decode("ascii").splitlines()
        checksum = next(
            (
                parts[0]
                for line in lines
                if len(parts := line.split()) == 2 and parts[1].lstrip("*") == filename
            ),
            "",
        )
    if not re.fullmatch(r"[0-9a-f]{64}", checksum):
        raise ValueError("The release has no valid SHA-256 checksum.")
    data = download(url, LIMIT)
    return validate(data, current, f"{REPO}  ·  {tag}", version, checksum)


def local_update(filename, current):
    path = Path(filename)
    if not path.is_file() or path.suffix.lower() != ".deb":
        raise ValueError("Choose a local .deb file.")
    with path.open("rb") as stream:
        return validate(stream.read(LIMIT + 1), current, str(path))


def install(update):
    # Stage precisely the verified bytes, never an untrusted filename.
    with tempfile.TemporaryDirectory(prefix="sns-install-") as folder:
        installer = Path(folder) / f"sns-player_{update.version}_all.deb"
        installer.write_bytes(update.data)
        if (
            hashlib.sha256(installer.read_bytes()).hexdigest() != update.sha256
            or metadata(installer) != update.version
        ):
            raise ValueError("The installer changed. Please check again.")
        command = [
            "/usr/bin/pkexec",
            "--disable-internal-agent",
            "/usr/bin/apt-get",
            "--yes",
            "--no-remove",
            "install",
            str(installer),
        ]
        result = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace"
        )
        if result.returncode in (126, 127):
            raise ValueError("Ubuntu authorization was cancelled or unavailable.")
        if result.returncode:
            lines = [s for s in result.stderr.splitlines() if s.startswith("E:")]
            raise ValueError(
                lines[-1][:280]
                if lines
                else "APT could not install this package. Close other software installers and try again."
            )
    result = subprocess.run(
        ["/usr/bin/dpkg-query", "-W", "-f=${Status} ${Version}", "sns-player"],
        capture_output=True,
        timeout=10,
        text=True,
    )
    if result.returncode or result.stdout.strip() != "install ok installed " + update.version:
        raise ValueError("Ubuntu could not confirm the new version. Restart the player and check About.")
    return update.version


class UpdateDialog(QDialog):
    completed = pyqtSignal(int, str, object, str)

    def __init__(self, window, version):
        super().__init__(window)
        self.window = window
        self.current = version
        self.candidate = None
        self.sequence = 0
        self.installing = False
        self.setWindowTitle("Update SNS Player")
        self.setFixedWidth(510)
        col = box(self, True, (24, 22, 24, 20), 12)
        top = box()
        top.addWidget(label("SNS Player", "word"))
        top.addStretch()
        top.addWidget(label("Installed  ·  " + version, "count"))
        col.addLayout(top)
        col.addSpacing(7)
        self.title = label("", "title")
        self.explanation = label("", "dim")
        self.explanation.setWordWrap(True)
        self.explanation.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.explanation.setMinimumHeight(48)
        col.addWidget(self.title)
        col.addWidget(self.explanation)
        self.primary = button(
            None, "Install update and restart", self.apply, "Install and restart", "primary", height=40
        )
        self.primary.hide()
        col.addWidget(self.primary)
        row = box(spacing=8)
        col.addLayout(row)
        self.file_btn = button(None, "Choose a local installer", self.choose, "Open .deb")
        self.site_btn = button(
            None, "Open GitHub Releases", lambda: QDesktopServices.openUrl(QUrl(RELEASES)), "Releases"
        )
        self.retry = button(None, "Check GitHub again", self.check, "Retry")
        self.dismiss = button(None, "Close", self.reject, "Close")
        for b in [self.file_btn, self.site_btn, self.retry, self.dismiss]:
            row.addWidget(b)
        self.completed.connect(self.done_work)
        self.check()

    def check(self):
        if self.installing:
            return
        self.run("check", lambda: latest(self.current))

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open SNS Player installer",
            QStandardPaths.writableLocation(QStandardPaths.DownloadLocation),
            "Debian package (*.deb)",
        )
        if path:
            self.run("file", lambda: local_update(path, self.current))

    def run(self, mode, task):
        self.sequence += 1
        seq = self.sequence
        self.installing = mode == "install"
        self.candidate = None
        self.primary.hide()
        self.retry.hide()
        # An online install must never begin behind the local package chooser.
        self.file_btn.setEnabled(False)
        self.site_btn.setEnabled(not self.installing)
        self.dismiss.setEnabled(not self.installing)
        self.dismiss.setText("Close" if self.installing else "Cancel")
        self.dismiss.setAccessibleName(self.dismiss.text())
        self.dismiss.setToolTip(self.dismiss.text())
        self.explanation.setToolTip("")
        if self.installing:
            self.title.setText("Installing the update…")
            self.explanation.setText(
                "Approve the Ubuntu authorization prompt if shown. SNS Player will restart after installation."
            )
        elif mode == "file":
            self.title.setText("Checking package…")
            self.explanation.setText("Checking the app name, version and architecture.")
        else:
            self.title.setText("Checking for updates…")
            self.explanation.setText(
                "If an update is available, SNS Player will download it from GitHub, "
                "verify the package and ask Ubuntu to install it."
            )

        def worker():
            result = None
            error = ""
            try:
                result = task()
            except urllib.error.HTTPError as exc:
                error = {
                    404: "No public release was found. The repository may be private or have no published release yet.",
                    403: "GitHub denied this request. Try again later or open a local installer.",
                }.get(exc.code, f"GitHub returned HTTP {exc.code}. Try again later.")
            except (TimeoutError, urllib.error.URLError):
                error = (
                    "Could not reach GitHub. Check your internet connection or open a local installer."
                )
            except Exception as exc:
                error = str(exc)[:280] or "The update could not be completed."
            try:
                self.completed.emit(seq, mode, result, error)
            except RuntimeError:
                pass

        Thread(target=worker, daemon=True).start()

    def done_work(self, seq, mode, result, error):
        if seq != self.sequence:
            return
        self.installing = False
        self.dismiss.setEnabled(True)
        self.dismiss.setText("Close")
        self.dismiss.setToolTip("Close")
        self.dismiss.setAccessibleName("Close")
        self.site_btn.setEnabled(True)
        self.file_btn.setEnabled(True)
        self.candidate = None
        if error:
            self.title.setText(
                "Installation stopped" if mode == "install" else "Could not verify an update"
            )
            self.explanation.setText(error)
            self.retry.show()
        elif mode == "install":
            self.title.setText("Installed version " + result)
            self.explanation.setText("Reopen SNS Player to finish the update.")
            self.window.checkpoint()
            args = [self.window.path] if self.window.path and self.window.p.playing else []
            if QProcess.startDetached("/usr/bin/sns-player", args):
                self.accept()
                self.window.close()
        elif result is None:
            self.title.setText("You’re up to date")
            self.explanation.setText("No newer stable release is available from " + REPO + ".")
        elif mode == "check" and result.online:
            # Only an explicitly requested, verified online update can skip the
            # second in-app confirmation. Ubuntu still controls authorization.
            self.candidate = result
            self.apply()
            return
        elif mode == "file" and not result.online:
            self.candidate = result
            self.title.setText("Version " + result.version + " is ready")
            self.explanation.setText(
                result.source + "\nLocal file. Only install it if you trust its source."
            )
            self.explanation.setToolTip("SHA-256  " + result.sha256)
            self.primary.show()
        else:
            self.title.setText("Update stopped")
            self.explanation.setText("The package source could not be verified.")
            self.retry.show()
        self.adjustSize()

    def apply(self):
        if not self.candidate or self.installing:
            return
        package = self.candidate
        self.window.checkpoint()
        self.run("install", lambda: install(package))
        self.title.setText(f"Installing SNS Player {package.version}…")

    def reject(self):
        if not self.installing:
            self.sequence += 1
            super().reject()

    def closeEvent(self, event):
        if self.installing:
            event.ignore()
        else:
            super().closeEvent(event)
