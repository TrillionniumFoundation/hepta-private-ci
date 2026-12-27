"""Only the already selected train-N2 words; never decode saved leaf G/M."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile
import numpy as np
import ntrain_parameters as old
import adaptive_actor_parameters as parameters
import initial_walsh_field as initial
import natural400_media as media
import memory_codec as memory
from natural400_kernel import FrozenInnovationKernel
from natural400_common import owned
from actor72_support import same_words
from a72g_contract import INPUTS, WALSH_ARRAYS, ORIGINAL_OWNER, PATHS


def _read(path, cap):
    p = Path(path)
    if not p.is_absolute() or str(p) != path or any(q.is_symlink() for q in (p, *p.parents)):
        raise ValueError("Canonical nonsymlink original file path")
    with p.open("rb") as f:
        a = os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError("Bounded singly linked original file")
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    return {"raw": raw, "before": tuple(getattr(a, k) for k in fields),
            "after": tuple(getattr(b, k) for k in fields)}


def _original(label, row, output, retain):
    retain({"operation": "input_file", "phase": "request", "label": label, "pin": row})
    try:
        value = _read(row["path"], 16 << 20)
    except BaseException as error:
        retain({"operation": "input_file", "phase": "exception", "label": label,
                "type": type(error).__name__, "message": str(error)})
        raise
    retain({"operation": "input_file", "phase": "returned", "label": label, "value": value})
    raw = value["raw"]
    if (value["before"] != value["after"] or len(raw) != value["before"][2]
            or len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]):
        raise ValueError("Fixed original byte identity changed: " + label)
    p = Path(output) / "input_originals" / (label + (".json" if label == "compact_binding" else ".npz"))
    p.parent.mkdir(exist_ok=True)
    with p.open("xb") as f:
        if f.write(raw) != len(raw):
            raise OSError("Short write retaining original input")
        f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise OSError("Original-input full readback differs")
    return raw


def _zip(raw, members, cap):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        if len(info) != members or len({i.filename for i in info}) != members:
            raise ValueError("Exact retained NPZ membership")
        total = 0
        for i in info:
            if (not i.filename.endswith(".npy") or "/" in i.filename or "\\" in i.filename
                    or i.is_dir() or i.flag_bits & 1 or i.compress_type not in (0, 8)
                    or i.file_size > 16 << 20):
                raise ValueError("Bounded canonical numeric NPZ member")
            total += i.file_size
        if total > cap:
            raise ValueError("Retained NPZ total expansion cap")
        return tuple(i.filename[:-4] for i in info)


def _array(z, name, shape, retain):
    # ZIP integrity bytes and the exact selected NPY are retained before decode.
    raw = z.read(name + ".npy")
    retain({"operation": "selected_array_decode", "phase": "request", "name": name,
            "npy_raw": raw, "shape": shape})
    try:
        value = np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=1024)
    except BaseException as error:
        retain({"operation": "selected_array_decode", "phase": "exception", "name": name,
                "type": type(error).__name__, "message": str(error)})
        raise
    retain({"operation": "selected_array_decode", "phase": "returned", "name": name, "value": value})
    if (type(value) is not np.ndarray or value.dtype.str != "<f8" or value.shape != shape
            or value.dtype.hasobject or not np.isfinite(value).all()):
        raise ValueError("Exact finite selected array: " + name)
    return owned(value)


def load_fixed_input(output, retain):
    if not callable(retain):
        raise TypeError("Immediate complete input-return retention")
    raw = {label: _original(label, pin, output, retain) for label, pin in INPUTS.items()}
    meta = json.loads(raw["compact_binding"])
    if (meta["schema"] != "ndu.native-c0.compact-N2-input.v1"
            or meta["owner_identity"] != ORIGINAL_OWNER or meta["parameter_words"] != 825327
            or meta["parameter_names"] != list(old.NAMES) or meta["new_model_target_or_eval_calls"] != 0
            or meta["provenance"]["selected_rows"] != [0, 1]
            or meta["provenance"]["source_role_train_only"] is not True
            or meta["provenance"]["eval_paths_opened"] != 0):
        raise ValueError("Original successful compact train-N2 provenance")
    if meta["npz"] != {k: INPUTS["compact_words"][k] for k in ("bytes", "sha256")}:
        raise ValueError("Original compact metadata binds the complete NPZ")
    selected = dict(old.shapes(), kernel_weight=(15, 2), kernel_bias=(2,),
                    embedding=(2, 4, 768), missing=(2, 4))
    all_shapes = dict(selected)
    all_shapes.update(("gross_%02d" % j, (2,)) for j in range(21))
    all_shapes.update(("moment_%02d" % j, (2,)) for j in range(21))
    names = _zip(raw["compact_words"], 63, 10 << 20)
    if set(names) != set(all_shapes) or set(meta["arrays"]) != set(all_shapes):
        raise ValueError("Exact63 original NPZ names")
    for name, shape in all_shapes.items():
        count = 1
        for d in shape:
            count *= d
        if meta["arrays"][name] != {"dtype": "<f8", "shape": list(shape), "bytes": count * 8}:
            raise ValueError("Original declared member layout")
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(raw["compact_words"])) as z:
        for name, shape in selected.items():
            arrays[name] = _array(z, name, shape, retain)
    original = {name: arrays[name] for name in old.NAMES}
    original_owner = old.make_owner(original)
    if (original_owner.identity != ORIGINAL_OWNER
            or original_owner.input_weights.identity != meta["input_owner_identity"]
            or original_owner.head_owner.identity != meta["head_owner_identity"]):
        raise ValueError("All seventeen original owner blocks and subowner seals")
    kernel = FrozenInnovationKernel(arrays["kernel_weight"], arrays["kernel_bias"])
    if kernel.source_id != meta["kernel_source"]:
        raise ValueError("Original independent32-word event kernel")
    if type(meta["packets"]) is not list or len(meta["packets"]) != 2:
        raise ValueError("Two original input-only packets")
    packets = []
    for p in meta["packets"]:
        memories = []
        for m in p["memories"]:
            value = base64.b64decode(m["raw_base64"], validate=True)
            memories.append(memory.Memory(m["mode"], value, tuple(m["values"]),
                                          tuple(m["missing"]), m["sha256"]))
        packet = media.ObservedPacket(tuple(memories), p["identity"])
        media.validate_packet(packet); packets.append(packet)
    packets = tuple(packets)
    same_words(np.stack([media.missing_fraction(p) for p in packets]), arrays["missing"],
               "Original input-only missing fractions")
    if meta["paths"] != json.loads(json.dumps(PATHS)):
        raise ValueError("Original complete21 path ordering")
    walsh_names = _zip(raw["walsh_words"], 1178, 32 << 20)
    if not set(WALSH_ARRAYS.values()) <= set(walsh_names):
        raise ValueError("Qualified fwd_002 base arrays, never a favorable FD result")
    first = {}
    with zipfile.ZipFile(io.BytesIO(raw["walsh_words"])) as z:
        for key, name in WALSH_ARRAYS.items():
            first[key] = _array(z, name, initial.SHAPES[key], retain)
    if np.any(first["mix"] <= 0) or np.any(first["mix"] >= 1):
        raise ValueError("Original saved strict-interior Walsh base")
    values = dict(original, **{"initial_" + k: v for k, v in first.items()})
    values["readout_potentials"] = owned(((np.arange(3136).reshape(8, 8, 49) % 9) - 4).astype("<f8") / 8.0)
    values["readout_mix"] = owned(np.full(8, 0.5, dtype="<f8"))
    values["actor_mass"] = owned(np.zeros((8, 3), dtype="<f8"))
    owner = parameters.make_owner(values)
    records = {name: {"dtype": a.dtype.str, "shape": a.shape, "bytes": a.nbytes,
                       "sha256": hashlib.sha256(a.tobytes(order="C")).hexdigest()}
               for name, a in arrays.items()}
    records.update(("initial_" + k, {"dtype": a.dtype.str, "shape": a.shape, "bytes": a.nbytes,
                    "sha256": hashlib.sha256(a.tobytes(order="C")).hexdigest()}) for k, a in first.items())
    provenance = {"inputs": INPUTS, "original_source": meta["provenance"],
        "original_owner": ORIGINAL_OWNER, "walsh_array_names": WALSH_ARRAYS,
        "actual_compact_array_decodes": 21, "actual_Walsh_array_decodes": 3,
        "old_GM_decodes": 0, "old_GM_opaque_integrity_bytes_read": True,
        "new_target_or_eval_reads": 0, "new_encoder_or_old_initializer_calls": 0,
        "new_readout_pattern": "((arange(3136)%9)-4)/8;mix=.5;actor_mass=0",
        "new_readout_derived_from_targets": False, "old_actual_M_reused": False,
        "owner_parameter_words": 829287, "owner_parameter_blocks": 23}
    result = {"owner": owner, "original_owner": original_owner, "kernel": kernel,
              "embedding": arrays["embedding"], "missing": arrays["missing"], "packets": packets,
              "original_words": records, "provenance": provenance}
    retain({"operation": "fixed_input_selection", "phase": "returned", "value": provenance})
    return result
