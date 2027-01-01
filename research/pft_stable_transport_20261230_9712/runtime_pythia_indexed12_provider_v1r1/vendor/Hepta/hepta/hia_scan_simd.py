"""Opt-in Linux x86-64 SIMD scan profile and closed text verifier.

The encoder is a separate producer. The verifier admits only the six
studied instruction templates with three checked operand fields. This
is a finite specialization, not a general machine-refinement proof.
"""
from hashlib import sha256
import os
from pathlib import Path
import struct

from .hia_scan_shape import classify, need, witness


PROFILE = "hepta.hia.program.direct-linux-x86_64-scan-simd.v1"
FLAGS = {
    "sse2": {"sse2"},
    "avx2": {"sse2", "xsave", "avx", "avx2"},
    "avx512": {"sse2", "xsave", "avx", "avx2", "avx512f", "avx512bw", "popcnt"},
}
# Full function hashes for a 1 MiB extent, equality with 10 or UTF-8 starts.
# Includes all branches, ABI errors, loads, register choices and returns.
TEMPLATES = {
    ("sse2", True): (396, "bcad38370862321bf66e2252ed882f0c2757c6e4e07bbdb3f9c22c4755945b36"),
    ("sse2", False): (405, "ed91e80048b6d4e7b9ffbbc6063e0f7168141322c755f82c65fff4890f8475f6"),
    ("avx2", True): (341, "73b066b95407a18b101f2fb761628a5d41c01f596297c988e8bf7e17a421bb9c"),
    ("avx2", False): (350, "4a3be71b0d10c882b3b78346c9bb06ee6cb77b965bfcdb45824f2a2dcd6cc18a"),
    ("avx512", True): (234, "51f445ae23931ea35a1f6724de2d45fffd44f36678fcab97b6e50d21a48691c9"),
    ("avx512", False): (245, "3acfbf3217d513896100ed07c641a569b670898fa01867e0c89468ba6aafed1a"),
}


def check_flags(isa, records, affinity):
    need(type(isa) is str and isa in FLAGS, "explicit SSE2, AVX2 or AVX-512BW selection")
    need(records and affinity and set(affinity) <= set(records), "complete online CPU inventory")
    need(all(FLAGS[isa] <= flags for flags in records.values()), "ISA unavailable on an online CPU")


def require_host(isa):
    """Linux exposes AVX only with OS-enabled XSAVE state. Reject mixed online sets."""
    from .hia_program_native import _host
    host = _host()
    need(host["system"] == "Linux" and host["machine"] == "x86_64" and host["byteorder"] == "little"
         and all(host[k] == 64 for k in ("pointer_bits", "long_bits", "size_t_bits")), "Linux x86-64 LP64")
    records = {}
    for section in Path("/proc/cpuinfo").read_text(encoding="ascii").strip().split("\n\n"):
        row = {}
        for line in section.splitlines():
            field, _, value = line.partition(":")
            if field.strip() in ("processor", "flags"):
                need(field.strip() not in row, "duplicate CPU field")
                row[field.strip()] = value.strip()
        need(row.get("processor", "").isdigit() and row.get("flags"), "missing CPU metadata")
        cpu = int(row["processor"])
        need(cpu not in records, "duplicate CPU")
        records[cpu] = frozenset(row["flags"].split())
    check_flags(isa, records, os.sched_getaffinity(0))


def implementation_hash(base_digest, isa):
    require_host(isa)
    h = sha256((base_digest + "\0" + PROFILE + "\0" + isa).encode())
    for name in ("hia_scan_shape.py", "hia_scan_encoding.py", "hia_scan_simd.py"):
        h.update(b"\0" + name.encode() + b"\0" + Path(__file__).with_name(name).read_bytes())
    return h.hexdigest()


def verify_body(data, scan, isa):
    byte = scan.equal_byte
    length, trusted = TEMPLATES[isa, byte is not None]
    need(type(data) is bytes and len(data) == length, "function length")
    normalized = bytearray(data)
    need(int.from_bytes(data[9:13], "little") == scan.extent, "ABI extent operand")
    normalized[9:13] = (1 << 20).to_bytes(4, "little")
    if byte is not None:
        need(data[63:67] == bytes([byte])*4, "vector equality operand")
        # CMP EDX, sign-extended imm8 for 0..127. CMP DL, imm8 for
        # 128..255. EDX is zero-extended by the checked scalar tail load.
        opcode = 0x83 if byte < 128 else 0x80
        need(data[-57:-54] == bytes([opcode, 0xfa, byte]), "tail equality operand")
        normalized[63:67] = bytes([10])*4
        normalized[-57:-54] = bytes([0x83, 0xfa, 10])
    need(sha256(normalized).hexdigest() == trusted, "instruction template mismatch")


