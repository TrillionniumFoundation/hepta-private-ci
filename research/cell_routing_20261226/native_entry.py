"""Pinned native word training interface. No host-side learning in this module."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

IMAGE = "556ee93774c6b9e671c17fa3da435f0ced341840ccfa126e8d5d4ff91b0978db"


class WordMachine:
    image = IMAGE

    def __init__(self, path):
        path = Path(path).resolve(strict=True)
        if sha256(path.read_bytes()).hexdigest() != self.image:
            raise ValueError("kernel differs from the tested image")
        self.library = ct.CDLL(str(path))
        self.run = self.library.f0
        self.run.argtypes = [ct.c_void_p, ct.c_uint64] * 3
        self.run.restype = ct.c_uint64

    def invoke(self, data, output, scratch, expected=None):
        if max(output, scratch) > 1 << 17 or min(output, scratch) < 0:
            raise ValueError("capacity")
        first = ct.create_string_buffer(data + b"\x8d"*16)
        second = ct.create_string_buffer(b"\x6e"*(output + 16))
        third = ct.create_string_buffer(b"\xbe"*(scratch + 16))
        code = self.run(first, len(data), second, output, third, scratch)
        length = 0 if code else output if expected is None else expected
        if (code not in (0,1,2,3) or first.raw != data + b"\x8d"*16 + b"\0" or
                second.raw[length:] != b"\x6e"*(output+16-length) + b"\0" or
                third.raw[scratch:] != b"\xbe"*16 + b"\0"):
            raise ArithmeticError("buffer or return code")
        return (code, None) if code else (0, second.raw[:length])

    def __call__(self, frame):
        return self.invoke(frame.input(), *frame.capacities())
