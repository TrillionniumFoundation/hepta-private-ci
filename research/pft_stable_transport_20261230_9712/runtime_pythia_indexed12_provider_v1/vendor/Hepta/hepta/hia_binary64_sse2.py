"""Explicit research profile for the exact R50 binary64 scalar Core closure.

No new primitive opcode is admitted. Whole Core is reverified, its complete
canonical graph must equal the pinned software reference, and only two closed
machine templates may be published. This is a tested finite specialization,
not a machine-checked universal refinement proof.
"""
from hashlib import sha256
from pathlib import Path
import json
import struct
import tempfile

PROFILE = "hepta.hia.program.direct-linux-x86_64-binary64-sse2-r50.v1"
SELECTION = "r50-scalar-rne-canonical-v1"
REFERENCE_SHA256 = "84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae"
EXPORTS = ("add64", "mul64")
# Independent full-body template transcription. One opcode byte distinguishes
# ADDSD from MULSD. The sole branch skips exactly one movabs (10 bytes).
TEMPLATE_PREFIX = (
    "554889e54883ec100fae1c24c7442404801f00000fae542404"
    "66480f6ec766480f6ecef20f"
)
TEMPLATE_SUFFIX = (
    "c166480f7ec00fae14244889c248b9ffffffffffffff7f4821ca"
    "48b9000000000000f07f4839ca760a48b8000000000000f87fc9c3"
)

def need(condition, message):
    if not condition:
        from .hia_program_native import HIAProgramNativeRejected
        raise HIAProgramNativeRejected("E_HIA_BINARY64_SSE2: " + message)

def require_host():
    # Existing reviewed complete online-CPU inventory and LP64 check.
    from .hia_scan_simd import require_host as check
    check("sse2")

def reference_program():
    from .hia_agent_assembly import assemble_program
    path = Path(__file__).with_name("hia_binary64_r50_reference.hepta")
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == REFERENCE_SHA256, "reference source changed")
    return assemble_program(raw.decode("ascii"), source_name=path.name)

def classify(checked):
    from .hia_program import VerifiedProgram, verify_program
    need(type(checked) is VerifiedProgram, "immutable verified Core required")
    actual = verify_program(checked)
    need(actual.canonical_bytes == checked.canonical_bytes
         and actual.input_sha256 == checked.input_sha256, "Core identity changed")
    reference = reference_program()
    need(actual.canonical_bytes == reference.canonical_bytes,
         "complete typed software-reference graph differs")
    document = actual.as_dict()
    need(document["schema"] == "hepta.hia.program.v8"
         and tuple(document["exports"]) == EXPORTS, "closed scalar exports")
    return actual

def implementation_hash(base_digest, selection):
    need(selection == SELECTION and type(selection) is str, "explicit finite profile selection")
    require_host()
    digest = sha256((base_digest + "\0" + PROFILE + "\0" + selection).encode())
    for name in ("hia_binary64_sse2.py", "hia_binary64_sse2_encoding.py",
                 "hia_binary64_r50_reference.hepta", "hia_scan_simd.py", "hia_scan_shape.py"):
        digest.update(b"\0" + name.encode() + b"\0" + Path(__file__).with_name(name).read_bytes())
    return digest.hexdigest()

def verify_body(data, operation):
    need(operation in EXPORTS and type(operation) is str, "operation outside closed ABI")
    expected = bytes.fromhex(TEMPLATE_PREFIX + ("58" if operation == "add64" else "59") + TEMPLATE_SUFFIX)
    need(type(data) is bytes and data == expected, "complete scalar instruction template differs")

