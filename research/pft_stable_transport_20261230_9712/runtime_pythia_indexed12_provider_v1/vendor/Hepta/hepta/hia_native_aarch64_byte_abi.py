"""Explicit synchronous borrowed-byte boundary for the direct AArch64 backend.

This hosted reference profile emits A64 instructions directly. Caller allocations
must be live and correctly sized; numeric guards cannot authenticate arbitrary
native pointers. Core still owns type, effect, alias and loan-lifetime admission.
No foreign owner or loan can escape through this public ABI.
"""
from __future__ import annotations

PROFILE = "hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1"
MAX_EXTENT = 1 << 20
MAX_RANGES = 8
ABI_OK, ABI_EXTENT, ABI_NULL, ABI_ADDRESS, ABI_ALIAS = range(5)
LOANS = frozenset({"readbuf", "mutbuf"})


def normalize_exports(exports, program):
    """Validate an immutable opt-in manifest without extending scalar contracts.

    Existing verified Core loops and internal calls remain admitted. This ABI
    makes no termination or native quota claim.
    """
    from .hia_program import SCALARS
    from .hia_program_aarch64_direct import IMPORTS, _LOADER_HOOKS, _reject

    if type(exports) is not tuple or len(exports) > 128:
        _reject("borrowed-byte exports require a bounded immutable tuple", "E_HIA_BYTE_ABI")
    if not exports:
        return ()
    document = program.as_dict()
    if program.structured_bytes is not None or "exports" in document:
        _reject("borrowed-byte profile cannot extend a nominal/scalar export contract", "E_HIA_BYTE_ABI")
    functions = {fn["name"]: fn for fn in document["functions"]}
    names, checked = set(), []
    for pair in exports:
        if (type(pair) is not tuple or len(pair) != 2
                or type(pair[0]) is not str or type(pair[1]) is not int
                or not 1 <= pair[1] <= MAX_EXTENT or pair[0] in names):
            _reject("invalid or duplicate borrowed-byte export", "E_HIA_BYTE_ABI")
        name, extent = pair
        if name in IMPORTS or name in _LOADER_HOOKS or name.startswith("__hia_"):
            _reject("borrowed-byte export conflicts with the closed native ABI", "E_HIA_BYTE_ABI")
        fn = functions.get(name)
        if fn is None:
            _reject("borrowed-byte export names a missing function", "E_HIA_BYTE_ABI")
        loans = [param for param in fn["params"] if param["type"] in LOANS]
        if (not 1 <= len(loans) <= MAX_RANGES or fn["returns"] != ["u32"]
                or any(param["type"] not in (SCALARS - {"unit"}) | LOANS
                       for param in fn["params"])):
            _reject("borrowed-byte export requires loans, scalars and one u32 result", "E_HIA_BYTE_ABI")
        names.add(name)
        checked.append((name, extent))
    return tuple(sorted(checked))


def emit_wrapper(emitter, fn, extent):
    """Emit AAPCS64 guards, then pack ABI status / Core u32 result in x0.

    Each loan expands in place to (pointer, uint64 length). Save every incoming
    word before using scratch registers, including arguments beyond x0-x7.
    Rejection never enters Core or reads or writes caller allocations.
    """
    from .hia_program_aarch64_direct import MAX_FRAME_BYTES, _normalize, _prologue, _reject

    words, ranges = [], []
    for param in fn["params"]:
        typ = param["type"]
        if typ in LOANS:
            ranges.append((len(words), typ == "mutbuf"))
            words.extend(("u64", "u64"))
        else:
            words.append(typ)
    frame = ((len(words) + 1) * 8 + 15) & -16
    if frame > MAX_FRAME_BYTES:
        _reject("borrowed-byte wrapper exceeds the stack budget", "E_HIA_PROGRAM_LIMIT")
    code = emitter.c
    begin = len(code.data)
    _prologue(code, frame)
    input_slot, result_slot = -frame, -8
    for index, typ in enumerate(words):
        if index < 8:
            code.mov_rr("x9", "x" + str(index))
        else:
            code.load("x9", "x29", 16 + 8 * (index - 8))
        _normalize(code, "x9", typ)
        code.store("x29", input_slot + 8 * index, "x9")
    failures = {status: emitter.label("byte_abi_reject_" + str(status))
                for status in (ABI_EXTENT, ABI_NULL, ABI_ADDRESS, ABI_ALIAS)}

    def load(word, register):
        code.load(register, "x29", input_slot + word * 8)

    for word, _mutable in ranges:
        load(word + 1, "x10")
        code.mov_imm("x11", extent)
        code.cmp("x10", "x11")
        code.jcc("a", failures[ABI_EXTENT])
        load(word, "x9")
        admitted_empty = emitter.label("byte_abi_range")
        code.test("x10", "x10")
        code.jcc("e", admitted_empty)
        code.test("x9", "x9")
        code.jcc("e", failures[ABI_NULL])
        code.add("x9", "x10")
        # A64Code maps this abstract carry condition to ADDS/CS, not SUBS/CC.
        code.jcc("b", failures[ABI_ADDRESS])
        code.label(admitted_empty)
    for index, (left, left_mutable) in enumerate(ranges):
        for right, right_mutable in ranges[index + 1:]:
            if not (left_mutable or right_mutable):
                continue
            separate = emitter.label("byte_abi_disjoint")
            load(left + 1, "x10")
            code.test("x10", "x10")
            code.jcc("e", separate)
            load(right + 1, "x11")
            code.test("x11", "x11")
            code.jcc("e", separate)
            load(left, "x9")
            code.add("x9", "x10")
            load(right, "x10")
            code.cmp("x9", "x10")
            code.jcc("be", separate)
            code.add("x10", "x11")
            load(left, "x9")
            code.cmp("x10", "x9")
            code.jcc("be", separate)
            code.jmp(failures[ABI_ALIAS])
            code.label(separate)
    code.lea("x0", "x29", input_slot)
    code.lea("x1", "x29", result_slot)
    code.call(emitter.function_symbol(fn["name"]))
    code.load("x0", "x29", result_slot)
    _normalize(code, "x0", "u32")
    code.leave()
    code.ret()
    for status, label in failures.items():
        code.label(label)
        code.mov_imm("x0", status << 32)
        code.leave()
        code.ret()
    emitter.symbols.append({"name": fn["name"], "offset": begin,
                            "size": len(code.data) - begin, "global": True})
    emitter.exports.append(fn["name"])

