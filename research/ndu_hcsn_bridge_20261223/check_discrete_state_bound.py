"""Exact rational checks for the frozen RK4 linear part; no trajectories/data."""
import argparse
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path

PHASE_SHA = "7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00"
BRIDGE_SHA = "83af33e9b6bab95ea561d251c76ac47d0a5553f47ee8a477f52550df657c0e60"
SOURCE_REF = "17568f4011b1947a3731dbc764689244b6ef0ac5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def assignments(nodes):
    result = {}
    for node in nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
        else:
            continue
        try:
            result[name] = ast.literal_eval(node.value)
        except (ValueError, TypeError):
            continue
    return result


def rational(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def check(reference_root):
    here = Path(__file__).resolve().parent
    manifest_raw = (here / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    assert manifest["source_ref"] == SOURCE_REF
    source = {}
    for name, identity in manifest["files"].items():
        raw = (reference_root / name).read_bytes()
        assert len(raw) == identity["bytes"] and sha(raw) == identity["sha256"], name
        source[name] = raw
    phase_raw = source["fixed_upper_phase_20261222/phase.py"]
    bridge_raw = (here / "bridge.py").read_bytes()
    assert sha(phase_raw) == PHASE_SHA and sha(bridge_raw) == BRIDGE_SHA
    phase_tree = ast.parse(phase_raw)
    cell = next(node for node in phase_tree.body if isinstance(node, ast.ClassDef) and node.name == "PhaseCell")
    physical = assignments(cell.body)
    profile = assignments(ast.parse(bridge_raw).body)
    d, epsilon, gamma = (Fraction.from_float(float(physical[key]))
                         for key in ("damping", "epsilon", "gamma"))
    dt, substeps = float(profile["DT"]), profile["SUBSTEPS"]
    assert type(substeps) is int and substeps > 0
    h_float = dt / substeps
    h = Fraction.from_float(h_float)
    assert d > 0 and epsilon > 0 and gamma > 0 and h > 0
    assert d == epsilon * gamma, "The normal-matrix formula requires d=epsilon*gamma"
    # R4(x+i*y)=real+i*y*imaginary_over_y. All coefficients below are exact.
    x, y2 = -d*h, epsilon*h*h
    real = 1+x+(x*x-y2)/2+(x**3-3*x*y2)/6+(x**4-6*x*x*y2+y2*y2)/24
    imaginary_over_y = 1+x+x*x/2-y2/6+x**3/6-x*y2/6
    q2 = real*real+y2*imaginary_over_y*imaginary_over_y
    q_upper, alpha_upper = Fraction("0.995013"), Fraction("0.016584")
    sqrt_epsilon_upper, beta_upper = Fraction("0.316228"), Fraction("0.015944")
    gain_upper = Fraction("3.197113")
    alpha2 = h*h*(d*d+epsilon)
    beta_bound = h*sqrt_epsilon_upper*(1+alpha_upper/2+alpha_upper**2/6+alpha_upper**3/24)
    actual_gain_bound = beta_upper/(1-q_upper)
    checks = dict(normal_linear_part=d == epsilon*gamma,
        strict_linear_step_contraction=0 < q2 < q_upper*q_upper < 1,
        alpha_upper_valid=alpha2 < alpha_upper**2,
        epsilon_root_upper_valid=epsilon < sqrt_epsilon_upper**2,
        forcing_coefficient_upper_valid=beta_bound < beta_upper,
        asymptotic_gain_upper_valid=actual_gain_bound < gain_upper)
    assert all(checks.values())
    with localcontext() as context:
        context.prec = 50
        q2_decimal = Decimal(q2.numerator)/Decimal(q2.denominator)
        decimal_display = dict(q_squared=str(q2_decimal), q=str(q2_decimal.sqrt()))
    return dict(schema="hepta.ndu.hcsn-bridge.discrete-state-bound.v1", passed=True,
        source_ref=SOURCE_REF, source_sha256={name: sha(raw) for name, raw in source.items()},
        bridge_sha256=sha(bridge_raw), manifest_sha256=sha(manifest_raw),
        checker_sha256=sha(Path(__file__).read_bytes()),
        document_sha256=sha((here / "DISCRETE_STATE_BOUND_ZH.md").read_bytes()),
        binary64=dict(dt_hex=dt.hex(), substeps=substeps, h_hex=h_float.hex(),
                      damping_hex=float(d).hex(), epsilon_hex=float(epsilon).hex(), gamma_hex=float(gamma).hex()),
        exact_rationals=dict(q_squared=rational(q2), alpha_squared=rational(alpha2),
                            beta_bound=rational(beta_bound), gain_bound=rational(actual_gain_bound)),
        rational_upper_constants=dict(q=str(q_upper), alpha=str(alpha_upper),
            sqrt_epsilon=str(sqrt_epsilon_upper), beta=str(beta_upper), gain=str(gain_upper)),
        decimal_display_only=decimal_display, checks=checks,
        dataset_rows_read=0, trajectories_integrated=0, parameter_updates=0,
        scope="Exact comparisons for the real-arithmetic RK4 map with frozen binary64 coefficients; not a full nonlinear contraction, floating-point rounding-error proof, interior/Hopf guarantee, or gradient bound.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.reference_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps(dict(passed=True, output_sha256=sha(args.output.read_bytes()),
                          q_upper="0.995013", beta_upper="0.015944", gain_upper="3.197113")))
