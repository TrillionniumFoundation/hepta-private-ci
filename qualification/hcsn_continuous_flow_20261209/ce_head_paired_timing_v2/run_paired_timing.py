"""One fixed paired timing round; original 18-fit study is never modified."""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
from dataclasses import replace, asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
from ce_newton import Options, solve
from run_ce_study import INPUTS, LAMBDA, load_pinned, prepare, save, sha, torch_callback, write_head

PINS = {
    "ce_newton.py": "cc870093ee6b015be4ec1f588de06f3897aad56e64638781d5972181efb71aa3",
    "run_ce_study.py": "35610fc2cacc281239abe05164021367ddd62e541b5e95447eff7749fdc73441",
    "SOLVER_PROTOCOL.md": "a83ecedc2f82f0b3ee3d6ec23f13cb168e9a9f49bd68507807f27975a4b84b9a",
}
CELLS = [(family, li) for family in ("h48", "h48_q48") for li in range(3)]


def utc():
    return datetime.now(timezone.utc).isoformat()


def snapshot():
    return {"utc": utc(), "load_average": list(os.getloadavg()),
            "cpu_affinity": sorted(os.sched_getaffinity(0)), "process_id": os.getpid()}


def schedule(round_index):
    plan = []
    for ci, (family, li) in enumerate(CELLS):
        methods = ("analytic", "autograd_newton") if (round_index + ci) % 2 == 0 else ("autograd_newton", "analytic")
        for position, method in enumerate(methods):
            plan.append({"round": round_index, "cell": ci, "family": family,
                "lambda_index": li, "lambda": LAMBDA[li], "position": position,
                "method": method, "pair_order": "AB" if methods[0] == "analytic" else "BA",
                "identifier": f"r{round_index}_c{ci}_{family}_l{li}_{method}"})
    return plan


def timed_solve(design, labels, start, lam, method, options):
    before = snapshot()
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    callback = torch_callback(design, labels, lam) if method == "autograd_newton" else None
    setup_wall, setup_cpu = time.perf_counter() - wall_start, time.process_time() - cpu_start
    theta, record = solve(design, labels, start, lam, options,
                          derivative_callback=callback, progress_callback=None)
    elapsed_cpu, elapsed_wall = time.process_time() - cpu_start, time.perf_counter() - wall_start
    after = snapshot()
    record.update(timed_cpu_seconds=elapsed_cpu, timed_wall_seconds=elapsed_wall,
                  callback_setup_cpu_seconds=setup_cpu, callback_setup_wall_seconds=setup_wall,
                  before=before, after=after, progress_disk_callback=False,
                  timing_includes_final_diagnostics=True, timing_includes_callback_setup=True)
    if method == "analytic" and record["backward_calls"] != 0:
        raise AssertionError("analytic arm unexpectedly called backward")
    return theta, record


