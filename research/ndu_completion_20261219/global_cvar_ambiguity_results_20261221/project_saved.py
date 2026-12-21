"""Project already closed finite CVaR records; no solver, model, or math rerun."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT_MANIFEST = "8c5ada05377a131b107628e2bfbb73f4477cf1db1773420553e270607cc280a4"
PUBLICATION = "2c596d3ef820001bcab70c68cb7c14d42700c434"
RECEIPT = "9c08cadb4701f6f71165e241e680dff5a832d8f1daa02d3b3bfcf0329e32d093"
PLAN = {"adaptive": [1, 4], "adjoint": [3, 15], "critic_cost": [36, 252],
        "misspecified": [1, 4], "nominal": [3, 24], "omitted_fee": [3, 15],
        "support": [30, 150]}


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
            if k == "endpoints":
                assert isinstance(v, list) and len(v) == 2
                assert all(isinstance(row, list) and len(row) == 2 and
                           all(isinstance(s, str) and re.fullmatch(r"-?\d+/[1-9]\d*", s)
                               for s in row) for row in v)
            else:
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
    for rel in ("run", "run/science"):
        closed(root / rel)
    receipt = load(root / "execution/ACTUAL_EXECUTION_RECEIPT.json")
    assert identity(root / "execution/ACTUAL_EXECUTION_RECEIPT.json")["sha256"] == RECEIPT
    terminal = load(root / "execution/ACTUAL_TOOL_TERMINAL.json")
    assert terminal["exit_code"] == receipt["actual_tool_exit"] == 0
    assert terminal["chunk_id"] == receipt["actual_tool_chunk"]
    assert terminal["wall_time_seconds"] == receipt["actual_tool_wall_seconds"]
    assert receipt["actual_popen_wait_exit"] == 0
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
    assert outer["scientific_output"]["result"] == result
    assert receipt["cases"] == 77 and receipt["checks"] == 464 and receipt["groups"] == PLAN
    assert result["passed"] is True and result["actual_cases"] == 77 and result["actual_checks"] == 464
    assert result["groups"] == result["plan"]["groups"] == PLAN
    assert result["plan"]["cases"] == 77 and result["plan"]["checks"] == 464
    assert receipt["source_runtime_before_after_equal"] is True
    assert receipt["all_nested_manifests_verified"] is True
    assert (root / "execution/outer.stderr").stat().st_size == 0
    assert receipt["errors"] == receipt["io_errors"] == []
    for name, expected in outer["scientific_output"]["files"].items():
        assert identity(root / "run/science" / name) == expected
    records_bytes = (root / "run/science/records.jsonl").read_bytes()
    checks_bytes = (root / "run/science/checks.jsonl").read_bytes()
    records = [json.loads(line) for line in records_bytes.splitlines()]
    checks = [json.loads(line) for line in checks_bytes.splitlines()]
    assert [r["case"] for r in records] == list(range(1, 78))
    assert [c["check"] for c in checks] == list(range(1, 465))
    by_case = {r["case"]: r["group"] for r in records}
    assert all(c["passed"] is True and c["case"] in by_case for c in checks)
    assert len({(c["case"], c["name"]) for c in checks}) == 464
    cr = Counter(r["group"] for r in records)
    cc = Counter(by_case[c["case"]] for c in checks)
    assert {g: [cr[g], cc[g]] for g in PLAN} == PLAN
    critic = [r for r in records if r["group"] == "critic_cost"]
    admissions = {"accepted": sum(r["facts"]["robust_accepted"] is True for r in critic),
                  "conservative_rejected": sum(r["facts"]["robust_accepted"] is False for r in critic)}
    assert admissions == receipt["critic_admission_counts"] == {"accepted": 12, "conservative_rejected": 24}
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
    summary = {"schema": "hepta.global-cvar-ambiguity.public-summary.v1", "actual": result,
               "actual_outer_exit": 0, "actual_child_exit": 0, "cleanup": cleanup,
               "critic_admission_counts": admissions,
               "groups_from_saved_records_and_checks": PLAN, "saved_records": 77,
               "saved_checks": 464, "ownership_event_order": names,
               "raw_manifest_sha256": ROOT_MANIFEST, "actual_receipt_sha256": RECEIPT,
               "new_scientific_runs": 0, "independent_mathematical_recomputation": False,
               "scope": "Complete saved records and identities projected; negative examples retained."}
    write_json(output / "SUMMARY.json", summary)
    public_receipt = dict(receipt)
    public_receipt["publication_receipt"] = {k: v for k, v in receipt["publication_receipt"].items() if k != "path"}
    public_receipt["projection_scope"] = "Original private publication receipt path omitted; other values retained."
    write_json(output / "ACTUAL_EXIT_RECEIPT.json", public_receipt)
    note = load(root / "execution/FREEZE_PREPARATION_NOTE.json")
    assert note["first_metadata_only_attempt"]["exit_code"] == 1
    assert note["diagnostic_read"]["exit_code"] == 0 and note["freeze_key_count"] == 7
    write_json(output / "PREPARATION_HISTORY.json", note)
    write_json(output / "SOURCE_IDENTITIES.json", sources)
    write_json(output / "RAW_ROOT_MANIFEST.json", before)
    assert closed(root) == before
    assert identity(root / "MANIFEST.json")["sha256"] == ROOT_MANIFEST
    files = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
    write_json(output / "PUBLIC_MANIFEST.json", {"schema": "hepta.global-cvar-ambiguity.public-manifest.v1",
                                                 "exclude_self": True, "files": files})
    assert closed(output, "PUBLIC_MANIFEST.json")["files"] == files
    report = {"passed": True, "raw_payloads_verified": len(before["files"]),
              "raw_manifest": identity(root / "MANIFEST.json"), "raw_before_after_equal": True,
              "public_manifest": identity(output / "PUBLIC_MANIFEST.json"),
              "files": files, "records": 77, "checks": 464,
              "new_scientific_invocations": 0, "mathematical_recomputation": False,
              "records_gzip_decompresses_to_original_bytes": True,
              "checks_gzip_decompresses_to_original_bytes": True}
    with args.report.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({"passed": True, "public_files": len(files) + 1,
                      "records": 77, "checks": 464, "new_scientific_invocations": 0}))


if __name__ == "__main__":
    main()