def inspect_image(data, image, checked, selection, kind):
    require_host()
    checked = classify(checked)
    need(selection == SELECTION and image.profile == PROFILE
         and image.core_sha256 == checked.sha256
         and image.exports == EXPORTS and not image.foreign_buffer_exports,
         "profile/Core/export binding")
    need(kind in ("object", "shared"), "unknown artifact kind")
    shared = kind == "shared"
    need(type(data) is bytes and 64 <= len(data) <= 1 << 24, "bounded ELF bytes")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    ident, typ, machine, _, _, phoff, shoff, _, _, phsize, phnum, shsize, shnum, _ = h
    need(ident[:7] == b"\x7fELF\x02\x01\x01" and typ == (3 if shared else 1)
         and machine == 62, "Linux x86-64 ELF")
    need(shsize == 64 and 1 <= shnum <= 128
         and shoff + shsize * shnum <= len(data), "section table bounds")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * 64) for i in range(shnum)]
    need(not any(s[1] in (4, 9) and s[5] for s in sections), "no scalar relocations")
    executable = [i for i, row in enumerate(sections) if row[2] & 4]
    need(len(executable) == 1, "single executable section")
    text_id = executable[0]
    _, section_type, flags, addr, offset, size, *_ = sections[text_id]
    need(section_type == 1 and flags == 6 and size == len(image.text_bytes)
         and offset + size <= len(data) and data[offset:offset+size] == image.text_bytes,
         "complete executable section differs")
    if shared:
        need(phsize == 56 and 1 <= phnum <= 32 and phoff + 56 * phnum <= len(data),
             "program header bounds")
        segments = [struct.unpack_from("<IIQQQQQQ", data, phoff + 56 * i) for i in range(phnum)]
        rx = [s for s in segments if s[0] == 1 and s[1] & 1]
        need(len(rx) == 1 and rx[0][1:4] == (5, offset, addr)
             and rx[0][5:7] == (size, size), "exact RX loader mapping")
        need(not any(s[0] == 0x6474e551 and s[1] & 1 for s in segments), "non-executable stack")
    tables = [s for s in sections if s[1] == (11 if shared else 2)]
    need(len(tables) == 1, "single symbol table")
    _, _, _, _, at, length, link, _, _, stride = tables[0]
    need(link < shnum and sections[link][1] == 3 and stride == 24
         and length % 24 == 0 and length <= 24 * 128 and at + length <= len(data),
         "symbol table bounds")
    begin, extent = sections[link][4:6]
    need(begin + extent <= len(data), "string table bounds")
    strings = data[begin:begin+extent]
    entries = {}
    for pos in range(at + 24, at + length, 24):
        name, info, visibility, index, value, count = struct.unpack_from("<IBBHQQ", data, pos)
        if not shared and info == 3 and index == text_id:
            continue
        end = strings.find(b"\0", name)
        need(info == 0x12 and visibility == 0 and index == text_id and end > name,
             "only exact public scalar text symbols")
        key = strings[name:end].decode("ascii")
        need(key not in entries, "unique symbol")
        entries[key] = (value-addr, count)
    need(set(entries) == set(EXPORTS), "complete closed export inventory")
    end = 0
    rows = []
    for name in EXPORTS:
        start, count = entries[name]
        need(start == ((end + 63) & -64) and start + count <= size
             and data[offset+end:offset+start] == b"\x90" * (start-end),
             "exact body layout")
        body = data[offset+start:offset+start+count]
        verify_body(body, name)
        rows.append({"operation": name, "text_bytes": count, "text_sha256": sha256(body).hexdigest()})
        end = start + count
    need(end == size, "no unaccounted executable text")
    return {
        "selection": selection, "isa": "sse2", "operations": rows,
        "input_abi": "two u64 binary64 bit patterns; u64 result bits",
        "domain": "all binary64 bit patterns; NaN results canonicalized to 0x7ff8000000000000",
        "mxcsr": "save full caller word; load 0x1f80 (RNE, all exceptions masked, FTZ=DAZ=0); restore full caller word",
        "arithmetic": "one ADDSD or MULSD; never FMA; no reassociation",
        "local_stack_bytes": 16, "callee_saved_rbp_bytes": 8,
        "external_pointer_dereferences": 0, "heap_allocations": 0,
        "universal_refinement_proved": False,
    }

def emit_checked(program, exports, selection, plan, scan_simd):
    from .hia_machine_x64 import native_implementation_identity
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_program_native import _implementation_hash, HIAProgramMachine, TARGET, _inspect_object
    from .hia_machine_elf import write_elf_object
    from .hia_binary64_sse2_encoding import encode
    need(plan is None and scan_simd is None, "no scalar plan or scan profile combination")
    need(type(exports) in (tuple, list) and not exports, "no foreign buffer exports")
    need(not native_implementation_identity() and active_core_emitter() is None
         and active_core_lowering() is None and active_byte_wrapper() is None,
         "incompatible selected native owner")
    before = implementation_hash(_implementation_hash(), selection)
    checked = classify(program)
    symbols, text = [], b""
    for name in EXPORTS:
        body = encode(name)
        verify_body(body, name)
        text += b"\x90" * (-len(text) % 64)
        symbols.append({"name": name, "offset": len(text), "size": len(body), "global": True})
        text += body
    obj = write_elf_object(text, symbols, [], text_alignment=64)
    need(not _inspect_object(obj, EXPORTS)["undefined"], "no imports")
    image = HIAProgramMachine(obj, text, sha256(obj).hexdigest(), checked.sha256,
        before, EXPORTS, PROFILE, TARGET, checked.input_sha256,
        tuple((n, 16) for n in EXPORTS), None, ())
    inspect_image(obj, image, checked, selection, "object")
    need(before == implementation_hash(_implementation_hash(), selection), "implementation changed")
    return image

def verify_binary64_library(program, *, library, receipt, binary64_sse2):
    """Independently rebuild/relink and compare full bytes before foreign loading."""
    from .hia_program_native import _read_artifact, emit_program_machine, compile_program_machine
    need(type(receipt) is dict and type(receipt.get("output")) is str, "build receipt")
    path = Path(library)
    supplied = _read_artifact(path)
    image = emit_program_machine(program, binary64_sse2=binary64_sse2)
    with tempfile.TemporaryDirectory(prefix="hia-binary64-verify-") as d:
        rebuilt = Path(d) / "program.so"
        actual = compile_program_machine(image, program=program, output=rebuilt,
            kind="shared", linker="ld", binary64_sse2=binary64_sse2)
        expected = _read_artifact(rebuilt)
    actual["output"] = receipt["output"]
    need(json.dumps(actual, sort_keys=True, allow_nan=False)
         == json.dumps(receipt, sort_keys=True, allow_nan=False), "receipt differs from recomputation")
    need(expected == supplied == _read_artifact(path), "complete installed bytes differ")
    inspect_image(supplied, image, program, binary64_sse2, "shared")
    actual["output"] = str(path.absolute())
    return actual
