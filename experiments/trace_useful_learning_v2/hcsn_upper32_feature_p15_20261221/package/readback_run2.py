#!/usr/bin/env python3
"""Stored-file/array integrity only. No model, features, fitting or objective recomputation."""
from pathlib import Path
import hashlib
import json
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
RUN = ROOT/"source"/"execution-v2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    manifest = json.loads((RUN/"ALL_OUTPUT_MANIFEST.json").read_text())
    actual = {p.relative_to(RUN).as_posix() for p in RUN.rglob("*") if p.is_file()}
    assert actual == {e["path"] for e in manifest["files"]} | {"ALL_OUTPUT_MANIFEST.json"}
    assert len(actual) == 44
    for e in manifest["files"]:
        data = (RUN/e["path"]).read_bytes()
        assert len(data) == e["bytes"] and sha(data) == e["sha256"]
    before = json.loads((RUN/"INPUTS_BEFORE.json").read_text())
    assert before == json.loads((RUN/"INPUTS_AFTER.json").read_text())
    for e in before:
        data = Path(e["path"]).read_bytes()
        assert len(data) == e["bytes"] and sha(data) == e["sha256"]
    index = json.loads((RUN/"ARRAY_INDEX.json").read_text())
    count = size = 0
    for path, fields in index.items():
        with np.load(RUN/path, allow_pickle=False) as a:
            assert set(a.files) == set(fields)
            for key, e in fields.items():
                x = a[key]
                assert list(x.shape) == e["shape"] and x.dtype.str == e["dtype"]
                assert x.nbytes == e["raw_bytes"]
                assert sha(x.tobytes(order="C")) == e["raw_c_order_sha256"]
                count += 1
                size += x.nbytes
    assert len(index) == 12 and count == 344 and size == 8237844
    checks = json.loads((RUN/"CHECKS.json").read_text())
    assert len(checks) == 88 and all(e["passed"] for e in checks)
    assert json.loads((RUN/"ERRORS.json").read_text()) == []
    launch = json.loads((RUN/"LAUNCH_RESULT.json").read_text())
    assert launch["complete"] and launch["child_exit_code"] == 0
    assert sum((RUN/x).stat().st_size for x in actual) == launch["output_bytes_including_terminal_files"]
    old = json.loads(json.loads(
        (ROOT/"incident-run1"/"ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json").read_text()
    )["original_terminal_tool_result"]["output"])
    result = {
        "scope": "Post-run byte/shape integrity only; no numerical science repeated.",
        "verified_files": len(actual), "manifest_members": len(manifest["files"]),
        "source_runtime_pins_verified": len(before), "npz_archives": len(index),
        "arrays": count, "array_raw_bytes": size, "checks": len(checks),
        "run1_terminal": old, "run2_terminal": launch,
        "science_executions": 2, "fresh_validation_datasets": 0,
        "run1_arrays_retained": False, "run1_vs_run2_array_equality_claim": False,
        "sum_child_cpu_seconds": sum(r["child_user_cpu_seconds"]+r["child_system_cpu_seconds"]
                                     for r in (old, launch)),
        "sum_launcher_wall_seconds": old["launcher_wall_seconds"]+launch["launcher_wall_seconds"],
        "readback_wall_seconds": time.perf_counter()-wall,
        "readback_cpu_seconds": time.process_time()-cpu,
    }
    with (ROOT/"READBACK_RUN2_RESULT.json").open("x") as h:
        json.dump(result, h, indent=2); h.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
