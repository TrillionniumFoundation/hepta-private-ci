from ..direct_flight.simulator import check
from ..direct_flight_delay.route import SEEDS
from .policy import FIXED, NAMES

ANCHORS = ("private", "k1", "k4", "k8", "own_live")
COLUMNS = ("cheap", "net", "fixed_gap", "harm_private", "loss_private", "worst_private_640000",
           "relative_private", "relative_k1", "relative_k4", "relative_k8", "relative_own_live")


def score_paths(observed, exact, old):
    check(observed["seeds"] == old["seeds"] == list(SEEDS), "placements")
    panels, full = [], []
    for path, scores, baseline in zip(observed["policies"], exact, old["assignment_rows"], strict=True):
        current = {k: dict(zip(observed["columns"], row, strict=True)) for k, row in path.items()}
        for name in FIXED:
            k = "private" if name == "private" else "global_"+name[1:]
            previous = dict(zip(old["fields"], baseline[k], strict=True))
            check(sum(scores[name]) == previous["cheap"] and
                  all(current[name][key] == previous[key] for key in ("scans", "feasible", "wire")),
                  "fixed baseline "+name)
        costs = {name: r["calls"]*1000+r["all_bytes"] for name, r in current.items()}
        net = {name: sum(scores[name])*10000-costs[name] for name in current}
        fixed = max(net[name] for name in FIXED if name != "private")
        row, state = {}, {}
        for name in NAMES:
            gains = [a-b for a, b in zip(scores[name], scores["private"], strict=True)]
            margins = [640000*g-costs[name]+costs["private"] for g in gains]
            v = [sum(scores[name]), net[name], fixed-net[name], sum(m < 0 for m in margins),
                 sum(g < 0 for g in gains), min(margins)]+[net[name]-net[k] for k in ANCHORS]
            row[name] = v
            state[name] = dict(zip(COLUMNS, v, strict=True)) | current[name]
        panels.append(row)
        full.append(state)
    keys = COLUMNS+("feasible", "scans", "extra", "extra_scans", "wire", "telemetry",
                    "control", "all_bytes", "calls", "external_gap", "oracle_gap")
    summary = {}
    for name in NAMES:
        summary[name] = {}
        for key in keys:
            vals = [r[name][key] for r in full[1:]]
            if vals[0] is not None:
                summary[name][key] = dict(minimum=min(vals), maximum=max(vals), mean=sum(vals)/len(vals))
    target = summary["verified_live"]
    passed = all(target["relative_"+name]["mean"] > 0 for name in ANCHORS)
    return dict(columns=list(COLUMNS), assignments=panels, summary=summary,
                passed=passed and target["relative_private"]["minimum"] >= 0)
