"""Frozen forward-only numerical qualification; no labels, fitting or selection."""
import argparse
import cProfile
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile
import numpy as np

from inputs import fingerprints, load_context
from records import (ArrayStore, array_trace_arrays, batch_arrays, compare_arrays,
                     immutable_arrays, returned_arrays, scalar_trace_arrays, sha)


def channel_points(cell):
    b, h = cell.boundary, cell.model.upper
    cut = b+.01/max(cell.scalar.p, -cell.scalar.n)
    extra = [-np.finfo(np.float64).max, np.finfo(np.float64).max, b-1, h+1,
        np.nextafter(b, -np.inf), b, np.nextafter(b, np.inf),
        np.nextafter(h, -np.inf), h, np.nextafter(h, np.inf),
        *[b+delta for delta in (1e-15, 1e-12, 1e-9, 1e-6)],
        np.nextafter(cut, -np.inf), cut, np.nextafter(cut, np.inf),
        b+.5*(cut-b), b+2*(cut-b)]
    return np.concatenate((np.linspace(b, h, 257), extra))


def synthetic_initial(cell):
    b, h = cell.boundary, cell.model.upper
    cut = b+.01/max(cell.scalar.p, -cell.scalar.n)
    x = np.array([b-1, b, np.nextafter(b, np.inf), cut,
                  h-.1, h, np.nextafter(h, np.inf), h+1])
    v = np.linspace(-1, 1, 8)
    initial = np.empty((8, 2, 4, 2))
    for row in range(8):
        for layer in range(2):
            initial[row, layer, :, 0] = np.roll(x, row+layer)[:4]
            initial[row, layer, :, 1] = np.roll(v, row+layer)[:4]
    return initial


def synthetic_bodies(context):
    zero = {k: np.zeros(s) for k, s in context.scalar.network.parameter_shapes().items()}
    positive = {k: np.array(a, copy=True) for k, a in zero.items()}
    positive.update(U_1=np.ones((4, 4)), bias_0=np.full(4, 4.), bias_1=np.full(4, 4.))
    checker = {k: np.array(a, copy=True) for k, a in zero.items()}
    checker.update(U_1=(np.indices((4, 4)).sum(axis=0) % 2)*2.-1,
                   bias_0=np.array([-4., 4., -4., 4.]), bias_1=np.array([-4., 4., -4., 4.]))
    return dict(initial_seed_1103=context.models[1103, "phase_fixed", 0][1],
                zero_affine=zero, U1_all_1_bias_all_4=positive,
                U1_checkerboard_pm1_bias_alternating_pm4=checker)


def channel_check(context, store):
    cell = context.scalar.network.cells[0][0]
    points = channel_points(cell)
    calls = dict(reference=lambda: np.asarray([cell.channels(float(x)) for x in points]),
                 candidate=lambda: context.candidate.channels(points))
    convert = {name: lambda a: dict(x=points, channels=a) for name in calls}
    result, outputs = pair_check("channels", calls, convert,
                                 {"trace": context.protocol["tolerances"]["channel"]}, store)
    lower, upper = points <= cell.boundary, points >= cell.model.upper
    inside = ~(lower | upper)
    small = np.zeros(points.shape, bool)
    small[inside] = max(cell.scalar.p, -cell.scalar.n)*(points[inside]-cell.boundary) < .01
    coverage = dict(lower_constant=int(lower.sum()), upper_constant=int(upper.sum()),
                    small_difference=int(small.sum()), ordinary_interior=int((inside & ~small).sum()))
    exact = (len(outputs) == 2 and not result["errors"]
             and all(a.shape == (len(points), 4) for a in outputs.values())
             and np.array_equal(outputs["reference"][lower | upper], outputs["candidate"][lower | upper]))
    result.update(endpoint_constants_exact=bool(exact), branch_counts=coverage, point_count=len(points))
    result["passed"] = result["passed"] and bool(exact) and all(coverage.values())
    return result


def pair_check(case, calls, convert, tolerances, store):
    arrays, outputs, errors = {}, {}, {}
    for name in ("reference", "candidate"):
        try:
            outputs[name] = calls[name]()
            arrays[name] = convert[name](outputs[name])
        except Exception as error:
            errors[name] = dict(type=type(error).__name__, message=str(error))
            arrays[name] = {}
    store.pair(case, arrays["reference"], arrays["candidate"])
    result = compare_arrays(arrays["reference"], arrays["candidate"], tolerances)
    result.update(case=case, errors=errors)
    result["passed"] = result["passed"] and not errors
    return result, outputs


