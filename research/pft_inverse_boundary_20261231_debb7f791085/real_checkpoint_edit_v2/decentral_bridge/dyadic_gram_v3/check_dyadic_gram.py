"""Finite positive, adversarial, and resource checks for dyadic Gram V3."""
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
ROOT = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "decentral_bridge/references/typed"),
                str(ROOT / "decentral_bridge/source_gram_v2")]
sys.dont_write_bytecode = True
from records import SharedBindings, DataContext, DataPartition, DataNormalStat
from contexts import validate_context
from data_axis import make_data_stat, stat_object
from limits_work import ContractError, Work, canonical_bytes
import limits_work
from source_gram import _raw, verify_diagonal_stat
from dyadic_gram import make_dyadic_stat, verify_dyadic_stat, decode_verify_dyadic_stat
from dyadic_gram import encode_verified_dyadic_stat, aggregate_dyadic_sources, _reserve


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def omega(w):
    return tuple(tuple(w[i] if i == j else F(0) for j in range(len(w)))
                 for i in range(len(w)))


def context_for(blocks, nonzero_prior=False):
    binding = SharedBindings(**{f.name: 1 if f.name == "version" else digest(f.name.encode())
                                for f in fields(SharedBindings)})
    n = len(blocks[0][1][0])
    partitions = tuple(DataPartition(tag, tuple(f"{tag}.{i}" for i in range(len(a))),
        _raw(a, r, w, Work())[0]) for tag, a, r, w in blocks)
    metric = tuple(tuple(F(0) for _ in range(n)) for _ in range(n))
    prior = tuple(F(0) for _ in range(n))
    if nonzero_prior:
        assert n == 2
        metric, prior = ((F(2), F(1)), (F(1), F(2))), (F(1, 3), F(-2, 5))
    return DataContext(binding, tuple(f"z.{i}" for i in range(n)), partitions,
                       F(2 if nonzero_prior else 0), metric, prior)


def blank_stat(context, tag):
    cd, ad, _, _ = validate_context(context, Work())
    part = next(p for p in context.partitions if p.tag == tag)
    n = len(context.primal_axis)
    return DataNormalStat(cd, ad, tag, part.raw_digest, len(part.sample_ids),
        tuple(tuple(F(0) for _ in range(n)) for _ in range(n)),
        tuple(F(0) for _ in range(n)), F(0))


