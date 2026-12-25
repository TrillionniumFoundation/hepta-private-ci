"""Construct admitted ELF inputs and structurally invalid test cases.

Expected normalized outputs always come from the independent GNU objcopy
executable. These helpers construct inputs; they do not normalize objects.
"""
import struct

from naming import LIMIT, packet


def replace(raw, offset, fmt, value):
    result = bytearray(raw)
    struct.pack_into(fmt, result, offset, value)
    return bytes(result)


def source_object(text, profile, value=0, size=None):
    size = len(text) - value if size is None else size
    assert profile in (1, 2) and text and 0 <= value < len(text)
    assert 0 < size <= len(text) - value
    names = b"\0.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0"
    if profile == 2:
        names += b".rela.text\0"
    sym = (64 + len(text) + 7) & ~7
    strings, section_names = sym + 72, sym + 76
    shoff = (section_names + len(names) + 7) & ~7
    count = 5 + profile
    data = bytearray(shoff + count * 64)
    struct.pack_into("<16sHHIQQQIHHHHHH", data, 0,
                     b"\x7fELF\x02\x01\x01" + b"\0" * 9,
                     1, 62, 1, 0, 0, shoff, 0, 64, 0, 0, 64, count, 4)
    data[64:64 + len(text)] = text
    struct.pack_into("<IBBHQQ", data, sym + 24, 0, 3, 0, 1, 0, 0)
    struct.pack_into("<IBBHQQ", data, sym + 48, 1, 18, 0, 1, value, size)
    data[strings:strings + 4] = b"\0f0\0"
    data[section_names:section_names + len(names)] = names
    sections = [
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        (1, 1, 6, 0, 64, len(text), 0, 0, 16, 0),
        (7, 2, 0, 0, sym, 72, 3, 2, 8, 24),
        (15, 3, 0, 0, strings, 4, 0, 0, 1, 0),
        (23, 3, 0, 0, section_names, len(names), 0, 0, 1, 0),
        (33, 1, 0, 0, section_names + len(names), 0, 0, 0, 1, 0),
    ]
    if profile == 2:
        sections.append((49, 4, 0, 0, shoff, 0, 2, 1, 8, 24))
    for index, section in enumerate(sections):
        struct.pack_into("<IIQQQQIIQQ", data, shoff + index * 64, *section)
    return bytes(data)


def invalid_objects(raw):
    shoff = struct.unpack_from("<Q", raw, 40)[0]
    count = struct.unpack_from("<H", raw, 60)[0]
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + 64 * i) for i in range(count)]
    for index in range(8):
        word = struct.unpack_from("<Q", raw, index * 8)[0]
        yield f"header-word-{index}", replace(raw, index * 8, "<Q", word ^ (1 << 63))
    for offset, fmt, value, label in [
        (0, "<I", 0, "magic"), (4, "<B", 1, "class"), (5, "<B", 2, "endian"),
        (16, "<H", 2, "executable"), (18, "<H", 183, "machine"),
        (60, "<H", count + 1, "extra-section"), (62, "<H", count, "string-index"),
    ]:
        yield label, replace(raw, offset, fmt, value)
    for index in range(count * 8):
        at = shoff + index * 8
        word = struct.unpack_from("<Q", raw, at)[0]
        yield f"section-word-{index}", replace(raw, at, "<Q", word ^ (1 << 63))
    sym = sections[2][4]
    for index in range(7):
        at = sym + index * 8
        word = struct.unpack_from("<Q", raw, at)[0]
        yield f"symbol-word-{index}", replace(raw, at, "<Q", word ^ (1 << 63))
    for offset, value, label in [
        (sym + 56, sections[1][5], "symbol-at-text-end"),
        (sym + 56, (1 << 64) - 1, "symbol-value-overflow"),
        (sym + 64, 0, "zero-symbol-size"),
        (sym + 64, sections[1][5] + 1, "symbol-size-outside"),
        (sym + 64, (1 << 64) - 1, "symbol-size-overflow"),
    ]:
        yield label, replace(raw, offset, "<Q", value)
    for section in sections[3:5]:
        for offset in range(section[4], section[4] + section[5]):
            yield f"string-byte-{offset}", replace(raw, offset, "<B", raw[offset] ^ 1)
    text_end = 64 + sections[1][5]
    names_end = sections[4][4] + sections[4][5]
    for offset in [*range(text_end, sym), *range(names_end, shoff)]:
        yield f"padding-{offset}", replace(raw, offset, "<B", 1)
    yield "trailing-object-byte", raw + b"\0"


def invalid_packets(obj, name, profile):
    wire = packet(obj, name, profile)
    for offset, values in [(0, (0, 2)), (8, (0, 3)), (16, (0, 63, LIMIT + 1, (1 << 64) - 1)),
                           (24, (0, 10, 128, (1 << 64) - 1))]:
        for value in values:
            yield f"field-{offset}-{value}", replace(wire, offset, "<Q", value)
    shoff = struct.unpack_from("<Q", obj, 40)[0]
    boundaries = {0, 1, 7, 8, 15, 16, 23, 24, 31, 32, 32 + len(name) - 1,
                  32 + len(name), len(wire) - 1}
    boundaries |= {32 + len(name) + x + d for x in (64, shoff, len(obj)) for d in (-1, 0, 1)}
    for length in sorted(x for x in boundaries if 0 <= x < len(wire)):
        yield f"truncated-{length}", wire[:length]
    for index in range(10):
        changed = bytes([name[index] ^ 1])
        bad_name = name[:index] + changed + name[index + 1:]
        yield f"prefix-{index}", packet(obj, bad_name, profile)
    for byte in (0, 32, 45, 46, 47, 58, 65, 91, 96, 123, 127, 255):
        yield f"suffix-{byte}", packet(obj, name[:10] + bytes([byte]) + name[11:], profile)
    yield "wrong-profile", packet(obj, name, 3 - profile)
    yield "trailing-packet-byte", wire + b"\0"