def qualification(context, store):
    tolerance = context.protocol["tolerances"]
    channel = channel_check(context, store)
    real, synthetic = [], []
    for (seed, arm, epoch), (weights, body) in context.models.items():
        for steps in context.protocol["real_inputs"]["steps"]:
            case = f"real/{seed}/{arm}/epoch_{epoch}/steps_{steps}"
            calls = dict(reference=lambda: context.scalar.forward(weights, body, context.x[:32], steps),
                         candidate=lambda: context.candidate.forward(weights, body, context.x[:32], steps))
            converters = dict(reference=lambda b: batch_arrays(b, True), candidate=lambda b: batch_arrays(b, False))
            result, outputs = pair_check(case, calls, converters, tolerance, store)
            if len(outputs) == 2 and not result["errors"]:
                immutable = {name: immutable_arrays(returned_arrays(value, name == "reference"))
                             for name, value in outputs.items()}
                a, b = outputs["reference"], outputs["candidate"]
                work_equal = all(a.work[n] == b.work[n] for n in a.work)
                result.update(immutable=immutable, logical_work_equal=work_equal,
                              reference_work=dict(a.work), candidate_work=dict(b.work))
                result["passed"] &= work_equal and all(v["passed"] for v in immutable.values())
            real.append(result)
    cell = context.scalar.network.cells[0][0]
    initial = synthetic_initial(cell)
    initial_hash = sha(initial.tobytes())
    for name, body in synthetic_bodies(context).items():
        body_hash = {k: sha(v.tobytes()) for k, v in body.items()}
        for steps in context.protocol["synthetic_network"]["steps"]:
            calls = dict(reference=lambda: tuple(context.scalar.network.run(
                np.zeros((steps, 1)), body, tuple(row)) for row in initial),
                candidate=lambda: context.candidate.run(np.zeros((steps, 8, 1)), body, initial))
            result, outputs = pair_check(f"synthetic/{name}/steps_{steps}", calls,
                dict(reference=scalar_trace_arrays, candidate=array_trace_arrays), tolerance, store)
            if len(outputs) == 2 and not result["errors"]:
                a, b = outputs["reference"], outputs["candidate"]
                expected = {k: (v if k == "trainable_parameters" else len(a)*v)
                            for k, v in a[0].work.items()}
                work_equal = all(b.work[k] == v for k, v in expected.items())
                immutability = immutable_arrays(list(array_trace_arrays(b).values())+list(b.parameters.values()))
                signatures = all(t.signature == b.signature for t in a)
                result.update(logical_work_equal=work_equal, immutable=immutability,
                              signatures_equal=signatures, reference_work=expected, candidate_work=dict(b.work))
                result["passed"] &= work_equal and immutability["passed"] and signatures
            unchanged = (sha(initial.tobytes()) == initial_hash
                         and all(sha(body[k].tobytes()) == v for k, v in body_hash.items()))
            result["inputs_and_body_unchanged"] = unchanged
            result["passed"] &= unchanged
            synthetic.append(result)
    invalid = invalid_checks(context)
    unchanged = fingerprints(context) == context.before
    passed = (channel["passed"] and all(r["passed"] for r in real+synthetic+invalid)
              and len(real) == 48 and len(synthetic) == 16 and unchanged)
    return dict(passed=bool(passed), channel=channel, real=real, synthetic=synthetic,
                invalid=invalid, input_identities_unchanged=unchanged,
                scope="Forward-only qualification of the fixed cases; not all-domain IEEE equivalence or VJP qualification.")


