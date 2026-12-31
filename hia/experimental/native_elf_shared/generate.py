"""Author the closed HIA shared linker; never link production objects in Python.

The checked-in HIA source owns complete object admission, GNU-hash calculation,
section/segment layout and every emitted byte. GNU ld is an independent oracle.
"""
import ast
import argparse
from pathlib import Path
import sys

SOURCE = r'''
def link(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(s) < 64 or length(s) > 1048576 or length(o) > 1048576 or length(w) > 1048576:
        return 4294967295
    if length(w) < 144:
        return 4294967294
    if admit(s, w) == 0:
        return 4294967295
    if admit_sections(s, w) == 0:
        return 4294967295
    if admit_symbols(s, w) == 0:
        return 4294967295
    return emit(s, o, w)

def admit(s:readbuf, w:mutbuf) -> u64:
    if uint(s, 0, 8) != 282584257676671 or uint(s, 8, 8) != 0 or uint(s, 16, 8) != 4299030529:
        return 0
    if uint(s, 24, 8) != 0 or uint(s, 32, 8) != 0 or uint(s, 48, 4) != 0:
        return 0
    if uint(s, 52, 2) != 64 or uint(s, 54, 4) != 0 or uint(s, 58, 2) != 64:
        return 0
    table = uint(s, 40, 8)
    count = uint(s, 60, 2)
    strings = uint(s, 62, 2)
    if (count != 6 and count != 7) or table < 64 or table > length(s):
        return 0
    if length(s) - table != count * 64:
        return 0
    named = 0
    if strings != 4:
        if strings != 5 or count != 6:
            return 0
        named = 1
    if zero(s, table, 64) == 0:
        return 0
    text = uint(s, table + 96, 8)
    if text == 0 or text > 1048576 - 64:
        return 0
    symbols = aligned(64 + text)
    string_index = 3 + named
    string_size = uint(s, table + string_index * 64 + 32, 8)
    if string_size < 4 or string_size > 129:
        return 0
    symbol_strings = symbols + 72
    section_strings = symbol_strings + string_size
    section_size = 49
    if count == 7:
        section_size = 60
    end = section_strings + section_size
    if table != aligned(end):
        return 0
    if zero(s, 64 + text, symbols - 64 - text) == 0 or zero(s, end, table - end) == 0:
        return 0
    if names(s, section_strings, named + 2 * (count - 6)) == 0:
        return 0
    put(w, 0, text)
    put(w, 24, symbol_strings)
    put(w, 32, string_size)
    put(w, 40, table)
    put(w, 48, count)
    put(w, 56, named)
    put(w, 64, symbols)
    put(w, 72, section_strings)
    put(w, 80, end)
    return 1

def admit_sections(s:readbuf, w:mutbuf) -> u64:
    table = get(w, 40)
    count = get(w, 48)
    text = get(w, 0)
    symbols = get(w, 64)
    string_size = get(w, 32)
    end = get(w, 80)
    if get(w, 56) == 0:
        if section(s, table + 64, 4294967297, 6, 64, text, 0, 16) == 0:
            return 0
        if section(s, table + 128, 8589934599, 0, symbols, 72, 8589934595, 103079215112) == 0:
            return 0
        if section(s, table + 192, 12884901903, 0, get(w, 24), string_size, 0, 1) == 0:
            return 0
        if section(s, table + 256, 12884901911, 0, get(w, 72), end - get(w, 72), 0, 1) == 0:
            return 0
        if section(s, table + 320, 4294967329, 0, end, 0, 0, 1) == 0:
            return 0
        if count == 7:
            if section(s, table + 384, 17179869233, 0, end, 0, 4294967298, 103079215112) == 0:
                return 0
    else:
        if section(s, table + 64, 4294967323, 6, 64, text, 0, 16) == 0:
            return 0
        if section(s, table + 128, 4294967329, 0, 64 + text, 0, 0, 1) == 0:
            return 0
        if section(s, table + 192, 8589934593, 0, symbols, 72, 8589934596, 103079215112) == 0:
            return 0
        if section(s, table + 256, 12884901897, 0, get(w, 24), string_size, 0, 1) == 0:
            return 0
        if section(s, table + 320, 12884901905, 0, get(w, 72), 49, 0, 1) == 0:
            return 0
    return 1

def admit_symbols(s:readbuf, w:mutbuf) -> u64:
    symbols = get(w, 64)
    text = get(w, 0)
    string_size = get(w, 32)
    symbol_strings = get(w, 24)
    if zero(s, symbols, 24) == 0 or uint(s, symbols + 24, 8) != 281487861612544:
        return 0
    if uint(s, symbols + 32, 8) != 0 or uint(s, symbols + 40, 8) != 0:
        return 0
    if uint(s, symbols + 48, 8) != 281552286121985:
        return 0
    value = uint(s, symbols + 56, 8)
    size = uint(s, symbols + 64, 8)
    if value > text or size == 0 or size > text - value:
        return 0
    if byte(s, symbol_strings) != 0 or byte(s, symbol_strings + string_size - 1) != 0:
        return 0
    if get(w, 56) == 0:
        if string_size != 4 or uint(s, symbol_strings, 4) != 3171840:
            return 0
    else:
        if string_size < 13 or uint(s, symbol_strings + 1, 8) != 7595425742262136675 or uint(s, symbol_strings + 9, 2) != 24417:
            return 0
        i = 11
        while i < string_size - 1:
            c = byte(s, symbol_strings + i)
            if c < 97 or c > 122:
                if (c < 48 or c > 57) and c != 95:
                    return 0
            i = i + 1
    put(w, 8, value)
    put(w, 16, size)
    return 1

def section(s:readbuf, at:u64, name_type:u64, flags:u64, offset:u64, size:u64, link_info:u64, alignment_entry:u64) -> u64:
    if uint(s, at, 8) != name_type or uint(s, at + 8, 8) != flags or uint(s, at + 16, 8) != 0:
        return 0
    if uint(s, at + 24, 8) != offset or uint(s, at + 32, 8) != size or uint(s, at + 40, 8) != link_info:
        return 0
    if uint(s, at + 48, 8) != (alignment_entry & 4294967295) or uint(s, at + 56, 8) != (alignment_entry >> 32):
        return 0
    return 1

def emit(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    text = get(w, 0)
    string_size = get(w, 32)
    eh_frame = ((4096 + text + 4095) >> 12) << 12
    dynamic = eh_frame + 3888
    symbols = eh_frame + 4096
    strings = symbols + 72
    section_strings = strings + string_size + 9
    table = aligned(section_strings + 78)
    total = table + 640
    if total > 1048576 or length(o) < total:
        return 4294967294
    put(w, 88, eh_frame)
    put(w, 96, dynamic)
    put(w, 104, symbols)
    put(w, 112, strings)
    put(w, 120, section_strings)
    put(w, 128, table)
    put(w, 136, total)
    fill_range(o, 0, total, 0)
    headers(o, w)
    hash_table(s, o, get(w, 24), string_size)
    emit_symbols(s, o, w)
    emit_dynamic(o, w)
    emit_sections(o, w)
    copy(s, o, 64, 4096, text)
    return total

def headers(o:mutbuf, w:mutbuf) -> u64:
    text = get(w, 0)
    string_size = get(w, 32)
    eh_frame = get(w, 88)
    dynamic = get(w, 96)
    put(o, 0, 282584257676671)
    put(o, 16, 4299030531)
    put(o, 32, 64)
    put(o, 40, get(w, 128))
    write(o, 52, 64, 2)
    write(o, 54, 56, 2)
    write(o, 56, 7, 2)
    write(o, 58, 64, 2)
    write(o, 60, 10, 2)
    write(o, 62, 9, 2)
    program(o, 0, 17179869185, 0, 544 + string_size, 4096)
    program(o, 1, 21474836481, 4096, text, 4096)
    program(o, 2, 17179869185, eh_frame, 0, 4096)
    program(o, 3, 25769803777, dynamic, 208, 4096)
    program(o, 4, 25769803778, dynamic, 208, 8)
    program(o, 5, 27455186257, 0, 0, 16)
    program(o, 6, 18865251666, dynamic, 208, 1)
    return 0

def hash_table(s:readbuf, o:mutbuf, input_strings:u64, string_size:u64) -> u64:
    put(o, 456, 4294967298)
    put(o, 464, 25769803777)
    hash = 5381
    i = 1
    while i < string_size - 1:
        hash = (hash * 33 + byte(s, input_strings + i)) & 4294967295
        i = i + 1
    bloom = (1 << (hash & 63)) | (1 << ((hash >> 6) & 63))
    put(o, 472, bloom)
    write(o, 480 + (hash & 1) * 4, 1, 4)
    write(o, 488, hash | 1, 4)
    return 0

def emit_symbols(s:readbuf, o:mutbuf, w:mutbuf) -> u64:
    value = get(w, 8) + 4096
    function_size = get(w, 16)
    input_strings = get(w, 24)
    string_size = get(w, 32)
    symbols = get(w, 104)
    strings = get(w, 112)
    put(o, 520, 1125977216253953)
    put(o, 528, value)
    put(o, 536, function_size)
    copy(s, o, input_strings, 544, string_size)
    put(o, symbols + 24, 1688854155231233)
    put(o, symbols + 32, get(w, 96))
    put(o, symbols + 48, 1125977216253962)
    put(o, symbols + 56, value)
    put(o, symbols + 64, function_size)
    dynamic_name(o, strings)
    copy(s, o, input_strings, strings + 9, string_size)
    output_names(o, get(w, 120))
    return 0

def emit_dynamic(o:mutbuf, w:mutbuf) -> u64:
    dynamic = get(w, 96)
    put(o, dynamic, 1879047925)
    put(o, dynamic + 8, 456)
    put(o, dynamic + 16, 5)
    put(o, dynamic + 24, 544)
    put(o, dynamic + 32, 6)
    put(o, dynamic + 40, 496)
    put(o, dynamic + 48, 10)
    put(o, dynamic + 56, get(w, 32))
    put(o, dynamic + 64, 11)
    put(o, dynamic + 72, 24)
    put(o, dynamic + 80, 30)
    put(o, dynamic + 88, 8)
    put(o, dynamic + 96, 1879048187)
    put(o, dynamic + 104, 1)
    return 0

def emit_sections(o:mutbuf, w:mutbuf) -> u64:
    text = get(w, 0)
    string_size = get(w, 32)
    eh_frame = get(w, 88)
    dynamic = get(w, 96)
    symbols = get(w, 104)
    strings = get(w, 112)
    section_strings = get(w, 120)
    table = get(w, 128)
    OUTPUT_SECTIONS
    return 0

def program(o:mutbuf, index:u64, kind_flags:u64, offset:u64, size:u64, alignment:u64) -> u64:
    at = 64 + index * 56
    put(o, at, kind_flags)
    put(o, at + 8, offset)
    put(o, at + 16, offset)
    put(o, at + 24, offset)
    put(o, at + 32, size)
    put(o, at + 40, size)
    put(o, at + 48, alignment)
    return 0

def output_section(o:mutbuf, at:u64, name_type:u64, flags:u64, address:u64, offset:u64, size:u64, link_info:u64, alignment_entry:u64) -> u64:
    put(o, at, name_type)
    put(o, at + 8, flags)
    put(o, at + 16, address)
    put(o, at + 24, offset)
    put(o, at + 32, size)
    put(o, at + 40, link_info)
    put(o, at + 48, alignment_entry & 4294967295)
    put(o, at + 56, alignment_entry >> 32)
    return 0

def aligned(value:u64) -> u64:
    return ((value + 7) >> 3) << 3

def zero(s:readbuf, at:u64, size:u64) -> u64:
    i = 0
    while i < size:
        if byte(s, at + i) != 0:
            return 0
        i = i + 1
    return 1

def uint(s:readbuf, at:u64, size:u64) -> u64:
    value = 0
    i = 0
    while i < size:
        value = value | (byte(s, at + i) << (i * 8))
        i = i + 1
    return value

def get(w:mutbuf, at:u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(w, at + i) << (i * 8))
        i = i + 1
    return value

def write(o:mutbuf, at:u64, value:u64, size:u64) -> u64:
    i = 0
    while i < size:
        store(o, at + i, (value >> (i * 8)) & 255)
        i = i + 1
    return 0

def put(o:mutbuf, at:u64, value:u64) -> u64:
    return write(o, at, value, 8)

def copy(s:readbuf, o:mutbuf, source:u64, target:u64, size:u64) -> u64:
    i = 0
    while i < size:
        store(o, target + i, byte(s, source + i))
        i = i + 1
    return 0
'''

