"""Independent process-level regression for the collector's outer flock only.

No quotes, weights, decoder, native search or HTTP are needed. Two independent
Python interpreters call the real collect.run; only its work body is replaced
by a sentinel so lock ownership and release are isolated from earlier tests.
"""

import argparse
import hashlib
import json
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
OCTOBER = HERE.parent / "october"
EXPECTED_COLLECTOR = "075498d194ccb1c6f4a9663e8e52bf85e8be1c7313ac6f3bbc73553b9cac43a5"
EXPECTED_GATE = "f052c29e8f29e572436664d0b1d593b20c5f7873b7d93dcb1be17edcc18388b6"


def sha(body):
    return hashlib.sha256(body).hexdigest()


def snapshot(root):
    return {str(path.relative_to(root)): sha(path.read_bytes())
            for path in root.rglob("*") if path.is_file()}


def worker(role, root, mode):
    sys.path.insert(0, str(OCTOBER))
    import collect
    import os
    if role == "owner":
        def own_work(*args):
            print(json.dumps({"owner_entered": True, "pid": os.getpid()}), flush=True)
            if sys.stdin.readline().strip() != "release":
                raise AssertionError("owner requires explicit release")
            if mode == "exception":
                raise RuntimeError("injected owner exception")
            if mode == "abrupt":
                os._exit(23)
            return {"owner_returned": True}
        collect._run_with_evidence = own_work
        try:
            result = collect.run(root, 1, None)
        except RuntimeError as error:
            print(json.dumps({"error": str(error)}), flush=True)
            return 17
        print(json.dumps(result), flush=True)
        return 0

    calls = {name: 0 for name in ("evidence", "body", "decoder", "fetch", "freeze", "attempt", "failure", "http")}
    original_evidence, original_body = collect._run_with_evidence, collect._run

    def evidence(*args):
        calls["evidence"] += 1
        return original_evidence(*args)

    def body(*args):
        calls["body"] += 1
        if role == "current":
            return original_body(*args)
        return {"entered_after_acquiring_lock": True}

    def forbidden(name):
        def counted(*args, **kwargs):
            calls[name] += 1
            raise AssertionError("unexpected " + name)
        return counted

    collect._run_with_evidence, collect._run = evidence, body
    collect.load_decoder = forbidden("decoder")
    collect.fetch_one = forbidden("fetch")
    collect.verify_freeze = forbidden("freeze")
    collect.stage_gate.begin_attempt = forbidden("attempt")
    collect.save_incomplete = forbidden("failure")
    collect.urllib.request.urlopen = forbidden("http")
    started = time.monotonic()
    try:
        result = collect.run(root, 0 if role == "current" else 1, None)
        output = {"returned": result}
    except Exception as error:
        output = {"error_type": type(error).__name__, "error": str(error)}
    output.update(calls=calls, call_seconds=time.monotonic() - started)
    print(json.dumps(output), flush=True)
    return 0


