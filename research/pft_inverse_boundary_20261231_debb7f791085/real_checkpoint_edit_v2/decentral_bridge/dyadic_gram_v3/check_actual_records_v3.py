"""Same-source V2/V3 exact comparisons on two corrected-basis real records."""
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import statistics
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "decentral_bridge/references/typed"),
                str(ROOT / "decentral_bridge/source_gram_v2")]
sys.dont_write_bytecode = True
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, identity):
    data = path.read_bytes()
    assert len(data) == identity["bytes"] and sha(data) == identity["sha256"], str(path)
    return data


def run(protocol_path):
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    admitted = {}
    for row in protocol["sources"]:
        location = HERE / row["name"] if row["root"] == "new" else ROOT / row["name"]
        admitted[row["root"] + "/" + row["name"]] = bound(location, row)
    assert protocol["python_version"] == sys.version.split()[0]
    import numpy as np
    assert np.__version__ == protocol["numpy_version"]
    from canonical_wire import decode_context
    from data_axis import make_data_stat
    import limits_work
    from source_gram import decode_verify_diagonal_stat, encode_verified_diagonal_stat
    from source_gram import aggregate_diagonal_sources
    from dyadic_gram import make_dyadic_stat, decode_verify_dyadic_stat
    from dyadic_gram import encode_verified_dyadic_stat, aggregate_dyadic_sources
    keys = ("MAX_DIM", "MAX_PARTS", "MAX_AXIS", "MAX_BITS", "MAX_BYTES",
            "MAX_ARITHMETIC", "MAX_HASH_BYTES", "MAX_VALIDATIONS")
    limits = {key: getattr(limits_work, key) for key in keys}
    assert limits == protocol["typed_limits"]
    report = {"schema": "pft.actual-dyadic-source-gram-v3.v1", "protocol_sha256": sha(protocol_raw),
        "source_sha256": sha((HERE / "dyadic_gram.py").read_bytes()),
        "checker_sha256": sha(Path(__file__).read_bytes()), "limits": limits, "parents": {},
        "new_model_loads": 0, "new_model_forwards": 0, "physical_distributed_workers": 0,
        "timing_scope": "Same process; same admitted raw bytes/context/stat; each decoder includes canonical parse, exact source verification and all unchanged applicable gates. Three predeclared alternating-order pairs per parent; setup excluded from per-call costs and included in whole experiment.",
        "raw_bytes_consumed_via_BytesIO": True, "model_edit_accepted": False,
        "full_q224_problem_solved": False, "communication_bytes_reduced": False,
        "software": {"python": sys.version.split()[0], "numpy": np.__version__}}

    def timed(label, function):
        trace = {}
        wall, cpu = time.monotonic(), time.process_time()
        value = function(trace)
        return value, {"stage": label, "wall_seconds": time.monotonic() - wall,
                       "cpu_seconds": time.process_time() - cpu, "trace": trace}

    for index, (parent, pins) in enumerate(protocol["parents"].items()):
        directory = ROOT / protocol["input_directory"]
        raw = {suffix: bound(directory / (parent + "." + suffix), pin)
               for suffix, pin in pins.items()}
        context = decode_context(raw["context.private.json"], pins["context.private.json"]["sha256"], {})
        assert context.regularizer == 0 and all(p == 0 for p in context.prior_point)
        with np.load(io.BytesIO(raw["projected_raw.private.npz"]), allow_pickle=False) as data:
            assert set(data.files) == {"observation", "target", "global_weights"}
            aa, rr, ww = (data[name] for name in ("observation", "target", "global_weights"))
            assert aa.shape == (28, 32) and rr.shape == ww.shape == (28,)
            assert all(v.dtype == np.float64 and np.isfinite(v).all() for v in (aa, rr, ww))
            assert (ww >= 0).all()
            a = tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in aa)
            r = tuple(Fraction.from_float(float(x)) for x in rr)
            w = tuple(Fraction.from_float(float(x)) for x in ww)
            payload = aa.nbytes + rr.nbytes + ww.nbytes
        sd = pins["stat.private.json"]["sha256"]
        decoders = {
            "V2": lambda tr: decode_verify_diagonal_stat(context, raw["stat.private.json"], sd, a, r, w, tr),
            "V3": lambda tr: decode_verify_dyadic_stat(context, raw["stat.private.json"], sd, a, r, w, tr)}
        measured, stats = {"V2": [], "V3": []}, {}
        orders = []
        for repetition in range(3):
            order = ("V2", "V3") if (repetition + index) % 2 == 0 else ("V3", "V2")
            orders.append(list(order))
            for version in order:
                value, measurement = timed(version + ".decode_verify", decoders[version])
                if stats:
                    assert value == next(iter(stats.values()))
                stats[version] = value
                measured[version].append(measurement)
        stat = stats["V2"]
        # Full construction equality, followed by canonical encoding and single-block
        # aggregation. Original V2 uses the unchanged generic V1 builder, as before.
        omega = tuple(tuple(w[i] if i == j else Fraction(0) for j in range(len(w)))
                      for i in range(len(w)))
        built_v2, builder_v2 = timed("original_generic_builder_for_V2", lambda tr:
            make_data_stat(context, stat.tag, a, r, omega, tr))
        built_v3, builder_v3 = timed("V3.dyadic_builder", lambda tr:
            make_dyadic_stat(context, stat.tag, a, r, w, tr))
        assert built_v2 == built_v3 == stat
        stage_reports = {"V2": {"builder": builder_v2}, "V3": {"builder": builder_v3}}
        for version, encoder, aggregator in (
            ("V2", encode_verified_diagonal_stat, aggregate_diagonal_sources),
            ("V3", encode_verified_dyadic_stat, aggregate_dyadic_sources)):
            wire, encoding = timed(version + ".encode_reverify", lambda tr:
                encoder(context, stat, a, r, w, tr))
            aggregate, aggregation = timed(version + ".aggregate_reverify", lambda tr:
                aggregator(context, (stat,), ((stat.tag, a, r, w),), tr))
            assert wire == raw["stat.private.json"]
            assert (aggregate.normal_matrix, aggregate.normal_vector, aggregate.constant) == (
                stat.normal_matrix, stat.normal_vector, stat.constant)
            assert aggregation["trace"]["counts"]["common_prior_applications"] == 1
            stage_reports[version].update(encode=encoding, aggregate=aggregation)
        summaries = {}
        for version in ("V2", "V3"):
            summaries[version] = {
                "decode_cpu_seconds": [x["cpu_seconds"] for x in measured[version]],
                "decode_wall_seconds": [x["wall_seconds"] for x in measured[version]],
                "decode_median_cpu_seconds": statistics.median(x["cpu_seconds"] for x in measured[version]),
                "decode_median_wall_seconds": statistics.median(x["wall_seconds"] for x in measured[version]),
                "decode_first_cpu_seconds": measured[version][0]["cpu_seconds"],
                "builder_cpu_seconds": stage_reports[version]["builder"]["cpu_seconds"],
                "encode_cpu_seconds": stage_reports[version]["encode"]["cpu_seconds"],
                "aggregate_cpu_seconds": stage_reports[version]["aggregate"]["cpu_seconds"]}
            summaries[version]["one_chain_cpu_seconds"] = (
                summaries[version]["decode_first_cpu_seconds"] +
                sum(stage_reports[version][stage]["cpu_seconds"] for stage in ("builder", "encode", "aggregate")))
        report["parents"][parent] = {
            "status": "PASSED_EXACT_SAME_SOURCE_SAME_WIRE_SAME_AGGREGATE",
            "source_admission": pins, "pair_orders": orders, "summaries": summaries,
            "decode_measurements": measured, "other_stage_measurements": stage_reports,
            "raw_f64_payload_bytes": payload, "canonical_stat_bytes": len(raw["stat.private.json"]),
            "canonical_context_bytes": len(raw["context.private.json"]),
            "context_stat_to_raw_ratio": (len(raw["stat.private.json"]) + len(raw["context.private.json"])) / payload,
            "median_decode_cpu_ratio_V2_over_V3": summaries["V2"]["decode_median_cpu_seconds"] / summaries["V3"]["decode_median_cpu_seconds"],
            "one_chain_cpu_ratio_V2_over_V3": summaries["V2"]["one_chain_cpu_seconds"] / summaries["V3"]["one_chain_cpu_seconds"],
            "same_binary_stored_weights": True, "projected_basis_quality_revalidated_here": False}
    assert "torch" not in sys.modules
    report["passed"] = True
    return report


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(60)
    started, cpu = time.monotonic(), time.process_time()
    result = run(Path(sys.argv[2]))
    result["total_wall_seconds"] = time.monotonic() - started
    result["total_cpu_seconds"] = time.process_time() - cpu
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    with Path(sys.argv[3]).open("x") as stream:
        json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({"passed": result["passed"], "parents": {
        key: {field: value[field] for field in ("median_decode_cpu_ratio_V2_over_V3", "one_chain_cpu_ratio_V2_over_V3")}
        for key, value in result["parents"].items()}, "wall_seconds": result["total_wall_seconds"],
        "cpu_seconds": result["total_cpu_seconds"], "peak_rss_bytes": result["peak_rss_bytes"]}))
