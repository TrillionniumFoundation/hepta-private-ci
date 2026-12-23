"""Check exact profile inequalities for the real-arithmetic RK4 inverse proof."""
import argparse
import ast
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def literals(path, class_name=None):
    body = ast.parse(path.read_text()).body
    if class_name:
        body = next(node.body for node in body
                    if isinstance(node, ast.ClassDef) and node.name == class_name)
    result = {}
    for node in body:
        targets = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) else [])
        if len(targets) == 1 and isinstance(targets[0], ast.Name):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            if isinstance(value, (float, int)) and not isinstance(value, bool):
                result[targets[0].id] = F(value)
    return result


def check(reference_root):
    local = Path(__file__).resolve().parent
    manifest = json.loads((local/"SOURCE_MANIFEST.json").read_text())
    source_hashes = {}
    for name, identity in manifest["files"].items():
        raw = (reference_root/name).read_bytes()
        assert len(raw) == identity["bytes"] and sha(raw) == identity["sha256"], name
        source_hashes[name] = sha(raw)
    physics = literals(reference_root/"fixed_upper_cost_20261222/fixed_upper.py", "FixedUpperModel")
    cell = literals(reference_root/"fixed_upper_phase_20261222/phase.py", "PhaseCell")
    bridge = literals(local/"bridge.py")
    assert {k: physics[k] for k in ("mu", "diffusion", "discount", "reward", "upper")} == {
        "mu": F(-1, 2), "diffusion": F(1, 32), "discount": F(1, 2),
        "reward": F(1), "upper": F(7, 4)}
    assert cell["boundary"] == F(-1, 2) and cell["restoring"] == cell["gamma"] == 1
    assert cell["damping"] == cell["epsilon"] and cell["epsilon"] > 0
    assert cell["boundary"] < physics["reset"] < physics["upper"] and physics["delay"] > 0
    assert 0 <= bridge["RISK_WEIGHT"] < F(313, 50)
    assert bridge["SUBSTEPS"] == 2 and 0 < bridge["DT"]/2 < F(51, 1000)
    assert 2**2 < 5 and F(89, 40)**2 < 5 < F(9, 4)**2
    assert cell["damping"]**2+cell["epsilon"] < F(1, 3)**2
    call_normalizer_lower = 2*(F(9, 4)-F(1, 16)-F(10, 9))
    assert call_normalizer_lower == F(155, 72) > 0
    call_slope_upper = 2/call_normalizer_lower
    assert call_slope_upper == F(144, 155)
    field_lipschitz_upper = F(1, 3)+call_slope_upper+F(313, 50)*F(1, 2)
    assert field_lipschitz_upper < F(22, 5)
    alpha_upper = F(51, 1000)*F(22, 5)
    assert alpha_upper == F(561, 2500) < F(9, 40)
    rho_upper = sum((F(9, 40)**k/F(math.factorial(k)) for k in range(1, 5)), F(0))
    assert rho_upper < F(13, 50) < 1
    quantities = dict(call_normalizer_lower=call_normalizer_lower,
        call_slope_upper=call_slope_upper, risk_slope_upper=F(1, 2),
        field_lipschitz_upper=field_lipschitz_upper, alpha_upper=alpha_upper,
        rk4_residual_lipschitz_upper=rho_upper, simple_residual_upper=F(13, 50))
    return dict(schema="hepta.ndu.hcsn-bridge.real-rk4-inverse-profile.v1", passed=True,
        mathematical_object="Exact analytic channels and real-arithmetic RK4; not IEEE map injectivity",
        source_ref=manifest["source_ref"], reference_sha256=source_hashes,
        local_source_sha256={"bridge.py": sha((local/"bridge.py").read_bytes()),
                             Path(__file__).name: sha(Path(__file__).read_bytes())},
        exact_inequalities={name: dict(numerator=value.numerator, denominator=value.denominator)
                            for name, value in quantities.items()},
        analytic_premises="Endpoint-positive exponential decomposition and C1 constant extension proved in the note",
        trajectories_sampled=0, training_or_evaluation_rows_read=0,
        full_machine_rounding_claim=False, uniform_network_condition_number_claim=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = check(args.reference_root)
    with args.output.open("x") as handle:
        handle.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2))
