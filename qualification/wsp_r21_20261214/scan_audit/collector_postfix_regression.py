"""Post-fix regression of real collector branches with valid synthetic BI5.

Calls to HTTP are mocked. Baseline gates use the actual pinned decoder, CI
fit and HIA/native search; only the fixture publication metadata is replaced.
This checks experimental provenance, not actual market/model performance.
"""

import argparse
import concurrent.futures
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import urllib.error
from unittest.mock import patch

from collector_postfix_probe import (DEFAULT_RUNTIME, OCTOBER, SyntheticOctoberFixture,
                                      collect, hour_body, input_guard, save_json, sha, stage_gate)


def expect_error(call, kind, text):
    try:
        call()
    except kind as error:
        assert text in str(error), (type(error).__name__, str(error), text)
        return {"error": type(error).__name__, "message": str(error)}
    raise AssertionError("expected branch-specific rejection: " + text)


class Response:
    status = 200

    def __init__(self, body):
        self.body = body

    def read(self, size):
        return self.body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def incomplete(root):
    return set(root.glob("stage1.incomplete.*.json"))


def check_failed_run(fixture, exception, message, patches=()):
    before = incomplete(fixture.root)
    with fixture.installed(), contextlib.ExitStack() as stack:
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        for replacement in patches:
            stack.enter_context(replacement)
        result = expect_error(lambda: collect.run(fixture.root, 1, fixture.freeze(1)), exception, message)
    created = incomplete(fixture.root) - before
    assert len(created) == 1, [str(p) for p in created]
    receipt = json.loads(created.pop().read_bytes())
    assert receipt["error"] == result["error"]
    assert message in receipt["message"]
    assert receipt["complete"] is False and receipt["cached_file_hashes_are_not_validation"] is True
    assert receipt["attempt_sha256"] == sha((fixture.root / "stage1.attempt.json").read_bytes())
    assert not (fixture.root / "stage1.json").exists()
    return {**result, "failure_receipt_created": True,
            "cached_hours_recorded": len(receipt["cached_files_at_failure"])}


def check_prior_stage(fixture):
    source = fixture.root / "stage0.json"
    snapshot = source.read_bytes()
    freeze = fixture.freeze(1).read_bytes()
    source.write_bytes(b"{}\n")
    fixture.write_freeze(1)  # Valid role/path/hash, but invalid actual prior stage.
    try:
        with fixture.installed(), patch.object(collect, "fetch_one") as fetched, \
                contextlib.redirect_stderr(io.StringIO()):
            error = expect_error(lambda: collect.run(fixture.root, 1, fixture.freeze(1)),
                                 ValueError, "prior stage is not complete")
        assert fetched.call_count == 0
        assert not (fixture.root / "stage1.attempt.json").exists()
        return {**error, "fetch_calls": 0, "exact_roles_and_hashes_were_valid": True}
    finally:
        source.write_bytes(snapshot)
        fixture.freeze(1).write_bytes(freeze)


def check_freeze_toctou(fixture):
    original = stage_gate.verify_native
    path = fixture.freeze(1)
    snapshot = path.read_bytes()
    native_calls = []

    def checked_then_changed(*args, **kwargs):
        proof = original(*args, **kwargs)
        assert proof["verified"] is True
        native_calls.append(proof["receipt_sha256"])
        changed = json.loads(snapshot)
        changed["unverified_replacement"] = True
        save_json(path, changed)
        return proof

    try:
        with fixture.installed(), patch.object(stage_gate, "verify_native", checked_then_changed), \
                contextlib.redirect_stderr(io.StringIO()):
            error = expect_error(lambda: stage_gate.verify_freeze(path, 1, fixture.root, fixture.decoder),
                                 ValueError, "freeze changed during verification")
        assert len(native_calls) == 1
        return {**error, "real_native_verifications_before_mutation": 1}
    finally:
        path.write_bytes(snapshot)


