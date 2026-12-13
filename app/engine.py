"""GStreamer playbin adapter with clocked frame delivery to Qt.

The streaming thread only queues a notification. Qt pulls the corresponding
sample, draws directly from its read-only buffer and releases it after use.
"""

import ctypes as C
import sys
import time
from pathlib import Path
from weakref import finalize

from PyQt5 import sip
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QImage

P, S, I, U = C.c_void_p, C.c_char_p, C.c_int, C.c_uint
L, T, D = C.c_int64, C.c_uint64, C.c_double
ref = C.byref
gst = C.CDLL("libgstreamer-1.0.so.0")
app = C.CDLL("libgstapp-1.0.so.0")
obj = C.CDLL("libgobject-2.0.so.0")
glib = C.CDLL("libglib-2.0.so.0")
video = C.CDLL("libgstvideo-1.0.so.0")


def fn(lib, name, result, *args):
    f = getattr(lib, name)
    f.argtypes, f.restype = args, result
    return f


# Public prefixes of GstMessage, GstVideoMeta and GError in GStreamer 1.x.
class MiniObject(C.Structure):
    _fields_ = [
        ("type", C.c_size_t),
        ("refs", I),
        ("lockstate", I),
        ("flags", U),
        ("copy", P),
        ("dispose", P),
        ("free", P),
        ("priv_uint", U),
        ("priv_pointer", P),
    ]


class Message(C.Structure):
    _fields_ = [("mini", MiniObject), ("kind", U)]


class VideoMeta(C.Structure):
    _fields_ = [
        ("flags", U),
        ("info", P),
        ("buffer", P),
        ("vflags", U),
        ("format", I),
        ("id", I),
        ("width", U),
        ("height", U),
        ("planes", U),
        ("offset", C.c_size_t * 4),
        ("stride", I * 4),
    ]


class MapInfo(C.Structure):
    # GstMapInfo, including the four reserved ABI slots.
    _fields_ = [
        ("memory", P),
        ("flags", I),
        ("data", P),
        ("size", C.c_size_t),
        ("maxsize", C.c_size_t),
        ("user_data", P * 4),
        ("reserved", P * 4),
    ]


class Error(C.Structure):
    _fields_ = [("domain", U), ("code", I), ("message", S)]


fn(gst, "gst_init", None, P, P)(None, None)
make = fn(gst, "gst_element_factory_make", P, S, S)
set_state = fn(gst, "gst_element_set_state", I, P, I)
state_of = fn(gst, "gst_element_get_state", I, P, P, P, T)
get_bus = fn(gst, "gst_element_get_bus", P, P)
pop = fn(gst, "gst_bus_timed_pop_filtered", P, P, T, U)
parse_error = fn(gst, "gst_message_parse_error", None, P, P, P)
parse_warning = fn(gst, "gst_message_parse_warning", None, P, P, P)
free_error = fn(glib, "g_error_free", None, P)
free = fn(glib, "g_free", None, P)
release = fn(gst, "gst_object_unref", None, P)
unref = fn(gst, "gst_mini_object_unref", None, P)
caps_from = fn(gst, "gst_caps_from_string", P, S)
get_caps = fn(gst, "gst_sample_get_caps", P, P)
get_struct = fn(gst, "gst_caps_get_structure", P, P, U)
read_int = fn(gst, "gst_structure_get_int", I, P, S, P)
read_frac = fn(gst, "gst_structure_get_fraction", I, P, S, P, P)
get_buf = fn(gst, "gst_sample_get_buffer", P, P)
get_meta = fn(video, "gst_buffer_get_video_meta", C.POINTER(VideoMeta), P)
map_buffer = fn(gst, "gst_buffer_map", I, P, P, I)
unmap_buffer = fn(gst, "gst_buffer_unmap", None, P, P)
SinkCallback = C.CFUNCTYPE(I, P, P)
connect_signal = fn(obj, "g_signal_connect_data", C.c_ulong, P, S, SinkCallback, P, P, I)
pull = fn(app, "gst_app_sink_try_pull_sample", P, P, T)
preroll = fn(app, "gst_app_sink_try_pull_preroll", P, P, T)
query_pos = fn(gst, "gst_element_query_position", I, P, I, P)
query_dur = fn(gst, "gst_element_query_duration", I, P, I, P)
seek = fn(gst, "gst_element_seek", I, P, D, I, I, I, L, I, L)
set_prop = fn(obj, "g_object_set", None, P, S)
get_prop = fn(obj, "g_object_get", None, P, S)
emit = fn(obj, "g_signal_emit_by_name", None, P, S)
get_tag = fn(gst, "gst_tag_list_get_string", I, P, S, P)
NULL, PAUSED, PLAYING, TIME = 1, 3, 4, 3
SECOND = 1_000_000_000
EOS, ERROR, WARNING, ASYNC_DONE = 1, 2, 4, 1 << 21
TEXT = 1 << 2


