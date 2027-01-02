"""Strict byte custody and one-time selected-field decoding. Never imports model code."""
import base64, gzip, hashlib, io, json, os, stat, struct
from pathlib import Path

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_json(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            need(k not in d, "DUPLICATE_JSON_KEY")
            d[k] = v
        return d
    def reject(x):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def read_file(path, cap=4194304):
    p = Path(path)
    need(p.is_absolute() and all(not q.is_symlink() for q in (p, *p.parents)), "SYMLINK_OR_RELATIVE")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= cap, "REGULAR_EXTENT")
        pieces, remaining = [], s.st_size
        while remaining:
            b = os.read(fd, min(65536, remaining))
            need(bool(b), "SHORT_READ")
            pieces.append(b); remaining -= len(b)
        need(os.read(fd, 1) == b"", "GREW_DURING_READ")
        t = os.fstat(fd)
        need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns) ==
             (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns), "INPUT_CHANGED")
        return b"".join(pieces)
    finally:
        os.close(fd)

def pinned(path, d):
    raw = read_file(path)
    need(len(raw) == d["bytes"] and sha(raw) == d["sha256"], "BYTE_IDENTITY:" + str(path))
    return raw

def preflight(root, descriptors):
    root = Path(root)
    need(root.is_absolute(), "ABSOLUTE_INPUT_ROOT")
    raw, failures = {}, []
    for d in descriptors:
        name = d["path"]
        need(isinstance(name, str) and not Path(name).is_absolute() and ".." not in Path(name).parts,
             "RELATIVE_INPUT_NAME")
        try:
            raw[name] = pinned(root / name, d)
        except (OSError, ValueError) as e:
            failures.append({"path": name, "expected_bytes": d["bytes"],
                             "expected_sha256": d["sha256"], "type": type(e).__name__,
                             "message": str(e)})
    return raw, failures

