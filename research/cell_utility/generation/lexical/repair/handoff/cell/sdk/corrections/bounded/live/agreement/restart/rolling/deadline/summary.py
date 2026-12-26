"""Keep delays, successful first attempts and extended recoveries separate."""
import json
from pathlib import Path

from ..startup.balance import changes
from ..startup.summary import PAIRS, dist
from .replay import CASES

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def contrast(points):
    by_case = {name: dist([row[name] for row in points.values()]) for name in CASES}
    deltas = {}
    for key, (before, after) in PAIRS.items():
        values = [row[before]-row[after] for row in points.values()]
        deltas[key] = dict(**dist(values), faster=sum(d > 0 for d in values))
    decomposition = {k: changes(*(row[name] for name in CASES)) for k, row in points.items()}
    return dict(cases=by_case, paired=deltas, by_point=decomposition,
                effects={k: sum(v[k] for v in decomposition.values()) for k in ("single", "overlap", "interaction", "total")})


def summary():
    data = read("results.json")
    balanced = {}
    misses = []
    for point, costs in data["controls"].items():
        late = [name for name, row in costs.items() if row["missed"]]
        if late:
            misses.extend([[point, name] for name in late])
        else:
            balanced[point] = {name: row["recovered"]["elapsed_ns"] for name, row in costs.items()}
    output = dict(ordinary=contrast(balanced) if balanced else None, ordinary_misses=misses)
    for phase, trials in data["delays"].items():
        clocks = {}
        retries = {}
        held = [row for rows in trials.values() for row in rows.values()]
        for role, cases in trials.items():
            retries[role] = {k: sum(row["readback"][k] for row in cases.values())
                             for k in ("admitted", "finished", "reader_ahead", "repeated", "host_bytes", "child_bytes")}
        for label in ("decision_ns", "elapsed_ns", "cleanup_ns", "late_ns", "total_ns"):
            clocks[label] = dist([row["timeout"][label] for row in held])
        clocks["retirement_ns"] = dist([row["retirement_ns"] for row in held])
        clocks["readback_ns"] = dist([row["readback"]["elapsed_ns"] for row in held])
        matched = {role: {case: row["readback"]["elapsed_ns"] for case, row in states.items()}
                   for role, states in trials.items() if not any(row["initial_miss"] for row in states.values())}
        output[phase] = dict(clocks=clocks, retries=retries, denied=sum(all(row["exclusion"].values()) for row in held),
                             initial_misses=sum(bool(row["initial_miss"]) for row in held),
                             recovery_effect=contrast(matched) if matched else None)
    return output


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
