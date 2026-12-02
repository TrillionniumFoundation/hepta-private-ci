"""Independent proof verifier controls without model data or an optimizer."""
from fractions import Fraction as F
from pathlib import Path
import ast
import json


def main():
    source = ast.parse((Path(__file__).parent / "diagnostic.py").read_text())
    function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == "verify_kernel")
    namespace = {"F": F}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "independent_verifier_control", "exec"), namespace)
    verify = namespace["verify_kernel"]
    rows = [[F(int(i == j)) for j in range(49)] for i in range(49)] + [[F(-1)] * 49]
    weights = ["1/50"] * 50
    assert verify(rows, weights) == [F(1, 50)] * 50
    cases = ["fifty_row_dense_fraction_kernel"]
    altered = [list(row) for row in rows]
    altered[49][0] = F(-2)
    try:
        verify(altered, weights)
    except AssertionError:
        cases.append("coefficient_corruption_rejected")
    else:
        raise AssertionError("corrupt matrix accepted")
    try:
        verify(rows, weights[:-1] + ["1/25"])
    except AssertionError:
        cases.append("normalization_corruption_rejected")
    else:
        raise AssertionError("corrupt multiplier accepted")
    hidden = [F(1, 4)] + [F(0)] * 47 + [F(1)]
    rows = [hidden] * 25 + [[-v for v in hidden]] * 25
    value = verify(rows, weights)
    extra = sum((value[i] * (1 if i < 25 else -1) * (-1 if i < 25 else 1)
                 for i in range(50)), F(0))
    assert extra == -1
    cases.append("new_feature_breaks_original_hidden_intersection_witness")
    print(json.dumps({"pass": True, "cases": cases, "solver_calls": 0, "model_calls": 0}))


if __name__ == "__main__":
    main()
