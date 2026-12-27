"""Task totals, matched arrival cohorts, price changes and descriptive account pairs."""
from random import Random
from statistics import mean


def tally(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    a, b, y, orders, products, waits, missed, eligible, valid, value = map(sum, zip(*rows))
    assert value == 100*(a-b)-orders-products-waits-2*missed
    return dict(n=n, positive=y, full=a, wrong=b, empty=n-a-b, eligible=eligible, valid=valid,
                orders=orders, products=products, waits=waits, missed=missed, score=value/(100*n),
                cents=value)


def describe(cases, scores):
    rng = Random(19263)
    grouped, full, valid = {}, {}, {}
    for name, outcomes in sorted(scores.items()):
        accounts = {}
        for key, account in cases:
            accounts.setdefault(account, []).append(outcomes[key][-1])
        grouped[name] = [mean(v)/100 for v in accounts.values()]
        full[name] = tally(list(outcomes.values()))
        full[name]["account"] = mean(grouped[name])
        valid[name] = tally([v for v in outcomes.values() if v[8]])
    matched = {}
    for family in "MGRF":
        for step in range(3):
            name = family+str(step)
            # First-read eligibility for step 0. Never condition on the success of the proposal.
            rows = [key for key, row in scores[name].items() if row[7] and row[5]-row[6] >= step]
            matched[name] = {k: tally([scores[k][t] for t in rows])
                             for k in dict.fromkeys([family+"0", name])}
    versus = [("M1", k) for k in ("M0", "R1", "G1", "N")]
    extra = [(k+n, k+n+"t") for k in "MGRF" for n in ("1", "2")]
    extra += [("D", "Dt"), ("D", "F0"), ("D", "F2")]
    pairs = {}
    for new, old in versus+extra:
        a, b = full[new], full[old]
        delta = [x-y for x, y in zip(grouped[new], grouped[old], strict=True)]
        resample = sorted(mean(rng.choices(delta, k=len(delta))) for _ in range(4000))
        gross = a["full"]-a["wrong"]-b["full"]+b["wrong"]
        reads = a["orders"]+a["products"]-b["orders"]-b["products"]
        change = lambda k: a[k]-b[k]
        diffs = [scores[new][task][-1]-scores[old][task][-1] for task, uid in cases]
        pairs[new+"-"+old] = dict(gross=gross, read_delta=reads, wait_delta=change("waits"),
                                   miss_delta=change("missed"), task_delta=change("score"),
                                   better=sum(x > 0 for x in diffs), worse=sum(x < 0 for x in diffs),
                                   account_delta=mean(delta), low=resample[100], high=resample[3899])
    return dict(all=full, no_conflict=valid, paired=pairs, matched=matched)
