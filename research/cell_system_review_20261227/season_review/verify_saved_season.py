"""Independently verify a frozen seven-cell result from its public score tables.

This performs integer/rational arithmetic only. It imports no Hepta research
module and does not train, select a deployment policy, or obtain new outcomes.
"""

from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys


FIXED = ("M8", "cache", "west", "left", "right", "switch", "tie_left", "both", "boost")
SELECTORS = ("guard", "gepa", "minimum", "recent")
COMPARATORS = FIXED + SELECTORS


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_bytes())


def run(directory):
    rows = [read(directory / f"season_score_{i}.json") for i in range(5)]
    summary = read(directory / "season_summary.json")
    limits = read(directory / "season_limit.json")
    rational = read(directory / "season_marginal.json")
    station_count = sum(len(r["table"]) for r in rows)
    require(station_count == 38, "frozen station count")
    mappings = []
    matrix = []
    for period, row in enumerate(rows):
        require(row["index"] == period, "period order")
        ids = dict(zip(FIXED, range(9))) | row["choice"]["choices"]
        ids["active"] = ids[row["active"]]
        ids["parent"] = ids[row["parent"]]
        require(set(row["table"]) == set(row["action_hash"]), "action coverage")
        for table in row["table"].values():
            require(len(table) == 9 and all(len(v) == 3 for v in table), "table shape")
            require(all(type(x) is int and x >= 0 for v in table for x in v), "integer observations")
            require(len({v[2] for v in table}) == 1, "matched observation charges")
        mappings.append(ids)
        cells = []
        for candidate in range(9):
            vector = []
            for name in COMPARATORS:
                control = ids[name]
                vector.append(tuple(sum(term) for term in zip(*[
                    (t[control][1] - t[candidate][1],
                     t[candidate][0] - t[control][0],
                     int(t[candidate][1] < t[control][1]))
                    for t in row["table"].values()
                ])))
            cells.append(vector)
        matrix.append(cells)

    # Reconstruct every published pairwise assessment, including action identity.
    assessed = 0
    for method, controls in summary["comparisons"].items():
        for name, expected in controls.items():
            saving = hit = win = change = 0
            for row, ids in zip(rows, mappings):
                a, b = ids[method], ids[name]
                for key, table in row["table"].items():
                    saving += table[b][1] - table[a][1]
                    hit += table[a][0] - table[b][0]
                    win += int(table[a][1] < table[b][1])
                    change += int(row["action_hash"][key][a] != row["action_hash"][key][b])
            actual = dict(savings=saving, hits=hit, strict=win, changed=change,
                          total=station_count, passed=saving > 0 and hit >= 0
                          and 2 * win >= station_count and change > 0)
            require(actual == expected, f"published contrast {method}/{name}")
            assessed += 1

    # Enumerate action paths independently of the original NumPy implementation.
    domains = {
        "selectors": [sorted(set(r["choice"]["choices"].values())) for r in rows],
        "accepted": [r["choice"]["log"]["accepted"] for r in rows],
        "six": [range(6)] * 5,
        "full": [range(9)] * 5,
    }
    path_results = {}
    for label, choices in domains.items():
        count = joint = 0
        largest_minimum = -1
        for path in product(*choices):
            count += 1
            totals = [tuple(sum(matrix[p][path[p]][j][k] for p in range(5))
                            for k in range(3)) for j in range(len(COMPARATORS))]
            joint += int(all(s > 0 and h >= 0 and 2 * w >= station_count for s, h, w in totals))
            largest_minimum = max(largest_minimum, min(t[2] for t in totals))
        actual = dict(paths=count, pass_all=joint, best_minimum=largest_minimum)
        expected = {k: limits["scope"][label][k] for k in actual}
        require(actual == expected, f"path enumeration {label}")
        path_results[label] = actual

    # Check rational witnesses and per-period upper bounds as given, without
    # importing the original solver or copying its elimination implementation.
    witness_results = {}
    for label in ("plus_boost", "full", "infimum", "savings_one"):
        spec = rational[label]
        weights = [{FIXED.index(name): Fraction(value) for name, value in w.items()}
                   for w in spec["weights"]]
        require(all(sum(w.values()) == 1 and all(v >= 0 for v in w.values())
                    for w in weights), f"probability normalization {label}")
        floors = (Fraction(spec["floor"]), Fraction(0), Fraction(19))
        expectations = [sum(weights[p].get(i, 0) * matrix[p][i][j][k]
                            for p in range(5) for i in range(9))
                        for j in range(len(COMPARATORS)) for k in range(3)]
        require(all(v >= floors[n % 3] for n, v in enumerate(expectations)),
                f"expected thresholds {label}")
        require({name: [str(x) for x in expectations[3*j:3*j+3]]
                 for j, name in enumerate(COMPARATORS)} == spec["expected"],
                f"published expectations {label}")
        dual = {int(k): v for k, v in spec["dual"].items()}
        require(all(type(v) is int and v > 0 and 0 <= k < 39 for k, v in dual.items()),
                f"nonnegative rational weights {label}")
        menu = [FIXED.index(name) for name in spec["menu"]]
        caps = []
        for period in range(5):
            scores = {i: sum(v * matrix[period][i][j//3][j % 3] for j, v in dual.items())
                      - spec["penalty"] * int(period == 1 and i == 8) for i in menu}
            cap = max(scores.values())
            require(all(i in scores and (w == 0 or scores[i] == cap)
                        for i, w in weights[period].items()), f"supported upper bound {label}")
            caps.append(cap)
        coefficient = sum(v for j, v in dual.items() if j % 3 == 0)
        constant = 19 * sum(v for j, v in dual.items() if j % 3 == 2) - sum(caps)
        beta = weights[1].get(8, Fraction(0))
        require((caps, coefficient, constant, str(beta)) ==
                (spec["caps"], spec["coefficient"], spec["constant"], spec["beta"]),
                f"published bound coefficients {label}")
        require(coefficient * floors[0] + constant == spec["penalty"] * beta,
                f"tight bound {label}")
        witness_results[label] = dict(minimum_expected_saving=str(floors[0]),
                                     march_april_boost_probability=str(beta))

    paths = [directory / f"season_score_{i}.json" for i in range(5)]
    require([sha256(p.read_bytes()).hexdigest() for p in paths] == rational["files"],
            "upstream witness source identities")
    paths += [directory / name for name in ("season_summary.json", "season_limit.json", "season_marginal.json")]
    return dict(schema="hepta.seven-cell.independent-saved-review.v1", passed=True,
                source_commit="7488adebb05bac1311e23cb5fd7c03a99655972e", stations=station_count,
                contrasts_checked=assessed, paths=path_results, rational_witnesses=witness_results,
                selector_sequence=[r["active"] for r in rows],
                source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                scope="Frozen public scores only; no new outcomes, raw-data reconstruction, runtime rerun, or production adoption.")


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))
