"""Create four source-only metadata records; never import any scientific package."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

META = ("SOURCE_FREEZE_V1.json", "SOURCE_LOCATIONS_V1.json",
        "SOURCE_CANDIDATE_V1.json", "AUTHOR_STATIC_REVIEW_V1.json")
SCHEMA = "hepta.uniformization-qualification.source-freeze.v1"
SCIENCE = "science_repo/uniformization_qualification_v1/"
GROUPS = {
    "qualification_io": ["q_contract.py", "q_io.py"],
    "qualification_admission": ["q_admission.py", "q_entry.py", "__init__.py"],
    "qualification_calls": ["q_inputs.py", "q_candidate.py", "q_reference.py"],
    "qualification_checks": ["q_checks.py", "q_anchors.py", "q_run.py"],
}


def require(condition, code):
    if condition is not True:
        raise ValueError(code)


def identity(path):
    require(stat.S_ISREG(path.lstat().st_mode), "REGULAR_SOURCE")
    data = path.read_bytes()
    require(len(data) <= 2 * 1024 * 1024, "SOURCE_FILE_BOUND")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha1": hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
            "lines": len(data.splitlines())}


def dump_new(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    require(len(data) <= 2 * 1024 * 1024, "METADATA_SIZE")
    with path.open("xb") as stream:
        require(stream.write(data) == len(data), "METADATA_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == data, "METADATA_READBACK")
    return identity(path)


def assigned_literals(tree, wanted):
    result = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in wanted):
            result[node.targets[0].id] = ast.literal_eval(node.value)
    require(set(result) == set(wanted), "LITERAL_SET")
    return result


def main():
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    args = parser.parse_args()
    root = Path(args.source_root)
    require(root.is_absolute() and root.resolve() == root, "CANONICAL_ROOT")
    require(all(not (root / n).exists() for n in META), "FRESH_METADATA_REQUIRED")
    cpus = sorted(os.sched_getaffinity(0))
    require(bool(cpus), "CPU_AFFINITY")
    os.sched_setaffinity(0, {cpus[0]})
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024,) * 2)
    signal.alarm(30)
    all_paths = sorted(root.rglob("*"))
    require(all(not p.is_symlink() for p in all_paths), "SOURCE_SYMLINK")
    paths = [p for p in all_paths if not p.is_dir()]
    require(len(paths) <= 128, "SOURCE_SET_BOUND")
    rows = [{"relative_path": p.relative_to(root).as_posix(), **identity(p)} for p in paths]
    require(sum(r["bytes"] for r in rows) <= 8 * 1024 * 1024, "SOURCE_TOTAL_BOUND")
    before = {r["relative_path"]: r for r in rows}
    binding = json.loads((root / "ORIGINAL_SOURCE_BINDINGS_V1.json").read_bytes())
    original_rows = []
    for row in binding["files"]:
        actual = before[row["relative_path"]]
        require(actual["bytes"] == row["bytes"] and actual["sha256"] == row["sha256"],
                "ORIGINAL_MIRROR_IDENTITY")
        origin = identity(Path(row["origin"]))
        require(origin["bytes"] == row["bytes"] and origin["sha256"] == row["sha256"],
                "ORIGINAL_ORIGIN_IDENTITY")
        original_rows.append({**row, "origin_and_mirror_exact": True})
    require(len(original_rows) == 29, "ORIGINAL_COUNT")
    parent_counts = []
    for prefix, expected, count in (
        ("candidate", "43aef9b4d281b39c158db60cc4c005d8cc269b99dd0eab5d2b7468022603bc45", 6),
        ("reference", "0dd8ba8472cb1d0478adb96db5cdc95a3f36a640e55fece4cb065b4fc165c6ae", 15),
    ):
        freeze_path = root / prefix / "SOURCE_FREEZE_V1.json"
        require(identity(freeze_path)["sha256"] == expected, "PARENT_FREEZE_PIN")
        parent = json.loads(freeze_path.read_bytes())
        require(len(parent["files"]) == count, "PARENT_PAYLOAD_COUNT")
        for row in parent["files"]:
            item = before[prefix + "/" + row["path"]]
            require(item["bytes"] == row["bytes"] and item["sha256"] == row["sha256"],
                    "PARENT_PAYLOAD_IDENTITY")
        parent_counts.append({"prefix": prefix, "sha256": expected, "payload_count": count})
    trees = {}
    for row in rows:
        name = row["relative_path"]
        if name.endswith((".py", ".py.source")):
            trees[name] = ast.parse((root / name).read_bytes(), filename=name)
    values = assigned_literals(trees[SCIENCE + "q_contract.py"],
        {"POSITIVE_IDS", "REJECTION_CODES", "CONTROL_NAMES", "REFERENCE_WORK", "REFERENCE_KINDS",
         "REFERENCE_KIND_NAMES"})
    fixture_tree = trees["reference/science_repo/uniformization_block_reference_v1/fixtures.py"]
    positives = [n.args[0].value for n in ast.walk(fixture_tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == "PositiveFixture"]
    rejections = [(n.args[0].value, n.args[2].value) for n in ast.walk(fixture_tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "r"]
    require(tuple(positives) == values["POSITIVE_IDS"], "POSITIVE_LITERAL_MAPPING")
    require(tuple(rejections) == values["REJECTION_CODES"], "REJECTION_LITERAL_MAPPING")
    normal = sorted(values["CONTROL_NAMES"]
        + tuple("candidate/" + n + ".json" for n in positives + [x[0] for x in rejections])
        + tuple("reference/" + n + ".json" for n in positives)
        + tuple("comparison/" + n + ".json" for n in positives))
    budget = json.loads((root / "CALL_AND_ARTIFACT_BUDGET_V1.json").read_bytes())
    require(len(normal) == len(set(normal)) == 66 and normal == budget["normal_names"],
            "NORMAL_OUTPUT_NAMES")
    require(sum(values["REFERENCE_WORK"]) == budget["reference_operations_total"] == 171212,
            "REFERENCE_FIXED_WORK")
    group_rows = []
    for name, modules in GROUPS.items():
        names = [SCIENCE + m for m in modules]
        count = sum(before[n]["lines"] for n in names)
        require(count < 500, "HANDWRITTEN_GROUP_BOUND")
        group_rows.append({"name": name, "paths": names, "handwritten_lines": count})
    extra_names = ["RUN_QUALIFICATION.py", "FREEZE_SOURCE_ONLY.py",
                   "QUALIFICATION_PROTOCOL_V1_ZH.md", "OUTPUT_CAPACITY_V1_ZH.md"]
    extra_lines = sum(before[n]["lines"] for n in extra_names)
    require(extra_lines < 500, "FREEZER_GROUP_BOUND")
    group_rows.append({"name": "qualification_entry_and_freezer", "paths": extra_names,
                       "handwritten_lines": extra_lines})
    freeze = {"schema": SCHEMA, "status": "SOURCE_ONLY_REQUIRES_INDEPENDENT_REVIEW_AND_FINAL_RUN",
              "payload": rows, "payload_files": len(rows),
              "payload_bytes": sum(r["bytes"] for r in rows), "original_files": 29,
              "parent_freezes": parent_counts, "new_handwritten_groups": group_rows,
              "metadata_excluded_from_payload": list(META), "scientific_executions": 0,
              "candidate_calls": 0, "reference_calls": 0}
    freeze_pin = dump_new(root / META[0], freeze)
    locations = {"schema": "hepta.uniformization-qualification.source-locations.v1",
                 "source_root": str(root), "source_freeze": freeze_pin,
                 "files": [{**r, "source_path": str(root / r["relative_path"])} for r in rows]}
    dump_new(root / META[1], locations)
    candidate = {"schema": "hepta.uniformization-qualification.candidate.v1",
        "status": "SOURCE_ONLY_NOT_EXECUTED", "source_root": str(root), "source_freeze": freeze_pin,
        "argv_template": ["EXACT_PYTHON_3_12", "-B", "-I", str(root / "RUN_QUALIFICATION.py"),
            "--source-root", str(root), "--source-freeze", str(root / META[0]),
            "--source-freeze-sha256", freeze_pin["sha256"], "--output", "NEW_ISOLATED_OUTPUT"],
        "scientific_calls": {"candidate": 32, "reference_after_seal": 9,
            "reference_on_rejections": 0, "native": 0, "model": 0, "fd": 0, "ad": 0, "nonlinear_root": 0},
        "phase_seconds": 240, "tree_seconds_proposed": 270, "outer_seconds_proposed": 300,
        "address_space_bytes": 536870912, "file_limit_bytes": 2097152,
        "science_total_bytes": 33554432, "science_maximum_files": 128,
        "normal_names": normal, "failure_extra_names": ["FAILURE.json"],
        "normal_files": 66, "failure_maximum_declared_files": 67,
        "worker_and_archive_capacity_requires_final_transport": True,
        "prohibited": ["scientific_retry", "fixture_change", "reference_degree_change", "tolerance_change"],
        "current_scientific_executions": 0, "actual_authorized_by_this_document": False}
    dump_new(root / META[2], candidate)
    for row in rows:
        require(identity(root / row["relative_path"]) == {k: row[k] for k in
                ("bytes", "sha256", "git_blob_sha1", "lines")}, "SOURCE_CHANGED_DURING_FREEZE")
    for row in original_rows:
        origin = identity(Path(row["origin"]))
        require(origin["bytes"] == row["bytes"] and origin["sha256"] == row["sha256"],
                "ORIGIN_CHANGED_DURING_FREEZE")
    author = {"schema": "hepta.uniformization-qualification.author-static-review.v1",
              "status": "AUTHOR_STATIC_SOURCE_ONLY", "source_freeze": freeze_pin,
              "ast_files": sorted(trees), "ast_count": len(trees),
              "literal_positive_ids": positives, "literal_rejection_codes": rejections,
              "normal_names_count": 66, "original_identity_rows": original_rows,
              "all_payload_before_after_exact": True, "all_29_origins_before_after_exact": True,
              "candidate_and_reference_imports": 0, "candidate_calls": 0, "reference_calls": 0,
              "fixture_factory_calls": 0, "scientific_executions": 0,
              "metadata_python": sys.version, "metadata_elapsed_ns_before_receipt": time.monotonic_ns() - started,
              "independent_review_completed": False, "final_transport_authorized": False}
    dump_new(root / META[3], author)
    require(time.monotonic_ns() - started < 30_000_000_000, "METADATA_DEADLINE")
    signal.alarm(0)
    print(json.dumps({"metadata_created": list(META), "payload_files": len(rows),
                      "payload_bytes": freeze["payload_bytes"], "source_freeze": freeze_pin,
                      "ast_count": len(trees), "scientific_executions": 0}), flush=True)


if __name__ == "__main__":
    main()
