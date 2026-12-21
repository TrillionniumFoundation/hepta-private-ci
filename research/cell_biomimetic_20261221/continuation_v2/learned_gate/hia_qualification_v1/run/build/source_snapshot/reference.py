"""Exact integer reference and byte packing, separate from native execution."""

import hashlib
import io
import struct

Q, LIMIT = 1 << 24, 8 << 24
INVALID_INPUT, OUTPUT_RANGE = 0xFFFFFFFF, 0xFFFFFFFE
PROFILE = "cell-head-affine-q24-v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode_original(payload, expected_pin):
    """Read pinned historical HEPTACH1 data; grants no source authenticity."""
    require(len(payload) <= 16384 and hashlib.sha256(payload).hexdigest() == expected_pin, "original payload pin")
    reader = io.BytesIO(payload)

    def take(count):
        value = reader.read(count)
        require(len(value) == count, "truncated HEPTACH1")
        return value

    def number(fmt):
        return struct.unpack(">" + fmt, take(struct.calcsize(">" + fmt)))[0]

    require(take(8) == b"HEPTACH1" and number("H") == 1, "HEPTACH1 profile")
    size = number("H")
    require(1 <= size <= 128, "cell identity length")
    cell, generation = take(size).decode("utf-8"), number("Q")
    encoder, semantic = list(take(32)), list(take(32))
    width, actions = number("H"), number("H")
    count = number("I")
    require(1 <= width <= 64 and 1 <= actions <= 16 and count == (actions + 2) * width, "head shape")
    weights = [number("q") for _ in range(count)]
    require(number("H") == actions + 2, "bias shape")
    bias = [number("q") for _ in range(actions + 2)]
    threshold = number("q")
    require(reader.read() == b"" and generation > 0, "head tail/generation")
    return dict(profile=PROFILE, cell_id=cell, generation=generation,
                encoder_digest=encoder, head_digest=semantic, input_width=width,
                action_width=actions, weights_q24=weights, bias_q24=bias,
                abstain_threshold_q24=threshold)


def pack(head, features):
    """Pack already source-validated head values without rounding or rescaling.

    Identity/generation/feature provenance belongs to the caller's Rust owners;
    this numerical adapter cannot authenticate those identities or authorize use.
    """
    require(head["profile"] == PROFILE, "native head profile")
    width, actions = head["input_width"], head["action_width"]
    weights, bias = head["weights_q24"], head["bias_q24"]
    threshold = head["abstain_threshold_q24"]
    require(type(width) is int and 1 <= width <= 64, "bounded input width")
    require(type(actions) is int and 1 <= actions <= 16, "action width")
    require(len(weights) == (actions + 2) * width and len(bias) == actions + 2, "parameter shape")
    require(len(features) == width, "feature width")
    values = [*weights, *bias, *features]
    require(all(type(value) is int and -LIMIT <= value <= LIMIT for value in values), "Q24 range")
    require(type(threshold) is int and 0 <= threshold <= LIMIT, "threshold range")
    source = struct.pack(f"<{len(weights) + len(bias)}i", *weights, *bias)
    workspace = struct.pack("<QQQq", 1, width, actions, threshold) + struct.pack(f"<{width}i", *features)
    return source, b"\x6d" * (8 * (actions + 3)), workspace


def raw_reference(source, output, workspace):
    """ABI oracle; every rejected call returns all mutable bytes unchanged."""
    if len(workspace) < 32:
        return INVALID_INPUT, output
    version, width, actions, threshold = struct.unpack_from("<QQQq", workspace)
    if version != 1 or not 1 <= width <= 64 or not 1 <= actions <= 16 or not 0 <= threshold <= LIMIT:
        return INVALID_INPUT, output
    rows = actions + 2
    if len(source) != 4 * rows * (width + 1) or len(workspace) != 32 + 4 * width or len(output) != 8 * (rows + 1):
        return INVALID_INPUT, output
    values = struct.unpack(f"<{rows * (width + 1)}i", source)
    features = struct.unpack_from(f"<{width}i", workspace, 32)
    if any(not -LIMIT <= value <= LIMIT for value in (*values, *features)):
        return INVALID_INPUT, output
    scores = []
    for row in range(rows):
        total = values[rows * width + row] * Q
        total += sum(values[row * width + column] * value for column, value in enumerate(features))
        # Rust signed integer division truncates toward zero, including negatives.
        score = (abs(total) // Q) * (-1 if total < 0 else 1)
        if not -LIMIT <= score <= LIMIT or (row == rows - 1 and score < 0):
            return OUTPUT_RANGE, output
        scores.append(score)
    return len(output), struct.pack(f"<{rows}qQ", *scores, int(scores[-1] > threshold))
