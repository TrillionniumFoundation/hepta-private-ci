"""Independent ELF binding for the opt-in, zero-import scalar leaf profile.

This closed GNU-ld layout is deliberately separate from the existing two-
function/abort profile.  The loader's program headers, dynamic pointers and
lookup tables are checked against the same file bytes as the sole function.
No producer symbol map, disassembler output or previous receipt is trusted.
"""
from __future__ import annotations

from hashlib import sha256
import struct

from .elf_shared_abi import inspect_owned_shared_elf
from .hia_safe_core_elf import _ELF, _elf_hash, _functions, _gnu_hash, require


LEAF_LAYOUT = "hia.safe-core.pure-u8-scalar-leaf.elf.x86_64.v1"


def _lookup_tables(final, tags, export):
    """Check the actual loader lookup paths for the one defined symbol."""
    table = final.section(".hash", 5)
    require(tags[4] == table["addr"] and table["size"] >= 8,
            "leaf SysV hash authority differs")
    buckets, chains = struct.unpack_from("<II", table["data"])
    require(1 <= buckets <= 64 and chains == 2 and
            table["size"] == 8 + 4 * (buckets + chains), "leaf SysV hash shape differs")
    words = struct.unpack("<" + "I" * (buckets + chains), table["data"][8:])
    expected = [0] * buckets
    expected[_elf_hash(export) % buckets] = 1
    require(words == tuple(expected + [0, 0]), "leaf SysV lookup differs")

    table = final.section(".gnu.hash", 0x6ffffff6)
    require(tags[0x6ffffef5] == table["addr"] and table["size"] >= 16,
            "leaf GNU hash authority differs")
    count, first, bloom_size, shift = struct.unpack_from("<IIII", table["data"])
    require(1 <= count <= 64 and first == 1 and bloom_size in {1, 2, 4, 8} and shift < 32 and
            table["size"] == 16 + bloom_size * 8 + count * 4 + 4,
            "leaf GNU hash shape differs")
    bloom = list(struct.unpack_from("<" + "Q" * bloom_size, table["data"], 16))
    buckets = list(struct.unpack_from("<" + "I" * count, table["data"], 16 + bloom_size * 8))
    chain = struct.unpack_from("<I", table["data"], table["size"] - 4)[0]
    value = _gnu_hash(export)
    expected_bloom, expected_buckets = [0] * bloom_size, [0] * count
    expected_bloom[(value // 64) % bloom_size] = (1 << (value % 64)) | (1 << ((value >> shift) % 64))
    expected_buckets[value % count] = 1
    require(bloom == expected_bloom and buckets == expected_buckets and chain == value | 1,
            "leaf GNU lookup does not resolve the sole export")


def _sections(elf, expected):
    require(set(elf.by_name) == set(expected), "leaf section inventory differs")
    for name, (kind, flags) in expected.items():
        section = elf.section(name, kind)
        require(section["flags"] == flags, "leaf section flags differ: " + name)
    spans = sorted((s["offset"], s["offset"] + s["size"])
                   for s in elf.sections if s["size"])
    require(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])),
            "leaf file sections overlap")


def bind_scalar_leaf_artifact(object_bytes, final_bytes, export):
    """Bind a whole single-function object to its zero-relocation load image.

    This establishes layout/custody only.  The separate byte decoder and SMT
    model must establish the pure leaf instruction and Core semantics before
    loading.  This function neither emits nor executes machine code.
    """
    return _bind_zero_import_scalar_artifact(object_bytes, final_bytes, export,
                                            layout=LEAF_LAYOUT)


