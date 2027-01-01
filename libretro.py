"""Minimal libretro frontend (software-rendered cores) using ctypes."""
import ctypes as C, sys, threading
from pathlib import Path
import numpy as np
from panda3d.core import Texture

ROOT = Path(__file__).resolve().parent
EXT = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
SAMPLE = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
STATE = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)

class SystemInfo(C.Structure):
    _fields_ = [("name", C.c_char_p), ("version", C.c_char_p), ("exts", C.c_char_p),
                ("need_fullpath", C.c_bool), ("block_extract", C.c_bool)]
class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]
class AVInfo(C.Structure):
    _fields_ = [("bw", C.c_uint), ("bh", C.c_uint), ("mw", C.c_uint), ("mh", C.c_uint),
                ("aspect", C.c_float), ("fps", C.c_double), ("rate", C.c_double)]

def find_cores():
    """Map ROM extension -> core file, from the cores folder."""
    found = {}
    for path in sorted((ROOT / "cores").glob("*" + EXT)):
        try:
            info = SystemInfo()
            C.CDLL(str(path)).retro_get_system_info(C.byref(info))
            for e in info.exts.decode().lower().split("|"):
                found.setdefault("." + e, path)
        except (OSError, AttributeError) as err:
            print("Skipping core", path.name, err)
    return found

class Game:
    def __init__(self, core_path, rom, pad_state):
        self.pad_state, self.format, self.volume = pad_state, 0, 0.0
        self.tex, self.audio, self.lock = Texture("game"), bytearray(), threading.Lock()
        self.stream, self.loaded, self.debt = None, False, 0.0
        (ROOT / "saves").mkdir(exist_ok=True)
        (ROOT / "system").mkdir(exist_ok=True)
        self.dirs = {9: C.c_char_p(str(ROOT / "system").encode()),
                     31: C.c_char_p(str(ROOT / "saves").encode())}
        self.srm = ROOT / "saves" / (rom.stem + ".srm")
        core = self.core = C.CDLL(str(core_path))
        core.retro_get_memory_data.restype = C.c_void_p
        core.retro_get_memory_size.restype = C.c_size_t
        core.retro_load_game.restype = C.c_bool
        self.callbacks = [ENV(self.env), VIDEO(self.video), SAMPLE(self.sample),
                          BATCH(self.batch), POLL(lambda: None), STATE(self.state)]
        for name, cb in zip(("environment", "video_refresh", "audio_sample",
                             "audio_sample_batch", "input_poll", "input_state"), self.callbacks):
            getattr(core, "retro_set_" + name)(cb)
        core.retro_init()
        info = SystemInfo()
        core.retro_get_system_info(C.byref(info))
        self.data = rom.read_bytes()
        self.buffer = C.create_string_buffer(self.data, len(self.data))
        game = GameInfo(str(rom).encode(),
                        None if info.need_fullpath else C.cast(self.buffer, C.c_void_p),
                        0 if info.need_fullpath else len(self.data), None)
        if not core.retro_load_game(C.byref(game)):
            core.retro_deinit()
            raise OSError("core rejected this ROM")
        self.loaded = True
        av = AVInfo()
        core.retro_get_system_av_info(C.byref(av))
        self.fps, self.rate = av.fps or 60.0, int(av.rate or 44100)
        self.sram(load=True)
        try:
            import sounddevice
            self.stream = sounddevice.RawOutputStream(samplerate=self.rate, channels=2,
                                                      dtype="int16", callback=self.play)
            self.stream.start()
        except Exception as err:
            print("No game audio:", err)

    def env(self, cmd, data):
        if cmd == 10:       # pixel format
            self.format = C.cast(data, C.POINTER(C.c_int))[0]
        elif cmd == 3:      # can dupe frames
            C.cast(data, C.POINTER(C.c_bool))[0] = True
        elif cmd in self.dirs:
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.dirs[cmd]
        else:
            return False
        return True

    def video(self, data, w, h, pitch):
        if not data:
            return
        raw = np.frombuffer(C.string_at(data, pitch * h), np.uint8).reshape(h, pitch)
        if self.format == 1:                        # XRGB8888
            bgra = raw[:, :w * 4].reshape(h, w, 4)
        else:                                       # RGB565 or 0RGB1555
            p = raw[:, :w * 2].copy().view(np.uint16)
            six = self.format == 2
            r = (p >> (11 if six else 10)) & 31
            g = (p >> 5) & (63 if six else 31)
            b = p & 31
            bgra = np.dstack((b << 3, g << (2 if six else 3), r << 3, b)).astype(np.uint8)
        if (w, h) != (self.tex.getXSize(), self.tex.getYSize()):
            self.tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgba8)
        self.tex.setRamImage(bgra[::-1].tobytes())

    def queue(self, chunk):
        with self.lock:
            self.audio += chunk
            limit = self.rate // 8 * 4              # cap latency at 1/8 s
            if len(self.audio) > limit:
                del self.audio[:len(self.audio) - limit]

    def sample(self, left, right):
        self.queue(np.array((left, right), np.int16).tobytes())

    def batch(self, data, frames):
        self.queue(C.string_at(data, frames * 4))
        return frames

    def play(self, out, frames, time_info, status):
        need = frames * 4
        with self.lock:
            chunk = bytes(self.audio[:need])
            del self.audio[:need]
        chunk = (np.frombuffer(chunk, np.int16) * self.volume).astype(np.int16).tobytes()
        out[:] = chunk.ljust(need, b"\0")

    def state(self, port, device, index, button):
        return int(port == 0 and device == 1 and self.pad_state(button))

    def run(self, dt):
        self.debt = min(self.debt + dt * self.fps, 3)
        while self.debt >= 1:
            self.core.retro_run()
            self.debt -= 1

    def sram(self, load):
        size = self.core.retro_get_memory_size(0)
        address = self.core.retro_get_memory_data(0)
        if not size or not address:
            return
        if load and self.srm.is_file():
            saved = self.srm.read_bytes()[:size]
            C.memmove(address, saved, len(saved))
        elif not load:
            self.srm.write_bytes(C.string_at(address, size))

    def close(self):
        if self.stream:
            self.stream.close()
        if self.loaded:
            self.loaded = False
            self.sram(load=False)
            self.core.retro_unload_game()
            self.core.retro_deinit()
