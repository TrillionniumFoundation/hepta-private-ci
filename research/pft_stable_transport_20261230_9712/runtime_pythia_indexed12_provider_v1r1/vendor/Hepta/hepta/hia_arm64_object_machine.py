"""Independent A64 decoder and symbolic integer/stack model.

Only explicit 64-bit instruction forms below are modeled. The instruction
class determines whether field 31 denotes SP or XZR. This is trusted Python
semantics for a closed object profile, not a theorem for the complete Arm ISA.
"""
from __future__ import annotations

from dataclasses import dataclass
import struct

from .hia_arm64_object_format import MAX_TEXT_BYTES, require


@dataclass(frozen=True)
class Instruction:
    offset: int
    word: int
    operation: str
    arguments: tuple


def decode_arm64_scalar(text):
    require(type(text) is bytes and 0 < len(text) <= MAX_TEXT_BYTES and len(text) % 4 == 0,
            "complete bounded four-byte A64 instructions are required")
    decoded = []
    for offset in range(0, len(text), 4):
        word, = struct.unpack_from("<I", text, offset)
        rd, rn, rm = word & 31, (word >> 5) & 31, (word >> 16) & 31
        if word & 0xffc00000 in (0xa9800000, 0xa8c00000):
            rt2, immediate = (word >> 10) & 31, (word >> 15) & 127
            immediate = (immediate - 128 if immediate & 64 else immediate) * 8
            require(rd != rt2 and (rn == 31 or rn not in (rd, rt2)),
                    "pair transfer has an unmodeled overlapping writeback or destination")
            operation = "stp_pre" if word & 0xffc00000 == 0xa9800000 else "ldp_post"
            arguments = (rd, rt2, rn, immediate)
        elif word & 0xffc00000 in (0x91000000, 0xd1000000):
            operation = "add_imm" if word & 0xffc00000 == 0x91000000 else "sub_imm"
            arguments = (rd, rn, (word >> 10) & 4095)
        elif word & 0xffe0ffe0 == 0xaa0003e0:
            operation, arguments = "mov", (rd, rm)
        elif word & 0xff800000 in (0xd2800000, 0xf2800000):
            operation = "movz" if word & 0xff800000 == 0xd2800000 else "movk"
            arguments = (rd, (word >> 5) & 65535, ((word >> 21) & 3) * 16)
        elif word & 0xffc00000 == 0xd3400000:
            immr, imms = (word >> 16) & 63, (word >> 10) & 63
            if imms == 63:
                operation, arguments = "lsr", (rd, rn, immr)
            elif imms + 1 == immr:
                operation, arguments = "lsl", (rd, rn, 64 - immr)
            else:
                require(False, "UBFM is outside the explicitly modeled LSL/LSR aliases")
        elif word & 0xffe0fc00 in (0xab000000, 0xeb000000):
            operation = "adds" if word & 0xffe0fc00 == 0xab000000 else "subs"
            arguments = (rd, rn, rm)
        elif word & 0xffe0fc00 == 0x9b007c00:
            operation, arguments = "mul", (rd, rn, rm)
        elif word & 0xffc00000 in (0xf9400000, 0xf9000000):
            operation = "ldr" if word & 0xffc00000 == 0xf9400000 else "str"
            arguments = (rd, rn, ((word >> 10) & 4095) * 8)
        elif word & 0xfffffc1f == 0xd65f0000:
            operation, arguments = "ret", (rn,)
        else:
            require(False, "unmodeled A64 instruction at byte offset " + str(offset))
        decoded.append(Instruction(offset, word, operation, arguments))
    return tuple(decoded)


@dataclass(frozen=True)
class _Address:
    offset: int


