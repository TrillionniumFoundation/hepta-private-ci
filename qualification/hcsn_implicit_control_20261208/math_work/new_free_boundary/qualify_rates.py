"""Independent first-passage-mean check of target-rate cost compilation."""
from dataclasses import asdict, replace
import hashlib
from itertools import product
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad

from model import Contract, Solution
from rate_compiler import compile_rate, stationary_rate


HERE = Path(__file__).resolve().parent


def qualify():
    rows = []
    for mu, sigma, delay, cost in product((-.6, -.15), (.3, .8), (0., .1), (.02, .1, .5)):
        target_contract = Contract(drift=mu, volatility=sigma, delay=delay, reset_cost=cost)
        teacher = Solution(target_contract)
        target = 1/(delay+teacher.gap/(-mu))
        result = compile_rate(replace(target_contract, reset_cost=.8), target)
        learned = result["solution"]
        g = learned.gap

        def mean_integrand(t):
            if t == 0:
                return 0.
            return g/(sigma*math.sqrt(2*math.pi*t))*math.exp(-(g+mu*t)**2/(2*sigma*sigma*t))

        mean, quadrature_error = quad(mean_integrand, 0., np.inf, epsabs=1e-11, epsrel=1e-11, limit=300)
        oracle_rate = 1/(delay+mean)
        error = abs(oracle_rate-target)
        assert error <= 1e-9 and abs(result["boundary_residual"]) <= 1e-11
        rows.append({"reference_contract": asdict(target_contract),
                     "source_cost_before_edit": .8, "compiled_cost": result["compiled_cost"],
                     "target_rate": target, "achieved_formula_rate": stationary_rate(learned),
                     "oracle_first_passage_mean": mean, "oracle_rate": oracle_rate,
                     "oracle_rate_error": error, "quadrature_error_estimate": quadrature_error,
                     "boundary_residual": result["boundary_residual"]})
    rejects = []
    for name, contract, target in (
        ("zero drift cannot sustain positive-gap tonic rate", Contract(drift=0), 1.),
        ("positive drift can escape forever", Contract(drift=.1), 1.),
        ("refractory ceiling", Contract(delay=.1), 10.),
        ("nonpositive cost required by requested rate", Contract(delay=.1), 9.999),
    ):
        try:
            compile_rate(contract, target)
        except ValueError as error:
            rejects.append({"case": name, "message": str(error)})
        else:
            raise AssertionError("Unsafe rate target accepted: "+name)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (HERE/"model.py", HERE/"rate_compiler.py", HERE/"qualify_rates.py")}
    return {"schema": "hcsn.qvi-rate-compiler.v1", "status": "PASS", "source_hashes": hashes,
            "summary": {"target_contracts": len(rows), "direct_parameter_edits": len(rows),
                        "max_oracle_rate_error": max(r["oracle_rate_error"] for r in rows),
                        "max_boundary_residual": max(abs(r["boundary_residual"]) for r in rows)},
            "cases": rows, "refused_targets": rejects}


if __name__ == "__main__":
    path = HERE/"RATE_RESULTS.json"
    if path.exists():
        raise SystemExit("Refusing to overwrite RATE_RESULTS.json")
    result = qualify()
    path.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result["summary"], indent=2))
