"""Independent forward pricing of every counterfactual using only the fixed public projection."""
from collections import Counter
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel
from ..insertion.model import rows
from ..ordered.audit import CASES, lengths, prior_count
from ..solo.audit import charge, size
from ..solo.verifier import Review
from .policy import ARMS


BASE = Path(__file__).parent
LEADERS = ("G", "V", "R")
FIXED = dict(A=31, P=11, D=9)
OLD = dict(A="A", P="P", D="D", F="Fc")


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"ordered"/"results.json").read_text()))


class Leader:
    def __init__(self, k):
        self.order = (31, 11) if k == "R" else tuple(sorted(range(32), key=lambda i:
            (i != 9, i) if k == "V" else (i != 31, i != 11, i)))
        self.sum = [0]*32
        self.stats = Counter()

    def next(self):
        return min(self.order, key=self.sum.__getitem__)

    def step(self, prices, first):
        old = self.next()
        ties = sum(self.sum[m] == self.sum[old] for m in self.order)
        before = self.sum[old]
        for m in self.order:
            self.sum[m] += prices[m]
        new = self.next()
        delta = prices[old]+before-self.sum[new]
        bound = prices[old]-prices[new]
        require(0 <= delta <= bound and (old != new or bound == 0), "not a leader")
        self.stats.update(paid=prices[old], regret=delta, upper=bound, changes=int(new != old),
                          first_loss=delta*first, first_paid=prices[old]*first, tied=int(ties > 1),
                          tie_loss=delta*int(ties > 1), nonzero=int(delta > 0))
        return old

    def finish(self):
        optimum = self.sum[self.next()]
        require(optimum+self.stats["regret"] == self.stats["paid"], "non-telescoping losses")
        self.stats.update(oracle=optimum, room_A=self.sum[31]-optimum, room_P=self.sum[11]-optimum)
        return self.stats


def geometry(archive):
    expected = {}
    summary = Counter()
    for domain in ("airline", "retail"):
        groups, _ = project_panel(archive, domain, False)
        for name, feed in groups.items():
            lane = {case: {k: Counter() for k in ARMS} for case in CASES}
            leaders = {case: {k: Leader(k) for k in (*LEADERS, "X")} for case in CASES}
            full = Review("Fc")
            for i, key in enumerate(sorted(feed, key=lambda x: x[::-1])):
                actual = feed[key]
                symbols = list(rows(actual))
                n = len(symbols)
                proof = ((3**(n-1)-1).bit_length()+7)//8
                summary.update(trials=1, steps=n, windows=len(actual), proof=proof,
                               lost_proof=proof if i == 0 else 0)
                costs = [lengths(n, prior_count(actual, m)) for m in range(32)]
                wrong = [sum((m >> s & 1) != bool(y) for s, y in symbols) for m in range(32)]
                for case in CASES:
                    prices = [z[case] for z in costs]
                    candidates = leaders[case]
                    pre = dict(FIXED, F=full.mask())
                    for k in LEADERS:
                        pre[k] = candidates[k].step(prices, i == 0)
                    if i < len(feed)//2:
                        pre["X"] = candidates["X"].next()
                        if i % 3 == 0:
                            candidates["X"].step(prices, i == 0)
                    else:
                        pre["X"] = 9
                    for k in ARMS:
                        m = pre[k]
                        lane[case][k].update(errors=wrong[11], ranking_errors=wrong[m], octets=prices[m],
                                             empty=int(prices[m] == 0), retry=prices[m] if i == 0 else 0)
                full.update(actual)
            expected[domain+"_"+name] = {case: dict(fees=lane[case],
                leaders={k: leaders[case][k].finish() for k in LEADERS}) for case in CASES}
    return dict(summary=summary, expected=expected)


