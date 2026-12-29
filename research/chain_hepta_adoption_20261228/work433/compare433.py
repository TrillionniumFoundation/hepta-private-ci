"""Disentangle rounding at a coordinate from quantizing the final single readout."""
from fractions import Fraction
from pathlib import Path
import json
import runpy
import sys

P = Path(__file__).resolve().parent


def main(path):
    reference = runpy.run_path(str(P/"reference433.py"))
    check = reference["check"]
    plan = json.loads((P/"plan433.json").read_bytes())
    weights, rates = reference["tables"](path)
    ticks = reference["ref"](path)
    check(ticks == plan["ticks"], "frozen reference")
    key = "q61_minus_weighted_visible_then_q61"
    differences = []
    for i, row in enumerate(ticks):
        h = [reference["point"](i, j, r)[1] for j,r in enumerate(rates)]
        visible = [round(Fraction(a, 1<<48)) for a in h]
        exact = sum(c*x for c,x in zip(weights,h))
        coarse = sum(c*y for c,y in zip(weights,visible))
        check(exact == row["q120"] and round(Fraction(coarse,1<<48)) == row["per_coordinate_q24"],
              "projections")
        # A direct Q72 state, a rounded per-cell Q24 readout, and a rounded final Q24
        # scalar are three distinct mathematical paths. Report the differences in Q61.
        check(abs(exact-(coarse<<48)) <= 1<<95, "nonnegative normalized mass")
        delta = row["q61"]-round(Fraction(coarse,1<<11))
        check(abs(delta) <= (1<<36)+1, "nearest bound")
        differences.append(dict(index=i+1, q61_minus_final_q24_lifted=row["q61"]-(row["q24"]<<37),
                                early_q61_rounding_delta=row["q61"]-row["per_coordinate_q61"],
                                final_q24_delta=row["q24"]-row["per_coordinate_q24"], **{key:delta}))
    return dict(max_abs_q120=max(abs(t["q120"]) for t in ticks),bound=1<<123,
                signed_values=[t["q61"] for t in ticks], differences=differences,
                distinct_direct_vs_visible=sum(x[key]!=0 for x in differences), observed_steps=len(ticks))


if __name__ == "__main__":
    path = Path(sys.argv[1]) if sys.argv[1:] else P.parent/"work427/inputs427.json"
    print(json.dumps(main(path),indent=2,sort_keys=True))
