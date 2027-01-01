"""Explicit direct Linux AArch64 Core v1-v9 main reference backend.

Core is fully reverified before direct A64 instruction selection and ELF object
emission. No LLVM, source compiler or assembler participates in object emission.
The retained Core lowering is adapted to AAPCS64 with eight public registers,
paired FP/LR frames, A64 conditions and explicit CALL26 imports. This is a hosted
reference emitter, not a self-hosted AArch64 compiler or a hardware receipt.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json
from .hia_machine_aarch64_direct import A64Code
from .hia_machine_aarch64_elf import write_elf_object
from .hia_opcodes import WORD_LOADS, WORD_STORES, WORD_MEMORY

TARGET = "aarch64-unknown-linux-gnu"
PROFILE = "hepta.hia.program.direct-linux-aarch64-main-reference.v1"
MAX_TEXT_BYTES = 16 * 1024 * 1024
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
MAX_FRAME_BYTES = 64 * 1024

class HIAProgramAArch64DirectRejected(ValueError):
    """The exact Core, target, object or interface is outside this profile."""

def _reject(message, code="E_HIA_PROGRAM_AARCH64_DIRECT"):
    raise HIAProgramAArch64DirectRejected(code + ": " + message)

IMPORTS = frozenset({"abort", "calloc", "malloc", "free", "memset", "memcpy", "memmove"})
# Linkers/CRT can invoke these names during loading or unloading, without an
# explicit HIA call. In particular GNU ld promotes a public _init to DT_INIT.
# They may remain private Core function names, never external entrypoints.
_LOADER_HOOKS = frozenset({"_init", "_fini", "__gmon_start__", "__cxa_finalize", "__dso_handle",
                          "_ITM_registerTMCloneTable", "_ITM_deregisterTMCloneTable"})
CORE_SCHEMAS = frozenset(f"hepta.hia.program.v{v}" for v in range(1, 10))
WIDTHS = {**{f"{s}{n}": n for s in ("i", "u") for n in (8, 16, 32, 64)},
          "isize": 64, "usize": 64}
BYTE_RESOURCES = frozenset({"buffer", "readbuf", "mutbuf"})
_TYPES = frozenset(WIDTHS) | BYTE_RESOURCES | {"bool", "unit", "chain"}
SUPPORTED_OPCODES = frozenset({
    "const", "int.cast", "int.neg.checked", "select", "bool.not", "bool.and", "bool.or",
    "bit.and", "bit.or", "bit.xor", "bit.not",
    "compare.eq", "compare.ne", "compare.lt", "compare.le", "compare.gt", "compare.ge",
    "int.add.checked", "int.sub.checked", "int.mul.checked",
    "int.add.wrap", "int.sub.wrap", "int.mul.wrap",
    "int.div.checked", "int.rem.checked", "int.shl.checked", "int.shr.checked",
    "buffer.new", "buffer.try_new", "buffer.len", "borrow.read", "borrow.mut",
    "loan.end", "owner.move", "owner.drop", "buffer.load", "buffer.store",
    "buffer.fill", "buffer.copy", "buffer.move_within", "buffer.swap",
    "buffer.copy_range", "buffer.fill_range", "call",
    "chain.empty", "chain.try_push", "chain.pop", "chain.is_empty", "chain.head_read", "chain.head_mut",
}) | WORD_MEMORY


@dataclass(frozen=True)
class HIAProgramAArch64Machine:
    object_bytes: bytes
    text_bytes: bytes
    sha256: str
    core_sha256: str
    implementation_sha256: str
    exports: tuple[str, ...]
    profile: str
    target: str
    input_sha256: str
    function_frames: tuple[tuple[str, int], ...]
    machine_plan_sha256: str | None = None
    foreign_buffer_exports: tuple[tuple[str, int], ...] = ()
    source_identity: tuple[tuple[str, str], ...] = ()
    source_identity_scope: str = "main-declared-source-bytes.v1"
    machine_plan_bytes: bytes | None = None
    machine_layout_bytes: bytes | None = None

def _words(typ):
    return 2 if typ in BYTE_RESOURCES else 1

def _bounds(typ):
    bits = WIDTHS[typ]
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if typ.startswith("i") else (0, (1 << bits) - 1)

def _normalize(code, reg, typ):
    """Canonical full-register representation, including dirty incoming highs."""
    if typ == "unit":
        code.mov_imm(reg, 0)
    elif typ == "bool":
        code.alu_imm("and", reg, 1)
    elif typ in WIDTHS and WIDTHS[typ] < 64:
        count = 64 - WIDTHS[typ]
        code.shift_imm("shl", reg, count)
        code.shift_imm("sar" if typ.startswith("i") else "shr", reg, count)

def _prologue(code, frame):
    code.push("x29")
    code.mov_rr("x29", "sp")
    # Touch each 4-KiB interval so a large frame cannot jump a stack guard.
    remaining = frame
    while remaining:
        amount = min(4096, remaining)
        code.alu_imm("sub", "sp", amount)
        code.load("x12", "sp", 0)
        remaining -= amount

class _Function:

    def __init__(self, parent, fn, index):
        self.parent, self.fn, self.index = parent, fn, index
        self.c = parent.c
        self.cursor = 8  # saved output-array pointer at rbp-8
        self.slots, self.types = {}, {}
        self.value_registers = {}
        self.scalar_select = "branch"
        self.blocks = {b["id"]: b for b in fn["blocks"]}
        for block in fn["blocks"]:
            definitions = block["params"] + [out for op in block["ops"] for out in op["out"]]
            for value in definitions:
                name, typ = value["name"], value["type"]
                self.slots[name] = self.allocate(_words(typ))
                self.types[name] = typ
        self.edge_words = max((sum(_words(p["type"]) for p in b["params"]) for b in fn["blocks"]), default=0)
        calls = [op for b in fn["blocks"] for op in b["ops"] if op["op"] == "call"]
        self.call_words = max((sum(_words(self.types[a]) for a in op["args"]) for op in calls), default=0)
        self.result_words = max((sum(_words(v["type"]) for v in op["out"]) for op in calls), default=0)
        self.edge_slot = self.allocate(max(1, self.edge_words))
        self.call_slot = self.allocate(max(1, self.call_words))
        self.result_slot = self.allocate(max(1, self.result_words))
        self.temporary = self.allocate(4)
        self.saved_registers = {}  # This explicit profile has no register-allocation plan.
        self.frame = (self.cursor + 15) & -16
        if self.frame > MAX_FRAME_BYTES:
            _reject("function stack frame exceeds 64 KiB: " + fn["name"], "E_HIA_PROGRAM_LIMIT")
        self.trap = self.label("trap")

    def allocate(self, words):
        self.cursor += 8 * words
        return -self.cursor

    def label(self, suffix):
        return self.parent.label("fn" + str(self.index) + "_" + suffix)

    def block_label(self, name):
        return "fn" + str(self.index) + "_block_" + name

    def load(self, name, reg="x9", word=0):
        if name in self.value_registers:
            if word:
                _reject("multiword value cannot use the scalar register plan", "E_HIA_MACHINE_PLAN")
            self.c.mov_rr(reg, self.value_registers[name])
        else:
            self.c.load(reg, "x29", self.slots[name] + word * 8)

    def store(self, name, reg="x9", word=0):
        if name in self.value_registers:
            if word:
                _reject("multiword value cannot use the scalar register plan", "E_HIA_MACHINE_PLAN")
            self.c.mov_rr(self.value_registers[name], reg)
        else:
            self.c.store("x29", self.slots[name] + word * 8, reg)

    def immediate(self, name, value, word=0):
        self.c.mov_imm("x9", int(value) & ((1 << 64) - 1))
        self.store(name, word=word)

    def copy(self, source, destination):
        for i in range(_words(self.types[source])):
            self.load(source, word=i)
            self.store(destination, word=i)

    def fail_if(self, condition):
        self.c.jcc(condition, self.trap)

    def compare_imm(self, register, value):
        self.c.mov_imm("x12", value & ((1 << 64) - 1))
        self.c.cmp(register, "x12")

    def range_check(self, register, typ, source=None):
        source = typ if source is None else source
        lo, hi = _bounds(typ)
        before_lo, before_hi = _bounds(source)
        signed = source.startswith("i")
        if lo > before_lo:
            self.compare_imm(register, lo)
            self.fail_if("l" if signed else "b")
        if hi < before_hi:
            self.compare_imm(register, hi)
            self.fail_if("g" if signed else "a")

    def narrow_result(self, typ, checked=False):
        if checked and WIDTHS[typ] < 64:
            # Arithmetic used full-width canonical registers; enforce original width.
            self.range_check("x9", typ, "i64" if typ.startswith("i") else "u64")
        _normalize(self.c, "x9", typ)

    def condition_value(self, condition):
        self.c.setcc(condition, "x9")

    def edge(self, target, arguments):
        # All sources are staged first. Backedges may permute their own slots.
        n = 0
        for arg in arguments:
            for word in range(_words(self.types[arg])):
                self.load(arg, word=word)
                self.c.store("x29", self.edge_slot + n * 8, "x9")
                n += 1
        n = 0
        for param in self.blocks[target]["params"]:
            for word in range(_words(param["type"])):
                self.c.load("x9", "x29", self.edge_slot + n * 8)
                self.store(param["name"], word=word)
                n += 1
        self.c.jmp(self.block_label(target))

    def operation(self, ins):
        c = self.c
        op, args, attrs = ins["op"], ins["args"], ins["attrs"]
        out = [v["name"] for v in ins["out"]]
        typ = self.types[args[0]] if args else None
        if op == "const":
            self.immediate(out[0], 0 if attrs["value"] is None else attrs["value"])
        elif op.startswith("int.") and op.split(".")[1] in {"add", "sub", "mul"}:
            action, mode = op.split(".")[1:]
            checked = mode == "checked"
            self.load(args[0]); self.load(args[1], "x10")
            if action == "mul":
                if checked and not typ.startswith("i"):
                    c.mul("x10")
                    c.test("x2", "x2"); self.fail_if("ne")
                else:
                    c.imul_rr("x9", "x10")
                    if checked:
                        self.fail_if("o")
            else:
                getattr(c, action)("x9", "x10")
                if checked:
                    self.fail_if("o" if typ.startswith("i") else "b")
            self.narrow_result(typ, checked)
            self.store(out[0])
        elif op in {"int.div.checked", "int.rem.checked"}:
            self.load(args[0]); self.load(args[1], "x10")
            c.test("x10", "x10"); self.fail_if("e")
            if typ.startswith("i"):
                safe = self.label("division")
                self.compare_imm("x9", _bounds(typ)[0]); c.jcc("ne", safe)
                self.compare_imm("x10", -1); self.fail_if("e")
                c.label(safe); c.cqo(); c.idiv("x10")
            else:
                c.xor("x2", "x2"); c.div("x10")
            if op == "int.rem.checked":
                c.mov_rr("x9", "x2")
            self.store(out[0])
        elif op in {"int.shl.checked", "int.shr.checked"}:
            self.load(args[0]); self.load(args[1], "x10")
            self.compare_imm("x10", WIDTHS[typ]); self.fail_if("ae")
            c.shift_cl("shl" if op == "int.shl.checked" else "sar" if typ.startswith("i") else "shr", "x9")
            self.narrow_result(typ); self.store(out[0])
        elif op == "int.neg.checked":
            self.load(args[0])
            if typ.startswith("i"):
                c.neg("x9"); self.fail_if("o")
                self.narrow_result(typ, True)
            else:
                c.test("x9", "x9"); self.fail_if("ne")
            self.store(out[0])
        elif op.startswith("bit."):
            self.load(args[0])
            action = op.split(".")[1]
            if action == "not":
                c.bitnot("x9")
            else:
                self.load(args[1], "x10")
                getattr(c, {"and": "and_", "or": "or_", "xor": "xor"}[action])("x9", "x10")
            self.narrow_result(typ); self.store(out[0])
        elif op.startswith("compare."):
            self.load(args[0]); self.load(args[1], "x10"); c.cmp("x9", "x10")
            predicates = ({"eq": "e", "ne": "ne", "lt": "l", "le": "le", "gt": "g", "ge": "ge"}
                          if typ.startswith("i") else
                          {"eq": "e", "ne": "ne", "lt": "b", "le": "be", "gt": "a", "ge": "ae"})
            self.condition_value(predicates[op.split(".")[1]]); self.store(out[0])
        elif op.startswith("bool."):
            self.load(args[0])
            if op == "bool.not":
                c.alu_imm("xor", "x9", 1)
            else:
                self.load(args[1], "x10")
                getattr(c, "and_" if op == "bool.and" else "or_")("x9", "x10")
            self.store(out[0])
        elif op == "int.cast":
            self.load(args[0]); dest = self.types[out[0]]
            if attrs["mode"] == "checked":
                self.range_check("x9", dest, typ)
            _normalize(c, "x9", dest); self.store(out[0])
        elif op == "select":
            if self.scalar_select == "cmov_scalar":
                # Core SELECT admits only already-defined nonresource values.
                # Register-only CMOV adds no conditional memory read or effect;
                # loading these scalar representations uses flag-preserving MOV.
                self.load(args[0]); c.test("x9", "x9")
                self.load(args[2]); self.load(args[1], "x10")
                c.cmov("ne", "x9", "x10"); self.store(out[0])
            else:
                yes, done = self.label("select_yes"), self.label("select_done")
                self.load(args[0]); c.test("x9", "x9"); c.jcc("ne", yes)
                self.copy(args[2], out[0]); c.jmp(done)
                c.label(yes); self.copy(args[1], out[0]); c.label(done)
        elif op == "call":
            n = 0
            for arg in args:
                for word in range(_words(self.types[arg])):
                    self.load(arg, word=word); c.store("x29", self.call_slot + n * 8, "x9"); n += 1
            c.lea("x0", "x29", self.call_slot)
            c.lea("x1", "x29", self.result_slot)
            c.call(self.parent.function_symbol(attrs["function"]))
            n = 0
            for name in out:
                for word in range(_words(self.types[name])):
                    c.load("x9", "x29", self.result_slot + n * 8); self.store(name, word=word); n += 1
        elif op in {"owner.move", "borrow.read", "borrow.mut"}:
            self.copy(args[0], out[0])
        elif op == "loan.end":
            pass  # Permission/lifetime transitions were independently verified.
        elif op in {"buffer.new", "buffer.try_new"}:
            self.allocate_buffer(args[0], out, op == "buffer.new")
        elif op == "buffer.len":
            self.load(args[0], word=1); self.store(out[0])
        elif op == "owner.drop":
            if typ == "chain":
                self.drop_chain(args[0])
            else:
                done = self.label("drop_done")
                self.load(args[0], "x0"); c.test("x0", "x0"); c.jcc("e", done)
                c.call("free"); c.label(done)
        elif op in WORD_MEMORY:
            # Check the full unsigned offset before subtraction. Check all
            # eight bytes before address formation or any target access.
            self.load(args[0], "x2", 1); self.load(args[1], "x10")
            c.cmp("x10", "x2"); self.fail_if("a")
            c.sub("x2", "x10"); self.compare_imm("x2", 8); self.fail_if("b")
            self.load(args[0]); c.add("x9", "x10")
            if op in WORD_LOADS:
                c.load("x9", "x9")
                if WORD_LOADS[op] == "big":
                    c.reverse64("x9")
                self.store(out[0])
            else:
                self.load(args[2], "x10")
                if WORD_STORES[op] == "big":
                    c.reverse64("x10")
                c.store("x9", 0, "x10")
        elif op in {"buffer.load", "buffer.store"}:
            self.load(args[0], "x2", 1); self.load(args[1], "x10")
            c.cmp("x10", "x2"); self.fail_if("ae")
            self.load(args[0]); c.add("x9", "x10")
            if op == "buffer.load":
                c.load_u8("x9", "x9"); self.store(out[0])
            else:
                self.load(args[2], "x10"); c.store_u8("x9", 0, "x10")
        elif op == "buffer.swap":
            # Both checks precede either write, including equal-index operations.
            self.load(args[0], "x2", 1)
            self.load(args[1], "x10"); c.cmp("x10", "x2"); self.fail_if("ae")
            self.load(args[2], "x13"); c.cmp("x13", "x2"); self.fail_if("ae")
            self.load(args[0], "x0"); c.mov_rr("x1", "x0")
            c.add("x0", "x10"); c.add("x1", "x13")
            c.load_u8("x9", "x0"); c.load_u8("x10", "x1")
            c.store_u8("x0", 0, "x10"); c.store_u8("x1", 0, "x9")
        elif op in {"buffer.fill", "buffer.copy", "buffer.move_within", "buffer.copy_range", "buffer.fill_range"}:
            self.bulk(op, args)
        elif op == "chain.empty":
            self.immediate(out[0], 0)
        elif op == "chain.is_empty":
            self.load(args[0]); c.test("x9", "x9"); self.condition_value("e"); self.store(out[0])
        elif op in {"chain.head_read", "chain.head_mut"}:
            self.load(args[0], "x2"); c.test("x2", "x2"); self.fail_if("e")
            for word in range(2):
                c.load("x9", "x2", word * 8); self.store(out[0], word=word)
        elif op == "chain.try_push":
            self.push_chain(args, out)
        elif op == "chain.pop":
            self.pop_chain(args[0], out)
        else:
            _reject("opcode lacks a direct machine lowering: " + op)

    def allocate_buffer(self, size, out, trapping):
        c = self.c
        empty, failed, done = self.label("alloc_empty"), self.label("alloc_failed"), self.label("alloc_done")
        self.load(size, "x1")
        c.test("x1", "x1"); c.jcc("e", empty)
        self.compare_imm("x1", (1 << 63) - 1); c.jcc("a", failed)
        c.mov_imm("x0", 1); c.call("calloc")
        c.test("x9", "x9"); c.jcc("e", failed)
        self.store(out[0]); self.load(size); self.store(out[0], word=1)
        if not trapping:
            self.immediate(out[1], 1)
        c.jmp(done)
        c.label(empty)
        self.immediate(out[0], 0); self.immediate(out[0], 0, 1)
        if not trapping:
            self.immediate(out[1], 1)
        c.jmp(done)
        c.label(failed)
        if trapping:
            c.jmp(self.trap)
        else:
            self.immediate(out[0], 0); self.immediate(out[0], 0, 1); self.immediate(out[1], 0)
        c.label(done)

    def range_guard(self, buffer, offset, size):
        c = self.c
        self.load(buffer, "x9", 1)
        self.load(offset, "x10"); c.cmp("x10", "x9"); self.fail_if("a")
        c.sub("x9", "x10")
        self.load(size, "x10"); c.cmp("x10", "x9"); self.fail_if("a")

    def bulk(self, op, args):
        c = self.c
        done = self.label("bulk_done")
        if op == "buffer.fill":
            self.load(args[0], "x2", 1)
        elif op == "buffer.copy":
            self.load(args[2], "x2")
            for owner in args[:2]:
                self.load(owner, "x9", 1); c.cmp("x2", "x9"); self.fail_if("a")
        elif op == "buffer.fill_range":
            self.range_guard(args[0], args[1], args[2]); self.load(args[2], "x2")
        elif op == "buffer.move_within":
            self.range_guard(args[0], args[1], args[3]); self.range_guard(args[0], args[2], args[3])
            self.load(args[3], "x2")
        else:
            self.range_guard(args[0], args[2], args[4]); self.range_guard(args[1], args[3], args[4])
            self.load(args[4], "x2")
        c.test("x2", "x2"); c.jcc("e", done)
        # Empty operations skip even derived pointer formation and libc calls.
        self.load(args[0], "x0")
        if op in {"buffer.fill", "buffer.fill_range"}:
            if op == "buffer.fill_range":
                self.load(args[1], "x9"); c.add("x0", "x9")
            self.load(args[1] if op == "buffer.fill" else args[3], "x1")
            c.call("memset")
        else:
            self.load(args[0] if op == "buffer.move_within" else args[1], "x1")
            if op in {"buffer.move_within", "buffer.copy_range"}:
                i = 1 if op == "buffer.move_within" else 2
                self.load(args[i], "x9"); c.add("x0", "x9")
                self.load(args[i + 1], "x9"); c.add("x1", "x9")
            c.call("memmove" if op == "buffer.move_within" else "memcpy")
        c.label(done)

    def push_chain(self, args, out):
        c = self.c
        failed, done = self.label("push_failed"), self.label("push_done")
        c.mov_imm("x0", 24); c.call("malloc")
        c.test("x9", "x9"); c.jcc("e", failed)
        self.store(out[0]); c.mov_rr("x2", "x9")
        self.load(args[1]); c.store("x2", 0, "x9")
        self.load(args[1], word=1); c.store("x2", 8, "x9")
        self.load(args[0]); c.store("x2", 16, "x9")
        self.immediate(out[1], 0); self.immediate(out[1], 0, 1); self.immediate(out[2], 1)
        c.jmp(done)
        c.label(failed)
        self.copy(args[0], out[0]); self.copy(args[1], out[1]); self.immediate(out[2], 0)
        c.label(done)

    def pop_chain(self, arg, out):
        c = self.c
        empty, done = self.label("pop_empty"), self.label("pop_done")
        self.load(arg, "x0"); c.test("x0", "x0"); c.jcc("e", empty)
        for word in range(2):
            c.load("x9", "x0", word * 8); self.store(out[1], word=word)
        c.load("x9", "x0", 16); self.store(out[0])
        c.call("free"); self.immediate(out[2], 1); c.jmp(done)
        c.label(empty)
        self.immediate(out[0], 0); self.immediate(out[1], 0); self.immediate(out[1], 0, 1); self.immediate(out[2], 0)
        c.label(done)

    def drop_chain(self, arg):
        c = self.c
        loop, node, done = self.label("chain_drop_loop"), self.label("chain_drop_node"), self.label("chain_drop_done")
        self.load(arg); c.store("x29", self.temporary, "x9")
        c.label(loop)
        c.load("x2", "x29", self.temporary); c.test("x2", "x2"); c.jcc("e", done)
        c.load("x9", "x2", 16); c.store("x29", self.temporary + 8, "x9")
        c.load("x0", "x2", 0); c.test("x0", "x0"); c.jcc("e", node)
        c.call("free")
        c.label(node)
        c.load("x0", "x29", self.temporary); c.call("free")
        c.load("x9", "x29", self.temporary + 8); c.store("x29", self.temporary, "x9")
        c.jmp(loop); c.label(done)

    def render(self):
        c = self.c
        begin = len(c.data)
        _prologue(c, self.frame)
        for register, slot in self.saved_registers.items():
            c.store("x29", slot, register)
        c.store("x29", -8, "x1")
        n = 0
        for param in self.fn["params"]:
            for word in range(_words(param["type"])):
                c.load("x9", "x0", n * 8); self.store(param["name"], word=word); n += 1
        c.jmp(self.block_label(self.fn["entry"]))
        for block in self.parent.ordered_blocks(self.fn):
            block_begin = len(c.data)
            c.label(self.block_label(block["id"]))
            for ins in block["ops"]:
                self.operation(ins)
            term = block["term"]
            if term["op"] == "jump":
                self.edge(term["target"], term["args"])
            elif term["op"] == "branch":
                other = self.label("branch_else")
                self.load(term["cond"]); c.test("x9", "x9"); c.jcc("e", other)
                self.edge(term["then"]["target"], term["then"]["args"])
                c.label(other); self.edge(term["else"]["target"], term["else"]["args"])
            elif term["op"] == "trap":
                c.jmp(self.trap)
            elif term["op"] == "ret":
                c.load("x11", "x29", -8)
                n = 0
                for arg in term["values"]:
                    for word in range(_words(self.types[arg])):
                        self.load(arg, word=word); c.store("x11", n * 8, "x9"); n += 1
                for register, slot in self.saved_registers.items():
                    c.load(register, "x29", slot)
                c.leave(); c.ret()
            else:
                _reject("unknown native terminator")
            if len(c.data) > MAX_TEXT_BYTES:
                _reject("direct code exceeds the 16 MiB text budget", "E_HIA_PROGRAM_LIMIT")
            if self.parent.machine_plan is not None:
                self.parent.block_extents.append((self.fn["name"], block["id"],
                                                 block_begin, len(c.data) - block_begin))
        c.label(self.trap); c.call("abort"); c.ud2()
        self.parent.symbols.append({"name": self.parent.function_symbol(self.fn["name"]),
                                    "offset": begin, "size": len(c.data) - begin, "global": False})
        self.parent.frames.append((self.fn["name"], self.frame))

class _Emitter:
    def __init__(self, document, allowed_exports, foreign_buffer_exports=(), machine_plan=None):
        self.document, self.allowed_exports = document, allowed_exports
        self.foreign_buffer_exports = dict(foreign_buffer_exports)
        self.c, self.symbols, self.exports, self.frames = A64Code(), [], [], []
        self.machine_plan = machine_plan
        self.block_extents, self.padding = [], []
        self.indices = {fn["name"]: i for i, fn in enumerate(document["functions"])}
        self.serial = 0

    def ordered_blocks(self, fn):
        if self.machine_plan is None:
            return fn["blocks"]
        blocks = {block["id"]: block for block in fn["blocks"]}
        return [blocks[name] for name in self.machine_plan["block_order"][fn["name"]]]

    def ordered_functions(self):
        if self.machine_plan is None:
            return self.document["functions"]
        functions = {fn["name"]: fn for fn in self.document["functions"]}
        return [functions[name] for name in self.machine_plan["function_order"]]

    def align_function(self):
        begin = len(self.c.data)
        self.c.align(4 if self.machine_plan is None else self.machine_plan["function_alignment"])
        if len(self.c.data) != begin:
            self.padding.append((begin, len(self.c.data) - begin))

    def label(self, suffix):
        self.serial += 1
        return suffix + "_" + str(self.serial)

    def function_symbol(self, name):
        return "__hia_aarch64_fn_" + str(self.indices[name])

    def wrapper(self, fn):
        name = fn["name"]
        if name in self.foreign_buffer_exports:
            from .hia_native_aarch64_byte_abi import emit_wrapper
            emit_wrapper(self, fn, self.foreign_buffer_exports[name])
            return
        if (name not in self.allowed_exports
                or any(p["type"] not in set(WIDTHS) | {"bool"} for p in fn["params"])
                or len(fn["returns"]) > 1
                or any(t not in set(WIDTHS) | {"bool", "unit"} for t in fn["returns"])):
            return
        if name in IMPORTS or name in _LOADER_HOOKS or name.startswith("__hia_"):
            _reject("export conflicts with the closed runtime or loader ABI", "E_HIA_PROGRAM_ABI")
        count = len(fn["params"])
        frame = ((count + 1) * 8 + 15) & -16
        if frame > MAX_FRAME_BYTES:
            _reject("entry wrapper exceeds the retained stack budget", "E_HIA_PROGRAM_LIMIT")
        c = self.c
        begin = len(c.data)
        _prologue(c, frame)
        input_slot, result_slot = -frame, -8
        # x9/x12 and the private address scratch do not alias incoming x0-x7.
        # The paired frame record puts the incoming stack arguments at FP+16.
        for i, param in enumerate(fn["params"]):
            if i < 8:
                c.mov_rr("x9", "x" + str(i))
            else:
                c.load("x9", "x29", 16 + 8 * (i - 8))
            _normalize(c, "x9", param["type"])
            c.store("x29", input_slot + i * 8, "x9")
        c.lea("x0", "x29", input_slot)
        c.lea("x1", "x29", result_slot)
        c.call(self.function_symbol(name))
        if fn["returns"] and fn["returns"] != ["unit"]:
            c.load("x0", "x29", result_slot)
            _normalize(c, "x0", fn["returns"][0])
        c.leave()
        c.ret()
        self.symbols.append({"name": name, "offset": begin,
                             "size": len(c.data) - begin, "global": True})
        self.exports.append(name)

    def render(self):
        if self.document["schema"] not in CORE_SCHEMAS:
            _reject("Core schema lacks a reviewed direct AArch64 lowering", "E_HIA_PROGRAM_PROFILE")
        for fn in self.document["functions"]:
            types = [p["type"] for p in fn["params"]] + fn["returns"]
            for block in fn["blocks"]:
                types.extend(p["type"] for p in block["params"])
                if block["term"]["op"] not in {"ret", "jump", "branch", "trap"}:
                    _reject("terminator lacks a reviewed lowering", "E_HIA_PROGRAM_PROFILE")
                for instruction in block["ops"]:
                    if instruction["op"] not in SUPPORTED_OPCODES:
                        _reject("opcode lacks a reviewed lowering", "E_HIA_PROGRAM_PROFILE")
                    types.extend(p["type"] for p in instruction["out"])
            if any(typ not in _TYPES for typ in types):
                _reject("type lacks a reviewed lowering", "E_HIA_PROGRAM_PROFILE")
        for fn in self.ordered_functions():
            self.align_function()
            _Function(self, fn, self.indices[fn["name"]]).render()
        for fn in self.ordered_functions():
            self.align_function()
            self.wrapper(fn)
        missing = set(self.document.get("exports", [])) - set(self.exports)
        if missing:
            _reject("explicit exports are outside the scalar AAPCS64 ABI: " + ", ".join(sorted(missing)),
                    "E_HIA_PROGRAM_ABI")
        if not 1 <= len(self.exports) <= 128:
            _reject("between 1 and 128 admitted entrypoints are required")
        text, relocations = self.c.finalize()
        return text, write_elf_object(text, self.symbols, relocations)

    def layout(self, text, obj, core_sha256, plan_sha256):
        """Describe actual final text coordinates, including synthetic gaps.

        These are primitive function/block extents. They are not source-byte,
        composite, per-operation, linked-image or loaded-address source maps.
        """
        from .hia_machine_plan_aarch64 import LAYOUT_SCHEMA, canonical, require
        import struct
        require(self.machine_plan is not None, "layout requires its checked plan")
        functions = {self.function_symbol(name): name for name in self.indices}
        rows, core_ranges = [], {}
        for symbol in self.symbols:
            name = symbol["name"] if symbol["global"] else functions[symbol["name"]]
            offset, size = symbol["offset"], symbol["size"]
            require(offset % self.machine_plan["function_alignment"] == 0
                    and size > 0 and size % 4 == 0 and offset + size <= len(text),
                    "whole aligned function extent differs from emitted text")
            kind = "public-wrapper" if symbol["global"] else "core-function"
            rows.append({"function": name, "symbol": symbol["name"], "kind": kind,
                         "offset": offset, "bytes": size})
            if not symbol["global"]:
                core_ranges[name] = (offset, offset + size)
        cursor = 0
        ranges = [(row["offset"], row["bytes"]) for row in rows] + self.padding
        for offset, size in sorted(ranges):
            require(offset == cursor, "function and padding extents must partition final text")
            cursor += size
        require(cursor == len(text), "layout must cover every final text byte")
        for offset, size in self.padding:
            require(size > 0 and size % 4 == 0
                    and text[offset:offset + size] == b"\x1f\x20\x03\xd5" * (size // 4),
                    "alignment padding must contain only A64 NOP instructions")
        blocks = []
        for name, block, offset, size in self.block_extents:
            low, high = core_ranges[name]
            require(size > 0 and offset % 4 == size % 4 == 0
                    and low <= offset < offset + size <= high,
                    "whole block extent must lie in its actual Core function")
            blocks.append({"function": name, "block": block, "offset": offset, "bytes": size})
        require([(row["function"], row["block"]) for row in blocks]
                == [(name, block) for name in self.machine_plan["function_order"]
                    for block in self.machine_plan["block_order"][name]],
                "layout must cover every planned Core block exactly once")
        for offset, label in self.c.fixups:
            target = self.c.labels[label]
            word = struct.unpack_from("<I", text, offset)[0]
            immediate = word & 0x3ffffff
            signed = immediate - (1 << 26) if immediate & (1 << 25) else immediate
            require(word & 0xfc000000 == 0x14000000 and 0 <= target < len(text)
                    and target == offset + signed * 4,
                    "final B26 target differs after layout or padding")
        symbols = {row["name"]: row["offset"] for row in self.symbols}
        for relocation in self.c.relocations:
            offset, name = relocation["offset"], relocation["symbol"]
            require(relocation["type"] == 283 and relocation["addend"] == 0
                    and offset % 4 == 0 and 0 <= offset <= len(text) - 4
                    and struct.unpack_from("<I", text, offset)[0] == 0x94000000,
                    "exact CALL26 relocation site required")
            if name in symbols:
                distance = symbols[name] - offset
                require(distance % 4 == 0 and -(1 << 27) <= distance < (1 << 27),
                        "internal CALL26 target is outside its fixed displacement range")
            else:
                require(name in IMPORTS, "CALL26 must name the closed runtime ABI")
        return canonical({"schema": LAYOUT_SCHEMA, "target": TARGET,
            "core_sha256": core_sha256, "machine_plan_sha256": plan_sha256,
            "object_sha256": sha256(obj).hexdigest(), "text_sha256": sha256(text).hexdigest(),
            "coordinate": "text-section-relative-byte-offset", "text_bytes": len(text),
            "functions": rows, "blocks": blocks,
            "padding": [{"offset": offset, "bytes": size} for offset, size in self.padding],
            "scope": "primitive blocks; function extents also include synthetic entry, trap and wrapper code",
            "source_byte_positions": False, "operation_positions": False,
            "linked_or_loaded_addresses": False})


def _reject_native_helper_selections():
    """Reject unselected native owners before invoking Core admission."""
    import os
    selected = sorted(key for key, value in os.environ.items()
                      if key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST") and value)
    if selected:
        _reject("this hosted profile does not accept native helper selections: " + ", ".join(selected))


def _declared_source_identity():
    """Identify the current main source closure, not loaded-memory attestation.

    This hosted reference profile assumes a trusted fresh Python process.
    Selected Core helpers retain their own admission contracts. These source
    hashes neither prove their semantics nor replace native executable identity.
    """
    from pathlib import Path
    from .hia_core_admission_sources import CORE_ADMISSION_SOURCE_FILES
    _reject_native_helper_selections()
    files = sorted(set((*CORE_ADMISSION_SOURCE_FILES,
        "hia_machine_aarch64_direct.py", "hia_machine_aarch64_elf.py",
        "hia_machine_plan_aarch64.py",
        "hia_program_aarch64_direct.py", "hia_native_aarch64_byte_abi.py",
        "object_symbols.py", "object_structure.py", "artifact_publication.py")))
    directory = Path(__file__).parent
    return tuple((name, sha256((directory / name).read_bytes()).hexdigest())
                 for name in files)


def _implementation_identity():
    return sha256(json.dumps(dict(_declared_source_identity()),
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def emit_program_aarch64_direct(program, *, target=TARGET, machine_plan=None,
                                 foreign_buffer_exports=()):
    """Reverify primitive main Core and directly encode an AAPCS64 ELF object."""
    from .hia_program import VerifiedProgram, verify_program
    from .object_symbols import inspect_object_symbols
    from .hia_native_aarch64_byte_abi import PROFILE as BYTE_PROFILE, normalize_exports
    if target != TARGET:
        _reject("this explicit backend requires the Linux AArch64 LP64 target", "E_HIA_PROGRAM_TARGET")
    if not isinstance(program, VerifiedProgram):
        _reject("an immutable VerifiedProgram is required")
    if program.structured_bytes is not None:
        _reject("this profile requires explicit primitive Core; nominal lowering is a separate owner")
    source_identity = _declared_source_identity()
    before = sha256(json.dumps(dict(source_identity), sort_keys=True,
                              separators=(",", ":")).encode()).hexdigest()
    checked = verify_program(program)
    if (checked.canonical_bytes != program.canonical_bytes
            or checked.input_sha256 != program.input_sha256):
        _reject("verified Core identity changed", "E_HIA_PROGRAM_ORIGIN")
    plan, plan_bytes, plan_sha256 = None, None, None
    if machine_plan is not None:
        from .hia_machine_plan_aarch64 import validate_plan
        plan, plan_bytes = validate_plan(checked, machine_plan)
        plan_sha256 = sha256(plan_bytes).hexdigest()
    byte_exports = normalize_exports(foreign_buffer_exports, checked)
    emitter = _Emitter(checked.as_dict(), checked.scalar_entrypoints, byte_exports, plan)
    text, obj = emitter.render()
    if len(obj) > MAX_ARTIFACT_BYTES:
        _reject("AArch64 object exceeds the retained artifact bound")
    exports = tuple(sorted(emitter.exports))
    inventory = inspect_object_symbols(obj, "ELF64", 183)
    if (inventory.get("defined") != frozenset(exports)
            or not inventory.get("undefined", frozenset()) <= IMPORTS):
        _reject("AArch64 object import/export inventory differs from the closed ABI")
    layout_bytes = None if plan is None else emitter.layout(text, obj, checked.sha256, plan_sha256)
    if _declared_source_identity() != source_identity:
        _reject("declared verifier/emitter source changed during emission", "E_HIA_PROGRAM_STALE")
    return HIAProgramAArch64Machine(obj, text, sha256(obj).hexdigest(), checked.sha256,
        before, exports, BYTE_PROFILE if byte_exports else PROFILE, target,
        checked.input_sha256, tuple(emitter.frames), machine_plan_sha256=plan_sha256,
        foreign_buffer_exports=byte_exports, source_identity=source_identity,
        machine_plan_bytes=plan_bytes, machine_layout_bytes=layout_bytes)


def compile_program_aarch64_direct(image, *, program, output, kind="object", target=TARGET):
    """Reverify the exact Core/image and publish a new relocatable A64 object.

    This profile does not link or execute an image. Local publication retains
    the package's existing exact-byte, no-replace publication owner.
    """
    import os
    from pathlib import Path
    import tempfile
    from .artifact_publication import publish_verified, verify_published, withdraw_own_link
    from .object_symbols import inspect_object_symbols
    if target != TARGET or kind != "object":
        _reject("direct AArch64 publication requires --kind object and the Linux AArch64 target",
                "E_HIA_PROGRAM_TARGET")
    if type(image) is not HIAProgramAArch64Machine or image.target != target:
        _reject("an exact AArch64 machine image is required", "E_HIA_PROGRAM_ORIGIN")
    plan = None
    if image.machine_plan_bytes is not None:
        from .hia_machine_plan_aarch64 import captured_plan
        plan = captured_plan(image.machine_plan_bytes, image.machine_plan_sha256)
    if image != emit_program_aarch64_direct(program, target=target, machine_plan=plan,
                                          foreign_buffer_exports=image.foreign_buffer_exports):
        _reject("machine image differs from independently reverified Core", "E_HIA_PROGRAM_ORIGIN")
    destination = Path(os.path.abspath(output))
    if (destination.exists() or destination.is_symlink() or not destination.parent.is_dir()
            or destination.parent.resolve() != destination.parent):
        _reject("a new output path with an ordinary existing parent is required")
    inventory = inspect_object_symbols(image.object_bytes, "ELF64", 183)
    if (inventory["defined"] != frozenset(image.exports)
            or not inventory["undefined"] <= IMPORTS):
        _reject("AArch64 public ABI inventory changed", "E_HIA_PROGRAM_ORIGIN")

    def recheck():
        if _implementation_identity() != image.implementation_sha256:
            _reject("declared verifier/emitter source changed during publication", "E_HIA_PROGRAM_STALE")

    with tempfile.TemporaryDirectory(prefix=".hia-aarch64-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "program.o"
        with stage.open("xb") as stream:
            stream.write(image.object_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        recheck()
        publication = publish_verified(stage, destination, image.object_bytes)
        try:
            recheck()
            verify_published(stage, destination, image.object_bytes)
        except BaseException:
            withdraw_own_link(stage, destination)
            raise
    receipt = {
        "schema": "hepta.hia.program.direct-native.v1",
        "ok": True, "status": "native_emitted_not_executed",
        "profile": image.profile, "target": image.target, "kind": "object",
        "output": str(destination), "artifact_bytes": publication["bytes"],
        "artifact_sha256": publication["sha256"], "object_sha256": image.sha256,
        "machine_text_sha256": sha256(image.text_bytes).hexdigest(),
        "machine_text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "implementation_sha256": image.implementation_sha256,
        "source_identity": dict(image.source_identity),
        "source_identity_scope": image.source_identity_scope,
        "exports": list(image.exports), "function_frames": dict(image.function_frames),
        "foreign_buffer_exports": [[name, extent] for name, extent in image.foreign_buffer_exports],
        "binary_inventory": {key: sorted(value) for key, value in inventory.items()},
        "supported_core_schemas": sorted(CORE_SCHEMAS),
        "supported_opcodes": sorted(SUPPORTED_OPCODES),
        "external_abi": ("AAPCS64 scalar C functions and explicit synchronous borrowed-byte functions; "
                         "borrowed calls return (ABI status << 32) | Core u32 status"
                         if image.foreign_buffer_exports else
                         "AAPCS64 scalar C functions; resources and multiple results are internal"),
        "toolchain": None, "flags": [],
        "runtime_assumptions": [
            "Linux AArch64 LP64 and the scalar AAPCS64 C ABI",
            "allocator, memory and abort imports obey their declared C semantics",
            "linker, loader, libc and physical hardware remain separate execution owners",
            "local exact-byte publication is a point-in-time check, not a later execution receipt",
        ] + ([
            "borrowed pointers name live correctly sized caller allocations for the entire synchronous call",
            "mutable ranges are exclusive and readonly ranges are not concurrently mutated",
            "numeric pointer guards do not establish provenance, liveness, termination or a native quota",
        ] if image.foreign_buffer_exports else []),
        "claims": {
            "standalone_core_reverified": True, "direct_machine_code": True,
            "llvm_ir_used": False, "llvm_codegen_used": False, "assembler_used": False,
            "source_ast_required": False, "rust_reference_required": False,
            "rust_codegen_used": False, "c_codegen_used": False, "fallback_used": False,
            "external_linker_used": False, "native_execution_qualified": False,
            "backend_refinement_proved": False, "whole_language_soundness_proved": False,
            "self_hosted": False, "final_loaded_image_validated": False,
            "foreign_buffer_entrypoints_exposed": bool(image.foreign_buffer_exports),
        },
    }
    if image.machine_plan_bytes is not None:
        from .hia_machine_plan_aarch64 import preservation_checks
        receipt.update(machine_plan=plan, machine_plan_sha256=image.machine_plan_sha256,
                       machine_plan_preservation_checks=preservation_checks(),
                       machine_layout=json.loads(image.machine_layout_bytes))
    return receipt


def build_program_aarch64_direct(document, output, *, kind="object", target=TARGET,
                                 foreign_buffer_exports=(), machine_plan=None):
    """Build the explicitly selected hosted AArch64 object profile."""
    # Refuse unsupported profile combinations before parsing or publishing input.
    if target != TARGET or kind != "object":
        _reject("direct AArch64 publication requires --kind object and the Linux AArch64 target",
                "E_HIA_PROGRAM_TARGET")
    _reject_native_helper_selections()
    from .hia_program import verify_program
    program = verify_program(document)
    image = emit_program_aarch64_direct(program, target=target,
                                       foreign_buffer_exports=foreign_buffer_exports,
                                       machine_plan=machine_plan)
    return compile_program_aarch64_direct(image, program=program, output=output, kind=kind, target=target)