def _stack_fault_normalization(accesses, z, context, initial_sp, check_deadline):
    """Retain a fresh universal check of the stack-word normalization.

    Every decoded access is an eight-byte word at SP-d, where d is an aligned
    constant in [8, 576]. Over *all* 64-bit SP values, the original lower/upper
    bound, wrap and alignment faults equal SP < 576 or SP % 8 != 0. The returned
    counterexample formula checks that identity for an arbitrary d; it must be
    UNSAT in the same memory obligation as the normalized actual-access fault.
    No caller alignment or nonwrapping assumption is used in the identity.
    """
    require(bool(accesses), "stack normalization requires actual decoded accesses")
    for access in accesses:
        check_deadline()
        offset = access["offset"]
        require(type(offset) is int and -576 <= offset <= -8 and offset % 8 == 0
                and type(access["bytes"]) is int and access["bytes"] == 8,
                "decoded stack access is outside the word-normalization domain")
    bv = lambda value: z.BitVecVal(value, 64, ctx=context)
    normalized = z.Or(z.ULT(initial_sp, bv(576)), initial_sp & bv(7) != bv(0))
    distance = z.BitVec("stack_word_distance", 64, ctx=context)
    domain = z.And(z.UGE(distance, bv(8)), z.ULE(distance, bv(576)),
                   distance & bv(7) == bv(0))
    address = initial_sp - distance
    end = address + bv(8)
    original = z.Or(z.ULT(address, initial_sp - bv(576)), z.UGT(end, initial_sp),
                    z.ULT(end, address), address & bv(7) != bv(0))
    return normalized, z.And(domain, original != normalized), distance