def check_current_receipt(fixture):
    before = set(fixture.root.glob("stage0.incomplete.*.json"))
    with patch.object(collect, "fetch_one") as fetched, patch.object(collect, "load_decoder") as decoder:
        error = expect_error(lambda: collect.run(fixture.root, 0, None), ValueError,
                             "stage receipt already exists")
    assert fetched.call_count == decoder.call_count == 0
    assert set(fixture.root.glob("stage0.incomplete.*.json")) == before
    return {**error, "fetch_calls": 0, "decoder_calls": 0, "new_failure_receipts": 0}


def check_atomic_cache(decoder):
    with tempfile.TemporaryDirectory(prefix="r21-atomic-bi5-", dir="/tmp") as folder:
        root = Path(folder)
        target = root / "2026/09/15/05h_ticks.bi5"
        body = hour_body(15, 5)
        original = stage_gate.tempfile.NamedTemporaryFile

        class TornTemporary:
            def __init__(self, *args, **kwargs):
                self.file = original(*args, **kwargs)
                self.name = self.file.name

            def __enter__(self):
                self.file.__enter__()
                return self

            def __exit__(self, *args):
                return self.file.__exit__(*args)

            def write(self, data):
                self.file.write(data[:5])
                raise OSError("injected temporary write interruption")

        with patch.object(collect.urllib.request, "urlopen", return_value=Response(body)), \
                patch.object(stage_gate.tempfile, "NamedTemporaryFile", TornTemporary):
            first = expect_error(lambda: collect.fetch_one(root, 15, 5, None, decoder=decoder),
                                 OSError, "temporary write interruption")
        assert not target.exists()
        assert not list(root.rglob(".wsp-stage-*"))
        with patch.object(collect.urllib.request, "urlopen", return_value=Response(body)) as fetched:
            recovered = collect.fetch_one(root, 15, 5, None, decoder=decoder)
        assert fetched.call_count == 1 and recovered["complete"] is True
        assert target.read_bytes() == body
        target.write_bytes(body[:5])
        with patch.object(collect.urllib.request, "urlopen") as fetched:
            try:
                collect.fetch_one(root, 15, 5, None, decoder=decoder)
            except (ValueError, EOFError) as error:
                truncated = type(error).__name__
            else:
                raise AssertionError("truncated BI5 cache was accepted")
        assert fetched.call_count == 0
        return {"write_failure": first, "final_file_after_failure": False,
                "temporary_files_after_failure": 0, "valid_retry_passed": True,
                "truncated_cached_file_rejected": truncated}


def check_shared_rate_limit(decoder):
    with tempfile.TemporaryDirectory(prefix="r21-shared-rate-", dir="/tmp") as folder:
        root = Path(folder)
        stop, request_lock = threading.Event(), threading.Lock()
        b_handles_503, a_refused = threading.Event(), threading.Event()
        requests = []

        class BHeaders:
            def get(self, name, default=None):
                b_handles_503.set()
                assert a_refused.wait(5), "A never reached 429 refusal"
                return None

        class AHeaders:
            def get(self, name, default=None):
                assert stop.is_set(), "refusal must set stop while request lock is held"
                a_refused.set()
                return "60"

        def source(request, timeout):
            url = request.full_url
            requests.append(url)
            assert "datafeed.dukascopy" not in url, "new alternate-origin request after shared refusal"
            if url.endswith("06h_ticks.bi5"):
                raise urllib.error.HTTPError(url, 503, "synthetic B failure", BHeaders(), None)
            raise urllib.error.HTTPError(url, 429, "synthetic A refusal", AHeaders(), None)

        with patch.object(collect.urllib.request, "urlopen", source), \
                concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            b = pool.submit(collect.fetch_one, root, 15, 6, None, stop, decoder, request_lock)
            assert b_handles_503.wait(5), "B did not reach post-response error handling"
            a = pool.submit(collect.fetch_one, root, 15, 5, None, stop, decoder, request_lock)
            results = [a.result(timeout=10), b.result(timeout=10)]
        assert len(requests) == 2 and all(row["complete"] is False for row in results)
        assert len(list(root.glob("source_refusal.*.json"))) == 1
        return {"ordered_overlap": "B 503 handling; A 429; B fallback suppressed",
                "actual_mocked_requests": len(requests), "alternate_origin_requests": 0,
                "outcomes": [row["complete"] for row in results], "durable_refusal_count": 1}


