"""Post-score tightness audit. Replay the frozen critical active law & null anchors."""
from fractions import Fraction as F
import json

import strict as s
from strict import e, ev, check, exact


def retrieve(target):
    t_case, t_law = target.split('/')
    check(t_case in s.ACTIVE and t_law in ev.LAWS, 'active law')
    rule, _, info = s.r.calibrate()
    check(s.frozen(info) == s.SEAL.read_bytes(), 'frozen source')
    laws = ev.load_scoring()
    values = {(c, law): [exact.Bucket(), exact.Bucket()]
              for c in (*s.PROTECTED, t_case) for law in ev.LAWS
              if c != t_case or law == t_law}
    for p in e.worlds.sample(s.SEED, s.WORLDS, 'strict'):
        trial = s.StrictTrial(p, rule, None)
        plans = {c: [tuple(sorted(trial.walk(c, m).items())) for m in ('raw', 'strict')]
                 for c in (*s.PROTECTED, t_case)}
        check(all(plans[c][0] == plans[c][1] for c in s.PROTECTED), 'protected plans')
        for law, label in zip(laws, ev.LAWS, strict=True):
            oracle = e.CTX.Oracle(p, law, e.MODEL['confusion'])
            cache = {}
            for c, pair in plans.items():
                if (c, label) not in values:
                    continue
                for bucket, plan in zip(values[c, label], pair, strict=True):
                    if plan not in cache:
                        cache[plan] = exact.Bucket().put(*ev.payoff(trial.tree, oracle, plan))
                    bucket.append(cache[plan])
    active = values.pop((t_case, t_law))
    return active, {c + '/' + law: b[0] for (c, law), b in values.items()}


def brackets(b, k):
    """Upper probability strictly below k, lower up to and including k."""
    total = b.n * exact.Q
    missing = total - sum(b.hist.values())
    before = sum(v for u, v in b.hist.items() if u < k)
    return F(before + missing, total), F(before + b.hist[k], total)


def ratio(active, anchors, lower):
    laws = [b.law() for b in active]
    den = 100 * exact.U * laws[0].total
    knots = sorted({b.law().quantile for b in anchors.values()})
    pairs = list(zip(*(l.hinge(knots) for l in laws), strict=True))
    options = []
    for k, (a, c) in zip(knots, pairs, strict=True):
        slope = F(c - a, den)
        lim = exact.ceil(slope + laws[1].error)
        for name, anchor in anchors.items():
            x, y = brackets(anchor, k)
            ends = [brackets(b, k) for b in active]
            for n in range(1, 65):
                q = F(1, 2**n)
                left = (1 - q)*x + q*max(p[0] for p in ends)
                right = (1 - q)*y + q*min(p[1] for p in ends)
                if left < F(1, 20) <= right:
                    options.append((lim, n, name, k, left, right,
                                    exact.box(slope-laws[0].error, slope+laws[1].error)))
                    break
    check(options, 'no witness')
    upper, n, name, k, left, right, bound = min(options)
    check(upper >= lower, 'inconsistent slope')
    return dict(m=[lower, upper], slope=bound, protected=name, reward_numerator=k,
                reward_denominator=exact.U, active_probability=str(F(1, 2**n)),
                both_before_at_most=str(left), both_through_at_least=str(right))


def main():
    evidence = json.loads(s.RESULTS.read_bytes())
    check(evidence['seal'] == e.sha(s.SEAL.read_bytes()), 'result source')
    saved = evidence['certificate']['all']
    target = saved['lower_by']
    active, anchors = retrieve(target)
    data = ratio(active, anchors, saved['m'][0])
    data.update(source=e.sha(s.RESULTS.read_bytes()), scale=exact.S, active=target)
    print(e.pack(data).decode())


if __name__ == '__main__':
    main()
