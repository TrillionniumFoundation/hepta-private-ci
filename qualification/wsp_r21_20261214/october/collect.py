"""Recover one preregistered October stage from public BI5 with strict provenance.

Raw quotes and the derived NPZ stay outside the repository. Stages 1 and 2
require independently recomputed, frozen decisions on earlier dates. This tool
does not select models, submit orders, or load a later model checkpoint.
"""

import argparse
import concurrent.futures
from contextlib import nullcontext
import datetime as dt
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import threading
import time
import urllib.error
import urllib.request

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np
import input_guard
import stage_gate

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "wsp_r20_20261214"
DECODER = PRIOR / "chronology/bi5_r13.py"
DECODER_SHA = "085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115"
DAYS = [j for j in range(5, 31) if dt.date(2026, 10, j).weekday() < 5]
STAGES = (DAYS[:8], DAYS[8:12], DAYS[12:])


def sha(body):
    return hashlib.sha256(body).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_decoder():
    require(sha(DECODER.read_bytes()) == DECODER_SHA, "decoder differs from R20")
    spec = importlib.util.spec_from_file_location("locked_bi5", DECODER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SourceCooldown(RuntimeError):
    code = 429


class CollectionFailed(RuntimeError):
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details


def record_rate_refusal(root, retry_after):
    now = time.time()
    until = now + 60
    if retry_after is not None:
        try:
            value = str(retry_after)
            if value.isdecimal():
                until = max(until, now + int(value))
            else:
                deadline = parsedate_to_datetime(value)
                if deadline.tzinfo is None:
                    deadline = deadline.replace(tzinfo=dt.timezone.utc)
                until = max(until, deadline.timestamp())
        except (ValueError, OverflowError, TypeError):
            pass
    record = {"schema": "hepta.wsp.source-refusal.v1", "code": 429,
              "observed_epoch_seconds": now, "retry_after": retry_after,
              "not_before_epoch_seconds": until,
              "minimum_local_backoff_seconds": 60}
    stage_gate.publish_new(root / f"source_refusal.{time.time_ns()}.json", stage_gate.canonical(record))


def respect_source_cooldown(root):
    for path in root.glob("source_refusal.*.json"):
        row = json.loads(path.read_bytes())
        if time.time() < row["not_before_epoch_seconds"]:
            raise SourceCooldown("recorded Retry-After/local backoff has not elapsed")


def fetch_one(root, day, hour, expected, stop=None, decoder=None, request_lock=None):
    rel = f"2026/09/{day:02}/{hour:02}h_ticks.bi5"
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    if path.exists():
        body = path.read_bytes()
        site = "cache"
    else:
        body = None
        for site in ("www", "datafeed"):
            if stop is not None and stop.is_set():
                return {"path": rel, "errors": errors, "complete": False,
                        "stopped_after_peer_refusal": True}
            url = f"https://{site}.dukascopy.com/datafeed/EURUSD/{rel}"
            try:
                request = urllib.request.Request(url, headers={
                    "User-Agent": "HeptaResearch/1.0 public historical validation",
                    "Accept-Encoding": "identity",
                })
                with request_lock if request_lock is not None else nullcontext():
                    if stop is not None and stop.is_set():
                        return {"path": rel, "errors": errors, "complete": False,
                                "stopped_after_peer_refusal": True}
                    respect_source_cooldown(root)
                    try:
                        response = urllib.request.urlopen(request, timeout=15)
                    except urllib.error.HTTPError as exc:
                        if stop is not None and exc.code in (401, 403, 429):
                            stop.set()
                        if exc.code == 429:
                            record_rate_refusal(root, exc.headers.get("Retry-After"))
                        raise
                with response:
                    require(response.status == 200, "HTTP status")
                    body = response.read((4 << 20) + 1)
                require(0 < len(body) <= 4 << 20, "file size")
                break
            except Exception as exc:
                errors.append({"site": site, "error": type(exc).__name__,
                               "code": getattr(exc, "code", None),
                               "retry_after": exc.headers.get("Retry-After")
                               if isinstance(exc, urllib.error.HTTPError) else None})
                body = None
                # Do not try another origin to evade an access or rate limit.
                if getattr(exc, "code", None) in (401, 403, 429):
                    if stop is not None:
                        stop.set()
                    break
        if body is None:
            return {"path": rel, "errors": errors, "complete": False}
    require(0 < len(body) <= 4 << 20, "file size")
    digest = sha(body)
    if expected is not None:
        require(digest == expected["sha256"] and len(body) == expected["bytes"],
                f"published stage0 bytes changed: {rel}")
    else:
        zero = (dt.date(2026, 10, day) - dt.date(1970, 1, 1)).days * 86400000
        (decoder or load_decoder()).decode(body, zero + hour * 3600000)
    if not path.exists():
        stage_gate.publish_new(path, body)
    return {"path": rel, "sha256": digest, "bytes": len(body), "source": site,
            "errors": errors, "complete": True,
            "observed": dt.datetime.now(dt.timezone.utc).isoformat()}


def verify_freeze(path, stage, root, decoder):
    return stage_gate.verify_freeze(path, stage, root, decoder)


def save_incomplete(root, stage, failure):
    path = root / f"stage{stage}.incomplete.{time.time_ns()}.json"
    stage_gate.publish_new(path, stage_gate.canonical(failure))


def _run(root, stage, freeze):
    os.umask(0o077)
    require(stage in (0, 1, 2), "invalid stage")
    root.mkdir(parents=True, exist_ok=True)
    report = root / f"stage{stage}.json"
    require(not report.exists(), "stage receipt already exists; inspect instead of overwrite")
    decoder = load_decoder()
    previous, _ = input_guard.published()
    require(previous["decoder"] == DECODER_SHA, "old decoder identity")
    published = {row["day"]: row for row in previous["days"]}
    require(stage != 0 or freeze is None, "stage0 cannot consume later decisions")
    proof = None if stage == 0 else verify_freeze(freeze, stage, root, decoder)
    committed = proof["freeze_sha256"] if proof else None
    attempt = stage_gate.begin_attempt(root, stage, proof, DECODER_SHA)
    expected = {hour["path"]: hour for day in published.values() for hour in day["hours"]}
    jobs = [(d, h) for d in STAGES[stage] for h in range(5, 16)]
    stop = threading.Event()
    request_lock = threading.Lock()
    first_day, first_hour = jobs[0]
    probe = fetch_one(root, first_day, first_hour,
                     expected.get(f"2026/09/{first_day:02}/{first_hour:02}h_ticks.bi5"),
                     stop, decoder, request_lock)
    if not probe["complete"]:
        failure = {"stage": stage, "complete": False, "hours": [probe],
                   "remaining_hours_not_dispatched": len(jobs) - 1}
        raise CollectionFailed("public source unavailable; remaining stage was not dispatched", failure)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(fetch_one, root, d, h,
                   expected.get(f"2026/09/{d:02}/{h:02}h_ticks.bi5"),
                   stop, decoder, request_lock) for d, h in jobs[1:]]
        receipts = [probe]
        try:
            for future in concurrent.futures.as_completed(futures):
                if future.cancelled():
                    continue
                row = future.result()
                receipts.append(row)
                print(json.dumps({"hour": row["path"], "complete": row["complete"]}),
                      file=sys.stderr, flush=True)
                if not row["complete"]:
                    stop.set()
                    for pending in futures:
                        pending.cancel()
        finally:
            stop.set()
            for pending in futures:
                pending.cancel()
    receipts.sort(key=lambda row: row["path"])
    if len(receipts) != len(jobs) or not all(row["complete"] for row in receipts):
        failure = {"stage": stage, "complete": False, "hours": receipts,
                   "remaining_hours_not_dispatched": len(jobs) - len(receipts)}
        raise CollectionFailed("not all locked hours available; no substitute dates", failure)
    result = {"stage": stage, "complete": True, "decoder": DECODER_SHA,
              "freeze_sha256": committed, "attempt_sha256": attempt,
              "days": [], "numpy": np.__version__}
    for day in STAGES[stage]:
        panels, audit = decoder.build(root / f"2026/09/{day:02}", f"2026-10-{day:02}")
        require(not audit["missing_hours"] and len(audit["hours"]) == 11, "incomplete day")
        day_hours = [r for r in receipts if r["path"].split("/")[2] == f"{day:02}"]
        for hour in day_hours:
            decoded = audit["hours"][str(int(hour["path"].split("/")[-1][:2]))]
            require(decoded["sha256"] == hour["sha256"] and decoded["bytes"] == hour["bytes"],
                    "raw source changed between collection and decoding")
        if stage == 0:
            for name, row in audit["panels"].items():
                old = published[day]["clocks"][name]
                require(row["inputs_sha256"] == old["inputs_sha256"],
                        f"stage0 input drift {day} {name}")
                require(row["pay_sha256"] == old["pay_sha256"],
                        f"stage0 payment drift {day} {name}")
        arrays = {name + "_" + key: value for name, panel in panels.items()
                  for key, value in panel.items()}
        npz = root / f"{day:02}.npz"
        if npz.exists():
            with np.load(npz, allow_pickle=False) as current:
                require(set(current.files) == set(arrays), "existing array fields differ")
                for key, value in arrays.items():
                    require(np.array_equal(current[key], value, equal_nan=True),
                            "existing arrays differ")
        else:
            memory = io.BytesIO()
            np.savez_compressed(memory, **arrays)
            stage_gate.publish_new(npz, memory.getvalue())
        npz_hash = sha(npz.read_bytes())
        if stage == 0:
            require(npz_hash == published[day]["npz_sha256"], "stage0 NPZ bytes differ")
        result["days"].append({"day": day, "npz_sha256": npz_hash, "audit": audit,
                               "hours": day_hours})
    if stage:
        require(verify_freeze(freeze, stage, root, decoder) == proof,
                "decision identity changed while collecting stage")
    stage_gate.begin_attempt(root, stage, proof, DECODER_SHA)
    stage_gate.publish_new(report, stage_gate.canonical(result))
    return {"stage": stage, "days": STAGES[stage], "complete": True,
            "receipt_sha256": sha(report.read_bytes()), "receipt": str(report),
            "all_stage0_bytes_match": stage == 0}


