"""Admit both process parents and the ordinary cold worker; delegate only the ignored fault worker."""
import hashlib
import json
from pathlib import Path
import re
import stat

PACKAGE = "codex-hepta-learning-artifacts"
BINARY = PACKAGE
SCHEMA = "codex.hia.artifact-fixture-selection.v1"
REPORT_SCHEMA = "codex.hia.artifact-child-completion.v1"
PREFIX_ENV = "HEPTA_ARTIFACT_FIXTURE_REPORT_PREFIX"
WORKERS = (
    "owner_host::tests::owner_host_process_fault_worker",
    "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_cold_worker",
)
DELEGATED_WORKERS = (WORKERS[0],)
ORDINARY_WORKERS = (WORKERS[1],)
PARENTS = (
    "owner_host::tests::owner_host_process_kill_reopen_matrix",
    "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_ack_is_rechecked_in_a_fresh_process",
)
STAGES = (
    ("prepared", 0), ("payload-effect", 0), ("payload-durable", 1), ("registry-effect", 1),
    ("registry-durable", 2), ("head-effect", 2), ("witness-durable", 3), ("acknowledged", 4),
)
# Updated only after reviewing and executing the exact parent/recorder sources.
SOURCE_SHA256 = {
    "codex-rs/hepta-learning-artifacts/src/owner_host.rs": "9a1a3db133f94735c4b1435d866fb574c648278b01e27f5675081de1f60a5e8b",
    "codex-rs/hepta-learning-artifacts/src/pft_parameter_shards_publication_tests.rs": "fd05ea0371d7d879a84552689a0e334acd802488a226ac54cb62c0015d0dd622",
    "codex-rs/hepta-learning-artifacts/src/artifact_fixture_evidence.rs": "558d56b7aeceab88c555cd256f9d843030fa0e89dd4b657eefc2ada90be88769",
}
FIXTURE_ENV = (
    PREFIX_ENV, "HEPTA_ARTIFACT_OWNER_WORKER", "HEPTA_ARTIFACT_OWNER_ROOT",
    "HEPTA_ARTIFACT_OWNER_STAGE", "HEPTA_PFT_OWNER_FIXTURE_ROOT", "HEPTA_PFT_OWNER_STATE_PIN",
)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def record(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "fixture input is not a regular file")
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mode", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields), "fixture changed while hashing")
    return {"path": str(path), "bytes": after.st_size, "sha256": sha}

def source_hashes(repo):
    actual = {path: record(repo / path)["sha256"] for path in SOURCE_SHA256}
    require(actual == SOURCE_SHA256, "artifact process fixture sources require renewed review")
    return actual

def report_paths(prefix):
    return {name: Path(str(prefix) + "-" + name + ".json") for name in ("owner-host", "sharded-cold")}

def owner_environment(environment, prefix):
    prefix = Path(prefix)
    require(prefix.is_absolute(), "artifact fixture report prefix must be absolute")
    require(all(not path.exists() for path in report_paths(prefix).values()), "preserve previous artifact fixture reports")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    result = {key: value for key, value in environment.items() if key not in FIXTURE_ENV}
    result[PREFIX_ENV] = str(prefix)
    return result

def inventory_selection(repo, path):
    sources = source_hashes(repo)
    raw = path.read_bytes()
    data = json.loads(raw)
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing actual artifact test inventory")
    selected, excluded = [], []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected artifact test suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict) and cases, "empty artifact test suite")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test", "unexpected artifact inventory entry")
            if binary == BINARY and name in DELEGATED_WORKERS:
                require(case.get("ignored") is True and case.get("filter-match") ==
                        {"status": "mismatch", "reason": "ignored"},
                        "artifact worker must remain an explicitly ignored child fixture")
                excluded.append(key)
            else:
                require(case.get("ignored") is False and case.get("filter-match") ==
                        {"status": "matches"}, "unreviewed ignored or filtered artifact test")
                selected.append(key)
    expected = sorted([[BINARY, name] for name in DELEGATED_WORKERS])
    require(sorted(excluded) == expected, "reviewed artifact worker missing or duplicated")
    require(type(data.get("test-count")) is int and data["test-count"] == len(selected) + len(DELEGATED_WORKERS),
            "artifact compiled count differs")
    require(all([BINARY, parent] in selected for parent in PARENTS), "actual artifact process parent missing")
    require(all([BINARY, worker] in selected for worker in ORDINARY_WORKERS),
            "ordinary artifact cold worker missing")
    return {
        "schema": SCHEMA, "inventory": str(path), "inventory_sha256": hashlib.sha256(raw).hexdigest(),
        "source_hashes": sources, "compiled_test_count": data["test-count"],
        "selected_test_count": len(selected), "selected_test_ids": sorted(selected),
        "excluded_fixture_count": len(DELEGATED_WORKERS), "excluded_fixture_ids": expected,
        "required_parent_ids": [[BINARY, parent] for parent in PARENTS],
        "binary_paths": {binary: suite["binary-path"] for binary, suite in suites.items()},
    }

