"""Verify retained source, command receipts, and exact integer observations.

This reads the already executed ROG run. It does not compile or execute Rust,
invoke a native kernel, repeat the 245-case enumeration, or authenticate labels.
"""

from pathlib import Path
import difflib
import hashlib
import json
import re
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "review"


def identity(data):
    return {
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest(),
    }


def read_json(path):
    return json.loads(path.read_text())


def main():
    run = REVIEW / "full_tests_v1"
    result = read_json(run / "RESULT.json")
    assert result["base_commit"] == "511b648473c7c4adf1e1a2b227de03ae0963ac9c"
    assert result["exit_code"] == 0
    for name in ["stdout.txt", "stderr.txt", "TESTED_SOURCE.zip"]:
        actual = identity((run / name).read_bytes())
        assert all(actual[k] == v for k, v in result[name].items())
    tested = {}
    with zipfile.ZipFile(run / "TESTED_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 10
        assert set(archive.namelist()) == {x["path"] for x in result["source_records"]}
        for item in result["source_records"]:
            data = archive.read(item["path"])
            assert identity(data) == {k: item[k] for k in ["size", "sha256", "git_blob"]}
            tested[item["path"]] = data
    fix = read_json(REVIEW / "fix_v1/RESULT.json")
    fmt = read_json(REVIEW / "fmt_v1/RESULT.json")
    assert fix["exit_code"] == fmt["exit_code"] == fmt["diff_check_exit_code"] == 0
    assert fmt["fix_source_change_paths"] == fmt["unexpected_paths"] == []
    assert (REVIEW / "post_test_fix.patch").read_bytes() == b""
    for folder, receipt in [("fix_v1", fix), ("fmt_v1", fmt)]:
        for name, expected in receipt["files"].items():
            actual = identity((REVIEW / folder / name).read_bytes())
            assert all(actual[k] == v for k, v in expected.items())
    with zipfile.ZipFile(REVIEW / "FINAL_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 4
        assert set(archive.namelist()) == {x["path"] for x in fmt["final_sources"]}
        for item in fmt["final_sources"]:
            data = (ROOT / "source" / item["path"]).read_bytes()
            assert data == archive.read(item["path"])
            assert identity(data) == {k: item[k] for k in ["size", "sha256", "git_blob"]}
    rebuilt_patch = "".join(
        "".join(difflib.unified_diff(
            tested[item["path"]].decode().splitlines(True),
            (ROOT / "source" / item["path"]).read_text().splitlines(True),
            fromfile="pre-format/" + item["path"], tofile="final/" + item["path"],
        )) for item in fmt["final_sources"]
    )
    assert rebuilt_patch.encode() == (REVIEW / "post_test_format.patch").read_bytes()
    log = (run / "stderr.txt").read_text()
    summary = re.findall(r"Summary \[\s*([0-9.]+)s\] (\d+) tests run: (\d+) passed, (\d+) skipped", log)
    assert len(summary) == 1 and summary[0][1:] == ("524", "524", "0")
    passed = re.findall(r"PASS[^\n]+cell_head_coordinate::tests::([^\n]+)", log)
    assert len(passed) == len(set(passed)) == 7
    observations = [
        {"marker": name, "value": json.loads(raw)}
        for name, raw in re.findall(r"(HEPTA_COORDINATE_[A-Z0-9]+) (\{[^\n]+\})", log)
    ]
    assert len(observations) == 5
    grouped = {}
    for item in observations:
        grouped.setdefault(item["marker"], []).append(item["value"])
    moment = grouped["HEPTA_COORDINATE_MOMENTS"][0]
    scale = 1 << 24
    assert moment["synthetic"] is True and moment["step"] == 1
    assert moment["surrogate_change"] == -5 * scale * scale // 4
    assert moment["a_losses"] == [2, 0] and moment["b_losses"] == [22, 24]
    assert moment["a_rows"] != moment["b_rows"]
    truncation = grouped["HEPTA_COORDINATE_TRUNCATION"][0]
    assert truncation == {"bias_step": 1, "actual_losses": [1, 1], "weight_step": 1,
                          "weight_budget": 8, "candidate_endpoints": [-8 * scale, 8 * scale]}
    assert grouped["HEPTA_COORDINATE_ENUMERATION"] == [
        {"cases": 245, "steps_per_case": 5, "direct_squared_numerator_oracle": True}
    ]
    for item in grouped["HEPTA_COORDINATE_I128"]:
        assert item["rows"] == 65536 and item["surrogate_change"] == -(1 << 120)
        assert (item["a"], item["b"], item["step"]) == (
            (1 << 64, 1 << 92, 1 << 28) if item["bias"] else
            (1 << 70, 1 << 95, 1 << 25)
        )
    report = {
        "scope": "Read retained bytes and observations; no Rust/native/scientific rerun",
        "base_commit": result["base_commit"],
        "tested_members": len(tested), "final_sources": len(fmt["final_sources"]),
        "tests_passed": 524, "tests_skipped": 0, "new_tests": passed,
        "harness_seconds": summary[0][0], "observation_count": len(observations),
        "format_patch_reconstructed_exactly": True, "fix_patch_empty": True,
        "raw_log": identity((run / "stderr.txt").read_bytes()),
        "limitations": ["Synthetic numerical rows; no teacher truth or generalization",
                        "No separate execution after fix/fmt", "No owner or adoption authority"],
    }
    (REVIEW / "OBSERVATIONS.json").write_text(json.dumps(observations, indent=2) + "\n")
    (REVIEW / "EVIDENCE_VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"tests_passed": 524, "new_tests": 7, "source_members": 10,
                      "observations": 5, "format_patch_exact": True}))


if __name__ == "__main__":
    main()
