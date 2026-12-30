"""Source-only fixed Copy15 storage contract; no execution authority."""
from dataclasses import dataclass
import hashlib
import json

AUTHORITY = "DENY_ALL"
PROFILE = "hepta.copy15-retained-f32-tree.v1"
WIRE = "hepta.copy-f32-tree-wire.v1"
MEMBERS = ("controller", "decision", "image", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
FULL_LIMITS = (2506240, 10, 476, 52288)
MAX_OWNER_OPERATIONS = 32
MAX_RETAINED = 4 * 1024 * 1024
MAX_DECISION_JSON = 65536
MAX_PROOF_JSON = 16384
MAX_BLOB = 4 * 1024 * 1024
MAX_NODES = 1024
MAX_DEPTH = 12
MODEL_FAMILY_SCOPE = "frozen-image28-video32-batch1-only"
SHAPES = {"image": (1, 28, 28), "video": (1, 3, 32, 32),
          "image_fast": (1, 32), "video_fast": (64, 16)}

class Unsupported(ValueError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def exact_int(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise Unsupported(name)
    return value

def hex_digest(value, name):
    if type(value) is not str or len(value) != 64 or any(
            c not in "0123456789abcdef" for c in value):
        raise Unsupported(name)
    return value

@dataclass(frozen=True)
class Envelope:
    role: str
    tensor_shapes: tuple
    string_bytes: int
    nodes: int = MAX_NODES

    @property
    def tensor_count(self):
        return len(self.tensor_shapes)

    @property
    def tensor_bytes(self):
        total = 0
        for shape in self.tensor_shapes:
            count = 1
            for size in shape:
                count *= size
            total += 4 * count
        return total

    @property
    def serialized_bytes(self):
        # Header <=16 bytes. Every ordinary node costs <=9 framing bytes;
        # each F32 Tensor costs <=22 framing bytes at rank<=4. This larger
        # bound counts key nodes, all duplicate Tensor occurrences and UTF8.
        return (16 + 16 * self.nodes + self.string_bytes
                + 32 * self.tensor_count + self.tensor_bytes)

def envelope(role, image_mode=None, image_index=0, video_index=0, stopped=False):
    if role in ("controller", "decision"):
        return Envelope(role, (), 98304 if role == "decision" else 8192)
    if role == "emission_image":
        return Envelope(role, (SHAPES["image"],), 0, 1)
    if role == "emission_video":
        return Envelope(role, (SHAPES["video"],), 0, 1)
    if role == "image":
        if image_mode not in ("absent", "copy", "learned"):
            raise Unsupported("image branch")
        exact_int(image_index, 0, 2, "image action prefix")
        if image_mode == "absent" or image_index == 0:
            shapes = ()
        elif image_mode == "copy":
            if image_index != 1:
                raise Unsupported("copy has exactly one generation action")
            shapes = (SHAPES["image"],) * 2
        else:
            shapes = (SHAPES["image_fast"],) * 4
            if image_index == 2:
                shapes += (SHAPES["image"],) * 2
        return Envelope(role, shapes, 8192)
    if role == "video":
        exact_int(video_index, 0, 8, "video action prefix")
        if video_index == 0:
            shapes = ()
        else:
            delivered = video_index // 2
            pending = int(video_index % 2 == 0 and video_index < 8 and not stopped)
            shapes = ((SHAPES["video_fast"],) * 4
                      + (SHAPES["video"],) * (1 + delivered + pending))
        return Envelope(role, shapes, 8192)
    raise Unsupported("unknown bounded serialization role")

def plan_actions(mode, count):
    if mode not in ("absent", "copy", "learned"):
        raise Unsupported("plan mode")
    exact_int(count, 0, 4, "video prefix")
    slots = []
    for slot in range(8):
        row = []
        if mode == "learned" and slot == 0:
            row.append(("image", "initialize"))
        if mode == "learned" and slot == 1:
            row.append(("image", "readout"))
        if mode == "copy" and slot == 1:
            row.append(("image", "initialize"))
        if count and slot < 2 * count:
            row.append(("video", "initialize" if slot == 0 else
                        "readout" if slot % 2 else "advance"))
        slots.append(tuple(row))
    return tuple(slots)

def stage_envelopes(mode, count):
    """All eight WAIT/service prefixes, cleanup, and close. No models."""
    image_index = video_index = image_outputs = video_outputs = 0
    rows = []
    for slot, actions in enumerate(plan_actions(mode, count)):
        for kind, action in actions:
            if kind == "image":
                image_index += 1
                image_outputs += int(mode == "copy" or action == "readout")
            else:
                video_index += 1
                video_outputs += int(action == "readout")
        rows.append(dict(stage="slot-" + str(slot), image_index=image_index,
            video_index=video_index, image_outputs=image_outputs, video_outputs=video_outputs,
            image=envelope("image", mode, image_index),
            video=envelope("video", video_index=video_index)))
    for stage in ("cleanup", "close"):
        rows.append(dict(stage=stage, image_index=image_index, video_index=video_index,
            image_outputs=image_outputs, video_outputs=video_outputs,
            image=envelope("image", mode, image_index),
            video=envelope("video", video_index=video_index, stopped=True)))
    return rows
