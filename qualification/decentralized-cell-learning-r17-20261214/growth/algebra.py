"""Small exact algebra checks; no model data or statistical experiment."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def moments(rows, ridge, feature=lambda x: x):
    g = F(ridge) + sum((feature(F(x))**2 for _, x, _ in rows), F(0))
    t = sum((feature(F(x)) * F(y) for _, x, y in rows), F(0))
    return g, t, t / g


def union(*nodes):
    rows = {}
    for node in nodes:
        for identity, x, y in node:
            item = (identity, x, y)
            if identity in rows and rows[identity] != item:
                raise ValueError('same event identity, conflicting record')
            rows[identity] = item
    return list(rows.values())


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: wire(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(item) for item in value]
    return value


def check():
    a, b = [('a', 1, 1)], [('b', 2, 0)]
    ha, ta, wa = moments(a, 1)
    hb, tb, wb = moments(b, 1)
    g, t, w = moments(union(a, b), 2)
    weighted, naive = (ha*wa+hb*wb)/(ha+hb), (wa+wb)/2
    assert w == weighted == F(1, 7) and naive == F(1, 4) != w
    assert (g, t, w) == moments(union(a, b, a, b), 2)
    invalid_duplicate_w = moments(a+b+a+b, 2)[2]
    assert invalid_duplicate_w == F(1, 6) != w

    original = [('linear', 1, 1)]
    old = moments(original, 1)
    linear = moments(original, 1, lambda x: 2*x)
    assert linear == (F(5), F(2), F(2, 5))
    assert linear[0] == 1+4*(old[0]-1) and linear[1] == 2*old[1]
    assert 2*linear[2] == F(4, 5) != old[2]
    covariant = moments(original, 4, lambda x: 2*x)
    assert covariant[2] == old[2]/2 and 2*covariant[2] == old[2]

    lost_rows = ([('lost-a', 1, 1)], [('lost-b', 2, 1)])
    lost_old = [moments(rows, 1, lambda x: F(0)) for rows in lost_rows]
    lost_new = [moments(rows, 1) for rows in lost_rows]
    assert lost_old[0] == lost_old[1] == (F(1), F(0), F(0))
    assert lost_new == [(F(2), F(1), F(1, 2)), (F(5), F(2), F(2, 5))]

    nonlinear_rows = ([('a0', 1, 0), ('a1', 7, 0), ('common', 2, 1)],
                      [('b0', 5, 0), ('b1', 5, 0), ('common', 2, 1)])
    nonlinear_old = [moments(rows, 1) for rows in nonlinear_rows]
    nonlinear_new = [moments(rows, 1, lambda x: x*x) for rows in nonlinear_rows]
    assert nonlinear_old[0] == nonlinear_old[1] == (F(55), F(2), F(2, 55))
    assert nonlinear_new == [(F(2419), F(4), F(4, 2419)), (F(1267), F(4), F(4, 1267))]

    old_parent_bounds, actual_steps = (F(2), F(1)), (F(2), F(-1))
    assert all(x > 0 for x in old_parent_bounds) and actual_steps[1] < 0
    assert sum(actual_steps) == 1 < sum(old_parent_bounds) == 3

    gains, drift = (F(1, 4), F(1, 2)), (F(1, 10), F(1, 5))
    after = (gains[0]-drift[0], sum(gains)-sum(drift))
    assert after[1] == F(9, 20)
    assert (after[0], after[1]-after[0]) == tuple(a-d for a, d in zip(gains, drift))
    larger_drift = F(1, 10)-F(1, 5)
    assert larger_drift == F(-1, 10)
    upper, initial, epsilon = F(1), F(1, 5), F(1, 10)
    adoption_cap = (upper-initial)//epsilon
    bounded_drift_cap = (upper-initial+sum(drift))//epsilon
    assert adoption_cap == 8 and bounded_drift_cap == 11

    observed_x, unseen_x = (F(1), F(0)), (F(0), F(1))
    weights = ((F(1), F(0)), (F(1), F(1)))
    observed = tuple(sum(a*b for a, b in zip(observed_x, w)) for w in weights)
    unseen = tuple(sum(a*b for a, b in zip(unseen_x, w)) for w in weights)
    assert observed == (F(1), F(1)) and unseen == (F(0), F(1))
    random_rules = [F(0), F(1, 4), F(1, 2), F(3, 4), F(1)]
    hidden_accuracies = [F(1, 2)*(1-r)+F(1, 2)*r for r in random_rules]
    assert hidden_accuracies == [F(1, 2)]*len(random_rules)
    revealed_accuracy = F(1, 2)*1+F(1, 2)*1
    assert revealed_accuracy == 1

    return dict(
        ridge_union=dict(shard_h=(ha, hb), shard_t=(ta, tb), shard_w=(wa, wb),
            pooled_g=g, pooled_t=t, pooled_w=w, naive_mean=naive, weighted_mean=weighted,
            cloned_ids_leave_union_unchanged=True, invalid_duplicate_w=invalid_duplicate_w),
        linear_features=dict(old=old, isotropic_new=linear, transported_regularizer_new=covariant),
        lost_old_features=dict(old=lost_old, new=lost_new),
        nonlinear_features=dict(old=nonlinear_old, new=nonlinear_new),
        stale_parent=dict(utilities=(F(0), F(2), F(1)),
            claimed_old_parent_bounds=old_parent_bounds, actual_steps=actual_steps),
        drift=dict(adoption_gains=gains, drift_bounds=drift, utility_after_each_step=after,
            larger_drift_net_change=larger_drift, fixed_distribution_adoption_cap=adoption_cap,
            bounded_total_drift_adoption_cap=bounded_drift_cap),
        nonidentifiable_weights=dict(observed_outputs=observed, unseen_outputs=unseen),
        hidden_context=dict(randomized_probability_of_one=random_rules,
            hidden_accuracies=hidden_accuracies, revealed_context_accuracy=revealed_accuracy))


def main():
    if not __debug__:
        raise RuntimeError('algebra verification must not run under Python -O')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('create-only output')
    base = Path(__file__).resolve().parent
    sources = {}
    for name in ('PROTOCOL.md', 'algebra.py'):
        raw = (base/name).read_bytes()
        sources[name] = dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    report = dict(schema='r17-growth-exact-algebra-v1', passed=True, new_model_or_user_samples=0,
                  new_probability_theorem=False, sources=sources, checks=check())
    with args.output.open('x') as stream:
        json.dump(wire(report), stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(dict(passed=True, sections=len(report['checks']), new_model_or_user_samples=0)))


if __name__ == '__main__':
    main()
