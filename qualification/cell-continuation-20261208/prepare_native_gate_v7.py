"""Freeze the concrete V6 short-window repair; preserve every earlier result."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zlib

ROOT = Path(__file__).resolve().parents[2]
BASE = "c1123042e04c2d9f3980a6c36d4b3a21de33a3d7"
SOURCE = "ea53b42d2a323f399a8ac65b45a9e23bf3acd3e1"
PRIOR = ROOT / "qualification-results/native-integrated-gates-20261208/v6"
OUT = ROOT / "qualification-results/native-integrated-gates-20261208/v7"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def save(path, raw):
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)


def main():
    original = json.loads((PRIOR / "WRAPPER_RESULT.json").read_bytes())
    assert original["core"]["executed_tests"] == 670 and original["core"]["returncode"] == 100
    assert original["cli"] is None and original["source_unchanged"] and original["old_source_unchanged"]
    tests = {}
    for match in re.finditer(r"^\s*(?:PASS|FAIL)\s+\[[^\]]+\]\s+\(\s*\d+/670\)\s+(\S+)\s+([^\n]+)", (PRIOR / "TEST.stderr").read_text(), re.M):
        tests.setdefault(match[1], set()).add(match[2])
    assert sum(map(len, tests.values())) == 670
    expected_tests = sum(len(names) for package, names in tests.items() if package.split("::")[0] == "codex-hepta-agentd")
    assert expected_tests == 494
    files = []
    for line in git("diff", "--name-status", BASE, SOURCE, "--", "codex-rs").decode().splitlines():
        status, name = line.split("\t")
        assert status == "M"
        raw, prior = git("show", SOURCE + ":" + name), git("show", BASE + ":" + name)
        files.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "previous_sha256": hashlib.sha256(prior).hexdigest(), "data_base64": base64.b64encode(raw).decode()})
    assert len(files) == 3
    config = {"source_commit": SOURCE, "source_tree": git("rev-parse", SOURCE + "^{tree}").decode().strip(), "base_source": BASE, "files": files}
    raw = (json.dumps(config, sort_keys=True, separators=(",", ":")) + "\n").encode()
    packed = zlib.compress(raw, 9)
    driver = (PRIOR / "run_gate.py").read_text()
    changes = [
        ("prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5')", "prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v6')"),
        ("out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v6')", "out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v7')"),
        ("native-source-c1123042-20261208-v6.json.zlib", "native-source-ea53b42d-20261208-v7.json.zlib"),
        ("len(packed) == 49245", f"len(packed) == {len(packed)}"),
        ("07dba54e881d0fdc8cd3c6d44298e4b42b5055e94f6d3dce86498b0a72cb3529", hashlib.sha256(packed).hexdigest()),
        ("len(raw) == 166659", f"len(raw) == {len(raw)}"),
        ("fa3145e626597889a8aff1e1abef850e91b7f8664cc0e835d3a77e8e0fac95a0", hashlib.sha256(raw).hexdigest()),
        ("assert config['source_commit'] == '" + BASE + "'", "assert config['source_commit'] == '" + SOURCE + "'"),
        ("assert config['base_source'] == '1f24adc326edf6d372296a93518bea0592fce5d7'", "assert config['base_source'] == '" + BASE + "'"),
        ("prior_result['core']['executed_tests'] == 1147", "prior_result['core']['executed_tests'] == 670"),
        ("b1bfca1046f6e983f6ca02ddec8ccbe22a3508efb8768fff4bbe5e71ccb10ddb", "3b99c6e7124931a84ffa955b9ab6d18eb3467321a5d1e64811df4a5858899f6d"),
        ("assert len(expected) == 10864", "assert len(expected) == 10865"),
        ("assert len(config['files']) == 13", "assert len(config['files']) == 3"),
        ("assert additions == 1 and len(expected) == 10865", "assert additions == 0 and len(expected) == 10865"),
        ("'codex-hepta-agentd', '-p', 'codex-hepta-learning-ledger',", "'codex-hepta-agentd',"),
        ("required = [name for name in prior_result['intent']['required_core_tests'] if name != 'cold_second_successor_requires_exact_revision_two_and_keeps_both_expired_originals']\nrequired += ['same_registry_source_revocation_at_model_entry_refuses_or_retains_actual_scalar', 'borrowed_recorded_source_cut_rechecks_current_trust_window_without_rehash', 'scoped_signature_uses_only_the_actual_held_writer_and_preserves_legacy_original_bytes', 'original_tool_observer_signature_survives_post_sign_journal_failure', 'original_tool_evaluator_signature_survives_post_sign_journal_failure']", "required = [name for name in prior_result['intent']['required_core_tests'] if name != 'borrowed_recorded_source_cut_rechecks_current_trust_window_without_rehash']\ntarget_name = 'research_learning_namespace::readout_artifact::tool_final_gate_tests::actual_tool_role_expiry_after_admission_refuses_final_effect_and_retains_original'\ntarget = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '-E', 'test(=' + target_name + ')', '--test-threads', '1', '--retries', '0', '--success-output', 'immediate']"),
        ("hepta.integrated-native-preflight-gate.v6", "hepta.integrated-native-preflight-gate.v7"),
        ("'argv': argv, 'conditional_cli_argv': cli,", "'argv': argv, 'conditional_cli_argv': cli, 'targeted_previous_failure_argv': target,"),
        ("same native source; exact revocation and trust-window assertions, actual held-writer Tool source checks and original failed-signature capture", "actual evidence issuance after durable preparation; remove only redundant immutable source prechecks, retain all final checks and exact original 5000ms role windows"),
        ("'previous_test_failure': {'job': '1a25684cc8b-e37d-1d223', 'returncode': 100,\n              'wall_ns': 1986899168286, 'executed_tests': 1147, 'passed': 1142, 'failed': 5, 'original_retained': True}", "'previous_test_failure': {'job': '1a256ba0724-e37d-1d54a', 'returncode': 100,\n              'wall_ns': 1579306939524, 'executed_tests': 670, 'passed': 669, 'failed': 1, 'original_retained': True}"),
        ("result = subprocess.run(command, cwd=root / 'codex-rs', env=env, stdout=stdout, stderr=stderr)", "result = subprocess.run(command, cwd=root / 'codex-rs', env=env, stdout=stdout, stderr=stderr)\n        stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())"),
        ("([0-9]+) tests run", "([0-9]+) tests? run"),
        ("core = run(argv, 'TEST')\ncore_pass = core['returncode'] == 0 and core['executed_tests'] == 670 and all(core['required_tests'].values())", "target_return = run(target, 'TARGET')\n(out / 'TARGET-RETURN.json').write_text(json.dumps(target_return, sort_keys=True, indent=2) + '\\n')\ntarget_pass = target_return['returncode'] == 0 and target_return['executed_tests'] == 1\ncore = run(argv, 'TEST') if target_pass else None\ncore_pass = core is not None and core['returncode'] == 0 and core['executed_tests'] == 494 and all(core['required_tests'].values())"),
        ("report = {'intent': intent, 'core': core,", "report = {'intent': intent, 'targeted_previous_failure': target_return, 'core': core,"),
    ]
    for before, after in changes:
        assert driver.count(before) == 1, before
        driver = driver.replace(before, after)
    compile(driver, "run_gate.py", "exec")
    OUT.mkdir(exist_ok=False)
    save(OUT / "source.json.zlib", packed)
    save(OUT / "run_gate.py", driver.encode())
    meta = {**{k: v for k, v in config.items() if k != "files"}, "files": len(files), "new_files": 0, "compressed_bytes": len(packed), "compressed_sha256": hashlib.sha256(packed).hexdigest(), "raw_bytes": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest(), "expected_core_tests": expected_tests, "expected_target_tests": 1, "expected_cli_tests": 2, "unchanged_ledger_prior_passes": 176, "driver_bytes": len(driver.encode()), "driver_sha256": hashlib.sha256(driver.encode()).hexdigest(), "changed_files": [{k: v for k, v in row.items() if k != "data_base64"} for row in files]}
    save(OUT / "SOURCE-META.json", (json.dumps(meta, indent=2) + "\n").encode())
    request = {"host": "desktop", "executable": "/usr/bin/python3", "args": ["-"], "cwd": "/home/qian-qi", "stdin": driver, "idempotency_key": "ca1a-native-integrated-preflight-ea53b42d-20261208-v7", "cpu_quota_percent": 200, "memory_max_bytes": 8589934592}
    save(OUT / "REQUEST.json", (json.dumps(request, indent=2) + "\n").encode())
    print(json.dumps({key: value for key, value in meta.items() if key != "changed_files"}))


if __name__ == "__main__":
    main()
