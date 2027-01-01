"""Bounded A64 instruction encoding for the explicit direct Linux backend.

This module writes instructions and CALL26 relocations itself. It never invokes
an assembler, imports LLVM, executes generated code, or selects a host fallback.
The small method vocabulary is shared with the retained Core lowering, while
all registers, condition flags, stack frames and instruction bytes are A64.
"""
from __future__ import annotations

import struct

MAX_TEXT_BYTES = 16 * 1024 * 1024
_REGISTERS = {f"x{i}": i for i in range(14)} | {"x29": 29, "x30": 30}
_CONDITIONS = {"e": 0, "ne": 1, "b": 3, "ae": 2, "a": 8,
               "be": 9, "l": 11, "ge": 10, "g": 12, "le": 13,
               "o": 6, "no": 7}


class A64EncodingRejected(ValueError):
    """An instruction, register or fixup is outside this bounded profile."""


def _integer(value, lower, upper):
    if type(value) is not int or not lower <= value < upper:
        raise A64EncodingRejected("integer operand outside its exact range")
    return value


class A64Code:
    """AAPCS64 caller registers, private x14-x17 scratch, no x18 use.

    Core argument/result arrays use x0/x1 internally. Calls return their scalar
    C result through x0; the Core lowering's accumulator is x9. Registers x19
    through x28 are never touched, and each frame saves/restores x29 and x30.
    """

    def __init__(self):
        self.data = bytearray()
        self.labels = {}
        self.fixups = []
        self.relocations = []
        self.flags = None

    def _reg(self, register, *, stack=False):
        if stack and register == "sp":
            return 31
        if type(register) is not str or register not in _REGISTERS:
            raise A64EncodingRejected("unsupported or reserved A64 register")
        return _REGISTERS[register]

    def _word(self, instruction):
        _integer(instruction, 0, 1 << 32)
        if len(self.data) + 4 > MAX_TEXT_BYTES:
            raise A64EncodingRejected("A64 text exceeds the retained 16 MiB bound")
        self.data.extend(struct.pack("<I", instruction))

    def _constant(self, register, value):
        _integer(register, 0, 31)
        _integer(value, 0, 1 << 64)
        self._word(0xd2800000 | ((value & 0xffff) << 5) | register)
        for half in range(1, 4):
            part = (value >> (16 * half)) & 0xffff
            if part:
                self._word(0xf2800000 | (half << 21) | (part << 5) | register)

    def align(self, boundary):
        if type(boundary) is not int or boundary not in {4, 16, 32, 64}:
            raise A64EncodingRejected("unsupported A64 function alignment")
        while len(self.data) % boundary:
            self._word(0xd503201f)  # NOP

    def offset(self):
        return len(self.data)

    def label(self, name):
        if type(name) is not str or not name or name in self.labels:
            raise A64EncodingRejected("invalid or duplicate A64 label")
        self.labels[name] = len(self.data)

    def _condition(self, condition):
        if condition not in _CONDITIONS or self.flags is None:
            raise A64EncodingRejected("condition lacks a reviewed flag producer")
        if self.flags == "signed-multiply" and condition in {"o", "no"}:
            return 1 if condition == "o" else 0
        if self.flags == "add" and condition in {"b", "ae"}:
            return 2 if condition == "b" else 3
        return _CONDITIONS[condition]

    def jmp(self, target):
        self.fixups.append((len(self.data), target))
        self._word(0x14000000)

    def jcc(self, condition, target):
        # Invert-and-skip plus B26 retains the full text bound. A plain B.cond
        # has only a +/-1 MiB range and is insufficient for this compiler.
        cond = self._condition(condition)
        self._word(0x54000000 | (2 << 5) | (cond ^ 1))
        self.jmp(target)

    def call(self, symbol):
        if type(symbol) is not str or not symbol:
            raise A64EncodingRejected("invalid A64 call symbol")
        self.relocations.append({"offset": len(self.data), "symbol": symbol,
                                 "type": 283, "addend": 0})
        self._word(0x94000000)
        self.mov_rr("x9", "x0")
        self.flags = None

    def mov_rr(self, destination, source):
        rd = self._reg(destination, stack=True)
        rn = self._reg(source, stack=True)
        if destination == "sp" or source == "sp":
            self._word(0x91000000 | (rn << 5) | rd)
        else:
            self._word(0xaa0003e0 | (rn << 16) | rd)

    def mov_imm(self, destination, value):
        self._constant(self._reg(destination), value)

    def _address(self, base, displacement):
        rn = self._reg(base, stack=True)
        _integer(displacement, -(1 << 31), 1 << 31)
        if displacement == 0:
            return rn
        amount = abs(displacement)
        if amount <= 4095:
            self._word((0xd1000000 if displacement < 0 else 0x91000000)
                       | (amount << 10) | (rn << 5) | 16)
        else:
            self._constant(16, amount)
            # Extended-register ADD/SUB permits SP as the source base.
            self._word((0xcb206000 if displacement < 0 else 0x8b206000)
                       | (16 << 16) | (rn << 5) | 16)
        return 16

    def load(self, destination, base, disp=0):
        rn = self._address(base, disp)
        self._word(0xf9400000 | (rn << 5) | self._reg(destination))

    def store(self, base, disp, source):
        rt = self._reg(source)
        rn = self._address(base, disp)
        self._word(0xf9000000 | (rn << 5) | rt)

    def lea(self, destination, base, disp=0):
        rd = self._reg(destination)
        rn = self._address(base, disp)
        self._word(0x91000000 | (rn << 5) | rd)

    def load_u8(self, destination, base, disp=0):
        rn = self._address(base, disp)
        self._word(0x39400000 | (rn << 5) | self._reg(destination))

    def store_u8(self, base, disp, source):
        rt = self._reg(source)
        rn = self._address(base, disp)
        self._word(0x39000000 | (rn << 5) | rt)

    def _binary(self, opcode, destination, source, flags):
        rd, rm = self._reg(destination), self._reg(source)
        self._word(opcode | (rm << 16) | (rd << 5) | rd)
        self.flags = flags

    def add(self, destination, source):
        self._binary(0xab000000, destination, source, "add")

    def sub(self, destination, source):
        self._binary(0xeb000000, destination, source, "subtract")

    def and_(self, destination, source):
        self._binary(0xea000000, destination, source, "logical")

    def or_(self, destination, source):
        self._binary(0xaa000000, destination, source, None)
        self.test(destination, destination)

    def xor(self, destination, source):
        self._binary(0xca000000, destination, source, None)
        self.test(destination, destination)

    def cmp(self, left, right):
        self._word(0xeb00001f | (self._reg(right) << 16) | (self._reg(left) << 5))
        self.flags = "subtract"

    def test(self, left, right):
        self._word(0xea00001f | (self._reg(right) << 16) | (self._reg(left) << 5))
        self.flags = "logical"

    def alu_imm(self, operation, destination, value):
        _integer(value, -(1 << 31), 1 << 31)
        if destination == "sp":
            if operation not in {"add", "sub"} or value < 0 or value > 4096 or value % 16:
                raise A64EncodingRejected("stack adjustment violates AAPCS64 alignment")
            shift = 1 if value == 4096 else 0
            immediate = 1 if shift else value
            self._word((0xd1000000 if operation == "sub" else 0x91000000)
                       | (shift << 22) | (immediate << 10) | (31 << 5) | 31)
            return
        rd = self._reg(destination)
        self._constant(16, value & ((1 << 64) - 1))
        opcodes = {"add": 0xab000000, "sub": 0xeb000000, "and": 0xea000000,
                   "or": 0xaa000000, "xor": 0xca000000}
        if operation not in opcodes:
            raise A64EncodingRejected("unsupported immediate operation")
        self._word(opcodes[operation] | (16 << 16) | (rd << 5) | rd)
        self.flags = {"add": "add", "sub": "subtract", "and": "logical"}.get(operation)
        if operation in {"or", "xor"}:
            self.test(destination, destination)

    def shift_imm(self, operation, destination, count):
        rd = self._reg(destination)
        _integer(count, 0, 64)
        if operation == "shl":
            opcode, immr, imms = 0xd3400000, (-count) % 64, 63 - count
        elif operation in {"shr", "sar"}:
            opcode, immr, imms = (0x93400000 if operation == "sar" else 0xd3400000), count, 63
        else:
            raise A64EncodingRejected("unsupported A64 shift")
        self._word(opcode | (immr << 16) | (imms << 10) | (rd << 5) | rd)
        self.flags = None

    def shift_cl(self, operation, destination):
        rd = self._reg(destination)
        opcodes = {"shl": 0x9ac02000, "shr": 0x9ac02400, "sar": 0x9ac02800}
        if operation not in opcodes:
            raise A64EncodingRejected("unsupported variable A64 shift")
        self._word(opcodes[operation] | (10 << 16) | (rd << 5) | rd)
        self.flags = None

    def imul_rr(self, destination, source):
        rd, rm = self._reg(destination), self._reg(source)
        self._word(0x9b407c00 | (rm << 16) | (rd << 5) | 14)  # SMULH
        self._word(0x9b007c00 | (rm << 16) | (rd << 5) | rd)  # MUL
        self._word(0x9340fc00 | (63 << 16) | (rd << 5) | 15)  # ASR #63
        self._word(0xeb00001f | (15 << 16) | (14 << 5))
        self.flags = "signed-multiply"

    def mul(self, source):
        rm = self._reg(source)
        if rm in {2, 9}:
            raise A64EncodingRejected("unsigned multiply source aliases implicit output")
        self._word(0x9bc07c00 | (rm << 16) | (9 << 5) | 2)
        self._word(0x9b007c00 | (rm << 16) | (9 << 5) | 9)
        self.flags = None

    def _divide(self, source, signed):
        rm = self._reg(source)
        if rm in {2, 9}:
            raise A64EncodingRejected("division source aliases implicit output")
        self._word((0x9ac00c00 if signed else 0x9ac00800) | (rm << 16) | (9 << 5) | 14)
        self._word(0x9b008000 | (rm << 16) | (9 << 10) | (14 << 5) | 2)  # MSUB remainder
        self._word(0xaa0003e0 | (14 << 16) | 9)
        self.flags = None

    def div(self, source):
        self._divide(source, False)

    def idiv(self, source):
        self._divide(source, True)

    def cqo(self):
        # SDIV uses the 64-bit numerator directly. The retained lowering has
        # already guarded division by zero and signed minimum / -1.
        pass

    def neg(self, destination):
        rd = self._reg(destination)
        self._word(0xeb0003e0 | (rd << 16) | rd)
        self.flags = "subtract"

    def bitnot(self, destination):
        rd = self._reg(destination)
        self._word(0xaa2003e0 | (rd << 16) | rd)

    def reverse64(self, destination):
        rd = self._reg(destination)
        self._word(0xdac00c00 | (rd << 5) | rd)

    def setcc(self, condition, destination):
        cond = self._condition(condition)
        self._word(0x9a9f07e0 | ((cond ^ 1) << 12) | self._reg(destination))

    def push(self, register):
        if register != "x29":
            raise A64EncodingRejected("only the paired FP/LR frame record is supported")
        self._word(0xa9bf7bfd)

    def leave(self):
        self.mov_rr("sp", "x29")
        self._word(0xa8c17bfd)

    def ret(self):
        self._word(0xd65f03c0)

    def ud2(self):
        self._word(0xd4200000)  # BRK #0 if an abort import unexpectedly returns.

    def finalize(self):
        data = bytearray(self.data)
        for offset, target in self.fixups:
            if target not in self.labels:
                raise A64EncodingRejected("undefined A64 branch label")
            delta = self.labels[target] - offset
            if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
                raise A64EncodingRejected("A64 branch displacement outside B26")
            struct.pack_into("<I", data, offset, 0x14000000 | ((delta >> 2) & 0x3ffffff))
        return bytes(data), [dict(row) for row in self.relocations]