def invalid_checks(context):
    weights, body = context.models[1103, "phase_fixed", 0]
    x = context.x[:1]
    cases = [("steps_bool", x, body, True), ("steps_negative", x, body, -1),
             ("steps_65", x, body, 65), ("input_shape", np.zeros((1, 127)), body, 4),
             ("empty_batch", np.zeros((0, 128)), body, 4)]
    for value, label in ((np.nan, "nan"), (np.inf, "inf")):
        bad_x = x.copy(); bad_x[0, 0] = value
        bad_body = dict(body); bad_body["U_1"] = body["U_1"].copy(); bad_body["U_1"][0, 0] = value
        cases += [("input_"+label, bad_x, body, 4), ("body_"+label, x, bad_body, 4)]
    for name, value, index, label in (("U_0", 1., (0, 0), "nonzero_U0"),
            ("U_1", np.nextafter(1., np.inf), (0, 0), "U1_box"),
            ("bias_0", np.nextafter(4., np.inf), (0,), "bias_box")):
        bad = dict(body); bad[name] = body[name].copy(); bad[name][index] = value
        cases.append((label, x, bad, 4))
    bad = dict(body); bad["bias_1"] = np.zeros(3)
    cases.append(("body_shape", x, bad, 4))
    records = []
    for label, inputs, parameters, steps in cases:
        exceptions = {}
        for name, implementation in (("reference", context.scalar), ("candidate", context.candidate)):
            try:
                implementation.forward(weights, parameters, inputs, steps)
            except Exception as error:
                exceptions[name] = type(error).__name__
        records.append(dict(case=label, exceptions=exceptions,
                            passed=exceptions == dict(reference="ValueError", candidate="ValueError")))
    for label, inputs, initial in (("initial_shape", np.zeros((1, 1, 1)), np.zeros((1, 2, 4, 1))),
            ("initial_nan", np.zeros((1, 1, 1)), np.full((1, 2, 4, 2), np.nan)),
            ("external_input_shape", np.zeros((1, 1, 2)), np.zeros((1, 2, 4, 2)))):
        exceptions = {}
        calls = dict(reference=lambda: context.scalar.network.run(inputs[:, 0], body, tuple(initial[0])),
                     candidate=lambda: context.candidate.run(inputs, body, initial))
        for name, call in calls.items():
            try:
                call()
            except Exception as error:
                exceptions[name] = type(error).__name__
        records.append(dict(case=label, exceptions=exceptions,
                            passed=exceptions == dict(reference="ValueError", candidate="ValueError")))
    return records


