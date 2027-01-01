"""Closed object binding for the real HIA producer's explicit scalar call profiles.

HIA puts private bodies in one text prefix and exports only a SysV wrapper.
This parser derives the complete body partition from decoded call targets and
returns, rather than accepting a producer-supplied map. It does not establish
producer provenance or Core semantics. Those are separate obligations.
"""
from __future__ import annotations

from hashlib import sha256

from .hia_safe_core_elf import _ELF, require
from .hia_safe_core_leaf_elf import _bind_zero_import_scalar_artifact, _sections
from .hia_safe_core_x64 import decode


HIA_SOURCE_SCALAR_CALL_LAYOUT = "hia.safe-core.pure-u8-hia-source-scalar-calls.elf.x86_64.v1"
HIA_SOURCE_U32_SCALAR_CALL_LAYOUT = "hia.safe-core.pure-u32-hia-source-scalar-calls.elf.x86_64.v1"
MAX_SOURCE_CALLS = 32


def _partition(text, entry, function_count, *, u32=False):
    require(type(u32) is bool, "explicit HIA scalar instruction selection required")
    require(type(function_count) is int and 2 <= function_count <= 4,
            "HIA source calls require two to four independently admitted functions")
    code = decode(text, selfhost_scalar_forms=True, selfhost_u32_forms=u32,
                  selfhost_u32_arithmetic_forms=u32)
    require(0 in code and entry in code,
            "HIA body and public wrapper must start on exact instruction boundaries")
    require(all(instruction.op not in {"jmp", "jcc", "ud2"} for instruction in code.values()),
            "HIA source call text must be straight-line and return normally")
    calls = {pc: instruction.args[0] for pc, instruction in code.items()
             if instruction.op == "call"}
    require(function_count <= len(calls) <= MAX_SOURCE_CALLS + 1,
            "HIA source machine call inventory is outside the finite profile")
    starts = sorted(set(calls.values()))
    require(len(starts) == function_count and starts[0] == 0 and
            all(target in code and 0 <= target < entry for target in starts),
            "HIA calls must identify every private body and no public wrapper")
    ends = starts[1:] + [entry]
    ranges = list(zip(starts, ends)) + [(entry, len(text))]
    graph = {}
    for start, end in ranges:
        rows = [(pc, instruction) for pc, instruction in code.items() if start <= pc < end]
        require(rows and rows[0][0] == start and
                rows[-1][0] + rows[-1][1].size == end and
                rows[-1][1].op == "ret" and
                sum(instruction.op == "ret" for _, instruction in rows) == 1,
                "HIA body partition must completely cover one normally returning body per range")
        graph[start] = [calls[pc] for pc, _ in rows if pc in calls]
    require(len(graph[entry]) == 1, "HIA public wrapper must make exactly one internal call")
    visiting, reached = set(), set()

    def visit(start):
        require(start in graph and start not in visiting,
                "HIA machine call graph is recursive or unresolved")
        if start in reached:
            return
        visiting.add(start)
        for target in graph[start]:
            visit(target)
        visiting.remove(start)
        reached.add(start)

    visit(entry)
    require(reached == set(graph), "HIA machine text contains an unreachable private body")
    return calls, {
        "internal_body_count": function_count,
        "internal_body_ranges": [list(pair) for pair in zip(starts, ends)],
        "public_wrapper_range": [entry, len(text)],
        "internal_calls": [{"pc": pc, "target": target} for pc, target in calls.items()],
        "machine_call_graph": [{"entry_offset": start, "targets": graph[start]}
                               for start, _ in ranges],
        "instruction_profile": ("selfhost-scalar-exact-stack-probe-u32-normalization-add-sub.v1"
                                if u32 else "selfhost-scalar-exact-stack-probe-and-rax-mask.v1"),
    }


def bind_hia_source_scalar_call_object(object_bytes, export, function_count):
    """Parse the complete zero-import object, independently of any final linker.

    The caller supplies the function count only after fresh Core admission.
    This interface is signature-agnostic: shared and static consumers must
    separately constrain the public entry's actual source/ABI signature.
    """
    return _bind_hia_source_scalar_call_object(object_bytes, export, function_count, u32=False)


def bind_hia_source_u32_scalar_call_object(object_bytes, export, function_count):
    """Select explicit u32 zero-extension and ADD/SUB EAX,ECX instruction profiles.

    This supplies no source signature or execution authority. The existing u8
    parser keeps its original decoder selection and cannot admit this move.
    """
    return _bind_hia_source_scalar_call_object(object_bytes, export, function_count, u32=True)


