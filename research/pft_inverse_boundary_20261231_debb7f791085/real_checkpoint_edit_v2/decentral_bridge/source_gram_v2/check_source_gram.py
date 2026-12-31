"""Bounded exact checks for the explicit diagonal source-Gram profile."""
from dataclasses import fields, replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "references/typed"))
from records import SharedBindings, DataContext, DataPartition, DataNormalStat
from contexts import validate_context
from data_axis import make_data_stat, data_source_digest, stat_object
from limits_work import ContractError, Work, canonical_bytes
import limits_work
from source_gram import verify_diagonal_stat, decode_verify_diagonal_stat
from source_gram import encode_verified_diagonal_stat, aggregate_diagonal_sources


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def omega(weights):
    return tuple(tuple(weights[i] if i == j else F(0) for j in range(len(weights)))
                 for i in range(len(weights)))


def fixture():
    binding = SharedBindings(**{f.name: 1 if f.name == "version" else digest(f.name.encode())
                                for f in fields(SharedBindings)})
    raw = (("first", ((F(1), F(2)),), (F(3, 2),), (F(1, 4),)),
           ("second", ((F(3), F(-1)),), (F(-2, 3),), (F(3, 4),)))
    partitions = tuple(DataPartition(tag, (tag + ".sample",),
        data_source_digest(a, r, omega(w), {})) for tag, a, r, w in raw)
    context = DataContext(binding, ("z.0", "z.1"), partitions, F(2),
                          ((F(2), F(1)), (F(1), F(2))), (F(1, 3), F(-2, 5)))
    stats = tuple(make_data_stat(context, tag, a, r, omega(w), {}) for tag, a, r, w in raw)
    return context, raw, stats


