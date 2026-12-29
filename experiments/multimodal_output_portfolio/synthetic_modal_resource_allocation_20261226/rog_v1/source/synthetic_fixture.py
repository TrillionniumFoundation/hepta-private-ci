"""Fixed manufactured two-context problem; no bank or natural-data import."""
from fractions import Fraction
from hashlib import sha256
import numpy as np
import memory_codec as memory
from natural400_common import owned, seal

CONTEXTS = ("A", "B")
ARMS = ("none", "image", "video", "allocator", "direct_allocator")
NU = Fraction(1, 16000)
ETA = 4
ACTIONS = ("none", "image", "video")
REPAIR_UNITS = {"none": 0, "image": 2, "video": 9}


def observed(context):
    if context not in CONTEXTS:
        raise ValueError("Fixed synthetic context")
    image_level, video_level = (255, 0) if context == "A" else (0, 255)
    text = (65, 95)
    image = [image_level] * 3072
    for y in range(8, 24):
        for x in range(8, 24):
            for c in range(3):
                image[96*y+3*x+c] = 128
    audio = (0,) * 16000
    video = (video_level,) * 3072 + (128,) * 6144 + (video_level,) * 3072
    return tuple(memory.serialize_integers(m, values) for m, values in enumerate(
        (text, tuple(image), audio, video)))


def anchor():
    """Manufactured post-head words, NOT an old neural/full400 owner."""
    rows = (owned(np.zeros((64, 257), dtype="<f8")),
            owned(np.full(3072, -1.0, dtype="<f8")),
            owned(np.zeros(16000, dtype="<f8")),
            owned(np.full(12288, -1.0, dtype="<f8")))
    identity = seal("synthetic.image-video.constant-output.v1",
                    tuple(("modality" + str(m), row) for m, row in enumerate(rows)))
    return {"identity": identity, "heads": rows,
            "scope": "fixed post-head F64 owner; no neural parameters/encoder/QVI",
            "output_words": 47808}


def target_values(context):
    """Called ONLY by the post-generation release gate in the study."""
    if context not in CONTEXTS:
        raise ValueError("Fixed synthetic target context")
    image_level, video_level = (255, 0) if context == "A" else (0, 255)
    return ((65, 33), (image_level,) * 3072, (0,) * 16000,
            (video_level,) * 12288)


def allocator(packet):
    # This operator has NO context label, targets, qualities or candidate table.
    a = packet.memories[1].values[0]
    b = packet.memories[3].values[0]
    scores = (Fraction(a, 255), Fraction(b, 255))
    action = "none" if a == b else ("image" if scores[0] > scores[1] else "video")
    return {"action": action, "visible_scores": scores, "controller_units": 1}


def direct_allocator(packet):
    a = packet.memories[1].values[0]
    b = packet.memories[3].values[0]
    if a > b:
        action = "image"
    elif b > a:
        action = "video"
    else:
        action = "none"
    return {"action": action, "visible_samples": (a, b), "controller_units": 1}


def budget(action, controller_units):
    if type(controller_units) is not int or controller_units not in (0, 1):
        raise ValueError("Declared fixed-mode/paid-controller identity")
    if action == "both":
        repair = 11
    elif action in REPAIR_UNITS:
        repair = REPAIR_UNITS[action]
    else:
        raise ValueError("No unregistered action")
    record = {"action": action, "controller_units": controller_units,
              "repair_units": repair, "repair_cap": 9,
              "base_units": 48, "emit_units": 72,
              "path_units": 120 + controller_units + repair,
              "price": NU}
    record["admitted"] = repair <= 9
    return record


def expected_quality(context, action):
    # Independent hand-derived literal table, not a second SSE implementation.
    qi = Fraction(1) if context == "B" or action == "image" else Fraction(3, 4)
    qv = Fraction(1) if context == "A" or action == "video" else Fraction(1, 2)
    gross = Fraction(1) if (context, action) in (("A", "image"), ("B", "video")) else (
        Fraction(27, 32) if context == "A" else Fraction(11, 16))
    return {"qualities": (Fraction(1), qi, Fraction(1), qv), "gross": gross}
