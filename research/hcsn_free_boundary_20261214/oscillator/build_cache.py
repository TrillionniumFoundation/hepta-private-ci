"""Prepare fixed-centre coefficients once, before freezing an experiment."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE.parent / "liquidity_field_table_v1.json"


def prepare():
    raw = TABLE.read_bytes()
    table = json.loads(raw)
    matrix = table["chebyshev_coefficients"]
    exact = [sum((Fraction(matrix[j][k]) * s for j, s in ((0, 1), (2, -1), (4, 1), (6, -1))), Fraction())
             for k in range(64)]
    values = list(map(float, exact))
    error = max(abs(Fraction(v) - e) for v, e in zip(values, exact))
    return {"schema": "hcsn-fixed-centre-cache-v1",
            "source_table_sha256": hashlib.sha256(raw).hexdigest(),
            "construction": "At normalized liquidity0, T0..T6=(1,0,-1,0,1,0,-1). Each exact binary-rational sum is rounded once to binary64.",
            "theorem_field": "The saved rounded cache coefficients are treated as exact real constants. Their positivity bounds are checked independently by exact Bernstein coefficients.",
            "coefficient_values": values, "coefficient_hex": [v.hex() for v in values],
            "state_scale": table["state_scale"], "liquidity": table["liquidity_mid"],
            "max_coefficient_rounding_error": {"numerator": str(error.numerator),
                "denominator": str(error.denominator), "approximate_display_only": float(error)},
            "scope": "A fixed-centre approximate channel field; not a uniform approximation certificate for the original financial model."}


if __name__ == "__main__":
    result = prepare()
    with (HERE / "centre_coefficients.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"source_table_sha256": result["source_table_sha256"],
                      "max_rounding_error": result["max_coefficient_rounding_error"]["approximate_display_only"]}))