def check_persistent_cooldown(fixture):
    requests = []

    def source(request, timeout):
        requests.append(request.full_url)
        raise urllib.error.HTTPError(request.full_url, 429, "synthetic refusal", {"Retry-After": "120"}, None)

    replacement = patch.object(collect.urllib.request, "urlopen", source)
    first = check_failed_run(fixture, collect.CollectionFailed, "public source unavailable", (replacement,))
    assert len(requests) == 1
    refusal = [json.loads(p.read_bytes()) for p in fixture.root.glob("source_refusal.*.json")]
    assert len(refusal) == 1
    assert refusal[0]["not_before_epoch_seconds"] - refusal[0]["observed_epoch_seconds"] >= 120
    second = check_failed_run(fixture, collect.CollectionFailed, "public source unavailable",
                              (patch.object(collect.urllib.request, "urlopen", source),))
    assert len(requests) == 1, "new run/new Event bypassed durable cooldown"
    # A fresh interpreter must honor exactly the same persisted refusal file.
    args = [sys.executable, "-B", "-c",
            "import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
            "import collect; collect.respect_source_cooldown(Path(sys.argv[2]))",
            str(OCTOBER), str(fixture.root)]
    import subprocess
    child = subprocess.run(args, capture_output=True, text=True, timeout=15)
    assert child.returncode != 0 and "SourceCooldown" in child.stderr
    return {"first_failure": first, "second_failure": second, "mocked_http_requests_total": 1,
            "retry_after_seconds": 120, "fresh_interpreter_rejected": True}


