"""Read-only probability bounds for frozen amplitudes; no model/fit imports."""
import argparse
from decimal import Decimal, localcontext, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import numpy as np

PREC = 80
STEPS = 60
U32, U64 = F(1, 2**24), F(1, 2**53)
G128, G127, G130 = 128*U32/(1-128*U32), 127*U64/(1-127*U64), 130*U64/(1-130*U64)
TINY32 = F(1, 2**150)
UNDERFLOW = 256*TINY32/(1-128*U32)
CACHE_ERROR = F(1, 10**10)
PKEYS = ("teacher_hidden", "teacher_selected_logits", "teacher_frozen_logmass", "teacher_labels", "writable")
FKEYS = ("centers", "radii2", "labels", "amplitudes", "norms2", "margins", "old_targets")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ff(x):
    return F.from_float(float(x))


def uf(x):
    return F(int(x["numerator"]), int(x["denominator"]))


def rec(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator), "approximate_F64": float(x)}


def sqrt_interval(x):
    scale = 2**60
    n = math.isqrt(x.numerator*scale*scale//x.denominator)
    lo = F(n, scale)
    hi = lo if lo*lo == x else F(n+1, scale)
    assert lo*lo <= x <= hi*hi
    return lo, hi


def softplus_up(x):
    with localcontext() as c:
        c.prec, c.rounding = PREC, ROUND_CEILING
        d = Decimal(x.numerator)/Decimal(x.denominator)
        return (Decimal(1)+d.exp().next_plus()).ln().next_plus()


def margin_interval(masses, target):
    ends = []
    for rounding, step in ((ROUND_FLOOR, "next_minus"), (ROUND_CEILING, "next_plus")):
        with localcontext() as c:
            c.prec, c.rounding = PREC, rounding
            total = Decimal(0)
            for x in masses:
                d = Decimal(x.numerator)/Decimal(x.denominator)
                total += getattr(d.exp(), step)()
            val = getattr(total.ln(), step)()
            val -= Decimal(target.numerator)/Decimal(target.denominator)
            ends.append(F(val))
    assert ends[0] <= ends[1]
    return ends


def alpha_lower(rho):
    with localcontext() as c:
        c.prec, c.rounding = PREC, ROUND_CEILING
        d = Decimal(rho.numerator)/Decimal(rho.denominator)
        return -F(d.ln().next_plus())


def probability_down(loss):
    with localcontext() as c:
        c.prec, c.rounding = PREC, ROUND_FLOOR
        return str((-loss).exp().next_minus())


def arrays(path, keys):
    with np.load(path, allow_pickle=False) as z:
        return {key: z[key].copy() for key in keys}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "field", "fit-result", "geometry", "head-bounds", "manifest", "output"):
        ap.add_argument("--"+name, required=True, type=Path)
    a = ap.parse_args()
    if a.output.exists():
        raise FileExistsError("no result overwrite")
    start, cpu = time.monotonic(), time.process_time()
    paths = {"parent": a.parent, "field": a.field, "fit_result": a.fit_result,
             "geometry": a.geometry, "head_bounds": a.head_bounds, "source": Path(__file__)}
    before = {k: sha(p) for k, p in paths.items()}
    assert before == json.loads(a.manifest.read_text())["sha256"]
    p, f = arrays(a.parent, PKEYS), arrays(a.field, FKEYS)
    fit, geo, head = [json.loads(x.read_text()) for x in (a.fit_result, a.geometry, a.head_bounds)]
    assert fit["candidate_sha256"] == before["field"]
    assert fit["parent_statistics_sha256"] == before["parent"]
    assert head["input_source_sha256"]["field"] == before["field"]
    assert head["input_source_sha256"]["parent"] == before["parent"]
    assert head["completed"] and head["source_inputs_unchanged"]
    assert head["head_raw_sha256"] == "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6"
    assert head["head_shape"] == [50304, 128] and head["head_dtype"] == "float32"
    assert head["head_storage_dtype"] == "float16"
    assert f["centers"].dtype == np.float32 and f["centers"].shape == (33, 128)
    assert np.array_equal(f["centers"], p["teacher_hidden"])
    assert np.array_equal(f["labels"], p["teacher_labels"])
    assert all(np.isfinite(x).all() for x in f.values()) and np.all(f["amplitudes"] >= 0)
    w = p["writable"]
    assert np.all(w[1:] > w[:-1])
    pos = np.searchsorted(w, f["labels"])
    assert np.array_equal(w[pos], f["labels"])
    M = uf(head["maximum_row_norm_upper"])
    cells, errors = [], []
    for i in range(33):
        q = sum((ff(x)**2 for x in f["centers"][i]), F(0))
        qb, r2 = ff(f["norms2"][i]), ff(f["radii2"][i])
        gc, hc = geo["cells"][i], head["target_bounds"][i]
        assert q == uf(gc["exact_norm_squared"]) and r2 == uf(gc["stored_radius_squared"])
        assert qb == ff(gc["F64_norm_squared"]) and q > r2 > 0 and qb > 0
        assert hc["step"] == i and hc["token_id"] == int(f["labels"][i])
        rlo, rhi = sqrt_interval(r2)
        _, n = sqrt_interval(q)
        target = ff(p["teacher_selected_logits"][i, pos[i]])
        assert target == ff(f["old_targets"][i])
        masses = [ff(x) for j, x in enumerate(p["teacher_selected_logits"][i]) if j != pos[i]]
        masses.append(ff(p["teacher_frozen_logmass"][i]))
        low, high = margin_interval(masses, target)
        errors.append(max(abs(ff(f["margins"][i])-low), abs(ff(f["margins"][i])-high)))
        assert errors[-1] < F(1, 10**12)
        cells.append((q, qb, r2, rlo, rhi, n, ff(f["amplitudes"][i]), high, uf(hc["rival_lipschitz_upper"])))
    counts = {"loss_bound_calls": 0, "softplus_interval_calls": 0, "root_bisection_steps": 0}
    cache = {}

    def evaluate(mode, t):
        key = (mode, t)
        if key in cache:
            return cache[key]
        assert 0 <= t <= F(1, 2)
        values, radii, corrections, increments = [], [], [], []
        for q, qb, r2, rlo, rhi, n, amplitude, s, K in cells:
            eps = t*rhi
            dotlow = q-n*eps
            assert dotlow > 0
            if mode == "centered_affine_cache":
                correction = amplitude*(1-t*t)**2*dotlow/qb
                increment = K*eps
            else:
                ratio_d = (1+U64)*(1+G130)*t*t
                assert ratio_d < 1
                gate_low = (1-U64)**3*(1-ratio_d)**2
                dot_error = G127*n*(n+eps)
                ratio_low = (1-U64)*(dotlow-dot_error)/qb
                assert ratio_low > 0
                correction = amplitude*gate_low*ratio_low*(1-U64)**2
                ratio_up = (1+U64)*(q+n*eps+dot_error)/qb
                correction_up = amplitude*ratio_up*(1+U64)**2
                ec, eh = G128*M*n+UNDERFLOW, G128*M*(n+eps)+UNDERFLOW
                logit_up = M*(n+eps)+eh
                write_error = (U32+U64+U32*U64)*(logit_up+correction_up)+TINY32
                correction -= write_error
                increment = K*eps+2*(ec+eh)+CACHE_ERROR
            values.append(softplus_up(s+increment-correction))
            radii.append(t*rlo)
            corrections.append(correction)
            increments.append(increment)
        with localcontext() as c:
            c.prec, c.rounding = PREC, ROUND_CEILING
            loss = sum(values, Decimal(0))
        row = {"t": rec(t), "path_loss_upper_decimal": str(loss),
               "path_probability_lower_decimal": probability_down(loss),
               "hidden_ball_radius_min_lower": rec(min(radii)),
               "hidden_ball_radius_max_lower": rec(max(radii)),
               "minimum_correction_lower": rec(min(corrections)),
               "maximum_rival_increment_upper": rec(max(increments))}
        cache[key] = (F(loss), row)
        counts["loss_bound_calls"] += 1
        counts["softplus_interval_calls"] += 33
        return cache[key]

    modes = {}
    grid = [F(0), F(1, 10**6), F(1, 10**5), F(1, 10**4), F(1, 10**3), F(1, 100), F(1, 10), F(1, 2)]
    for mode in ("centered_affine_cache", "conditional_f32"):
        bounds = {}
        for label, rho in (("original_decimal_095", F(19, 20)), ("design_decimal_0951", F(951, 1000))):
            alpha = alpha_lower(rho)
            zero = evaluate(mode, F(0))
            if zero[0] > alpha:
                bounds[label] = {"center_bound_passed": False, "positive_radius_proved": False,
                    "failure_is_not_infeasibility": True, "center": zero[1], "alpha_lower": rec(alpha)}
                continue
            lo, hi = F(0), F(1, 2)
            if evaluate(mode, hi)[0] <= alpha:
                lo = hi
            else:
                for _ in range(STEPS):
                    mid = (lo+hi)/2
                    if evaluate(mode, mid)[0] <= alpha:
                        lo = mid
                    else:
                        hi = mid
                    counts["root_bisection_steps"] += 1
            bounds[label] = {"center_bound_passed": True, "positive_radius_proved": lo > 0,
                "safe_endpoint": evaluate(mode, lo)[1], "upper_bracket_t": rec(hi),
                "upper_bracket_is_only_bound_failure": True, "alpha_lower": rec(alpha), "rho_exact": rec(rho)}
        modes[mode] = {"boundaries": bounds, "grid": [evaluate(mode, t)[1] for t in grid]}
    assert before == {k: sha(pth) for k, pth in paths.items()}
    result = {"schema": "pft.local-field.frozen-amplitude-neighborhood-bound.v1",
        "completed": True, "input_source_sha256": before, "manifest_sha256": sha(a.manifest),
        "source_inputs_unchanged": True, "amplitudes_used": "stored deployed rounded amplitudes",
        "read_parent_members": list(PKEYS), "read_field_members": list(FKEYS),
        "model_forward_calls": 0, "head_forward_calls": 0, "candidate_fits": 0,
        "candidate_parameter_changes": 0, "third_panel_reads": 0,
        "decimal_precision": PREC, "root_steps_per_passing_bound": STEPS,
        "maximum_norm_upper": rec(M), "K_upper_min": rec(min(c[-1] for c in cells)),
        "K_upper_max": rec(max(c[-1] for c in cells)),
        "cached_margin_max_abs_difference": rec(max(errors)), "operation_counts": counts,
        "radius_definition": "Each i satisfies ||h_i-c_i|| <= t*sqrt(stored_radii2_i).",
        "centered_affine_scope": "Stored F32 selected logits and F64 frozen logmass define exact center intercept data; frozen head supplies slopes. Not an unconditional native GEMM theorem.",
        "conditional_f32_assumptions": {
            "hidden": "finite F32 vectors in the proved exact real balls",
            "head": "full F32 products/additions or FMA, nearest rounding, each 128-term dot path at most 128 roundings; no overflow or reduced-precision products",
            "adapter": "specified F64 arithmetic kernel, followed by F64 add and one F32 cast",
            "cached_frozen_logmass_error_abs_at_most": rec(CACHE_ERROR),
            "native_backend_and_cache_contract_independently_established": False},
        "decimal_contract": "Correctly rounded exp/ln plus adjacent representable endpoint and directed rational operations; no approximate float used in decisions.",
        "threshold_scope": "Exact decimal 19/20 and 951/1000. binary64 0.95 is smaller than 19/20.",
        "fit_provider_state_preserved": "failed; post-input confirmation not established",
        "not_claimed": ["token/input robustness", "semantic generalization", "third-panel success",
                        "historical weight recovery", "unconditional native F32 neighborhood proof"],
        "modes": modes, "software": {"python": platform.python_version(), "numpy": np.__version__},
        "wall_seconds": time.monotonic()-start, "cpu_seconds": time.process_time()-cpu}
    with a.output.open("x") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    summary = {"completed": True, "result_sha256": sha(a.output),
               "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"], "bounds": {}}
    for mode, data in modes.items():
        summary["bounds"][mode] = {}
        for label, bound in data["boundaries"].items():
            r = bound.get("safe_endpoint", bound.get("center"))
            summary["bounds"][mode][label] = {"positive_radius_proved": bound["positive_radius_proved"],
                "t": r["t"]["approximate_F64"], "minimum_hidden_radius_lower": r["hidden_ball_radius_min_lower"]["approximate_F64"],
                "maximum_hidden_radius_lower": r["hidden_ball_radius_max_lower"]["approximate_F64"],
                "path_probability_lower_decimal": r["path_probability_lower_decimal"]}
    print(json.dumps(summary, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
