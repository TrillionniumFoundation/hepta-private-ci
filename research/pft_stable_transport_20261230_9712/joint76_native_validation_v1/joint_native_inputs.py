"""Fixed joint candidate input/source admission. Stdlib only; no model work."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct

ROWS = (0, 2502, 4797)
V, D = 50304, 128
STAGES = {"kl_teacher": 12, "kl_protect": 32, "kl_new32": 32, "kl_free": 12}
INPUT_NAMES = {"model", "capsule_metadata", "capsule_data", "old_results",
               "old_operator", "parent_new32_npz", "candidate_rows",
               "storage_receipt", "storage_outer"}
LAYOUT = (("row_ids", (3,), "int64"), ("target_hidden", (12, 128), "float32"),
          ("protect_hidden", (32, 128), "float32"), ("parent_rows", (3, 128), "float32"),
          ("v3_rows", (3, 128), "float32"), ("target_native_edited", (12, 3), "float32"),
          ("v3_teacher_edited", (12, 3), "float32"),
          ("protect_native_edited", (32, 3), "float32"))


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(type(key) is str and key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: require(False, "NONFINITE_JSON"))


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def bump(counts, key, amount=1):
    counts[key] = counts.get(key, 0) + amount


def read_bound(path, pin, counts, cap=33554432):
    require(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
            type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap and
            type(pin["sha256"]) is str and len(pin["sha256"]) == 64 and
            all(c in "0123456789abcdef" for c in pin["sha256"]), "INPUT_PIN")
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "CANONICAL_INPUT_PATH")
    bump(counts, "opens_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump(counts, "opens_returned")
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "INPUT_TYPE_SIZE")
        bump(counts, "reads_attempted")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(pin["bytes"] + 1)
            bump(counts, "reads_returned")
            bump(counts, "bytes_returned", len(raw))
        after = os.fstat(fd)
        key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        require(key(before) == key(after), "INPUT_CHANGED_DURING_READ")
        bump(counts, "hashes_attempted")
        observed = identity(raw)
        bump(counts, "hashes_returned")
        require(observed == pin, "INPUT_SHA_OR_SIZE")
        bump(counts, "reads_validated")
        return raw
    finally:
        bump(counts, "closes_attempted")
        os.close(fd)
        bump(counts, "closes_returned")


def write_bound(path, value, counts, cap=1048576):
    raw = encoded(value)
    require(len(raw) <= cap, "JSON_OUTPUT_CAP")
    bump(counts, "writes_attempted")
    with Path(path).open("xb") as stream:
        n = stream.write(raw)
        bump(counts, "bytes_written_returned", n)
        require(n == len(raw), "SHORT_OUTPUT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    bump(counts, "writes_completed")
    return identity(raw)


def read_freeze(source, freeze_sha, counts):
    path = source / "SOURCE_FREEZE_V1.json"
    size = path.stat().st_size
    raw = read_bound(path, {"bytes": size, "sha256": freeze_sha}, counts, 65536)
    freeze = parse(raw)
    require(set(freeze) == {"schema", "files"} and
            freeze["schema"] == "pft.joint76.native-source-freeze.v1", "SOURCE_FREEZE_SCHEMA")
    require(type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 32, "SOURCE_ROSTER_CAP")
    return freeze


def verify_sources(source, freeze, counts):
    expected = set(freeze["files"]) | {"SOURCE_FREEZE_V1.json"}
    dirs = {""}
    for rel in expected:
        p = Path(rel)
        require(type(rel) is str and not p.is_absolute() and ".." not in p.parts and
                str(p) == rel and "\\" not in rel, "SOURCE_RELATIVE")
        dirs.update(str(parent) for parent in p.parents if str(parent) != ".")
    found, pending, seen = set(), [""], 0
    while pending:
        rel = pending.pop()
        bump(counts, "source_scans_attempted")
        with os.scandir(source / rel) as entries:
            for entry in entries:
                seen += 1
                bump(counts, "source_entries_examined")
                require(seen <= 64, "SOURCE_ENTRY_CAP")
                child = str(Path(rel) / entry.name)
                require(not entry.is_symlink(), "SOURCE_SYMLINK")
                if entry.is_dir(follow_symlinks=False):
                    require(child in dirs, "UNKNOWN_SOURCE_DIRECTORY")
                    pending.append(child)
                else:
                    require(entry.is_file(follow_symlinks=False) and child in expected,
                            "UNKNOWN_SOURCE_FILE")
                    found.add(child)
        bump(counts, "source_scans_completed")
    require(found == expected, "COMPLETE_SOURCE_ROSTER")
    observed = {}
    for rel, pin in freeze["files"].items():
        p = Path(rel)
        require(type(rel) is str and not p.is_absolute() and ".." not in p.parts and
                str(p) == rel and "\\" not in rel and rel != "SOURCE_FREEZE_V1.json", "SOURCE_RELATIVE")
        observed[rel] = identity(read_bound(source / rel, pin, counts, 1048576))
    return observed


def load_inputs(source, manifest_path, manifest_sha, freeze, result):
    counts = result["io"]
    protocol = parse(read_bound(source / "PROTOCOL_V1.json",
                               freeze["files"]["PROTOCOL_V1.json"], counts, 65536))
    require(protocol["schema"] == "pft.joint76.native-validation.protocol.v1" and
            protocol["stage_caps"] == STAGES and set(protocol["inputs"]) == INPUT_NAMES and
            protocol["policy"]["maximum_forwards"] == 88 and
            protocol["policy"]["maximum_positions"] == 680, "FIXED_PROTOCOL")
    manifest_raw = read_bound(manifest_path,
                             {"bytes": manifest_path.stat().st_size, "sha256": manifest_sha},
                             counts, 65536)
    manifest = parse(manifest_raw)
    require(set(manifest) == {"schema", "paths"} and
            manifest["schema"] == "pft.joint76.native-input-paths.v1" and
            set(manifest["paths"]) == INPUT_NAMES, "INPUT_PATH_ROSTER")
    paths = {name: Path(value) for name, value in manifest["paths"].items()
             if type(value) is str and 0 < len(value) <= 4096}
    require(set(paths) == INPUT_NAMES and len(set(paths.values())) == len(paths), "INPUT_PATH_TYPES")
    raw, result["input_before"] = {}, {}
    for name in sorted(INPUT_NAMES):
        result["input_admission_current"] = name
        data = read_bound(paths[name], protocol["inputs"][name], counts)
        result["input_before"][name] = identity(data)
        if name != "model":
            raw[name] = data
    result["input_admission_current"] = None
    result["all_input_assets_present_and_hashed_before_numeric_imports"] = True
    return protocol, paths, raw, identity(manifest_raw)


def admit_metadata(protocol, raw, source_pins):
    cap, old, op, receipt, terminal = [parse(raw[name]) for name in
        ("capsule_metadata", "old_results", "old_operator", "storage_receipt", "storage_outer")]
    require(cap["schema"] == "pft.pythia.kl-reuse-capsule.v1" and
            cap["edited_rows"] == list(ROWS) and cap["eos_id"] == 0, "OLD_CAPSULE_POLICY")
    require(cap["data"] == {"path": "CAPSULE_DATA.bin", **protocol["inputs"]["capsule_data"]},
            "OLD_CAPSULE_BINARY_PIN")
    require(old["completed"] is True and old["parent_restored_bitwise"] is True and
            old["checkpoint_file_identity_before"] == protocol["inputs"]["model"] and
            old["checkpoint_file_identity_after"] == protocol["inputs"]["model"], "OLD_NATIVE_PARENT")
    require(op["scientific_completed"] is True and op["source_unchanged"] is True and
            op["science_result_identity"] == protocol["inputs"]["old_results"] and
            op["assets_final"]["model.safetensors"] == protocol["inputs"]["model"], "OLD_OPERATOR_BINDING")
    for rel, pin in source_pins.items():
        if rel.startswith("reuse/"):
            require(old["source_before"][rel[6:]] == pin and op["source_before"][rel[6:]] == pin,
                    "REUSED_SOURCE_ACTUAL_BINDING")
    require(cap["parent_parameter_state"] == old["parent_parameter_state"] and
            len(old["parent_parameter_state"]) == 76, "PARENT_76_FIELDS")
    require(receipt["completed"] is True and receipt["errors"] == [] and
            receipt["source_before"] == receipt["source_after"] and
            receipt["outputs"]["JOINT_ROWS_F32_LE.private.bin"] == protocol["inputs"]["candidate_rows"] and
            receipt["input_identities"]["witness"] == protocol["provenance"]["schur_witness"],
            "STORAGE_CANDIDATE_BINDING")
    require(terminal["completed"] is True and terminal["child_terminal_received"] is True and
            terminal["child_exit_code"] == 0 and terminal["terminal_unknown"] is False and
            terminal["errors"] == [] and terminal["cleanup_errors"] == [] and
            terminal["source_before"] == terminal["source_after"] and
            terminal["child_receipt_identity"] == protocol["inputs"]["storage_receipt"] and
            terminal["child_result_outputs"] == receipt["outputs"], "STORAGE_TERMINAL_BINDING")
    targets, teacher = cap["targets"], cap["target_prefixes"]
    require(len(targets) == 4 and len(teacher) == 12 and len(cap["protected_prefixes"]) == 32, "OLD_COUNTS")
    expected = []
    for r in targets:
        prompt, goal = r["prompt_ids"], r["target_ids"]
        require(r["K"] == 3 and len(goal) == 3 and goal[-1] == 0 and
                0 not in prompt + goal[:-1], "TARGET_EOS")
        for step, token in enumerate(goal):
            expected.append({"id": r["id"] + "_step_" + str(step), "sequence_id": r["id"],
                             "step": step, "input_ids": prompt + goal[:step], "target_id": token})
    keys = ("id", "sequence_id", "step", "input_ids", "target_id")
    require([{k: r[k] for k in keys} for r in teacher] == expected, "TARGET_CHAIN")
    new = old["tokenizer_partial_inputs"]
    parent_records = [r for r in old["forward_records"] if r["stage"] == "parent_new32"]
    require(len(new) == len(parent_records) == 32, "PARENT_NEW32_COUNT")
    allrows = teacher + cap["protected_prefixes"] + new
    require(len({tuple(r["input_ids"]) for r in allrows}) == 76, "UNIQUE_76_PREFIXES")
    for r in allrows:
        ids = r["input_ids"]
        require(type(ids) is list and 1 <= len(ids) <= 64 and
                all(type(x) is int and 0 < x < V for x in ids), "FROZEN_TOKEN_IDS")
    require([sum(len(r["input_ids"]) for r in group) for group in
             (teacher, cap["protected_prefixes"], new)] == [120, 210, 230], "POSITION_BUDGET")
    require([r["id"] for r in new] == ["new" + str(i).zfill(2) for i in range(1, 33)], "NEW32_ORDER")
    for row, rec in zip(new, parent_records):
        require(row["id"] == rec["label"] and row["input_ids"] == rec["input_ids"] and
                rec["returned"] is True and rec["validated"] is True, "NEW32_CALL_LINK")
    require(old["native_stage_artifacts"]["parent_new32"]["sha256"] ==
            protocol["inputs"]["parent_new32_npz"]["sha256"], "PARENT_NPZ_PIN")
    views, offset = {}, 0
    for name, shape, dtype in LAYOUT:
        size = (8 if dtype == "int64" else 4)
        for n in shape:
            size *= n
        view = memoryview(raw["capsule_data"])[offset:offset + size]
        require(cap["arrays"][name] == {"offset": offset, "shape": list(shape),
                "dtype": dtype, **identity(view)}, "OLD_SEGMENT_PIN")
        views[name] = view
        offset += size
    require(offset == len(raw["capsule_data"]) and
            struct.unpack("<qqq", views["row_ids"]) == ROWS, "OLD_SEGMENT_END")
    return cap, old, new, parent_records, views