def unpack_capture(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        decoded = f.read(16 * 1024 * 1024 + 1)
    need(len(decoded) <= 16 * 1024 * 1024, "CAPTURE_EXPANSION")
    return unique_json(decoded)

def b64(doc, key, size):
    raw = base64.b64decode(doc[key], validate=True)
    need(len(raw) == size, "BASE64_EXTENT:" + key)
    return raw

def action_factors(raw):
    need(10 <= len(raw) <= 65536, "ADAPTER_EXTENT")
    n = struct.unpack_from("<Q", raw)[0]
    need(0 < n <= 32768 and 8+n < len(raw), "ADAPTER_HEADER_EXTENT")
    h = unique_json(raw[8:8+n])
    names = {"model.scorer.1.A","model.scorer.1.B","model.scorer.3.A",
             "model.scorer.3.B","model.act_head.2.A","model.act_head.2.B"}
    need(set(h) - {"__metadata__"} == names, "SIX_ADAPTER_FACTORS")
    spans, bodies = [], {}
    for name in sorted(names):
        d = h[name]
        need(set(d) == {"dtype","shape","data_offsets"} and d["dtype"] == "F32", "TENSOR_DESCRIPTOR")
        shape, off = d["shape"], d["data_offsets"]
        need(type(shape) is list and 1 <= len(shape) <= 2 and
             all(type(k) is int and 0 < k <= 4096 for k in shape), "TENSOR_SHAPE")
        need(type(off) is list and len(off) == 2 and all(type(k) is int for k in off), "TENSOR_OFFSETS")
        count = 1
        for k in shape:
            count *= k
        start, end = off
        need(0 <= start <= end <= len(raw)-8-n and end-start == 4*count, "TENSOR_EXTENT")
        spans.append((start,end)); bodies[name] = raw[8+n+start:8+n+end]
    pos = 0
    for start, end in sorted(spans):
        need(start == pos, "TENSOR_GAP_OR_OVERLAP"); pos = end
    need(pos == len(raw)-8-n, "TRAILING_ADAPTER_BYTES")
    need(h["model.act_head.2.A"]["shape"] == [1,64] and
         h["model.act_head.2.B"]["shape"] == [2,1], "ACT_ADAPTER_SHAPES")
    return bodies["model.act_head.2.A"], bodies["model.act_head.2.B"]

def validate_act_sources(raw, requirements, parameters, with_pooled=True):
    pins = {d["path"]: d for d in requirements["act_required_files"]}
    cap = unpack_capture(raw["capture/action_inputs.private.json.gz"])
    need(cap["schema"] == "wsp.fixed72.action-diagnostic-inputs.v1", "CAPTURE_SCHEMA")
    need(cap["hidden_shape"] == [72,256] and cap["editable_columns"] == list(range(64)), "CAPTURE_SHAPES")
    need(cap["new_labels"] == 0 and cap["new_model_forwards"] == 0 and
         cap["price_labels_must_not_be_used"] is True, "CAPTURE_SCOPE")
    need(cap["capture_manifest_sha256"] == pins["old72/MANIFEST.json"]["sha256"], "CAPTURE_MANIFEST")
    need(cap["latest_adapter_sha256"] == requirements["child_adapter_sha256"], "CHILD_ADAPTER")
    need(cap["parent_adapter_sha256"] == requirements["parent_adapter_sha256"], "PARENT_ADAPTER")
    rows = cap["rows"]
    need(len(rows) == 72 and len(cap["source_record_hashes"]) == 72, "CAPTURE_ROWS")
    for i, row in enumerate(rows):
        need(type(row["index"]) is int and row["index"] == i, "CAPTURE_ORDER")
        need(row["kind"].upper() == ("PRICE" if i < 32 else "ACT"), "CAPTURE_ROLES")
    job = unique_json(raw["authority/TRAINING_JOB.original.json"])
    binding = unique_json(raw["authority/CAPTURE72_BINDING.original.json"])
    need(len(job["training_row_ids"]) == 32 and len(binding["rows"]) == 72, "AUTHORITY_ROWS")
    need(set(job["training_row_ids"]) == {r["row_id"] for r in binding["rows"][:32]}, "TRAIN_ROLE_IDS")
    candidate = unique_json(raw["config/candidate_manifest.private.json"])
    need(candidate["price_calibration"] == parameters["child_artifact_consumer"]["price_calibration"], "PRICE_PROFILE_SOURCE")
    ad = base64.b64decode(cap["latest_adapter_safetensors_b64"], validate=True)
    need(sha(ad) == requirements["child_adapter_sha256"], "ADAPTER_RAW_IDENTITY")
    a, b = action_factors(ad)
    logits = b64(cap, "logits_f32le_b64", 72*2*4)
    for i, proof in enumerate(cap["source_record_hashes"]):
        want = requirements["action_logit_pins"][i]["sha256"]
        need(proof["logits_sha256"] == want and sha(logits[i*8:(i+1)*8]) == want, "LOGIT_ROW_IDENTITY")
    a0 = unique_json(raw["act0/MANIFEST.private.json"])
    desc = {d["tensor"]: d for d in a0["tensors"]}
    need(set(desc) == {"act_head.0.weight","act_head.0.bias"}, "ACT0_TENSORS")
    for name, shape, file in (("act_head.0.weight",[256,772],"act_head_0_weight.f32le"),
                              ("act_head.0.bias",[256],"act_head_0_bias.f32le")):
        d = desc[name]
        need(d["shape"] == shape and d["f32_file"] == file and
             d["f32_sha256"] == pins["act0/"+file]["sha256"], "ACT0_SOURCE_IDENTITY")
    return {"base": b64(cap,"base_head_f32le_b64",512*4),
            "bias": b64(cap,"head_bias_f32le_b64",2*4),
            "a": a, "b": b, "logits": logits,
            "weight0": raw["act0/act_head_0_weight.f32le"],
            "bias0": raw["act0/act_head_0_bias.f32le"],
            "pooled": [raw["old72/%03d_act_input.bin" % i] for i in range(72)] if with_pooled else None,
            "semantic_label_values_used": 0,
            "mixed_capture_authority_candidate_JSON_parsed": True}
