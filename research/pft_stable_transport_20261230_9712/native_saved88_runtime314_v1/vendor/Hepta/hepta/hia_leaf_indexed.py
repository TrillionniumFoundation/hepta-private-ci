"""Bounded x86-64 indexed addressing extension to the hosted leaf encoder."""
from .hia_leaf_facts import need


# Operand role, opcode and whether to use REX.W. Width is determined by
# the exact opcode. Only a bounded lane displacement may be encoded.
FORM = {
    "read8": (b"\x0f\xb6", True), "read16": (b"\x0f\xb7", True),
    "read64": (b"\x8b", True), "write8": (b"\x88", False), "write64": (b"\x89", True),
    "address": (b"\x8d", True), "add64": (b"\x83", True),
}


def indexed(code, kind, value, base, index, scale=1, lane=0):
    need(type(scale) is int and scale in (1, 2, 4, 8) and kind in FORM, "indexed form")
    need(type(lane) is int and 0 <= lane < 8 and (not lane or scale == 1), "lane offset")
    need(base != "rsp" and index != "rsp", "explicit base and index registers")
    opcode, wide = FORM[kind]
    b, x = code._reg(base), code._reg(index)
    if kind == "add64":
        need(type(value) is int and 1 <= value <= 127, "unsigned exact imm8")
        r = 0  # ADD r/m64, sign-extended imm8
    else:
        need(value not in ("rsp", "rbp"), "ordinary data register")
        r = code._reg(value)
    prefix = 0x40 | (8 if wide else 0) | ((r >> 3) << 2) | ((x >> 3) << 1) | (b >> 3)
    # A base whose low bits are 101 must use mod=01 and displacement zero.
    disp = lane or (b & 7) == 5
    modrm = (0x40 if disp else 0) | ((r & 7) << 3) | 4
    sib = ((scale.bit_length()-1) << 6) | ((x & 7) << 3) | (b & 7)
    data = bytes([prefix]) + opcode + bytes([modrm, sib]) + (bytes([lane]) if disp else b"")
    code.emit(data + (bytes([value]) if kind == "add64" else b""))


def address_table(code, label):
    # LEA r11, [rip + disp32] has the same rel32 fixup as a branch.
    code._branch(b"\x4c\x8d\x1d", label)
