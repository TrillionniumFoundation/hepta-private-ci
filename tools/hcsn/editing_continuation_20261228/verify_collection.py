"""Read saved evidence and source bytes only; never instantiate or run a model."""
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DIRECT = ROOT / "tools/hcsn/direct_stem_20261227"
RESULTS = ROOT / "research/hcsn_continuation_20261228/editing/results"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def source_check(mapping):
    for name, expected in mapping.items():
        if name.startswith("direct/"):
            path = DIRECT / name.removeprefix("direct/")
        elif name == "session_state_v1.py":
            path = DIRECT / name
        else:
            path = HERE / name
        check(digest(path.read_bytes()) == expected, "source changed: " + name)
    return len(mapping)


def arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def same(left, right, label):
    check(left.shape == right.shape and left.dtype == right.dtype
          and left.tobytes() == right.tobytes(), "raw array mismatch: " + label)


def saved_run(relative, expected_checks):
    base = RESULTS / relative
    execution = json.loads((base / "EXECUTION.json").read_bytes())
    check(execution["status"] == "passed" and execution["source_unchanged"], relative)
    execution_sources = source_check(execution["source"])
    reports = [json.loads((base / stage / "REPORT.json").read_bytes())
               for stage in ("baseline", "adopt", "resume")]
    check(all(report["status"] == "passed" for report in reports), relative)
    checks = [item for report in reports for item in report["checks"]]
    check(len(checks) == expected_checks and all(item["passed"] for item in checks), relative)
    check(len({report["pid"] for report in reports}) == 3, "fresh workers: " + relative)
    source_counts = [source_check(report["source"]) for report in reports]
    check(all(stage["returncode"] == 0 for stage in execution["stages"]), relative)
    old, adopted, resumed = [arrays(base / stage / filename) for stage, filename in (
        ("baseline", "BASELINE.npz"), ("adopt", "SUFFIX.npz"), ("resume", "SUFFIX.npz"))]
    check(adopted.keys() == resumed.keys(), "suffix keys")
    for key in adopted:
        same(adopted[key], resumed[key], "cold suffix " + key)
        if key != "head.ACT":
            reference = old[key] if key in ("b", "ready") else old[key][:, 3:]
            same(adopted[key], reference, "same-body " + key)
    same(adopted["head.ACT"][..., 1:], old["head.ACT"][:, 3:, 1:], "other ACT coordinates")
    actual_delta = float(adopted["head.ACT"][0, 0, 0] - old["head.ACT"][0, 3, 0])
    check(abs(actual_delta - 0.03125) <= 0.0002, "actual requested delta")
    check(reports[0]["binding"]["generation"] == 7 and
          reports[1]["binding"]["generation"] == 8 and
          reports[1]["cursor_at_adoption"] == 3, "generation/cursor")
    work = Counter()
    for report in reports:
        work.update(report["work"])
    return {"path": relative, "checks": len(checks), "execution_sources": execution_sources,
            "stage_source_counts": source_counts, "raw_suffix_arrays_equal": len(adopted),
            "actual_delta_from_saved_float32": actual_delta, "work": dict(sorted(work.items())),
            "suite_wall_seconds": execution["wall_seconds"],
            "maximum_worker_peak_rss_kib": max(report["peak_rss_kib"] for report in reports),
            "report_sha256": {stage: digest((base / stage / "REPORT.json").read_bytes())
                              for stage in ("baseline", "adopt", "resume")}}


def verify():
    base = RESULTS / "pocket4_v1"
    index = json.loads((base / "EVIDENCE_INDEX.json").read_bytes())
    archive = base / "evidence_0p1b.zip"
    raw = archive.read_bytes()
    check(len(raw) == index["bytes"] and digest(raw) == index["sha256"], "archive identity")
    expected = {item["path"]: item for item in index["files"]}
    check(len(expected) == len(index["files"]) == 61, "archive member count")
    with zipfile.ZipFile(archive) as stored:
        names = stored.namelist()
        check(len(names) == len(set(names)) and set(names) == set(expected), "member names")
        for name in names:
            logical = PurePosixPath(name)
            check(not logical.is_absolute() and ".." not in logical.parts, "unsafe member")
            data = stored.read(name)
            check(len(data) == expected[name]["bytes"] and
                  digest(data) == expected[name]["sha256"], "member identity: " + name)
            check((base / name).read_bytes() == data, "extracted identity: " + name)
    staging = json.loads((base / "STAGING.json").read_bytes())
    for item in staging["files"]:
        data = (ROOT / item["path"]).read_bytes()
        check(len(data) == item["bytes"] and digest(data) == item["sha256"], item["path"])
    collection = json.loads((base / "COLLECTION_LOG.json").read_bytes())
    position = 0
    for chunk in sorted(collection["chunks"], key=lambda item: item["offset"]):
        check(chunk["offset"] == position, "chunk gap")
        position = chunk["next_offset"]
        check(digest(raw[chunk["offset"]:position]) == chunk["chunk_sha256"], "chunk identity")
    check(position == len(raw), "chunk coverage")
    logs = json.loads((base / "QUALIFICATION_LOGS.json").read_bytes())
    for name in ("stdout", "stderr"):
        item = logs[name]
        check(item["eof"] and item["offset"] == 0, "incomplete outer log")
        data = bytes.fromhex(item["bytes_hex"])
        check(len(data) == item["size"] == item["next_offset"], "outer log size")
        check((base / ("qualification." + name)).read_bytes() == data, "outer log bytes")
    receipt = (base / "PROCESS_FINISH.json").read_bytes()
    check(digest(receipt) == "341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99",
          "process finish identity")
    status = json.loads(receipt)
    check(status["state"] == "succeeded" and status["exit_code"] == 0 and
          status["output_complete"] and status["output_durable"], "native completion")
    runs = [saved_run("local_v1", 54), saved_run("local_v2", 56),
            saved_run("pocket4_v1/results_0p1b", 54)]
    return {"schema": "hepta.hcsn.edited-session.collection-verification.v1", "passed": True,
            "scope": "Saved bytes, source identities and array comparisons; no model rerun.",
            "archive_bytes": len(raw), "archive_sha256": digest(raw),
            "archive_members_verified": len(expected), "chunk_hashes_verified": len(collection["chunks"]),
            "staging_sources_match_current": len(staging["files"]),
            "original_hardlinked_members": sum(item["original_nlink"] > 1 for item in index["files"]),
            "hardlink_note": "ZIP/extraction preserves bytes and recorded nlink, not inode topology.",
            "native_job_id": status["job_id"], "runs": runs,
            "verifier_sha256": digest(Path(__file__).read_bytes())}


if __name__ == "__main__":
    result = verify()
    destination = RESULTS / "COLLECTION_VERIFICATION.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "archive_members": result["archive_members_verified"],
                      "runs": [item["checks"] for item in result["runs"]]}))
