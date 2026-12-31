"""Exact saved-source contract review; no HCSN evaluator or network execution."""
import argparse
import ast
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

SOURCE_COMMIT = "f01bb23699b245175e4946e4be137035b1bcd5f0"
COMPILER_SHA = "95604a7372aed202d00fecc6be15937b025d8c37cf6fcc738d0a43949d2adebd"


def check(repo):
    base = repo / "tools/hcsn/coupled_stationary_field_20261230_r9"
    raw = (base / "compile_fields.py").read_bytes()
    status = json.loads((base / "STATUS.json").read_text())
    actual_sha = hashlib.sha256(raw).hexdigest()
    assert actual_sha == COMPILER_SHA == status["compiler_sha256"]
    assert len(raw) == status["compiler_bytes"]
    ast.parse(raw.decode())
    a, h, w, lo, hi = F(17, 20), F(1, 5), F(201, 1000), F(1, 4), F(7, 10)
    rlo = (lo-w) / (a+h*(lo-w))
    rhi = (hi+w) / (a+h*(hi+w))
    lam = a*(lo+w)**2 / ((lo-w)**2*(a+h*(lo+w))**2)
    q = lam / 500
    radius = max(abs(rlo-F(1, 2)), abs(rhi-F(1, 2)))
    margin = radius / 500
    root_lo, root_hi = F(2441, 9000), F(6059, 9000)
    checks = {
        "compiler_bytes_and_sha_match_status": True,
        "python_ast_valid": True,
        "positive_margin": 0 < w < lo < hi,
        "rate_box": 0 < rlo < F(1, 2) < rhi < 1/h,
        "weighted_uniform_contraction": q < 1,
        "root_all_box_margin": lo < root_lo-margin and root_hi+margin < hi,
        "protected_edit_norm": 2*F(1, 200)**2+2*F(1, 400)**2 == F(1, 16000),
    }
    eps = F(1, 10)
    x = [F(1, 2), F(1, 2)]
    x[0] = F(1, 4) + x[1]/2 + eps
    x[1] = F(1, 4) + x[0]/2 + eps
    error = max(abs(value-F(1, 2)) for value in x)
    floor = eps/(1-F(1, 2))
    checks.update({
        "counterexample_preserves_rate_box": 0 <= F(1, 4)-eps < F(3, 4)+eps <= 1,
        "unshifted_noisy_first_cycle_bound_fails": error > eps,
        "shifted_noise_floor_covers_counterexample": error <= floor,
    })
    assert all(checks.values())
    return {
        "schema": "hepta.cell.r9-independent-exact-review.v1",
        "source_commit": SOURCE_COMMIT,
        "compiler_sha256": actual_sha,
        "checks": checks,
        "all_checks": True,
        "rate_box": [str(rlo), str(rhi)],
        "lipschitz": str(lam),
        "q": str(q),
        "root_box_margin": str(margin),
        "counterexample": {
            "map": "T(x1,x2)=(1/4+x2/2,1/4+x1/2)",
            "box": "[0,1]^2", "q": "1/2", "B": 2, "delay": 0,
            "initial": "(1/2,1/2)", "per_coordinate_error": "1/10",
            "after_one_cycle": list(map(str, x)),
            "actual_error": str(error), "unshifted_claimed_error": str(eps),
            "noise_floor": str(floor),
        },
        "corrected_envelope": "S=epsilon/(1-q); M0=max(0,E_initial-S); E_k=S+q^k*M0",
        "new_ode_or_financial_or_network_forward_calls": 0,
        "note": "Counterexample is exact algebra on a fixed affine contraction; not HCSN network execution.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = check(args.repo)
    raw = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(raw)
    print(raw, end="")


if __name__ == "__main__":
    main()
