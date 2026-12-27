"""A fixed, reviewed loader-layout family with independently decoded text.

All non-text bytes, including ELF/program headers, symbols, lookup tables,
relocations, PLT and GOT, are pinned. The text is variable and is proved,
not accepted by byte equality. This is not a general ELF linker checker.
"""

from hashlib import sha256
from model_x64 import decode

TEXT_BEGIN, TEXT_END = 0x1020, 0x1EFA
LAYOUT_SHA256 = "5977ce4a571c3bf4cef2026242b740e15102b064623236907ac5f8f4e73961c2"
ENTRIES = {"q32_mul": 0x1E4C - TEXT_BEGIN, "plasticity_delta": 0x1E8F - TEXT_BEGIN}
INTERNAL_ENTRIES = (0, 0x1B31 - TEXT_BEGIN)


def bind(image, export):
    if type(image) is not bytes or len(image) != 13800 or export not in ENTRIES:
        raise ValueError("unreviewed image extent or export")
    masked = image[:TEXT_BEGIN] + bytes(TEXT_END - TEXT_BEGIN) + image[TEXT_END:]
    if sha256(masked).hexdigest() != LAYOUT_SHA256:
        raise ValueError("ELF loader layout differs from reviewed fixed-layout profile")
    text = image[TEXT_BEGIN:TEXT_END]
    code = decode(text)
    calls = {}
    for pc, instruction in code.items():
        if instruction.op != "call":
            continue
        target = instruction.args[0]
        if target == -16:
            calls[pc] = "abort"
        elif target in INTERNAL_ENTRIES:
            calls[pc] = target
        else:
            raise ValueError("call target differs from a reviewed function entry or abort PLT")
    if any(entry not in code for entry in (*INTERNAL_ENTRIES, *ENTRIES.values())):
        raise ValueError("function entry is not an instruction boundary")
    return {"text": text, "calls": calls, "entry": ENTRIES[export],
            "binding": {"profile": "hepta.q32.fixed-loader-layout.v1",
                        "loader_layout_sha256": LAYOUT_SHA256,
                        "image_sha256": sha256(image).hexdigest(),
                        "text_sha256": sha256(text).hexdigest(),
                        "export": export, "text_file_offset": TEXT_BEGIN,
                        "text_vaddr": TEXT_BEGIN, "entry_offset": ENTRIES[export],
                        "object_bytes_supplied": False}}