def put(element, key, value):
    set_prop(element, key.encode(), value, None)


def read(element, key, kind=I):
    v = kind()
    get_prop(element, key.encode(), ref(v), None)
    return v.value


def element(name):
    p = make(name.encode(), None)
    if not p:
        raise RuntimeError("Missing GStreamer element “%s”. Reinstall the player dependencies." % name)
    return p


def release_frame(sample, buf, mapping):
    unmap_buffer(buf, ref(mapping))
    unref(sample)


class Player(QObject):
    frame_available = pyqtSignal(bool, float)

    def __init__(self, silent=False):
        super().__init__()
        self.pipe = element("playbin")
        self.bus = get_bus(self.pipe)
        self.sink = element("appsink")
        fmt = "BGRx" if sys.byteorder == "little" else "xRGB"
        # Leave resolution, pixel aspect and timestamps to the source.
        caps = caps_from(f"video/x-raw,format={fmt}".encode())
        put(self.sink, "caps", P(caps))
        unref(caps)
        put(self.sink, "max-buffers", U(3))
        put(self.sink, "drop", 0)
        put(self.sink, "sync", 1)
        put(self.sink, "enable-last-sample", 0)
        put(self.sink, "wait-on-eos", 1)
        put(self.sink, "emit-signals", 1)
        # Keep the native callback alive until the sink has stopped.
        self._announce = SinkCallback(self._on_sample)
        connect_signal(self.sink, b"new-sample", self._announce, None, None, 0)
        connect_signal(self.sink, b"new-preroll", self._announce, P(1), None, 0)
        put(self.pipe, "video-sink", P(self.sink))
        if silent:  # Test mode only. Keep clock synchronisation without a sound card.
            audio = element("fakesink")
            put(audio, "sync", 1)
            put(self.pipe, "audio-sink", P(audio))
        tempo = make(b"scaletempo", None)
        if tempo:
            put(self.pipe, "audio-filter", P(tempo))
        self.balance = element("videobalance")
        put(self.pipe, "video-filter", P(self.balance))
        self.rate = 1.0
        self.active = self.ready = self.playing = False
        self.width = self.height = self.fps = 0
        self.pixel_aspect = 1.0
        self.start = 0

    def _on_sample(self, sink, is_preroll):
        self.frame_available.emit(bool(is_preroll), time.monotonic())
        return 0  # GST_FLOW_OK

    def open(self, path, start=0, playing=True):
        self.stop()
        self.active, self.start, self.playing = True, start, playing
        self.width = self.height = self.fps = 0
        self.pixel_aspect = 1.0
        put(self.pipe, "uri", S(Path(path).absolute().as_uri().encode()))
        self.subtitles(None)
        if not set_state(self.pipe, PAUSED):
            events = self.events()
            raise RuntimeError(next((s for t, s in events if t == "error"), "Cannot open this file."))

    def play(self, enabled):
        self.playing = bool(enabled)
        if self.ready:
            set_state(self.pipe, PLAYING if self.playing else PAUSED)

    def stop(self):
        self.ready = self.active = self.playing = False
        set_state(self.pipe, NULL)
        while True:
            m = pop(self.bus, 0, 0xFFFFFFFF)
            if not m:
                break
            unref(m)

    def close(self):
        if self.pipe:
            self.stop()
            release(self.bus)
            release(self.pipe)
            self.pipe = None
            self._announce = None

    def events(self):
        result = []
        while True:
            msg = pop(self.bus, 0, EOS | ERROR | WARNING | ASYNC_DONE)
            if not msg:
                break
            kind = Message.from_address(msg).kind
            if kind in (ERROR, WARNING):
                e = C.POINTER(Error)()
                (parse_error if kind == ERROR else parse_warning)(msg, ref(e), None)
                text = e.contents.message.decode(errors="replace") if e else "Playback error"
                if e:
                    free_error(e)
                result.append(("error" if kind == ERROR else "warning", text))
            elif kind == EOS:
                result.append(("end", ""))
            unref(msg)
        if self.active and not self.ready and not any(t == "error" for t, _ in result):
            state = I()
            status = state_of(self.pipe, ref(state), None, 0)
            if state.value == PAUSED and status == 1:
                self.ready = True
                if self.rate != 1 or self.start:
                    if not self.jump(self.start):
                        self.rate = 1.0
                        result.append(("warning", "This video does not support seeking."))
                self.play(self.playing)
                result.append(("ready", ""))
        return result

    def clock(self, query=query_pos):
        v = L()
        if self.active and query(self.pipe, TIME, ref(v)) and v.value >= 0:
            return v.value / SECOND
        return -1

    def duration(self):
        return self.clock(query_dur)

    def jump(self, sec, rate=None):
        new_rate = rate if rate is not None else self.rate
        if not self.ready:
            self.start = max(0.0, sec)
        elif not seek(self.pipe, new_rate, TIME, 1 | 2, 1, int(max(sec, 0) * SECOND), 0, -1):
            return False
        self.rate = new_rate
        return True

    def volume(self, level, muted):
        put(self.pipe, "volume", D(level / 100))
        put(self.pipe, "mute", int(muted))

    def color(self, key, value):
        put(self.balance, key, D(value))

    def delay(self, milliseconds):
        put(self.pipe, "av-offset", L(round(milliseconds * 1e6)))

    def subtitles(self, index, delay=0):
        flags = read(self.pipe, "flags", U)
        put(self.pipe, "flags", U(flags & ~TEXT if index is None else flags | TEXT))
        if index is not None:
            put(self.pipe, "current-text", I(index))
        put(self.pipe, "text-offset", L(round(delay * 1e6)))

    def audio(self, index):
        put(self.pipe, "current-audio", I(index))

    def tracks(self, kind):
        tracks = []
        for i in range(read(self.pipe, "n-" + kind)):
            tags = P()
            emit(self.pipe, ("get-" + kind + "-tags").encode(), I(i), ref(tags))
            parts = []
            if tags:
                for field in ("language-code", "title", kind + "-codec"):
                    v = P()
                    if get_tag(tags, field.encode(), ref(v)):
                        s = C.string_at(v).decode(errors="replace").strip()
                        if s and s not in parts:
                            parts.append(s)
                        free(v)
                unref(tags)
            tracks.append(str(i + 1) + ("  ·  " + "  ·  ".join(parts) if parts else ""))
        return tracks, read(self.pipe, "current-" + kind)

    def frame(self, is_preroll=False):
        # A playing pipeline sends the preroll frame again at its presentation time.
        if not self.active or (is_preroll and self.playing):
            return
        sample = (preroll if is_preroll else pull)(self.sink, 0)
        if not sample:
            return
        buf = get_buf(sample)
        mapping = MapInfo()
        mapped = False
        try:
            s = get_struct(get_caps(sample), 0)
            w, h, n, d = I(), I(), I(), I()
            read_int(s, b"width", ref(w))
            read_int(s, b"height", ref(h))
            read_frac(s, b"framerate", ref(n), ref(d))
            self.width, self.height = w.value, h.value
            self.fps = n.value / d.value if d.value else 0
            pn, pd = I(), I()
            read_frac(s, b"pixel-aspect-ratio", ref(pn), ref(pd))
            self.pixel_aspect = pn.value / pd.value if pn.value > 0 and pd.value > 0 else 1.0
            row, offset = self.width * 4, 0
            meta = get_meta(buf)
            if meta:
                row, offset = meta.contents.stride[0], meta.contents.offset[0]
            size = row * self.height
            if row < self.width * 4 or size <= 0 or size > 512 * 1024**2:
                return
            mapped = map_buffer(buf, ref(mapping), 1)  # GST_MAP_READ
            if not mapped or not mapping.data or offset + size > mapping.size:
                return
            pixels = sip.voidptr(mapping.data + offset, size, False)
            image = QImage(pixels, self.width, self.height, row, QImage.Format_RGB32)
            if image.isNull():
                return
            # Keep the decoder's sample alive for exactly as long as this QImage.
            # Any consumer needing an independent image must use image.copy().
            finalize(image, release_frame, sample, buf, mapping)
            sample = None
            return image
        finally:
            if sample:
                if mapped:
                    unmap_buffer(buf, ref(mapping))
                unref(sample)
