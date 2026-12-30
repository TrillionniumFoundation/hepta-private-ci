"""Author two closed FD shared-link profiles; only checked-in HIA emits ELF.

The existing window protocol and limits are unchanged. An HIAFDL01 envelope
carries two unmodified objects (or a raw policy alone). HIA validates all
object bytes that determine layout, visibility and the single internal call.
This module runs only during deterministic source authoring, never linking.
"""

SOURCE = r'''
def fd_link(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    full = source_length(s, w)
    profile = uint(s, w, 8, 8)
    adapter = uint(s, w, 16, 8)
    policy = uint(s, w, 24, 8)
    if profile != 1 and profile != 2:
        return 4294967295
    if adapter > full - 32 or policy != full - 32 - adapter or policy < 64:
        return 4294967295
    put(w, 224, profile)
    put(w, 232, adapter)
    if adapter != 0:
        expected = 1176
        if profile == 2:
            expected = 944
        if adapter != expected:
            return 4294967295
        put(w, 208, 32)
        put(w, 216, adapter)
        if fd_admit_adapter(s, w) == 0:
            return 4294967295
    put(w, 208, 32 + adapter)
    put(w, 216, policy)
    if admit(s, w) == 0 or admit_sections(s, w) == 0 or admit_symbols(s, w) == 0:
        return 4294967295
    if adapter == 0:
        if scratch_get(w, 56) != 0:
            return 4294967295
    else:
        expected = 33
        if profile == 2:
            expected = 29
        if scratch_get(w, 56) != 1 or scratch_get(w, 32) != expected:
            return 4294967295
        if fd_names(s, w, scratch_get(w, 24), profile + 2) == 0:
            return 4294967295
    return fd_emit(s, o, w)

def fd_admit_adapter(s:readbuf, w:mutbuf) -> u64:
    text = 307
    strings_size = 55
    call = 139
    public_size = 23
    if control(w, 224) == 2:
        text = 87
        strings_size = 47
        call = 48
        public_size = 19
    symbols = aligned(64 + text)
    strings = symbols + 72
    relocation = aligned(strings + strings_size)
    section_strings = relocation + 24
    table = aligned(section_strings + 65)
    if source_length(s, w) != table + 576:
        return 0
    if uint(s, w, 0, 8) != 282584257676671 or uint(s, w, 8, 8) != 0 or uint(s, w, 16, 8) != 4299030529:
        return 0
    if uint(s, w, 24, 8) != 0 or uint(s, w, 32, 8) != 0 or uint(s, w, 40, 8) != table or uint(s, w, 48, 4) != 0:
        return 0
    if uint(s, w, 52, 2) != 64 or uint(s, w, 54, 4) != 0 or uint(s, w, 58, 2) != 64:
        return 0
    if uint(s, w, 60, 2) != 9 or uint(s, w, 62, 2) != 8 or zero(s, w, table, 64) == 0:
        return 0
    ADAPTER_SECTIONS
    if fd_names(s, w, section_strings, 5) == 0 or fd_names(s, w, strings, control(w, 224)) == 0:
        return 0
    if zero(s, w, 64 + text, symbols - 64 - text) == 0:
        return 0
    if zero(s, w, strings + strings_size, relocation - strings - strings_size) == 0:
        return 0
    if zero(s, w, section_strings + 65, table - section_strings - 65) == 0:
        return 0
    if zero(s, w, symbols, 24) == 0 or uint(s, w, symbols + 24, 8) != 281552286121985:
        return 0
    if uint(s, w, symbols + 32, 8) != 0 or uint(s, w, symbols + 40, 8) != text:
        return 0
    if uint(s, w, symbols + 48, 8) != public_size + 2267742732288:
        return 0
    if uint(s, w, symbols + 56, 8) != 0 or uint(s, w, symbols + 64, 8) != 0:
        return 0
    if uint(s, w, relocation, 8) != call or uint(s, w, relocation + 8, 8) != 8589934596:
        return 0
    if uint(s, w, relocation + 16, 8) != 18446744073709551612:
        return 0
    if uint(s, w, 64 + call - 1, 1) != 232 or uint(s, w, 64 + call, 4) != 0:
        return 0
    return 1

def fd_emit(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    policy_text = scratch_get(w, 0)
    adapter_text = 0
    string_size = scratch_get(w, 32)
    symbol_size = 72
    strings_size = string_size + 9
    dynamic_size = 224
    if control(w, 232) != 0:
        adapter_text = 307
        if control(w, 224) == 2:
            adapter_text = 87
        string_size = string_size - 10
        symbol_size = 96
        strings_size = scratch_get(w, 32) + string_size + 8
        dynamic_size = 240
    policy_start = ((adapter_text + 15) >> 4) << 4
    text = policy_start + policy_text
    eh_frame = ((4096 + text + 4095) >> 12) << 12
    dynamic = eh_frame + 4096 - dynamic_size
    symbols = eh_frame + 4096
    strings = symbols + symbol_size
    section_strings = strings + strings_size
    table = aligned(section_strings + 78)
    total = table + 704
    scratch_put(w, 0, text)
    scratch_put(w, 32, string_size)
    scratch_put(w, 88, eh_frame)
    scratch_put(w, 96, dynamic)
    scratch_put(w, 104, symbols)
    scratch_put(w, 112, strings)
    scratch_put(w, 120, section_strings)
    scratch_put(w, 128, table)
    scratch_put(w, 136, total)
    put(w, 240, policy_text)
    put(w, 248, adapter_text)
    return fd_emit_window(s, o, w, symbol_size, strings_size, dynamic_size, policy_start)

def fd_emit_window(s:readbuf, o:mutbuf, w:mutbuf, symbol_size:u64, strings_size:u64, dynamic_size:u64, policy_start:u64) -> u32:
    total = scratch_get(w, 136)
    if total > 2097152:
        return 4294967295
    offset = control(w, 16)
    expected = control(w, 24)
    if offset > total or (expected != 0 and expected != total):
        return 4294967295
    amount = total - offset
    if amount > length(o):
        amount = length(o)
    if amount == 0 and offset != total:
        return 4294967294
    put(w, 32, total)
    put(w, 40, amount)
    fill_range(o, 0, amount, 0)
    fd_headers(o, w, dynamic_size)
    fd_hash_table(s, o, w)
    fd_emit_symbols(s, o, w, policy_start)
    fd_emit_dynamic(o, w)
    fd_emit_sections(o, w, symbol_size, strings_size, dynamic_size)
    out_copy(s, o, w, 64, 4096 + policy_start, control(w, 240))
    adapter_text = control(w, 248)
    if adapter_text != 0:
        value = policy_start + scratch_get(w, 8)
        call = 139
        if control(w, 224) == 2:
            call = 48
        put(w, 208, 32)
        put(w, 216, control(w, 232))
        out_copy(s, o, w, 64, 4096, adapter_text)
        fd_padding(o, w, adapter_text)
        out_write(o, w, 4096 + call, value - call - 4, 4)
    return amount

def fd_headers(o:mutbuf, w:mutbuf, dynamic_size:u64) -> u64:
    eh_frame = scratch_get(w, 88)
    dynamic = scratch_get(w, 96)
    out_put(o, w, 0, 282584257676671)
    out_put(o, w, 16, 4299030531)
    out_put(o, w, 32, 64)
    out_put(o, w, 40, scratch_get(w, 128))
    out_write(o, w, 52, 64, 2)
    out_write(o, w, 54, 56, 2)
    out_write(o, w, 56, 7, 2)
    out_write(o, w, 58, 64, 2)
    out_write(o, w, 60, 11, 2)
    out_write(o, w, 62, 10, 2)
    program(o, 0, 17179869185, 0, 568 + scratch_get(w, 32), 4096, w)
    program(o, 1, 21474836481, 4096, scratch_get(w, 0), 4096, w)
    program(o, 2, 17179869185, eh_frame, 0, 4096, w)
    program(o, 3, 25769803777, dynamic, dynamic_size, 4096, w)
    program(o, 4, 25769803778, dynamic, dynamic_size, 8, w)
    program(o, 5, 27455186257, 0, 0, 16, w)
    program(o, 6, 18865251666, dynamic, dynamic_size, 1, w)
    return 0

def fd_hash_table(s:readbuf, o:mutbuf, w:mutbuf) -> u64:
    out_write(o, w, 456, 1, 4)
    out_write(o, w, 460, 2, 4)
    out_write(o, w, 464, 1, 4)
    out_put(o, w, 480, 4294967298)
    out_put(o, w, 488, 25769803777)
    hash = 5381
    i = 1
    while i < scratch_get(w, 32) - 1:
        hash = (hash * 33 + source_byte(s, w, scratch_get(w, 24) + i)) & 4294967295
        i = i + 1
    bloom = (1 << (hash & 63)) | (1 << ((hash >> 6) & 63))
    out_put(o, w, 496, bloom)
    out_write(o, w, 504 + (hash & 1) * 4, 1, 4)
    out_write(o, w, 512, hash | 1, 4)
    return 0

def fd_emit_symbols(s:readbuf, o:mutbuf, w:mutbuf, policy_start:u64) -> u64:
    value = scratch_get(w, 8) + 4096
    function_size = scratch_get(w, 16)
    input_strings = scratch_get(w, 24)
    string_size = scratch_get(w, 32)
    symbols = scratch_get(w, 104)
    strings = scratch_get(w, 112)
    adapter_text = control(w, 248)
    if adapter_text != 0:
        value = 4096
        function_size = adapter_text
    out_put(o, w, 544, 1407452192964609)
    out_put(o, w, 552, value)
    out_put(o, w, 560, function_size)
    out_copy(s, o, w, input_strings, 568, string_size - 1)
    out_put(o, w, symbols + 24, 1970329131941889)
    out_put(o, w, symbols + 32, scratch_get(w, 96))
    dynamic_name(o, strings, w)
    if adapter_text == 0:
        out_put(o, w, symbols + 48, 1407452192964618)
        out_put(o, w, symbols + 56, value)
        out_put(o, w, symbols + 64, function_size)
        out_copy(s, o, w, input_strings, strings + 9, string_size)
    else:
        out_put(o, w, symbols + 48, 1407383473487882)
        out_put(o, w, symbols + 56, 4096 + policy_start + scratch_get(w, 8))
        out_put(o, w, symbols + 64, scratch_get(w, 16))
        out_put(o, w, symbols + 72, 1407452192964608 + string_size + 19)
        out_put(o, w, symbols + 80, value)
        out_put(o, w, symbols + 88, function_size)
        out_copy(s, o, w, input_strings, strings + 9, string_size + 10)
        out_copy(s, o, w, input_strings + 1, strings + string_size + 19, string_size - 2)
    output_names(o, scratch_get(w, 120), w)
    return 0

def fd_emit_dynamic(o:mutbuf, w:mutbuf) -> u64:
    dynamic = scratch_get(w, 96)
    flags = 8
    if control(w, 248) != 0:
        out_put(o, w, dynamic, 16)
        dynamic = dynamic + 16
        flags = 10
    out_put(o, w, dynamic, 4)
    out_put(o, w, dynamic + 8, 456)
    out_put(o, w, dynamic + 16, 1879047925)
    out_put(o, w, dynamic + 24, 480)
    out_put(o, w, dynamic + 32, 5)
    out_put(o, w, dynamic + 40, 568)
    out_put(o, w, dynamic + 48, 6)
    out_put(o, w, dynamic + 56, 520)
    out_put(o, w, dynamic + 64, 10)
    out_put(o, w, dynamic + 72, scratch_get(w, 32))
    out_put(o, w, dynamic + 80, 11)
    out_put(o, w, dynamic + 88, 24)
    out_put(o, w, dynamic + 96, 30)
    out_put(o, w, dynamic + 104, flags)
    out_put(o, w, dynamic + 112, 1879048187)
    out_put(o, w, dynamic + 120, 1)
    return 0

def fd_emit_sections(o:mutbuf, w:mutbuf, symbol_size:u64, strings_size:u64, dynamic_size:u64) -> u64:
    text = scratch_get(w, 0)
    string_size = scratch_get(w, 32)
    eh_frame = scratch_get(w, 88)
    dynamic = scratch_get(w, 96)
    symbols = scratch_get(w, 104)
    strings = scratch_get(w, 112)
    section_strings = scratch_get(w, 120)
    table = scratch_get(w, 128)
    local_count = 2
    if control(w, 248) != 0:
        local_count = 3
    OUTPUT_SECTIONS
    return 0
'''