RAW_NAMES = b"\0.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0"
NAMED_NAMES = b"\0.symtab\0.strtab\0.shstrtab\0.text\0.note.GNU-stack\0"
SHARED_NAMES = b"\0.symtab\0.strtab\0.shstrtab\0.gnu.hash\0.dynsym\0.dynstr\0.text\0.eh_frame\0.dynamic\0"


def source_program():
    sections = [
        (1, 27, 0x6FFFFFF6, 2, "456", "456", "36", 2, 0, 8, 0),
        (2, 37, 11, 2, "496", "496", "48", 3, 1, 8, 24),
        (3, 45, 3, 2, "544", "544", "string_size", 0, 0, 1, 0),
        (4, 53, 1, 6, "4096", "4096", "text", 0, 0, 16, 0),
        (5, 59, 1, 2, "eh_frame", "eh_frame", "0", 0, 0, 8, 0),
        (6, 69, 6, 3, "dynamic", "dynamic", "208", 3, 0, 8, 16),
        (7, 1, 2, 0, "0", "symbols", "72", 8, 2, 8, 24),
        (8, 9, 3, 0, "0", "strings", "string_size + 9", 0, 0, 1, 0),
        (9, 17, 3, 0, "0", "section_strings", "78", 0, 0, 1, 0),
    ]
    calls = []
    for index, name, kind, flags, address, offset, size, link, info, align, entry in sections:
        calls.append(f"output_section(o, table + {index * 64}, {name + (kind << 32)}, {flags}, {address}, {offset}, {size}, {link + (info << 32)}, {align + (entry << 32)})")
    source = SOURCE.replace("OUTPUT_SECTIONS", "\n    ".join(calls))
    source += "\ndef names(s:readbuf, at:u64, profile:u64) -> u64:\n"
    for index, raw in enumerate((RAW_NAMES, NAMED_NAMES, RAW_NAMES + b".rela.text\0")):
        source += f"    if profile == {index}:\n"
        for at in range(0, len(raw), 8):
            chunk = raw[at:at + 8]
            source += f"        if uint(s, at + {at}, {len(chunk)}) != {int.from_bytes(chunk, 'little')}:\n            return 0\n"
        source += "        return 1\n"
    source += "    return 0\n"
    for name, raw in (("output_names", SHARED_NAMES), ("dynamic_name", b"\0_DYNAMIC")):
        source += f"\ndef {name}(o:mutbuf, at:u64) -> u64:\n"
        for at in range(0, len(raw), 8):
            chunk = raw[at:at + 8]
            source += f"    write(o, at + {at}, {int.from_bytes(chunk, 'little')}, {len(chunk)})\n"
        source += "    return 0\n"
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.hepta_root.resolve(strict=True)))
    from hepta.hia_agent_assembly import render_assembly
    from tools.generate_hia_selfhost import Builder, compact_authoring_cfg, total_scalar_functions
    nodes = ast.parse(source_program()).body
    names = {node.name: "f" + str(index) for index, node in enumerate(nodes)}
    signatures = {node.name: ([arg.annotation.id for arg in node.args.args], node.returns.id) for node in nodes}
    functions = []
    for node in nodes:
        builder = Builder(node, names, signatures, total_scalar_functions(nodes))
        builder.statements(node.body)
        functions.append({"name": names[node.name], "params": [builder.param(p) for p in builder.params],
                          "returns": [builder.returns], "effects": ["read", "write", "trap"],
                          "entry": "b0", "blocks": builder.blocks})
    document = compact_authoring_cfg({"schema": "hepta.hia.program.v8",
                                     "module": "codex_native_elf_shared", "functions": functions})
    raw = render_assembly(document).encode()
    path = Path(__file__).with_name("link_shared.hepta")
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError("checked-in HIA source differs from deterministic authoring input")
    else:
        path.write_bytes(raw)
    print(path, len(raw))


if __name__ == "__main__":
    main()
