"""Direct receipt lengths from public geometry. Check all prior decisions and current wire costs."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel


LABELS = ("N", "A", "P", "D", "full", "deny", "missing", "revoke")
BASE = Path(__file__).parent


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"causal"/"results.json").read_text()))


def charge(leg):
    return leg["sent"]+leg["received"]


def check_lengths(root, panel):
    result = Counter()
    for domain in ("airline", "retail"):
        groups, _ = project_panel(root, domain, False)
        for name, stream in groups.items():
            lane = panel["services"][domain+"_"+name]
            measures = Counter()
            for j, key in enumerate(sorted(stream, key=lambda x: x[::-1])):
                windows = stream[key]
                s = sum(1+len(w) for w in windows)
                require(1 <= s <= 64 and 1 <= len(windows) <= 32, "range")
                prefix = ((3**(s-1)-1).bit_length()+7)//8
                measures.update(trials=1, steps=s, proof_B=prefix)
                if j == 0:
                    measures.update(first_B=prefix)
                result["max_symbols"] = max(s, result["max_symbols"])
                result["max_windows"] = max(len(windows), result["max_windows"])
            for side in ("split", "joint"):
                for arm in LABELS:
                    req = lane[side]["first/"+arm]
                    retry = lane[side]["lost_retry/"+arm]
                    require(req["received"] == 3*measures["trials"]+measures["proof_B"],
                            "actual receipt evidence")
                    require(retry["received"] == 3+measures["first_B"], "lost retry")
            result.update(measures)
    return result


def summarize(panel, before):
    require(panel["services"].keys() == before["services"].keys(), "streams")
    measures = defaultdict(Counter)
    services, sdk = Counter(), Counter()
    costs = {"split": defaultdict(Counter), "joint": defaultdict(Counter)}
    for name, lane in panel["services"].items():
        old = before["services"][name]
        n = lane["usage"]["trials"]
        sdk.update(lane["usage"])
        services.update(lane["work"])
        require(n == old["groups"]["all"]["n"] and lane["work"] == dict(
            batches=n, full=n, deny=n-n//3, missing=n-n//3, revoke=n//2), "learning scope")
        require(lane["stats"] == dict(deliveries=8*n, events=8*lane["usage"]["steps"],
                                      conditions=4*n), "duplicate work")
        for i, label in enumerate(LABELS):
            source = label if i < 4 else label+"_F"
            for k, old_k in (("octets", "B"), ("bits", "bits"), ("padding", "pad"), ("errors", "error")):
                require(lane["costs"][label][k] == old["groups"]["all"][source+"_"+old_k], "policy drift")
            measures[label].update(lane["costs"][label])
            for side in costs:
                ipc = lane[side]
                first = ipc["first/"+label]
                recovered = ipc["lost_retry/"+label]
                repeat = ipc["repeat/"+label]
                require(first["sent"] == 3*n+lane["costs"][label]["octets"], "short header")
                require(first["n"] == n and first["lost"] == recovered["n"] == 1, "loss control")
                for k in ("sent", "received", "n"):
                    require(first[k] == repeat[k]+recovered[k], "changed repeat")
                    require(first[k] == lane["split"]["first/"+label][k], "unequal first cost")
                measures[label][side+"_first"] += charge(first)
                measures[label][side+"_recovery"] += charge(recovered)
                if side == "split" and i >= 4:
                    for op in ("update", "update_repeat"):
                        require(charge(ipc[op+"/"+label]) == 4*n, "control cost")
                    measures[label]["separate_update"] += charge(ipc["update/"+label])
        for side, ledger in costs.items():
            for key, v in lane[side].items():
                bucket = ledger[key.split("/")[0]]
                bucket.update(v)
                bucket["B"] += charge(v)
            for key in ("bad_business", "bad_permission", "denied", "expired", "retired", "early"):
                require(lane[side][key]["n"] == 1, "missing refusal")
            for key in ("bad_business", "bad_permission", "retired"):
                require(lane[side][key]["received"] == 1, "wrong error class")
    totals = {side: sum(d["B"] for d in v.values()) for side, v in costs.items()}
    return dict(sdk=sdk, measures=measures, work=services, charges=costs, totals=totals)


if __name__ == "__main__":
    data, prior = saved()
    print(json.dumps(dict(geometry=check_lengths(sys.argv[1], data), **summarize(data, prior)),
                     sort_keys=True, separators=(",", ":")))
