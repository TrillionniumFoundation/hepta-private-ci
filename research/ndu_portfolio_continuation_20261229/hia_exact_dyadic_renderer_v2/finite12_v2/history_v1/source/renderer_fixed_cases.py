"""Twelve fixed full-size numerical cases; no audio/media/model generation."""
Q = 1 << 127
INTERIOR = 0x12345678_9ABCDEF0_01234567_89ABCDEF
NAMES = (
    "image_k0", "image_kQ", "image_half", "image_full_limb",
    "speech_k0", "speech_kQ", "speech_half", "speech_full_limb",
    "image_negative_last", "speech_nan_last", "image_k_over_Q",
    "speech_padding_nonzero",
)
EXPECTED_CORE_STATUS = (0, 0, 0, 0, 0, 0, 0, 0, 11, 11, 10, 10)
WEIGHTS = (0, Q, Q // 2, INTERIOR)
SPECIAL_PAIRS = (
    (0x00000000, 0x00000001), (0x00000001, 0x00000002),
    (0x00000002, 0x00000003), (0x007FFFFF, 0x00800000),
    (0x00800000, 0x00800001), (0x3F000000, 0x3F000001),
    (0x3F000001, 0x3F000002), (0x3F7FFFFF, 0x3F800000),
    (0x80000000, 0x00000000), (0x00000001, 0x00000000),
    (0x00800001, 0x007FFFFF), (0x3EAAAAAB, 0x3F2AAAAB),
    (0x3E800000, 0x3F400000), (0x3F400000, 0x3E800000),
    (0x3F800000, 0x3F800000), (0x00000000, 0x00000000),
)
SPEECH_PAIRS = (
    (0xBF800000, 0x3F800000), (0xBF000000, 0x3F000000),
    (0xBF000001, 0x3F000002), (0x80000001, 0x00000000),
)
HALF_FIRST_ELEVEN = (
    0x00000000, 0x00000002, 0x00000002, 0x00800000,
    0x00800000, 0x3F000000, 0x3F000002, 0x3F800000,
    0x00000000, 0x00000000, 0x00800000,
)


def _pair(index, kind):
    if index < len(SPECIAL_PAIRS):
        return SPECIAL_PAIRS[index]
    if kind == 1 and index < 20:
        return SPEECH_PAIRS[index - 16]
    exponent = 1 + ((index - 16) % 126)
    other_exponent = 127 - exponent
    left = (exponent << 23) | ((index * 0x10203) & 0x7FFFFF)
    right = (other_exponent << 23) | ((index * 0x30105 + 1) & 0x7FFFFF)
    if kind == 1:
        left |= 0x80000000 if index & 1 else 0
        right |= 0x80000000 if index & 2 else 0
    return left, right


def _store64(raw, offset, value):
    raw[offset:offset + 8] = value.to_bytes(8, "little")


def make_case(index, *, checkpoint, progress):
    if (type(index) is not int or not 0 <= index < 12 or not callable(checkpoint)
            or type(progress) is not dict or progress):
        raise ValueError("fixed fixture index or checkpoint")
    progress.update(stage="entry", input_prefix=None, initial_output_prefix=None, filled_lanes=0)
    checkpoint()
    kind = 0 if index < 4 or index in (8, 10) else 1
    count = 784 if kind == 0 else 4096
    weight = WEIGHTS[index % 4] if index < 8 else Q // 2
    if index == 10:
        weight = Q + 1
    raw = bytearray(68 + 8 * count)
    progress.update(stage="input", input_prefix=raw, kind=kind, n=count, weight=weight)
    for offset, value in ((0, 314159265), (8, 1), (16, kind), (24, count)):
        _store64(raw, offset, value)
    for limb in range(4):
        _store64(raw, 32 + 8 * limb, (weight >> (32 * limb)) & 0xFFFFFFFF)
    for lane in range(count):
        if lane % 64 == 0:
            checkpoint()
        left, right = _pair(lane, kind)
        if lane == count - 1:
            left = 0x3F000001 if kind == 0 else 0xBF000001
            right = 0x3F000002
        raw[64 + 4 * lane:68 + 4 * lane] = left.to_bytes(4, "little")
        offset = 64 + 4 * count + 4 * lane
        raw[offset:offset + 4] = right.to_bytes(4, "little")
        progress["filled_lanes"] = lane + 1
    if index == 8:
        raw[-8:-4] = (0x80000001).to_bytes(4, "little")
    if index == 9:
        raw[-8:-4] = (0x7FC00001).to_bytes(4, "little")
    if index == 11:
        raw[-4:] = b"\x01\0\0\0"
    # Refusals start from an exact successful zero-output layout at old k=Q.
    # Positive cases instead start with nonzero reserved/scratch/padding bytes.
    initial = bytearray(516 + 4 * count) if index >= 8 else bytearray(b"\xA5" * (516 + 4 * count))
    progress.update(stage="initial_output", initial_output_prefix=initial)
    for offset, value in ((0, 314159266), (8, 1), (16, 1),
                          (24, count), (32, count), (40, kind), (48, 0)):
        _store64(initial, offset, value)
    progress["stage"] = "final_check"
    checkpoint()
    progress["stage"] = "returned"
    return {
        "name": NAMES[index], "index": index, "kind": kind, "n": count,
        "weight": weight, "core_status": EXPECTED_CORE_STATUS[index],
        "input": bytes(raw), "initial_output": bytes(initial),
    }


def check_hand_anchors(case, status, output, *, checkpoint):
    """Independent hand-calculated checks supplement the full integer oracle."""
    checkpoint()
    if status != case["core_status"] or len(output) != 516 + 4 * case["n"]:
        raise AssertionError("fixed case status or output length")
    if status != 0:
        if output != case["initial_output"]:
            raise AssertionError("preflight refusal changed the old output")
        return
    count, raw = case["n"], case["input"]
    weight = case["weight"]
    if weight in (0, Q):
        base = 64 + (4 * count if weight == 0 else 0)
        for lane in range(count):
            if lane % 64 == 0:
                checkpoint()
            expected = int.from_bytes(raw[base + 4 * lane:base + 4 * lane + 4], "little")
            if expected & 0x7FFFFFFF == 0:
                expected = 0
            actual = int.from_bytes(output[512 + 4 * lane:516 + 4 * lane], "little")
            if actual != expected:
                raise AssertionError("endpoint must reproduce the chosen word with canonical zero")
        if output[64:144] != bytes(80):
            raise AssertionError("endpoint rounding error must be exactly zero")
    if weight == Q // 2:
        actual = tuple(int.from_bytes(output[512 + 4 * i:516 + 4 * i], "little") for i in range(11))
        if actual != HALF_FIRST_ELEVEN:
            raise AssertionError("half-weight normal/subnormal/ties-to-even anchors")
        error = sum(int.from_bytes(output[64 + 8 * i:72 + 8 * i], "little") << (32 * i) for i in range(10))
        if error != 1 << 251:
            raise AssertionError("half-weight maximum error must attain 2^251")
    if output[416:512] != bytes(96) or output[-4:] != bytes(4):
        raise AssertionError("complete reserved and padding bytes must be zero")
    checkpoint()
