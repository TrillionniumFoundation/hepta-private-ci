"""Strict artifact/readback helpers for one frozen native router candidate."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dense-retention-20261130"))
from run_public_digits import native_child

Q = 1 << 24
PRIOR_COMMIT = "1f53dbb7b34b622ea68947f21635201d868cb665"
PRIOR_MANIFEST = "9e7b58fd429c6d929396228bb0be20b8705b40782072bb6906e82c0746e006fe"
PRIOR_SOURCE = "a06e401a5d4ec8cf40c6795985846a8006a1d7cf768a5fdb28b8b17fae0e9780"
PROFILE = "hepta.digits-kernel-router.continuous-integer-calibration.v1"
PREDICTION_SCHEMA = "hepta.digits-kernel-router.calibrated-predictions.v1"
MODES = ("intact", "cut_parent", "cut_child", "mismatch")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def load(path, limit=4 * 1024 * 1024):
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), "regular input required")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "input byte bound")
    value = json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    return value, raw

def save(path, value, compact=False):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False,
        separators=(",", ":") if compact else None,
        indent=None if compact else 2) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
    return sha(raw)

def manifest(root, expected=None):
    root = Path(root)
    entries, raw = load(root / "MANIFEST.json")
    if expected is not None:
        require(sha(raw) == expected, "pinned original manifest")
    present = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "symlink in execution")
        if path.is_file():
            present.add(str(path.relative_to(root)))
    require(present == set(entries) | {"MANIFEST.json"}, "complete execution coverage")
    require(len(entries) <= 4096, "manifest count")
    total = 0
    for name, pin in entries.items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "manifest path")
        require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 64 * 1024 * 1024, "manifest file bound")
        total += pin["bytes"]
        require(total <= 64 * 1024 * 1024, "manifest total byte bound")
        with (root / relative).open("rb") as stream:
            data = stream.read(pin["bytes"] + 1)
        require(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "manifest entry: " + name)
    return dict(manifest_sha256=sha(raw), entries=len(entries), bytes=total)

def seal(root):
    entries = {str(path.relative_to(root)): dict(bytes=path.stat().st_size,
        sha256=sha(path.read_bytes())) for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != "MANIFEST.json"}
    save(root / "MANIFEST.json", entries)

def score(rows):
    old = [row for row in rows if row["actual"] < 5]
    new = [row for row in rows if row["actual"] >= 5]
    regressions = sum(row["parent"] == row["actual"] and row["predicted"] != row["actual"] for row in old)
    correct = sum(row["predicted"] == row["actual"] for row in new)
    return dict(old_rows=len(old), new_rows=len(new),
        old_correct=sum(row["predicted"] == row["actual"] for row in old),
        new_correct=correct, old_regressions=regressions,
        eligible=regressions == 0 and 5 * correct >= 4 * len(new))

def project(rows, threshold, mode):
    require(type(threshold) is int and -Q <= threshold <= Q and mode in MODES, "route profile")
    result = []
    for i, row in enumerate(rows):
        donor = rows[(i + len(rows) // 2) % len(rows)] if mode == "mismatch" else row
        margin = int(donor["route_margin_q24"])
        selected = mode == "cut_parent" or (mode != "cut_child" and margin > threshold)
        result.append(dict(index=row["index"], actual=row["actual"], parent=row["parent"],
            child=row["child"], route_margin_q24=str(margin), child_selected=selected,
            predicted=row["child"] if selected else row["parent"]))
    return result

def binary_identity(binary, expected=None):
    binary = Path(binary)
    require(not binary.is_symlink() and binary.is_file(), "regular native executable required")
    digest = hashlib.sha256()
    size = 0
    with binary.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            require(size <= 128 * 1024 * 1024, "native executable byte bound")
            digest.update(chunk)
    actual = digest.hexdigest()
    if expected is not None:
        require(actual == expected, "native executable changed during qualification")
    return actual

def counters(value, terms, divisions, forwards):
    for key, expected in (("distance_terms", terms), ("integer_divisions", divisions), ("forward_calls", forwards)):
        require(type(value[key]) is int and value[key] == expected, "native cost counter")
    require(type(value["elapsed_nanos"]) is int and value["elapsed_nanos"] >= 0, "native elapsed counter")

def invoke(root, name, binary, data, files, variant, threshold, mode, binary_sha256,
        expected=None, training_digest=None, *, model_sha256, input_sha256):
    output = root / "evaluations" / name
    argv = [binary, "predict_calibrated", data, files["parent"], files["child"],
        files["router"], files["encoder"], variant, threshold, mode, output]
    require(set(model_sha256) == set(files), "complete immutable model pins")
    def check_artifacts():
        for artifact, path in files.items():
            _, artifact_raw = load(path)
            require(sha(artifact_raw) == model_sha256[artifact], "native model artifact changed")
        current_input, current_raw = load(data)
        require(sha(current_raw) == input_sha256, "native input changed")
        return current_input, current_raw
    binary_identity(binary, binary_sha256)
    inputs, input_raw = check_artifacts()
    try:
        code = native_child(root, name, argv)
    finally:
        binary_identity(binary, binary_sha256)
        check_artifacts()
    require(code == 0, "native prediction failed: " + name)
    result, raw = load(output / "RESULT.json")
    n = len(inputs["rows"])
    require(result["schema"] == PREDICTION_SCHEMA and result["calibration_profile"] == PROFILE
        and result["authority"] == "DENY_ALL", "calibrated native schema/profile")
    require(result["input_sha256"] == sha(input_raw) and result["variant"] == variant
        and type(result["threshold_q24"]) is int and result["threshold_q24"] == threshold
        and result["intervention"] == mode, "native invocation binding")
    for name, file in files.items():
        require(result[name + "_sha256"] == model_sha256[name], "native artifact identity")
    require(result["encoder_digest"] == result["encoder_sha256"], "actual encoder identity")
    require(type(result["encoder_artifact_bytes"]) is int
        and result["encoder_artifact_bytes"] == files["encoder"].stat().st_size, "encoder artifact byte count")
    require(type(result["center_word_bytes"]) is int and result["center_word_bytes"] == 32768, "encoder center word bytes")
    require(type(result["total_before_result_write_nanos"]) is int
        and result["total_before_result_write_nanos"] >= 0, "native total elapsed counter")
    if training_digest is not None:
        require(result["training_input_digest"] == training_digest, "training-input commitment")
    require(all(type(result[key]) is int and result[key] == n * 3
        for key in ("encoder_forwards", "head_forwards")), "three original owner/head calls")
    counters(result["encoder_cold_decode"], 129024, 0, 0)
    counters(result["router_encoder"], n * 4096, n * 64, n)
    rows = result["predictions"]
    require(len(rows) == n and len({row["index"] for row in rows}) == n, "native row coverage")
    for original, row in zip(inputs["rows"], rows, strict=True):
        require(type(row["index"]) is int and row["index"] == original["index"]
            and row["actual"] == original["label"], "native input row")
        require(all(type(row[key]) is int and 0 <= row[key] < 10 for key in ("actual", "parent", "child", "predicted")), "class domain")
        require(type(row["child_selected"]) is bool and str(int(row["route_margin_q24"])) == row["route_margin_q24"], "native comparator representation")
    require(rows == project(rows, threshold, mode if mode != "mismatch" else "intact"), "native route relation")
    if expected is not None:
        require(rows == expected, "native prediction differs from fixed independent route")
    return result, dict(result_path=str((output / "RESULT.json").relative_to(root)),
        result_sha256=sha(raw), score=score(rows), native_total_nanos=result["total_before_result_write_nanos"])
