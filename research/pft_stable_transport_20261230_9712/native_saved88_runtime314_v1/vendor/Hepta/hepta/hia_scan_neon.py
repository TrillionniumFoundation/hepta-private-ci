"""Direct NEON producer for the closed v9 read-only scan profile.

The batch loop consumes exactly min(remaining // 128, 255) full blocks.
Variable extents use a register comparison. All conditional edges start
after that comparison and keep the same displacement for either form.
"""
from struct import pack

from .hia_scan_shape import need


class Code:
    """Branch references use signed distances measured in instruction words."""

    def __init__(self):
        self.words = []
        self.labels = {}
        self.edges = []

    def label(self, name):
        need(name not in self.labels, "duplicate label")
        self.labels[name] = len(self.words)

    def emit(self, word):
        self.words.append(word)

    def jump(self, target, cond):
        fields = {"eq": 0, "ne": 1, "hs": 2, "lo": 3, "hi": 8}
        opcode = {"zero_x0": 0xb4000000, "zero_x1": 0xb4000001}
        self.edges.append((len(self.words), target))
        self.emit(opcode[cond] if cond in opcode else 0x54000000 | fields[cond])

    def finish(self):
        for at, target in self.edges:
            delta = self.labels[target] - at
            need(-(1 << 18) <= delta < (1 << 18), "branch out of reach")
            self.words[at] |= (delta & 0x7ffff) << 5
        return b"".join(pack("<I", w) for w in self.words)


def _neon(c, literal):
    # Each vector byte accumulates either zero or one per complete 128-byte
    # iteration. Flush after at most 255 iterations, before byte overflow.
    eq = literal is not None
    byte = literal if eq else 191
    c.emit(0x4f00e418 | (byte >> 5) << 16 | (byte & 31) << 5)  # movi v24.16b
    c.emit(0xf102003f)                               # cmp x1, 128
    c.jump("tail", "lo")
    c.label("outer")
    c.emit(0xd2801fe4)                               # mov x4, 255
    c.emit(0xd347fc23)                               # lsr x3, x1, 7
    c.emit(0xeb04007f)                               # cmp x3, x4
    c.emit(0x9a843064)                               # csel x4, x3, x4, lo
    c.emit(0xcb041c21)                               # sub x1, x1, x4, lsl 7
    for j in range(8):
        c.emit(0x4f00e410 + j)                       # movi v16+j.16b, 0
    c.label("batch")
    for j in range(4):
        c.emit(0xad400400 + j*0x10802)              # ldp q(2j), q(2j+1), [x0, j*32]
    c.emit(0xf1000484)                               # subs x4, x4, 1
    for j in range(8):
        c.emit((0x6e388c00 if eq else 0x4e383400) | j << 5 | j)
    c.emit(0x91020000)                               # add x0, x0, 128
    for j in range(8):
        c.emit(0x6e208400 | j << 16 | (16 + j) << 5 | (16 + j))
    c.jump("batch", "ne")
    # Widen before adding any byte accumulators to each other.
    c.emit(0x6e202a00)                               # uaddlp v0.8h, v16.16b
    for j in range(1, 8):
        c.emit(0x6e206a00 | j << 5)                  # uadalp v0.8h, v16+j.16b
    c.emit(0x4e71b800)                               # addv h0, v0.8h
    c.emit(0x0e023c03)                               # umov w3, v0.h[0]
    c.emit(0x0b030042)                               # add w2, w2, w3
    c.emit(0xf102003f)
    c.jump("outer", "hs")


def encode(scan):
    c = Code()
    byte = scan.equal_byte
    c.emit(0xd503245f)                               # bti c
    c.emit(0xd2800002)                               # mov x2, 0
    if scan.extent == 1 << 20:
        c.emit(0xf144003f)                           # cmp x1, 1 MiB
    else:
        c.emit(0xd2800003 | (scan.extent & 65535) << 5)
        c.emit(0xf2a00003 | (scan.extent >> 16) << 5)
        c.emit(0xeb03003f)                           # cmp x1, x3
    c.jump("extent", "hi")
    c.jump("return", "zero_x1")
    c.jump("null", "zero_x0")
    c.emit(0xab01001f)                               # cmn x0, x1
    c.jump("overflow", "hs")
    _neon(c, byte)
    c.label("tail")
    c.jump("return", "zero_x1")
    if byte is None:
        c.emit(0x52801805)                           # mov w5, 192
    c.label("body")
    c.emit(0x39400004)                               # ldrb w4, [x0]
    if byte is None:
        c.emit(0x0a050084)                           # and w4, w4, w5
    c.emit(0x7100009f | (128 if byte is None else byte) << 10)
    c.emit(0x1a820442 if byte is None else 0x1a821442)
    c.emit(0x91000400)                               # add x0, x0, 1
    c.emit(0xf1000421)                               # subs x1, x1, 1
    c.jump("body", "ne")
    c.label("return")
    c.emit(0x2a0203e0)                               # mov w0, w2
    c.emit(0xd65f03c0)
    for status, label in enumerate(("extent", "null", "overflow"), 1):
        c.label(label)
        c.emit(0xd2c00000 | status << 5)
        c.emit(0xd65f03c0)
    return c.finish()
