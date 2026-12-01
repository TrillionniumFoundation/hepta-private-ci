"""Source-only independent public-input contract check; no forward or DP.
The fixture encoder is intentionally not imported. Exact words are decoded and
compared to the two predeclared formulas used by the independent reference.
"""
import hashlib
import struct
from fractions import Fraction
from exact_reference import A, B, public_parameters
from wire_readback import finite_word


def authenticate_case(name, files, source_pins, checkpoint):
    raw = files["CAPSULE.bin"]
    root = files["ROOT_WORDS.bin"]
    if len(raw) != 52894 or len(root) != 272 or raw[:8] != b"H33CAP1\n":
        raise ValueError("PUBLIC_CAPSULE_SHAPE")
    expected_pins = b"".join(source_pins[k] for k in ("model", "public", "root_state_provenance"))
    if raw[8:104] != expected_pins:
        raise ValueError("PUBLIC_EMBEDDED_SOURCE_PINS")
    params = public_parameters(name)
    cursor, words = 104, 0

    def word(expected):
        nonlocal cursor, words
        bits = int.from_bytes(raw[cursor:cursor + 8], "little")
        cursor += 8
        observed = finite_word(bits)
        words += 1
        if observed != expected or (expected == 0 and bits != 0):
            raise ValueError("PUBLIC_WORD_CONTRACT:" + str(words))
        if words % 128 == 0:
            checkpoint("PUBLIC_INPUT_WORD_BLOCK", {"words_checked": words, "cursor": cursor})
        return bits

    for i in range(31):
        word(Fraction(i - 15, 16))
    word(Fraction(-1))
    word(Fraction(1))
    for row in params["confusion"]:
        for value in row:
            word(value)
    drive = (0, 1, -1, 0, 1, -1) if name == A else (0, 1, 0, -1, 0, 0)
    epsilon = Fraction(1, 1 << 60)
    b_prices = (Fraction(1), epsilon, Fraction(0), epsilon, Fraction(1, 2), epsilon)
    for tick in range(6):
        word(Fraction(params["duration_half_units"][tick], 2))
        actual_drive = struct.unpack("<b", raw[cursor:cursor + 1])[0]
        cursor += 1
        if actual_drive != drive[tick]:
            raise ValueError("PUBLIC_DRIVE")
        word(params["reliability"][tick])
        word(Fraction(params["read_grid_units"][tick], 64) if name == A else b_prices[tick])
        delay = raw[cursor]
        cursor += 1
        if delay != params["delay"][tick]:
            raise ValueError("PUBLIC_DELAY")
        for source in range(33):
            if name == A:
                shift = (1, 2, 3, 1, 2, 3)[tick]
                allowed = ((source + shift) % 33, (source + shift + 1) % 33)
                for destination in range(33):
                    word(Fraction(1, 2) if destination in allowed else Fraction(0))
            else:
                destination = 32 - source if tick in (1, 3) and source in (0, 32) else source
                for j in range(33):
                    value = (Fraction((1 << 40) - 1, 1 << 40)
                             if tick == 0 and source == 0 else Fraction(1))
                    word(value if j == destination else Fraction(0))
    word(Fraction(1, 8))
    word(Fraction(1, 32) if name == A else Fraction(0))
    word(Fraction(1, 32) if name == A else epsilon)
    word(Fraction(1, 4))
    if cursor != 52860:
        raise ValueError("PUBLIC_CONTROLLER_OFFSET")
    controller = bytes((0, 3, 0, 0, 255, 255, 0)) + struct.pack(
        "<QQQ", 0x3fe0000000000000, 0, 0) + bytes((0, 255, 0))
    if raw[cursor:] != controller:
        raise ValueError("PUBLIC_INITIAL_CONTROLLER")
    root_words = list(struct.unpack("<34Q", root))
    expected_root = params["root_mass"] + [Fraction(1)]
    for bits, expected in zip(root_words, expected_root):
        if finite_word(bits) != expected or (expected == 0 and bits != 0):
            raise ValueError("PUBLIC_ROOT_CHART_WORD")
    record = {"case": name, "status": "COMPLETE",
              "capsule_bytes": len(raw), "root_bytes": len(root),
              "capsule_sha256": hashlib.sha256(raw).hexdigest(),
              "root_sha256": hashlib.sha256(root).hexdigest(),
              "law_words_compared": words, "root_words_compared": 34,
              "controller_bytes_compared": len(controller),
              "source_pin_bytes_compared": 96,
              "private_input_or_original_checkpoint_authority": False,
              "coefficient_validation_is_not_a_forward_or_bellman_call": True}
    checkpoint("PUBLIC_INPUT_CONTRACT_RETURNED", record)
    return root_words, record
