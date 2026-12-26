"""Direct-quarter V1 custody wire. Importing performs no native work."""
import hashlib

Q = 1 << 24
FRAME_BYTES = 128
INPUT_MAGIC = b"HPMDWI01"
OUTPUT_MAGIC = b"HPMDWO01"
FRAME_DOMAIN = b"hepta.mem.direct-quarter.frame.v1\0"
SUCCESS, INVALID_FRAME, SHORT_OUTPUT, INVALID_PARAMETER = 128, 0xffffffff, 0xfffffffe, 0xfffffffd


def bind(raw):
    if type(raw) is not bytes or len(raw) != FRAME_BYTES:
        raise ValueError("exact 128-byte frame")
    value = bytearray(raw)
    value[64:96] = bytes(32)
    value[64:96] = hashlib.sha256(FRAME_DOMAIN + value).digest()
    return bytes(value)


def verify_binding(raw):
    if raw != bind(raw):
        raise ValueError("full frame binding differs")


def encode(theta_q24, context):
    if type(theta_q24) is not int or not -Q <= theta_q24 <= Q or theta_q24 % 4:
        raise ValueError("theta must be in [-Q,Q] intersect 4Z")
    if type(context) is not bytes or len(context) != 32 or context == bytes(32):
        raise ValueError("nonzero exact context")
    raw = bytearray(FRAME_BYTES)
    raw[:8] = INPUT_MAGIC
    raw[8:16] = (1).to_bytes(8, "little")
    raw[16:24] = theta_q24.to_bytes(8, "little", signed=True)
    raw[32:64] = context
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
