"""Independent closed object binding for supplied ARM64 scalar text.

No writer, producer receipt or re-emission is an input. This deliberately
admits only the documented one-function, zero-relocation object layouts.
Object metadata is not a claim about a linked or loaded executable image.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
import struct

MAX_OBJECT_BYTES = 65536
MAX_TEXT_BYTES = 4096
TARGETS = {
    "arm64-apple-macos13": "MACHO64",
    "aarch64-linux-android": "ELF64",
}
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,191}\Z")


class Arm64ObjectUnsupported(ValueError):
    """No semantic approval: supplied bytes are outside the closed profile."""


def require(condition, message):
    if not condition:
        raise Arm64ObjectUnsupported("E_HIA_ARM64_OBJECT_PROFILE: " + message)


def _unpack(data, pattern, offset):
    size = struct.calcsize(pattern)
    require(type(offset) is int and 0 <= offset <= len(data) - size,
            "object structure is truncated or out of range")
    return struct.unpack_from(pattern, data, offset)


def _align(value, alignment):
    return (value + alignment - 1) & -alignment


def _text(data, offset, size):
    require(0 < size <= MAX_TEXT_BYTES and size % 4 == 0 and offset % 4 == 0
            and 0 <= offset <= len(data) - size, "bounded aligned complete A64 text required")
    return data[offset:offset + size]


def _zero_gaps(data, intervals):
    cursor = 0
    for start, end in sorted(intervals):
        require(cursor <= start <= end <= len(data), "object regions overlap or escape the file")
        require(not any(data[cursor:start]), "uninterpreted object padding is nonzero")
        cursor = end
    require(cursor == len(data), "uninterpreted object tail is not admitted")


@dataclass(frozen=True)
class BoundArm64Object:
    text: bytes
    binding: dict


def _macho(data, export):
    require(_unpack(data, "<8I", 0) == (0xfeedfacf, 0x0100000c, 0, 1, 4, 280, 0, 0),
            "only the closed ARM64 MH_OBJECT header is supported")
    segment = _unpack(data, "<II16sQQQQiiII", 32)
    section = _unpack(data, "<16s16sQQIIIIIIII", 104)
    text_size, text_offset = section[3], section[4]
    text = _text(data, text_offset, text_size)
    require(text_offset == 320 and segment == (
        0x19, 152, bytes(16), 0, text_size, text_offset, text_size, 7, 7, 1, 0),
        "one complete unnamed segment and one closed text section are required")
    relocation_offset = _align(text_offset + text_size, 8)
    require(section == (b"__text" + bytes(10), b"__TEXT" + bytes(10), 0, text_size,
        text_offset, 4, relocation_offset, 0, 0x80000400, 0, 0, 0),
        "Mach-O text flags, alignment, reserved fields or relocations differ")
    require(_unpack(data, "<6I", 184) == (0x32, 24, 1, 13 << 16, 0, 0),
            "only the explicit macOS 13 build-version command is supported")
    symbols = _unpack(data, "<6I", 208)
    require(symbols[:2] == (2, 24) and symbols[3] == 1,
            "one complete external definition is required")
    symbol_offset, string_offset, string_size = symbols[2], symbols[4], symbols[5]
    require(symbol_offset == relocation_offset and string_offset == symbol_offset + 16
            and string_offset + string_size == len(data), "Mach-O symbol/string layout differs")
    require(_unpack(data, "<20I", 232) == (0x0b, 80, 0, 0, 0, 1, 1, 0, *([0] * 12)),
            "Mach-O dynamic symbol command introduces unreviewed entries")
    require(_unpack(data, "<IBBHQ", symbol_offset) == (1, 0x0f, 1, 0, 0),
            "Mach-O export must name the start of the complete text section")
    require(data[string_offset:] == b"\0_" + export.encode("ascii") + b"\0",
            "Mach-O string table differs from the single normalized C export")
    _zero_gaps(data, [(0, 312), (text_offset, text_offset + text_size),
                     (symbol_offset, string_offset), (string_offset, len(data))])
    return text, {"layout": "hia.arm64.scalar-object.macho.v1",
                  "text_file_offset": text_offset, "text_bytes": text_size,
                  "object_segment_protections": {"max": 7, "initial": 7},
                  "runtime_mapping_permissions_checked": False}


def _elf(data, export):
    header = _unpack(data, "<16sHHIQQQIHHHHHH", 0)
    section_offset = header[6]
    require(header == (b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8), 1, 183, 1,
                       0, 0, section_offset, 0, 64, 0, 0, 64, 7, 5),
            "only the closed AArch64 ELF64 ET_REL header is supported")
    require(section_offset % 8 == 0 and section_offset >= 64
            and section_offset + 7 * 64 == len(data), "ELF section table must exactly end the object")
    rows = [_unpack(data, "<IIQQQQIIQQ", section_offset + i * 64) for i in range(7)]
    require(rows[0] == (0,) * 10, "ELF null section is not empty")
    names = (".text", ".rela.text", ".symtab", ".strtab", ".shstrtab", ".note.GNU-stack")
    expected_strings = b"\0" + b"".join(name.encode("ascii") + b"\0" for name in names)
    text_row = rows[1]
    text_size, text_offset = text_row[5], text_row[4]
    text = _text(data, text_offset, text_size)
    require(text_row[8] in (16, 32, 64), "ELF text alignment is outside the closed layout")
    strings = b"\0$x\0" + export.encode("ascii") + b"\0"
    # type, flags, alignment, entry size, link, info, exact size
    specifications = (
        (1, 6, text_row[8], 0, 0, 0, text_size),
        (4, 0, 8, 24, 3, 1, 0),
        (2, 0, 8, 24, 4, 3, 96),
        (3, 0, 1, 0, 0, 0, len(strings)),
        (3, 0, 1, 0, 0, 0, len(expected_strings)),
        (1, 0, 1, 0, 0, 0, 0),
    )
    cursor, name_offset = 64, 1
    intervals = [(0, 64)]
    contents = {}
    for name, row, specification in zip(names, rows[1:], specifications):
        typ, flags, alignment, entry_size, link, info, size = specification
        offset = _align(cursor, alignment)
        require(row == (name_offset, typ, flags, 0, offset, size, link, info, alignment, entry_size),
                "ELF section inventory, flags, links, offsets or size differ: " + name)
        require(offset <= section_offset - size, "ELF section overlaps its headers")
        contents[name] = data[offset:offset + size]
        if size:
            intervals.append((offset, offset + size))
        cursor = offset + size
        name_offset += len(name) + 1
    require(section_offset == _align(cursor, 8), "ELF trailing section gap differs")
    require(contents[".strtab"] == strings and contents[".shstrtab"] == expected_strings,
            "ELF exact symbol/section string inventories differ")
    symbols = contents[".symtab"]
    require(_unpack(symbols, "<IBBHQQ", 0) == (0, 0, 0, 0, 0, 0)
            and _unpack(symbols, "<IBBHQQ", 24) == (0, 3, 0, 1, 0, 0)
            and _unpack(symbols, "<IBBHQQ", 48) == (1, 0, 0, 1, 0, 0)
            and _unpack(symbols, "<IBBHQQ", 72) == (4, 0x12, 0, 1, 0, text_size),
            "ELF requires exact null/section/$x symbols and one complete public STT_FUNC")
    intervals.append((section_offset, len(data)))
    _zero_gaps(data, intervals)
    return text, {"layout": "hia.arm64.scalar-object.elf.v1",
                  "text_file_offset": text_offset, "text_bytes": text_size,
                  "nonexecuting_stack_note": True, "runtime_mapping_permissions_checked": False}


def bind_arm64_scalar_object(data, export, target):
    """Consume actual supplied bytes, never a producer's object description."""
    require(type(data) is bytes and 0 < len(data) <= MAX_OBJECT_BYTES,
            "object must be immutable bytes within the 64 KiB limit")
    require(type(export) is str and _NAME.fullmatch(export) is not None,
            "one bounded ordinary C export is required")
    require(type(target) is str and target in TARGETS, "unknown ARM64 object target")
    text, binding = (_macho(data, export) if target == "arm64-apple-macos13" else _elf(data, export))
    binding.update(target=target, object_format=TARGETS[target], entry_symbol=export,
                   object_sha256=sha256(data).hexdigest(), object_bytes=len(data),
                   text_sha256=sha256(text).hexdigest(), entry_offset=0,
                   imports=[], relocations=[], supplied_object_consumed=True,
                   final_image_checked=False, loaded_image_checked=False)
    return BoundArm64Object(text, binding)
