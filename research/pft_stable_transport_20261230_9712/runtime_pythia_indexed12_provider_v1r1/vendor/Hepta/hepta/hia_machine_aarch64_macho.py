# Pure Mach-O writer body retained from the same repository at
# a4bc3058714120355fa18611cf9f041c92edc416, blob
# 5f12545446a98b4e785c7f6ab7222db942bbcb2c. No license notice was removed.
# The old branch's loaded-module registration is not imported or claimed here.
# hia_arm64_scalar supplies its own explicitly hosted source-snapshot contract.
"""Direct Apple arm64 MH_OBJECT metadata for freshly selected instructions.

This writer accepts no ELF object. It emits a single __TEXT,__text section,
Darwin C symbol spelling, and external ARM64_RELOC_BRANCH26 relocations. The
instruction stream and each BL site come directly from the A64 lowerer.
Layouts follow the Xcode SDK's mach-o/{loader,nlist,arm64/reloc}.h declarations.
"""
from __future__ import annotations
import re
import struct

MAX_OBJECT_BYTES = 64 * 1024 * 1024
MAX_TEXT_BYTES = 16 * 1024 * 1024
MAX_SYMBOLS = 65536
CPU_TYPE_ARM64 = 0x0100000c
PLATFORMS = {"macos": (1, 13 << 16), "ios": (2, 16 << 16)}
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,191}\Z")


class MachOArm64Rejected(ValueError):
    """Description is outside this finite Apple arm64 object profile."""


def _need(value, message):
    if not value:
        raise MachOArm64Rejected(message)


def _integer(value, low, high):
    return type(value) is int and low <= value < high


def _name(value):
    _need(type(value) is str and _NAME.fullmatch(value) is not None,
          "ordinary bounded C symbol name required")
    return value


