"""Source-bound original131 action targets; no new model or optimizer work."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import io
import json
import math
import os
import stat
import struct
import numpy as np
from plan_math import choose


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        assert key not in out, "duplicate JSON key"
        out[key] = value
    return out


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, expected, size=None):
    path = Path(path)
    path_before = path.lstat()
    assert stat.S_ISREG(path_before.st_mode) and not path.is_symlink()
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        fields = ("st_dev", "st_ino", "st_size", "st_mode", "st_nlink", "st_mtime_ns", "st_ctime_ns")
        identity = lambda value: tuple(getattr(value, field) for field in fields)
        assert before.st_nlink == 1 and identity(path_before) == identity(before)
        assert size is None or before.st_size == size
        assert before.st_size <= 256 * 1024**2
        raw = handle.read()
        after = os.fstat(handle.fileno())
        assert identity(before) == identity(after) == identity(path.lstat())
    assert sha(raw) == expected, str(path)
    if size is not None: assert len(raw) == size, str(path)
    return raw


def write_bytes(path, raw):
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        import os
        os.fsync(handle.fileno())


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def state_key(value):
    if value is None or isinstance(value, (str, bool)):
        return (type(value).__name__, value)
    if isinstance(value, (int, float)):
        if isinstance(value, int): assert abs(value) <= 2**53
        assert math.isfinite(value)
        return ("f64", struct.pack("<d", float(value)))
    if isinstance(value, list): return ("list", tuple(state_key(x) for x in value))
    assert isinstance(value, dict)
    return ("object", tuple((key, state_key(value[key])) for key in sorted(value)))


def same_pin(left, right):
    assert left["bytes"] == right["bytes"] and left["sha256"] == right["sha256"]


def values(hexadecimal, count):
    raw = bytes.fromhex(hexadecimal)
    assert len(raw) == 8*count
    array = np.frombuffer(raw, dtype="<f8").copy()
    assert np.isfinite(array).all()
    return array


def point(value):
    value = F(float(value))
    return value, value


def add(a, b):
    return a[0]+b[0], a[1]+b[1]


def sub(a, b):
    return a[0]-b[1], a[1]-b[0]


def multiply(a, b):
    products = [x*y for x in a for y in b]
    return min(products), max(products)


def terminal(action, posterior):
    lo, hi = posterior
    if action == 0: return F(0), F(0)
    if action == 4: return 1-2*hi, 1-2*lo
    assert action == 5
    return 2*lo-1, 2*hi-1


def action_value(action, posterior, branches, value):
    if action in (0,4,5): return terminal(action, posterior)
    total = (F(0), F(0))
    for child, probability, fee in branches[action-1]:
        total = add(total, multiply(sub(value[child], (fee,fee)), probability))
    return total


def graph_from_trace(rows):
    posterior, branches = [], []
    keys = set()
    for index, row in enumerate(rows):
        assert row["native_state_index"] == index
        key = bytes.fromhex(row["state_key_hex"])
        assert sha(key) == row["state_sha256"] and key not in keys
        keys.add(key)
        # Current trace already binds its numeric State to this serialized key.
        assert state_key(loads(key)) == state_key(row["state"])
        p = values(row["verifier_endpoint_f64_le_hex"], 2)
        assert 0 <= p[0] <= p[1] <= 1
        posterior.append((F(float(p[0])), F(float(p[1]))))
        mask = row["legal"]
        assert len(mask)==6 and all(type(x) is bool for x in mask) and all(mask[i] for i in (0,4,5))
        scores = values(row["baseline_scores_f64_le_hex"],6)
        assert choose(scores,mask) == row["baseline_action"]
        edges = [[],[],[]]
        for edge in row["branches"]:
            action = edge["action"]
            child = edge["next_native_state_index"]
            assert type(action) is int and 1 <= action <= 3 and mask[action]
            assert type(child) is int and 0 <= child < len(rows)
            assert rows[child]["state"]["tick"] > row["state"]["tick"]
            probability = values(edge["normalized_probability_f64_le_hex"],2)
            assert 0 <= probability[0] <= probability[1] <= 1
            fee = values(edge["fee_f64_le_hex"],1)[0]
            assert fee >= 0
            actual_fee = float(rows[child]["state"]["charges"]) - float(row["state"]["charges"])
            assert struct.pack("<d",actual_fee) == fee.tobytes()
            edges[action-1].append((child,(F(float(probability[0])),F(float(probability[1]))),F(float(fee))))
        for action in range(1,4):
            assert bool(edges[action-1]) == mask[action]
            if mask[action]:
                assert sum((p[0] for _,p,_ in edges[action-1]),F(0)) <= 1
                assert sum((p[1] for _,p,_ in edges[action-1]),F(0)) >= 1
        branches.append(edges)
    return posterior, branches


def network_words(checkpoint):
    n=checkpoint["network"]
    assert len(n["w1"])==len(n["b1"])==48 and all(len(row)==85 for row in n["w1"])
    assert len(n["w2"])==len(n["b2"])==4 and all(len(row)==48 for row in n["w2"])
    result=[x for row in n["w1"] for x in row]+n["b1"]+[x for row in n["w2"] for x in row]+n["b2"]
    assert len(result)==4324 and all(math.isfinite(x) for x in result)
    return np.asarray(result,dtype="<f8")


def load_inputs(protocol, out, check_budget):
    snapshot = loads(pin(protocol["input_snapshot_path"], protocol["input_snapshot_sha256"]))
    root = Path(snapshot["trace_root"])
    result = loads(pin(root / "execution_v1/RESULT.json", snapshot["result"]["sha256"], snapshot["result"]["bytes"]))
    assert snapshot["result"]["sha256"] == protocol["trace"]["root_result_sha256"]
    assert result["status"] == "TERMINAL_PERMUTATION_NATIVE_QUALIFIED_WITH_NATIVE08_WORD_PARITY"
    assert result["matched_states"] == result["expected_states"] == 59256
    assert result["actual_requests"] == 131
    assert not any(result[k] for k in ("source_changes", "runtime_changes", "input_changes"))
    manifest = loads(pin(root / "execution_v1/MANIFEST.json", snapshot["manifest"]["sha256"], snapshot["manifest"]["bytes"]))
    same_pin(manifest["INPUT_MANIFEST.private.json"], snapshot["input_manifest"])
    input_manifest = loads(pin(root / "execution_v1/INPUT_MANIFEST.private.json", snapshot["input_manifest"]["sha256"], snapshot["input_manifest"]["bytes"]))
    same_pin(snapshot["checkpoint"], input_manifest["original_checkpoint.json"])
    same_pin(snapshot["base_overlay"], input_manifest["base4324.safetensors"])
    assert snapshot["checkpoint"]["sha256"] == "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
    assert snapshot["base_overlay"]["sha256"] == "6fe55725af9dc03cfcd58b292360bf3a304ce5ffe4f6713aa860c421b0cb2074"
    checkpoint_raw = pin(root / "inputs/original_checkpoint.json", snapshot["checkpoint"]["sha256"], snapshot["checkpoint"]["bytes"])
    base_raw = pin(root / "inputs/base4324.safetensors", snapshot["base_overlay"]["sha256"], snapshot["base_overlay"]["bytes"])
    checkpoint = loads(checkpoint_raw)
    original = network_words(checkpoint)
    length = struct.unpack("<Q", base_raw[:8])[0]
    header = loads(base_raw[8:8+length])
    assert set(header) == {"__metadata__", "network.f64"}
    assert header["network.f64"] == {"dtype":"F64", "shape":[4324], "data_offsets":[0,34592]}
    assert base_raw[8+length:] == original.tobytes()
    assert header["__metadata__"] == {"schema":"hepta.fit53.lossless-network-overlay.v1",
        "original_checkpoint_json":checkpoint_raw.decode(), "original_checkpoint_sha256":sha(checkpoint_raw)}
    records = {protocol["input_snapshot_path"]:{"sha256":protocol["input_snapshot_sha256"]}}
    for name in ("result", "manifest", "input_manifest", "checkpoint", "base_overlay"):
        records[str(root / snapshot[name]["path"])] = snapshot[name]
    n = 59256
    hidden = np.empty((n,49), dtype="<f8")
    scores = np.empty((n,6), dtype="<f8")
    heads = np.empty((n,4), dtype="<f8")
    legal = np.empty((n,6), dtype=np.bool_)
    actions = np.empty(n, dtype="<i8")
    targets = np.empty(n, dtype="<i8")
    keys, worlds = [], []
    offset = 0
    for ordinal, entry in enumerate(snapshot["worlds"]):
        check_budget()
        assert entry["ordinal"] == ordinal
        same_pin(entry["trace"], manifest[f"native/world_{ordinal:03}.json"])
        same_pin(entry["public"], input_manifest[f"world_{ordinal:03}.public.json"])
        native_raw = pin(root / entry["trace"]["path"], entry["trace"]["sha256"], entry["trace"]["bytes"])
        public = pin(root / entry["public"]["path"], entry["public"]["sha256"], entry["public"]["bytes"])
        native = loads(native_raw)
        assert native["implementation_sha256"] == snapshot["trace_implementation_sha256"]
        assert native["checkpoint_sha256"] == sha(checkpoint_raw)
        assert native["public_sha256"] == [sha(public)]
        rows = native["rows"]
        assert len(rows) == entry["states"]
        for local, row in enumerate(rows):
            i = offset + local
            assert row["native_state_index"] == local
            key = bytes.fromhex(row["state_key_hex"])
            assert sha(key) == row["state_sha256"]
            assert state_key(loads(key)) == state_key(row["state"])
            hidden[i] = values(row["hidden_f64_le_hex"],49)
            scores[i] = values(row["baseline_scores_f64_le_hex"],6)
            heads[i] = values(row["base_head_f64_le_hex"],4)
            mask = row["legal"]
            assert len(mask) == 6 and all(type(x) is bool for x in mask)
            assert all(mask[a] for a in (0,4,5))
            legal[i] = mask
            old, target = row["baseline_action"], row["candidate_action"]
            assert old == choose(scores[i], mask) and old in range(1,6)
            assert type(target) is int and mask[target]
            if old in (1,2,3):
                assert target == old and scores[i,old] > 0
            else:
                assert target in (4,5)
                p = values(row["verifier_endpoint_f64_le_hex"],2)
                assert 0 <= p[0] <= p[1] <= 1 and (p[1] < 0.5 or p[0] > 0.5)
                assert target == (5 if p[0] > 0.5 else 4)
            actions[i], targets[i] = old, target
            keys.append({"public_sha256":sha(public),"state_sha256":row["state_sha256"]})
        for name in ("trace", "public"):
            records[str(root / entry[name]["path"])] = entry[name]
        worlds.append({"ordinal":ordinal,"offset":offset,"states":len(rows),"public_json":public.decode(),
            "expected_public_sha256":sha(public),"trace_sha256":sha(native_raw)})
        offset += len(rows)
    assert offset == n and len(worlds) == 128
    assert len({(k["public_sha256"],k["state_sha256"]) for k in keys}) == n
    assert np.all(np.abs(hidden[:,:48]) <= 1) and np.all(hidden[:,48] == 1)
    for name, raw in (("original_checkpoint.json",checkpoint_raw),("base4324.safetensors",base_raw)):
        write_bytes(out / name,raw)
    return {"snapshot":snapshot,"original_words":original,"checkpoint":checkpoint,
        "checkpoint_raw":checkpoint_raw,"base_raw":base_raw,"hidden":hidden,"heads":heads,
        "scores":scores,"legal":legal,"old_actions":actions,"targets":targets,
        "keys":keys,"worlds":worlds,"input_records":records}

