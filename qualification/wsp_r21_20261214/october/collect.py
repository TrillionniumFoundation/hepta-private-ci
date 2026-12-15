"""Recover one preregistered October stage from public BI5 with strict provenance.

Raw quotes and the derived NPZ stay outside the repository. Stages 1 and 2
require an explicit JSON list of already frozen study artifacts. This tool
does not select models, submit orders, or load a later model checkpoint.
"""

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np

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


def fetch_one(root, day, hour, expected):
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
            url = f"https://{site}.dukascopy.com/datafeed/EURUSD/{rel}"
            try:
                request = urllib.request.Request(url, headers={
                    "User-Agent": "HeptaResearch/1.0 public historical validation",
                    "Accept-Encoding": "identity",
                })
                with urllib.request.urlopen(request, timeout=15) as response:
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
                    break
        if body is None:
            return {"path": rel, "errors": errors, "complete": False}
    require(0 < len(body) <= 4 << 20, "file size")
    digest = sha(body)
    if expected is not None:
        require(digest == expected["sha256"] and len(body) == expected["bytes"],
                f"published stage0 bytes changed: {rel}")
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(body)
    return {"path": rel, "sha256": digest, "bytes": len(body), "source": site,
            "errors": errors, "complete": True,
            "observed": dt.datetime.now(dt.timezone.utc).isoformat()}


def verify_freeze(path, stage):
    require(path is not None, "later stages need a freeze manifest")
    document = json.loads(path.read_text())
    require(document["next_stage"] == stage, "wrong authorized study stage")
    require(document["artifacts"], "empty freeze")
    for item in document["artifacts"]:
        source = Path(item["path"])
        require(source.is_file() and sha(source.read_bytes()) == item["sha256"],
                "frozen study artifact changed")
    return sha(path.read_bytes())


def run(root, stage, freeze):
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=True)
    decoder = load_decoder()
    previous = json.loads((PRIOR / "october/data/stage0.json").read_text())
    require(previous["decoder"] == DECODER_SHA, "old decoder identity")
    published = {row["day"]: row for row in previous["days"]}
    committed = None if stage == 0 else verify_freeze(freeze, stage)
    if stage:
        require((root / f"stage{stage - 1}.json").is_file(), "prior stage missing")
    expected = {hour["path"]: hour for day in published.values() for hour in day["hours"]}
    jobs = [(d, h) for d in STAGES[stage] for h in range(5, 16)]
    first_day, first_hour = jobs[0]
    probe = fetch_one(root, first_day, first_hour,
                     expected.get(f"2026/09/{first_day:02}/{first_hour:02}h_ticks.bi5"))
    if not probe["complete"]:
        failure = {"stage": stage, "complete": False, "hours": [probe],
                   "remaining_hours_not_dispatched": len(jobs) - 1}
        (root / f"stage{stage}.incomplete.json").write_text(json.dumps(failure, indent=1))
        raise RuntimeError("public source unavailable; stage was not dispatched")
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(fetch_one, root, d, h,
                   expected.get(f"2026/09/{d:02}/{h:02}h_ticks.bi5")) for d, h in jobs[1:]]
        receipts = [probe]
        for future in concurrent.futures.as_completed(futures):
            if future.cancelled():
                continue
            try:
                row = future.result()
            except BaseException:
                for pending in futures:
                    pending.cancel()
                raise
            receipts.append(row)
            print(json.dumps({"hour": row["path"], "complete": row["complete"]}),
                  file=sys.stderr, flush=True)
            if not row["complete"]:
                for pending in futures:
                    pending.cancel()
    receipts.sort(key=lambda row: row["path"])
    if not all(row["complete"] for row in receipts):
        failure = {"stage": stage, "complete": False, "hours": receipts,
                   "remaining_hours_not_dispatched": len(jobs) - len(receipts)}
        (root / f"stage{stage}.incomplete.json").write_text(json.dumps(failure, indent=1))
        raise RuntimeError("not all locked hours available; no substitute dates")
    result = {"stage": stage, "complete": True, "decoder": DECODER_SHA,
              "freeze_sha256": committed, "days": [], "numpy": np.__version__}
    for day in STAGES[stage]:
        panels, audit = decoder.build(root / f"2026/09/{day:02}", f"2026-10-{day:02}")
        require(not audit["missing_hours"] and len(audit["hours"]) == 11, "incomplete day")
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
            with npz.open("xb") as stream:
                np.savez_compressed(stream, **arrays)
        npz_hash = sha(npz.read_bytes())
        if stage == 0:
            require(npz_hash == published[day]["npz_sha256"], "stage0 NPZ bytes differ")
        result["days"].append({"day": day, "npz_sha256": npz_hash, "audit": audit,
                               "hours": [r for r in receipts if r["path"].split("/")[2] == f"{day:02}"]})
    report = root / f"stage{stage}.json"
    require(not report.exists(), "stage receipt already exists; inspect instead of overwrite")
    report.write_text(json.dumps(result, indent=1, allow_nan=False) + "\n")
    return {"stage": stage, "days": STAGES[stage], "complete": True,
            "receipt_sha256": sha(report.read_bytes()), "receipt": str(report),
            "all_stage0_bytes_match": stage == 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("stage", type=int, choices=range(3))
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.stage, args.freeze), indent=1))