def invoke(role, root, mode="normal"):
    args = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", role,
            "--root", str(root), "--mode", mode]
    result = subprocess.run(args, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


def check_release(root, mode):
    root.mkdir()
    (root / "stage1.attempt.json").write_text('{"synthetic_prior_attempt": true}\n')
    (root / "stage1.incomplete.synthetic.json").write_text('{"synthetic_prior_failure": true}\n')
    args = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", "owner",
            "--root", str(root), "--mode", mode]
    owner = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
    try:
        ready, _, _ = select.select([owner.stdout], [], [], 15)
        assert ready, "owner did not acquire lock"
        entered = json.loads(owner.stdout.readline())
        assert entered["owner_entered"] is True
        before = snapshot(root)
        inode = (root / ".collector.lock").stat().st_ino
        blocked = invoke("contender", root)
        assert blocked["error_type"] == "RuntimeError"
        assert "another collector owns this study" in blocked["error"]
        assert all(value == 0 for value in blocked["calls"].values()), blocked
        assert blocked["call_seconds"] < 1.0, "outer lock must reject without waiting for owner"
        assert owner.poll() is None, "owner exited before contention was checked"
        assert snapshot(root) == before, "blocked contender mutated study evidence"
        assert (root / ".collector.lock").stat().st_ino == inode
        tail, errors = owner.communicate(input="release\n", timeout=15)
        assert owner.returncode == {"normal": 0, "exception": 17, "abrupt": 23}[mode], (tail, errors)
        resumed = invoke("contender", root)
        assert resumed["returned"]["entered_after_acquiring_lock"] is True
        assert resumed["calls"]["evidence"] == resumed["calls"]["body"] == 1
        assert all(resumed["calls"][key] == 0 for key in resumed["calls"] if key not in ("evidence", "body"))
        assert snapshot(root) == before, "sentinel body or release mutated evidence"
        assert (root / ".collector.lock").stat().st_ino == inode, "persistent lock inode was replaced"
        return {"owner_exit": mode, "owner_returncode": owner.returncode,
                "blocked": blocked, "released_then_entered": resumed,
                "study_files_unchanged": True, "lock_inode_preserved": True}
    finally:
        if owner.poll() is None:
            owner.kill()
            owner.communicate(timeout=5)


def check_current_receipt(root):
    root.mkdir()
    # The production contract refuses any existing published-stage path before
    # decoding. Its completeness is verified by separate read-only stage gates.
    (root / "stage0.json").write_text('{"synthetic_existing_receipt": true}\n')
    (root / "stage0.attempt.json").write_text('{"synthetic_existing_attempt": true}\n')
    (root / ".collector.lock").write_bytes(b"")
    before = snapshot(root)
    inode = (root / ".collector.lock").stat().st_ino
    rejected = invoke("current", root)
    assert rejected["error_type"] == "ValueError"
    assert "stage receipt already exists" in rejected["error"]
    assert rejected["calls"]["evidence"] == rejected["calls"]["body"] == 1
    assert all(rejected["calls"][key] == 0 for key in rejected["calls"] if key not in ("evidence", "body"))
    assert snapshot(root) == before
    # The actual early error must also release its lock for a subsequent run.
    resumed = invoke("contender", root)
    assert resumed["returned"]["entered_after_acquiring_lock"] is True
    assert snapshot(root) == before and (root / ".collector.lock").stat().st_ino == inode
    return {"early_receipt_rejection": rejected, "lock_released_after_rejection": True,
            "attempt_receipt_and_failure_inventory_unchanged": True}


def run_checks(temporary_parent):
    sources = {name: sha((OCTOBER / name).read_bytes()) for name in ("collect.py", "stage_gate.py")}
    assert sources == {"collect.py": EXPECTED_COLLECTOR, "stage_gate.py": EXPECTED_GATE}
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="r21-lock-probe-", dir=temporary_parent) as folder:
        root = Path(folder)
        filesystem_device = root.stat().st_dev
        checks = {mode: check_release(root / mode, mode) for mode in ("normal", "exception", "abrupt")}
        checks["current_receipt"] = check_current_receipt(root / "current")
    assert {name: sha((OCTOBER / name).read_bytes()) for name in sources} == sources
    return {"schema": "hepta.wsp.r21.collector.independent-lock.v1", "passed": True,
            "sources": sources, "checks": checks, "wall_seconds": time.monotonic() - started,
            "temporary_parent": str(temporary_parent.resolve()), "filesystem_device": filesystem_device,
            "actual_independent_processes": True, "real_http_requests": 0,
            "quotes_weights_or_final_read": False,
            "scope": "outer real collect.run flock only; inner work replaced by sentinel except actual current-receipt rejection"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", choices=("owner", "contender", "current"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--mode", choices=("normal", "exception", "abrupt"), default="normal")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--temporary-parent", type=Path, default=HERE,
                        help="Defaults to the checkout filesystem; all fixture files are removed")
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker, args.root, args.mode)
    result = run_checks(args.temporary_parent)
    body = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(body)
    print(body, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