def run():
    report = {"schema": "pft.source-gram-v2-checks.v1", "checks": [], "positive_traces": {},
              "source_sha256": digest((HERE / "source_gram.py").read_bytes()),
              "check_source_sha256": digest(Path(__file__).read_bytes()),
              "limits": {n: getattr(limits_work, n) for n in
                         ("MAX_DIM", "MAX_BITS", "MAX_ARITHMETIC", "MAX_BYTES",
                          "MAX_VALIDATIONS", "MAX_HASH_BYTES", "MAX_PARTS", "MAX_AXIS")},
              "new_model_loads": 0, "new_forwards": 0, "physical_workers": 0}
    context, blocks, stats = fixture()
    for stat, (tag, a, r, w) in zip(stats, blocks):
        trace = {}
        assert verify_diagonal_stat(context, stat, a, r, w, trace) == stat
        report["positive_traces"][tag] = trace
        raw = encode_verified_diagonal_stat(context, stat, a, r, w, {})
        assert raw == canonical_bytes(stat_object(stat))
        assert decode_verify_diagonal_stat(context, raw, digest(raw), a, r, w, {}) == stat
        report["checks"].append({"case": tag + "_exact_v1_construction_and_wire_equality", "passed": True})
    aggregate_trace = {}
    aggregate = aggregate_diagonal_sources(context, stats[::-1], blocks, aggregate_trace)
    # Independently hand-computed fractions for two shards and one nonzero prior.
    assert aggregate.normal_matrix == ((F(11), F(1, 4)), (F(1, 4), F(23, 4)))
    assert aggregate.normal_vector == (F(-71, 120), F(19, 60))
    assert aggregate.constant == F(5209, 3600)
    assert aggregate_trace["counts"]["common_prior_applications"] == 1
    report["positive_traces"]["aggregate"] = aggregate_trace
    report["checks"].append({"case": "all_cross_terms_and_nonzero_prior_added_once", "passed": True})

    def rejected(name, fn, expected):
        try:
            fn()
        except ContractError as error:
            assert expected in str(error), (name, str(error), expected)
            report["checks"].append({"case": name, "passed": True, "rejection": str(error)})
        else:
            raise AssertionError("Failed to reject: " + name)

    s = stats[0]
    _, a, r, w = blocks[0]
    normal = ((F(-1), s.normal_matrix[0][1]), s.normal_matrix[1])
    rejected("non_psd_fabricated_normal", lambda: verify_diagonal_stat(context,
        replace(s, normal_matrix=normal), a, r, w, {}), "does not match")
    rejected("normal_vector_tamper", lambda: verify_diagonal_stat(context,
        replace(s, normal_vector=(F(100), F(100))), a, r, w, {}), "does not match")
    rejected("negative_augmented_constant", lambda: verify_diagonal_stat(context,
        replace(s, constant=F(-1)), a, r, w, {}), "does not match")
    rejected("negative_weight", lambda: verify_diagonal_stat(context, s, a, r, (F(-1, 4),), {}),
             "negative diagonal")
    rejected("raw_target_changed", lambda: verify_diagonal_stat(context, s, a, (F(3),), w, {}),
             "data source binding")
    rejected("raw_coordinate_changed", lambda: verify_diagonal_stat(context, s, ((F(9), F(2)),), r, w, {}),
             "data source binding")
    rejected("foreign_context", lambda: verify_diagonal_stat(
        replace(context, binding=replace(context.binding, parent=digest(b"foreign"))), s, a, r, w, {}),
        "context/axis mismatch")
    rejected("boolean_sample_count", lambda: verify_diagonal_stat(context,
        replace(s, sample_count=True), a, r, w, {}), "sample coverage")
    rejected("non_fraction_value", lambda: verify_diagonal_stat(context,
        replace(s, constant=0), a, r, w, {}), "exact Fraction")
    rejected("missing_shard", lambda: aggregate_diagonal_sources(context, stats[:1], blocks, {}),
             "complete contribution")
    rejected("duplicate_shard", lambda: aggregate_diagonal_sources(context, (s, s), blocks, {}),
             "duplicate contribution")
    rejected("missing_raw_block", lambda: aggregate_diagonal_sources(context, stats, blocks[:1], {}),
             "complete raw-source")
    raw = canonical_bytes(stat_object(s))
    rejected("wrong_wire_identity", lambda: decode_verify_diagonal_stat(context, raw, digest(b"wrong"), a, r, w, {}),
             "statistic identity")
    rejected("noncanonical_wire", lambda: decode_verify_diagonal_stat(context, raw + b"\n", digest(raw + b"\n"), a, r, w, {}),
             "noncanonical wire")
    forged = canonical_bytes(stat_object(replace(s, constant=s.constant + 1)))
    rejected("self_consistent_wire_hash_with_false_statistic", lambda: decode_verify_diagonal_stat(
        context, forged, digest(forged), a, r, w, {}), "does not match")
    rejected("input_fraction_above_4096_bits", lambda: verify_diagonal_stat(context,
        replace(s, constant=F(1 << 4096)), a, r, w, {}), "bit cap")

    # Inputs fit, but a weighted outer product would require a 6001-bit denominator.
    tiny = F(1, 1 << 2000)
    tiny_a, tiny_r, tiny_w = ((tiny,),), (F(0),), (tiny,)
    raw_digest = data_source_digest(tiny_a, tiny_r, omega(tiny_w), {})
    tiny_context = replace(context, primal_axis=("tiny",), partitions=(
        DataPartition("tiny", ("tiny.sample",), raw_digest),), regularizer=F(0),
        prior_metric=((F(0),),), prior_point=(F(0),))
    cd, ad, _, _ = validate_context(tiny_context, Work())
    tiny_stat = DataNormalStat(cd, ad, "tiny", raw_digest, 1, ((F(0),),), (F(0),), F(0))
    rejected("over_cap_intermediate_still_rejected", lambda: verify_diagonal_stat(
        tiny_context, tiny_stat, tiny_a, tiny_r, tiny_w, {}), "bit cap")
    assert limits_work.MAX_BITS == 4096
    report["passed"] = True
    report["torch_imported"] = "torch" in sys.modules
    assert not report["torch_imported"]
    return report


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_source_gram.py NEW_OUTPUT.json")
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 ** 2, 4 * 1024 ** 2))
    signal.alarm(45)
    wall, cpu = time.monotonic(), time.process_time()
    result = run()
    result["wall_seconds"] = time.monotonic() - wall
    result["cpu_seconds"] = time.process_time() - cpu
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    with Path(sys.argv[1]).open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write("\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}))
