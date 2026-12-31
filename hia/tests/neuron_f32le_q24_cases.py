"""F32LE framing and vector coverage; numerical answers come only from Rust."""
import struct

LENGTHS = (1, 2, 3, 31, 32, 63, 64, 65, 768, 4095, 4096)
BAD_WORDS = (0x41000001, 0xC1000001, 0x7F800000, 0x7FC00000, 0xFFC00000)


def request(words):
    return struct.pack("<QQ", 1, len(words)) + b"".join(struct.pack("<I", word) for word in words)


def vectors(accepted_words):
    for length in LENGTHS:
        values = tuple(accepted_words[index * 997 % len(accepted_words)] for index in range(length))
        yield f"length-{length}", values
        for position in sorted({0, length // 2, length - 1}):
            for word in BAD_WORDS:
                changed = list(values)
                changed[position] = word
                yield f"first-error-{length}-{position}-{word:08x}", tuple(changed)
    for start in range(0, len(accepted_words), 4096):
        yield f"accepted-corpus-{start}", tuple(accepted_words[start:start + 4096])
    for first, second in ((0x41000001, 0x7FC00000), (0x7F800000, 0xC1000001),
                          (0xC1000001, 0x7F800000), (0xFFC00000, 0x41000001)):
        for position in (0, 1, 63, 767, 4094):
            values = [0x3F800000] * 4096
            values[position:position + 2] = [first, second]
            yield f"ordered-errors-{position}-{first:08x}-{second:08x}", tuple(values)


def malformed():
    good = request([0x3F800000])
    for length in range(16):
        yield f"header-short-{length}", good[:length]
    for schema in (0, 2, 0xFFFFFFFFFFFFFFFF):
        yield f"schema-{schema}", struct.pack("<QQI", schema, 1, 0x3F800000)
    for count in (0, 4097, 1 << 32, 0xFFFFFFFFFFFFFFFF):
        yield f"count-{count}", struct.pack("<QQ", 1, count)
    for length in (1, 2, 768, 4096):
        raw = request([0x3F800000] * length)
        for delta in (1, 2, 3, 4):
            yield f"payload-short-{length}-{delta}", raw[:-delta]
            yield f"payload-long-{length}-{delta}", raw + bytes(delta)
        yield f"header-only-{length}", raw[:16]
