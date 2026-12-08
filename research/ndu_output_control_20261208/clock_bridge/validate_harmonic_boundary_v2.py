"""Minimal boundary qualification for the isolated positive-output revision."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unchanged_clock_ast(path):
    module = ast.parse(path.read_text())
    body = []
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name == "harmonic_value":
            continue
        if isinstance(node, ast.Assign) and any(isinstance(n, ast.Name) and n.id == "PROFILE" for n in node.targets):
            continue
        body.append(node)
    return ast.dump(ast.Module(body=body, type_ignores=[]), include_attributes=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--previous-wrapper-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Boundary qualification is immutable")
    sys.path.insert(0, str(args.source_root))
    import sampled_control_bridge_v2 as candidate
    old = args.previous_wrapper_root / "sampled_control_bridge_v1.py"
    new = Path(candidate.__file__)
    assert unchanged_clock_ast(old) == unchanged_clock_ast(new)
    rows = []

    def accepted(name, probabilities, values, instant, continuation, expected):
        actual = candidate.harmonic_value(probabilities, values, instant=instant, continuation=continuation)
        assert abs(actual - expected) < 1e-14
        rows.append({"case": name, "status": "accepted", "value": actual})

    def rejected(name, probabilities, values, instant, continuation):
        try:
            candidate.harmonic_value(probabilities, values, instant=instant, continuation=continuation)
        except (ValueError, FloatingPointError) as exc:
            rows.append({"case": name, "status": "rejected", "exception": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("Invalid recursive domain was admitted: " + name)

    accepted("zero_mass_zero_value", [0, 1], [0, 2], 0.25, 0.5, 1.25)
    rejected("negative_probability", [-0.1, 1.1], [1, 2], 0, 1)
    rejected("mass_not_normalized", [0.2, 0.7], [1, 2], 0, 1)
    rejected("zero_value_on_positive_support", [0.5, 0.5], [0, 2], 0, 1)
    rejected("negative_recursive_output", [1], [2], -3, 1)
    rejected("zero_recursive_output", [1], [2], -2, 1)
    accepted("beta_zero_positive_instant", [1], [2], 0.75, 0, 0.75)
    rejected("beta_zero_nonpositive_instant", [1], [2], 0, 0)
    rejected("nonfinite_recursive_output", [1], [1e308], 1e308, 1)
    result = {
        "schema": "hepta.research.positive-harmonic-boundary-qualification.v2",
        "status": "passed", "candidate_profile": candidate.PROFILE,
        "previous_wrapper_sha256": sha(old), "candidate_wrapper_sha256": sha(new),
        "validator_sha256": sha(Path(__file__)), "cases": rows,
        "clock_ast_unchanged_except_profile_and_harmonic_helper": True,
        "clock_parity_qualification_rerun": False,
        "model_instantiations": 0, "optimizer_steps": 0, "TEST_used": False,
        "scope": "positive harmonic support/output contract only; prior v1 evidence remains immutable",
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "cases": len(rows),
                      "output": str(args.output), "sha256": sha(args.output)}))


if __name__ == "__main__":
    main()