def source_program():
    # Exact canonical assembler layout of the two independently captured objects.
    sections = [
        (1, 32, 1, 6, "64", "text", 0, 0, 16, 0),
        (2, 27, 4, 64, "relocation", "24", 6, 1, 8, 24),
        (3, 38, 1, 3, "64 + text", "0", 0, 0, 1, 0),
        (4, 44, 8, 3, "64 + text", "0", 0, 0, 1, 0),
        (5, 49, 1, 0, "64 + text", "0", 0, 0, 1, 0),
        (6, 1, 2, 0, "symbols", "72", 7, 1, 8, 24),
        (7, 9, 3, 0, "strings", "strings_size", 0, 0, 1, 0),
        (8, 17, 3, 0, "section_strings", "65", 0, 0, 1, 0),
    ]
    checks = []
    for i, name, kind, flags, at, size, link, info, align, entry in sections:
        checks.append(f"if section(s, w, table + {i * 64}, {name + (kind << 32)}, {flags}, {at}, {size}, {link + (info << 32)}, {align + (entry << 32)}) == 0:\n        return 0")
    source = SOURCE.replace("ADAPTER_SECTIONS", "\n    ".join(checks))
    sections = [
        (1, 31, 5, 2, "456", "456", "20", "3", 8, 4),
        (2, 27, 0x6FFFFFF6, 2, "480", "480", "36", "3", 8, 0),
        (3, 37, 11, 2, "520", "520", "48", "4294967300", 8, 24),
        (4, 45, 3, 2, "568", "568", "string_size", "0", 1, 0),
        (5, 53, 1, 6, "4096", "4096", "text", "0", 16, 0),
        (6, 59, 1, 2, "eh_frame", "eh_frame", "0", "0", 8, 0),
        (7, 69, 6, 3, "dynamic", "dynamic", "dynamic_size", "4", 8, 16),
        (8, 1, 2, 0, "0", "symbols", "symbol_size", "9 + (local_count << 32)", 8, 24),
        (9, 9, 3, 0, "0", "strings", "strings_size", "0", 1, 0),
        (10, 17, 3, 0, "0", "section_strings", "78", "0", 1, 0),
    ]
    writes = []
    for i, name, kind, flags, address, offset, size, link_info, align, entry in sections:
        writes.append(f"output_section(o, table + {i * 64}, {name + (kind << 32)}, {flags}, {address}, {offset}, {size}, {link_info}, {align + (entry << 32)}, w)")
    source = source.replace("OUTPUT_SECTIONS", "\n    ".join(writes))
    transfer, sync = b"codex_hia_fd_transfer", b"codex_hia_fd_sync"
    patterns = [
        b"\0" + name + b"\0" + name + b"_policy_v1\0" for name in (transfer, sync)
    ] + [b"\0" + name + b"_policy_v1\0" for name in (transfer, sync)]
    patterns.append(b"\0.symtab\0.strtab\0.shstrtab\0.rela.text\0.data\0.bss\0.note.GNU-stack\0")
    source += "\ndef fd_names(s:readbuf, w:mutbuf, at:u64, profile:u64) -> u64:\n"
    for index, raw in enumerate(patterns, 1):
        source += f"    if profile == {index}:\n"
        for at in range(0, len(raw), 8):
            chunk = raw[at:at + 8]
            source += f"        if uint(s, w, at + {at}, {len(chunk)}) != {int.from_bytes(chunk, 'little')}:\n            return 0\n"
        source += "        return 1\n"
    source += "    return 0\n\ndef fd_padding(o:mutbuf, w:mutbuf, size:u64) -> u64:\n"
    for size, raw in [(87, bytes.fromhex("660f1f840000000000")),
                      (307, bytes.fromhex("662e0f1f8400000000000f1f00"))]:
        source += f"    if size == {size}:\n"
        for at in range(0, len(raw), 8):
            chunk = raw[at:at + 8]
            source += f"        out_write(o, w, {4096 + size + at}, {int.from_bytes(chunk, 'little')}, {len(chunk)})\n"
    source += "    return 0\n"
    return source
