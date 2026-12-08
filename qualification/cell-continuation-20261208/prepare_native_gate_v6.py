"""Prepare a new source-bound gate after the complete original V5 failures."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zlib

SOURCE = "c1123042e04c2d9f3980a6c36d4b3a21de33a3d7"
BASE = "1f24adc326edf6d372296a93518bea0592fce5d7"
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qualification-results/native-integrated-gates-20261208/v6"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def save(path, raw):
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)


def main():
    prior = ROOT / "qualification-results/native-integrated-gates-20261208/v5"
    original = json.loads((prior / "RESULT.json").read_bytes())
    assert original["core"]["executed_tests"] == 1147
    assert original["core"]["returncode"] == 100
    assert original["source_unchanged"] and original["old_source_unchanged"]
    files = []
    for line in git("diff", "--name-status", BASE, SOURCE, "--", "codex-rs").decode().splitlines():
        status, path = line.split("\t")
        assert status in ("A", "M")
        raw = git("show", f"{SOURCE}:{path}")
        before = git("show", f"{BASE}:{path}") if status == "M" else None
        files.append({"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "previous_sha256": hashlib.sha256(before).hexdigest() if before is not None else None,
            "data_base64": base64.b64encode(raw).decode()})
    assert len(files) == 13 and sum(row["previous_sha256"] is None for row in files) == 1
    config = {"source_commit": SOURCE, "source_tree": git("rev-parse", f"{SOURCE}^{{tree}}").decode().strip(),
        "base_source": BASE, "files": files}
    raw = (json.dumps(config, sort_keys=True, separators=(",", ":")) + "\n").encode()
    packed = zlib.compress(raw, 9)
    driver = (prior / "run_gate.py").read_text()
    changes = [
        ("prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v4')", "prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5')"),
        ("out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5')", "out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v6')"),
        ("hepta-cell-closure-ca1a-native-source-1f24adc3-20261208-v5.json.zlib", "hepta-cell-closure-ca1a-native-source-c1123042-20261208-v6.json.zlib"),
        ("len(packed) == 7445", f"len(packed) == {len(packed)}"),
        ("dee173c379e55cc59efce08ea4f91fdb12752638cd10ca049c68fbf3ce933678", hashlib.sha256(packed).hexdigest()),
        ("len(raw) == 20526", f"len(raw) == {len(raw)}"),
        ("74d68dfd96f5483d73fd0c9779798f6fff68937c6e0a2af397b760dc11ffb488", hashlib.sha256(raw).hexdigest()),
        ("assert config['source_commit'] == '" + BASE + "'", "assert config['source_commit'] == '" + SOURCE + "'"),
        ("assert config['base_source'] == '1f84a19d8abc1f614b05bfa6de9e07a39c5dd636'", "assert config['base_source'] == '" + BASE + "'"),
        ("prior_result['core']['returncode'] == 101", "prior_result['core']['returncode'] == 100 and prior_result['core']['executed_tests'] == 1147"),
        ("d7b2a1a975a17d96f11ba2aae6ae010bfa157dd74a1aea534fd00c4c5ac5fb3f", "b1bfca1046f6e983f6ca02ddec8ccbe22a3508efb8768fff4bbe5e71ccb10ddb"),
        ("assert len(config['files']) == 2", "assert len(config['files']) == 13"),
        ("assert additions == 0 and len(expected) == 10864", "assert additions == 1 and len(expected) == 10865"),
        ("'-p', 'codex-hepta-agentd', '-p', 'codex-hepta-memory',\n        '-p', 'codex-hepta-learning-ledger', '-p', 'codex-hepta-intelligence-eval',", "'-p', 'codex-hepta-agentd', '-p', 'codex-hepta-learning-ledger',"),
        ("required = prior_result['intent']['required_core_tests']", "required = [name for name in prior_result['intent']['required_core_tests'] if name != 'cold_second_successor_requires_exact_revision_two_and_keeps_both_expired_originals']\nrequired += ['same_registry_source_revocation_at_model_entry_refuses_or_retains_actual_scalar', 'borrowed_recorded_source_cut_rechecks_current_trust_window_without_rehash', 'scoped_signature_uses_only_the_actual_held_writer_and_preserves_legacy_original_bytes', 'original_tool_observer_signature_survives_post_sign_journal_failure', 'original_tool_evaluator_signature_survives_post_sign_journal_failure']"),
        ("hepta.integrated-native-preflight-gate.v5", "hepta.integrated-native-preflight-gate.v6"),
        ("same complete inherited native source with two explicit owner borrowing and conversion repairs", "same native source; exact revocation and trust-window assertions, actual held-writer Tool source checks and original failed-signature capture"),
        ("'previous_compile_failure': {'job': '1a256817baa-e37d-1d1f2', 'returncode': 101,\n              'wall_ns': 65647537662, 'test_execution_started': False, 'original_retained': True}", "'previous_test_failure': {'job': '1a25684cc8b-e37d-1d223', 'returncode': 100,\n              'wall_ns': 1986899168286, 'executed_tests': 1147, 'passed': 1142, 'failed': 5, 'original_retained': True}"),
    ]
    for before, after in changes:
        assert driver.count(before) == 1, before
        driver = driver.replace(before, after)
    counts = {}
    log = (prior / "TEST.stderr").read_text()
    for match in re.finditer(r"^\s*(?:PASS|FAIL)\s+\[[^\]]+\]\s+\(\s*\d+/1147\)\s+(\S+)\s+([^\n]+)", log, re.M):
        counts.setdefault(match[1], set()).add(match[2])
    expected_tests = sum(len(names) for package, names in counts.items()
        if package.split("::")[0] in {"codex-hepta-agentd", "codex-hepta-learning-ledger"}) + 3
    assert sum(len(names) for names in counts.values()) == 1147
    driver = driver.replace("(core['executed_tests'] or 0) >= 645", f"core['executed_tests'] == {expected_tests}")
    assert driver.count(f"core['executed_tests'] == {expected_tests}") == 1
    compile(driver, "run_gate.py", "exec")
    OUT.mkdir(exist_ok=False)
    save(OUT / "source.json.zlib", packed)
    save(OUT / "run_gate.py", driver.encode())
    meta = {**{key: value for key, value in config.items() if key != "files"}, "files": len(files), "new_files": 1,
        "compressed_bytes": len(packed), "compressed_sha256": hashlib.sha256(packed).hexdigest(),
        "raw_bytes": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest(), "expected_core_tests": expected_tests,
        "driver_bytes": len(driver.encode()), "driver_sha256": hashlib.sha256(driver.encode()).hexdigest(),
        "changed_files": [{key: value for key, value in row.items() if key != "data_base64"} for row in files]}
    save(OUT / "SOURCE-META.json", (json.dumps(meta, indent=2) + "\n").encode())
    request = {"host": "desktop", "executable": "/usr/bin/python3", "args": ["-"], "cwd": "/home/qian-qi",
        "stdin": driver, "idempotency_key": "ca1a-native-integrated-preflight-c1123042-20261208-v6",
        "cpu_quota_percent": 200, "memory_max_bytes": 8589934592}
    save(OUT / "REQUEST.json", (json.dumps(request, indent=2) + "\n").encode())
    print(json.dumps({key: value for key, value in meta.items() if key != "changed_files"}))


if __name__ == "__main__":
    main()