def check_exception_receipts(fixture):
    results = {}
    results["probe"] = check_failed_run(fixture, OSError, "injected probe I/O",
        (patch.object(collect, "fetch_one", side_effect=OSError("injected probe I/O")),))
    path = fixture.root / "2026/09/15/05h_ticks.bi5"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(hour_body(15, 5))
    original_fetch = collect.fetch_one

    def probe_then_future_error(root, day, hour, *args):
        if (day, hour) == (15, 5):
            return original_fetch(root, day, hour, *args)
        raise OSError("injected worker I/O")

    results["future"] = check_failed_run(fixture, OSError, "injected worker I/O",
        (patch.object(collect, "fetch_one", probe_then_future_error),))
    assert results["future"]["cached_hours_recorded"] == 1
    for day in stage_gate.STAGES[1]:
        fixture.make_day(day)
    original_build = fixture.decoder.build

    def fail_only_later_day(daydir, day, **kwargs):
        if day == "2026-10-15":
            raise ValueError("injected stage1 decoder failure")
        return original_build(daydir, day, **kwargs)

    results["decode"] = check_failed_run(fixture, ValueError, "injected stage1 decoder failure", (
        patch.object(fixture.decoder, "build", fail_only_later_day),
        patch.object(collect, "load_decoder", return_value=fixture.decoder),
        patch.object(collect.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")),))
    assert results["decode"]["cached_hours_recorded"] == 44
    for day in stage_gate.STAGES[1]:
        (fixture.root / f"{day:02}.npz").unlink()
    original_publish = stage_gate.publish_new

    def refuse_npz(path, body):
        if Path(path).suffix == ".npz":
            raise OSError("injected NPZ publication failure")
        return original_publish(path, body)

    results["npz"] = check_failed_run(fixture, OSError, "injected NPZ publication failure", (
        patch.object(stage_gate, "publish_new", refuse_npz),
        patch.object(collect.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")),))
    assert results["npz"]["cached_hours_recorded"] == 44
    assert not (fixture.root / "15.npz").exists()
    return results


def check_valid_recovery(fixture):
    failures_before = incomplete(fixture.root)
    with fixture.installed(), contextlib.redirect_stderr(io.StringIO()), \
            patch.object(collect.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")) as fetched:
        result = collect.run(fixture.root, 1, fixture.freeze(1))
    assert result["complete"] is True and fetched.call_count == 0
    assert incomplete(fixture.root) == failures_before
    receipt = json.loads((fixture.root / "stage1.json").read_bytes())
    attempt_sha = sha((fixture.root / "stage1.attempt.json").read_bytes())
    assert receipt["attempt_sha256"] == attempt_sha
    assert all(json.loads(p.read_bytes())["attempt_sha256"] == attempt_sha for p in failures_before)
    assert [row["day"] for row in receipt["days"]] == stage_gate.STAGES[1]
    with contextlib.redirect_stderr(io.StringIO()):
        choice, _ = fixture.locked.lock(fixture.root)
    save_json(fixture.root / "ci_choice.json", choice)
    fixture.run_native("veto")
    fixture.write_freeze(2)
    proof = fixture.verify(2)
    assert proof["fit_guard_passed"] is True and len(proof["prior_data_sha256"]) == 12
    assert not any((fixture.root / f"{day:02}.npz").exists() for day in stage_gate.STAGES[2])
    return {"collector_stage1_completed": True, "mocked_http_calls": fetched.call_count,
            "prior_failures_preserved_and_bound_to_same_attempt": len(failures_before),
            "actual_ci_choice_recomputed": True, "actual_native_veto_recomputed": True,
            "stage2_gate_passed": True, "verified_prior_days": 12, "final_npz_created": False}


def source_identity():
    return {name: sha((OCTOBER / name).read_bytes())
            for name in ("collect.py", "stage_gate.py", "input_guard.py", "runtime_lock.json")}


def run_checks(root, runtime_root):
    started = time.monotonic()
    sources = source_identity()
    fixture = SyntheticOctoberFixture(root, runtime_root).build_fit()
    proof = fixture.verify(1)
    assert proof["fit_guard_passed"] is True and len(proof["prior_data_sha256"]) == 8
    checks = {"baseline_valid_fit": {"passed": True, "verified_prior_days": 8}}
    cases = [
        ("prior_stage_complete", lambda: check_prior_stage(fixture)),
        ("freeze_single_snapshot", lambda: check_freeze_toctou(fixture)),
        ("current_receipt_before_fetch", lambda: check_current_receipt(fixture)),
        ("atomic_raw_cache", lambda: check_atomic_cache(fixture.decoder)),
        ("shared_rate_limit", lambda: check_shared_rate_limit(fixture.decoder)),
        ("persistent_cooldown", lambda: check_persistent_cooldown(fixture)),
        ("unified_failure_receipts", lambda: check_exception_receipts(fixture)),
        ("valid_recovery_and_stage2", lambda: check_valid_recovery(fixture)),
    ]
    for name, check in cases:
        tick = time.monotonic()
        evidence = check()
        checks[name] = {"passed": True, "seconds": time.monotonic() - tick, "evidence": evidence}
        print(json.dumps({"check": name, "passed": True}), file=sys.stderr, flush=True)
    assert source_identity() == sources, "collector/gate changed during the independent run"
    return {"schema": "hepta.wsp.r21.collector.independent-postfix.v1", "passed": True,
            "scope": "synthetic BI5 and mocked HTTP; real fixed numerical algorithms and native build",
            "sources": sources, "fixture": fixture.inventory(), "checks": checks,
            "wall_seconds": time.monotonic() - started,
            "real_market_or_checkpoint_read": False, "real_http_requests": 0,
            "model_quality_claim": None, "final_data_read": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--root", type=Path, help="Optional new private fixture directory to retain for reuse")
    args = parser.parse_args()
    if args.root:
        if args.root.exists():
            raise FileExistsError("refusing to replace a fixture directory")
        result = run_checks(args.root, args.runtime_root)
    else:
        with tempfile.TemporaryDirectory(prefix="r21-collector-regression-", dir="/tmp") as folder:
            result = run_checks(Path(folder), args.runtime_root)
    body = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(body)
    print(body, end="")


if __name__ == "__main__":
    main()