def emit(checked, exports, isa, identity):
    from .hia_machine_elf import write_elf_object
    from .hia_program_native import HIAProgramMachine, TARGET, _inspect_object
    from .hia_scan_encoding import encode
    scans = classify(checked, exports)
    symbols, text = [], b""
    for scan in scans:
        witness(scan, isa)
        body = encode(scan, isa)
        verify_body(body, scan, isa)
        text += b"\x90" * (-len(text) % 64)
        symbols.append({"name": scan.name, "offset": len(text), "size": len(body), "global": True})
        text += body
    obj = write_elf_object(text, symbols, [], text_alignment=64)
    names = tuple(name for name, _ in exports)
    need(not _inspect_object(obj, names)["undefined"], "no object imports")
    image = HIAProgramMachine(obj, text, sha256(obj).hexdigest(), checked.sha256, identity, names,
                              PROFILE + "." + isa, TARGET, checked.input_sha256,
                              tuple((s.name, 0) for s in scans), None, exports)
    inspect_image(obj, image, checked, isa, "object")
    return image


def inspect_image(data, image, checked, isa, kind):
    """Bind every symbol's actual bytes to its Core predicate, including after linking."""
    require_host(isa)
    need(image.profile == PROFILE + "." + isa and image.core_sha256 == checked.sha256, "profile binding")
    scans = classify(checked, image.foreign_buffer_exports)
    shared = kind == "shared"
    need(type(data) is bytes and 64 <= len(data) <= 1 << 24, "bounded ELF")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    ident, typ, machine, _, _, phoff, shoff, _, _, phsize, phnum, shsize, shnum, _ = header
    need(ident[:7] == b"\x7fELF\x02\x01\x01" and typ == (3 if shared else 1) and machine == 62,
         "x86-64 ELF")
    need(shsize == 64 and 1 <= shnum <= 128 and shoff + shsize*shnum <= len(data), "ELF sections")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff+i*64) for i in range(shnum)]
    need(not any(s[1] in (4, 9) and s[5] for s in sections), "relocation-free scan")
    indexes = [i for i, row in enumerate(sections) if row[2] & 4]
    need(len(indexes) == 1, "single executable section")
    text_id = indexes[0]
    _, section_type, flags, addr, offset, size, *_ = sections[text_id]
    need(section_type == 1 and flags == 6 and size == len(image.text_bytes)
         and data[offset:offset+size] == image.text_bytes, "complete executable section")
    if shared:
        need(phsize == 56 and 1 <= phnum <= 32 and phoff + 56*phnum <= len(data), "program headers")
        ph = [struct.unpack_from("<IIQQQQQQ", data, phoff+56*i) for i in range(phnum)]
        rx = [seg for seg in ph if seg[0] == 1 and seg[1] & 1]
        need(len(rx) == 1 and rx[0][1:4] == (5, offset, addr) and rx[0][5:7] == (size, size),
             "exact executable loader mapping")
    tables = [row for row in sections if row[1] == (11 if shared else 2)]
    need(len(tables) == 1, "symbol table")
    _, _, _, _, at, length, link, _, _, stride = tables[0]
    need(link < shnum and sections[link][1] == 3 and stride == 24 and length % 24 == 0
         and length <= 24*128 and at + length <= len(data), "symbol bounds")
    begin, extent = sections[link][4:6]
    need(begin + extent <= len(data), "string table")
    strings = data[begin:begin+extent]
    entries = {}
    for pos in range(at+24, at+length, 24):
        name, info, visibility, index, value, count = struct.unpack_from("<IBBHQQ", data, pos)
        if not shared and info == 3 and index == text_id:  # local section symbol
            continue
        end = strings.find(b"\0", name)
        need(info == 0x12 and visibility == 0 and index == text_id and end > name, "public text only")
        key = strings[name:end].decode("ascii")
        need(key not in entries, "unique symbol")
        entries[key] = (value-addr, count)
    need(set(entries) == set(image.exports), "complete scan exports")
    end = 0
    results = []
    for scan in scans:
        start, count = entries[scan.name]
        need(start == (end+63) & -64 and start+count <= size and
             data[offset+end:offset+start] == b"\x90" * (start-end), "body layout")
        body = data[offset+start:offset+start+count]
        verify_body(body, scan, isa)
        results.append(dict(witness(scan, isa), text_sha256=sha256(body).hexdigest(), text_bytes=count))
        end = start + count
    need(end == size, "no unaccounted text")
    return {"isa": isa, "required_flags": sorted(FLAGS[isa]), "scans": results,
            "scope": "exact predicate shape, byte identities, instruction templates and ELF text",
            "universal_refinement_proved": False}


