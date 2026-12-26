"""Freeze the distinct local integer backend without importing or executing it."""

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    target = HERE/"dyadic_taylor_micro_protocol_v1.json"
    if target.exists():
        raise FileExistsError("fresh frozen local-backend protocol required")
    original = HERE/"arb_taylor_micro_protocol_v1.json"
    expected = "42f2dfffcbbc8fe7325263a823f4a622d876889fee6d073fcce0e384b34862f0"
    if sha(original) != expected:
        raise ValueError("the original unexecuted Arb micro must remain unchanged")
    protocol = json.loads(original.read_text())
    protocol["schema"] = "hcsn-dyadic-fixed-four-branch-micro-protocol-v1"
    protocol.pop("python_flint_version")
    protocol.pop("dependency_policy")
    protocol["original_arb_protocol_sha256"] = expected
    protocol["frozen_before_any_local_integer_backend_execution"] = True
    protocol["backend_identity"] = "Pure Python integer intervals with exactly384 fractional bits; independent arithmetic implementation, shared frozen field and Taylor-Lagrange residual algorithm. This does not replace or pretend to execute the pending Arb protocol."
    protocol["source_sha256"].update({name: sha(ROOT/name) for name in
        ["theory/dyadic_interval_series.py", "theory/dyadic_taylor_micro.py",
         "theory/freeze_dyadic_taylor_micro.py", "theory/arb_taylor_micro_protocol_v1.json"]})
    protocol["backend_qualification"] = {
        "rational_interval_pairs": [
            [["-1/3", "2/7"], ["4/11", "5/9"]],
            [["-7/5", "-2/3"], ["-9/7", "-1/11"]],
            [["-1/8", "1/16"], ["-3/5", "7/13"]],
            [["1/17", "9/11"], ["-4/3", "-1/7"]],
            [["0", "0"], ["1/3", "1/3"]],
            [["17", "19"], ["1/257", "3/257"]]],
        "scalar_exp_arguments_rational": ["-4", "-1", "0", "1/8", "1", "6"],
        "independent_exp_reference_degree": 192,
        "series_order": 65, "series_exp_constant_rational": "1/8",
        "series_exp_linear_rational": "-1/16", "series_inverse_ratio_rational": "1/8",
        "scope": "Fixed scalar arithmetic cases, independent exact-rational scalar-exp enclosure, and all65 coefficients of exp(a+bv) and1/(1-cv). No parameter/sample tuning and no ODE integration."}
    protocol["cooperative_seconds"] = 540
    protocol["cpu_seconds_limit"] = 450
    protocol["execution_location"] = "Local scratch only, never concurrently on the official speech ROG host. A completed speech case takes review priority."
    protocol["cost_policy"] = "Stop at the frozen540s wall or450s process-CPU budget at a checkpoint, retain complete and partial cases. Do not change order/step/precision/points to turn a failure into a pass. No training-time speedup conclusion."
    protocol["scope"] = "Same four old samples, degree64, step1/128,384-bit endpoint/coefficient grids and2^-216 residual target. Separate pure-integer backend qualification plus four whole-interval residual checks. No cycle proof or replacement of the pending Arb result."
    for name in protocol["source_sha256"]:
        if name.endswith(".py"):
            compile((ROOT/name).read_text(), name, "exec")
    with target.open("x") as stream:
        json.dump(protocol, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"protocol": str(target), "sha256": sha(target),
                      "integer_backend_imported_or_executed": False,
                      "new_sources": {name: digest for name, digest in protocol["source_sha256"].items()
                                      if "dyadic" in name}}, indent=2))


if __name__ == "__main__":
    main()
