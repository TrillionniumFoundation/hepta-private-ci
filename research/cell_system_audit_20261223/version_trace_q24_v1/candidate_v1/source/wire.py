"""Version-trace V1 wire only. Hash bindings are custody checks, not authority."""
import hashlib
import struct

Q = 1 << 24
SLOTS, LIMIT = 8, 16
FRAME_BYTES, STATE_WORDS, HEADER_WORDS = 832, 72, 24
MAX_WORD = (1 << 64) - 1
INPUT_MAGIC = b"HPLVTI01"
OUTPUT_MAGIC = b"HPLVTO01"
STATE_MAGIC = b"HPLVTS01"
BIRTH, ADVANCE, READ = 1, 2, 3
SUCCESS = FRAME_BYTES
INVALID, SHORT_OUTPUT, FULL, TRANSITION, COUNTER = (
    0xffffffff, 0xfffffffe, 0xfffffffd, 0xfffffffc, 0xfffffffb
)
FRAME_DOMAIN = b"hepta.learn.version_trace.q24.frame.v1\0"
STATE_DOMAIN = b"hepta.learn.version_trace.q24.state.v1\0"


def pack(values):
    if any(type(x) is not int or not -(1 << 63) <= x <= MAX_WORD for x in values):
        raise ValueError("word outside exact i64/u64 domain")
    return struct.pack("<" + "Q" * len(values), *(x & MAX_WORD for x in values))


def words(raw):
    if len(raw) % 8:
        raise ValueError("whole-word byte string required")
    return list(struct.unpack("<" + "Q" * (len(raw) // 8), raw))


def signed(x):
    return x if x < (1 << 63) else x - (1 << 64)


def identity(label):
    return hashlib.sha256(label.encode("utf-8")).digest()


def id_words(value):
    if len(value) != 32 or value == bytes(32):
        raise ValueError("nonzero 32-byte identity required")
    return words(value)


def state_identity(raw_state):
    return hashlib.sha256(STATE_DOMAIN + raw_state).digest()


def bind_frame(values):
    """Supports malformed structural frames for direct-Core negative cases."""
    if len(values) < 32:
        raise ValueError("binding requires complete header and controls")
    bound = list(values)
    bound[16:20] = id_words(state_identity(pack(bound[32:])))
    bound[8:12] = [0] * 4
    bound[8:12] = id_words(hashlib.sha256(FRAME_DOMAIN + pack(bound)).digest())
    return pack(bound)


def verify_binding(raw):
    before = words(raw)
    if len(before) < 32 or raw != bind_frame(before):
        raise ValueError("actual input/predecessor byte binding mismatch")


def genesis():
    return pack([int.from_bytes(STATE_MAGIC, "little"), 1, 1, 0, 0, 0, 0, 0] + [0] * 64)


def encode(raw_state, operation, *, case_id, b=0, g=0, expected_revision=None, target=None):
    state = words(raw_state)
    if len(state) != STATE_WORDS:
        raise ValueError("complete 576-byte state required")
    revision = state[4] if expected_revision is None else expected_revision
    destination = state[5] + (operation == BIRTH) if target is None else target
    header = [int.from_bytes(INPUT_MAGIC, "little"), 1, 1, 8, 1, 1, 24, 1]
    header += [0] * 4 + id_words(identity("version-trace-context-v1"))
    header += [0] * 4 + id_words(identity("version-trace-command-v1:" + case_id))
    controls = [operation, revision, destination, 0, b, g, 0, 0]
    return bind_frame(header + controls + state)


def decode(raw_input, raw_output):
    verify_binding(raw_input)
    before, after = words(raw_input), words(raw_output)
    if len(before) != 104 or len(after) != 104:
        raise ValueError("exact input/output prefix required")
    if after[0] != int.from_bytes(OUTPUT_MAGIC, "little") or after[1:24] != before[1:24]:
        raise ValueError("output header does not bind the actual input")
    return pack(after[24:96]), tuple(signed(x) for x in after[96:104])


def reject_overlap(input_address, input_length, output_address, output_length):
    """Host-only guard, before dispatch; not counted as a native refusal."""
    limit = 1 << 64
    values = (input_address, input_length, output_address, output_length)
    if any(type(x) is not int or not 0 <= x < limit for x in values):
        raise ValueError("invalid pointer range representation")
    if input_address + input_length >= limit or output_address + output_length >= limit:
        raise ValueError("pointer range endpoint overflow")
    if input_length and output_length:
        if max(input_address, output_address) < min(
            input_address + input_length, output_address + output_length
        ):
            raise ValueError("overlapping nonempty input/output buffers")
