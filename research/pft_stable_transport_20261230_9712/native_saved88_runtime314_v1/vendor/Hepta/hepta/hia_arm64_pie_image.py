"""Bind one supplied scalar A64 object to a restricted Android PIE file.

This is a file relation, not a loader, an execution capability or a proof of
physical loaded bytes.  The ET_EXEC profile, where installed, is separate.
Only the explicitly described RELA/loader write ranges are admitted here.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import struct

from .hia_arm64_object_format import bind_arm64_scalar_object
from .hia_arm64_object_machine import decode_arm64_scalar

PROFILE = "hepta.hia.arm64-android-pie-function-file.v1"
TARGET = "aarch64-linux-android"
MAX_FINAL_BYTES = 16 * 1024 * 1024
PAGE_BYTES = 4096
_U64_END = 1 << 64
# This profile deliberately names the existing NDK PIE shape.  An additional
# segment, section, dynamic tag or relocation format needs a different review.
_SECTIONS = {
    ".interp": (1, 2), ".note.android.ident": (7, 2),
    ".dynsym": (11, 2), ".gnu.version": (0x6fffffff, 2),
    ".gnu.version_r": (0x6ffffffe, 2), ".gnu.hash": (0x6ffffff6, 2),
    ".dynstr": (3, 2), ".rela.dyn": (4, 2), ".rela.plt": (4, 0x42),
    ".rodata": (1, 0x32), ".eh_frame_hdr": (1, 2), ".eh_frame": (1, 2),
    ".text": (1, 6), ".plt": (1, 6), ".dynamic": (6, 3),
    ".got": (1, 3), ".got.plt": (1, 3), ".relro_padding": (8, 3),
    ".data": (1, 3), ".bss": (8, 3), ".comment": (1, 0x30),
    ".symtab": (2, 0), ".shstrtab": (3, 0), ".strtab": (3, 0),
}
_DYNAMIC_TAGS = frozenset((
    0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 20, 21, 23, 30,
    0x6ffffef5, 0x6ffffff0, 0x6ffffffe, 0x6fffffff, 0x6ffffff9, 0x6ffffffb,
))
_POSITION_INDEPENDENT_OPERATIONS = frozenset((
    "stp_pre", "ldp_post", "add_imm", "sub_imm", "mov", "movz", "movk",
    "lsr", "lsl", "adds", "subs", "mul", "ldr", "str", "ret",
))


class Arm64PieImageUnsupported(ValueError):
    """No approval: the supplied PIE is outside this finite file profile."""


def require(condition, message):
    if not condition:
        raise Arm64PieImageUnsupported("E_HIA_ARM64_PIE_FUNCTION: " + message)


def _unpack(data, pattern, offset):
    size = struct.calcsize(pattern)
    require(type(offset) is int and 0 <= offset <= len(data) - size,
            "truncated or out-of-range ELF structure")
    return struct.unpack_from(pattern, data, offset)


def _extent(start, size, limit, label):
    require(type(start) is int and type(size) is int and
            0 <= start < limit and 0 <= size <= limit - start,
            label + " exceeds its nonwrapping extent")
    return start, start + size


def _overlap(left, right):
    return max(left[0], right[0]) < min(left[1], right[1])


def _disjoint(intervals, label):
    rows = sorted(row for row in intervals if row[0] < row[1])
    require(all(a[1] <= b[0] for a, b in zip(rows, rows[1:])), label + " overlap")


def _string(table, offset):
    require(type(offset) is int and 0 <= offset < len(table), "string offset is outside its table")
    end = table.find(b"\0", offset, min(len(table), offset + 257))
    require(end >= offset and all(32 <= c < 127 for c in table[offset:end]),
            "bounded terminated ASCII name is required")
    return table[offset:end].decode("ascii")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True)
class BoundArm64PieImage:
    """Immutable evidence; accessors return detached documents."""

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
    h = _unpack(data, "<16sHHIQQQIHHHHHH", 0)
    ident, typ, machine, version, entry, phoff, shoff, flags, eh, ps, pn, ss, sn, si = h
    require(ident == b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
            and (typ, machine, version, flags, eh) == (3, 183, 1, 0, 64),
            "only ordinary little-endian AArch64 ELF64 ET_DYN is admitted")
    require(phoff == 64 and ps == 56 and 1 <= pn <= 32 and
            ss == 64 and sn == len(_SECTIONS) + 1 and 0 < si < sn and shoff % 8 == 0,
            "bounded ordinary complete header tables are required")
    ph_range = _extent(phoff, pn * ps, len(data), "program headers")
    sh_range = _extent(shoff, sn * ss, len(data), "section headers")
    require(sh_range[1] == len(data), "section table must exactly end the PIE file")
    _disjoint([(0, 64), ph_range, sh_range], "ELF header tables")
    rows = [_unpack(data, "<IIQQQQIIQQ", shoff + i * ss) for i in range(sn)]
    require(rows[0] == (0,) * 10, "null section must be empty")
    names_row = rows[si]
    require(names_row[1:4] == (3, 0, 0), "unallocated section-name strings required")
    a, b = _extent(names_row[4], names_row[5], len(data), "section strings")
    names = data[a:b]
    require(names[:1] == b"\0" and names[-1:] == b"\0", "complete section strings required")
    sections, file_ranges = {}, []
    for index, row in enumerate(rows[1:], 1):
        no, kind, sf, address, offset, size, link, info, alignment, entsize = row
        name = _string(names, no)
        require(name not in sections and name in _SECTIONS and (kind, sf) == _SECTIONS[name],
                "unknown, duplicate or changed section shape")
        require(size > 0 and link < sn and alignment in (0, 1, 2, 4, 8, 16, 32, 64, 4096, 16384),
                "section size/link/alignment is outside the restricted profile")
        require(alignment <= 1 or address % alignment == 0, "section virtual alignment differs")
        _extent(address, size, _U64_END, "section virtual range")
        if kind != 8:
            interval = _extent(offset, size, len(data), "section file range")
            require(alignment <= 1 or offset % alignment == 0, "section file alignment differs")
            require(not any(_overlap(interval, r) for r in ((0, 64), ph_range, sh_range)),
                    "section aliases an ELF header table")
            file_ranges.append(interval)
        else:
            require(offset <= len(data), "NOBITS offset escapes the file")
        if not sf & 2:
            require(address == 0, "unallocated section has a virtual address")
        sections[name] = {"index": index, "row": row}
    require(set(sections) == set(_SECTIONS) and sections[".shstrtab"]["index"] == si,
            "all and only the declared NDK sections are required")
    _disjoint(file_ranges, "file-backed sections")

    def section(name):
        return sections[name]["row"]

    def contents(name):
        r = section(name)
        return data[r[4]:r[4] + r[5]]

    programs = [_unpack(data, "<IIQQQQQQ", phoff + i * ps) for i in range(pn)]
    kinds, loads = {}, []
    for index, row in enumerate(programs):
        kind, prot, offset, va, physical, files, memory, alignment = row
        require(kind in (1, 2, 3, 4, 6, 0x6474e550, 0x6474e551, 0x6474e552),
                "unreviewed program header")
        kinds.setdefault(kind, []).append((index, row))
        require(physical == va, "program physical and virtual metadata differ")
        if kind == 1:
            require(prot in (4, 5, 6) and 0 < files <= memory and
                    alignment in (4096, 8192, 16384, 32768, 65536) and
                    offset % alignment == va % alignment, "invalid or writable-executable LOAD")
            fr = _extent(offset, files, len(data), "LOAD file range")
            vr = _extent(va, memory, _U64_END, "LOAD virtual range")
            loads.append({"index": index, "flags": prot, "offset": offset, "vaddr": va,
                          "filesz": files, "memsz": memory, "align": alignment,
                          "file_range": fr, "virtual_range": vr})
    require(len(loads) == 4 and [r["flags"] for r in loads] == [4, 5, 6, 6] and
            loads[0]["offset"] == loads[0]["vaddr"] == 0,
            "the explicit R/RX/RW/RW PIE LOAD shape is required")
    require(set(kinds) == {1, 2, 3, 4, 6, 0x6474e550, 0x6474e551, 0x6474e552}
            and all(len(v) == 1 for k, v in kinds.items() if k != 1),
            "each auxiliary program header must occur exactly once")
    _disjoint([r["file_range"] for r in loads], "literal LOAD file ranges")
    _disjoint([r["virtual_range"] for r in loads], "literal LOAD virtual ranges")
    pages = [(r["vaddr"] // PAGE_BYTES * PAGE_BYTES,
              (r["vaddr"] + r["memsz"] + PAGE_BYTES - 1) // PAGE_BYTES * PAGE_BYTES)
             for r in loads]
    _disjoint(pages, "4096-byte LOAD virtual pages")

    def mapping(va, size, prot, *, file_backed=True):
        end = _extent(va, size, _U64_END, "mapped virtual range")[1]
        found = [r for r in loads if (prot is None or r["flags"] == prot) and
                 r["vaddr"] <= va and end <= r["vaddr"] + (r["filesz"] if file_backed else r["memsz"])]
        require(len(found) == 1, "range lacks one complete compatible LOAD mapping")
        r = found[0]
        return r, r["offset"] + va - r["vaddr"]

    for name, item in sections.items():
        r = item["row"]
        if r[2] & 2:
            prot = 5 if r[2] & 4 else 6 if r[2] & 1 else 4
            load, offset = mapping(r[3], r[5], prot, file_backed=r[1] != 8)
            if r[1] != 8:
                require(offset == r[4], "section and LOAD disagree on exact bytes")
    require(entry and entry % 4 == 0, "entry must be an aligned nonzero address")
    mapping(entry, 4, 5)
    phdr = kinds[6][0][1]
    require(phdr == (6, 4, phoff, phoff, phoff, pn * ps, pn * ps, 8),
            "PHDR does not name the complete original program table")
    mapping(phoff, pn * ps, 4)
    require(kinds[0x6474e551][0][1] in (
        (0x6474e551, 6, 0, 0, 0, 0, 0, 0),
        (0x6474e551, 6, 0, 0, 0, 0, 0, 16)), "nonexecuting stack declaration required")

    def section_header(kind, name, prot, alignment):
        r = section(name)
        require(kinds[kind][0][1] == (kind, prot, r[4], r[3], r[3], r[5], r[5], alignment),
                "auxiliary program header differs from its complete section")

    section_header(3, ".interp", 4, 1)
    section_header(2, ".dynamic", 6, 8)
    section_header(4, ".note.android.ident", 4, 4)
    section_header(0x6474e550, ".eh_frame_hdr", 4, 4)
    require(contents(".interp") == b"/system/bin/linker64\0", "different Android interpreter")
    note = contents(".note.android.ident")
    require(len(note) == 152 and _unpack(note, "<III", 0) == (8, 132, 1)
            and note[12:20] == b"Android\0", "different Android identification note")
    dynamic, padding = section(".dynamic"), section(".relro_padding")
    relro = kinds[0x6474e552][0][1]
    require(relro == (0x6474e552, 4, dynamic[4], dynamic[3], dynamic[3],
                     padding[3] - dynamic[3], padding[3] + padding[5] - dynamic[3], 1),
            "RELRO must completely cover the dynamic/GOT/padding interval")
    require(relro[3] + relro[6] == ((relro[3] + relro[6] + PAGE_BYTES - 1) // PAGE_BYTES) * PAGE_BYTES,
            "RELRO end must be a page boundary")
    mapping(relro[3], relro[6], 6, file_backed=False)
    for name in (".dynamic", ".got", ".got.plt", ".relro_padding"):
        r = section(name)
        require(relro[3] <= r[3] and r[3] + r[5] <= relro[3] + relro[6],
                "loader metadata escapes RELRO")

    ds = contents(".dynstr")
    require(ds[:1] == b"\0" and ds[-1:] == b"\0", "complete dynamic strings required")
    sr = section(".dynsym")
    require(sr[9] == 24 and sr[5] % 24 == 0 and 2 <= sr[5] // 24 <= 256
            and sr[6] == sections[".dynstr"]["index"] and sr[7] == 1,
            "closed bounded dynamic symbols required")
    dyn_symbols, dyn_names = [], set()
    for i in range(sr[5] // 24):
        sym = _unpack(data, "<IBBHQQ", sr[4] + i * 24)
        name = _string(ds, sym[0])
        if i == 0:
            require(sym == (0,) * 6, "dynamic null symbol must be empty")
        else:
            require(name and name not in dyn_names and sym[1] in (0x11, 0x12)
                    and sym[2:] == (0, 0, 0, 0), "only unique ordinary undefined dynamic imports are admitted")
            dyn_names.add(name)
        dyn_symbols.append({"name": name, "type": sym[1] & 15})
    require(export not in dyn_names, "the HIA definition must not be dynamically interposable")

    tags, needed_offsets, dynamic_rows, debug_slot = {}, [], [], None
    require(dynamic[9] == 16 and dynamic[5] % 16 == 0 and dynamic[5] <= 128 * 16
            and dynamic[6] == sections[".dynstr"]["index"], "bounded complete dynamic table required")
    for i in range(dynamic[5] // 16):
        tag, value = _unpack(data, "<qQ", dynamic[4] + i * 16)
        require(tag in _DYNAMIC_TAGS and (tag == 1 or tag not in tags), "unknown or duplicate dynamic tag")
        require((tag == 0) == (i == dynamic[5] // 16 - 1), "DT_NULL must terminate the complete table")
        dynamic_rows.append({"tag": tag, "value": value})
        if tag == 1:
            needed_offsets.append(value)
        else:
            tags[tag] = value
        if tag == 21:
            debug_slot = dynamic[3] + i * 16 + 8
    require(set(tags) | {1} == _DYNAMIC_TAGS and tags[0] == tags[21] == 0 and
            tags[30] == 8 and tags[0x6ffffffb] == 0x08000001,
            "exact NOW/PIE flags and complete supported dynamic tags are required")
    needed = [_string(ds, x) for x in needed_offsets]
    require(needed == ["libdl.so", "libc.so"], "only the declared ordered Android runtime dependencies are admitted")
    pairs = (
        (5, ".dynstr"), (6, ".dynsym"), (7, ".rela.dyn"), (23, ".rela.plt"),
        (3, ".got.plt"), (0x6ffffef5, ".gnu.hash"),
        (0x6ffffff0, ".gnu.version"), (0x6ffffffe, ".gnu.version_r"),
    )
    for tag, name in pairs:
        r = section(name)
        require(tags[tag] == r[3] and mapping(tags[tag], r[5], 6 if name == ".got.plt" else 4)[1] == r[4],
                "dynamic pointer does not name the complete inspected table")
    require(tags[8] == section(".rela.dyn")[5] and tags[2] == section(".rela.plt")[5]
            and tags[9] == 24 and tags[11] == 24 and tags[10] == len(ds) and tags[20] == 7,
            "dynamic sizes or entry formats differ")

    # The file exports no dynamic definitions: GNU hash is correspondingly
    # empty, rather than an unparsed alternative source of symbol extents.
    gh = contents(".gnu.hash")
    require(len(gh) == 28 and _unpack(gh, "<IIIIQI", 0) == (1, len(dyn_symbols), 1, 26, 0, 0)
            and section(".gnu.hash")[6] == sections[".dynsym"]["index"],
            "empty bounded GNU hash for the exact undefined-only table required")
    versions = contents(".gnu.version")
    require(section(".gnu.version")[6] == sections[".dynsym"]["index"] and
            versions == b"\0\0" + b"\2\0" * (len(dyn_symbols) - 1), "unsupported symbol version indices")
    vn = contents(".gnu.version_r")
    require(len(vn) == 32 and tags[0x6fffffff] == 1
            and section(".gnu.version_r")[6] == sections[".dynstr"]["index"],
            "one complete ordinary version requirement required")
    version, count, lib, aux, nxt = _unpack(vn, "<HHIII", 0)
    vhash, vflags, other, vname, vnext = _unpack(vn, "<IHHII", 16)
    require((version, count, aux, nxt, vhash, vflags, other, vnext) == (1, 1, 16, 0, 0x50d63, 0, 2, 0)
            and _string(ds, lib) == "libc.so" and _string(ds, vname) == "LIBC",
            "unsupported version chain or runtime contract")

    # Static symbols locate complete file functions; they never grant a loaded
    # identity or replace the actual object-byte comparison.
    sy = section(".symtab")
    require(sy[9] == 24 and sy[5] % 24 == 0 and 1 < sy[5] // 24 <= 4096 and
            sy[6] == sections[".strtab"]["index"] and 0 < sy[7] < sy[5] // 24,
            "bounded complete ordinary symbols required")
    strings = contents(".strtab")
    require(strings[:1] == b"\0" and strings[-1:] == b"\0", "complete ordinary strings required")
    symbols, functions = [], []
    for i in range(sy[5] // 24):
        no, info, vis, sec, value, size = _unpack(data, "<IBBHQQ", sy[4] + i * 24)
        name = _string(strings, no)
        require(info >> 4 in (0, 1, 2) and info & 15 in (0, 1, 2, 3, 4)
                and vis in (0, 1, 2, 3) and (sec < sn or sec == 0xfff1),
                "unsupported ordinary symbol kind")
        require((info >> 4 == 0) == (i < sy[7]), "local/global symbol boundary differs")
        if i == 0:
            require((no, info, vis, sec, value, size) == (0,) * 6, "ordinary null symbol must be empty")
        elif sec == 0:
            matches = [r for r in dyn_symbols if r["name"] == name and r["type"] == info & 15]
            require(name and len(matches) == 1 and value == size == vis == 0,
                    "undefined ordinary symbol differs from the inspected dynamic import")
        if info & 15 == 2 and sec != 0:
            require(0 < sec < sn and size > 0 and value % 4 == size % 4 == 0 and
                    rows[sec][1:3] == (1, 6) and rows[sec][3] <= value and
                    value + size <= rows[sec][3] + rows[sec][5], "complete function escapes executable section")
            _extent(value, size, _U64_END, "function")
            functions.append((value, value + size))
        symbols.append({"name": name, "info": info, "visibility": vis, "section": sec,
                        "value": value, "size": size, "file_offset": sy[4] + i * 24})
    _disjoint(functions, "defined function symbol extents")

    def function(name):
        found = [r for r in symbols if r["name"] == name]
        require(len(found) == 1, "function name must have one ordinary definition")
        r = found[0]
        require(r["info"] == 0x12 and r["visibility"] == 0 and
                r["section"] == sections[".text"]["index"] and r["size"] > 0,
                "one default-visible global .text function required")
        load, offset = mapping(r["value"], r["size"], 5)
        require(offset == section(".text")[4] + r["value"] - section(".text")[3],
                "symbol, section and LOAD select different file bytes")
        return r, load, offset

    selected, rx, offset = function(export)
    caller, _, caller_offset = function("main")
    start, _, _ = function("_start")
    require(entry == start["value"] and selected["size"] == len(expected_text),
            "entry or complete selected function size differs")
    text = data[offset:offset + selected["size"]]
    require(text == expected_text, "every final function byte must equal the supplied object text")
    decoded = decode_arm64_scalar(text)
    require(all(r.operation in _POSITION_INDEPENDENT_OPERATIONS for r in decoded),
            "selected text uses an unreviewed position-dependent operation")
    calls = []
    for i in range(0, caller["size"], 4):
        word, = _unpack(data, "<I", caller_offset + i)
        if word & 0xfc000000 != 0x94000000:
            continue
        delta = word & 0x03ffffff
        if delta & 0x02000000:
            delta -= 0x04000000
        pc = caller["value"] + i
        target = pc + delta * 4
        _extent(target, 4, _U64_END, "BL destination")
        if target == selected["value"]:
            mapping(pc + 4, 4, 5)
            calls.append({"caller_offset": i, "file_offset": caller_offset + i,
                          "virtual_address": pc, "word": f"{word:08x}",
                          "destination_virtual_address": target, "return_virtual_address": pc + 4})
    require(len(calls) == 8, "this finite C caller profile requires exactly eight direct BL encodings")

    # Loader writes are interpreted from PT_DYNAMIC, then joined to complete
    # section-backed tables. Checking only SHT_RELA or a write's first byte is
    # insufficient. Unknown formats (REL/RELR/APS2), TLS and IFUNC are rejected
    # above by the closed tags and below by the exact relocation types.
    writes, relocation_rows, used = [], [], set()
    relocation_ranges = []
    for name, required in ((".rela.dyn", (1027, 1025)), (".rela.plt", (1026,))):
        r = section(name)
        require(r[9] == 24 and r[5] % 24 == 0 and r[5] // 24 <= 1024 and
                r[6] == sections[".dynsym"]["index"] and
                r[7] == (sections[".got.plt"]["index"] if name == ".rela.plt" else 0),
                "complete bounded RELA section metadata required")
        relocation_ranges.append((r[3], r[3] + r[5]))
        for i in range(r[5] // 24):
            place, info, addend = _unpack(data, "<QQq", r[4] + i * 24)
            typ, sym = info & 0xffffffff, info >> 32
            require(typ in required and sym < len(dyn_symbols) and place % 8 == 0,
                    "unsupported dynamic relocation type/symbol/alignment")
            end = _extent(place, 8, _U64_END, "complete relocation write")[1]
            mapping(place, 8, 6)
            owners = [s for s in (".got", ".got.plt", ".data")
                      if section(s)[3] <= place and end <= section(s)[3] + section(s)[5]]
            require(len(owners) == 1 and not _overlap((place, end), (rx["vaddr"], rx["vaddr"] + rx["memsz"])),
                    "dynamic write escapes data or overlaps executable bytes")
            if typ == 1027:
                require(sym == 0 and addend >= 0 and name == ".rela.dyn",
                        "RELATIVE must use the null symbol and a mapped nonnegative addend")
                mapping(addend, 1, None)
            else:
                require(sym > 0 and addend == 0 and sym not in used and
                        dyn_symbols[sym]["type"] == (1 if typ == 1025 else 2),
                        "dynamic symbol write has a different import/addend contract")
                used.add(sym)
                require(owners[0] == (".got" if typ == 1025 else ".got.plt"),
                        "GLOB_DAT/JUMP_SLOT must stay in its declared GOT")
            writes.append((place, end))
            relocation_rows.append({"table": name, "index": i, "place": place, "write_bytes": 8,
                                    "type": typ, "symbol_index": sym,
                                    "symbol": dyn_symbols[sym]["name"], "addend": addend})
    relatives = [r for r in relocation_rows if r["table"] == ".rela.dyn"]
    count = tags[0x6ffffff9]
    require(0 < count <= len(relatives) and all(
        (r["type"] == 1027) == (i < count) for i, r in enumerate(relatives)),
        "RELACOUNT must match exactly the leading RELATIVE records")
    require(used == set(range(1, len(dyn_symbols))), "every inspected dynamic import must have its unique declared write")
    _disjoint(relocation_ranges, "dynamic relocation tables")
    got = section(".got.plt")
    require(got[5] >= 24 and contents(".got.plt")[:24] == bytes(24),
            "three initial reserved PLT GOT slots required")
    # Include both the debug value slot and possible reserved GOT bookkeeping.
    # They are not RELA entries and must not be forgotten in the write boundary.
    for address, size in ((debug_slot, 8), (got[3], 24)):
        mapping(address, size, 6)
        writes.append(_extent(address, size, _U64_END, "loader bookkeeping write"))
    _disjoint(writes, "all described loader write ranges")
    for a, b in writes:
        require(not any(_overlap((a, b), (r["vaddr"], r["vaddr"] + r["memsz"]))
                        for r in loads if r["flags"] == 5),
                "described loader write overlaps an executable LOAD")
    alignment = max(r["align"] for r in loads)
    high = max(end for _, end in pages)
    # This profile conservatively keeps even the rounded exclusive end below
    # 2**64. Then B=0 exists and every declared inclusive bias bound is >=0.
    require(high < _U64_END, "nonempty strict 64-bit load-bias interval required")
    return text, {
        "elf_type": "ET_DYN", "machine": "EM_AARCH64", "byte_order": "little",
        "entry_symbol": export, "function_file_offset": offset,
        "function_virtual_address": selected["value"], "function_bytes": selected["size"],
        "symbol_table_index": sections[".symtab"]["index"],
        "symbol_file_offset": selected["file_offset"],
        "section_index": selected["section"], "load_segment_index": rx["index"],
        "elf_entry_virtual_address": entry, "loads": loads,
        "declared_page_bytes": PAGE_BYTES, "declared_virtual_pages": pages,
        "file_pages_may_alias": True, "private_loader_mappings_assumed": True,
        "load_bias": {"minimum": 0, "alignment": alignment,
                      "maximum_inclusive": _U64_END - 1 - high,
                      "platform_mapping_admissibility_assumed": True,
                      "physical_value_observed": False},
        "interpreter": "/system/bin/linker64", "needed_libraries": needed,
        "dynamic_entries": dynamic_rows, "dynamic_imports": dyn_symbols[1:],
        "dynamic_relocations": relocation_rows,
        "loader_bookkeeping_writes": [
            {"kind": "DT_DEBUG_value", "virtual_address": debug_slot, "bytes": 8},
            {"kind": "PLTGOT_reserved_slots", "virtual_address": got[3], "bytes": 24}],
        "all_described_write_ranges": writes,
        "described_loader_writes_disjoint_from_rx": True,
        "dynamic_definition_or_ifunc_present": False,
        "nonexecuting_stack_declared": True, "relro_declared": True, "bind_now_declared": True,
        "caller": {"symbol": "main", "virtual_address": caller["value"],
                   "file_offset": caller_offset, "bytes": caller["size"],
                   "direct_bl_encodings": calls,
                   "reachability_or_argument_setup_proved": False},
        "position_independent_decoded_operations": sorted({r.operation for r in decoded}),
        "uniform_bias_preserves_declared_relations": True,
        "loaded_image_checked": False, "runtime_mapping_permissions_checked": False,
        "loader_implementation_proved": False, "whole_abi_proved": False,
    }


def bind_arm64_scalar_pie_image(object_bytes, final_bytes, export, target):
    """Consume complete immutable supplied bytes without loading any image."""
    require(type(target) is str and target == TARGET, "PIE profile supports only aarch64-linux-android")
    require(type(final_bytes) is bytes and 64 <= len(final_bytes) <= MAX_FINAL_BYTES,
            "final PIE must be immutable bytes between 64 bytes and 16 MiB")
    bound_object = bind_arm64_scalar_object(object_bytes, export, target)
    text, record = _elf(final_bytes, export, bound_object.text)
    record.update(profile=PROFILE, target=target, format="ELF64",
                  object_sha256=sha256(object_bytes).hexdigest(), object_bytes=len(object_bytes),
                  final_image_sha256=sha256(final_bytes).hexdigest(), final_image_bytes=len(final_bytes),
                  text_sha256=sha256(text).hexdigest(), final_function_bytes_bound=True,
                  whole_final_executable_semantics_proved=False, execution_authority_granted=False)
    return BoundArm64PieImage(text, _canonical(bound_object.binding), _canonical(record))

