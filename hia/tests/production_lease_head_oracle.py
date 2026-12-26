"""Independent original production-open decision model, not a writer oracle."""
import struct

REQUEST_BYTES = 256
REPLY_BYTES = 264
INVALID = 0xffffffff
SHORT = 0xfffffffe
U64_MAX = (1 << 64) - 1
EXPECTED_FENCE = b'0123456789abcdef' * 4


def encode(stage=0, disposition=1, present=True, generation=1, head_generation=1,
           binding=(9, 4, 100), head_binding=(9, 4, 100), fence=EXPECTED_FENCE):
    words = [1, stage, disposition, int(present), generation, 0, *binding, 0, 0, 0, 0, 0, 0, 0]
    witness = bytes(64)
    if present:
        words[5] = head_generation
        for slot, value in zip((9, 11, 13), head_binding):
            words[slot] = int(value is not None)
            words[slot + 1] = 0 if value is None else value
        words[15] = len(fence)
        witness = fence[:64].ljust(64, b'\0')
    return struct.pack('<16Q', *words) + EXPECTED_FENCE + witness


def well_formed(source):
    if len(source) != REQUEST_BYTES:
        return False
    w = struct.unpack('<16Q', source[:128])
    if w[0] != 1 or w[1] not in (0, 1) or w[2] not in range(5):
        return False
    if any(w[i] not in (0, 1) for i in (3, 9, 11, 13)):
        return False
    if any(w[flag] == 0 and w[flag + 1] != 0 for flag in (9, 11, 13)):
        return False
    if not w[3] and (any(w[i] for i in (5, 9, 10, 11, 12, 13, 14, 15)) or any(source[192:])):
        return False
    if w[15] < 64 and any(source[192 + w[15]:]):
        return False
    return True


def original_choice(source):
    w = struct.unpack('<16Q', source[:128])
    stage, disposition, present = w[1:4]
    # Original Rust predicate order. A longer string sharing all 64 bytes is
    # still unequal, because its full logical length is compared first.
    def active_equal():
        if w[5] != w[4]:
            return False
        if w[15] != 64 or source[192:] != source[128:192]:
            return False
        if not w[9] or w[10] != w[6]:
            return False
        if not w[11] or w[12] != w[7]:
            return False
        if not w[13] or w[14] != w[8]:
            return False
        return True
    if stage == 0:
        return 16 if disposition == 1 and present and not active_equal() else 1
    if disposition == 0 and not present:
        return 2
    if disposition == 1 and present:
        return 3 if active_equal() else 16
    if disposition == 2 and present:
        for flag in (9, 11, 13):
            if not w[flag]:
                return 16
        return 4
    if disposition in (3, 4) and present:
        return 5
    return 16


def expected(source, capacity):
    if not well_formed(source):
        return INVALID, b''
    if capacity < REPLY_BYTES:
        return SHORT, b''
    return REPLY_BYTES, source + struct.pack('<Q', original_choice(source))


def well_formed_cases():
    for stage in range(2):
        for disposition in range(5):
            for present in (False, True):
                for mask in range(8):
                    bindings = tuple(value if mask & (1 << bit) else None
                                     for bit, value in enumerate((9, 4, 100)))
                    yield 'original-arm-and-option-domain', encode(stage, disposition, present,
                        head_binding=bindings), REPLY_BYTES
        for index in range(64):
            changed = bytearray(EXPECTED_FENCE)
            changed[index] ^= 0x80
            yield 'every-fence-byte', encode(stage=stage, fence=changed), REPLY_BYTES
        for fence in (b'', EXPECTED_FENCE[:63], EXPECTED_FENCE + b'x', b'\0' * 64,
                      '完整'.encode() * 100, EXPECTED_FENCE + b'x' * 1_048_577):
            yield 'complete-length-and-byte-witness', encode(stage=stage, fence=fence), REPLY_BYTES
        for value in (0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64_MAX):
            for difference in (0, 1 << 63):
                yield 'full-u64-generation', encode(stage=stage, generation=value,
                    head_generation=value ^ difference), REPLY_BYTES
                for field in range(3):
                    wanted = [value] * 3
                    observed = wanted.copy()
                    observed[field] ^= difference
                    yield 'full-u64-option-payload', encode(stage=stage, binding=wanted,
                        head_binding=observed), REPLY_BYTES
        wide = bytearray(encode(stage=stage))
        wide[120:128] = struct.pack('<Q', U64_MAX)
        yield 'logical-length-u64-max', bytes(wide), REPLY_BYTES


def cases():
    yield from well_formed_cases()
    valid = encode(stage=1)
    for length in range(REQUEST_BYTES):
        yield 'invalid-length-before-capacity', valid[:length], 0
        yield 'invalid-length', valid[:length], REPLY_BYTES
    for extra in (b'\0', b'\xff' * 8, b'\0' * 256):
        yield 'trailing-input', valid + extra, REPLY_BYTES
    for word, value in ((0, 0), (0, 2), (1, 2), (2, 5), (3, 2), (9, 2), (11, 2), (13, 2)):
        body = bytearray(valid)
        body[word * 8:(word + 1) * 8] = struct.pack('<Q', value)
        yield 'invalid-domain-before-capacity', bytes(body), 0
        yield 'invalid-domain', bytes(body), REPLY_BYTES
    for flag in (9, 11, 13):
        body = bytearray(valid)
        body[flag * 8:(flag + 1) * 8] = bytes(8)
        yield 'absent-option-nonzero-value', bytes(body), REPLY_BYTES
    for offset in (40, 72, 80, 88, 96, 104, 112, 120, 192, 255):
        body = bytearray(encode(stage=1, present=False))
        body[offset] = 1
        yield 'absent-head-nonzero-field', bytes(body), REPLY_BYTES
    for length in (0, 1, 7, 31, 63):
        body = bytearray(encode(fence=EXPECTED_FENCE[:length]))
        body[192 + length] = 1
        yield 'short-witness-nonzero-padding', bytes(body), REPLY_BYTES
    for capacity in range(REPLY_BYTES):
        yield 'short-output-untouched', valid, capacity
    yield 'larger-output-tail-untouched', valid, REPLY_BYTES + 19
