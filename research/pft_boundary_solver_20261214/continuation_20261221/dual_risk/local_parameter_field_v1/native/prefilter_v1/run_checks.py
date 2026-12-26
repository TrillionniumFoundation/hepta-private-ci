"""Bounded synthetic functional check and component timing; never loads a model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import sys
import time
import traceback


def identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def benchmark(reference, native, deadline):
    import numpy as np
    from prefilter import ConservativePrefilter
    from synthetic import fixture, same_words

    rng = np.random.default_rng(20261221)
    records = []
    for rows in (1, 8, 64):
        for mode in ("all_outside", "first_cell_requires_f64"):
            if time.monotonic() >= deadline:
                raise TimeoutError("synthetic benchmark deadline")
            field, protected = fixture(reference)
            wrapper = ConservativePrefilter(field, protected, native)
            if wrapper.disabled_reason is not None:
                raise ValueError(wrapper.disabled_reason)
            hidden = np.full((rows, 128), -4., np.float32)
            if mode == "first_cell_requires_f64":
                hidden[0] = field.centers[0]
            logits = rng.normal(size=(rows, 64)).astype(np.float32)
            data_hash = hashlib.sha256(hidden.tobytes()+logits.tobytes()).hexdigest()
            expected = field.apply(hidden, logits)[0]
            actual = wrapper.apply_logits(hidden, logits)  # one checked warmup
            if not same_words(expected, actual):
                raise AssertionError("synthetic warmup differs")
            times = {"reference": [], "prefilter": []}
            for round_index in range(3):
                order = ("reference", "prefilter") if round_index % 2 == 0 else ("prefilter", "reference")
                for implementation in order:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("synthetic benchmark deadline")
                    started = time.perf_counter()
                    for _ in range(10):
                        if implementation == "reference":
                            result = field.apply(hidden, logits)[0]
                        else:
                            result = wrapper.apply_logits(hidden, logits)
                    times[implementation].append((time.perf_counter()-started)/10)
                    if not same_words(expected, result):
                        raise AssertionError("synthetic measured result differs")
            if hashlib.sha256(hidden.tobytes()+logits.tobytes()).hexdigest() != data_hash:
                raise AssertionError("synthetic input changed")
            medians = {name: statistics.median(samples) for name, samples in times.items()}
            records.append({"rows": rows, "cells": 33, "width": 128, "logit_columns": 64,
                            "mode": mode, "warmups_each": 1, "rounds": 3,
                            "calls_per_round_each": 10, "synthetic_input_sha256": data_hash,
                            "per_call_samples_seconds": times,
                            "median_per_call_seconds": medians,
                            "prefilter_over_reference_ratio": medians["prefilter"]/medians["reference"],
                            "prepare_wall_seconds": wrapper.prepare_wall_seconds,
                            "prefilter_stats_including_warmup": wrapper.stats,
                            "exact_logit_words_equal": True})
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-artifact", type=Path, required=True)
    parser.add_argument("--field-source", type=Path, required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    report = {"schema": "pft.hia-prefilter.synthetic-check.v1", "completed": False,
              "passed": False, "model_calls": 0, "candidate_file_reads": 0,
              "real_panel_reads": 0, "new_model_or_quality_samples": 0,
              "native_recompilations": 0, "benchmark_scope": "Synthetic component only; no model inference or training speed claim",
              "max_internal_seconds": 60, "automatic_retries": 0}
    native = None
    try:
        source_dir = Path(__file__).resolve().parent
        manifest_path = source_dir/"SOURCE_MANIFEST.json"
        manifest_id = identity(manifest_path)
        if manifest_id["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("source manifest identity mismatch")
        manifest = json.loads(manifest_path.read_text())
        for name, expected in manifest["files"].items():
            if identity(source_dir/name) != expected:
                raise ValueError("source identity mismatch: "+name)
        report["source_manifest"] = manifest_id
        report["sources"] = manifest["files"]
        import numpy as np
        import scipy
        from threadpoolctl import threadpool_info
        from prefilter import NativeGate128
        from synthetic import load_reference
        from test_prefilter import run_suite
        pools = [{k: item.get(k) for k in ("user_api", "internal_api", "num_threads", "version", "architecture")}
                 for item in threadpool_info()]
        report["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                                 "scipy": scipy.__version__, "platform": platform.platform(),
                                 "machine": platform.machine(), "threadpools": pools,
                                 "thread_environment": {k: os.environ.get(k) for k in
                                    ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
        if (platform.python_version() != "3.12.3" or np.__version__ != "2.3.5"
                or scipy.__version__ != "1.17.0" or any(p["num_threads"] != 1 for p in pools)
                or any(value != "1" for value in report["environment"]["thread_environment"].values())):
            raise ValueError("predeclared single-thread ROG package profile mismatch")
        reference = load_reference(args.field_source)
        native = NativeGate128(args.native_artifact)
        report["native_artifact"] = identity(args.native_artifact)
        report["field_source"] = identity(args.field_source)
        report["native_load_wall_seconds"] = native.load_wall_seconds
        if native.function is None or not native.arithmetic_ok():
            raise RuntimeError("qualified native/arithmetic profile unavailable: "+str(native.error))
        functional = run_suite(reference, native)
        (args.output/"FUNCTIONAL_LOG.txt").write_text(functional.pop("log"))
        report["functional"] = functional
        if not functional["passed"]:
            raise AssertionError("functional comparisons failed; benchmark not run")
        report["benchmark"] = benchmark(reference, native, start_wall+60)
        report["native_evaluate_calls_started"] = native.calls_started
        report["native_evaluate_calls_completed"] = native.calls_completed
        report["additional_direct_abi_calls"] = 12
        report["completed"] = True
        report["passed"] = True
    except Exception as error:
        report["error_type"], report["error"] = type(error).__name__, str(error)
        (args.output/"FAILURE.txt").write_text(traceback.format_exc())
    finally:
        if native is not None:
            native.close()
        report["wall_seconds"] = time.monotonic()-start_wall
        report["cpu_seconds"] = time.process_time()-start_cpu
        report["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["wall_budget_exceeded"] = report["wall_seconds"] > 60
        if report["wall_budget_exceeded"]:
            report["passed"] = False
        temp = args.output/"RESULTS.tmp"
        temp.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
        temp.replace(args.output/"RESULTS.json")
    print(json.dumps({k: report.get(k) for k in ("completed", "passed", "error", "wall_seconds",
                                                "cpu_seconds", "model_calls", "real_panel_reads")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