def _run_with_evidence(root, stage, freeze):
    try:
        return _run(root, stage, freeze)
    except BaseException as error:
        attempt = root / f"stage{stage}.attempt.json"
        if stage in (0, 1, 2) and attempt.is_file() and not (root / f"stage{stage}.json").exists():
            cached = []
            for day in STAGES[stage]:
                for hour in range(5, 16):
                    path = root / f"2026/09/{day:02}/{hour:02}h_ticks.bi5"
                    if path.is_file():
                        size = path.stat().st_size
                        cached.append({"path": str(path.relative_to(root)), "bytes": size,
                                       "sha256": sha(path.read_bytes()) if size <= 4 << 20 else None})
            failure = {**getattr(error, "details", {}), "stage": stage, "complete": False,
                       "attempt_sha256": sha(attempt.read_bytes()), "error": type(error).__name__,
                       "message": str(error)[:2000], "cached_files_at_failure": cached,
                       "cached_file_hashes_are_not_validation": True}
            try:
                save_incomplete(root, stage, failure)
            except OSError as evidence_error:
                error.add_note("failure receipt could not be saved: " + str(evidence_error))
        raise


def run(root, stage, freeze):
    os.umask(0o077)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    # A persistent inode serializes every stage of the same study, including
    # request refusal records and attempt creation. Never unlink this lock.
    with (root / ".collector.lock").open("a+b") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("another collector owns this study; no work dispatched") from error
        return _run_with_evidence(root, stage, freeze)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("stage", type=int, choices=range(3))
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.stage, args.freeze), indent=1))