def admit_inventory(repo, path, prefix):
    selected = inventory_selection(repo, path)
    binaries = {binary: record(location) for binary, location in selected["binary_paths"].items()}
    return {**selected, "binaries": binaries, "report_prefix": str(prefix)}

def replay_inventory(repo, path, receipt, prefix):
    selected = inventory_selection(repo, path)
    prior = {key: value for key, value in receipt.items() if key not in ("binaries", "report_prefix")}
    prior["inventory"] = str(path)
    require(selected == prior, "transported artifact inventory differs from its admitted receipt")
    binaries = receipt["binaries"]
    require(set(binaries) == set(selected["binary_paths"]), "artifact binary receipt inventory differs")
    for name, row in binaries.items():
        require(row["path"] == selected["binary_paths"][name] and type(row["bytes"]) is int
                and row["bytes"] > 0 and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                "invalid admitted artifact binary identity")
    return {**selected, "binaries": binaries, "report_prefix": str(prefix)}

def admit_completions(selection):
    binary_sha = selection["binaries"][BINARY]["sha256"]
    receipts, values = {}, {}
    for name, path in report_paths(selection["report_prefix"]).items():
        receipt = record(path)
        require(0 < receipt["bytes"] <= 1048576, "artifact completion report size invalid")
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == receipt["sha256"], "artifact report changed before parse")
        value = json.loads(raw)
        require(value.get("schema") == REPORT_SCHEMA and value.get("name") == name
                and value.get("binary_sha256") == binary_sha, "completion not bound to the executed binary")
        receipts[name] = receipt
        values[name] = value
    host = values["owner-host"]
    require(set(host) == {"schema", "name", "binary_sha256", "stages"}, "unexpected owner completion fields")
    observations = host["stages"]
    require(isinstance(observations, list) and len(observations) == len(STAGES),
            "incomplete owner SIGKILL/reopen observations")
    for row, (stage, phase) in zip(observations, STAGES):
        require(set(row) == {"stage", "child_pid", "exit_success", "signal", "marker_sha256", "recovered_phase"},
                "unexpected owner observation fields")
        require(row["stage"] == stage and type(row["child_pid"]) is int and row["child_pid"] > 0
                and row["exit_success"] is False and row["signal"] == 9
                and row["marker_sha256"] == hashlib.sha256(stage.encode()).hexdigest()
                and type(row["recovered_phase"]) is int and row["recovered_phase"] == phase,
                "artifact child marker, SIGKILL or recovered phase differs")
    cold = values["sharded-cold"]
    require(set(cold) == {"schema", "name", "binary_sha256", "child_pid", "exit_success",
                         "exit_code", "marker_seen", "stdout_sha256", "stdout_hex"},
            "unexpected cold-process observation fields")
    require(type(cold["child_pid"]) is int and cold["child_pid"] > 0
            and cold["exit_success"] is True and type(cold["exit_code"]) is int
            and cold["exit_code"] == 0 and cold["marker_seen"] is True
            and isinstance(cold["stdout_hex"], str) and re.fullmatch(r"(?:[0-9a-f]{2})+", cold["stdout_hex"]),
            "cold child did not complete successfully")
    stdout = bytes.fromhex(cold["stdout_hex"])
    require(hashlib.sha256(stdout).hexdigest() == cold["stdout_sha256"]
            and b"COLD_OWNER_ACK_RECHECKED" in stdout, "cold child completion output differs")
    return receipts

def admit_result(selection, cases, skipped):
    require(selection.get("schema") == SCHEMA and selection.get("source_hashes") == SOURCE_SHA256,
            "unbound artifact fixture selection")
    expected_workers = sorted([[BINARY, worker] for worker in DELEGATED_WORKERS])
    require(selection.get("excluded_fixture_ids") == expected_workers
            and selection.get("excluded_fixture_count") == len(DELEGATED_WORKERS), "unexpected artifact exclusion")
    selected = selection.get("selected_test_ids", [])
    require(selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + len(DELEGATED_WORKERS),
            "artifact selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len(actual) == len({tuple(key) for key in actual}) and sorted(actual) == selected,
            "artifact JUnit differs from full compiled ordinary selection")
    require(all([BINARY, parent] in actual for parent in PARENTS), "actual artifact parent result missing")
    require(all([BINARY, worker] in actual for worker in ORDINARY_WORKERS),
            "ordinary artifact cold worker result missing")
    require(skipped and all(int(value) == len(DELEGATED_WORKERS) for value in skipped),
            "artifact nextest exclusion count differs from the single reviewed ignored fault worker")
    reports = admit_completions(selection)
    return {
        "compiled_test_count": selection["compiled_test_count"], "executed_test_count": len(actual),
        "ordinary_skipped_tests": 0, "excluded_fixture_count": len(DELEGATED_WORKERS),
        "excluded_fixture_ids": expected_workers, "recovery_parent_ids": [[BINARY, parent] for parent in PARENTS],
        "selection_inventory": selection["inventory"], "selection_sha256": selection["inventory_sha256"],
        "fixture_source_hashes": SOURCE_SHA256, "fixture_reports": reports,
        "actual_child_processes": len(STAGES) + 1, "sigkill_recoveries": len(STAGES),
        "cold_process_completions": 1,
    }
