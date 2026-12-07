"""Frozen label-closed prediction entry; preserves every preselected candidate."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import numpy as np
import data as D
import heads as H
import messages as M
import run_study as R


class FreshReadGuard:
    def __init__(self, root):
        self.root = root.resolve(strict=True)
        self.allowed = {"CLOSURE.json", "EXECUTION.json", "DATASETS.json", "FIT_BINDING.json"}
        self.opened = {}
        self.refused = []

    def audit(self, event, args):
        if event != "open" or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        candidate = Path(os.fsdecode(args[0])).absolute()
        try:
            relative = candidate.relative_to(self.root)
        except ValueError:
            return
        name = str(relative)
        flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
        if len(relative.parts) != 1 or name not in self.allowed or flags & os.O_ACCMODE != os.O_RDONLY:
            self.refused.append(name)
            raise PermissionError("fresh prediction forbids this file: " + name)
        self.opened[name] = self.opened.get(name, 0) + 1


def checked_sources(folder, expected_sha, fit_sha, guard):
    if len(expected_sha) != 64 or D.digest(folder / "CLOSURE.json") != expected_sha:
        raise ValueError("exact prepared-input closure required")
    closure = json.loads((folder / "CLOSURE.json").read_text())
    if closure["phase"] != "prepare" or closure["source"] != R.identity():
        raise ValueError("prepared input/source identity changed")
    for name in ("EXECUTION.json", "DATASETS.json", "FIT_BINDING.json"):
        if D.digest(folder / name) != closure["files"].get(name):
            raise ValueError("prepared manifest changed")
    execution = json.loads((folder / "EXECUTION.json").read_text())
    if execution["status"] != "complete":
        raise ValueError("preparation not complete")
    if json.loads((folder / "FIT_BINDING.json").read_text())["fit_sha256"] != fit_sha:
        raise ValueError("prepared for a different fit")
    records = json.loads((folder / "DATASETS.json").read_text())
    if len(records) != 12:
        raise ValueError("fresh dataset count")
    for record in records:
        name = record["source"]
        if Path(name).name != name or not name.endswith("_source.npz"):
            raise ValueError("input filename")
        guard.allowed.add(name)
        if D.digest(folder / name) != record["source_sha256"] or record["source_sha256"] != closure["files"].get(name):
            raise ValueError("prepared source changed")
    # Actual denied attempts occur before any packet evaluation. No label or
    # owner-metadata file descriptor is opened by these attempts.
    for name in (records[0]["labels"], records[0]["owner_metadata"]):
        try:
            (folder / name).read_bytes()
        except PermissionError:
            pass
        else:
            raise AssertionError("fresh private-file guard did not refuse")
    if len(guard.refused) != 2:
        raise AssertionError("unexpected private-file attempts")
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--fit-sha", required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-sha", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=False, exist_ok=False)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    guard = FreshReadGuard(args.dataset)
    sys.addaudithook(guard.audit)
    report = {"phase": "predict", "started_utc": datetime.now(timezone.utc).isoformat(),
              "source": R.identity(), "prediction_runner_sha256": D.digest(__file__), "status": "started"}
    code = 0
    try:
        report["runtime"] = R.runtime()
        R.checked_phase(args.fit, args.fit_sha, "fit")  # Training records may be read.
        records = checked_sources(args.dataset, args.dataset_sha, args.fit_sha, guard)
        selected = json.loads((args.fit / "SELECTION.json").read_text())
        predictions = []
        for record in records:
            observed, query = D.source_only(args.dataset / record["source"])
            choice = selected[str(record["template"])]
            coefficients = D.load_npz(args.fit / choice["weights"])["heads"]
            unique = {row["candidate"]["id"]: row["candidate"] for row in choice["roles"].values()}
            for candidate in unique.values():
                program, pair = tuple(candidate["program"]), tuple(candidate["pair"])
                emitted, flags = M.local_traces(observed, program)
                for fault in M.FAULTS:
                    begin_wall, begin_cpu = time.perf_counter(), time.process_time()
                    x, counts, canaries = M.wire_view(emitted, flags, program, candidate["policy"], pair, fault,
                                                    bytes.fromhex(record["source_sha256"]))
                    codec_wall = time.perf_counter() - begin_wall
                    codec_cpu = time.process_time() - begin_cpu
                    values = H.predict(coefficients[candidate["head_index"]], x, query)
                    name = "{}_{}_{}.npz".format(record["prefix"], candidate["head_index"], fault)
                    D.save_npz(args.output / name, prediction=values, receiver_q24=x)
                    D.write_json(args.output / (name.removesuffix(".npz") + "_wire_canary.json"), canaries)
                    roles = [role for role, item in choice["roles"].items()
                             if item["candidate"]["id"] == candidate["id"]]
                    predictions.append({"dataset": record["prefix"], "template": record["template"],
                         "law": record["law"], "fault": fault, "candidate": candidate, "roles": roles,
                         "prediction": name, "source_sha256": record["source_sha256"],
                         "episodes": len(query), "codec_wall_seconds": codec_wall,
                         "codec_cpu_seconds": codec_cpu, **counts})
            print(json.dumps({"fresh_predicted": record["prefix"], "unique_candidates": len(unique),
                              "fresh_label_files_opened": 0}), flush=True)
        D.write_json(args.output / "PREDICTIONS.json", predictions)
        D.write_json(args.output / "BINDING.json", {"fit_sha256": args.fit_sha,
                     "dataset_sha256": args.dataset_sha, "fresh_labels_read": False,
                     "label_closed_runner_sha256": D.digest(__file__)})
        report["status"] = "complete"
    except Exception as exc:
        code = 1
        report.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        traceback.print_exc()
    report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
        wall_seconds_after_imports=time.perf_counter()-started_wall,
        cpu_seconds_after_imports=time.process_time()-started_cpu,
        maximum_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        affine_head_fits=H.COUNTS["affine_head_fits"], backward_calls=0,
        external_model_calls=0, gpu_used=False,
        fresh_opened_files=guard.opened, refused_fresh_file_attempts=guard.refused,
        fresh_label_or_owner_files_opened=[name for name in guard.opened
                                         if not name.endswith("_source.npz") and name not in
                                         ("CLOSURE.json", "EXECUTION.json", "DATASETS.json", "FIT_BINDING.json")],
        isolation_scope="audited Python file-opening boundary; not independent OS or administrators")
    D.write_json(args.output / "EXECUTION.json", report)
    if code == 0:
        R.seal(args.output, "predict")
    raise SystemExit(code)


if __name__ == "__main__":
    main()
