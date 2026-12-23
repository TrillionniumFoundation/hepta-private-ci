"""Read one exact, pre-extracted train-only byte bundle; no bank or media load."""
from dataclasses import dataclass
from types import MappingProxyType
import hashlib
import io
import json
import math
import zipfile
import numpy as np

ARCHIVE_SHA = "2eaf44e43385ab0ebf4eeb82dd787fabec3411688c5369e3a1bfb43685d9e109"
ARCHIVE_BYTES = 169517
MANIFEST_SHA = "1ae45f16155ce92b0bb6cbb0c44fda801ced507186c2946bd70e9f5cddf8b667"
INITIAL_SHA = "a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d"
SHAPES = {
    "base.adapter_w": (4,4,768), "base.adapter_b": (4,4),
    "base.flow1_w": (32,44), "base.flow1_b": (32,),
    "base.flow2_w": (16,32), "base.flow2_b": (16,),
    "phase.bias_0": (4,), "phase.U_1": (4,4), "phase.bias_1": (4,)}
FILES = frozenset(("INPUT_MANIFEST.json", "embeddings.f32le", "masks.f32le",
    "parameters.f32le", "historical_feedback.f64le",
    "original/frozen_sites.json", "original/initial.layout.json"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def bad(value):
        raise ValueError("Nonfinite JSON")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def number(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("Nonfinite JSON")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=number)


def array(raw, dtype, shape):
    if type(raw) is not bytes:
        raise TypeError("Immutable original words required")
    value = np.frombuffer(raw, dtype=dtype).reshape(shape)
    if not np.isfinite(value).all():
        raise ValueError("Finite original words required")
    return value


@dataclass(frozen=True)
class MeasurementInputs:
    context_order: tuple
    embeddings: object
    masks: object
    parameters: object
    parameter_words: object
    feedback: object
    historical_roots: object
    historical_children: object
    phase_signature_repr: str
    binding: object
    archive_words: bytes
    files: object
    array_checks: tuple

    def check_unchanged(self):
        if len(self.archive_words) != ARCHIVE_BYTES or digest(self.archive_words) != ARCHIVE_SHA:
            raise ValueError("The admitted input archive changed")
        if digest(self.files["INPUT_MANIFEST.json"]) != MANIFEST_SHA:
            raise ValueError("The original extraction manifest changed")
        for name, spec in self.binding["files"].items():
            raw = self.files[name]
            if len(raw) != spec["bytes"] or digest(raw) != spec["sha256"]:
                raise ValueError("An input member changed: "+name)
        for value, raw in self.array_checks:
            if value.flags.writeable or value.tobytes(order="C") != raw:
                raise ValueError("An immutable input-array view changed")
        if json.dumps(self.binding, sort_keys=True, separators=(",", ":"), allow_nan=False) != json.dumps(
                parse(self.files["INPUT_MANIFEST.json"]), sort_keys=True,
                separators=(",", ":"), allow_nan=False):
            raise ValueError("The decoded binding metadata changed")


def read_inputs(archive_words):
    if (type(archive_words) is not bytes or len(archive_words) != ARCHIVE_BYTES
            or digest(archive_words) != ARCHIVE_SHA):
        raise ValueError("The exact separately extracted private train-input ZIP is required")
    with zipfile.ZipFile(io.BytesIO(archive_words)) as archive:
        infos = archive.infolist()
        if (len(infos) != 7 or {i.filename for i in infos} != FILES
                or any(i.is_dir() or i.flag_bits & 1 for i in infos)
                or sum(i.file_size for i in infos) != 274644):
            raise ValueError("Exactly seven bounded input members required")
        files = {info.filename: archive.read(info) for info in infos}
    if digest(files["INPUT_MANIFEST.json"]) != MANIFEST_SHA:
        raise ValueError("The externally frozen extraction witness differs")
    m = parse(files["INPUT_MANIFEST.json"])
    if (m["schema"] != "carry-mlp-paired-train-byte-inputs-v1"
            or m["contexts"] != list(range(8,16)) or set(m["files"]) != FILES-{"INPUT_MANIFEST.json"}
            or m["initial_checkpoint"]["sha256"] != INITIAL_SHA
            or m["parameter_order"] != list(SHAPES)
            or m["held_input_fixed_zero"] is not True
            or m["phase_U_0"] != [[0],[0],[0],[0]]):
        raise ValueError("The fixed input/parameter/schedule contract differs")
    for name, spec in m["files"].items():
        if len(files[name]) != spec["bytes"] or digest(files[name]) != spec["sha256"]:
            raise ValueError("Bundled original member differs: "+name)
    layout = parse(files["original/initial.layout.json"])
    entries = {row["name"]: row for row in layout["layout"]}
    phase = layout["phase"]
    if (layout["sha256"] != INITIAL_SHA or layout["arm"] != "phase_trainable"
            or phase["steps"] != 4 or phase["center"] != -.2 or phase["scale"] != .1
            or phase["held_U_0"] != [[0.],[0.],[0.],[0.]]):
        raise ValueError("Original complete-checkpoint layout differs")
    parameters, words, checks, offset = {}, {}, [], 0
    for name, row in zip(SHAPES, m["parameters"]):
        old = entries[name]
        count = math.prod(SHAPES[name])*4
        if (row["name"] != name or row["shape"] != list(SHAPES[name])
                or row["offset"] != offset or row["bytes"] != count
                or row["original_offset"] != old["offset"]
                or old["shape"] != row["shape"] or old["bytes"] != count
                or row["original_checkpoint_sha256"] != INITIAL_SHA):
            raise ValueError("Exact selected-block offsets and shapes required")
        raw = files["parameters.f32le"][offset:offset+count]
        if digest(raw) != row["sha256"]:
            raise ValueError("Selected original parameter words differ")
        value = array(raw, "<f4", SHAPES[name])
        bound = 1 if name == "phase.U_1" else 4
        if np.max(np.abs(value)) > bound:
            raise ValueError("Original parameter box exceeded")
        parameters[name], words[name] = value, raw
        checks.append((value,raw))
        offset += count
    if len(parameters) != 9 or offset != len(files["parameters.f32le"]):
        raise ValueError("Complete nine-block train-only parameter subset required")

    embeddings = array(files["embeddings.f32le"], "<f4", (8,4,768))
    masks = array(files["masks.f32le"], "<f4", (8,4))
    feedback = array(files["historical_feedback.f64le"], "<f8", (8,4,2,16))
    if (len(m["embeddings"]) != 8 or len(m["observations"]) != 64
            or len(m["parameters"]) != 9 or not np.array_equal(masks, np.ones((8,4),np.float32))):
        raise ValueError("Complete fixed embedding/mask/observation rows required")
    for i, row in enumerate(m["embeddings"]):
        raw = files["embeddings.f32le"][i*12288:(i+1)*12288]
        if (row["context_index"] != i+8 or row["split"] != "train"
                or row["offset"] != i*12288 or row["bytes"] != 12288
                or row["sha256"] != digest(raw) or row["shape"] != [4,768]
                or row["original_descriptor"]["sha256"] != digest(raw)
                or row["mask_f32_hex"] != masks[i].tobytes().hex()):
            raise ValueError("Original training embedding linkage differs")
    for row_index, row in enumerate(m["observations"]):
        i, branch = divmod(row_index, 8)
        action, sign_index = divmod(branch, 2)
        raw = files["historical_feedback.f64le"][128*row_index:128*(row_index+1)]
        tree = m["original_trees"][i]
        if (row["context_index"] != i+8 or row["action"] != action
                or row["innovation"] != (-1,1)[sign_index]
                or row["node_index"] != branch+1 or row["payload_index"] != 4+9*branch
                or row["post_action_remaining"] != 1 or row["feedback_offset"] != 128*row_index
                or row["bytes"] != 128 or row["feedback_f64_hex"] != raw.hex()
                or row["sha256"] != digest(raw) or row["tree_member"] != tree["member"]
                or row["tree_sha256"] != tree["sha256"] or tree["context_index"] != i+8):
            raise ValueError("Saved public-observation order or provenance differs")
    sites = parse(files["original/frozen_sites.json"])
    if (sites["schema"] != "natural-proposal-frozen-text-sites-v1"
            or sites["checkpoint_sha256"] != INITIAL_SHA
            or sites["context_order"] != list(range(8,16))
            or sites["targets_present"] is not False or len(sites["sites"]) != 152):
        raise ValueError("Original fixed training sites required")
    root_words, child_words = [], []
    for i in range(8):
        rows = sites["sites"][19*i:19*(i+1)]
        expected = [(0,0,0),(0,-1,4),(0,1,13)]
        expected += [(node,sign,5+9*(node-1)+j)
                     for node in range(1,9) for j,sign in enumerate((-1,1))]
        node_words = {}
        for row, (node,sign,payload) in zip(rows, expected):
            raw = bytes.fromhex(row["state_f32_hex"])
            if (row["context_index"] != i+8 or row["node_index"] != node
                    or row["sign"] != sign or row["payload_index"] != payload or len(raw) != 64):
                raise ValueError("Exact nineteen-site state layout required")
            previous = node_words.setdefault(node,raw)
            if previous != raw:
                raise ValueError("Repeated head sites must share the same public state")
        if sites["tree_sha256"][i] != m["original_trees"][i]["sha256"]:
            raise ValueError("Historical sites and saved observations must bind the same tree")
        root_words.append(node_words[0])
        child_words.extend(node_words[node] for node in range(1,9))
    roots = array(b"".join(root_words), "<f4", (8,16))
    children = array(b"".join(child_words), "<f4", (8,4,2,16))
    checks += [(embeddings, files["embeddings.f32le"]), (masks, files["masks.f32le"]),
               (feedback, files["historical_feedback.f64le"]),
               (roots,b"".join(root_words)), (children,b"".join(child_words))]
    result = MeasurementInputs(tuple(m["contexts"]),embeddings,masks,
        MappingProxyType(parameters),MappingProxyType(words),feedback,roots,children,
        phase["signature_repr"],m,archive_words,MappingProxyType(files),tuple(checks))
    result.check_unchanged()
    return result
