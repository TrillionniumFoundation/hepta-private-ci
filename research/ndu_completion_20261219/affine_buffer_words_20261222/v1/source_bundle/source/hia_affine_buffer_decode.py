"""Decode the two retained buffer bodies; only their single backedge may cycle."""
import struct
from .hia_safe_core_x64 import Instruction, SafeCoreMachineRejected, require

from .hia_affine_buffer_binding import LIMITS, SUBJECTS

CONDITIONS = frozenset((2, 3, 4, 5, 6, 7))


def decode_buffer(data, name, stats=None):
    require(name in SUBJECTS and type(data) is bytes
            and len(data) == LIMITS["function_bytes"], "fixed buffer text extent")
    subject = SUBJECTS[name]
    result, pc = {}, 0
    if stats is not None:
        stats.update(started=True, complete=False, returned_instructions=0, consumed_bytes=0)
    while pc < len(data):
        begin, rex = pc, None

        def take(n):
            nonlocal pc
            require(n >= 0 and pc + n <= len(data), "truncated leaf instruction")
            raw = data[pc:pc+n]
            pc += n
            return raw

        opcode = take(1)[0]
        if 0x40 <= opcode <= 0x4f:
            rex = opcode
            require(rex == 0x48, "leaf only uses ordinary REX.W")
            opcode = take(1)[0]
        wide = rex == 0x48

        def modrm():
            raw = take(1)[0]
            mode, reg, rm = raw >> 6, (raw >> 3) & 7, raw & 7
            if mode == 3:
                return mode, reg, rm, None
            if mode == 0:
                if rex is None and ((opcode == 0x0f and extension == 0xb6 and raw == 0)
                                    or (opcode == 0x88 and raw == 0x10)):
                    return mode, reg, rm, 0
                require(wide and opcode == 0x8b and raw == 0x04
                        and take(1) == b"\x24",
                        "only the exact RSP stack-probe SIB is admitted")
                return mode, reg, 4, 0
            require(mode == 2, "leaf requires register or base/disp32")
            if rm == 4:
                require(take(1) == b"\x24", "unreviewed leaf SIB")
            disp = struct.unpack("<i", take(4))[0]
            return mode, reg, rm, disp

        if opcode == 0x55 and rex is None:
            op, args = "push", (5,)
        elif opcode in (0xc9, 0xc3) and rex is None:
            op, args = ("leave" if opcode == 0xc9 else "ret"), ()
        elif 0xb8 <= opcode <= 0xbf:
            require(wide, "leaf immediate width")
            op, args = "imm", (opcode & 7, int.from_bytes(take(8), "little"))
        elif opcode == 0xe9 and rex is None:
            rel = struct.unpack("<i", take(4))[0]
            op, args = "jmp", (pc + rel,)
        elif 0x70 <= opcode <= 0x7f and rex is None:
            rel = int.from_bytes(take(1), "little", signed=True)
            op, args = "jcc", (opcode & 15, pc + rel)
        elif opcode == 0x0f:
            extension = take(1)[0]
            if 0x80 <= extension <= 0x8f:
                require(rex is None, "leaf near conditional prefix")
                rel = struct.unpack("<i", take(4))[0]
                op, args = "jcc", (extension & 15, pc + rel)
            elif 0x90 <= extension <= 0x9f:
                mode, group, rm, disp = modrm()
                require(rex is None and mode == 3 and group == 0 and rm < 4,
                        "leaf SETcc must name AL/CL/DL/BL, never AH")
                op, args = "setcc", (extension & 15, rm)
            elif extension == 0xaf:
                mode, reg, rm, disp = modrm()
                require(wide and mode == 3, "buffer register IMUL form")
                op, args = "imul", (reg, rm)
            elif extension == 0xb6:
                mode, reg, rm, disp = modrm()
                require(rex is None, "MOVZX byte has no REX prefix")
                if mode == 0:
                    require(reg == rm == 0 and disp == 0, "exact MOVZX EAX, byte [RAX]")
                    op, args = "load8", (0, 0, 0)
                else:
                    require(mode == 3 and rm < 4, "low-byte register MOVZX")
                    op, args = "movzx8", (reg, rm)
            elif extension == 0x45:
                mode, reg, rm, disp = modrm()
                require(wide and mode == 3, "leaf CMOVNE form")
                op, args = "cmovne", (reg, rm)
            elif extension == 0x0b:
                require(rex is None, "leaf UD2 prefix")
                op, args = "ud2", ()
            else:
                raise SafeCoreMachineRejected("unsupported leaf 0F opcode")
        elif opcode == 0x88:
            mode, reg, rm, disp = modrm()
            require(rex is None and mode == 0 and reg == 2 and rm == 0 and disp == 0,
                    "exact MOV byte [RAX], DL")
            op, args = "store8", (0, 0, 2)
        elif opcode == 0x25:
            require(wide, "AND RAX, sign-extended immediate32")
            immediate = int.from_bytes(take(4), "little", signed=True)
            op, args = "immediate_alu", ("and", 0, immediate)
        elif opcode in (0x89, 0x8b, 0x8d):
            mode, reg, rm, disp = modrm()
            require(wide, "leaf move width")
            if mode == 3:
                require(opcode == 0x89, "unreviewed register move form")
                op, args = "mov", (rm, reg)
            else:
                op = "store" if opcode == 0x89 else "load" if opcode == 0x8b else "lea"
                args = (rm, disp, reg) if op == "store" else (reg, rm, disp)
        elif opcode in (0x01, 0x29, 0x21, 0x09, 0x31, 0x39, 0x85):
            mode, reg, rm, disp = modrm()
            require(wide and mode == 3, "leaf ALU form")
            op = {0x01:"add", 0x29:"sub", 0x21:"and", 0x09:"or",
                  0x31:"xor", 0x39:"cmp", 0x85:"test"}[opcode]
            args = (rm, reg)
        elif opcode in (0x81, 0x83):
            mode, group, rm, disp = modrm()
            require(wide and mode == 3 and group in (0, 1, 4, 5, 6, 7),
                    "leaf immediate ALU form")
            immediate = int.from_bytes(take(4 if opcode == 0x81 else 1),
                                       "little", signed=True)
            op, args = "immediate_alu", (
                {0:"add", 1:"or", 4:"and", 5:"sub", 6:"xor", 7:"cmp"}[group],
                rm, immediate)
        elif opcode == 0xd3:
            mode, group, rm, disp = modrm()
            require(wide and mode == 3 and group in (4, 5),
                    "leaf CL shift form")
            op, args = ("shl_cl" if group == 4 else "shr_cl"), (rm,)
        else:
            raise SafeCoreMachineRejected("unsupported leaf opcode at " + str(begin))
        result[begin] = Instruction(op, args, pc - begin)
        if stats is not None:
            stats.update(returned_instructions=len(result), consumed_bytes=pc)
        require(len(result) <= LIMITS["decoded_instructions"], "buffer decoded instruction cap")
    for at, instruction in result.items():
        if instruction.op in ("jmp", "jcc"):
            require(instruction.args[-1] in result, "leaf branch boundary")
        if instruction.op in ("jcc", "setcc"):
            require(instruction.args[0] in CONDITIONS, "leaf condition outside model")
    expected_bytes = {subject["byte_site"]: (
        "load8", (0, 0, 0)) if name == "f1" else ("store8", (0, 0, 2))}
    require({pc: (i.op, i.args) for pc, i in result.items()
             if i.op in ("load8", "store8")} == expected_bytes, "one exact byte-memory site")
    expected_imul = {} if subject["imul_site"] is None else {subject["imul_site"]: (0, 1)}
    require({pc: i.args for pc, i in result.items() if i.op == "imul"} == expected_imul,
            "exact buffer IMUL inventory")
    backedge = tuple(subject["backedge"])
    backward = {(pc, i.args[-1]) for pc, i in result.items()
                if i.op in ("jmp", "jcc") and i.args[-1] <= pc}
    require(backward == {backedge} and result[backedge[0]].op == "jmp",
            "one exact unconditional loop backedge")
    # Deleting this one edge must leave a DAG, including otherwise unreachable bytes.
    visiting, done = set(), set()

    def visit(at):
        require(at in result and at not in visiting, "leaf cycle or escape")
        if at in done:
            return
        visiting.add(at)
        ins = result[at]
        nextpc = at + ins.size
        successors = [] if ins.op in ("ret", "ud2") else (
            [ins.args[0]] if ins.op == "jmp" else
            [ins.args[1], nextpc] if ins.op == "jcc" else [nextpc])
        for target in successors:
            if (at, target) != backedge:
                visit(target)
        visiting.remove(at)
        done.add(at)

    for at in result:
        visit(at)
    if stats is not None:
        stats.update(complete=True, backedge=list(backedge),
                     byte_memory_site=subject["byte_site"],
                     control_flow="DAG after deleting the one counted backedge")
    return result
