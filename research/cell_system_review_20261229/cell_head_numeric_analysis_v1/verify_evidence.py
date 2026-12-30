"""Inspect frozen Rust execution evidence; do not run Rust or native models."""

import difflib
import hashlib
import itertools
import json
import re
import zipfile
from pathlib import Path


def identity(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def trunc0(value, scale):
    return (abs(value) // scale) * (-1 if value < 0 else 1)


def main():
    root = Path(__file__).resolve().parent
    result = json.loads((root / "full_tests_v1/RESULT.json").read_text())
    assert result["base_commit"] == "76985a647e30fd2144ee9ae471a1fa606c22fe4c"
    assert result["exit_code"] == 0
    for name in ("stdout.txt", "stderr.txt", "TESTED_SOURCE.zip"):
        actual = identity((root / "full_tests_v1" / name).read_bytes())
        assert all(actual[k] == v for k, v in result[name].items())
    log = (root / "full_tests_v1/stderr.txt").read_text()
    summary = [line.strip() for line in log.splitlines() if "Summary [" in line]
    assert len(summary) == 1 and summary[0].endswith("517 tests run: 517 passed, 0 skipped")
    new_tests = re.findall(r"\bPASS\b[^\n]*codex-hepta-neuron cell_head_analysis::tests::(\S+)", log)
    assert len(new_tests) == len(set(new_tests)) == 7
    observations = {}
    for tag, content in re.findall(r"HEPTA_HEAD_NUMERIC_(\w+) (\{[^\n]+\})", log):
        observations.setdefault(tag.lower(), []).append(json.loads(content))
    assert {k: len(v) for k, v in observations.items()} == {
        "materializer": 1, "counterexample": 3, "endpoints": 1, "truncation": 1,
    }
    scale = 1 << 24
    cap = 8 * scale
    weights = [[scale // 4, -scale // 8, -scale // 8, scale // 4,
                scale // 8, scale // 8, scale // 8, 0],
               [scale // 4 + 1, -scale // 8, -scale // 8, scale // 4,
                scale // 8, scale // 8, scale // 8, 0]]
    biases = [[scale // 2, -scale // 2, 0, scale],
              [scale // 2 - 3, -scale // 2, 1, scale]]
    vertices = list(itertools.product((-cap, cap), repeat=2))
    outputs = [[[trunc0(scale * biases[side][row] + sum(
        weights[side][2 * row + col] * features[col] for col in range(2)), scale)
        for row in range(4)] for features in vertices] for side in range(2)]
    minima = [[min(values[row] for values in side) for row in range(4)] for side in outputs]
    maxima = [[max(values[row] for values in side) for row in range(4)] for side in outputs]
    maximum_difference = [max(abs(a[row] - b[row]) for a, b in zip(*outputs)) for row in range(4)]
    endpoint = observations["endpoints"][0]
    assert endpoint["vertices"] == len(vertices) == 4
    assert endpoint["actual_minima_q24"] == minima
    assert endpoint["actual_maxima_q24"] == maxima
    assert endpoint["actual_max_difference_q24"] == maximum_difference == [11, 0, 1, 0]
    for item in observations["counterexample"]:
        assert item["role"] in (0, 1, 2)
        assert item["parameter_delta_raw_q24"] == 1
        assert item["feature_raw_q24"] == item["base_endpoint_raw_q24"] == cap
        assert item["candidate_mathematical_endpoint_raw_q24"] == cap + 8
        assert item["difference_bound_raw_q24"] == 8
        assert item["candidate_evaluate"] == "OutputRangeViolation"
    assert {item["role"] for item in observations["counterexample"]} == {0, 1, 2}
    cases = observations["truncation"][0]["actual_asserted_cases"]
    assert len(cases) == 9
    for feature, base, candidate in cases:
        assert base == trunc0(-scale + feature, scale)
        assert candidate == trunc0(-scale + 2 * feature, scale)
    materializer = observations["materializer"][0]
    assert materializer["base_full_domain"] is True
    assert materializer["candidate_full_domain"] is False
    assert materializer["candidate_actual_input_succeeded"] is True
    assert (materializer["action_algebraic_min_q24"], materializer["action_algebraic_max_q24"],
            materializer["action_difference_bound_q24"]) == (-12 * scale, 12 * scale, 4 * scale)
    with zipfile.ZipFile(root / "full_tests_v1/TESTED_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 8
        tested = {path: archive.read(path) for path in archive.namelist()}
    for item in result["source_records"]:
        actual = identity(tested[item["path"]])
        assert all(actual[k] == item[k] for k in actual)
    with zipfile.ZipFile(root / "FINAL_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 6
        final = {path: archive.read(path) for path in archive.namelist()}
    fmt = json.loads((root / "fmt_v1/RESULT.json").read_text())
    fix = json.loads((root / "fix_v1/RESULT.json").read_text())
    assert fmt["exit_code"] == fmt["diff_check_exit_code"] == fix["exit_code"] == 0
    assert fmt["fix_source_change_paths"] == fmt["unexpected_paths"] == []
    assert (root / "post_test_fix.patch").read_bytes() == b""
    patch = ""
    for item in fmt["final_sources"]:
        path = item["path"]
        actual = identity(final[path])
        assert all(actual[k] == item[k] for k in actual)
        patch += "".join(difflib.unified_diff(tested[path].decode().splitlines(True),
            final[path].decode().splitlines(True), fromfile="pre-format/" + path, tofile="final/" + path))
    assert patch == (root / "post_test_format.patch").read_text()
    for name, record in (("fix_v1", fix), ("fmt_v1", fmt)):
        for filename, expected in record["files"].items():
            actual = identity((root / name / filename).read_bytes())
            assert all(actual[k] == v for k, v in expected.items())
    visibility_checks = []
    for name, constant, original_blob in (
        ("cell_head.rs", "CELL_HEAD_Q24_SCALE", "4cdaf66c4934cdae98b2d05861565726666f7068"),
        ("shared_encoder.rs", "MAX_SHARED_FEATURE_Q24", "de693d7e60bbee25ce132f63c6c93d643e65f5a7"),
    ):
        path = "codex-rs/hepta-neuron/src/" + name
        needle = ("pub(crate) const " + constant).encode()
        assert final[path].count(needle) == 1
        original = final[path].replace(needle, ("const " + constant).encode())
        assert identity(original)["git_blob"] == original_blob
        visibility_checks.append({"path": path, "original_blob": original_blob})
    report = {"schema": "hepta.cell-head-analysis.observations.v1",
              "source_log": "full_tests_v1/stderr.txt", "source_log_identity": identity(log.encode()),
              "rust_observations": observations,
              "independent_fixture_arithmetic": {"vertices": vertices, "outputs": outputs,
                  "maximum_difference_raw_q24": maximum_difference, "truncation_cases_checked": 9},
              "scope": "Finite fixture checks alongside the separate analytic proof, not a model-quality or adoption claim."}
    validation = {"schema": "hepta.cell-head-analysis.evidence-validation.v1",
                  "validator_identity": identity(Path(__file__).read_bytes()),
                  "actual_summary": summary[0], "new_test_pass_names": new_tests,
                  "tested_source_members": 8, "final_source_members": 6,
                  "constant_visibility_only_checks": visibility_checks,
                  "fix_changed_source": False, "format_patch_reconstructed": True,
                  "rust_or_native_reexecuted": False,
                  "tests_rerun_after_fix_or_fmt": False}
    for name, data in (("OBSERVATIONS.json", report), ("EVIDENCE_VALIDATION.json", validation)):
        (root / name).write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps({"verified": True, "summary": summary[0], "new_tests": 7,
                      "log_observations": sum(map(len, observations.values())),
                      "rust_or_native_reexecuted": False}))


if __name__ == "__main__":
    main()
