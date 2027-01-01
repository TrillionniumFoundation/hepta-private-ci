"""Explicit hosted Core v9 AAPCS64 borrowed-buffer ELF producer.

Reuse the ordinary primitive verifier, direct instruction encoder, private
call convention, public loan wrappers and object writer. This profile has
no owner selection, fallback, link or execute operation.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from . import hia_program_aarch64_direct as base
from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_native_aarch64_byte_abi import normalize_exports
from .hia_opcodes import WORD_LOADS, WORD_STORES, WORD_MEMORY
from .hia_program import VerifiedProgram, verify_program
from .object_symbols import inspect_object_symbols


PROFILE = "hepta.hia.program.direct-aarch64-borrowed-v9.v1"
ANDROID = "aarch64-linux-android"
TYPES = frozenset({"readbuf", "mutbuf", "bool", "usize", "u8", "u16", "u32", "u64"})
OPS = frozenset({
    "const", "int.cast", "select", "bool.not", "bool.and", "bool.or",
    "bit.and", "bit.or", "bit.xor", "bit.not",
    "compare.eq", "compare.ne", "compare.lt", "compare.le", "compare.gt", "compare.ge",
    "int.add.checked", "int.sub.checked", "int.mul.checked", "int.add.wrap", "int.sub.wrap",
    "int.mul.wrap", "int.shl.checked", "int.shr.checked",
    "buffer.len", "buffer.load", "buffer.store", "buffer.fill", "buffer.fill_range", "call",
})
WORDS = frozenset({"buffer.load.u64.le", "buffer.load.u64.be", "buffer.store.u64.le", "buffer.store.u64.be"})


def need(valid, message):
    if not valid:
        base._reject(message, "E_HIA_AARCH64_V9")


def digest(data):
    return sha256(data).hexdigest()


def _identity():
    files = dict(base._declared_source_identity())
    for name in ("hia_v9_aarch64.py", "hia_opcodes.py"):
        files[name] = digest(Path(__file__).with_name(name).read_bytes())
    return digest(json.dumps(files, sort_keys=True, separators=(",", ":")).encode())


@dataclass(frozen=True)
class Image:
    object_bytes: bytes
    text_bytes: bytes
    manifest: bytes


class _WordFunction(base._Function):
    def operation(self, ins):
        kind, args = ins["op"], ins["args"]
        if kind not in WORDS:
            return super().operation(ins)
        # Unsigned offset <= length, then length - offset >= 8. No
        # overflowing offset + 8, pointer arithmetic or partial access
        # occurs before both checks. The wrapper checked the full range.
        c = self.c
        self.load(args[0], "x2", 1)
        self.load(args[1], "x10")
        c.cmp("x10", "x2")
        self.fail_if("a")
        c.sub("x2", "x10")
        self.compare_imm("x2", 8)
        self.fail_if("b")
        self.load(args[0])
        c.add("x9", "x10")
        if kind in WORD_LOADS:
            c.load("x9", "x9")
            if WORD_LOADS[kind] == "big":
                c.reverse64("x9")
            self.store(ins["out"][0]["name"])
        else:
            self.load(args[2], "x10")
            if WORD_STORES[kind] == "big":
                c.reverse64("x10")
            c.store("x9", 0, "x10")


def _inventory(document):
    need(document["schema"] == "hepta.hia.program.v9" and "exports" not in document,
         "primitive Core v9 with separate borrowed exports")
    need(WORDS == WORD_MEMORY and OPS <= base.SUPPORTED_OPCODES and
         WORD_LOADS == {"buffer.load.u64.le": "little", "buffer.load.u64.be": "big"} and
         WORD_STORES == {"buffer.store.u64.le": "little", "buffer.store.u64.be": "big"},
         "unreviewed opcode inventory")
    counts = Counter()
    for fn in document["functions"]:
        types = [p["type"] for p in fn["params"]] + fn["returns"]
        for block in fn["blocks"]:
            need(block["term"]["op"] in ("jump", "branch", "ret", "trap"), "unreviewed terminator")
            types.extend(p["type"] for p in block["params"])
            for ins in block["ops"]:
                need(ins["op"] in OPS or ins["op"] in WORDS, "unreviewed operation " + ins["op"])
                types.extend(p["type"] for p in ins["out"])
                counts[ins["op"]] += 1
        need(set(types) <= TYPES, "unsigned scalars and non-owning buffers only")
    return dict(counts)


def emit_v9_object(program, *, target, foreign_buffer_exports):
    """Emit only explicitly selected borrowed exports of an admitted v9 program."""
    need(type(target) is str and target in (ANDROID, base.TARGET), "explicit little-endian ELF target")
    need(type(program) is VerifiedProgram and program.structured_bytes is None, "immutable primitive Core")
    identity = _identity()
    checked = verify_program(program)
    need(checked.canonical_bytes == program.canonical_bytes and
         checked.input_sha256 == program.input_sha256, "changed verified Core")
    loans = normalize_exports(foreign_buffer_exports, checked)
    need(1 <= len(loans) <= 128, "explicit bounded borrowed export list")
    if target == ANDROID:
        for name, _ in loans:
            need(name not in {"JNI_OnLoad", "JNI_OnUnload", "ANativeActivity_onCreate"} and
                 not name.startswith("Java_"), "borrowed buffers cannot implement a JNI or activity callback")
    document = checked.as_dict()
    counts = _inventory(document)
    emitter = base._Emitter(document, frozenset(), loans)
    for fn in emitter.ordered_functions():
        emitter.align_function()
        _WordFunction(emitter, fn, emitter.indices[fn["name"]]).render()
    for fn in emitter.ordered_functions():
        if fn["name"] in emitter.foreign_buffer_exports:
            emitter.align_function()
            emitter.wrapper(fn)
    text, calls = emitter.c.finalize()
    need(len(text) <= base.MAX_TEXT_BYTES and tuple(sorted(emitter.exports)) == tuple(dict(loans)),
         "text budget or wrong export surface")
    obj = base.write_elf_object(text, emitter.symbols, calls)
    symbols = inspect_object_symbols(obj, "ELF64", 183)
    imports = symbols["undefined"]
    need(symbols["defined"] == frozenset(emitter.exports) and imports <= {"abort", "memset"} and
         len(obj) <= base.MAX_ARTIFACT_BYTES and obj.count(text) == 1, "closed ELF ABI")
    need(_identity() == identity, "source changed during emission")
    report = dict(profile=PROFILE, target=target, foreign_buffer_exports=loans,
                  imports=sorted(imports), core_sha256=checked.sha256, input_sha256=checked.input_sha256,
                  implementation_sha256=identity, text_sha256=digest(text), object_sha256=digest(obj),
                  text_bytes=len(text), object_bytes=len(obj), symbols=emitter.symbols, calls=calls,
                  opcodes=counts, frames=emitter.frames, backend_refinement_proved=False,
                  native_execution_qualified=False)
    return Image(obj, text, json.dumps(report, sort_keys=True, separators=(",", ":")).encode())


def publish_v9_object(image, *, program, output, target, foreign_buffer_exports):
    """Re-emit before no-replace publication and revalidate the published bytes."""
    need(type(image) is Image and all(type(x) is bytes for x in
         (image.object_bytes, image.text_bytes, image.manifest)), "immutable AArch64 image")
    fresh = emit_v9_object(program, target=target, foreign_buffer_exports=foreign_buffer_exports)
    need(image == fresh, "changed object, code or receipt")
    path = Path(output).absolute()
    need(path.parent.is_dir() and path.parent.resolve() == path.parent, "ordinary output parent")
    receipt = json.loads(fresh.manifest)
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        stage = Path(work) / "program.o"
        stage.write_bytes(fresh.object_bytes)
        publish_verified(stage, path, fresh.object_bytes)
        try:
            need(_identity() == receipt["implementation_sha256"], "source changed at publication")
            verify_published(stage, path, fresh.object_bytes)
        except BaseException:
            withdraw_own_link(stage, path)
            raise
    return receipt