def execute_arm64_scalar(text, z, context, initial, initial_sp, check_deadline):
    """Consume decoded supplied words; no producer layout is reconstructed."""
    code = decode_arm64_scalar(text)
    require(len(code) >= 5 and
            (code[0].operation, code[0].arguments) == ("stp_pre", (29, 30, 31, -16)) and
            (code[1].operation, code[1].arguments) == ("add_imm", (29, 31, 0)) and
            (code[-3].operation, code[-3].arguments) == ("add_imm", (31, 29, 0)) and
            (code[-2].operation, code[-2].arguments) == ("ldp_post", (29, 30, 31, 16)) and
            (code[-1].operation, code[-1].arguments) == ("ret", (30,)),
            "one exact frame-record entry and restored-LR exit must partition the text")
    start, frame = 2, 0
    if len(code) > 5 and (code[2].operation, code[2].arguments[:2]) == ("sub_imm", (31, 31)):
        frame = code[2].arguments[2]
        require(0 < frame <= 560 and frame % 16 == 0, "local frame must be 16-byte aligned and at most 560 bytes")
        start = 3
    require(type(initial) is tuple and len(initial) == 31, "all initial GPR values are required")
    registers = list(initial)
    stack = {-16: registers[29], -8: registers[30]}
    accesses = [{"offset": -16, "bytes": 8, "kind": "frame_save"},
                {"offset": -8, "bytes": 8, "kind": "frame_save"}]
    registers[29] = _Address(-16)
    sp = -16 - frame
    executed_offsets = [row.offset for row in code[:start]]

    def bv(value):
        return z.BitVecVal(value & ((1 << 64) - 1), 64, ctx=context)

    def general(index, *, zero=False, address=False):
        if index == 31:
            require(zero or address, "register 31 has no admitted role in this instruction")
            return bv(0) if zero else _Address(sp)
        require(0 <= index < 18 or address and index == 29,
                "body register is outside caller-saved integers and frame addressing")
        return registers[index]

    def data(index):
        value = general(index, zero=True)
        require(not isinstance(value, _Address), "data arithmetic on an abstract stack address is unsupported")
        return value

    def write(index, value):
        require(0 <= index < 18, "body may not write XZR/SP, x18 or saved GPRs")
        registers[index] = value if isinstance(value, _Address) else z.simplify(value)

    def local_offset(base, immediate):
        pointer = general(base, address=True)
        require(isinstance(pointer, _Address), "memory base is not an exact owned stack address")
        offset = pointer.offset + immediate
        require(offset % 8 == 0 and sp <= offset and offset + 8 <= -16,
                "body memory must be aligned inside the live local frame, excluding saved FP/LR")
        return offset

    for instruction in code[start:-3]:
        check_deadline()
        executed_offsets.append(instruction.offset)
        operation, args = instruction.operation, instruction.arguments
        if operation == "mov":
            destination, source = args
            write(destination, general(source, zero=True))
        elif operation in ("movz", "movk"):
            destination, immediate, shift = args
            value = bv(immediate << shift)
            if operation == "movk":
                value = (data(destination) & bv(~(65535 << shift))) | value
            write(destination, value)
        elif operation in ("add_imm", "sub_imm"):
            destination, source, immediate = args
            value = general(source, address=True)
            delta = immediate if operation == "add_imm" else -immediate
            write(destination, _Address(value.offset + delta) if isinstance(value, _Address)
                  else value + bv(delta))
        elif operation in ("adds", "subs", "mul"):
            destination, left, right = args
            left, right = data(left), data(right)
            write(destination, left + right if operation == "adds" else
                  left - right if operation == "subs" else left * right)
        elif operation in ("lsl", "lsr"):
            destination, source, shift = args
            write(destination, data(source) << shift if operation == "lsl" else z.LShR(data(source), shift))
        elif operation in ("ldr", "str"):
            register, base, immediate = args
            offset = local_offset(base, immediate)
            if operation == "str":
                stack[offset] = data(register)
            else:
                require(offset in stack, "local stack load precedes initialization")
                write(register, stack[offset])
            accesses.append({"offset": offset, "bytes": 8, "kind": operation,
                             "instruction_offset": instruction.offset})
        else:
            require(False, "body contains an additional frame operation or control transfer")
    # These are actual decoded exit operations, admitted above. The body cannot
    # write the frame record or FP; no producer-derived slot map is consulted.
    require(registers[29] == _Address(-16), "frame pointer changed before restoration")
    sp = registers[29].offset
    registers[29], registers[30] = stack[sp], stack[sp + 8]
    accesses.extend([{"offset": sp, "bytes": 8, "kind": "frame_restore"},
                     {"offset": sp + 8, "bytes": 8, "kind": "frame_restore"}])
    sp += 16
    executed_offsets.extend(row.offset for row in code[-3:])
    require(not isinstance(registers[0], _Address), "returning an abstract stack pointer is outside scalar validation")
    alignment_offsets = [0, -16, -16 - frame, -16, 0]
    preserved = [registers[i] != initial[i] for i in range(18, 31)]
    alignment = [(initial_sp + bv(offset)) & bv(15) != bv(0) for offset in alignment_offsets]
    abi_fault = z.Or(*preserved, *alignment, z.BoolVal(sp != 0, ctx=context))
    memory_faults = []
    for access in accesses:
        address = initial_sp + bv(access["offset"])
        end = address + bv(access["bytes"])
        memory_faults.extend((z.ULT(address, initial_sp - bv(576)), z.UGT(end, initial_sp),
                              z.ULT(end, address), address & bv(7) != bv(0)))
    normalized_memory_fault, normalization_counterexample, distance = _stack_fault_normalization(
        accesses, z, context, initial_sp, check_deadline)
    return {"result": registers[0], "abi_fault": abi_fault,
            "memory_fault": z.Or(*memory_faults),
            "normalized_memory_fault": normalized_memory_fault,
            "memory_fault_normalization_counterexample": normalization_counterexample,
            "stack_word_distance": distance,
            "termination_fault": z.Or(registers[code[-1].arguments[0]] != initial[30],
                z.BoolVal(executed_offsets != list(range(0, len(text), 4)), ctx=context)),
            "decoded": code, "frame_bytes": frame, "stack_bytes": frame + 16,
            "memory_accesses": accesses, "instructions_executed": len(executed_offsets),
            "stack_alignment_offsets": alignment_offsets, "initial_sp": initial_sp}
