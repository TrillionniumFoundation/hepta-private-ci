"""Project already closed finite CVaR records; no solver, model, or math rerun."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT_MANIFEST = "584de0e5f2499d28d6a4da2a929a31960a1a3fa25c1065cca83c8f57b5e1bdbe"
PUBLICATION = "8c78820c02828f70b521a3482a6066a1fec63e70"
RECEIPT = "ed97ff66dd3c1a5b9a5a7921ff359f8108e1105de3782348249a2a27a0800252"
PLAN = {"allocation": [9, 54], "cvar": [24, 72], "hidden_loss": [3, 9],
        "law_mixture": [3, 9], "lp": [42, 294], "nonlinear": [3, 9],
        "nonmonotone": [1, 2], "planning_fee": [3, 9], "replanning": [3, 27]}


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def closed(root, manifest_name="MANIFEST.json"):
    manifest = load(root / manifest_name)
    files = manifest["files"]
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    assert actual == set(files) | {manifest_name}
    for name, expected in files.items():
        rel = Path(name)
        assert not rel.is_absolute() and ".." not in rel.parts
        p = root / rel
        assert not p.is_symlink() and identity(p) == expected
    return manifest


def private_free(value):
    if isinstance(value, dict):
        for k, v in value.items():
            assert not re.search(r"nonce|endpoint|session_id|kernel_id", k, re.I)
            private_free(v)
    elif isinstance(value, list):
        for item in value:
            private_free(item)
    elif isinstance(value, str):
        assert not re.search(r"/home/|/workspace/|/tmp/", value)


def write_json(path, value):
    private_free(value)
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--readme", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    root = args.raw.resolve()
    output = args.output.resolve()
    assert not output.exists() and root not in output.parents and output not in root.parents
    assert identity(root / "MANIFEST.json")["sha256"] == ROOT_MANIFEST
    before = closed(root)
    for rel in ("execution", "run", "run/science"):
        closed(root / rel)
    receipt = load(root / "execution/ACTUAL_EXECUTION_RECEIPT.json")
    assert identity(root / "execution/ACTUAL_EXECUTION_RECEIPT.json")["sha256"] == RECEIPT
    terminal = load(root / "execution/ACTUAL_TOOL_TERMINAL.json")
    assert terminal == receipt["actual_outer_tool_terminal"] and terminal["exit_code"] == 0
    outer = load(root / "run/OUTER_RESULT.json")
    wait = load(root / "run/DRIVER_WAIT.json")
    result = load(root / "run/science/RESULT.json")
    sources = load(root / "run/science/SOURCE_IDENTITIES.json")
    assert outer["identity_before"] == outer["identity_after"]
    assert sources["before"] == sources["after"]
    assert outer["passed"] is True and outer["actual_child_exit"] == 0
    assert outer["intended_exit_code"] == 0 and not outer["timed_out"]
    assert outer["errors"] == outer["io_errors"] == []
    assert wait["actual_popen_wait_exit_code"] == 0 and not wait["timed_out"]
    cleanup = {"complete": True, "final_waitid": "ECHILD", "live_polls": 0, "observed": []}
    assert outer["cleanup"] == wait["cleanup"] == receipt["cleanup"] == cleanup
    assert outer["publication"] == result["publication"] == receipt["publication"] == PUBLICATION
    assert outer["scientific_output"]["result"] == result == receipt["scientific_result"]
    assert result["passed"] is True and result["actual_cases"] == 91 and result["actual_checks"] == 485
    assert result["groups"] == result["plan"]["groups"] == PLAN
    assert result["plan"]["cases"] == 91 and result["plan"]["checks"] == 485
    assert receipt["source_runtime_before_after_equal"] is True
    assert receipt["both_manifests_match_exact_bytes"] is True
    for stream in ("outer_stdout", "outer_stderr"):
        assert identity(root / ("execution/" + stream + ".log")) == receipt[stream]
    assert receipt["outer_stderr"]["bytes"] == 0
    for name, expected in outer["scientific_output"]["files"].items():
        assert identity(root / "run/science" / name) == expected
    records_bytes = (root / "run/science/records.jsonl").read_bytes()
    checks_bytes = (root / "run/science/checks.jsonl").read_bytes()
    records = [json.loads(line) for line in records_bytes.splitlines()]
    checks = [json.loads(line) for line in checks_bytes.splitlines()]
    assert [r["case"] for r in records] == list(range(1, 92))
    assert [c["check"] for c in checks] == list(range(1, 486))
    by_case = {r["case"]: r["group"] for r in records}
    assert all(c["passed"] is True and c["case"] in by_case for c in checks)
    assert len({(c["case"], c["name"]) for c in checks}) == 485
    cr = Counter(r["group"] for r in records)
    cc = Counter(by_case[c["case"]] for c in checks)
    assert {g: [cr[g], cc[g]] for g in PLAN} == PLAN
    private_free(records)
    private_free(checks)
    events = [json.loads(x) for x in (root / "run/ownership_events.jsonl").read_text().splitlines()]
    names = ["owner_prepared", "leader_created", "leader_observed_unreaped",
             "group_signal_precondition", "group_signal_attempt", "group_signal_result",
             "leader_reaped", "adopted_final", "execution_closed"]
    assert [e["event"] for e in events] == names and outer["events"] == 9
    assert [e["index"] for e in events] == list(range(1, 10))
    assert events[2]["info"]["si_status"] == events[6]["exit_code"] == 0
    assert events[7]["final_waitid"] == "ECHILD" and events[7]["observed"] == []
    output.mkdir()
    for name, data in (("records.jsonl.gz", records_bytes), ("checks.jsonl.gz", checks_bytes)):
        compressed = gzip.compress(data, mtime=0)
        assert gzip.decompress(compressed) == data
        with (output / name).open("xb") as f:
            f.write(compressed)
    for name, data in (("README_ZH.md", args.readme.read_bytes()),
                       ("project_saved.py", Path(__file__).read_bytes())):
        with (output / name).open("xb") as f:
            f.write(data)
    summary = {"schema": "hepta.global-cvar-budget.public-summary.v1", "actual": result,
               "actual_outer_exit": 0, "actual_child_exit": 0, "cleanup": cleanup,
               "groups_from_saved_records_and_checks": PLAN, "saved_records": 91,
               "saved_checks": 485, "ownership_event_order": names,
               "raw_manifest_sha256": ROOT_MANIFEST, "actual_receipt_sha256": RECEIPT,
               "new_scientific_runs": 0, "independent_mathematical_recomputation": False,
               "scope": "Complete saved records and identities projected; negative examples retained."}
    write_json(output / "SUMMARY.json", summary)
    write_json(output / "ACTUAL_EXIT_RECEIPT.json", receipt)
    write_json(output / "SOURCE_IDENTITIES.json", sources)
    write_json(output / "RAW_ROOT_MANIFEST.json", before)
    assert closed(root) == before
    assert identity(root / "MANIFEST.json")["sha256"] == ROOT_MANIFEST
    files = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
    write_json(output / "PUBLIC_MANIFEST.json", {"schema": "hepta.global-cvar-budget.public-manifest.v1",
                                                 "exclude_self": True, "files": files})
    assert closed(output, "PUBLIC_MANIFEST.json")["files"] == files
    report = {"passed": True, "raw_payloads_verified": len(before["files"]),
              "raw_manifest": identity(root / "MANIFEST.json"), "raw_before_after_equal": True,
              "public_manifest": identity(output / "PUBLIC_MANIFEST.json"),
              "files": files, "records": 91, "checks": 485,
              "new_scientific_invocations": 0, "mathematical_recomputation": False,
              "records_gzip_decompresses_to_original_bytes": True,
              "checks_gzip_decompresses_to_original_bytes": True}
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({"passed": True, "public_files": len(files) + 1,
                      "records": 91, "checks": 485, "new_scientific_invocations": 0}))


if __name__ == "__main__":
    main()
