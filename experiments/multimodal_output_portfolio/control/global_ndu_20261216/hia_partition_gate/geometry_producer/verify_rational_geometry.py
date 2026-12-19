"""Seven frozen engineering groups for the finite rational geometry helper."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import traceback
import types

PINS = {
    "geometry_producer/rational_geometry.py": (10092, "bdf7fe7fbc25af292d20f628467e900800cec4f3", "91e62fe51e3c16e4a540445d9efa97935e374763374fce9a86340a84bfd304aa"),
    "quantization_bridge/partition_quantization.py": (4881, "99e9b2fb1b982166f6da0fb5fafd22f512ee1a73", "83b762fca413a05e38c3189534c029f53acc2659f3e2ee2305e6c8b5226e907f"),
}
GROUPS = ("G1_exact_units", "G2_full_bank", "G3_irrational_enclosures",
          "G4_errors_and_paid_cache", "G5_domain_rejections", "G6_finite_limits", "G7_withheld_admission")
BINDINGS = {key: "finite-engineering-v1:" + key for key in
            ("objective", "model", "state", "coverage", "cost_ledger", "vector_provenance", "quality_error")}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_pinned(root):
    raw, identities = {}, {}
    for name, (size, blob, sha) in PINS.items():
        with (root / name).open("rb") as stream:
            data = stream.read(size + 1)
        identity = {"bytes": len(data), "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
                    "sha256": hashlib.sha256(data).hexdigest()}
        require(identity == {"bytes": size, "git_blob": blob, "sha256": sha}, "source identity: " + name)
        raw[name], identities[name] = data, identity
    return raw, identities


def load_modules(root, raw):
    package = "_finite_geometry_engineering"
    for suffix, directory in (("", root), (".quantization_bridge", root / "quantization_bridge"),
                              (".geometry_producer", root / "geometry_producer")):
        module = types.ModuleType(package + suffix)
        module.__path__, module.__package__ = [str(directory)], package + suffix
        sys.modules[module.__name__] = module
    modules = {}
    for name in ("quantization_bridge/partition_quantization.py", "geometry_producer/rational_geometry.py"):
        module_name = package + "." + name[:-3].replace("/", ".")
        module = types.ModuleType(module_name)
        module.__file__, module.__package__ = str(root / name), module_name.rsplit(".", 1)[0]
        sys.modules[module_name] = module
        exec(compile(raw[name], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return modules["geometry_producer/rational_geometry.py"]


def reject(label, call, allowed=(TypeError, ValueError, OverflowError)):
    try:
        call()
    except allowed as error:
        return {"case": label, "exception": type(error).__name__, "message": str(error)}
    raise AssertionError("missing declared rejection: " + label)


def cohorts(g, result):
    stop, other = (F(1), F(0)), (F(119, 169), F(120, 169))

    def endpoint(i=1, vector=other, fee=F(2, 5), error=F(0)):
        return g.Endpoint(i, vector, fee, error)

    def run(bank=None, **override):
        params = dict(expected_terminal_count=1, stop_quality_error=F(0), eta=F(3), unit=F(1, 65),
                      source_bindings=dict(BINDINGS))
        params.update(override)
        vector = params.pop("stop_vector", stop)
        return g.geometry_bounds(vector, (endpoint(),) if bank is None else bank, **params)

    positive, negative = run(), run((endpoint(fee=F(1, 5)),))
    require((positive.margin_lower, negative.margin_lower) == (F(1, 65), F(-12, 65)), "analytic margins")
    require((positive.quantized.stop_upper, positive.quantized.continuation_lower,
             negative.quantized.stop_upper, negative.quantized.continuation_lower) == (65, 68, 65, 29), "analytic quantization")
    target = (F(-5, 13), F(12, 13))
    quality = lambda v: (1 + sum(a*b for a, b in zip(target, v))) / 2
    require((quality(stop), quality(other)) == (F(4, 13), F(9, 13)), "independent target arithmetic")
    require(quality(other)-quality(stop)-F(1, 5) == F(12, 65), "CONTINUE counterexample")
    units = [(F(1), F(0), F(0)), (F(-1), F(0), F(1)),
             (F(7, 25), F(24, 25), F(3, 5)), (F(-7, 25), F(24, 25), F(4, 5)),
             (F(119, 169), F(120, 169), F(5, 13)), (F(161, 289), F(240, 289), F(8, 17)),
             (F(527, 625), F(336, 625), F(7, 25))]
    exact_rows = []
    for x, y, distance in units:
        require(x*x+y*y == 1 and distance*distance == (1-x)/2, "declared Pythagorean identity")
        actual = run((endpoint(vector=(x, y)),)).endpoints[0].distance_upper
        require(actual == distance, "exact rational distance")
        exact_rows.append({"vector": [str(x), str(y)], "known_distance": str(distance), "actual": str(actual)})
    result[GROUPS[0]] = {"passed": True, "exact_unit_rows": exact_rows,
                        "positive": positive.record(), "negative": negative.record(), "target_gain": "12/65"}

    bank = (endpoint(), endpoint(2, (F(-1), F(0)), F(0)))
    full = run(bank, expected_terminal_count=2)
    require(full.margin_lower == -1 and full.quantized.source_continuation_lower == 0, "full-bank minimum")
    holes = [reject("missing endpoint", lambda: run((endpoint(),), expected_terminal_count=2)),
             reject("gap in endpoint IDs", lambda: run((endpoint(), endpoint(3)), expected_terminal_count=2))]
    result[GROUPS[1]] = {"passed": True, "complete_bank": full.record(), "coverage_rejections": holes}

    irrational = [(stop, (F(1), F(1))), (stop, (F(-1), F(1))),
                  ((F(2), F(1), F(-1)), (F(3), F(1), F(1))),
                  ((F(2), F(1), F(-1)), (F(1), F(-3), F(2))),
                  (stop, (F(-1, 1 << 200), F(1, 1 << 200))),
                  (stop, (F(1, 1 << 200), F(1, 1 << 200)))]
    decimal_rows = []
    with localcontext() as context:
        context.prec = 100
        dec = lambda x: Decimal(x.numerator) / Decimal(x.denominator)
        for v0, vj in irrational:
            row = run((endpoint(vector=vj),), stop_vector=v0).endpoints[0]
            n0, nj = sum(x*x for x in v0), sum(x*x for x in vj)
            dot, product = sum(a*b for a, b in zip(v0, vj)), n0*nj
            c, lo, hi, du = row.cosine_lower, row.norm_product_sqrt_lower, row.norm_product_sqrt_upper, row.distance_upper
            require(lo*lo <= product <= hi*hi and hi > 0, "independent exact sqrt enclosure")
            require((c < 0 and c*c*product >= dot*dot) if dot < 0 else (c <= 0 or c*c*product <= dot*dot), "exact cosine orientation")
            require(0 <= du <= 1 and du*du >= (1-c)/2, "distance enclosure from exact orientation")
            truth = ((Decimal(1) - dec(dot)/(dec(n0)*dec(nj)).sqrt())/2).sqrt()
            require(truth <= dec(du)+Decimal("1e-90"), "independent Decimal containment")
            if vj[0] == F(-1, 1 << 200):
                require(lo == 0 and c == -1 and du == 1, "tiny negative-dot fallback")
            decimal_rows.append({"stop": list(map(str, v0)), "endpoint": list(map(str, vj)),
                                 "decimal100_distance": str(truth), "upper": str(du), "sqrt_lower": str(lo)})
    result[GROUPS[2]] = {"passed": True, "decimal_precision": 100, "tolerance": "1e-90",
                        "Decimal_is_engineering_check_not_formal_interval_proof": True, "rows": decimal_rows}

    error_rows = [positive]
    for e0, ej in ((F(1, 65), F(0)), (F(0), F(1, 65)), (F(1, 65), F(1, 65))):
        error_rows.append(run((endpoint(error=ej),), stop_quality_error=e0))
    require([r.margin_lower for r in error_rows] == [F(1, 65), F(0), F(0), F(-1, 65)], "quality-error margins")
    require(all(r.quantized.source_continuation_lower <= positive.quantized.source_continuation_lower for r in error_rows), "error monotonicity")
    cached = run((endpoint(fee=F(0)),), source_bindings={**BINDINGS, "cost_ledger": "all-generation-already-paid"})
    require(cached.margin_lower == F(-5, 13) and cached.quantized.continuation_lower == 0, "paid cache cost removal")
    require(quality(other)-quality(stop) == F(5, 13), "cached CONTINUE advantage")
    result[GROUPS[3]] = {"passed": True, "error_rows": [r.record() for r in error_rows],
                        "uncached_margin": str(positive.margin_lower), "cached": cached.record(), "cached_true_gain": "5/13"}

    domain = [
        ("float coordinate", lambda: run(stop_vector=(1.0, F(0)))),
        ("bool coordinate", lambda: run(stop_vector=(True, F(0)))),
        ("mutable vector", lambda: run(stop_vector=[F(1), F(0)])),
        ("zero STOP", lambda: run(stop_vector=(F(0), F(0)))),
        ("zero endpoint", lambda: run((endpoint(vector=(F(0), F(0))),))),
        ("dimension mismatch", lambda: run((endpoint(vector=(F(1),)),))),
        ("empty vector", lambda: run(stop_vector=())),
        ("dimension 769", lambda: run(stop_vector=(F(1),)*769)),
        ("endpoint count 65", lambda: run(expected_terminal_count=65)),
        ("bool count", lambda: run(expected_terminal_count=True)),
        ("duplicate endpoint", lambda: run((endpoint(), endpoint()), expected_terminal_count=2)),
        ("out-of-order endpoint", lambda: run((endpoint(2), endpoint()), expected_terminal_count=2)),
        ("bool endpoint ID", lambda: run((endpoint(True),))),
        ("negative STOP error", lambda: run(stop_quality_error=F(-1))),
        ("negative endpoint error", lambda: run((endpoint(error=F(-1)),))),
        ("zero eta", lambda: run(eta=F(0))),
        ("negative eta", lambda: run(eta=F(-1))),
        ("zero unit", lambda: run(unit=F(0))),
        ("negative unit", lambda: run(unit=F(-1))),
        ("missing binding", lambda: run(source_bindings={k:v for k,v in BINDINGS.items() if k != "coverage"})),
        ("extra binding", lambda: run(source_bindings={**BINDINGS, "extra": "x"})),
        ("oversize binding", lambda: run(source_bindings={**BINDINGS, "coverage": "x"*257})),
        ("blank binding", lambda: run(source_bindings={**BINDINGS, "coverage": " "})),
    ]
    result[GROUPS[4]] = {"passed": True, "rejections": [reject(name, call) for name, call in domain]}

    primes, powers = (2, 3, 5, 7, 11, 13, 17, 19, 23), (255, 160, 109, 90, 73, 68, 62, 60, 56)
    large_denominators = tuple(p**k for p, k in zip(primes, powers))
    require(all(d.bit_length() <= 256 for d in large_denominators), "declared valid input denominators")
    product_denominator = 1
    for d in large_denominators:
        product_denominator *= d*d
    require(product_denominator.bit_length() > 4096, "pairwise-prime norm-square denominator witness")
    overflow_vector = tuple(F(1, d) for d in large_denominators)
    limits = [
        ("257-bit numerator", lambda: run(stop_vector=(F(1 << 256), F(0)))),
        ("257-bit denominator", lambda: run(stop_vector=(F(1, 1 << 256), F(0)))),
        ("intermediate norm overflow", lambda: run((endpoint(vector=overflow_vector),), stop_vector=overflow_vector)),
        ("sqrt_bits zero", lambda: run(sqrt_bits=0)),
        ("sqrt_bits 257", lambda: run(sqrt_bits=257)),
        ("u64 quantization overflow", lambda: run(unit=F(1, 1 << 65))),
    ]
    rejected_limits = [reject(name, call) for name, call in limits]
    require(rejected_limits[2]["message"] == "inner product exceeds the rational bit cap", "overflow must not be a dimension rejection")
    require(rejected_limits[-1]["exception"] == "OverflowError", "u64 overflow exception")
    accepted = []
    for coordinate in (F(1 << 255), F(1, 1 << 255)):
        boundary = run((endpoint(vector=(coordinate, F(0)), fee=F(0)),))
        require(boundary.endpoints[0].distance_upper == 0, "256-bit represented scale")
        accepted.append({"coordinate": str(coordinate), "distance": "0"})
    vector768 = (F(1),)+(F(0),)*767
    require(run((endpoint(vector=vector768),), stop_vector=vector768).endpoints[0].distance_upper == 0, "D=768")
    require(len(run(tuple(endpoint(i, stop, F(0)) for i in range(1, 65)), expected_terminal_count=64).endpoints) == 64, "K=64")
    result[GROUPS[5]] = {"passed": True, "rejections": rejected_limits, "accepted_256_bit_scales": accepted,
                        "accepted_dimension": 768, "accepted_endpoint_count": 64, "combined_worst_case_not_benchmarked": True}

    record = positive.record()
    require(record["bounds_valid"] is None and record["external_admission_established_here"] is False
            and record["native_execution_performed_here"] is False and record["dependency_identity_verified_at_runtime"] is False,
            "producer cannot self-admit")
    args = positive.quantized.arguments(5, 3, 2, bounds_valid=False)
    require(args == (5, 3, 2, 65, 68, 0), "explicit withheld-admission tuple")
    missing_admission = reject("None cannot be forwarded as bool", lambda: positive.quantized.arguments(5, 3, 2, bounds_valid=record["bounds_valid"]))
    result[GROUPS[6]] = {"passed": True, "arguments_not_executed": [str(x) for x in args], "rejection": missing_admission}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.flags.optimize or not sys.flags.isolated:
        raise RuntimeError("use isolated Python without optimization")
    result = {"schema": "hepta.finite-geometry-engineering.v1", "complete": False, "groups": {},
              "python": sys.version, "flags": {"optimize": sys.flags.optimize, "isolated": sys.flags.isolated},
              "source_imported_from_same_hashed_bytes": True, "model_calls": 0, "native_calls": 0, "training_updates": 0}
    try:
        raw, result["source_before"] = read_pinned(args.source_root)
        geometry = load_modules(args.source_root, raw)
        cohorts(geometry, result["groups"])
        require(tuple(result["groups"]) == GROUPS, "complete declared group coverage")
        result["complete"] = all(row["passed"] for row in result["groups"].values())
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        try:
            _, result["source_after"] = read_pinned(args.source_root)
            require(result.get("source_before") == result["source_after"], "input sources changed")
        except Exception as error:
            result["complete"] = False
            result["final_identity_error"] = str(error)
        result["groups_passed"] = sum(row.get("passed") is True for row in result["groups"].values())
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print(json.dumps({"complete": result["complete"], "groups_passed": result["groups_passed"],
                      "model_calls": 0, "native_calls": 0, "training_updates": 0}))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

