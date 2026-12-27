"""Read the actual428 base return, never reconstruct or re-seal an old Tree."""
import io
import json
import struct
from pathlib import Path
import numpy as np
import n4_fraction
import old428_reader
from integration_io import record

CLASS = "__retained_class__"

def plain_saved(capture):
    """Old typed descriptors become inert containers/arrays, not model classes."""
    seen = {}; active = set()
    def walk(value):
        if value is None or type(value) in (str, bool, int): return value
        keys = set(value)
        if keys == n4_fraction.FIELDS: return n4_fraction.decode(value)
        if keys == {"python_float_hex", "ieee754_le_hex"}:
            result = struct.unpack("<d", bytes.fromhex(value["ieee754_le_hex"]))[0]
            if result.hex() != value["python_float_hex"]: raise ValueError("Saved F64 identity")
            return result
        if keys == {"numpy_scalar_dtype", "raw_hex"}:
            dtype = np.dtype(value["numpy_scalar_dtype"])
            if dtype.hasobject: raise ValueError("No object scalar")
            return np.frombuffer(bytes.fromhex(value["raw_hex"]), dtype=dtype)[0]
        if keys == {"module", "source_file", "sha256"}: return dict(value)
        if keys == {"python_bytes", "length"}:
            raw = capture["byte_values"][value["python_bytes"]]
            if len(raw) != value["length"]: raise ValueError("Saved byte length")
            return raw
        if keys == {"object_ref"}:
            if value["object_ref"] in active: raise ValueError("No cyclic model reconstruction")
            return seen[value["object_ref"]]
        token = value["object_id"]
        if token in seen: raise ValueError("Duplicate expanded object definition")
        active.add(token)
        if "array" in value:
            raw = capture["array_bytes"][value["array"]["content"]]
            result = np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=65536)
            if result.dtype.hasobject: raise ValueError("Numeric retained array only")
            result.setflags(write=False)
        elif "dict_items" in value:
            result = {}
            for key, item in value["dict_items"]:
                key = walk(key)
                if key in result: raise ValueError("Duplicate decoded mapping key")
                result[key] = walk(item)
        elif "tuple" in value: result = tuple(walk(item) for item in value["tuple"])
        elif "list" in value: result = [walk(item) for item in value["list"]]
        elif "class" in value:
            result = {CLASS: value["class"]}
            for name, item in value["fields"]:
                if name in result: raise ValueError("Duplicate inert class field")
                result[name] = walk(item)
        else: raise ValueError("Unsupported retained descriptor")
        active.remove(token); seen[token] = result
        return result
    return walk(capture["value"])

def restore_projection(admission, fixture):
    """Admission was completed before the work deadline and scientific imports.

    Full old archive hash/normal/source/PROCESS was checked independently.
    Here recheck the complete raw journal before and after one old-format scan.
    The only class representations returned by plain_saved are inert mappings.
    """
    if admission.get("schema") != "ndu.learned8.old428.admitted.v1" or admission.get("passed") is not True:
        raise ValueError("Explicit original428 admission")
    frames = Path(admission["frames_path"])
    if record(frames, cap=512 << 20) != admission["frames"]: raise ValueError("Old journal changed")
    names = ("call_000015_return", "call_000434_return")
    expanded = dict(old428_reader.read_captures(frames.parent, names))
    for role, name in zip(("tree_forward", "native_objective_independent"), names):
        manifest = dict(expanded[name]["manifest"])
        manifest.pop("computation_returned")
        if manifest != admission["selected"][role]["capture"]:
            raise ValueError("Exact actual428 capture descriptor")
    tree = plain_saved(expanded[names[0]])
    obj = plain_saved(expanded[names[1]])
    if (tree[CLASS] != "natural400_walsh_core.Tree"
        or obj[CLASS] != "natural400_objective_walsh_native.Objective"
        or tree["identity"] != admission["tree_identity"]
        or obj["identity"] != admission["objective_identity"]
        or obj["tree"]["identity"] != tree["identity"]
        or tree["owner"]["identity"] != fixture["owner"].identity
        or tree["kernel"]["source_id"] != fixture["kernel"].source_id
        or tree["static"] is not False or len(tree["nodes"]) != 21):
        raise ValueError("Original saved tree/objective/input source binding")
    for name, expected in (("embedding", fixture["embedding"]), ("missing", fixture["missing"])):
        actual = tree["input_tape"][name]
        if actual.dtype != expected.dtype or actual.shape != expected.shape or actual.tobytes() != expected.tobytes():
            raise ValueError("Original two-row input words changed")
    for key in ("gross", "moments"):
        if set(obj[key]) != set(fixture[key]): raise ValueError("All21 original leaf maps")
        for path, expected in fixture[key].items():
            actual = obj[key][path]
            if actual.dtype != expected.dtype or actual.shape != expected.shape or actual.tobytes() != expected.tobytes():
                raise ValueError("Saved original leaf word binding")
    nodes = {}
    for path, node in tree["nodes"].items():
        nodes[path] = {"state": {k: node["state"][k] for k in ("boundary", "active", "age", "escape")},
            "features": node["readout_tape"]["output"],
            "head_raws": node["head_tape"]["raws"], "head_outputs": node["head_tape"]["outputs"],
            **{k: node[k] for k in ("actor_features", "actor_logits", "soft_policy", "policy", "log_policy", "log_reach")},
            "signals": {action: {k: value[k] for k in ("raw", "probability_plus")}
                        for action, value in node["signals"].items()}}
    if record(frames, cap=512 << 20) != admission["frames"]: raise ValueError("Old journal changed after read")
    return {"schema": "ndu.walsh.saved-baseline-projection.v1", "input": tree["input_tape"]["output"],
        "nodes": nodes, "provenance": {"actual428_admission": admission,
            "class_construction_or_reseal": False, "old_tree_forward_calls": 0,
            "old_C0_calls": 0, "old_whole_journal_scans_in_this_loader": 1,
            "full_source_input_and_objective_word_binding": True}}
