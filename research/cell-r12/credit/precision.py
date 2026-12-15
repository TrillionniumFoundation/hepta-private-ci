"""A declared numerical example of precision and censoring, not task performance."""
import argparse
import json
from fractions import Fraction as F
from pathlib import Path

from bound import lower_gain, variance_gain

HERE = Path(__file__).resolve().parent


def run():
    n, alpha = 512, F(1, 8800)
    values = [F(9, 10) if i % 2 == 0 else F(-7, 10) for i in range(n)]
    rows = []
    for missing in (0, 5, 26, 51):
        observed = n-missing
        counts = [sum(i % 2 == a for i in range(observed, n)) for a in (0, 1)]
        fixed = lower_gain(n, sum(values[:observed])-missing, F(1), alpha)/n
        var = variance_gain(F(observed, 10), F(0),
                            [(counts[0], F(-9, 5), F(1, 5)),
                             (counts[1], F(-1, 5), F(9, 5))], F(1, 10), F(19, 10), alpha)/n
        rows.append(dict(missing=missing, fixed_lower=float(fixed), variance_lower=float(var)))
    return dict(construct_only=True, alpha=str(alpha), n=n, raw_parent="1/20", raw_child="3/20",
                development_center="1/10", development_gain="1/10", rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    result = run()
    path = HERE/"precision.json"
    if args.generate:
        path.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    assert json.loads(path.read_text()) == result
    print(json.dumps(result, sort_keys=True))
