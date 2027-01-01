"""Explicit hosted v9 NEON object profile for Android arm64-v8a and macOS arm64.

Only the standalone six-block scan idiom is legal. The general v1-v8
AArch64 backend and scalar platform entrypoints have their own gates.
The consumer must check ASIMD on the actual target before execution.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_machine_aarch64_elf import write_elf_object
from .hia_machine_aarch64_macho import write_macho_object
from .hia_native_aarch64_byte_abi import normalize_exports
from .hia_program import VerifiedProgram, verify_program
from .hia_program_aarch64_direct import _declared_source_identity
from .hia_scan_neon import encode
from .hia_scan_shape import classify, need


ANDROID = "aarch64-linux-android"
MACOS = "arm64-apple-macos"
PROFILE = "hepta.hia.program.direct-aarch64-scan-neon.v1"
# Complete reviewed LF and starts bodies, with 1 MiB bounds.
TEMPLATES = {
    True: (300, "b1c3a94c5f78615e365b4b3e69f55fa135d9796311e9f1fc534588c0a870232a"),
    False: (308, "0180de31d8f72f790067cfb2a24c8d18c66dce2637cbf2ecbeb9ba51ec3e184d"),
}


def _hash(raw):
    return sha256(raw).hexdigest()


def _identity():
    rows = dict(_declared_source_identity())
    for name in ("hia_machine_aarch64_macho.py", "hia_scan_shape.py", "hia_scan_neon.py",
                 "hia_scan_aarch64.py"):
        rows[name] = _hash(Path(__file__).with_name(name).read_bytes())
    return _hash(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def verify_body(body, scan):
    """Check fields by decoding them, then match all remaining bits."""
    extent, byte = scan.extent, scan.equal_byte
    need(type(extent) is int and 0 < extent <= 1 << 20, "bounded AArch64 extent")
    need(byte is None or type(byte) is int and 0 <= byte <= 255, "scan byte")
    length, golden = TEMPLATES[byte is not None]
    variable = extent != 1 << 20
    need(type(body) is bytes and len(body) == length + 8*variable, "AArch64 body size")
    words = list(struct.unpack("<" + "I" * (len(body)//4), body))
    if variable:
        lo, hi, cmp = words[2:5]
        need(lo & 0xffe0001f == 0xd2800003 and hi & 0xffe0001f == 0xf2a00003
             and cmp == 0xeb03003f, "MOVZ/MOVK/CMP")
        need((lo >> 5 & 65535) + ((hi >> 5 & 65535) << 16) == extent, "AArch64 extent operand")
        words[2:5] = [0xf144003f]
    if byte is not None:
        vector, tail = words[8], words[-13]
        need(vector & ~0x703e0 == 0x4f00e418 and tail & ~0x3fc00 == 0x7100009f,
             "MOVI and tail CMP")
        need(((vector >> 16 & 7) << 5 | (vector >> 5 & 31)) == byte == (tail >> 10 & 255),
             "literal on both vector and tail")
        words[8], words[-13] = 0x4f00e558, 0x7100289f
    need(_hash(struct.pack("<" + "I"*len(words), *words)) == golden, "AArch64 template mismatch")
    for value in range(256):
        for carry in (0, 1):
            if byte is None:
                word = (~(value & ~(value*2 + carry)) >> 7) & 1
                scalar = (value & 192) != 128
                vector = (value if value < 128 else value-256) > -65
            else:
                x = value ^ byte
                word = (~(((x & 127) + 127) | x) >> 7) & 1
                scalar = vector = value == byte
            need(word == scalar == vector, "AArch64 predicate")
    # 16 packed word hits per byte, 8 lanes reduced by multiplication.
    # A vector byte increases by at most one for each of 255 batches.
    # UADALP lanes reach at most 16*255, ADDV yields at most 128*255.
    need(16*8 < 256 and 128*255 < 65536 and extent < 1 << 32, "accumulator bounds")


@dataclass(frozen=True)
class Object:
    data: bytes
    functions: tuple[tuple[str, bytes], ...]
    manifest: bytes


def emit_scan_object(program, *, target, foreign_buffer_exports):
    """Reverify every input and bind exact code and source hashes to the object."""
    need(type(target) is str and target in (ANDROID, MACOS), "explicit Android or macOS AArch64")
    need(type(program) is VerifiedProgram, "immutable verified Core")
    identity = _identity()
    checked = verify_program(program)
    need(program.canonical_bytes == checked.canonical_bytes and program.input_sha256 == checked.input_sha256,
         "changed verified Core")
    exports = normalize_exports(foreign_buffer_exports, checked)
    symbols, functions, reports = [], [], []
    code = b""
    for scan in classify(checked, exports):
        need(re.fullmatch(r"count_[a-zA-Z0-9_]{1,90}", scan.name), "closed count_ symbol namespace")
        body = encode(scan)
        verify_body(body, scan)
        symbols.append(dict(name=scan.name, offset=len(code), size=len(body), **{"global": True}))
        reports.append(dict(name=scan.name, extent=scan.extent, equal_byte=scan.equal_byte,
                            offset=len(code), bytes=len(body), sha256=_hash(body), predicate_cases=512))
        functions.append((scan.name, body))
        code += body
    if target == ANDROID:
        data = write_elf_object(code, symbols, [])
        from .object_symbols import inspect_object_symbols
        inventory = inspect_object_symbols(data, "ELF64", 183)
        need(inventory["defined"] == frozenset(dict(exports)) and not inventory["undefined"], "ELF inventory")
    else:
        data = write_macho_object(code, symbols, [], platform="macos")
        header = struct.unpack_from("<8I", data)
        need(header[:5] == (0xfeedfacf, 0x0100000c, 0, 1, 4), "Mach-O arm64 object")
        sym, size, offset, count, strings, end = struct.unpack_from("<6I", data, 32+152+24)
        need((sym, size, count, strings+end) == (2, 24, len(exports), len(data)), "Mach-O symbols")
        for i, row in enumerate(sorted(symbols, key=lambda r: r["name"])):
            index, flags, sect, desc, value = struct.unpack_from("<IBBHQ", data, offset+16*i)
            need((flags, sect, desc, value) == (15, 1, 0, row["offset"]) and index < end and
                 data[strings+index:].startswith(b"_" + row["name"].encode() + b"\0"), "Mach-O definition")
    need(data.count(code) == 1 and _identity() == identity, "changed source or text")
    record = dict(schema=PROFILE, target=target, required_isa="ASIMD", core_sha256=checked.sha256,
                  input_sha256=checked.input_sha256, implementation_sha256=identity,
                  object_sha256=_hash(data), text_sha256=_hash(code), functions=reports,
                  backend_refinement_proved=False, native_execution_qualified=False)
    return Object(data, tuple(functions), json.dumps(record, sort_keys=True, separators=(",", ":")).encode())


def publish_scan_object(image, *, program, output, target, foreign_buffer_exports):
    """No-replace local object publication. No linking or execution is implied."""
    need(type(image) is Object and type(image.data) is bytes and type(image.manifest) is bytes,
         "exact scan image")
    fresh = emit_scan_object(program, target=target, foreign_buffer_exports=foreign_buffer_exports)
    need(image == fresh, "changed scan image")
    path = Path(output).absolute()
    need(path.parent.resolve() == path.parent and path.parent.is_dir(), "ordinary output parent")
    report = json.loads(fresh.manifest)
    with tempfile.TemporaryDirectory(prefix=".hia-neon-", dir=path.parent) as directory:
        stage = Path(directory) / "scan.o"
        stage.write_bytes(fresh.data)
        publish_verified(stage, path, fresh.data)
        try:
            need(report["implementation_sha256"] == _identity(), "changed source after publication")
            verify_published(stage, path, fresh.data)
        except BaseException:
            withdraw_own_link(stage, path)
            raise
    return report
