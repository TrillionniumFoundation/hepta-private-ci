"""Offline collector checks with real BI5 encoding of synthetic quotes.

Only published input metadata and its fit-file digest are replaced. The actual
decoder, exact numeric fit, fixed Runtime source/build and native search run.
No real later-stage/final data are opened and no HTTP is used by the fixture.
"""

import argparse
import contextlib
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
OCTOBER = HERE.parent / "october"
sys.path.insert(0, str(OCTOBER))
import collect
import input_guard
import stage_gate

DEFAULT_RUNTIME = Path("/workspace/scratch/ef7f2d66edc9/runtime-wsp/examples/wsp20/ternary")


def sha(body):
    return hashlib.sha256(body).hexdigest()


def save_json(path, value):
    path.write_bytes(stage_gate.canonical(value))


def hour_body(day, hour):
    record = struct.Struct(">IIIff")
    body = bytearray()
    for second in range(3600):
        bid = 100000 + ((second // 11 + day * 7 + hour * 13) % 37) - 18
        body.extend(record.pack(second * 1000, bid + 2, bid, 1.0, 1.0))
    return lzma.compress(bytes(body), format=lzma.FORMAT_ALONE)


class SyntheticOctoberFixture:
    """Build eight fit dates, then four choice dates; no final data are created.

    installed() replaces only the publication metadata seam while checks run.
    Source/build pins, decoder, exact CI numeric fits and native search remain
    real. The caller owns and cleans root, normally a temporary directory.
    """

    def __init__(self, root, runtime_root=DEFAULT_RUNTIME):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.runtime_root = Path(runtime_root).resolve()
        self.runtime_fit = self.root / "runtime_fit.json"
        self.comparison = input_guard.PRIOR / "october"
        stage_gate.verify_runtime_files(self.runtime_root)
        input_guard.published()
        self.decoder = collect.load_decoder()
        self.locked = input_guard.load_locked_match()
        self.legacy = {"stage": 0, "decoder": collect.DECODER_SHA, "days": []}
        self.receipts, self.panels = {}, {}
        self.native_runs = []
        self.fit = None

    def make_day(self, day):
        daydir = self.root / f"2026/09/{day:02}"
        daydir.mkdir(parents=True, exist_ok=True)
        hours = []
        for hour in range(5, 16):
            body = hour_body(day, hour)
            name = f"2026/09/{day:02}/{hour:02}h_ticks.bi5"
            (self.root / name).write_bytes(body)
            hours.append({"path": name, "bytes": len(body), "sha256": sha(body),
                          "complete": True, "source": "offline_synthetic_fixture"})
        panels, audit = self.decoder.build(daydir, f"2026-10-{day:02}")
        arrays = {clock + "_" + key: value for clock, panel in panels.items()
                  for key, value in panel.items()}
        memory = io.BytesIO()
        np.savez_compressed(memory, **arrays)
        (self.root / f"{day:02}.npz").write_bytes(memory.getvalue())
        row = {"day": day, "npz_sha256": sha(memory.getvalue()), "hours": hours,
               "audit": audit}
        self.receipts[day], self.panels[day] = row, panels
        return row

    def run_native(self, phase):
        output = self.root / ("runtime_" + phase + ".json")
        args = [sys.executable, "-B", str(self.runtime_root / "trial.py"), phase,
                "--data", str(self.root), "--comparison", str(self.comparison),
                "--output", str(output)]
        if phase == "veto":
            args += ["--fit", str(self.runtime_fit)]
        started = time.monotonic()
        result = subprocess.run(args, capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise AssertionError("fixed native pipeline failed: " + result.stderr[-4000:])
        self.native_runs.append({"phase": phase, "seconds": time.monotonic() - started,
                                 "output_sha256": sha(output.read_bytes())})
        return json.loads(output.read_bytes())

    def build_fit(self):
        for day in input_guard.FIT_DAYS:
            row = self.make_day(day)
            clocks = {}
            for name, panel in self.panels[day].items():
                clocks[name] = input_guard.validate_panel(panel, day, name)
                clocks[name]["invalid"] = row["audit"]["panels"][name]["invalid"]
            self.legacy["days"].append({key: row[key] for key in ("day", "npz_sha256", "hours")}
                                          | {"clocks": clocks})
        early = [self.panels[day]["Y"] for day in input_guard.FIT_DAYS]
        with contextlib.redirect_stderr(io.StringIO()):
            weights = {name: self.locked.fit(early, name) for name in self.locked.ARMS}
        self.fit = {"fit": list(input_guard.FIT_DAYS), "n": sum(len(p["ix"]) for p in early),
                    "data": [self.receipts[day]["npz_sha256"] for day in input_guard.FIT_DAYS],
                    "weights": {name: sha(value.astype("<f8").tobytes())
                                for name, value in weights.items() if value is not None}}
        save_json(self.root / "ci_fit.json", self.fit)
        save_json(self.root / "stage0.json", {
            "stage": 0, "complete": True, "decoder": collect.DECODER_SHA,
            "days": [self.receipts[day] for day in input_guard.FIT_DAYS]})
        self.run_native("fit")
        self.write_freeze(1)
        return self

    @contextlib.contextmanager
    def installed(self):
        if self.fit is None:
            raise AssertionError("build_fit must complete before installing metadata")
        with patch.object(input_guard, "published", return_value=(self.legacy, self.fit)), \
                patch.dict(input_guard.PINNED, {
                    "october/fit.json": sha((self.root / "ci_fit.json").read_bytes())}):
            yield self

    def write_freeze(self, stage):
        paths = {"stage0_receipt": self.root / "stage0.json", "ci_fit": self.root / "ci_fit.json",
                 "runtime_fit": self.runtime_fit}
        if stage == 2:
            paths.update(stage1_receipt=self.root / "stage1.json", ci_choice=self.root / "ci_choice.json",
                         runtime_veto=self.root / "runtime_veto.json")
        document = {"schema": stage_gate.SCHEMA, "next_stage": stage,
                    "runtime_root": str(self.runtime_root),
                    "artifacts": {role: {"path": str(path), "sha256": sha(path.read_bytes())}
                                  for role, path in paths.items()}}
        path = self.root / f"freeze{stage}.json"
        save_json(path, document)
        return path

    def freeze(self, stage):
        return self.root / f"freeze{stage}.json"

    def verify(self, stage):
        with self.installed(), contextlib.redirect_stderr(io.StringIO()):
            return stage_gate.verify_freeze(self.freeze(stage), stage, self.root, self.decoder)

    def build_choice(self):
        proof = self.verify(1)
        with self.installed():
            attempt = stage_gate.begin_attempt(self.root, 1, proof, collect.DECODER_SHA)
        for day in stage_gate.STAGES[1]:
            self.make_day(day)
        save_json(self.root / "stage1.json", {
            "stage": 1, "complete": True, "decoder": collect.DECODER_SHA,
            "freeze_sha256": proof["freeze_sha256"], "attempt_sha256": attempt,
            "days": [self.receipts[day] for day in stage_gate.STAGES[1]]})
        with contextlib.redirect_stderr(io.StringIO()):
            choice, _ = self.locked.lock(self.root)
        save_json(self.root / "ci_choice.json", choice)
        self.run_native("veto")
        self.write_freeze(2)
        return self

    def inventory(self):
        return {"synthetic_only": True, "fit_days": list(input_guard.FIT_DAYS),
                "choice_days": [day for day in stage_gate.STAGES[1] if day in self.receipts],
                "real_market_data_opened": False, "network_requests": 0,
                "final_dates_created": False, "raw_hours": len(self.receipts) * 11,
                "fit_numeric_weights": len(self.fit["weights"]),
                "native_runs": self.native_runs,
                "native_policies": json.loads(self.runtime_fit.read_bytes())["enumeration"]["policies"]}


def fixture_smoke(root, runtime_root):
    started = time.monotonic()
    fixture = SyntheticOctoberFixture(root, runtime_root).build_fit()
    first = fixture.verify(1)
    fixture.build_choice()
    second = fixture.verify(2)
    return {**fixture.inventory(), "stage1_gate_passed": first["fit_guard_passed"],
            "stage1_data_days": len(first["prior_data_sha256"]),
            "stage2_gate_passed": second["fit_guard_passed"],
            "stage2_data_days": len(second["prior_data_sha256"]),
            "seconds": time.monotonic() - started}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-only", action="store_true")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME)
    args = parser.parse_args()
    if args.root:
        result = fixture_smoke(args.root, args.runtime_root)
    else:
        with tempfile.TemporaryDirectory(prefix="r21-valid-bi5-", dir="/tmp") as folder:
            result = fixture_smoke(Path(folder), args.runtime_root)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
