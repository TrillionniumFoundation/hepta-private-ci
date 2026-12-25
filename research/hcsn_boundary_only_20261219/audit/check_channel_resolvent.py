"""Exact symbolic identities for the fixed-margin channel derivations."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path

import sympy as symbolic


def verify():
    margin, decay, diffusion, slope = symbolic.symbols("margin decay diffusion slope", positive=True)
    drift = symbolic.symbols("drift", real=True)
    discount = diffusion ** 2 * decay ** 2 / 2 - drift * decay
    discriminant = diffusion ** 2 * decay - drift
    coefficient = decay * discriminant
    amplitude = slope / (discount * decay)
    first_passage = symbolic.exp(-decay * margin)
    risk = (1 + decay * margin) * first_passage
    call = amplitude * (first_passage - 1 + decay * margin)

    def killed_generator(expression):
        return (drift * symbolic.diff(expression, margin)
                + diffusion ** 2 * symbolic.diff(expression, margin, 2) / 2
                - discount * expression)

    expressions = {
        "first_passage_homogeneous_equation": killed_generator(first_passage),
        "risk_source_equation": killed_generator(risk) + coefficient * first_passage,
        "call_running_reward_equation": killed_generator(call)
            + slope * (margin - drift / discount - 1 / decay),
        "dual_channel_identity": risk - 1 + (margin * symbolic.diff(call, margin) - call) / amplitude,
        "discount_partial_identity": risk - first_passage
            + coefficient * symbolic.diff(first_passage, decay) / discriminant,
        "time_payoff_coefficient": coefficient - discount - diffusion ** 2 * decay ** 2 / 2,
        "call_boundary_value": call.subs(margin, 0),
        "call_boundary_slope": symbolic.diff(call, margin).subs(margin, 0),
        "risk_boundary_value": risk.subs(margin, 0) - 1,
        "risk_boundary_slope": symbolic.diff(risk, margin).subs(margin, 0),
        "call_boundary_curvature": symbolic.diff(call, margin, 2).subs(margin, 0) - amplitude * decay ** 2,
        "risk_boundary_curvature": symbolic.diff(risk, margin, 2).subs(margin, 0) + decay ** 2,
    }
    checks = {name: symbolic.simplify(expression) == 0 for name, expression in expressions.items()}
    if not all(checks.values()):
        raise AssertionError("A symbolic channel identity failed: " + str(checks))
    normalized_margin = symbolic.symbols("normalized_margin", nonnegative=True)
    call_series = symbolic.series(symbolic.exp(-normalized_margin) - 1 + normalized_margin,
                                  normalized_margin, 0, 5)
    risk_series = symbolic.series((1 + normalized_margin) * symbolic.exp(-normalized_margin),
                                  normalized_margin, 0, 5)
    return {"checks": checks, "identities_checked": len(checks),
            "normalized_call_series": str(call_series), "risk_series": str(risk_series),
            "domain": "Real drift; positive diffusion, slope and decay; discount=diffusion**2*decay**2/2-drift*decay strictly positive. Fixed margin in discount partial derivative.",
            "scope": "Exact algebra only. Probability representations and limiting arguments are proved in CHANNEL_RESOLVENT_ZH.md; no Monte Carlo, fitting, experimental RNG or model-performance result."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    theory = Path(__file__).resolve().parents[1] / "CHANNEL_RESOLVENT_ZH.md"
    result = {"schema": "hcsn.channel-resolvent.algebra.v1", "recorded_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "sympy": symbolic.__version__, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "theory_sha256": hashlib.sha256(theory.read_bytes()).hexdigest(), **verify()}
    with arguments.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