def profile_original(context, store):
    weights, body = context.models[1103, "phase_trainable", 4]
    profiler = cProfile.Profile()
    wall, cpu = time.perf_counter(), time.process_time()
    profiler.enable()
    try:
        output = context.scalar.forward(weights, body, context.x[:32], steps=4)
    finally:
        profiler.disable()
    elapsed = dict(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    store.pair("profile/reference", batch_arrays(output, True), {})
    def identifier(code):
        if isinstance(code, str):
            return dict(builtin=code)
        return dict(file=Path(code.co_filename).name, line=code.co_firstlineno, function=code.co_name)
    statistics = []
    for row in profiler.getstats():
        callers = []
        for call in row.calls or []:
            callers.append(dict(code=identifier(call.code), callcount=call.callcount,
                recursive_calls=call.reccallcount, total_seconds=call.totaltime,
                inline_seconds=call.inlinetime))
        statistics.append(dict(code=identifier(row.code), callcount=row.callcount,
            recursive_calls=row.reccallcount, total_seconds=row.totaltime,
            inline_seconds=row.inlinetime, calls=callers))
    return dict(seed=1103, arm="phase_trainable", epoch=4, rows=32, steps=4,
                elapsed=elapsed, statistics=statistics,
                scope="cProfile instrumentation overhead is included; these times are not benchmark speed ratios.")


def environment():
    import gc
    import importlib.metadata
    import platform
    result = dict(python=platform.python_version(), platform=platform.platform(),
        logical_cpu_count=os.cpu_count(), gc_enabled=gc.isenabled(),
        requested_threads={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")})
    if hasattr(os, "sched_getaffinity"):
        result["available_cpu_affinity"] = sorted(os.sched_getaffinity(0))
    info = Path("/proc/cpuinfo")
    result["cpu_models"] = (sorted({line.split(":", 1)[1].strip() for line in info.read_text().splitlines()
                                   if line.startswith("model name")}) if info.is_file() else ["unavailable"])
    result["dependencies"] = {}
    for name in ("numpy", "scipy", "mpmath", "threadpoolctl"):
        try:
            result["dependencies"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result["dependencies"][name] = "unavailable"
    try:
        from threadpoolctl import threadpool_info
        result["observed_threadpools"] = [{**{k: v for k, v in row.items() if k != "filepath"},
            "library_filename": Path(row["filepath"]).name} for row in threadpool_info()]
    except ImportError:
        result["observed_threadpools"] = "unavailable"
    return result


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def package(output):
    files = sorted(p for p in output.rglob("*") if p.is_file())
    manifest = {p.relative_to(output).as_posix(): dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes())) for p in files}
    write_json(output/"FILE_MANIFEST.json", dict(files=manifest, self_and_archive_excluded=True))
    archive = output.parent/(output.name+".zip")
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as handle:
        for path in sorted(p for p in output.rglob("*") if p.is_file()):
            handle.write(path, path.relative_to(output).as_posix())
    return dict(filename=archive.name, bytes=archive.stat().st_size, sha256=sha(archive.read_bytes()),
                fits_32MiB=archive.stat().st_size <= 33554432, members=len(manifest)+1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--training-archive", required=True)
    parser.add_argument("--original-archive", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    names = ["QUALIFICATION_PROTOCOL.json", "ARCHIVE_PROTOCOL.json", "vectorized.py",
             "records.py", "inputs.py", "qualify_forward.py", "benchmark_forward.py"]
    snapshots = {name: (source/name).read_bytes() for name in names}
    source_hashes = {name: sha(raw) for name, raw in snapshots.items()}
    archive, context, stores = None, None, None
    started = time.perf_counter()
    report = dict(schema="hepta.ndu.hcsn-vectorized.forward-run.v1", completed=False,
                  passed=False, benchmark_requested=args.benchmark, source_sha256=source_hashes)
    try:
        if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
            raise ValueError("Request all three thread limits as 1 before starting this Python process")
        sys.dont_write_bytecode = True
        preserved = output/"candidate_source"; preserved.mkdir()
        for name, raw in snapshots.items():
            (preserved/name).write_bytes(raw)
        context = load_context(args.training_archive, args.original_archive, output)
        write_json(output/"INPUT_IDENTITIES.json", context.identities)
        write_json(output/"environment_before.json", environment())
        write_json(output/"SETUP_TIMINGS.json", context.setup_seconds)
        stores = ArrayStore(output/"ARRAYS.zip")
        qualified = qualification(context, stores)
        write_json(output/"QUALIFICATION_RESULTS.json", qualified)
        profile = profile_original(context, stores)
        write_json(output/"HOTSPOT_PROFILE.json", profile)
        benchmark_passed = True
        if args.benchmark:
            from benchmark_forward import benchmark
            measured = benchmark(context, stores)
            write_json(output/"BENCHMARK_RESULTS.json", measured)
            benchmark_passed = measured["passed"]
        unchanged = fingerprints(context) == context.before
        report.update(completed=True, passed=qualified["passed"] and benchmark_passed and unchanged,
                      qualification_passed=qualified["passed"], benchmark_passed=benchmark_passed if args.benchmark else None,
                      input_identities_unchanged=unchanged)
    except Exception as error:
        report.update(error=dict(type=type(error).__name__, message=str(error)), passed=False)
        (output/"failure_traceback.txt").write_text(traceback.format_exc())
    finally:
        if stores is not None:
            try:
                report["array_retention_verification"] = stores.close()
                report["array_archive_bytes"] = (output/"ARRAYS.zip").stat().st_size
            except Exception as error:
                report["retention_error"] = dict(type=type(error).__name__, message=str(error))
                report["passed"] = False
        if context is not None:
            write_json(output/"environment_after.json", environment())
        same_source = all((source/name).read_bytes() == raw for name, raw in snapshots.items())
        report["source_unchanged"] = same_source
        report["passed"] = report["passed"] and same_source
        report["wall_before_outer_packaging_seconds"] = time.perf_counter()-started
        write_json(output/"RUN_RECEIPT.json", report)
        try:
            archive = package(output)
        except Exception as error:
            report["outer_archive_error"] = dict(type=type(error).__name__, message=str(error))
            report["passed"] = False
        final = dict(completed=report["completed"], passed=report["passed"], archive=archive,
                     total_wall_seconds=time.perf_counter()-started)
        write_json(output.parent/(output.name+".archive_receipt.json"), final)
        print(json.dumps(final, allow_nan=False), flush=True)
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
