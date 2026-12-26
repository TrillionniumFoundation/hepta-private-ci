"""Incremental completions, overlapping credit and paired total costs."""
from collections import Counter
from fractions import Fraction

from .protocol import ARMS

REFS = ("L", "M", "H")


def effects(l, a, b, ab):
    if l <= min(a, b) and max(a, b) <= ab:
        if l or not ab:
            category = "no_increment"
        elif a and b:
            category = "redundant"
        elif a:
            category = "A_only"
        elif b:
            category = "B_only"
        else:
            category = "complement"
    else:
        category = "nonmonotone"
    return dict(category=category, net=ab-l, standalone_sum=a+b-2*l, last_sum=2*ab-a-b,
                twice_A=a-l+ab-b, twice_B=b-l+ab-a)


def difference(candidate, other):
    u, v = candidate["passed"], other["passed"]
    cost = candidate["requests"]-other["requests"]
    return dict(both=u*v, gain=u*(1-v), loss=v*(1-u), neither=(1-u)*(1-v),
                delta_requests=cost, both_request_delta=u*v*cost,
                extra_on_gains=u*(1-v)*cost, extra_on_losses=v*(1-u)*cost,
                neither_request_delta=(1-u)*(1-v)*cost,
                visible_delta=candidate["available"]-other["available"],
                selected_operated=int(candidate["writes"] > 0),
                selected_operated_delta=int(candidate["writes"] > 0)*(u-v),
                selected_passed=u, selected_passed_delta=u*(u-v))


class Summary:
    def __init__(self):
        self.arms = {k: Counter() for k in ARMS}
        self.pairs = {k: Counter() for k in REFS}
        self.credit = Counter()
        self.pattern = Counter()

    def update(self, rows):
        for name, arm in rows.items():
            self.arms[name].update(arm)
        for name, pair in self.pairs.items():
            pair.update(difference(rows["LAB"], rows[name]))
        effect = effects(*(rows[k]["passed"] for k in ("L", "LA", "LB", "LAB")))
        self.pattern[effect.pop("category")] += 1
        self.credit.update(effect)

    def result(self):
        for ref, r in self.pairs.items():
            n = self.arms["LAB"]["tasks"]
            ds = r["gain"]-r["loss"]
            threshold = str(Fraction(r["delta_requests"], ds)) if ds else None
            observed = r["selected_passed_delta"]
            missing = n-r["selected_passed"]
            r.update(all_delta=ds, wins_if_report_only=r["gain"],
                     paired_pass_only_low=observed-missing, paired_pass_only_high=observed)
            r["value_equal"] = threshold
        return dict(arms=self.arms, pairs=self.pairs, credit=self.credit, patterns=self.pattern)