def emit_checked(program, exports, isa, plan):
    """Called inside the direct backend's existing owner selection scopes."""
    from .hia_machine_x64 import native_implementation_identity
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_program import VerifiedProgram, verify_program
    from .hia_program_native import _implementation_hash
    from .hia_native_byte_abi import normalize_exports
    need(plan is None, "SIMD is not a scalar machine-plan choice")
    need(not native_implementation_identity() and active_core_emitter() is None and
         active_core_lowering() is None and active_byte_wrapper() is None, "incompatible selected owner")
    before = implementation_hash(_implementation_hash(), isa)
    need(type(program) is VerifiedProgram, "immutable verified Core")
    checked = verify_program(program)
    need(checked.canonical_bytes == program.canonical_bytes and checked.input_sha256 == program.input_sha256,
         "Core identity changed")
    image = emit(checked, normalize_exports(exports, checked), isa, before)
    need(before == implementation_hash(_implementation_hash(), isa), "implementation changed")
    return image


def verify_scan_library(program, *, library, receipt, scan_simd, foreign_buffer_exports):
    """Rebuild with the local GNU linker and compare complete bytes before loading.

    A supplied receipt is never execution authority. Only the path may change
    during transport. Toolchain, implementation, ISA, Core and ABI must match.
    """
    import json
    import tempfile
    from .hia_program_native import _read_artifact, compile_program_machine, emit_program_machine
    need(type(receipt) is dict and type(receipt.get("output")) is str, "direct release receipt")
    require_host(scan_simd)
    path = Path(library)
    supplied = _read_artifact(path)
    image = emit_program_machine(program, scan_simd=scan_simd, foreign_buffer_exports=foreign_buffer_exports)
    with tempfile.TemporaryDirectory(prefix="hia-scan-verify-") as directory:
        rebuilt = Path(directory) / "program.so"
        actual = compile_program_machine(image, program=program, output=rebuilt, kind="shared",
                                         linker="ld", scan_simd=scan_simd)
        expected = _read_artifact(rebuilt)
    actual["output"] = receipt["output"]
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(receipt, sort_keys=True, allow_nan=False), "release metadata differs from recomputation")
    need(expected == supplied == _read_artifact(path), "installed artifact differs from recomputation")
    inspect_image(supplied, image, program, scan_simd, "shared")
    actual["output"] = str(path.absolute())
    return actual


def install_scan_library(program, *, library, receipt, destination, scan_simd, foreign_buffer_exports):
    """Verify the source, install without replacement, then independently relink and reread."""
    import tempfile
    from .artifact_publication import publish_verified, verify_published, withdraw_own_link
    from .hia_program_native import _read_artifact
    options = {"scan_simd": scan_simd, "foreign_buffer_exports": foreign_buffer_exports}
    source = Path(library)
    result = verify_scan_library(program, library=source, receipt=receipt, **options)
    data = _read_artifact(source)
    need(sha256(data).hexdigest() == result["artifact_sha256"], "changed release bytes")
    target = Path(destination).absolute()
    with tempfile.TemporaryDirectory(prefix=".hia-scan-install-", dir=target.parent) as folder:
        stage = Path(folder) / "verified.so"
        stage.write_bytes(data)
        publish_verified(stage, target, data)
        try:
            installed = verify_scan_library(program, library=target, receipt=result, **options)
            verify_published(stage, target, data)
        except BaseException:
            withdraw_own_link(stage, target)
            raise
    return installed
