"""Matched176 admission; old input evidence is preserved, new same-device construction declared."""
import hashlib
import json
import os
from pathlib import Path
import stat

ROWS = (0, 2502, 4797)
V, D = 50304, 128
CANDIDATE_STAGES = {"kl_teacher": 12, "kl_protect": 32, "kl_new32": 32, "kl_free": 12}
STAGES = {**CANDIDATE_STAGES, **{"parent_" + key: value for key, value in CANDIDATE_STAGES.items()}}
INPUT_NAMES = {"model", "gate_body", "patch_bundle", "native88_results", "retention64_results",
               "retention64_inputs", "teacher_gold", "free_gold",
               "parent_a", "parent_b", "candidate_a", "candidate_b"}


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
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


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
            freeze["schema"] == "pft.cell.matched-robust-rankone176.source-freeze.v1", "SOURCE_FREEZE_SCHEMA")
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
                require(seen <= 96, "SOURCE_ENTRY_CAP")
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
    require(protocol["schema"] == "pft.cell.matched-robust-rankone176.protocol.v1" and
            protocol["stage_caps"] == STAGES and set(protocol["inputs"]) == INPUT_NAMES and
            protocol["policy"]["maximum_forwards"] == 176 and
            protocol["policy"]["maximum_positions"] == 2272, "FIXED_PROTOCOL")
    manifest_raw = read_bound(manifest_path,
                             {"bytes": manifest_path.stat().st_size, "sha256": manifest_sha},
                             counts, 65536)
    manifest = parse(manifest_raw)
    require(set(manifest) == {"schema", "paths"} and
            manifest["schema"] == "pft.cell.matched-robust-rankone176.input-paths.v1" and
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



def artifact_pin(value):
    return {key: value[key] for key in ("bytes", "sha256")}


def returned_record(rec, stage, label, ids):
    require(rec["stage"] == stage and rec["label"] == label and
            rec["input_ids"] == ids and rec["input_length"] == len(ids) and
            rec["invocation_attempted"] is True and rec["returned"] is True and
            rec["validated"] is True and rec["finite"] is True, "PRIOR_FORWARD_LINK")


def admit_metadata(protocol, raw, source_pins):
    old = parse(raw["native88_results"])
    prior = parse(raw["retention64_results"])
    inputs = parse(raw["retention64_inputs"])
    require(old["schema"] == "pft.joint76.native-result.v1" and
            old["completed"] is True and old["all_stages_completed"] is True and
            old["scientific_gates_passed"] is True and
            old["parent_restored_bitwise"] is True and old["cleanup_errors"] == [] and
            old["source_before"] == old["source_after"] and
            old["input_before"] == old["input_after"], "NATIVE88_COMPLETED_LINEAGE")
    require(prior["schema"] == "pft.joint76.retention64.result.v1" and
            prior["completed"] is True and prior["all_measurements_completed"] is True and
            prior["parent_restored_bitwise"] is True and prior["cleanup_errors"] == [] and
            prior["source_before"] == prior["source_after"] and
            prior["input_before"] == prior["input_after"], "RETENTION64_COMPLETED_LINEAGE")
    # The original negative retention outcome is admissible evidence, not erased.
    require(old["input_before"]["model"] == prior["input_before"]["model"] ==
            protocol["inputs"]["model"], "SAME_CHECKPOINT")
    require(old["candidate_input_identity"] == prior["candidate_identity"] ==
            prior["input_before"]["candidate_rows"] == protocol["historical_shared_patch"],
            "SAME_HISTORICAL_SHARED_PATCH")
    parent, candidate = old["parent_parameter_state"], old["installed_parameter_state"]
    require(parent == old["restored_parent_state"] == prior["parent_parameter_state"] ==
            prior["restored_parent_parameter_state"] and len(parent) == 76,
            "SAME_PARENT_76_FIELDS")
    require(candidate == prior["installed_candidate_parameter_state"] and
            set(candidate) == set(parent) and len(candidate) == 76, "SAME_CANDIDATE_76_FIELDS")
    require("lm_head.weight" in parent and parent["lm_head.weight"]["shape"] == [V, D] and
            candidate["lm_head.weight"]["shape"] == [V, D] and
            all(candidate[key] == value for key, value in parent.items() if key != "lm_head.weight"),
            "ONLY_OUTPUT_HEAD_DIFFERED")
    require(old["software"] == prior["software"], "SAME_RECORDED_SOFTWARE")
    for rel, pin in source_pins.items():
        if rel.startswith("reuse/science/"):
            original = rel[len("reuse/science/"):]
            if original in ("retention64_inputs.py", "retention64_metrics.py"):
                require(prior["source_before"][original] == pin, "REUSED_RETENTION_SOURCE")
            else:
                require(old["source_before"][rel] == prior["source_before"][rel] == pin,
                        "REUSED_COMMON_SCIENCE_SOURCE")
        elif rel in ("reuse/config.json", "reuse/data/SOFTWARE_LOCK.json",
                     "wire_process_cleanup_v2.py"):
            require(old["source_before"][rel] == prior["source_before"][rel] == pin,
                    "REUSED_CONFIG_SOFTWARE_CLEANUP")
    require(identity(raw["gate_body"]) == protocol["inputs"]["gate_body"] and
            len(raw["gate_body"]) == 6528 and
            identity(raw["patch_bundle"]) == protocol["inputs"]["patch_bundle"] == protocol["patch_bundle"] and
            len(raw["patch_bundle"]) == 18432 and
            protocol["geometry"]["factor_record_bytes"] == 544 and
            protocol["geometry"]["cells"] == 12, "FROZEN_FACTOR_AND_ABSOLUTE_PATCHES")
    require(inputs["schema"] == "pft.joint76.retention64.token-inputs.v1" and
            inputs["S"] == 896 and inputs["complete_positions"] == 1792 and
            inputs["complete_forwards"] == 128 and len(inputs["prefixes"]) == 64 and
            inputs["prefixes"] == prior["tokenizer_partial_inputs"] and
            artifact_pin(prior["new_inputs_before_model"]["identity"]) ==
            protocol["inputs"]["retention64_inputs"], "FROZEN_NEW64_TOKEN_INPUTS")
    teacher = [r for r in old["forward_records"] if r["stage"] == "kl_teacher"]
    free = [r for r in old["forward_records"] if r["stage"] == "kl_free"]
    require(len(teacher) == len(free) == len(old["teacher"]) == 12 and len(old["free"]) == 4 and
            [r["call_id"] for r in teacher] == list(range(1, 13)) and
            [r["call_id"] for r in free] == list(range(77, 89)), "FROZEN_TARGET_COUNTS")
    targets = []
    for sequence, prev in enumerate(old["free"]):
        sid = "target_" + str(sequence + 1).zfill(2)
        goal = prev["target_ids"]
        prompt = free[3 * sequence]["input_ids"]
        require(prev["id"] == sid and len(goal) == 3 and goal[-1] == 0 and
                all(type(t) is int and t in ROWS for t in goal) and
                0 not in prompt + goal[:-1] and prev["generated_ids"] == goal and
                prev["exact_sequence_including_eos"] is True and prev["stopped_on_eos"] is True and
                prev["forward_calls"] == prev["generation_cap"] == 3, "FROZEN_EOS_CHAIN")
        targets.append({"id": sid, "prompt_ids": prompt, "target_ids": goal})
        for step, wanted in enumerate(goal):
            index = 3 * sequence + step
            label, ids = sid + "_step_" + str(step), prompt + goal[:step]
            returned_record(teacher[index], "kl_teacher", label, ids)
            returned_record(free[index], "kl_free", label, ids)
            require(teacher[index]["metrics"]["target"] == free[index]["metrics"]["target"] ==
                    old["teacher"][index]["target"] == wanted and
                    old["teacher"][index]["id"] == label, "FROZEN_TEACHER_TARGET")
    new = inputs["prefixes"]
    all_rows = teacher + new
    for row in all_rows:
        ids = row["input_ids"]
        require(type(ids) is list and 1 <= len(ids) <= 64 and
                all(type(t) is int and 0 < t < V for t in ids), "FROZEN_INPUT_IDS")
    require(len({tuple(row["input_ids"]) for row in all_rows}) == 76 and
            len({row["id"] for row in new}) == 64, "UNIQUE_TARGET_AND_DEVELOPMENT_PREFIXES")
    positions = [sum(len(row["input_ids"]) for row in group)
                 for group in (teacher, new[:32], new[32:], free)]
    require(positions == [120, 438, 458, 120] and sum(positions) == 1136,
            "FIXED_88_1136_POSITIONS")
    captures = {}
    for name, stage, records in (("teacher_gold", "kl_teacher", teacher),
                                  ("free_gold", "kl_free", free)):
        artifact = old["stage_artifacts"][stage]
        require(artifact_pin(artifact) == protocol["inputs"][name], "NATIVE_GOLD_NPZ_PIN")
        captures[name] = {"artifact": artifact, "records": records}
    require(len(prior["captures"]) == 4, "RETENTION_CAPTURE_COUNT")
    expected = (("parent_a", "parent", 0, "parent_new32"),
                ("parent_b", "parent", 32, "parent_new32"),
                ("candidate_a", "candidate", 0, "kl_new32"),
                ("candidate_b", "candidate", 32, "kl_new32"))
    for cap, (name, role, start, stage) in zip(prior["captures"], expected):
        spec = cap["spec"]
        require(spec["name"] == name and spec["role"] == role and spec["start"] == start and
                spec["count"] == 32 and spec["legacy_tag"] == stage and
                cap["cleanup_errors"] == [] and cap["close_returned"] == 1 and
                len(cap["records"]) == 32 and set(cap["artifacts"]) == {stage},
                "RETENTION_CAPTURE_ROLE")
        artifact, records = cap["artifacts"][stage], cap["records"]
        require(artifact_pin(artifact) == protocol["inputs"][name] and
                [r["call_id"] for r in records] == list(range(1, 33)), "RETENTION_CAPTURE_PIN")
        for index, rec in enumerate(records):
            row = new[start + index]
            returned_record(rec, stage, row["id"], row["input_ids"])
        captures[name] = {"artifact": artifact, "records": records}
    return {"old": old, "prior": prior, "new64": new, "teacher": teacher,
            "free": free, "targets": targets, "captures": captures,
            "positions_by_stage": dict(zip(CANDIDATE_STAGES, positions))}
