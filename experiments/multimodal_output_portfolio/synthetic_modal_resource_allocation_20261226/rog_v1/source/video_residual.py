"""Visible-frame video repair. A new decoder operator, not a head-weight edit.

Only frame 0 and frame 3 are read. The original head row is the immutable
anchor. Sixteen disjoint blocks fill frames 1 and 2; no target is an argument.
Call each public computation through the already qualified n4 Meter.call.
"""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import numpy as np
import natural400_media as media
from natural400_common import checked, owned

FRAME = 3072
BLOCKS = 16
WIDTH = FRAME // BLOCKS
PROFILE = "natural400.visible-video-linear-residual.v1"

@dataclass(frozen=True)
class Geometry:
    observation_identity: str
    first: bytes
    last: bytes
    identity: str

def _geometry_id(observation, first, last):
    return sha256((PROFILE + ":" + observation).encode("ascii")
                  + first + last).hexdigest()

def validate_geometry(value):
    if (type(value) is not Geometry
            or type(value.observation_identity) is not str
            or len(value.observation_identity) != 64
            or any(c not in "0123456789abcdef" for c in value.observation_identity)
            or type(value.first) is not bytes or len(value.first) != FRAME
            or type(value.last) is not bytes or len(value.last) != FRAME
            or value.identity != _geometry_id(
                value.observation_identity, value.first, value.last)):
        raise ValueError("Exact visible first/last-frame geometry required")
    return value

def geometry(packet):
    media.validate_packet(packet)
    item = packet.memories[3]
    if (len(item.values) != 4 * FRAME
            or item.missing != tuple(range(FRAME, 3 * FRAME))
            or any(type(v) is not int or not 0 <= v <= 255 for v in item.values)
            or any(item.values[k] != 128 for k in item.missing)):
        raise ValueError("Four RGB8 frames with the two middle frames missing")
    first, last = bytes(item.values[:FRAME]), bytes(item.values[3 * FRAME:])
    return validate_geometry(Geometry(packet.identity, first, last,
        _geometry_id(packet.identity, first, last)))

def endpoint_discrepancy(value):
    validate_geometry(value)
    return Fraction(sum(abs(a - b) for a, b in zip(value.first, value.last)),
                    255 * FRAME)

def _nearest_third(numerator):
    # numerator/3 cannot be a half-integer. This is exact nearest-integer,
    # with the same answer as ties-to-even; no floating comparison is used.
    whole, remainder = divmod(numerator, 3)
    return whole + (1 if remainder == 2 else 0)

@dataclass(frozen=True)
class RepairStep:
    geometry_identity: str
    index: int
    start: int
    stop: int
    frame_one_codes: bytes
    frame_two_codes: bytes
    video: np.ndarray

def repair_block(value, previous, index):
    validate_geometry(value)
    checked(previous, (4 * FRAME,), "complete anchored video head row")
    if np.any(np.abs(previous) > 1):
        raise ValueError("Original numeric output domain")
    if type(index) is not int or not 0 <= index < BLOCKS:
        raise ValueError("One of the sixteen distinct block indices")
    start, stop = index * WIDTH, (index + 1) * WIDTH
    one = bytes(_nearest_third(2 * value.first[k] + value.last[k])
                for k in range(start, stop))
    two = bytes(_nearest_third(value.first[k] + 2 * value.last[k])
                for k in range(start, stop))
    output = np.array(previous, dtype="<f8", order="C", copy=True)
    # New post-head decoder values. Endpoints -1/+1 are allowed here; this
    # does not assert finite old tanh logits can attain those endpoints.
    output[FRAME + start:FRAME + stop] = (
        np.frombuffer(one, dtype=np.uint8).astype("<f8") / 127.5 - 1.)
    output[2 * FRAME + start:2 * FRAME + stop] = (
        np.frombuffer(two, dtype=np.uint8).astype("<f8") / 127.5 - 1.)
    return RepairStep(value.identity, index, start, stop, one, two, owned(output))

def validate_completed(value, anchor, steps, output):
    """Post-return structural check. It does not redo the interpolation."""
    validate_geometry(value)
    checked(anchor, (4 * FRAME,), "anchor video")
    checked(output, (4 * FRAME,), "repaired complete video")
    if type(steps) is not tuple or len(steps) != BLOCKS:
        raise ValueError("All sixteen actually returned disjoint blocks required")
    for index, step in enumerate(steps):
        if (type(step) is not RepairStep or step.geometry_identity != value.identity
                or step.index != index or step.start != index * WIDTH
                or step.stop != (index + 1) * WIDTH
                or type(step.frame_one_codes) is not bytes
                or type(step.frame_two_codes) is not bytes
                or len(step.frame_one_codes) != WIDTH
                or len(step.frame_two_codes) != WIDTH):
            raise ValueError("Returned block order or extent differs")
        checked(step.video, (4 * FRAME,), "complete returned block video")
        previous = anchor if index == 0 else steps[index - 1].video
        mask = np.ones(4 * FRAME, dtype=bool)
        mask[FRAME + step.start:FRAME + step.stop] = False
        mask[2 * FRAME + step.start:2 * FRAME + step.stop] = False
        if previous[mask].tobytes() != step.video[mask].tobytes():
            raise ValueError("A repair block changed a different output coordinate")
    if output.tobytes() != steps[-1].video.tobytes():
        raise ValueError("Terminal video is not the final actual block return")
    if np.any(np.abs(output) > 1):
        raise ValueError("Residual decoder numeric output domain")
    return {"blocks": len(steps), "missing_codes": 2 * FRAME,
            "visible_head_words_preserved": 2 * FRAME,
            "integer_codes_not_head_parameters": True}

def verify_hard_video(value, steps, emitted):
    """Run only after the entire compose return has already been retained."""
    validate_geometry(value)
    if (type(emitted) is not dict
            or emitted.get("observation_identity") != value.observation_identity
            or emitted.get("target_accesses") != 0
            or type(emitted.get("decoded")) is not tuple
            or len(emitted["decoded"]) != 4):
        raise ValueError("Complete target-free actual four-modality return")
    decoded = emitted["decoded"][3]
    if not decoded[0] or len(decoded[1]) != 4 * FRAME:
        raise ValueError("Actual video decoder did not return all RGB8 samples")
    actual = bytes(decoded[1])
    one = b"".join(step.frame_one_codes for step in steps)
    two = b"".join(step.frame_two_codes for step in steps)
    expected = value.first + one + two + value.last
    if actual != expected:
        raise ValueError("F64 head conversion or hard codec changed a proposed code")
    return {"hard_video_sha256": sha256(actual).hexdigest(),
            "all_12288_codes_match": True, "targets_read": 0}
