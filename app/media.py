"""Local media, playlists, private preferences and subtitle parsing."""

import bisect
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PyQt5.QtCore import QIODevice, QSaveFile

EXT = set(
    "mp4 mkv webm avi mov m4v mpg mpeg ts m2ts mts ogv wmv asf flv 3gp 3g2 vob qt mjpeg mjpg divx f4v mxf m2v ogm dav hevc h264 h265 av1 rm rmvb y4m dv".split()
)
LISTS = {"m3u", "m3u8"}
SUBS = {"srt", "vtt", "ass", "ssa"}
VIDEO_FILTER = "Video files (" + " ".join("*." + x for x in sorted(EXT | LISTS)) + ");;All files (*)"
SUB_FILTER = "Subtitles (*.srt *.vtt *.ass *.ssa);;All files (*)"


def ext(path):
    return Path(path).suffix[1:].lower()


def stamp(seconds):
    s = max(0, int(seconds))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return (f"{h}:" if h else "") + f"{m:02}:{s:02}"


def natural(path):
    return [int(k) if k.isdecimal() else k.casefold() for k in re.split(r"(\d+)", str(path))]


def playlist(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if re.match(r"^[A-Za-z][\w+.-]*:", line):
                try:
                    u = urlsplit(line)
                except ValueError:
                    continue
                if u.scheme != "file" or u.netloc not in ("", "localhost"):
                    continue
                line = unquote(u.path)
            p = (path.parent / line).absolute()
            if ext(p) in EXT and p.is_file():
                yield str(p)


def siblings(selected):
    """Build the queue from this file's own directory. Never descend into subfolders."""
    chosen = Path(selected).absolute()
    paths = {str(chosen)}
    try:
        with os.scandir(chosen.parent) as listing:
            for entry in listing:
                if entry.name.startswith(".") or ext(entry.name) not in EXT:
                    continue
                try:
                    if entry.is_file():
                        paths.add(entry.path)
                except OSError:
                    continue
    except OSError:
        pass
    return sorted(paths, key=lambda path: (natural(Path(path).name), path))


def collect(paths):
    result = []
    for item in paths:
        path = Path(item).absolute()
        try:
            if path.is_dir():
                for base, dirs, files in os.walk(path):
                    dirs[:] = sorted((d for d in dirs if not d.startswith(".")), key=natural)
                    for name in sorted(files, key=natural):
                        p = Path(base) / name
                        if not name.startswith(".") and ext(name) in EXT and p.is_file():
                            result.append(str(p))
            elif path.is_file():
                if ext(path) in LISTS:
                    result.extend(playlist(path))
                elif ext(path) not in SUBS:
                    result.append(str(path))
        except (OSError, ValueError):
            continue
    return list(dict.fromkeys(result))


def save_bytes(path, data):
    f = QSaveFile(str(path))
    if not f.open(QIODevice.WriteOnly) or f.write(data) != len(data) or not f.commit():
        raise OSError(f.errorString())


class Settings:
    def __init__(self):
        self.path = (
            Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
            / "sns-player"
            / "settings.json"
        )
        try:
            legacy = self.path.parent.parent / "luma-player" / "settings.json"
            source = self.path if self.path.exists() or not legacy.is_file() else legacy
            self.data = json.loads(source.read_text(encoding="utf-8"))
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}
        self.recent = (
            [p for p in self.data.get("recent", []) if isinstance(p, str)][:20]
            if isinstance(self.data.get("recent"), list)
            else []
        )
        self.resume = self.data.get("resume", {})
        if not isinstance(self.resume, dict):
            self.resume = {}

    def save(self):
        self.data.update(recent=self.recent, resume=self.resume)
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            save_bytes(self.path, json.dumps(self.data, ensure_ascii=False, indent=2).encode())
            self.path.chmod(0o600)
            return True
        except (OSError, UnicodeError):
            return False

    def visit(self, path):
        self.recent[:] = [path] + [p for p in self.recent if p != path][:19]

    def mark(self, path, pos, duration):
        self.resume.pop(path, None)
        if pos > 4 and (duration <= 0 or pos < duration - 3):
            self.resume[path] = round(pos, 2)
        while len(self.resume) > 200:
            del self.resume[next(iter(self.resume))]


def seconds(text):
    return sum(float(part) * 60**n for n, part in enumerate(reversed(text.replace(",", ".").split(":"))))


class Captions:
    def __init__(self, path):
        self.path = Path(path)
        if self.path.stat().st_size > 16 * 1024**2:
            raise ValueError("Subtitle file exceeds 16 MB.")
        data = self.path.read_bytes()
        enc = "utf-16" if data[:2] in [b"\xff\xfe", b"\xfe\xff"] else "utf-8-sig"
        text = data.decode(enc, errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        rows = []
        if ext(path) in ("ssa", "ass"):
            for line in text.splitlines():
                if line.lower().startswith("dialogue:"):
                    cols = line.split(",", 9)
                    if len(cols) == 10:
                        rows.append(
                            (
                                seconds(cols[1]),
                                seconds(cols[2]),
                                re.sub(r"\{[^}]*\}", "", cols[9])
                                .replace(r"\N", "\n")
                                .replace(r"\n", "\n"),
                            )
                        )
        else:
            for block in re.split(r"\n[ \t]*\n", text):
                m = re.search(r"([\d:]+[.,]\d+)\s*-->\s*([\d:]+[.,]\d+)[^\n]*\n", block)
                if m:
                    rows.append(
                        (
                            seconds(m[1]),
                            seconds(m[2]),
                            html.unescape(re.sub("<[^>]+>", "", block[m.end() :].strip())),
                        )
                    )
        if not rows:
            raise ValueError("No timed subtitles found. Use an SRT, WebVTT, ASS or SSA text file.")
        self.rows = sorted(rows)
        self.starts = [r[0] for r in self.rows]

    def at(self, time):
        i = bisect.bisect_right(self.starts, time)
        return "\n".join(t for _, end, t in self.rows[max(i - 5, 0) : i] if time < end)[:1500]
