"""Strict B_ell nonzero anchor at the old proof's exact decimal parameters."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from interval_boundary_certificate import Interval, SCALE, matching

HERE = Path(__file__).resolve().parent
DECIMALS = [".08", ".02", ".27", "6.39", "61.68", ".23", ".035", "1"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    center = [Fraction(value) for value in DECIMALS]
    boundary, _, _, risk0, constraints = matching(center, Interval.point(center[6]))
    checks = {"positive_boundary_derivative": boundary.d.lo > 0,
              "positive_seven_constraints": all(v.v.lo > 0 for v in constraints)}
    files = [Path(__file__), HERE/"interval_boundary_certificate.py"]
    result = {"status": "certified" if all(checks.values()) else "inconclusive",
              "scope": "One exact decimal liquidity anchor, not the binary64-center interval or a quantified periodic-orbit perturbation radius.",
              "pinned_model": "experiments/hcsn_rollover_flow/theory/proof.cpp@1936e7e39c4f7ad82e2cb064086b5a04b290747d",
              "physical_parameters_decimal": DECIMALS, "integer_scale": str(SCALE),
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
              "checks": checks, "boundary": boundary.v.report(),
              "boundary_derivative": boundary.d.report(), "risk0_derivative": risk0.d.report(),
              "contact_constraints": [v.v.report() for v in constraints]}
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))
    if result["status"] != "certified":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