def reconcile(panel, before, design, case):
    n = design["summary"]["trials"]
    streams = len(panel["services"])
    require(before["services"].keys() == panel["services"].keys() == design["expected"].keys(), "panel")
    clocks, totals = Counter(), {k: Counter() for k in ARMS}
    regret = {k: Counter() for k in LEADERS}
    lanes = {}
    outside = 0
    for key, trial in panel["services"].items():
        old = before["services"][key]
        require(all(old["usage"][z] == trial["usage"][z] for z in ("trials", "steps", "windows")), "shape")
        clocks.update(service_ns=trial["elapsed_ns"], sdk_ns=trial["usage"]["sdk_ns"])
        outside += sum(amount for tag, amount in trial["routes"]["X"]["states"].items() if tag != "0")
        evidence = design["expected"][key][case]
        for k in LEADERS:
            regret[k].update(evidence["leaders"][k])
        lanes[key] = {z: trial["routes"][z]["costs"]["octets"]-trial["routes"]["G"]["costs"]["octets"]
                      for z in ("A", "P", "F")}
        for k in ARMS:
            ref = OLD.get(k, "Xc" if k == "X" else "Fc")
            previous, current = old["routes"][ref], trial["routes"][k]
            require(all(current[z] == previous[z] for z in ("learned", "states")), "training scope")
            exp = Counter(evidence["fees"][k])
            retry = exp.pop("retry")
            require(dict(exp) == current["costs"], "reconstruction")
            require(exp["errors"] == old["routes"]["P"]["costs"]["errors"], "not P")
            if k in OLD:
                require(exp["octets"] == previous["costs"]["octets"], "reference changed")
                require(exp["ranking_errors"] == previous["costs"]["errors"], "different ordering")
            totals[k].update(exp)
            totals[k].update(retry=retry, learned=current["learned"])
    bills = {}
    for k, link in panel["traffic"].items():
        first, lost, repeat = link["first"], link["lost_retry"], link["repeat"]
        escapes = outside if k == "X" and case == "K" else 0
        require(first["sent"] == 2*n+escapes+totals[k]["octets"], "head")
        require(first["received"] == n+design["summary"]["proof"], "receipt")
        require(lost["sent"] == 2*streams+totals[k]["retry"], "retry body")
        require(lost["received"] == streams+design["summary"]["lost_proof"], "retry proof")
        for field in ("sent", "received", "n"):
            require(link["prepare"][field] == n and first[field] == lost[field]+repeat[field], "repeat")
        for phase in ("attach", "order", "incomplete", "lost_retry", "denied", "close"):
            require(link[phase]["n"] == streams, "negative controls")
        if k == "X":
            for phase in ("expired", "expired_start", "withdraw", "unauthorized"):
                require(link[phase]["n"] == streams, "withdrawal")
        require(("grant" in link) == (k not in FIXED), "scope")
        for mode, extra in (("minimal", n*int(k not in FIXED)), ("full", first["sent"]+2*n)):
            require(link[mode]["sent"] == 2*n+extra+first["received"], "audit material")
            require(link[mode]["received"] == link[mode]["n"] == n, "audit counts")
        parts = dict(activate=2*n, deliver=size(first), lost=size(lost), enroll=charge(link, "attach", "grant"),
                     close=charge(link, "commit", "close", "read", "denied", "withdraw"),
                     probes=charge(link, "pending", "incomplete", "repeat", "order", "expired", "expired_start",
                                   "unauthorized"),
                     minimal=charge(link, "minimal", "minimal_close", "minimal_retire"),
                     full=charge(link, "full", "full_close", "full_retire"))
        actual = sum(parts.values())
        require(actual == sum(map(size, link.values())), "unpaid exchange")
        hot = parts["activate"]+parts["deliver"]
        live = hot+parts["lost"]
        cold = live+parts["enroll"]+parts["close"]
        parts.update(all=actual, hot=hot, live=live, cold=cold)
        for level in ("hot", "live", "cold"):
            for mode in ("minimal", "full"):
                parts[level+"_"+mode] = parts[level]+parts[mode]
        bills[k] = parts
        if k in OLD:
            old_link = before["traffic"][OLD[k]]
            for op in ("prepare", "first", "lost_retry", "minimal", "full"):
                require(size(link[op]) == size(old_link[op]), "unequal baseline")
        for leg, measured in link.items():
            clocks[leg.split("_")[0]+"_ns"] += measured["ns"]
            clocks.update(sent=measured["sent"], received=measured["received"])
    require(clocks["sent"]+clocks["received"] == sum(v["all"] for v in bills.values()), "IPC total")
    for k in LEADERS:
        row = regret[k]
        require(row["paid"] == totals[k]["octets"] == row["oracle"]+row["regret"], "oracle bridge")
        for base in ("A", "P"):
            require(bills[base]["hot"]-bills[k]["hot"] == row["room_"+base]-row["regret"], "net difference")
    return dict(clocks=clocks, outcomes=totals, margins=lanes, bills=bills, regret=regret)


def summarize(results, before, design):
    return {case: reconcile(results["runs"][case], before["runs"][case], design, case) for case in CASES}


if __name__ == "__main__":
    design = geometry(sys.argv[1])
    print(json.dumps(dict(geometry=design, analysis=summarize(*saved(), design)), separators=(",", ":"),
                     sort_keys=True))