def _bind_hia_source_scalar_call_object(object_bytes, export, function_count, *, u32):
    require(type(u32) is bool, "explicit HIA scalar instruction selection required")
    require(type(export) is str and 0 < len(export) <= 256,
            "HIA source calls require one bounded public export")
    obj = _ELF(object_bytes, 1)
    _sections(obj, {"": (0, 0), ".text": (1, 6), ".rela.text": (4, 0),
                    ".symtab": (2, 0), ".strtab": (3, 0), ".shstrtab": (3, 0),
                    ".note.GNU-stack": (1, 0)})
    source = obj.section(".text")
    require(source["addr"] == 0 and 0 < source["size"] <= 65536 and
            source["align"] == 16 and source["link"] == source["info"] == 0,
            "HIA source object text metadata differs")
    require(obj.section(".note.GNU-stack")["size"] == 0,
            "HIA source stack metadata differs")
    relocations = obj.section(".rela.text")
    require(relocations["size"] == 0 and relocations["entsize"] == 24 and
            relocations["info"] == source["index"] and
            relocations["link"] == obj.section(".symtab")["index"],
            "HIA source call object must have zero relocations")
    symbols = obj.symbols(".symtab")
    require(len(symbols) == 3, "HIA source call object must have one public wrapper")
    entry = symbols[2]["value"]
    require(0 < entry < source["size"], "HIA source body/wrapper partition differs")
    require(symbols == [
        {"name": "", "info": 0, "other": 0, "shndx": 0, "value": 0, "size": 0},
        {"name": "", "info": 3, "other": 0, "shndx": source["index"], "value": 0, "size": 0},
        {"name": export, "info": 18, "other": 0, "shndx": source["index"],
         "value": entry, "size": source["size"] - entry}],
        "HIA source object public suffix or private symbol inventory differs")
    require(obj.section(".symtab")["info"] == 2 and
            obj.section(".symtab")["link"] == obj.section(".strtab")["index"],
            "HIA source object symbol metadata differs")
    calls, partition = _partition(source["data"], entry, function_count, u32=u32)
    return {"text": source["data"], "entry": entry, "calls": calls,
            "binding": {"layout": HIA_SOURCE_U32_SCALAR_CALL_LAYOUT if u32 else HIA_SOURCE_SCALAR_CALL_LAYOUT,
                        "object_sha256": sha256(object_bytes).hexdigest(),
                        "object_text_sha256": sha256(source["data"]).hexdigest(),
                        "entry_offset": entry, "entry_symbol": export,
                        **partition}}


def bind_hia_source_scalar_calls_artifact(object_bytes, final_bytes, export, function_count):
    """Bind the actual HIA object to the unchanged closed GNU-ld shared layout.

    This explicit intermediate profile uses GNU ld. It neither claims that
    HIA produced a shared linker nor accepts a static ET_EXEC as ET_DYN.
    """
    source = bind_hia_source_scalar_call_object(object_bytes, export, function_count)
    final = _bind_zero_import_scalar_artifact(object_bytes, final_bytes, export,
                                             layout=HIA_SOURCE_SCALAR_CALL_LAYOUT,
                                             internal_prefix=True)
    require(final["text"] == source["text"] and final["entry"] == source["entry"],
            "HIA source object and final closed text partition differ")
    final["calls"] = source["calls"]
    final["binding"].update(source["binding"])
    return final


def bind_hia_source_u32_scalar_calls_artifact(object_bytes, final_bytes, export, function_count):
    """Bind original u32 text to the same closed zero-import GNU-ld container.

    This is an explicit ET_DYN profile, not a static exit8 or implicit widening
    of the existing u8 object/shared/static profiles.
    """
    source = bind_hia_source_u32_scalar_call_object(object_bytes, export, function_count)
    final = _bind_zero_import_scalar_artifact(object_bytes, final_bytes, export,
                                             layout=HIA_SOURCE_U32_SCALAR_CALL_LAYOUT,
                                             internal_prefix=True)
    require(final["text"] == source["text"] and final["entry"] == source["entry"],
            "HIA source u32 object and final closed text partition differ")
    final["calls"] = source["calls"]
    final["binding"].update(source["binding"])
    return final
