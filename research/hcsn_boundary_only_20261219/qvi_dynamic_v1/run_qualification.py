"""Bounded controller for all predeclared fresh dynamic-QVI seeds.

No seed is retried or omitted after an unsuccessful scientific result. Every
subprocess log and result is retained; the output directory is create-only.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time


def write_json(path, obj):
    with path.open("x") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--execution-route", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / "PROTOCOL.json").read_text())
    frozen = json.loads(args.source_manifest.read_text())
    if args.archive.exists():
        raise FileExistsError(args.archive)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "published_source_manifest.json").write_bytes(args.source_manifest.read_bytes())
    (args.output / "controller_source.py").write_bytes(Path(__file__).read_bytes())
    write_json(args.output / "controller_start.json", {
        "protocol": protocol, "execution_route": args.execution_route,
        "provider_receipt_required_separately": True,
        "source_commit": frozen["source_commit"], "python": sys.version,
        "platform": platform.platform(), "cpu_count": os.cpu_count(),
        "thread_settings": {key: os.environ.get(key) for key in
                            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "controller_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "per_seed_timeout_seconds": 540, "seed_retry_policy": "never",
    })
    results = []
    for seed in protocol["qualification_seeds"]:
        stdout_path = args.output / f"seed_{seed}.stdout"
        stderr_path = args.output / f"seed_{seed}.stderr"
        command = [sys.executable, str(here / "run_training.py"), "--mode", "qualification",
                   "--seed", str(seed), "--source-manifest", str(args.source_manifest.resolve()),
                   "--output", str((args.output / f"seed_{seed}").resolve())]
        clock = time.perf_counter()
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            try:
                proc = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=540)
                status, code = "returned", proc.returncode
            except subprocess.TimeoutExpired:
                status, code = "timed_out", None
        item = {"seed": seed, "status": status, "exit_code": code,
                "process_wall_seconds": time.perf_counter() - clock}
        result_path = args.output / f"seed_{seed}" / "summary.json"
        if result_path.is_file():
            result = json.loads(result_path.read_text())
            selected = result["attempts"][result["selected_attempt"]]
            item.update({"scientific_pass": result["passed"],
                         "selected_attempt": result["selected_attempt"],
                         "train_loss": selected["train_loss"], "heldout_loss": selected["heldout_loss"],
                         "science_and_persistence_seconds": result["science_and_persistence_seconds"]})
        else:
            item["scientific_pass"] = False
        write_json(args.output / f"seed_{seed}.execution.json", item)
        results.append(item)
        print(json.dumps(item), flush=True)
    summary = {"schema": "hcsn.dynamic-qvi.qualification-controller.v1",
               "execution_route": args.execution_route, "source_commit": frozen["source_commit"],
               "seeds": results, "all_passed": all(x["scientific_pass"] and x["exit_code"] == 0 for x in results),
               "controller_science_seconds": time.perf_counter() - started,
               "source_setup_count_note": "Per seed: add 3 fixture inverse calls and their 3 scalar forward roundtrips to stored trajectory-only counters; all times already include setup."}
    write_json(args.output / "QUALIFICATION_SUMMARY.json", summary)
    files = []
    for path in sorted(args.output.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            files.append({"path": str(path.relative_to(args.output)), "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
    write_json(args.output / "FILES.json", {"files": files})
    with tarfile.open(args.archive, "x:gz") as archive:
        for path in sorted(args.output.rglob("*")):
            if path.is_file():
                archive.add(path, arcname=str(path.relative_to(args.output)), recursive=False)
    print(json.dumps({"archive": args.archive.name, "bytes": args.archive.stat().st_size,
                      "sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest(),
                      "controller_total_seconds": time.perf_counter() - started,
                      "all_passed": summary["all_passed"]}), flush=True)


if __name__ == "__main__":
    main()
