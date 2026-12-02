"""Source-bound current128 inputs and exact normalized baseline advantages."""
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


def baseline_advantages(rows, posterior, branches, archived_bounds, check_budget):
    n = len(rows)
    baseline = [(F(0),F(0))]*n
    possible = np.zeros((n,6), dtype=np.bool_)
    certified = np.zeros((n,6), dtype=np.bool_)
    order = sorted(range(n),key=lambda i:(-rows[i]["state"]["tick"],i))
    assert archived_bounds.shape == (n,2) and np.isfinite(archived_bounds).all()
    for index in order:
        if index % 128 == 0: check_budget()
        action = rows[index]["baseline_action"]
        baseline[index] = action_value(action,posterior[index],branches[index],baseline)
        assert F(float(archived_bounds[index,0])) <= baseline[index][0] <= baseline[index][1] <= F(float(archived_bounds[index,1]))
    advantage_rows = 0
    for index,row in enumerate(rows):
        if index % 128 == 0: check_budget()
        for action, enabled in enumerate(row["legal"]):
            if not enabled: continue
            advantage_rows += 1
            if action == row["baseline_action"]:
                advantage = (F(0),F(0))
            else:
                advantage = sub(action_value(action,posterior[index],branches[index],baseline), baseline[index])
            possible[index,action] = advantage[1] >= 0
            certified[index,action] = advantage[0] >= 0
    return possible, certified, {"baseline_value_DP_states":n,"exact_one_step_advantage_rows":advantage_rows,
                                "uncertain_advantages_retained_possible":int(np.count_nonzero(possible & ~certified))}


def network_words(checkpoint):
    n=checkpoint["network"]
    assert len(n["w1"])==len(n["b1"])==48 and all(len(row)==85 for row in n["w1"])
    assert len(n["w2"])==len(n["b2"])==4 and all(len(row)==48 for row in n["w2"])
    result=[x for row in n["w1"] for x in row]+n["b1"]+[x for row in n["w2"] for x in row]+n["b2"]
    assert len(result)==4324 and all(math.isfinite(x) for x in result)
    return np.asarray(result,dtype="<f8")


