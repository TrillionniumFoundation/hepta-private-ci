"""Independent finite counting reference; no Torch, candidate sampler, or model imports."""
from collections import Counter
from fractions import Fraction as F
import itertools
import json
from pathlib import Path


PLAN = {"grid": 4, "lanes": 2, "coordinates": 2, "lhs_atoms": 64,
        "iid_atoms": 256, "named_checks": 204}


def encoded(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encoded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(v) for v in value]
    return value


def moments(values):
    mean = sum(values, F(0)) / len(values)
    return mean, sum(((x-mean)**2 for x in values), F(0)) / len(values)


def statistics(atom):
    high = [int(row[0] >= 2) for row in atom]
    coefficient = [F(value, 2) for value in high]
    scores = [F(2 if value else -2) for value in high]
    zero = sum((a*s for a, s in zip(coefficient, scores)), F(0)) / 2
    loo = sum(((coefficient[i]-coefficient[1-i])*scores[i] for i in range(2)), F(0)) / 2
    parity = F(sum(int((row[0] >= 2) == (row[1] >= 2)) for row in atom), 2)
    return zero, loo, parity


def run(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    checks, records, summary = [], [], {}
    def check(name, actual, expected):
        row = dict(name=name, actual=encoded(actual), expected=encoded(expected), passed=actual == expected)
        checks.append(row)
        if not row["passed"]:
            (output / "FAILED.json").write_text(json.dumps(row, sort_keys=True) + "\n")
            raise AssertionError(row)
    # A coordinate is a uniformly weighted assignment of the two strata and two within-stratum cells.
    coordinate_atoms = [tuple(2*p[i]+j[i] for i in range(2))
                        for p in ((0, 1), (1, 0)) for j in itertools.product(range(2), repeat=2)]
    lhs = [tuple((first[i], second[i]) for i in range(2))
           for first in coordinate_atoms for second in coordinate_atoms]
    iid = [(tuple(row[:2]), tuple(row[2:])) for row in itertools.product(range(4), repeat=4)]
    for name, law, size in (("lhs", lhs, 64), ("iid", iid, 256)):
        check(name+".support", len(law), size)
        for lane in range(2):
            marginal = Counter(atom[lane] for atom in law)
            for cell_pair in itertools.product(range(4), repeat=2):
                check(f"{name}.marginal.{lane}.{cell_pair}", F(marginal[cell_pair], size), F(1, 16))
        values = [statistics(atom) for atom in law]
        zero, loo, parity = [moments([row[j] for row in values]) for j in range(3)]
        check(name+".zero.mean", zero[0], F(1, 2))
        check(name+".loo.mean", loo[0], F(1 if name == "lhs" else 1, 1 if name == "lhs" else 2))
        check(name+".parity.mean", parity[0], F(1, 2))
        check(name+".parity.variance", parity[1], F(1, 4 if name == "lhs" else 8))
        summary[name] = dict(zero=zero, loo=loo, parity=parity)
        records += [dict(law=name, cells=atom, mass=F(1, size), zero=v[0], loo=v[1], parity=v[2])
                    for atom, v in zip(law, values)]
    for index, atom in enumerate(lhs):
        for coordinate in range(2):
            check(f"lhs.strata.{index}.{coordinate}", sorted(row[coordinate]//2 for row in atom), [0, 1])
    grid_probability = sum(F(1, 4) for cell in range(4) if F(2*cell+1, 8) < F(1, 3))
    check("finite_grid.probability", grid_probability, F(1, 4))
    check("finite_grid.bias", grid_probability-F(1, 3), -F(1, 12))
    if len(checks) != PLAN["named_checks"] or len(records) != 320:
        raise AssertionError("Declared finite counting scope changed")
    result = dict(schema="hepta.ndu.coupling-fraction.v1", passed=True, plan=PLAN,
                  checks=checks, summary=summary, atoms=records,
                  scope="Finite uniform grid only; LHS is not independent across lanes or universally lower variance")
    (output / "RESULT.json").write_text(json.dumps(encoded(result), indent=2, sort_keys=True) + "\n")
    return result