def _bind_zero_import_scalar_artifact(object_bytes, final_bytes, export, *,
                                      layout, internal_prefix=False):
    """Common closed loader checks; callers separately admit machine control flow.

    The public leaf entry keeps its exact whole-function symbol requirement.
    A different explicit profile may admit an unsymbolized internal prefix and
    one public wrapper covering the remaining suffix. Every text byte is still
    bound to the same unique executable mapping; this helper admits no imports,
    relocations, extra dynamic symbols, loader hooks or writable code.
    """
    require(type(internal_prefix) is bool, "explicit closed text partition required")
    obj, final = _ELF(object_bytes, 1), _ELF(final_bytes, 3)
    abi = inspect_owned_shared_elf(final_bytes, (export,))
    require(abi["unresolved_imports"] == [], "leaf images cannot import functions")
    _sections(obj, {"": (0, 0), ".text": (1, 6), ".rela.text": (4, 0),
                    ".symtab": (2, 0), ".strtab": (3, 0), ".shstrtab": (3, 0),
                    ".note.GNU-stack": (1, 0)})
    _sections(final, {"": (0, 0), ".hash": (5, 2), ".gnu.hash": (0x6ffffff6, 2),
                      ".dynsym": (11, 2), ".dynstr": (3, 2), ".text": (1, 6),
                      ".eh_frame": (1, 2), ".dynamic": (6, 3), ".symtab": (2, 0),
                      ".strtab": (3, 0), ".shstrtab": (3, 0)})
    source, linked = obj.section(".text"), final.section(".text")
    require(source["addr"] == 0 and 0 < source["size"] <= 65536 and
            source["size"] == linked["size"] and source["data"] == linked["data"],
            "leaf object and final text must match without relocations")
    require(source["align"] == linked["align"] == 16 and
            source["link"] == source["info"] == linked["link"] == linked["info"] == 0,
            "leaf text metadata differs")
    require(obj.section(".note.GNU-stack")["size"] == 0 and
            final.section(".eh_frame")["size"] == 0, "leaf stack/unwind metadata differs")
    relocations = obj.section(".rela.text")
    require(relocations["size"] == 0 and relocations["entsize"] == 24 and
            relocations["info"] == source["index"] and
            relocations["link"] == obj.section(".symtab")["index"],
            "leaf object must have zero relocations")

    null = {"name": "", "info": 0, "other": 0, "shndx": 0, "value": 0, "size": 0}
    source_symbols = obj.symbols(".symtab")
    require(len(source_symbols) == 3, "closed scalar object symbol count differs")
    entry = source_symbols[2]["value"] if internal_prefix else 0
    require((0 < entry < source["size"]) if internal_prefix else entry == 0,
            "closed scalar body/wrapper partition differs")
    src = {"name": export, "info": 18, "other": 0, "shndx": source["index"],
           "value": entry, "size": source["size"] - entry}
    dst = dict(src, shndx=linked["index"], value=linked["addr"] + entry)
    dynamic = final.section(".dynamic")
    require(source_symbols == [null,
            {"name": "", "info": 3, "other": 0, "shndx": source["index"], "value": 0, "size": 0}, src],
            "closed scalar object must contain exactly its public function suffix")
    require(final.symbols(".symtab") == [null,
            {"name": "_DYNAMIC", "info": 1, "other": 0, "shndx": dynamic["index"],
             "value": dynamic["addr"], "size": 0}, dst] and
            final.symbols(".dynsym") == [null, dst],
            "leaf final function, import or dynamic symbol inventory differs")
    require(_functions(obj, source, ".symtab") == {export: src} and
            _functions(final, linked, ".symtab") == {export: dst},
            "closed scalar public function extent differs")
    for elf in (obj, final):
        require(elf.section(".symtab")["info"] == 2 and
                elf.section(".symtab")["link"] == elf.section(".strtab")["index"],
                "leaf static symbol metadata differs")
    symbols, strings = final.section(".dynsym"), final.section(".dynstr")
    require(symbols["info"] == 1 and symbols["link"] == strings["index"] and
            strings["data"] == b"\0" + export.encode("ascii") + b"\0" and
            dynamic["link"] == strings["index"] and dynamic["entsize"] == 16,
            "leaf dynamic symbol/string metadata differs")
    for name in (".hash", ".gnu.hash"):
        require(final.section(name)["link"] == symbols["index"], "leaf hash table links differ")

    loads = [s for s in final.segments if s["type"] == 1]
    require(len(final.segments) == 7 and [s["flags"] for s in loads] == [4, 5, 4, 6],
            "leaf load-segment inventory differs")
    readonly, executable, empty, writable = loads
    require(readonly["offset"] == readonly["addr"] == 0,
            "leaf read-only load must contain the ELF authorities")
    for name in (".hash", ".gnu.hash", ".dynsym", ".dynstr"):
        require(final.load_binding(final.section(name), 4) == readonly,
                "leaf loader metadata is not in the read-only mapping")
    require(readonly["filesz"] == max(final.section(n)["addr"] + final.section(n)["size"]
            for n in (".hash", ".gnu.hash", ".dynsym", ".dynstr")),
            "leaf read-only load has unbound trailing bytes")
    require(final.load_binding(linked, 5) == executable and
            (executable["offset"], executable["addr"], executable["filesz"]) ==
            (linked["offset"], linked["addr"], linked["size"]),
            "leaf executable mapping must contain exactly the whole function")
    require(empty["filesz"] == empty["memsz"] == 0 and
            (empty["offset"], empty["addr"]) ==
            (final.section(".eh_frame")["offset"], final.section(".eh_frame")["addr"]),
            "leaf empty read-only load differs")
    require(final.load_binding(dynamic, 6) == writable and
            (writable["offset"], writable["addr"], writable["filesz"]) ==
            (dynamic["offset"], dynamic["addr"], dynamic["size"]),
            "leaf writable mapping must contain only the dynamic table")

    authorities = [s for s in final.segments if s["type"] == 2]
    require(len(authorities) == 1 and authorities[0] ==
            dict(type=2, flags=6, offset=dynamic["offset"], addr=dynamic["addr"],
                 filesz=dynamic["size"], memsz=dynamic["size"], align=8),
            "leaf PT_DYNAMIC is not the checked dynamic table")
    stacks = [s for s in final.segments if s["type"] == 0x6474E551]
    require(stacks == [dict(type=0x6474E551, flags=6, offset=0, addr=0, filesz=0, memsz=0, align=16)],
            "leaf requires one non-executable stack authority")
    relros = [s for s in final.segments if s["type"] == 0x6474E552]
    require(relros == [dict(type=0x6474E552, flags=4, offset=dynamic["offset"], addr=dynamic["addr"],
                           filesz=dynamic["size"], memsz=dynamic["size"], align=1)],
            "leaf RELRO does not match the writable loader table")
    # The loader rounds BOTH boundaries down.  Containment in raw RELRO
    # bytes is insufficient unless the table ends inside protected pages.
    protected_start = dynamic["addr"] // 4096 * 4096
    protected_end = (dynamic["addr"] + dynamic["size"]) // 4096 * 4096
    require(protected_start < protected_end and
            dynamic["addr"] + dynamic["size"] <= protected_end and
            (protected_end <= executable["addr"] // 4096 * 4096 or
             protected_start >= (executable["addr"] + executable["memsz"] + 4095) // 4096 * 4096),
            "leaf dynamic table is outside effective RELRO protection")

    expected_tags = {4: final.section(".hash")["addr"], 0x6ffffef5: final.section(".gnu.hash")["addr"],
                     5: strings["addr"], 6: symbols["addr"], 10: strings["size"], 11: 24,
                     30: 8, 0x6ffffffb: 1}
    require(0 < dynamic["size"] <= 4096 and dynamic["size"] % 16 == 0,
            "leaf dynamic table extent differs")
    tags, terminated = {}, False
    for at in range(0, dynamic["size"], 16):
        tag, value = struct.unpack_from("<QQ", dynamic["data"], at)
        if tag == 0:
            require(dynamic["data"][at:] == b"\0" * (dynamic["size"] - at),
                    "nonzero leaf dynamic bytes follow DT_NULL")
            terminated = True
            break
        require(tag in expected_tags and tag not in tags,
                "leaf dynamic table has a dependency, relocation, hook or duplicate authority")
        tags[tag] = value
    require(terminated and tags == expected_tags, "leaf dynamic loader authorities differ")
    _lookup_tables(final, tags, export)
    return {"text": linked["data"], "text_vaddr": linked["addr"], "entry": entry, "calls": {},
            "binding": {"layout": layout, "object_sha256": sha256(object_bytes).hexdigest(),
                        "final_image_sha256": sha256(final_bytes).hexdigest(),
                        "linked_text_sha256": sha256(linked["data"]).hexdigest(),
                        "linked_text_file_offset": linked["offset"], "linked_text_vaddr": linked["addr"],
                        "relocations": [], "entry_offset": entry, "entry_symbol": export,
                        "dynamic_binding": "NOW", "dynamic_imports": [],
                        "external_semantics": "no imported calls or loader hooks",
                        "effective_relro_vaddr": [protected_start, protected_end]}}
