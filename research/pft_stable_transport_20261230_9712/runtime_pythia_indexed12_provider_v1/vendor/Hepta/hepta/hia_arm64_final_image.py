"""Bind one supplied AArch64 scalar function to immutable static ELF bytes.

This file relation is not a loader, whole-executable proof or execution
capability. Object admission remains the original closed supplied-byte profile.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import struct

from .hia_arm64_object_format import bind_arm64_scalar_object

PROFILE = "hepta.hia.arm64-static-linked-function.v1"
TARGET = "aarch64-linux-android"
MAX_FINAL_BYTES = 16 * 1024 * 1024
_U64 = (1 << 64) - 1


class Arm64FinalImageUnsupported(ValueError):
    """Final bytes do not establish the closed linked-function relation."""


def require(condition, message):
    if not condition:
        raise Arm64FinalImageUnsupported("E_HIA_ARM64_LINKED_FUNCTION: " + message)


def _unpack(data, pattern, offset):
    size = struct.calcsize(pattern)
    require(type(offset) is int and 0 <= offset <= len(data) - size,
            "truncated or out-of-range ELF structure")
    return struct.unpack_from(pattern, data, offset)


def _extent(start, size, limit, label):
    require(0 <= start <= limit and 0 <= size <= limit - start,
            label + " exceeds its nonwrapping extent")
    return start, start + size


def _overlap(left, right):
    return left[0] < left[1] and right[0] < right[1] and max(left[0], right[0]) < min(left[1], right[1])


def _disjoint(intervals, label):
    rows = sorted(row for row in intervals if row[0] != row[1])
    require(all(left[1] <= right[0] for left, right in zip(rows, rows[1:])), label + " overlap")


def _string(table, offset):
    require(0 <= offset < len(table), "string offset is outside its table")
    end = table.find(b"\0", offset, min(len(table), offset + 257))
    require(end >= offset, "symbol or section string exceeds 256 bytes or is not terminated")
    return table[offset:end]


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True)
class BoundArm64FinalImage:
    """Immutable bytes and records; properties return independent copies."""

    text: bytes
    object_binding_bytes: bytes
    binding_bytes: bytes

    @property
    def object_binding(self):
        return json.loads(self.object_binding_bytes)

    @property
    def binding(self):
        return json.loads(self.binding_bytes)


def _elf(data, export, expected_text):
    header = _unpack(data, "<16sHHIQQQIHHHHHH", 0)
    (ident, typ, machine, version, entry, phoff, shoff, flags,
     ehsize, phsize, phnum, shsize, shnum, shnames) = header
    require(ident == b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
            and (typ, machine, version, flags, ehsize) == (2, 183, 1, 0, 64),
            "only ordinary little-endian AArch64 ELF64 ET_EXEC is supported")
    require(phsize == 56 and 1 <= phnum <= 32 and phoff >= 64 and phoff % 8 == 0,
            "complete bounded program headers are required")
    require(shsize == 64 and 1 < shnum <= 4096 and 0 < shnames < shnum
            and shoff >= 64 and shoff % 8 == 0, "complete ordinary section headers required")
    ph_range = _extent(phoff, phnum * phsize, len(data), "program headers")
    sh_range = _extent(shoff, shnum * shsize, len(data), "section headers")
    require(sh_range[1] == len(data), "section table must exactly end the closed static ELF")
    _disjoint([(0, 64), ph_range, sh_range], "ELF header tables")
    rows = [_unpack(data, "<IIQQQQIIQQ", shoff + i * shsize) for i in range(shnum)]
    require(rows[0] == (0,) * 10, "null section must be empty")
    section_ranges = []
    for row in rows[1:]:
        name, kind, section_flags, address, offset, size, link, info, align, entsize = row
        require(kind in (1, 2, 3, 4, 8, 9), "dynamic or unsupported section type")
        require(align in (0, 1) or align & (align - 1) == 0, "invalid section alignment")
        require(align <= 65536 and (align <= 1 or address % align == 0),
                "section virtual alignment differs")
        require(link < shnum and section_flags in (0, 2, 3, 6, 0x32),
                "unsupported section links or flags")
        if section_flags == 0x32:
            require(kind == 1, "merged string flags are limited to opaque read-only PROGBITS data")
        _extent(address, size, _U64, "section virtual range")
        if kind in (4, 9):
            require(size == 0 and section_flags == 0, "final relocations are not admitted")
        if kind != 8:
            interval = _extent(offset, size, len(data), "section file range")
            require(align <= 1 or offset % align == 0, "section file alignment differs")
            if size:
                require(not any(_overlap(interval, table) for table in ((0, 64), ph_range, sh_range)),
                        "section aliases ELF header tables")
                section_ranges.append(interval)
        else:
            require(section_flags == 3 and offset <= len(data), "NOBITS must be allocated writable data")
        if kind in (2, 3):
            require(section_flags == 0 and address == 0, "metadata must not be allocated")
    _disjoint(section_ranges, "file-backed sections")
    name_row = rows[shnames]
    require(name_row[1] == 3 and name_row[5] > 1, "ordinary section-name strings required")
    names = data[name_row[4]:name_row[4] + name_row[5]]
    require(names[:1] == b"\0" and names[-1:] == b"\0", "complete section-name strings required")
    forbidden = (b".interp", b".dynamic", b".dynsym", b".dynstr", b".hash", b".gnu.hash",
                 b".plt", b".got", b".init", b".fini", b".tdata", b".tbss", b".eh_frame")
    section_names = []
    for row in rows:
        name = _string(names, row[0])
        require(all(byte < 128 for byte in name), "section names must be ordinary ASCII")
        require(not (row[5] and any(name == word or name.startswith(word + b".") for word in forbidden)),
                "dynamic linkage, constructors, TLS or unwind sections are outside this profile")
        section_names.append(name)

    loads, stacks = [], []
    for index in range(phnum):
        row = _unpack(data, "<IIQQQQQQ", phoff + index * phsize)
        kind, protection, offset, address, physical, files, memory, alignment = row
        require(kind in (1, 0x6474e551), "only static LOAD and nonexecuting STACK headers are admitted")
        if kind == 0x6474e551:
            require(protection == 6 and (offset, address, physical, files, memory) == (0, 0, 0, 0, 0)
                    and alignment in (0, 16), "ordinary nonexecuting stack declaration required")
            stacks.append(index)
            continue
        require(protection in (4, 5, 6) and files <= memory and memory > 0,
                "LOAD must be nonempty R, RX or RW, never writable executable")
        require(alignment in (16384, 32768, 65536) and offset % alignment == address % alignment
                and physical == address, "LOAD alignment or physical address differs")
        file_range = _extent(offset, files, len(data), "LOAD file range")
        virtual_range = _extent(address, memory, _U64, "LOAD virtual range")
        loads.append({"index": index, "flags": protection, "file_offset": offset,
                      "virtual_address": address, "file_bytes": files, "memory_bytes": memory,
                      "alignment": alignment, "file_range": file_range, "virtual_range": virtual_range})
    require(loads and len(stacks) == 1, "static LOADs and exactly one nonexecuting STACK required")
    _disjoint([row["file_range"] for row in loads], "LOAD file ranges")
    _disjoint([row["virtual_range"] for row in loads], "LOAD virtual ranges")
    # Reject page aliases even if literal byte intervals are disjoint.
    granule = max(row["alignment"] for row in loads)
    pages = [(row["virtual_address"] // granule * granule,
              (row["virtual_address"] + row["memory_bytes"] + granule - 1) // granule * granule)
             for row in loads]
    _disjoint(pages, "rounded LOAD virtual ranges")
    require(entry != 0 and entry % 4 == 0 and len([row for row in loads
        if row["flags"] == 5 and row["virtual_address"] <= entry
        and entry + 4 <= row["virtual_address"] + row["file_bytes"]]) == 1,
        "ELF entry must be file-backed within one declared RX LOAD")
    # These are declared file mappings, not observed kernel mappings.
    for row in rows[1:]:
        if not row[2] & 2 or row[5] == 0:
            continue
        expected_flags = 5 if row[2] & 4 else 6 if row[2] & 1 else None
        require(not (row[2] & 1 and row[2] & 4), "allocated writable executable section")
        candidates = [load for load in loads if
            load["virtual_address"] <= row[3] and row[3] + row[5] <= load["virtual_address"] + load["memory_bytes"]
            and (expected_flags is None or load["flags"] == expected_flags)]
        require(len(candidates) == 1, "allocated section lacks one compatible complete LOAD")
        load = candidates[0]
        if row[1] != 8:
            require(load["file_offset"] <= row[4] and row[4] + row[5] <= load["file_offset"] + load["file_bytes"]
                    and row[4] - load["file_offset"] == row[3] - load["virtual_address"],
                    "section file and virtual ranges do not identify the same LOAD bytes")
    symbols = [(index, row) for index, row in enumerate(rows) if row[1] == 2]
    require(len(symbols) == 1, "exactly one ordinary symbol table is required")
    symbol_index, symtab = symbols[0]
    require(symtab[9] == 24 and symtab[5] % 24 == 0 and 1 <= symtab[5] // 24 <= 65536
            and 0 < symtab[6] < shnum and rows[symtab[6]][1] == 3
            and 0 < symtab[7] <= symtab[5] // 24, "bounded ordinary symbols and strings required")
    strings_row = rows[symtab[6]]
    strings = data[strings_row[4]:strings_row[4] + strings_row[5]]
    require(strings[:1] == b"\0" and strings[-1:] == b"\0", "complete symbol string table required")
    matches, functions = [], []
    for position in range(symtab[4], symtab[4] + symtab[5], 24):
        symbol = _unpack(data, "<IBBHQQ", position)
        name_offset, info, visibility, section_index, value, size = symbol
        name = _string(strings, name_offset)
        if position == symtab[4]:
            require(symbol == (0, 0, 0, 0, 0, 0), "null symbol must be empty")
        require(info >> 4 in (0, 1, 2) and info & 15 in (0, 1, 2, 3, 4)
                and visibility in (0, 1, 2, 3), "unsupported symbol binding, type or visibility")
        require(section_index < shnum or section_index == 0xfff1,
                "extended, common or unknown symbol section index")
        require(not (section_index == 0 and name),
                "undefined named symbols are outside the static profile")
        if name == export.encode("ascii"):
            matches.append((position, symbol))
        if info & 15 == 2 and section_index != 0 and size:
            _extent(value, size, _U64, "function virtual range")
            functions.append((position, (value, value + size)))
    require(len(matches) == 1, "export must identify exactly one ordinary symbol")
    symbol_offset, symbol = matches[0]
    _, info, visibility, section_index, value, size = symbol
    require(info == 0x12 and visibility == 0 and 0 < section_index < shnum
            and size == len(expected_text) and value % 4 == 0,
            "export must be a default-visible global STT_FUNC with the exact whole object extent")
    section = rows[section_index]
    require(section[1] == 1 and section[2] == 6 and section[9] == 0,
            "function section must be ordinary allocated nonwritable executable bytes")
    require(section[3] <= value and value + size <= section[3] + section[5],
            "whole function virtual range escapes its section")
    file_offset = section[4] + value - section[3]
    require(file_offset % 4 == 0 and file_offset + size <= section[4] + section[5],
            "whole function file range escapes its section")
    _extent(file_offset, size, len(data), "function file range")
    require(not any(position != symbol_offset and _overlap(interval, (value, value + size))
                    for position, interval in functions),
            "another function symbol aliases the HIA function range")
    candidates = [row for row in loads if row["flags"] == 5
        and row["file_offset"] <= file_offset and file_offset + size <= row["file_offset"] + row["file_bytes"]
        and row["virtual_address"] <= value and value + size <= row["virtual_address"] + row["file_bytes"]
        and file_offset - row["file_offset"] == value - row["virtual_address"]]
    require(len(candidates) == 1, "whole function must name the same file and virtual interval in one RX LOAD")
    text = data[file_offset:file_offset + size]
    require(text == expected_text, "every final function byte must equal the supplied object's complete text")
    segment = candidates[0]
    return text, {
        "elf_type": "ET_EXEC", "machine": "EM_AARCH64", "byte_order": "little",
        "entry_symbol": export, "symbol_table_index": symbol_index, "symbol_file_offset": symbol_offset,
        "section_index": section_index, "section_name": section_names[section_index].decode("ascii"),
        "function_file_offset": file_offset, "function_virtual_address": value, "function_bytes": size,
        "elf_entry_virtual_address": entry, "load_segment_index": segment["index"],
        "load_file_offset": segment["file_offset"], "load_virtual_address": segment["virtual_address"],
        "load_file_bytes": segment["file_bytes"], "load_memory_bytes": segment["memory_bytes"],
        "load_alignment": segment["alignment"], "declared_segment_permissions": "RX",
        "nonexecuting_stack_declared": True, "imports": [], "relocations": [],
        "runtime_mapping_permissions_checked": False,
    }


def bind_arm64_scalar_final_image(object_bytes, final_bytes, export, target):
    """Bind immutable object text to one complete final static ELF function."""
    require(type(target) is str and target == TARGET, "linked profile supports only aarch64-linux-android")
    require(type(final_bytes) is bytes and 64 <= len(final_bytes) <= MAX_FINAL_BYTES,
            "final ELF must be immutable bytes between 64 bytes and 16 MiB")
    bound_object = bind_arm64_scalar_object(object_bytes, export, target)
    text, binding = _elf(final_bytes, export, bound_object.text)
    binding.update(profile=PROFILE, target=target, format="ELF64",
                   object_sha256=sha256(object_bytes).hexdigest(), object_bytes=len(object_bytes),
                   final_image_sha256=sha256(final_bytes).hexdigest(), final_image_bytes=len(final_bytes),
                   text_sha256=sha256(text).hexdigest(), final_function_bytes_bound=True,
                   whole_final_executable_semantics_proved=False, loaded_image_checked=False,
                   execution_authority_granted=False, whole_abi_proved=False)
    return BoundArm64FinalImage(text, _canonical(bound_object.binding), _canonical(binding))