def write_macho_object(code, symbols, relocations, *, platform):
    """Encode native MH_OBJECT, without assembler, linker, or ELF conversion.

    Call rows contain ``offset, symbol, kind='branch26', addend=0``. Symbol
    rows contain ``name, offset, size, global``. Private definitions use local
    N_SECT symbols; r_extern=1 refers to the symbol table, independently of a
    symbol's public visibility. No nonzero addend, weak symbol, initializer,
    runtime-generated code, arm64e pointer authentication, or entry command is
    introduced. A normal Apple linker supplies the eventual program entry.
    """
    _need(type(platform) is str and platform in PLATFORMS, "explicit reviewed Apple platform")
    _need(type(code) is bytes and 0 < len(code) <= MAX_TEXT_BYTES and len(code) % 4 == 0,
          "bounded nonempty immutable four-byte instructions")
    _need(type(symbols) is list and 1 <= len(symbols) < MAX_SYMBOLS
          and type(relocations) is list and len(relocations) <= len(code) // 4,
          "bounded ordinary symbol and call inventories")
    definitions = []; names = set()
    for row in symbols:
        _need(type(row) is dict and set(row) == {"name", "offset", "size", "global"},
              "exact function symbol record")
        name = _name(row["name"])
        _need(name not in names and type(row["global"]) is bool
              and _integer(row["offset"], 0, len(code))
              and _integer(row["size"], 1, len(code) + 1)
              and row["offset"] + row["size"] <= len(code)
              and row["offset"] % 4 == row["size"] % 4 == 0,
              "unique complete aligned function range")
        definitions.append(dict(row)); names.add(name)
    spans = sorted((r["offset"], r["offset"] + r["size"]) for r in definitions)
    _need(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])),
          "nonoverlapping function ranges")
    calls = []; undefined = set(); offsets = set()
    for row in relocations:
        _need(type(row) is dict and set(row) == {"offset", "symbol", "kind", "addend"},
              "exact Apple call-site record")
        _need(_integer(row["offset"], 0, len(code) - 3) and row["offset"] % 4 == 0
              and row["kind"] == "branch26" and type(row["addend"]) is int and row["addend"] == 0,
              "only aligned zero-addend ARM64_RELOC_BRANCH26")
        offset = row["offset"]; name = _name(row["symbol"])
        _need(offset not in offsets and code[offset:offset + 4] == b"\0\0\0\x94",
              "unique actual BL placeholder")
        _need(any(start <= offset and offset + 4 <= end for start, end in spans),
              "call belongs to a described function")
        calls.append(dict(row)); offsets.add(offset)
        if name not in names:
            undefined.add(name)
    _need(len(names) + len(undefined) < MAX_SYMBOLS, "bounded total symbol inventory")
    local = sorted((r for r in definitions if not r["global"]), key=lambda r: r["name"])
    public = sorted((r for r in definitions if r["global"]), key=lambda r: r["name"])
    _need(bool(public), "at least one explicit public function")
    strings = bytearray(b"\0"); string_offsets = {}
    for name in sorted(names | undefined):
        string_offsets[name] = len(strings)
        strings.extend(b"_" + name.encode("ascii") + b"\0")
    symtab = bytearray(); indexes = {}
    for row in local + public:
        indexes[row["name"]] = len(symtab) // 16
        symtab.extend(struct.pack("<IBBHQ", string_offsets[row["name"]],
            0x0e | int(row["global"]), 1, 0, row["offset"]))
    for name in sorted(undefined):
        indexes[name] = len(symtab) // 16
        symtab.extend(struct.pack("<IBBHQ", string_offsets[name], 1, 0, 0, 0))
    # Darwin relocation entries are emitted in decreasing instruction address.
    # r_symbolnum:24, r_pcrel:1, r_length:2, r_extern:1, r_type:4.
    relocs = b"".join(struct.pack("<II", row["offset"],
        indexes[row["symbol"]] | (1 << 24) | (2 << 25) | (1 << 27) | (2 << 28))
        for row in sorted(calls, key=lambda r: r["offset"], reverse=True))
    command_size = 152 + 24 + 24 + 80
    text_at = (32 + command_size + 15) & -16
    reloc_at = (text_at + len(code) + 7) & -8
    symbol_at = (reloc_at + len(relocs) + 7) & -8
    strings_at = symbol_at + len(symtab)
    image = bytearray(strings_at + len(strings))
    _need(len(image) <= MAX_OBJECT_BYTES, "Mach-O object byte budget")
    # MH_OBJECT, CPU_SUBTYPE_ARM64_ALL; no MH_SUBSECTIONS_VIA_SYMBOLS means
    # the entire business section remains one linker atom in this profile.
    image[:32] = struct.pack("<8I", 0xfeedfacf, CPU_TYPE_ARM64, 0, 1, 4, command_size, 0, 0)
    segment = struct.pack("<II16sQQQQiiII", 0x19, 152, b"", 0, len(code),
                          text_at, len(code), 7, 7, 1, 0)
    section = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", 0, len(code),
                          text_at, 4, reloc_at, len(calls), 0x80000400, 0, 0, 0)
    platform_id, minimum = PLATFORMS[platform]
    version = struct.pack("<6I", 0x32, 24, platform_id, minimum, 0, 0)
    symbols_command = struct.pack("<6I", 2, 24, symbol_at, len(symtab) // 16,
                                  strings_at, len(strings))
    dynamic = struct.pack("<20I", 0x0b, 80, 0, len(local), len(local), len(public),
                          len(local) + len(public), len(undefined), *([0] * 12))
    commands = segment + section + version + symbols_command + dynamic
    _need(len(commands) == command_size, "exact native load-command inventory")
    image[32:32 + command_size] = commands
    image[text_at:text_at + len(code)] = code
    image[reloc_at:reloc_at + len(relocs)] = relocs
    image[symbol_at:symbol_at + len(symtab)] = symtab
    image[strings_at:] = strings
    return bytes(image)
