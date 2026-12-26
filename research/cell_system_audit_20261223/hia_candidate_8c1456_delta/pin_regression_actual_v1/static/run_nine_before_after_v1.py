"""One fixed before/after source-pin regression; no Cargo or tokenizer engine."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import time
import traceback

A = pathlib.Path("/home/alex/work/cell-fcf2-hia-8667-delta-audit-20261224-v1")
ROOT = pathlib.Path("/home/alex/work/cell-fcf2-hia-tokenizer-repair-8c14-20261224-v1")
OUT = A / "regression-once-v1"
PREPARED = A / "repair-preparation-once-v1/PREPARED.json"
PYTHON = pathlib.Path("/usr/bin/python3.14")
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
BASE = "8c1456bad6b6169c68591fece26f2da111d82b06"
PROBE = "test_rust_producer_pin_matches_complete_repository_source"
OLD_PIN = "c9d49344342b614e4d3afa3cd28cffa36dcd3e4c535586f40185c47c2d402a77"
NEW_PIN = "05f3b47a061bf94cb0c60a26a442150a14ac9dab6364292e0c81903dfe8a6677"
FILES = {
 "scripts/generation_tokenizer_artifact.py": (18594, NEW_PIN),
 "scripts/exact_tokenizer_artifact.py": (10276, "ee765db159a6b3f0d1ee8ad3cd291681963911e295fd3e1a77c04315422e11a7"),
 "scripts/exact_tokenizer_pins.json": (4684, "edf1736e10d94e9718f0533aab6082fbedf266fb1684af16bde066342f3a683c"),
 "scripts/test_generation_tokenizer_manifest.py": (8712, "c46171055a3f30d05304a9519d282b8cd090964d2781f682d4a549bf610b4a29"),
 "codex-rs/hepta-context-compiler/src/generation_tokenizer.rs": (24095, "311d32284e1418157cc592267baeeb55f4072353806f0bef1a49254a74d67bfa"),
}
RUST = "codex-rs/hepta-context-compiler/src/generation_tokenizer.rs"
START = time.monotonic_ns()
DEADLINE = START + 60_000_000_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected=None):
    path = pathlib.Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("regular single-link input required")
    data = path.read_bytes()
    if expected is not None and sha(data) != expected:
        raise ValueError("input SHA mismatch: " + str(path))
    return data


def pin(path):
    data = read(path)
    return {"path": str(path), "bytes": len(data), "sha256": sha(data)}


def save(name, value):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def guard():
    result = {}
    for relative, (size, digest) in FILES.items():
        data = read(ROOT / relative, digest)
        if len(data) != size:
            raise ValueError("source length mismatch")
        result[relative] = {"bytes": size, "sha256": digest}
    return result


def time_left():
    remaining = DEADLINE - time.monotonic_ns()
    if remaining <= 0:
        raise TimeoutError("original60s regression deadline expired")
    return min(30.0, remaining / 1_000_000_000)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--go", required=True)
    parser.add_argument("--go-sha256", required=True)
    args = parser.parse_args()
    go_raw = read(args.go, args.go_sha256)
    go = json.loads(go_raw)
    if go.get("status") != "ROOT_AUTHORIZED_FIXED_NINE_BEFORE_AFTER":
        raise ValueError("regression not authorized")
    if go.get("runner_sha256") != sha(read(__file__)) or go.get("base") != BASE or go.get("output") != str(OUT):
        raise ValueError("GO/source/output mismatch")
    read(PYTHON, PYTHON_SHA)
    prepared_raw = read(PREPARED, go["prepared_sha256"])
    prepared = json.loads(prepared_raw)
    if prepared["status"] != "PREPARED_SOURCE_ONLY" or prepared["base"] != BASE or prepared["worktree"] != str(ROOT):
        raise ValueError("not this preparation")
    manifest_pin = prepared["source_manifest"]
    source_manifest_raw = read(manifest_pin["path"], manifest_pin["sha256"])
    if len(source_manifest_raw) != manifest_pin["bytes"]:
        raise ValueError("prepared manifest length mismatch")
    manifest = json.loads(source_manifest_raw)
    if manifest["changes"][RUST]["sha256"] != FILES[RUST][1]:
        raise ValueError("prepared Rust is not the fixed candidate")
    before = guard()
    parent = read(A / "repair-preparation-once-v1/PARENT_SOURCE" / RUST,
                  "c363dff66c99dfc2ecde061a0cafa368b41ba3b5c8fe1005de22d554aff937bc")
    test = read(ROOT / "scripts/test_generation_tokenizer_manifest.py")
    names = sorted(re.findall(rb"^    def (test_[A-Za-z0-9_]+)", test, re.M))
    if len(names) != 9 or PROBE.encode() not in names:
        raise ValueError("fixed nine-test roster mismatch")
    OUT.mkdir()
    save("ROOT_GO_ORIGINAL.json", go_raw)
    save("PREPARED_ORIGINAL.json", prepared_raw)
    save("SOURCE_MANIFEST_ORIGINAL.json", source_manifest_raw)
    save("SOURCE_BEFORE.json", before)
    fixture = OUT / "before-fixture"
    fixture_pins = []
    for relative in FILES:
        data = parent if relative == RUST else read(ROOT / relative, FILES[relative][1])
        fixture_pins.append(save("before-fixture/" + relative, data))
    save("BEFORE_FIXTURE.json", fixture_pins)
    results = []
    for role, source_root in (("before", fixture), ("after", ROOT)):
        command = [str(PYTHON), "-I", "-B", str(source_root / "scripts/test_generation_tokenizer_manifest.py"), "-v"]
        begin = {"role": role, "argv": command, "cwd": str(source_root),
                 "original_deadline_monotonic_ns": DEADLINE, "started_monotonic_ns": time.monotonic_ns()}
        save(role + "/BEGIN.json", begin)
        try:
            process = subprocess.run(command, cwd=source_root,
                                     env=dict(os.environ, PYTHON_COLORS="0", NO_COLOR="1"),
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     timeout=time_left(), check=False)
        except subprocess.TimeoutExpired as error:
            save(role + "/stdout.log", error.stdout or b"")
            save(role + "/stderr.log", error.stderr or b"")
            save(role + "/PROCESS_RESULT.json", {
                "role": role, "argv": command, "timed_out": True,
                "returncode": None, "actual_terminal_unknown": True,
                "started_monotonic_ns": begin["started_monotonic_ns"],
                "observed_monotonic_ns": time.monotonic_ns()})
            raise
        finished = time.monotonic_ns()
        stdout_pin = save(role + "/stdout.log", process.stdout)
        stderr_pin = save(role + "/stderr.log", process.stderr)
        result = {"role": role, "returncode": process.returncode, "argv": command,
                  "started_monotonic_ns": begin["started_monotonic_ns"],
                  "finished_monotonic_ns": finished, "elapsed_ns": finished - begin["started_monotonic_ns"],
                  "stdout": stdout_pin, "stderr": stderr_pin}
        save(role + "/PROCESS_RESULT.json", result)
        text = process.stderr.decode("utf-8")
        matches = re.findall(r"^(test_[A-Za-z0-9_]+) \(.*\) \.\.\. (ok|FAIL|ERROR|skipped.*)$", text, re.M)
        if sorted(n.encode() for n, _ in matches) != names or len(matches) != 9:
            raise ValueError("unittest actual roster/count differs")
        statuses = dict(matches)
        if role == "before":
            if process.returncode != 1 or statuses != {n.decode(): ("FAIL" if n.decode() == PROBE else "ok") for n in names}:
                raise ValueError("baseline did not fail only on the known producer-pin drift")
            if OLD_PIN not in text or NEW_PIN not in text or "FAILED (failures=1)" not in text:
                raise ValueError("baseline failure is not the exact independent SHA comparison")
        elif process.returncode != 0 or any(s != "ok" for s in statuses.values()) or not re.search(r"\nOK\s*$", text):
            raise ValueError("candidate nine tests did not all pass")
        if "Ran 9 tests" not in text:
            raise ValueError("unittest summary missing")
        time_left()
        result["actual_statuses"] = statuses
        results.append(result)
    if guard() != before:
        raise ValueError("candidate source changed")
    for item in fixture_pins:
        if pin(item["path"]) != item:
            raise ValueError("before fixture changed")
    save("SOURCE_AFTER.json", guard())
    time_left()
    result = save("RESULT.json", {
        "schema": "hepta.tokenizer-pin-regression-before-after.v1", "status": "PASS",
        "base": BASE, "prepared_sha256": go["prepared_sha256"],
        "before": "8 PASS and the one original independent pin FAIL; not a baseline suite PASS",
        "after": "9 PASS", "actual_runs": results, "tests_invoked": 18,
        "distinct_test_names": 9, "automatic_retry": False,
        "cargo_builds": 0, "rust_tests": 0, "tokenizer_engine_calls": 0, "model_calls": 0,
        "elapsed_ns_to_result": time.monotonic_ns() - START,
        "final_receipt_tail_additional": True})
    observed = {"status": "PASS", "result": result, "original_deadline_monotonic_ns": DEADLINE,
                "observed_monotonic_ns": time.monotonic_ns()}
    if observed["observed_monotonic_ns"] >= DEADLINE:
        raise TimeoutError("final result retention exceeded original deadline")
    save("OBSERVED.json", observed)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT.is_dir():
            try:
                save("FAILURE.json", {"error_type": type(error).__name__, "error": str(error),
                     "traceback": traceback.format_exc(), "automatic_retry": False})
            except BaseException:
                pass
        raise
