"""Independent, fit-only binding checks for the frozen October experiment.

This guard reads only the eight published R20 fit dates. It does not open
selection/final files, change the locked algorithm, or substitute a receipt
for actual NPZ bytes. An optional raw root also verifies all 88 BI5 files.
"""

import argparse
from datetime import date
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "wsp_r20_20261214"
FIT_DAYS = (5, 6, 7, 8, 9, 12, 13, 14)
CLOCKS = {"Y": (6, 15, 524000), "W": (13, 14, 127000),
          "X": (13, 14, 557000), "Z": (6, 12, 173000), "A": (6, 15, 450000)}
FIELDS = ("t", "ix", "code", "post", "cost", "pay", "age")
PINNED = {
    "october/LOCK.md": "26f41f380c6942d6f226eb459fb4da9a314131e33dd960cec10c747e453e5851",
    "october/match.py": "7d27903cdabd43387f249cdb418ec053d20956d2b7b2f22431872762f0840e89",
    "october/fit.py": "3aa74929978b0a83225ff0868ff5c0fec96a6265b8eff456fbfa3b141d221bba",
    "october/lock.sha256": "e75ded115532706547efc9947d29ef644903c5105bd6787af48180b65931c722",
    "october/data/stage0.json": "1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae",
    "october/fit.json": "8e6e6495e6226a08debe0a4aeeffbbaaa075725df303cb4d79a60c074aa1d71d",
    "chronology/bi5_r13.py": "085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115",
    "utility/law.py": "5283138630ff8c2b241b6cc87c6950e9bf909888a245ce2a806a699b626cf3c4",
    "utility/replay.py": "d902f16f6a5a344b9a5e0d8b23875ed06fc227045978f052ec9d55bc0b6f9240",
    "utility/checked.py": "83adde6adc9a8368b34f4995328c5c54d44fb3a181603b00918aded4700305b8",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def published(prior=PRIOR):
    """Pin the original publication itself before trusting its data hashes."""
    bodies = {}
    for name, expected in PINNED.items():
        body = (prior / name).read_bytes()
        require(sha(body) == expected, f"published source changed: {name}")
        bodies[name] = body
    return (json.loads(bodies["october/data/stage0.json"]),
            json.loads(bodies["october/fit.json"]))


def expected_times(day, clock):
    begin, end, offset = CLOCKS[clock]
    zero = (date(2026, 10, day) - date(1970, 1, 1)).days * 86400000
    return np.array([zero + hour * 3600000 + offset + slot * 900000
                     for hour in range(begin, end + 1) for slot in range(4)], dtype="<i8")


def validate_panel(panel, day, clock):
    """Validate the precise decoder contract, independently of match.read."""
    tag = f"day {day:02} clock {clock}"
    require(set(panel) == set(FIELDS), f"{tag}: fields")
    for name, value in panel.items():
        dtype = np.dtype("<i8" if name in ("t", "ix", "code", "age") else "<f8")
        require(isinstance(value, np.ndarray) and value.dtype == dtype,
                f"{tag}: {name} dtype")
    t, ix = panel["t"], panel["ix"]
    require(t.ndim == 1 and np.array_equal(t, expected_times(day, clock)),
            f"{tag}: exact clock timestamps")
    require(ix.ndim == 1 and 0 < len(ix) <= len(t), f"{tag}: ix shape")
    n = len(ix)
    require(np.all(np.diff(ix) > 0) and ix[0] >= 0 and ix[-1] < len(t),
            f"{tag}: ordered unique valid ix")
    for name in ("code", "cost", "age"):
        require(panel[name].shape == (n,), f"{tag}: {name} shape")
    require(np.isin(panel["code"], np.arange(4)).all(), f"{tag}: state code")
    require(((panel["age"] >= 0) & (panel["age"] <= 5000)).all(), f"{tag}: age")
    require(np.isfinite(panel["cost"]).all() and (panel["cost"] >= 0).all(),
            f"{tag}: nonnegative finite cost")
    post = panel["post"]
    require(post.shape == (n, 3), f"{tag}: posterior shape")
    require(np.isfinite(post).all() and ((post >= 0) & (post <= 1)).all(),
            f"{tag}: posterior probability range")
    require((abs(post.sum(axis=1) - 1) <= 8 * np.finfo(np.float64).eps).all(),
            f"{tag}: posterior normalization")
    pay = panel["pay"]
    require(pay.shape == (len(t), 3, 2), f"{tag}: payment shape")
    require(not np.isinf(pay).any(), f"{tag}: infinite payment")
    require(np.array_equal(np.isnan(pay[..., 0]), np.isnan(pay[..., 1])),
            f"{tag}: unpaired missing payment")
    known = np.isfinite(pay[..., 1])
    require((pay[..., 1][known] >= 0).all(), f"{tag}: negative payment spread")
    inactive = np.ones(len(t), dtype=bool)
    inactive[ix] = False
    require(np.isnan(pay[inactive]).all(), f"{tag}: payment outside causal input rows")
    inputs = b"".join(panel[k].tobytes() for k in sorted(panel) if k != "pay")
    return {"slots": len(t), "states": n,
            "missing": np.isnan(pay[ix, :, 0]).sum(axis=0).tolist(),
            "inputs_sha256": sha(inputs), "pay_sha256": sha(pay.tobytes())}


def load_day(path, day, expected):
    """Hash and parse the same byte snapshot, including all five clocks."""
    body = path.read_bytes()
    require(sha(body) == expected["npz_sha256"], f"day {day:02}: published NPZ SHA")
    keys = {f"{clock}_{name}" for clock in CLOCKS for name in FIELDS}
    with np.load(io.BytesIO(body), allow_pickle=False) as archive:
        require(len(archive.files) == len(keys) and set(archive.files) == keys,
                f"day {day:02}: NPZ field inventory")
        panels = {clock: {name: archive[f"{clock}_{name}"] for name in FIELDS}
                  for clock in CLOCKS}
    reports = {}
    require(set(expected["clocks"]) == set(CLOCKS), f"day {day:02}: clock inventory")
    for clock, panel in panels.items():
        row = validate_panel(panel, day, clock)
        old = expected["clocks"][clock]
        for key, value in row.items():
            require(old[key] == value, f"day {day:02} clock {clock}: published {key}")
        require(sum(old["invalid"].values()) == row["slots"] - row["states"],
                f"day {day:02} clock {clock}: invalid count")
        reports[clock] = row
    return panels, reports


def load_locked_match():
    spec = importlib.util.spec_from_file_location("r21_guard_r20_match", PRIOR / "october/match.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("checked", "replay"):
        imported = getattr(module, name)
        require(Path(imported.__file__).resolve() == (PRIOR / f"utility/{name}.py").resolve(),
                f"unexpected cached dependency: {name}")
    return module


def _verify_fit_snapshot(root, stage0, fit, locked, raw_root=None):
    """Internal verifier; CLI uses only hard-pinned published metadata."""
    require(stage0["stage"] == 0, "not stage0")
    require(stage0["decoder"] == PINNED["chronology/bi5_r13.py"], "decoder identity")
    require(fit["fit"] == list(FIT_DAYS) and len(fit["data"]) == len(FIT_DAYS),
            "exact eight published fit bindings required")
    require([r["day"] for r in stage0["days"]] == list(FIT_DAYS), "stage0 dates")
    require(locked.DATES[:8] == list(FIT_DAYS), "locked fit calendar")
    early, reports = [], []
    raw_verified = 0
    for index, expected in enumerate(stage0["days"]):
        day = expected["day"]
        require(expected["npz_sha256"] == fit["data"][index], f"day {day:02}: fit NPZ binding")
        hours = [f"2026/09/{day:02}/{hour:02}h_ticks.bi5" for hour in range(5, 16)]
        require([h["path"] for h in expected["hours"]] == hours,
                f"day {day:02}: exact raw hour inventory")
        if raw_root is not None:
            for hour in expected["hours"]:
                body = (raw_root / hour["path"]).read_bytes()
                require(len(body) == hour["bytes"] and sha(body) == hour["sha256"],
                        f"published BI5 bytes changed: {hour['path']}")
                raw_verified += 1
        panels, report = load_day(root / f"{day:02}.npz", day, expected)
        early.append(panels["Y"])
        reports.append({"day": day, "npz_sha256": expected["npz_sha256"], "clocks": report})
    weights = {arm: locked.fit(early, arm) for arm in locked.ARMS}
    computed = {"fit": list(FIT_DAYS), "n": sum(len(p["ix"]) for p in early),
                "data": [r["npz_sha256"] for r in stage0["days"]],
                "weights": {arm: sha(value.astype("<f8").tobytes())
                            for arm, value in weights.items() if value is not None}}
    if computed != fit:
        detail = {"numpy": np.__version__, "published": fit, "computed": computed}
        raise ValueError("recomputed fit differs from published fit identity; "
                         "no tolerance substitution: " + json.dumps(detail, sort_keys=True))
    report = {"study": "independent_october_fit_input_guard", "stage": 0,
              "fit_dates": list(FIT_DAYS), "verified_fit": computed,
              "raw_hours_verified": raw_verified, "raw_hour_sha256_verified": raw_root is not None,
              "days": reports, "selection_or_final_read": False,
              "changes_primary_protocol": False, "numpy": np.__version__,
              "fit_comparison": "exact_sha256_no_tolerance"}
    for panel in early:
        for value in panel.values():
            value.setflags(write=False)
    return report, early


def verify_fit(root, stage0, fit, locked, raw_root=None):
    """Internal fixture entry point; production callers use load_verified_fit."""
    return _verify_fit_snapshot(root, stage0, fit, locked, raw_root)[0]


def load_verified_fit(root, raw_root=None):
    """Return (report, read-only Y panels, locked match) from one verified snapshot.

    Metadata and all nine fitted-weight identities must match the published
    bytes exactly. Platform-dependent solver drift is a reproducibility
    failure, not a reason to widen an identity check into a tolerance.
    """
    stage0, fit = published()
    locked = load_locked_match()
    result, panels = _verify_fit_snapshot(root, stage0, fit, locked, raw_root)
    result["published_sha256"] = dict(PINNED)
    return result, panels, locked


def inspect_fit(root, raw_root=None):
    return load_verified_fit(root, raw_root)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Directory containing the actual eight fit NPZ files")
    parser.add_argument("--raw-root", type=Path, help="Also verify all published stage0 BI5 bytes")
    args = parser.parse_args()
    print(json.dumps(inspect_fit(args.root, args.raw_root), indent=1, allow_nan=False))
