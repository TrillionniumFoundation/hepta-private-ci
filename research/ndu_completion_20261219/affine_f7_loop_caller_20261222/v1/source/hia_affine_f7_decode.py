"""Exact f7 instruction grammar; removing just two declared backedges leaves a DAG."""
import struct
from .hia_safe_core_x64 import Instruction, SafeCoreMachineRejected, require

from .hia_affine_f7_binding import EDGES, LIMITS, BACKEDGES, START

CONDITIONS = frozenset((2, 3, 4, 5, 6, 7))


def decode_f7(data, stats=None):
    require(type(data) is bytes and len(data) == LIMITS["function_bytes"], "fixed f7 text extent")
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
        elif opcode in (0xe8,0xe9) and rex is None:
            rel = struct.unpack("<i",take(4))[0]
            op,args = (("call",(START+pc+rel,)) if opcode == 0xe8 else ("jmp",(pc+rel,)))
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
            elif extension == 0xb6:
                mode, reg, rm, disp = modrm()
                require(rex is None and mode == 3 and rm < 4,
                        "leaf MOVZX must use a low byte register")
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
        require(len(result) <= LIMITS["decoded_instructions"], "f7 decoded instruction cap")
    for at, instruction in result.items():
        if instruction.op in ("jmp", "jcc"):
            require(instruction.args[-1] in result, "leaf branch boundary")
        if instruction.op in ("jcc", "setcc"):
            require(instruction.args[0] in CONDITIONS, "leaf condition outside model")
    branches = {at:(ins.op,ins.args) for at,ins in result.items()
                if ins.op in ("jmp","jcc")}
    require(branches == EDGES, "exact f7 branch inventory")
    require({at for at,ins in result.items() if ins.op == "ret"} == {271,2203,2538,2699}
            and {at for at,ins in result.items() if ins.op == "ud2"} == {1057,1219,1830,2576},
            "exact f7 terminal inventory")
    require({at:ins.args[0] for at,ins in result.items() if ins.op == "call"} == {572:12809},
            "exact repeated f7 call site")
    require(len(result) == 435,"f7 exact decoded instruction count")
    # Neither backedge may be hidden. Runtime cutoffs become explicit proof obligations.
    visiting, done = set(), set()

    def visit(at):
        require(at in result and at not in visiting, "f7 unadmitted cycle or escape")
        if at in done:
            return
        visiting.add(at)
        ins = result[at]
        nextpc = at+ins.size
        targets = ([] if ins.op in ("ret","ud2") or at in BACKEDGES else
                   [ins.args[0]] if ins.op == "jmp" else
                   [ins.args[1],nextpc] if ins.op == "jcc" else [nextpc])
        for target in targets:
            visit(target)
        visiting.remove(at)
        done.add(at)

    for at in result:
        visit(at)
    if stats is not None:
        stats.update(complete=True,backedges=dict(BACKEDGES),call_sites={572:12809},
                     terminal_pcs=[271,1057,1219,1830,2203,2538,2576,2699])
    return result
