"""Replay decisions and probabilities with independent loss construction and integer weights."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
from random import Random
import sys

from stream_owner import require
from ..allocation.audit import FIXED, cost
from ..allocation.run import project_panel


CHANNELS = ("full", "deny", "missing", "revoke")
PREDICTORS = tuple(FIXED)+tuple(name+"_"+k for name in CHANNELS for k in "BIFH")


class Rebuild:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.weights = [1]*32
        self.costs = [Counter() for _ in range(32)]
        self.admitted = 0
        self.total, self.subtotal = Fraction(0), Fraction(0)

    def pick(self):
        def best(target):
            def rank(i):
                c = self.costs[i]
                return c[target], c["bits"], c["error"], i != 9, i
            return min(range(32), key=rank)
        mark = self.rng.randrange(sum(self.weights))
        for i in range(32):
            if sum(self.weights[:i+1]) > mark:
                return dict(B=best("error"), I=best("bits"), F=best("octets"), H=i)
        raise ValueError("draw")

    def feedback(self, bills, learning, retired):
        value = bills[9]["octets"] if retired else Fraction(
            sum(a*q["octets"] for a, q in zip(self.weights, bills)), sum(self.weights))
        self.total += value
        if not learning:
            return
        self.subtotal += value
        self.admitted += 1
        largest = max(b["octets"] for b in bills)
        for i, c in enumerate(bills):
            self.costs[i].update(c)
            self.weights[i] *= 2**(largest-c["octets"])
        # Restore the same integer CDF denominator before deterministic resampling.
        norm = min(self.weights)
        self.weights = [w//norm for w in self.weights]


def verify(data, archive):
    fixed_total = Counter()
    for domain in ("airline", "retail"):
        test, inventory = project_panel(archive, domain, False)
        for teacher in ("gpt", "claude", "o4"):
            lane = data["services"][domain+"_"+teacher]
            require(lane["inventory"] == inventory[teacher], "source changed")
            states = {k: Rebuild(lane["seed"]) for k in CHANNELS}
            aggregate = defaultdict(Counter)
            best = [0]*32
            variances, gaps, actual = Counter(), Counter(), Counter()
            trials = sorted(test[teacher].items(), key=lambda item: item[0][::-1])
            limit = len(trials)//2
            for i, ((_, rank), windows) in enumerate(trials, start=1):
                selections = dict(FIXED)
                for k, prior in states.items():
                    chosen = dict.fromkeys("BIFH", 9) if k == "revoke" and i > limit else prior.pick()
                    for symbol, mask in chosen.items():
                        selections[k+"_"+symbol] = mask
                bills = [cost(mask, windows) for mask in range(32)]
                n = sum(len(w)+1 for w in windows)
                for label in ("all", "trial"+str(rank+1), "before" if i <= limit else "after"):
                    group = aggregate[label]
                    group.update(n=1, steps=n, windows=len(windows))
                    for route, m in selections.items():
                        b = bills[m]
                        group.update({route+"_error": b["error"], route+"_bits": b["bits"],
                                      route+"_B": b["octets"], route+"_pad": b["padding"]})
                best = [a+b["octets"] for a, b in zip(best, bills)]
                delta = max(b["octets"] for b in bills)-min(b["octets"] for b in bills)
                for k, meter in states.items():
                    retired = k == "revoke" and i > limit
                    learn = not retired and (k not in ("deny", "missing") or i % 3)
                    meter.feedback(bills, learn, retired)
                    if learn:
                        variances[k] += delta*delta
                        actual[k] += bills[selections[k+"_H"]]["octets"]
                    else:
                        gaps[k] += delta
            require(aggregate == lane["groups"], "live policy disagreement")
            fixed_total.update({k: v for k, v in enumerate(best)})
            for k, state in states.items():
                oracle = min(b["octets"] for b in state.costs)
                row = lane["bounds"][k]
                require(row == dict(allowed_mean_micro=int(state.subtotal*10**6), admitted=state.admitted,
                                    fixed_min=min(best), admitted_min=oracle, squared_ranges=variances[k],
                                    admitted_H=actual[k], actual_H=aggregate["all"][k+"_H_B"],
                                    mean_micro=int(state.total*10**6), missing_ranges=gaps[k]),
                        "recomputed result")
                cap = 5+Fraction(693, 8000)*variances[k]
                require(state.subtotal-oracle <= cap and state.total-min(best) <= cap+gaps[k],
                        "stricter numerical bound")
    return dict(common_min=min(fixed_total.values()), fixed=[fixed_total[i] for i in range(32)])


def summary(data):
    totals, strata, bounds, charges, time = (defaultdict(Counter) for _ in range(5))
    for name, lane in data["services"].items():
        domain, teacher = name.split("_")
        main = lane["groups"]["all"]
        n = main["n"]
        require(main["steps"] == lane["inventory"]["decisions"], "steps")
        require(lane["status"] == dict(trials=n*20, settlements=n, symbols=main["steps"]*20),
                "visible service confirmation")
        for label, row in lane["groups"].items():
            strata[label].update(row)
        for label in (name, domain, teacher):
            strata[label].update(main)
        for route, cert in lane["bounds"].items():
            bounds[route].update(cert)
            goal = n if route == "full" else n//2 if route == "revoke" else n-n//3
            require(cert["admitted"] == goal and cert["actual_H"] == main[route+"_H_B"],
                    "admitted opportunities")
        require(lane["bounds"]["deny"] == lane["bounds"]["missing"], "refusal behavior")
        for k in ("feedback", "duplicate_feedback", "begin"):
            require(lane["ipc"][k]["n"] == n, "update count")
        require(lane["ipc"]["expired"]["n"] == lane["ipc"]["denied"]["n"] == 1, "revoked")
        for label in PREDICTORS:
            leg = lane["ipc"]["deliver/"+label]
            require(leg["sent"] == 10*n+main[label+"_B"] and leg["received"] == 8*n,
                    "observed bytes")
            require(main[label+"_bits"]+main[label+"_pad"] == 8*main[label+"_B"], "padding")
            if label.startswith("revoke_"):
                for field in ("_error", "_bits", "_pad", "_B"):
                    require(lane["groups"]["after"][label+field] == lane["groups"]["after"]["D"+field],
                            "missing fallback")
        for key, leg in lane["ipc"].items():
            group = charges[key.split("/")[0]]
            group.update(leg)
            group["B"] += leg["sent"]+leg["received"]
        time["all"].update(lane["timing"])
    for name in PREDICTORS:
        row = totals[name]
        for key in ("error", "bits", "pad", "B"):
            row[key] = strata["all"][name+"_"+key]
        row["including_delivery_B"] = row["B"]+18*strata["all"]["n"]
    require(charges["feedback"]["B"] == 22*strata["all"]["n"], "feedback frame")
    return dict(charges=charges, totals=totals, bounds=bounds, timing=time["all"],
                ipc_B=sum(v["B"] for v in charges.values()),
                steps={k: [v["n"], v["steps"], v["windows"]] for k, v in strata.items()},
                bytes={k: [v[label+"_B"] for label in PREDICTORS] for k, v in strata.items()},
                masks=PREDICTORS)


def saved():
    return json.loads(Path(__file__).with_name("results.json").read_text())


if __name__ == "__main__":
    data = saved()
    print(json.dumps(dict(oracle=verify(data, sys.argv[1]), **summary(data)),
                     separators=(",", ":"), sort_keys=True))
