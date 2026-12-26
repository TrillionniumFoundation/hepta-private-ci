"""Fixed synthetic comparison of original F64, single-pair, and true gate33."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import time
import traceback
from unittest.mock import patch


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def functional_checks(reference, scalar_native, batch_native, records):
    import numpy as np
    from batch_prefilter import BatchConservativePrefilter
    from prefilter import ConservativePrefilter
    from synthetic import fixture, same_words

    def check(name, passed):
        records.append({"name": name, "passed": bool(passed)})
        if not passed:
            raise AssertionError(name)

    for cells in (1, 2, 33):
        for rows in (1, 8, 64):
            field, protected = fixture(reference, cells)
            scalar = ConservativePrefilter(field, protected, scalar_native)
            batch = BatchConservativePrefilter(field, protected, batch_native)
            hidden = np.full((rows, 128), -4., np.float32)
            logits = np.zeros((rows, 128), np.float32)[:, ::2]
            expected = field.apply(hidden, logits)[0]
            one, many = scalar.apply_logits(hidden, logits), batch.apply_logits(hidden, logits)
            check(f"outside_{cells}_cells_{rows}_rows", same_words(expected, one) and
                  same_words(expected, many) and one is logits and many is logits and
                  scalar.stats["native_calls"] == cells*rows and batch.stats["native_calls"] == rows and
                  scalar.metadata["thresholds"] == batch.metadata["thresholds"])
        for selected in (0, cells-1):
            field, protected = fixture(reference, cells)
            batch = BatchConservativePrefilter(field, protected, batch_native)
            hidden = field.centers[selected:selected+1].astype(np.float32)
            logits = np.zeros((1, 64), np.float32)
            check(f"active_first_last_{cells}_{selected}",
                  same_words(field.apply(hidden, logits)[0], batch.apply_logits(hidden, logits)) and
                  batch.stats["fallback_calls"] == 1 and batch.stats["native_calls"] == 1)
    for offset in (np.nextafter(np.float32(1), np.float32(0)), np.float32(1),
                   np.nextafter(np.float32(1), np.float32(2))):
        field, protected = fixture(reference, cells=1, radius2=1.)
        batch = BatchConservativePrefilter(field, protected, batch_native)
        h = field.centers.astype(np.float32)
        h[0, 1] = offset
        logits = np.zeros((1, 64), np.float32)
        check("strict_radius_neighbor_"+str(float(offset)),
              same_words(field.apply(h, logits)[0], batch.apply_logits(h, logits)) and
              batch.stats["fallback_calls"] == 1)
    for corruption in ("last_high_byte", "truncated_record", "wrong_count"):
        field, protected = fixture(reference)
        batch = BatchConservativePrefilter(field, protected, batch_native)
        data = bytearray(batch.center_bytes[0])
        if corruption == "last_high_byte":
            data[32*264+263] |= 128
        elif corruption == "truncated_record":
            data = data[:-1]
        else:
            batch.thresholds = (34,)
        batch.center_bytes = (bytes(data),)
        h, logits = np.full((1, 128), -4., np.float32), np.zeros((1, 64), np.float32)
        check("fault_injection_"+corruption,
              same_words(field.apply(h, logits)[0], batch.apply_logits(h, logits)) and
              batch.stats["fallback_calls"] == 1 and batch.stats["native_errors"] == 1)
    for status in (1 << 32, 2 << 32, RuntimeError("injected batch native call error")):
        field, protected = fixture(reference)
        batch = BatchConservativePrefilter(field, protected, batch_native)
        h, logits = np.full((1, 128), -4., np.float32), np.zeros((1, 64), np.float32)
        kwargs = {"side_effect": status} if isinstance(status, Exception) else {"return_value": status}
        with patch.object(batch_native, "evaluate", **kwargs):
            out = batch.apply_logits(h, logits)
        check("native_error_"+str(type(status).__name__)+str(len(records)),
              same_words(field.apply(h, logits)[0], out) and batch.stats["fallback_calls"] == 1)
    field, protected = fixture(reference, cells=1)
    batch = BatchConservativePrefilter(field, protected, batch_native)
    field.radii2[0] = 16.
    h, logits = np.zeros((1, 128), np.float32), np.zeros((1, 64), np.float32)
    h[0, 0] = 4.
    check("changed_field_uses_original_correction",
          same_words(field.apply(h, logits)[0], batch.apply_logits(h, logits)) and
          batch.stats["native_calls"] == 0 and batch.stats["fallback_calls"] == 1)
    for invalid in ("nan_hidden", "nan_logits", "f64_hidden", "quantization_range"):
        field, protected = fixture(reference)
        batch = BatchConservativePrefilter(field, protected, batch_native)
        h, logits = np.full((1, 128), -4., np.float32), np.zeros((1, 64), np.float32)
        if invalid == "nan_hidden":
            h[0, 0] = np.nan
        elif invalid == "nan_logits":
            logits[0, 0] = np.nan
        elif invalid == "f64_hidden":
            h = h.astype(np.float64)
        else:
            h[0, 0] = np.finfo(np.float32).max
        errors, outputs = [], []
        for call in (lambda: field.apply(h, logits)[0], lambda: batch.apply_logits(h, logits)):
            try:
                outputs.append(call())
                errors.append(None)
            except Exception as error:
                errors.append((type(error).__name__, str(error)))
        check(invalid, errors[0] == errors[1] and
              (errors[0] is not None or same_words(outputs[0], outputs[1])) and
              batch.stats["native_calls"] == 0 and batch.stats["fallback_calls"] == 1)
    for scale in (np.finfo(np.float32).max, np.array([1], np.uint32).view(np.float32)[0]):
        center = np.zeros((1, 128), np.float32)
        center[0, 0] = scale
        field = reference.LocalParameterField(center, [float(scale)**2/4], [0], [2.])
        batch = BatchConservativePrefilter(field, -center, batch_native)
        logits = np.zeros((1, 64), np.float32)
        check("large_or_subnormal_"+str(float(scale)),
              same_words(field.apply(-center, logits)[0], batch.apply_logits(-center, logits)) and
              batch.stats["fast_returns"] == 1)
    rng = np.random.default_rng(20261221)
    field, protected = fixture(reference)
    scalar = ConservativePrefilter(field, protected, scalar_native)
    batch = BatchConservativePrefilter(field, protected, batch_native)
    for index in range(64):
        if index % 2:
            h = rng.uniform(-7.5, 7.5, (1, 128)).astype(np.float32)
        else:
            direction = rng.normal(size=128)
            direction /= np.linalg.norm(direction)
            distance = np.sqrt(field.radii2[0])*(1.+(-1 if index % 4 else 1)*2.**-22)
            h = (field.centers[index % 33]+distance*direction).astype(np.float32)[None, :]
        logits = rng.normal(size=(1, 64)).astype(np.float32)
        expected = field.apply(h, logits)[0]
        if not (same_words(expected, scalar.apply_logits(h, logits)) and
                same_words(expected, batch.apply_logits(h, logits))):
            check("fixed_random_radial_"+str(index), False)
    check("64_fixed_random_radial_comparisons", batch.stats["fast_returns"] == 32 and
          batch.stats["fallback_calls"] == 32)


def benchmark(reference, scalar_native, batch_native, deadline):
    import numpy as np
    from batch_prefilter import BatchConservativePrefilter
    from prefilter import ConservativePrefilter
    from synthetic import fixture, same_words

    rng = np.random.default_rng(20261221)
    records = []
    for rows in (1, 8, 64):
        for mode in ("all_outside", "first_cell_requires_f64"):
            field, protected = fixture(reference)
            scalar = ConservativePrefilter(field, protected, scalar_native)
            batch = BatchConservativePrefilter(field, protected, batch_native)
            hidden = np.full((rows, 128), -4., np.float32)
            if mode == "first_cell_requires_f64":
                hidden[0] = field.centers[0]
            logits = rng.normal(size=(rows, 64)).astype(np.float32)
            data_hash = hashlib.sha256(hidden.tobytes()+logits.tobytes()).hexdigest()
            calls = {"reference": lambda: field.apply(hidden, logits)[0],
                     "single_pair": lambda: scalar.apply_logits(hidden, logits),
                     "batch33": lambda: batch.apply_logits(hidden, logits)}
            expected = calls["reference"]()
            for name in ("single_pair", "batch33"):
                if not same_words(expected, calls[name]()):
                    raise AssertionError("warmup differs: "+name)
            timings = {name: [] for name in calls}
            names = list(calls)
            for round_index in range(3):
                order = names[round_index:]+names[:round_index]
                for name in order:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("fixed batch comparison deadline")
                    started = time.perf_counter()
                    for _ in range(10):
                        value = calls[name]()
                    timings[name].append((time.perf_counter()-started)/10)
                    if not same_words(expected, value):
                        raise AssertionError("measured result differs: "+name)
            if hashlib.sha256(hidden.tobytes()+logits.tobytes()).hexdigest() != data_hash:
                raise AssertionError("synthetic input mutated")
            medians = {name: statistics.median(values) for name, values in timings.items()}
            records.append({"rows": rows, "cells": 33, "width": 128, "logit_columns": 64,
                            "mode": mode, "warmups_each": 1, "rounds": 3,
                            "calls_per_round_each": 10, "synthetic_input_sha256": data_hash,
                            "per_call_samples_seconds": timings, "median_per_call_seconds": medians,
                            "batch_over_single_pair": medians["batch33"]/medians["single_pair"],
                            "batch_over_reference": medians["batch33"]/medians["reference"],
                            "single_pair_stats": scalar.stats, "batch33_stats": batch.stats,
                            "prepare_wall_seconds": {"single_pair": scalar.prepare_wall_seconds,
                                                     "batch33": batch.prepare_wall_seconds},
                            "exact_logit_words_equal": True})
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--field-source", type=Path, required=True)
    parser.add_argument("--scalar-artifact", type=Path, required=True)
    parser.add_argument("--batch-artifact", type=Path, required=True)
    parser.add_argument("--batch-qualification", type=Path, required=True)
    parser.add_argument("--expected-qualification-sha256", required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    report = {"schema": "pft.hia-gate33.synthetic-comparison.v1", "completed": False,
              "passed": False, "model_calls": 0, "real_panel_reads": 0,
              "candidate_file_reads": 0, "automatic_retries": 0,
              "old_sources_or_results_modified": False, "functional": [],
              "max_internal_seconds": 60, "benchmark_scope": "Synthetic 64-column component; no inference or training speed claim"}
    scalar_native = batch_native = None
    try:
        source_dir = Path(__file__).resolve().parent
        manifest_path = source_dir/"SOURCE_MANIFEST.json"
        manifest_id = identity(manifest_path)
        if manifest_id["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("batch source manifest mismatch")
        manifest = json.loads(manifest_path.read_text())
        for name, expected in manifest["files"].items():
            if identity(source_dir/name) != expected:
                raise ValueError("batch source mismatch: "+name)
        qualification_id = identity(args.batch_qualification)
        if qualification_id["sha256"] != args.expected_qualification_sha256:
            raise ValueError("qualification identity mismatch")
        qualification = json.loads(args.batch_qualification.read_text())
        if (qualification["passed"] is not True or qualification["source_manifest"] != manifest_id
                or qualification["source"] != identity(source_dir/"gate33.hepta")
                or qualification["exported_functions"] != ["pft_gate33"]
                or qualification["build_claims"]["direct_machine_code"] is not True
                or qualification["build_claims"]["fallback_used"] is not False):
            raise ValueError("batch qualification admission rejected")
        report.update(source_manifest=manifest_id, sources=manifest["files"],
                      batch_qualification=qualification_id)
        from batch_prefilter import BatchNativeGate33
        from prefilter import NativeGate128
        from synthetic import load_reference
        import numpy as np
        import scipy
        from threadpoolctl import threadpool_info
        pools = [{k: item.get(k) for k in ("user_api", "internal_api", "num_threads", "version", "architecture")}
                 for item in threadpool_info()]
        env = {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
        report["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                                 "scipy": scipy.__version__, "platform": platform.platform(),
                                 "threadpools": pools, "thread_environment": env}
        if (platform.python_version() != "3.12.3" or np.__version__ != "2.3.5"
                or scipy.__version__ != "1.17.0" or any(x["num_threads"] != 1 for x in pools)
                or any(value != "1" for value in env.values())):
            raise ValueError("predeclared one-thread package profile mismatch")
        reference = load_reference(args.field_source)
        scalar_native = NativeGate128(args.scalar_artifact)
        batch_native = BatchNativeGate33(args.batch_artifact, qualification["artifact"]["sha256"])
        if (scalar_native.function is None or batch_native.function is None
                or not scalar_native.arithmetic_ok() or not batch_native.arithmetic_ok()):
            raise RuntimeError("qualified native/arithmetic profile unavailable")
        if identity(args.batch_artifact) != qualification["artifact"]:
            raise ValueError("batch artifact differs from qualification")
        report.update(scalar_artifact=identity(args.scalar_artifact),
                      batch_artifact=identity(args.batch_artifact), field_source=identity(args.field_source))
        functional_checks(reference, scalar_native, batch_native, report["functional"])
        report["benchmark"] = benchmark(reference, scalar_native, batch_native, started+60)
        report["native_evaluate_calls"] = {
            "single_pair_started": scalar_native.calls_started,
            "single_pair_completed": scalar_native.calls_completed,
            "batch33_started": batch_native.calls_started,
            "batch33_completed": batch_native.calls_completed}
        report["completed"] = report["passed"] = True
    except Exception as error:
        report.update(error_type=type(error).__name__, error=str(error))
        (args.output/"FAILURE.txt").write_text(traceback.format_exc())
    finally:
        if scalar_native is not None:
            scalar_native.close()
        if batch_native is not None:
            batch_native.close()
        report["functional_checks"] = len(report["functional"])
        report["wall_seconds"] = time.monotonic()-started
        report["cpu_seconds"] = time.process_time()-cpu_started
        report["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["wall_budget_exceeded"] = report["wall_seconds"] > 60
        if report["wall_budget_exceeded"]:
            report["passed"] = False
        temp = args.output/"RESULTS.tmp"
        temp.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
        temp.replace(args.output/"RESULTS.json")
    print(json.dumps({k: report.get(k) for k in ("completed", "passed", "error", "functional_checks",
                                                "wall_seconds", "cpu_seconds", "model_calls", "real_panel_reads")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