def run():
    report = {"schema": "pft.dyadic-gram-v3-exact-checks.v1", "checks": [], "traces": {},
              "source_sha256": digest((HERE / "dyadic_gram.py").read_bytes()),
              "checker_sha256": digest(Path(__file__).read_bytes()),
              "new_model_calls": 0, "physical_distributed_workers": 0}
    blocks = (("first", ((F(1), F(2)),), (F(3, 2),), (F(1, 4),)),
              ("second", ((F(3), F(-1)),), (F(-1, 2),), (F(3, 4),)))
    context = context_for(blocks, nonzero_prior=True)
    stats = []
    for tag, a, r, w in blocks:
        original = make_data_stat(context, tag, a, r, omega(w), {})
        trace = {}
        stat = make_dyadic_stat(context, tag, a, r, w, trace)
        assert stat == original
        assert verify_diagonal_stat(context, stat, a, r, w, {}) == stat
        wire = encode_verified_dyadic_stat(context, stat, a, r, w, {})
        assert wire == canonical_bytes(stat_object(original))
        assert decode_verify_dyadic_stat(context, wire, digest(wire), a, r, w, {}) == stat
        assert trace["counts"]["integer_multiplications_reserved"] == trace["counts"]["integer_multiplications_completed"]
        assert trace["counts"]["integer_additions_reserved"] == trace["counts"]["integer_additions_completed"]
        stats.append(stat)
        report["traces"][tag] = trace
        report["checks"].append({"case": tag + "_exact_original_V1_and_V2_equality", "passed": True})
    trace = {}
    agg = aggregate_dyadic_sources(context, tuple(reversed(stats)), blocks, trace)
    assert agg.normal_matrix == ((F(11), F(1, 4)), (F(1, 4), F(23, 4)))
    assert agg.normal_vector == (F(-13, 60), F(23, 120))
    assert agg.constant == F(1171, 900)
    assert trace["counts"]["common_prior_applications"] == 1
    report["traces"]["nonzero_prior_aggregate"] = trace
    report["checks"].append({"case": "non_diagonal_nonzero_prior_added_once", "passed": True})

    def reject(name, fn, expected):
        try:
            fn()
        except ContractError as error:
            assert expected in str(error), (name, str(error), expected)
            report["checks"].append({"case": name, "passed": True, "rejection": str(error)})
        else:
            raise AssertionError("failed to reject " + name)

    s = stats[0]
    _, a, r, w = blocks[0]
    for name, changed in (("false_normal", replace(s, normal_matrix=((F(-1), F(0)), (F(0), F(1))))),
                          ("false_vector", replace(s, normal_vector=(F(100), F(100)))),
                          ("false_constant", replace(s, constant=s.constant + 1))):
        reject(name, lambda changed=changed: verify_dyadic_stat(context, changed, a, r, w, {}), "does not match")
    reject("negative_weight", lambda: verify_dyadic_stat(context, s, a, r, (F(-1, 4),), {}), "negative diagonal")
    reject("changed_raw_source", lambda: verify_dyadic_stat(context, s, a, (F(7),), w, {}), "data source binding")
    reject("foreign_context", lambda: verify_dyadic_stat(replace(context,
        binding=replace(context.binding, parent=digest(b"foreign"))), s, a, r, w, {}), "context/axis mismatch")
    reject("boolean_sample_count", lambda: verify_dyadic_stat(context, replace(s, sample_count=True), a, r, w, {}), "sample coverage")
    reject("non_fraction_constant", lambda: verify_dyadic_stat(context, replace(s, constant=0), a, r, w, {}), "exact Fraction")
    reject("missing_shard", lambda: aggregate_dyadic_sources(context, tuple(stats[:1]), blocks, {}), "complete contribution")
    reject("duplicate_shard", lambda: aggregate_dyadic_sources(context, (s, s), blocks, {}), "duplicate contribution")
    wire = canonical_bytes(stat_object(s))
    reject("wrong_wire_digest", lambda: decode_verify_dyadic_stat(context, wire, digest(b"other"), a, r, w, {}), "statistic identity")
    forged = canonical_bytes(stat_object(replace(s, constant=s.constant + 1)))
    reject("self_consistent_forged_wire", lambda: decode_verify_dyadic_stat(context, forged, digest(forged), a, r, w, {}), "does not match")
    reject("noncanonical_wire", lambda: decode_verify_dyadic_stat(context, wire + b"\n", digest(wire + b"\n"), a, r, w, {}), "noncanonical wire")
    reject("over_cap_input", lambda: verify_dyadic_stat(context, replace(s, constant=F(1 << 4096)), a, r, w, {}), "bit cap")

    extremes = (
        ("non_dyadic_source", ((F(1, 3),),), (F(0),), (F(1),), "dyadic source denominator"),
        ("common_denominator_over_cap", ((F(1, 1 << 2000),),), (F(0),), (F(1, 1 << 2000),), "common Gram denominator bit cap"),
        ("lifted_integer_over_cap", ((F(1 << 3000), F(1, 1 << 1500)),), (F(0),), (F(1),), "lifted integer bit cap"),
        ("majorant_over_cap", ((F(1 << 2047),),), (F(0),), (F(4),), "canonical rational bit cap"))
    for name, xa, xr, xw, expected in extremes:
        xc = context_for(((name, xa, xr, xw),))
        xs = blank_stat(xc, name)
        reject(name, lambda xc=xc, xs=xs, xa=xa, xr=xr, xw=xw:
               verify_dyadic_stat(xc, xs, xa, xr, xw, {}), expected)

    zero = (("zero", ((F(0),),), (F(0),), (F(1 << 4095),)),)
    zc = context_for(zero)
    zt = {}
    zs = make_dyadic_stat(zc, *zero[0], zt)
    assert zs == blank_stat(zc, "zero") and zt["counts"]["integer_majorant_bits"] == 0
    report["checks"].append({"case": "zero_row_with_4096_bit_weight", "passed": True})
    signed = (("signed", ((F(1, 2), F(-3, 4)), (F(-1, 4), F(-1, 2))),
               (F(1, 8), F(-2)), (F(0), F(1, 4))),)
    sc = context_for(signed)
    tag, sa, sr, sw = signed[0]
    assert make_dyadic_stat(sc, tag, sa, sr, sw, {}) == make_data_stat(sc, tag, sa, sr, omega(sw), {})
    report["checks"].append({"case": "signed_cross_terms_and_zero_weight", "passed": True})
    work = Work()
    work.arithmetic = limits_work.MAX_ARITHMETIC - 3
    _reserve(work, 2, 1)
    assert work.arithmetic == limits_work.MAX_ARITHMETIC
    reject("integer_reservation_over_arithmetic_budget", lambda: _reserve(work, 1, 0), "arithmetic budget")
    assert limits_work.MAX_BITS == 4096 and limits_work.MAX_DIM == 32
    assert limits_work.MAX_ARITHMETIC == 1_000_000
    assert "numpy" not in sys.modules and "torch" not in sys.modules
    report["passed"] = True
    report["limits"] = {key: getattr(limits_work, key) for key in (
        "MAX_DIM", "MAX_PARTS", "MAX_AXIS", "MAX_BITS", "MAX_BYTES", "MAX_ARITHMETIC",
        "MAX_HASH_BYTES", "MAX_VALIDATIONS")}
    return report


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    signal.alarm(45)
    start, cpu = time.monotonic(), time.process_time()
    result = run()
    result["wall_seconds"] = time.monotonic() - start
    result["cpu_seconds"] = time.process_time() - cpu
    with Path(sys.argv[2]).open("x") as stream:
        json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}))
