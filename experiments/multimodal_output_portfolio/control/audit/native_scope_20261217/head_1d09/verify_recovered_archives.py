"""Verify already-produced CI artifacts; never executes build/test workloads."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parent
HEAD = "1d09b070c5e15400890483171d53275154f5d289"
TREE = "5de401e26502ed4026d122df5e875df5e82e7523"
BASE = "215ae819345d0211b512edcbfbe59a03176ee4b8"
DIGEST = "3b486f369cfdcf7fe30634d61eae192a23800cfb94e3287fc9ed946f0e1d0bcb"
COUNTS = [5302, 5086, 5221, 5269]
JOBS = [154188868225, 154188868290, 154188868231, 154188868181]
ZIP_SHA = [
    "8bd21a7eac6f691242799f9a04359b67d018c69796c8ffa955761b76d0746256",
    "160e32562fe37e5077c29d282c0f9dd3edb73d6c148bbae4545572a6990200f4",
    "fe05730fecba79abd6a342d243095e65b8e2e040cfda961f799f826ff3346d7a",
    "193c5eb96f51167058f7dd8e4de555f7c64c45fd1fe13cb0f57d0b68bf25383a",
]
ZIP_SIZE = [351911, 346382, 350355, 351856]
PASS = re.compile(r"^\s*(?:TRY \d+ )?PASS\s+\[[^]]*\]\s+(\S+)\s+(.+)$")
OUTCOME = re.compile(r"^\s*((?:TRY \d+ )?(?:PASS|FAIL)|FLAKY \d+/\d+|RETRY \d+/\d+)\s+\[[^]]*\]\s+(\S+)\s+(.+)$")
rows = []
sets = []
reports = []
packages = None
for index in range(4):
    raw = (ROOT / f"native_1d09_shard_{index}.zip").read_bytes()
    assert len(raw) == ZIP_SIZE[index]
    assert hashlib.sha256(raw).hexdigest() == ZIP_SHA[index]
    with zipfile.ZipFile(ROOT / f"native_1d09_shard_{index}.zip") as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == 5
        report = json.loads(archive.read("impact-test.json"))
        impact = json.loads(archive.read("cargo-impact.json"))
        log = archive.read(report["log_file"])
    assert len(log) == report["log_bytes"]
    assert hashlib.sha256(log).hexdigest() == report["log_sha256"]
    for name in ["before", "after"]:
        assert report[name]["commit"] == HEAD and report[name]["tree"] == TREE
        assert report[name]["dirty"] is False
        assert report[name]["parents"] == [
            "17216fa2293a520ace0ef2f89602e9a4e42bc636", BASE
        ]
    assert report["source_sha"] == report["tested_sha"] == HEAD
    assert report["base_sha"] == BASE
    assert report["run_id"] == "50012982639" and report["run_attempt"] == "1"
    assert report["status"] == "passed"
    assert report["exit_code"] == report["command_exit_code"] == report["returncode"] == 0
    assert report["timed_out"] is False and report["output_limit_exceeded"] is False
    assert report["elapsed_seconds"] < 3600
    assert impact["tested_sha"] == HEAD and impact["base_sha"] == BASE
    assert impact["full_workspace"] is True
    shard = impact["execution_shard"]
    assert shard["index"] == index and shard["count"] == 4
    assert shard["coverage_digest"] == DIGEST
    assert shard["nextest_partition"] == f"hash:{index + 1}/4"
    assert len(impact["packages"]) == len(shard["packages"]) == 196
    assert impact["packages"] == shard["packages"]
    if packages is None:
        packages = impact["packages"]
    assert packages == impact["packages"]
    lines = log.decode("utf-8").splitlines()
    passed = [match.groups() for line in lines if (match := PASS.match(line))]
    identities = set(passed)
    assert len(passed) == len(identities) == COUNTS[index]
    assert report["observed_passed_tests"] == COUNTS[index]
    assert report["observed_failed_tests"] == 0
    outcomes = [match.groups() for line in lines if (match := OUTCOME.match(line))]
    assert all(status != "FAIL" for status, _, _ in outcomes)
    assert not any(identities & previous for previous in sets)
    sets.append(identities)
    rows.extend([index, binary, name] for binary, name in sorted(identities))
    reports.append({
        "shard": index, "job_id": JOBS[index], "artifact_report": report,
        "original_nextest_summary": [line for line in lines if "Summary [" in line],
        "original_nextest_start": [line for line in lines if re.match(r"\s*Starting \d+ tests", line)],
        "retry_and_flaky_outcomes": [list(row) for row in outcomes if row[0] != "PASS"],
    })
assert sum(map(len, sets)) == len(set.union(*sets)) == 20878
identity = {
    "schema": "hepta-native-passed-identities-v1", "columns": ["shard", "binary_id", "test_name"],
    "head": HEAD, "tree": TREE, "run_id": 50012982639, "run_attempt": 1, "rows": rows,
}
identity_bytes = (json.dumps(identity, separators=(",", ":")) + "\n").encode()
compressed = gzip.compress(identity_bytes, compresslevel=9, mtime=0)
(ROOT / "passed_test_identities.json.gz").write_bytes(compressed)
verification = {
    "schema": "hepta-native-original-artifact-verification-v1",
    "head": HEAD, "base": BASE, "tree": TREE, "run_id": 50012982639, "run_attempt": 1,
    "original_zip_count": 4, "all_zip_sha_size_crc_passed": True,
    "all_raw_logs_sha_size_match_original_reports": True,
    "selected_packages": packages, "selected_package_count": 196, "coverage_digest": DIGEST,
    "passed_unique_union": 20878, "per_shard": COUNTS, "pairwise_disjoint": True,
    "identities_gzip": {"bytes": len(compressed), "sha256": hashlib.sha256(compressed).hexdigest()},
    "identities_uncompressed": {"bytes": len(identity_bytes), "sha256": hashlib.sha256(identity_bytes).hexdigest()},
    "shards": reports, "workload_reexecuted": False,
    "limits": [
        "The four native Rust shards passed; independent aggregate/canary/Bazel/SDK gates did not all succeed.",
        "Shard 2 contains one configured retry that passed on attempt 2; the original failed attempt is retained.",
        "Skipped counts include nextest filtering and partition exclusions; no reason is inferred from count differences.",
        "This is artifact recovery and verification, not a new test or scientific experiment."
    ],
}
(ROOT / "native_verification.json").write_text(json.dumps(verification, indent=2) + "\n")
print(json.dumps({"passed_unique_union": 20878, "per_shard": COUNTS, "pairwise_disjoint": True, "head": HEAD, "workload_reexecuted": False}))

