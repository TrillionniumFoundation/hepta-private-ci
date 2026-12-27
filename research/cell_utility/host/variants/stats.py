"""No per-task estimates are released. Resample whole simulated accounts."""
from random import Random
from statistics import mean


def summary(cases, scores):
    grouped, rows = {}, {}
    for name, outcomes in scores.items():
        win, wrong, jobs, orders, products, offers, partial = [sum(v[i] for v in outcomes.values()) for i in range(7)]
        n = len(outcomes)
        values = {}
        for key, account in cases:
            a, b, positive, d, e, _, _ = outcomes[key][:7]
            values.setdefault(account, []).append(100*(a-b)-d-e)
        valid = [v for v in outcomes.values() if len(v) == 7 or v[7]]
        grouped[name] = [mean(v)/100 for v in values.values()]
        rows[name] = dict(full=win, wrong=wrong, replacements=jobs,
                          refused=sum(v[5] == 0 for v in outcomes.values()),
                          correct_empty=sum(v[5] == v[2] == 0 for v in outcomes.values()),
                          order_reads=orders, inventory_reads=products, offers=offers, correct_pairs=partial,
                          nonconflict=dict(n=len(valid), full=sum(v[0] for v in valid),
                                           wrong=sum(v[1] for v in valid),
                                           score=mean((v[0]-v[1])-(v[3]+v[4])/100 for v in valid)),
                          score=(100*(win-wrong)-orders-products)/(100*n),
                          marginal=(100*(win-wrong)-products)/(100*n),
                          account=mean(grouped[name]))
    rng = Random(84903)
    paired = {}
    for key in ("N2", "R2", "L2", "G2", "C2"):
        delta = [a-b for a, b in zip(grouped["M2"], grouped[key], strict=True)]
        a, b = rows["M2"], rows[key]
        dv = (a["full"]-a["wrong"])-(b["full"]-b["wrong"])
        dc = (a["order_reads"]+a["inventory_reads"])-(b["order_reads"]+b["inventory_reads"])
        sample = sorted(sum(rng.choices(delta, k=len(delta)))/len(delta) for _ in range(4000))
        paired[key] = dict(task_delta=a["score"]-b["score"], account_delta=mean(delta),
                           low=sample[100], high=sample[3899], value_delta=dv, read_delta=dc,
                           break_even=dv/dc if dc else None)
    return dict(by_policy=rows, mixed_versus=paired)
