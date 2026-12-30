import collections
import hashlib
import json
from pathlib import Path
import sys

def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return pin(path)

def main(config):
    authority = config["authoritative_observation"]
    assert authority["state"] in ("succeeded", "failed")
    actual = Path(config["actual_directory"])
    target = Path(config["collection_directory"])
    target.mkdir(mode=0o700, exist_ok=False)
    stream_root = target / "retained_h_streams"
    stream_root.mkdir()
    (target / "COLLECT_ORIGINALS_V1.py").write_text(config["collector_source"])
    streams = {}
    for name in ("stdout", "stderr"):
        item = config["streams"][name]
        raw = bytes.fromhex(item["bytes_hex"])
        assert len(raw) == item["bytes"]
        path = stream_root / ("H_" + name + ".log")
        with path.open("xb") as stream:
            stream.write(raw)
        streams[name] = pin(path)
    outer_bytes = sum(item["bytes"] for item in streams.values())
    run_path = actual / "RUN_RECEIPT.json"
    run_raw = run_path.read_bytes()
    assert hashlib.sha256(run_raw).hexdigest() == config["run_sha256"]
    run = json.loads(run_raw)
    assert run["complete_tree_quiescent"] is True
    recorded = {item["relative_path"]: item for item in run["retained_originals"]}
    assert len(recorded) == len(run["retained_originals"])
    paths = sorted(actual.rglob("*"))
    assert not any(path.is_symlink() for path in paths)
    current = [path for path in paths if path.is_file()]
    assert {p.relative_to(actual).as_posix() for p in current} == set(recorded) | {"RUN_RECEIPT.json"}
    public_root = target / "public_review"
    public_root.mkdir()
    observed = []
    for path in current:
        rel = path.relative_to(actual).as_posix()
        item = pin(path)
        if rel == "RUN_RECEIPT.json":
            public = True
            assert item["bytes"] == run["run_receipt_own_bytes"]
        else:
            old = recorded[rel]
            assert item["bytes"] == old["bytes"] and item["sha256"] == old["sha256"]
            public = old["public"] is True
        assert not (rel.startswith("results/private_fixtures/") and public)
        observed.append({**item, "relative_path": rel, "public": public})
        if public:
            dest = public_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(path.read_bytes())
            assert pin(dest)["sha256"] == item["sha256"]
    q_path = actual / "results/QUALIFICATION.json"
    q = json.loads(q_path.read_bytes())
    assert pin(q_path)["sha256"] == run["qualification"]["sha256"]
    before = json.loads((actual / "SOURCE_BEFORE.json").read_bytes())
    after = json.loads((actual / "SOURCE_AFTER.json").read_bytes())
    assert before == after
    resources = json.loads((actual / "RESOURCE_AFTER.json").read_bytes())
    assert resources["self_in_current_cgroup"] is True
    assert resources["memory_max"] == "2147483648"
    assert resources["cpu_max"] == ["100000", "100000"]
    assert resources["rlimit_as"] == [17179869184] * 2
    assert resources["rlimit_fsize"] == [4194304] * 2
    total = sum(item["bytes"] for item in observed)
    assert total == run["retained_directory_including_receipt_bytes"]
    capacity = {
        "retained_original_directory_including_receipt_bytes": total,
        "actual_outer_stdout_bytes": streams["stdout"]["bytes"],
        "actual_outer_stderr_bytes": streams["stderr"]["bytes"],
        "actual_outer_stream_bytes": outer_bytes,
        "retained_plus_actual_outer_stream_bytes": total + outer_bytes,
        "reserved_outer_stream_cap_bytes": 131072,
        "full_original_evidence_cap_bytes": 33554432,
        "maximum_file_bytes": max(item["bytes"] for item in observed),
        "maximum_json_bytes": max(item["bytes"] for item in observed if item["relative_path"].endswith(".json")),
        "passed": outer_bytes <= 131072 and total + outer_bytes <= 33554432
            and all(item["bytes"] <= 4194304 for item in observed)
            and all(item["bytes"] <= 2097152 for item in observed if item["relative_path"].endswith(".json")),
        "public_review_is_separate_readonly_postrun_copy": True,
    }
    assert capacity["passed"]
    original_review = {
        "schema": "hepta.copy-retained-storage-original-readback.v1",
        "passed": True, "run_receipt": pin(run_path),
        "qualification": pin(q_path), "files": observed,
        "public_files": sum(item["public"] for item in observed),
        "private_files": sum(not item["public"] for item in observed),
        "capacity": capacity, "source_before_equals_after": True,
        "source_identity_count": len(before["files"]),
        "outer_streams": streams, "resources": resources,
        "authoritative_observation": authority,
        "new_scientific_executions": 0, "tensor_or_sqlite_deserializations": 0,
    }
    review_pin = save(target / "ARTIFACT_REVIEW_V1.json", original_review)
    summary = {
        "schema": "hepta.copy-retained-storage-actual-summary.v1",
        "authoritative_observation": authority,
        "qualification": pin(q_path), "run_receipt": pin(run_path),
        "artifact_review": review_pin,
        "qualification_metadata": {key: value for key, value in q.items() if key != "records"},
        "record_count": len(q["records"]),
        "record_kind_counts": dict(collections.Counter(str(row.get("kind")) for row in q["records"])),
        "rejections": sum(row.get("kind") == "rejection" for row in q["records"]),
        "original_transport_passed": run["passed"],
        "complete_tree_quiescent": run["complete_tree_quiescent"],
        "capacity": capacity,
        "public_directory": str(public_root),
        "private_originals_directory": str(actual / "results/private_fixtures"),
        "public_files": original_review["public_files"],
        "private_files": original_review["private_files"],
        "driver_seconds": run["driver_run_seconds_including_retention"],
        "supervision_seconds": run["supervision"]["scientific_seconds"],
        "independent_scientific_requalification": False,
        "new_scientific_executions": 0,
    }
    assert run_path.read_bytes() == run_raw
    summary_pin = save(target / "RESULT_SUMMARY_V1.json", summary)
    print(json.dumps({"passed": True, "summary": summary_pin, "artifact_review": review_pin, "capacity": capacity}))

if __name__ == "__main__":
    main(json.load(sys.stdin))