def load_inputs(protocol, out, check_budget):
    snapshot = loads(pin(protocol["input_snapshot_path"],protocol["input_snapshot_sha256"]))
    trace_root = Path(snapshot["trace_root"])
    result = loads(pin(trace_root/"execution_v1/RESULT.json",snapshot["result"]["sha256"],snapshot["result"]["bytes"]))
    assert snapshot["result"]["sha256"] == protocol["trace"]["root_result_sha256"]
    assert result["status"]=="TERMINAL_PERMUTATION_NATIVE_QUALIFIED_WITH_NATIVE08_WORD_PARITY"
    assert result["matched_states"]==result["expected_states"]==59256 and result["actual_requests"]==131
    assert not result["source_changes"] and not result["runtime_changes"] and not result["input_changes"]
    manifest = loads(pin(trace_root/"execution_v1/MANIFEST.json",snapshot["manifest"]["sha256"],snapshot["manifest"]["bytes"]))
    input_pin = manifest["INPUT_MANIFEST.private.json"]
    same_pin(input_pin, snapshot["input_manifest"])
    input_manifest = loads(pin(trace_root/"execution_v1/INPUT_MANIFEST.private.json",input_pin["sha256"],input_pin["bytes"]))
    same_pin(snapshot["checkpoint"],input_manifest["original_checkpoint.json"])
    same_pin(snapshot["base_overlay"],input_manifest["base4324.safetensors"])
    assert snapshot["checkpoint"]["sha256"] == "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
    assert snapshot["base_overlay"]["sha256"] == "6fe55725af9dc03cfcd58b292360bf3a304ce5ffe4f6713aa860c421b0cb2074"
    checkpoint_raw=pin(trace_root/"inputs/original_checkpoint.json",snapshot["checkpoint"]["sha256"],snapshot["checkpoint"]["bytes"])
    base_raw=pin(trace_root/"inputs/base4324.safetensors",snapshot["base_overlay"]["sha256"],snapshot["base_overlay"]["bytes"])
    checkpoint=loads(checkpoint_raw)
    original_words=network_words(checkpoint)
    assert np.all(np.abs(original_words) <= 1e6)
    length=struct.unpack("<Q",base_raw[:8])[0]
    header=loads(base_raw[8:8+length])
    assert set(header) == {"__metadata__", "network.f64"}
    assert header["network.f64"]=={"dtype":"F64","shape":[4324],"data_offsets":[0,34592]}
    assert base_raw[8+length:]==original_words.tobytes()
    assert header["__metadata__"]=={"schema":"hepta.fit53.lossless-network-overlay.v1",
        "original_checkpoint_json":checkpoint_raw.decode(),"original_checkpoint_sha256":sha(checkpoint_raw)}
    count=59256
    h=np.empty((count,49),dtype="<f8")
    bank7=np.empty(count,dtype="<f8")
    heads=np.empty((count,4),dtype="<f8")
    scores=np.empty((count,6),dtype="<f8")
    legal=np.empty((count,6),dtype=np.bool_)
    possible=np.empty((count,6),dtype=np.bool_)
    certified=np.empty((count,6),dtype=np.bool_)
    actions=np.empty(count,dtype="<i8")
    initial_input_pins = [{**snapshot[name], "absolute_path":str(trace_root/snapshot[name]["path"])}
                          for name in ("result","manifest","input_manifest","checkpoint","base_overlay")]
    initial_input_pins.append({"absolute_path":protocol["input_snapshot_path"],"sha256":protocol["input_snapshot_sha256"]})
    norm_path=Path(snapshot["norm_root"])/"execution_v1/RESULT.json"
    norm=loads(pin(norm_path,protocol["norm_screen"]["result_sha256"]))
    assert norm["row_selected"] is None and norm["beta_selected"] is None
    assert norm["checkpoint_sha256"] == sha(checkpoint_raw) and norm["base_sha256"] == sha(base_raw)
    initial_input_pins.append({"absolute_path":str(norm_path),"sha256":protocol["norm_screen"]["result_sha256"]})
    keys=[];worlds=[];offset=0
    ledger={"baseline_value_DP_states":0,"exact_one_step_advantage_rows":0,"uncertain_advantages_retained_possible":0}
    for ordinal,entry in enumerate(snapshot["worlds"]):
        check_budget()
        assert entry["ordinal"]==ordinal
        same_pin(entry["trace"],manifest[f"native/world_{ordinal:03}.json"])
        same_pin(entry["bounds"],manifest[f"comparisons/world_{ordinal:03}.BOUNDS.private.npz"])
        same_pin(entry["public"],input_manifest[f"world_{ordinal:03}.public.json"])
        raw=pin(trace_root/entry["trace"]["path"],entry["trace"]["sha256"],entry["trace"]["bytes"])
        native=loads(raw)
        assert native["implementation_sha256"]==snapshot["trace_implementation_sha256"]
        assert native["checkpoint_sha256"]==sha(checkpoint_raw)
        public_raw=pin(trace_root/entry["public"]["path"],entry["public"]["sha256"],entry["public"]["bytes"])
        assert native["public_sha256"]==[sha(public_raw)]
        rows=native["rows"]
        assert len(rows)==entry["states"]
        archived=pin(trace_root/entry["bounds"]["path"],entry["bounds"]["sha256"],entry["bounds"]["bytes"])
        with np.load(io.BytesIO(archived),allow_pickle=False) as z:
            baseline_bounds=z["baseline_value"].copy()
        posterior,branches=graph_from_trace(rows)
        local_possible,local_certified,cost=baseline_advantages(rows,posterior,branches,baseline_bounds,check_budget)
        for k,value in cost.items():ledger[k]+=value
        end=offset+len(rows);assert end<=count
        for local,row in enumerate(rows):
            i=offset+local
            h[i]=values(row["hidden_f64_le_hex"],49)
            bank7[i]=values(row["bank_f64_le_hex"],9)[7]
            heads[i]=values(row["base_head_f64_le_hex"],4)
            scores[i]=values(row["baseline_scores_f64_le_hex"],6)
            legal[i]=row["legal"];actions[i]=row["baseline_action"]
            keys.append({"public_sha256":sha(public_raw),"state_sha256":row["state_sha256"]})
        possible[offset:end]=local_possible;certified[offset:end]=local_certified
        initial_input_pins.extend([{**entry[k], "absolute_path":str(trace_root/entry[k]["path"])} for k in ("trace","bounds","public")])
        worlds.append({"ordinal":ordinal,"offset":offset,"states":len(rows),"public_json":public_raw.decode(),
                       "expected_public_sha256":sha(public_raw),"trace_sha256":sha(raw),
                       "bounds_sha256":sha(archived)})
        offset=end
    assert offset==count and len(worlds)==128 and len({(x["public_sha256"],x["state_sha256"]) for x in keys})==count
    assert np.isfinite(h).all() and np.all(np.abs(h[:,:48])<=1) and np.all(h[:,48]==1)
    assert np.isfinite(bank7).all() and np.all(bank7>=0)
    for name,raw in (("original_checkpoint.json",checkpoint_raw),("base4324.safetensors",base_raw)):
        write_bytes(out/name,raw)
    return {"snapshot":snapshot,"checkpoint_raw":checkpoint_raw,"checkpoint":checkpoint,
            "base_raw":base_raw,"original_words":original_words,"hidden":h,"bank7":bank7,
            "heads":heads,"scores":scores,"legal":legal,"possible":possible,"certified":certified,
            "old_actions":actions,"keys":keys,"initial_input_pins":initial_input_pins,"worlds":worlds,"baseline_arithmetic_ledger":ledger}

