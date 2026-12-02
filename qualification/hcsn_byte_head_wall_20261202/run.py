"""Frozen, sequential, single-thread driver; keeps fit processes for sealed scoring."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import selectors
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "hcsn_boundary_telemetry_20261201" / "byte_lm"
SEEDS = (25013, 25031, 25057)
METHODS = ("mm", "adam", "lbfgs")
CORPUS = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
RESERVE_KIB = 8 * 1024 * 1024


def available_memory():
    return next(int(r.split()[1]) for r in Path("/proc/meminfo").read_text().splitlines()
                if r.startswith("MemAvailable:"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def line(process, timeout):
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    try:
        if not selector.select(timeout):
            raise TimeoutError("worker did not produce its phase record")
        value = process.stdout.readline()
        if not value:
            raise RuntimeError(f"worker exited before phase record: {process.poll()}")
        return json.loads(value)
    finally:
        selector.close()


def inputs():
    relative = ["adapter.py", "language.py", "experiment.py", "cell.cpp", "EDIT_PROTOCOL.md"]
    paths = [SOURCE / name for name in relative]
    paths += [SOURCE.parent / "finite_link.py", SOURCE.parent / "sensors" / "models.py",
              HERE.parent / "hcsn_stopped_voltage_20261201" / "deep-native-direct" / "native_contract.py"]
    for seed in SEEDS:
        paths += [SOURCE / "runs" / f"{seed}-native-phase.json",
                  SOURCE / "states" / f"{seed}-native-phase-s512.npz"]
    paths += [HERE / name for name in ("PROTOCOL.md", "worker.py", "run.py", "analyze.py")]
    return {str(p.relative_to(HERE.parent)): sha(p) for p in paths}


def schedule(seed_index):
    rows = []
    for mode_index, mode in enumerate(("cold", "resident")):
        budgets = (5., 10., 16.) if mode == "cold" else (.5, 2., 8.)
        for case_index, budget in enumerate(budgets):
            shift = (seed_index + mode_index + case_index) % len(METHODS)
            order = METHODS[shift:] + METHODS[:shift]
            for method in order:
                rows.append({"mode": mode, "method": method,
                             "case": "quality" if case_index == 2 else "budget", "budget": budget})
    return rows


def main(args):
    started = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if args.corpus.stat().st_size != 1115394 or sha(args.corpus) != CORPUS:
        raise ValueError("corpus does not match the original pinned bytes")
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", PYTHONHASHSEED="0", CUDA_VISIBLE_DEVICES="")
    frozen = {"frozen_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "study": "development replication", "source_commit": "e14631a1abba66434739007e3de8526462eb7e8f",
              "source_sha256": inputs(), "corpus_sha256": sha(args.corpus),
              "python": sys.executable, "platform": platform.platform(), "cpu": args.cpu,
              "schedule": {str(seed): schedule(i) for i, seed in enumerate(SEEDS)},
              "initial_load": os.getloadavg(),
              "cpu_model": next((r.split(":", 1)[1].strip() for r in Path("/proc/cpuinfo").read_text().splitlines()
                                  if r.startswith("model name")), None),
              "memory_kib": int(next(r.split()[1] for r in Path("/proc/meminfo").read_text().splitlines()
                                     if r.startswith("MemTotal:"))),
              "unmeasured_costs": ["corpus acquisition", "source transfer", "energy", "editor discovery",
                                   "current-machine parent pretraining", "cross-domain retention",
                                   "sequential edits", "distributed publication"]}
    write(args.output / "freeze.json", frozen)
    compile_start = time.perf_counter()
    library = args.output / "byte-cell.so"
    compilation = subprocess.run(["c++", "-O3", "-std=c++17", "-fPIC", "-shared", str(SOURCE / "cell.cpp"),
                                  "-o", str(library)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    write(args.output / "compile.json", {"seconds": time.perf_counter() - compile_start,
          "exit_code": compilation.returncode, "stdout": compilation.stdout, "stderr": compilation.stderr,
          "compiler": subprocess.check_output(["c++", "--version"], text=True).splitlines()[0],
          "library_sha256": sha(library) if library.exists() else None})
    compilation.check_returncode()
    common = ["--corpus", str(args.corpus), "--library", str(library), "--cpu", str(args.cpu)]
    preflights = []
    for seed in SEEDS:
        t = time.perf_counter()
        check = subprocess.run([sys.executable, str(HERE / "worker.py"), "preflight", *common,
                                "--seed", str(seed), "--output", str(args.output)],
                               env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=90)
        data = {"exit_code": check.returncode, "elapsed": time.perf_counter() - t,
                "stderr": check.stderr, "stdout": check.stdout}
        if check.returncode == 0:
            data["check"] = json.loads(check.stdout)
        write(args.output / f"preflight-{seed}.json", data)
        if check.returncode or not data["check"]["pass"]:
            raise RuntimeError(f"preflight failed for seed {seed}")
        preflights.append(data["check"])
    worker_reserve = int(1.25 * max(p["peak_rss_kib"] for p in preflights)) + 128 * 1024
    memory_plan = {"available_kib": available_memory(), "worker_reserve_kib": worker_reserve,
                   "retained_workers": 18, "minimum_remaining_kib": RESERVE_KIB}
    memory_plan["admitted"] = memory_plan["available_kib"] > 18 * worker_reserve + RESERVE_KIB
    write(args.output / "memory_plan.json", memory_plan)
    if not memory_plan["admitted"]:
        raise RuntimeError("retained-worker memory admission failed before fitting")
    print("Frozen source and three real-parent preflights passed; no fitted outcome read.", flush=True)

    completed = []
    for seed in SEEDS:
        directory = args.output / str(seed)
        directory.mkdir()
        live = []
        candidates = {}
        failures = []
        identities = None
        try:
            for index, spec in enumerate(frozen["schedule"][str(seed)]):
                if available_memory() <= worker_reserve + RESERVE_KIB:
                    raise RuntimeError("memory reserve lost before next worker")
                tag = f'{index:02d}-{spec["mode"]}-{spec["method"]}-{spec["case"]}-{spec["budget"]:g}'
                target = directory / tag
                target.mkdir()
                stderr = (target / "stderr.log").open("w")
                launched = time.perf_counter()
                command = [sys.executable, str(HERE / "worker.py"), "fit", *common,
                           "--seed", str(seed), "--output", str(target), "--started", str(launched)]
                for key, value in spec.items():
                    command += ["--" + key, str(value)]
                process = subprocess.Popen(command, env=env, stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=stderr, text=True, bufsize=1)
                state = {"process": process, "stderr": stderr, "target": target, "launched": launched}
                live.append(state)
                try:
                    phase = line(process, 120)
                    if phase["phase"] != "fit":
                        raise RuntimeError("unexpected worker phase")
                    fit = json.loads((target / "fit.json").read_text())
                    if fit["ready_memory"]["available_kib"] < RESERVE_KIB or fit["ready_memory"]["self_swap_kib"]:
                        raise RuntimeError("memory reserve or worker swap check failed")
                    if identities is None:
                        identities = fit["arrays_sha256"]
                    if fit["arrays_sha256"] != identities:
                        raise RuntimeError("same-seed numerical input arrays differ")
                    candidates[tag] = phase["candidate_sha256"]
                    state["fit"] = fit
                    write(target / "launch.json", {"observed_candidate_ready_seconds": time.perf_counter() - launched})
                except Exception as error:
                    failures.append({"tag": tag, "error": repr(error)})
                    write(target / "failure.json", failures[-1])
                    process.stdin.close()
                    process.wait(timeout=30)
            if inputs() != frozen["source_sha256"]:
                raise RuntimeError("source changed after freeze")
            write(directory / "seal.json", {"candidates": candidates, "failures": failures,
                  "source_freeze_sha256": sha(args.output / "freeze.json"),
                  "sealed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            print(f"seed {seed}: {len(candidates)}/18 candidates sealed; failures={len(failures)}", flush=True)
            for state in live:
                process, target = state["process"], state["target"]
                if "fit" not in state:
                    continue
                process.stdin.write("score\n")
                process.stdin.flush()
                try:
                    phase = line(process, 120)
                    if phase["phase"] != "scored":
                        raise RuntimeError("unexpected scoring phase")
                    code = process.wait(timeout=30)
                    if code:
                        raise RuntimeError(f"scorer exited {code}")
                    replay_start = time.perf_counter()
                    replay = subprocess.run([sys.executable, str(HERE / "worker.py"), "replay", *common,
                                             "--seed", str(seed), "--output", str(target)],
                                            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                            text=True, timeout=90)
                    replay_record = {"cold_process_seconds": time.perf_counter() - replay_start,
                                     "exit_code": replay.returncode, "stderr": replay.stderr,
                                     "stdout": replay.stdout}
                    if replay.returncode == 0:
                        replay_record["result"] = json.loads(replay.stdout)
                    write(target / "replay.json", replay_record)
                    completed.append(str(target.relative_to(args.output)))
                except Exception as error:
                    write(target / "score_failure.json", {"error": repr(error)})
                state["stderr"].close()
            print(f"seed {seed}: scoring and independent cold replays recorded", flush=True)
        finally:
            for state in live:
                process = state["process"]
                if process.poll() is None:
                    process.stdin.close()
                    try:
                        process.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=30)
                state["stderr"].close()
    write(args.output / "campaign.json", {"elapsed_seconds": time.perf_counter() - started,
          "completed": completed, "count": len(completed), "expected": 54,
          "final_load": os.getloadavg(), "sources_unchanged": inputs() == frozen["source_sha256"]})
    subprocess.run([sys.executable, str(HERE / "analyze.py"), str(args.output)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    main(parser.parse_args())