def run(args):
    main_wall, main_cpu, started = time.perf_counter(), time.process_time(), utc()
    source = Path(__file__).resolve().parent
    for name, expected in PINS.items():
        if sha((source / name).read_bytes()) != expected:
            raise ValueError("frozen solver source mismatch: " + name)
    readiness_raw = args.readiness_json.read_bytes()
    if sha(readiness_raw) != args.readiness_sha:
        raise ValueError("resource-readiness SHA mismatch")
    readiness = json.loads(readiness_raw)
    if (readiness.get("schema") != "hepta.hcsn.paired-timing-readiness.v2"
        or readiness.get("cloud_resources_inactive") is not True
        or readiness.get("resource_resolution") not in ("release_receipt", "provider_confirmed_absent")
        or readiness.get("concurrent_new_compute") is not False
        or not readiness.get("resource_observation_utc")
        or not readiness.get("execution_window_id")
        or not isinstance(readiness.get("evidence"), list) or not readiness["evidence"]):
        raise ValueError("resource preconditions not attested with actual evidence")
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    root, out = args.data_dir.resolve(), args.out.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    source_names = (*PINS, "run_paired_timing.py", "PROTOCOL.md")
    source_pins = {name: sha((source / name).read_bytes()) for name in source_names}
    plan = schedule(args.round_index)
    save(out / "START.json", {"schema": "hepta.hcsn.paired-ce-timing.v1", "started_utc": started,
        "round": args.round_index, "schedule": plan, "options": asdict(Options()),
        "source_pins": source_pins, "readiness_sha256": args.readiness_sha,
        "readiness": readiness, "data_dir": str(root), "host": platform.node(),
        "platform": platform.platform(), "numpy": np.__version__, "torch": torch.__version__,
        "torch_threads": torch.get_num_threads(), "torch_interop_threads": torch.get_num_interop_threads(),
        "input_pins": {k: {"bytes": v[0], "sha256": v[1]} for k, v in INPUTS.items()},
        "snapshot": snapshot(), "test_access_planned": False, "real_fits_planned": 12,
        "synthetic_warmup_fits_planned": 2})
    with (out / "RESOURCE_READINESS.json").open("xb") as stream:
        stream.write(readiness_raw)
    designs, preparations = {}, []
    for family in ("h48", "h48_q48"):
        designs[family] = prepare(root, family)
        preparations.append(designs[family][-1])
        save(out / (family + ".prepared.json"), designs[family][-1])
    warmup_x = np.column_stack((np.random.default_rng(20261209).normal(size=(32, 4)), np.ones(32)))
    warmup_y = np.arange(32) % 3
    warmup_start = np.zeros((5, 3))
    warmups = []
    for method in ("analytic", "autograd_newton"):
        _, record = timed_solve(warmup_x, warmup_y, warmup_start, .1, method,
                                replace(Options(), max_seconds=30.0))
        record.update(identifier="synthetic_warmup_" + method,
                      design_sha256=sha(warmup_x.astype("<f8").tobytes()),
                      labels_sha256=sha(warmup_y.astype("<i8").tobytes()),
                      real_data_reads=0, real_model_reads=0)
        warmups.append(record)
        save(out / (record["identifier"] + ".json"), record)
    warmups_pass = all(r["status"] == "converged" and r["gradient_gate"] for r in warmups)
    fits = []
    if warmups_pass:
        for item in plan:
            design, labels, start, mean, sd, prepared = designs[item["family"]]
            save(out / (item["identifier"] + ".start.json"), {**item, "started_utc": utc(),
                "parent_start_sha256": prepared["parent_start_sha256"],
                "design_sha256": prepared["design_sha256"]})
            theta, record = timed_solve(design, labels, start, item["lambda"], item["method"], Options())
            materialize_wall, materialize_cpu = time.perf_counter(), time.process_time()
            head = write_head(out, item["identifier"], theta, mean, sd)
            materialize_cpu, materialize_wall = time.process_time() - materialize_cpu, time.perf_counter() - materialize_wall
            record.update(**item, actual_head=head, materialization_cpu_seconds=materialize_cpu,
                          materialization_wall_seconds=materialize_wall)
            fits.append(record)
            save(out / (item["identifier"] + ".result.json"), record)
            print(json.dumps({"identifier": item["identifier"], "status": record["status"],
                "gradient_max": record.get("gradient_max"), "cpu_seconds": record["timed_cpu_seconds"],
                "wall_seconds": record["timed_wall_seconds"]}), flush=True)
    for relative in INPUTS:
        load_pinned(root, relative)
    result = {"schema": "hepta.hcsn.paired-ce-timing.result.v1", "round": args.round_index,
        "status": "all_attempts_terminated" if len(fits) == 12 else "blocked_by_synthetic_warmup",
        "real_fits_planned": 12, "real_fits_terminated": len(fits),
        "real_fits_converged": sum(r["status"] == "converged" and r["gradient_gate"] for r in fits),
        "warmups": warmups, "fits": fits, "preparations": preparations,
        "started_utc": started, "finished_utc": utc(), "snapshot": snapshot(),
        "main_cpu_seconds": time.process_time() - main_cpu,
        "main_wall_seconds": time.perf_counter() - main_wall,
        "source_pins": source_pins, "readiness_sha256": args.readiness_sha,
        "test_bytes_read": 0, "validation_rows_scored": 0, "new_model_forward_calls": 0,
        "calibrations": 0, "encoder_backward_calls": 0}
    save(out / "RESULT.json", result)
    seal = {"created_unix_ns": time.time_ns(), "files": [
        {"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
        for p in sorted(out.iterdir()) if p.is_file()]}
    save(out / "SEALED.json", seal)
    print(json.dumps({"round": args.round_index, "status": result["status"],
                      "real_fits_terminated": len(fits), "out": str(out)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--describe-schedule", action="store_true")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--readiness-json", type=Path)
    parser.add_argument("--readiness-sha")
    parser.add_argument("--round-index", type=int, choices=range(4))
    args = parser.parse_args()
    if args.describe_schedule:
        print(json.dumps([x for r in range(4) for x in schedule(r)], indent=2))
    else:
        for field in ("data_dir", "out", "readiness_json", "readiness_sha", "round_index"):
            if getattr(args, field) is None:
                parser.error("--" + field.replace("_", "-") + " is required")
        run(args)
