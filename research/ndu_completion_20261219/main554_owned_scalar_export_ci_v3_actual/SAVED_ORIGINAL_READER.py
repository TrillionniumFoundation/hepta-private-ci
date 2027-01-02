"""Verify complete retained V3 originals without running Rust or candidate code."""
import collections
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-root-v13")
ARCHIVE = ROOT / "Main554_Owned_Scalar_Export_V3_Original_53277051667.zip"
checks = 0


def need(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


need(pin(ARCHIVE.read_bytes()) == {
    "bytes": 9178994,
    "sha256": "5653124c9d86668bc6296cbf3ab2e787fdb7cd061ae8a86b12af93507eb3010e",
}, "whole original archive")
with zipfile.ZipFile(ARCHIVE) as z:
    names = z.namelist()
    need(len(names) == len(set(names)) == 250, "unique complete member set")
    need(all("/" not in name and "\\" not in name and name not in (".", "..")
             for name in names), "flat original members")
    raw = z.read("RESULT.json")
    need(pin(raw) == {"bytes": 411166,
         "sha256": "66f2eb66eb0a2d42f879152423ddaec4e33f15c4ea4902dda8fba0559a65f6c0"},
         "full original result")
    r = json.loads(raw)
    cfg_bytes = z.read("CONTROL_CONFIG.original.json")
    need(pin(cfg_bytes) == {"bytes": 15494,
         "sha256": "18d360ae888ce32e88fa6e07804d0b0b0e65943ec8f02df0ca652733ceb42ab7"},
         "frozen control config")
    cfg = json.loads(cfg_bytes)
    need({x["name"] for x in r["file_prefixes"]} == set(names) - {"RESULT.json"}
         and len(r["file_prefixes"]) == 249, "all originals accounted for")
    for row in r["file_prefixes"]:
        need(pin(z.read(row["name"])) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "member " + row["name"])
        need(row["closed"] and row["fsync_complete"] and not row["errors"],
             "retention " + row["name"])
    need(r["status"] == "FAILED_OR_INCOMPLETE" and not r["retention_failed"]
         and not r["secondary"], "unaltered failed status")
    need(r["primary"]["type"] == "Refusal"
         and r["primary"]["message"]["prefix"] == "command nonzero exit"
         and r["primary"]["message"]["prefix_complete"], "original primary")
    need(r["phases_entered"] == ["TEST"] and r["phases_completed"] == [],
         "no FIX or FMT")
    need(len(r["commands"]) == 49, "original command count")
    for command in r["commands"]:
        expected_code = 100 if command["name"] == "TEST" else 0
        need(command["returncode"] == expected_code
             and command["passed"] == (expected_code == 0), "command status")
        need(command["spawn_attempted"] and command["spawn_returned"]
             and command["stdout_eof"] and command["stderr_eof"]
             and command["group_absent"] and not command["cleanup"], "command lifecycle")
        for stream in ("stdout", "stderr"):
            need(pin(z.read(command[stream + "_prefix"]["name"]))
                 == command[stream + "_observed"], "original complete stream")
    phases = [x for x in r["commands"] if x["admitted_phase"]]
    need(len(phases) == 1 and phases[0]["name"] == "TEST"
         and phases[0]["argv"] == ["just", "test", "--locked", "-p",
             "codex-hepta-agentd", "-p", "codex-hepta-infer-worker-host"],
         "normal complete crate command")
    snaps = r["snapshots"]
    need([x["label"] for x in snaps] == ["BASE", "STAGED", "BEFORE_TEST", "FAILURE_AFTER"],
         "snapshot boundary")
    targets = [x["path"] for x in cfg["changes"]]
    for s in snaps:
        need(s["complete"] and not s["mismatches"] and not s["extra_targets"],
             "complete clean snapshot")
        need(s["head_lines"] == snaps[0]["head_lines"]
             and s["head_lines"][0] == cfg["base_commit"], "unchanged baseline HEAD")
        need(len(s["inputs"]) == len(cfg["build_inputs"]) == 26, "build inputs")
        for got, expected in zip(s["inputs"], cfg["build_inputs"]):
            need(got["path"].endswith("/validation/" + expected["path"])
                 and got["pin"] == {"bytes": expected["bytes"], "sha256": expected["sha256"]},
                 "unchanged build input")
        need(len(s["targets"]) == 10, "all target paths")
        for got, expected in zip(s["targets"], cfg["changes"]):
            need(got["path"].endswith("/validation/" + expected["path"]), "target identity")
            if s["label"] == "BASE" and expected["before_absent"]:
                need(got["absent"] is True, "original absent path")
            else:
                need(got["pin"] == expected["before" if s["label"] == "BASE" else "after"],
                     "original target pin")
        need(sorted(s["changed_paths"]) == ([] if s["label"] == "BASE" else sorted(targets)),
             "exact dirty postimages")
        if s["label"] != "BASE":
            need(s["cached_pin"] == snaps[1]["cached_pin"], "unchanged staged patch")
    need(r["control_source_after_complete"]
         and r["source_after"] == r["source_observations"]
         and len(r["source_after"]) == 17, "all fixed controls unchanged")
    need(r["postprocessing"]["catalog_complete"]
         and not r["postprocessing"]["baseline_batch_attempted"]
         and not r["postprocessing"]["extra_originals"]
         and not r["postprocessing"]["phase_effects"], "postprocessing never entered")
    junit = z.read("NEXTEST_JUNIT.failure-observation.xml")
    need(pin(junit) == r["failure_junit_observation"]["pin"], "original JUnit")
    tree = ET.fromstring(junit)
    cases = list(tree.iter("testcase"))
    failures = [x for x in cases if x.find("failure") is not None]
    need(len(cases) == 1054 and len(failures) == 23
         and not list(tree.iter("error")), "original test counts")
    need(sum(len(x.findall("rerunFailure")) for x in cases) == 23,
         "original nextest retries retained")
    scalar_cases = [x for x in cases if "::scalar_export::" in x.attrib["name"]]
    need(len(scalar_cases) == 4 and all(not list(x) for x in scalar_cases),
         "four new exporter regressions passed")
    plain = re.sub(r"\x1b\[[0-9;]*m", "", z.read("042_TEST.stderr").decode())
    summary = next(x.strip() for x in plain.splitlines() if "1054 tests run:" in x)
    need("1031 passed" in summary and "23 failed, 35 skipped" in summary, "runner summary")
    reasons = collections.Counter(x.find("failure").get("message") for x in failures)
    result = {
        "schema": "hepta.ci-v3.saved-original-review.v1",
        "status": "SAVED_ORIGINAL_VERIFIED", "checks": checks,
        "archive": pin(ARCHIVE.read_bytes()), "original_result": pin(raw),
        "members": 250, "commands": 49, "snapshots": [x["label"] for x in snaps],
        "tested_targets": targets, "controls_unchanged": 17,
        "build_inputs_unchanged_per_snapshot": 26,
        "original_TEST": {"executed": 1054, "passed": 1031, "failed": 23,
                         "runner_skipped": 35, "rerun_failures": 23,
                         "exit_code": 100, "summary": summary,
                         "failure_messages": dict(reasons),
                         "failures": [x.attrib for x in failures],
                         "scalar_export_passes": [x.attrib["name"] for x in scalar_cases]},
        "original_FIX_entered": False, "original_FMT_entered": False,
        "gate_status_unchanged": r["status"], "candidate_replays": 0,
        "new_Rust_or_formatter_calls": 0,
    }
    with (ROOT / "CI_V3_ORIGINAL_RESULT.json").open("xb") as f:
        f.write(raw)
    with (ROOT / "CI_V3_SAVED_ORIGINAL_REVIEW.json").open("xb") as f:
        f.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"status": result["status"], "checks": checks,
                      "summary": summary, "original_result": pin(raw),
                      "new_scalar_export_passes": len(scalar_cases),
                      "original_FIX_entered": False, "original_FMT_entered": False}))
