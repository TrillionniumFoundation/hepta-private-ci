"""192-byte custody wire. Raw fixtures may be numerically invalid on purpose."""
import hashlib

Q = 1 << 24
FRAME_BYTES = 192
FRAME_DOMAIN = b"hepta.mem.direct-quarter.exact-loss.frame.v1\0"


def bind(raw):
    if type(raw) is not bytes or len(raw) != FRAME_BYTES:
        raise ValueError("exact 192-byte frame")
    value = bytearray(raw)
    value[80:112] = bytes(32)
    value[80:112] = hashlib.sha256(FRAME_DOMAIN + value).digest()
    return bytes(value)


def verify_binding(raw):
    if raw != bind(raw):
        raise ValueError("full frame binding differs")


def fixture_frame(n, old, new, targets, context):
    """Wire encoding only; domain rejection must occur in the actual new f0."""
    if type(context) is not bytes or len(context) != 32 or context == bytes(32):
        raise ValueError("nonzero exact context")
    values = (n, old, new, targets)
    if any(type(value) is not int for value in values):
        raise ValueError("integer fixture fields required")
    raw = bytearray(FRAME_BYTES)
    raw[:8] = b"HPMCLI01"
    raw[8:16] = (1).to_bytes(8, "little")
    raw[16:24] = n.to_bytes(8, "little")
    for index, value in enumerate((old, new, targets), 3):
        raw[index * 8:index * 8 + 8] = value.to_bytes(8, "little", signed=True)
    raw[48:80] = context
    return bind(bytes(raw))


def reject_overlap(input_address, input_length, output_address, output_length):
    limit = 1 << 64
    values = (input_address, input_length, output_address, output_length)
    if any(type(x) is not int or not 0 <= x < limit for x in values):
        raise ValueError("invalid pointer representation")
    if input_address + input_length >= limit or output_address + output_length >= limit:
        raise ValueError("pointer range endpoint overflow")
    if input_length and output_length and max(input_address, output_address) < min(
        input_address + input_length, output_address + output_length
    ):
        raise ValueError("overlapping nonempty buffers")
