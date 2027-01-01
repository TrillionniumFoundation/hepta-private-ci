"""Hash-bound sealed ELF loader for the six-word HIA root controller."""
import ctypes
import fcntl
import hashlib
import os
import platform
import re
from pathlib import Path


class NativeRootControl:
    def __init__(self, path, expected_sha256):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("Linux x86-64 required")
        if type(expected_sha256) is not str or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None:
            raise ValueError("exact ELF digest required")
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("ELF identity mismatch")
        self.fd = os.memfd_create("hia-root-terminal-control", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        self.closed = False
        self.calls = 0
        try:
            view = memoryview(raw)
            while view:
                n = os.write(self.fd, view)
                if n <= 0:
                    raise OSError("short ELF write")
                view = view[n:]
            for name, value in {"F_ADD_SEALS": 1033, "F_GET_SEALS": 1034,
                                "F_SEAL_SEAL": 1, "F_SEAL_SHRINK": 2,
                                "F_SEAL_GROW": 4, "F_SEAL_WRITE": 8}.items():
                if hasattr(fcntl, name) and getattr(fcntl, name) != value:
                    raise RuntimeError("Linux seal UAPI mismatch")
            fcntl.fcntl(self.fd, 1033, 15)
            if fcntl.fcntl(self.fd, 1034) != 15:
                raise RuntimeError("incomplete ELF seals")
            self.library = ctypes.CDLL("/proc/self/fd/" + str(self.fd))
            self.function = self.library.wsp_root_terminal_control
            self.function.argtypes = [ctypes.c_uint64] * 6
            self.function.restype = ctypes.c_uint64
        except BaseException:
            self.close()
            raise

    def control_words(self, *words):
        if self.closed:
            raise RuntimeError("closed")
        if len(words) != 6 or any(type(w) is not int or not 0 <= w < 1 << 64 for w in words):
            raise ValueError("six exact u64 inputs required")
        self.calls += 1
        return int(self.function(*words))

    def close(self):
        if not self.closed:
            os.close(self.fd)
            self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
