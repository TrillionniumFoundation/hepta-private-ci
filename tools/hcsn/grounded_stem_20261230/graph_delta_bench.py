"""Deterministic synthetic runs. No external data, no time-based comparisons."""
import json
import random
from statistics import mean

if __package__:
    from .graph_delta_checks import Probe, balanced_collision, switch, g
else:
    from graph_delta_checks import Probe, balanced_collision, switch, g


def run(n, target, **kw):
    p = Probe(n, target)
    try:
        actual = g.recover(p.degrees, p.ask, **kw)
    except g.Refusal as error:
        return {"status": "refused", "reason": str(error), "sums": sum(p.calls.values())}
    if actual != target:
        raise AssertionError("incorrect reconstruction")
    return {"status": "exact", "sums": sum(p.calls.values()), "rows": len(p.calls),
            "highest_order": max(p.calls.values(), default=0),
            "raw_payload_bits": p.bits}


def compare(n, x, y, bounds):
    return {
        "n": n, "new_edges": len(y), "flips": len(x ^ y), "bounds": bounds,
        "static": run(n, y),
        "old_strict": run(n, y, old=x, **bounds),
        "old_flexible": run(n, y, old=x, strict_min=False, **bounds)
    }


def main():
    n = 256
    band = {(i, j) for i in range(1, n + 1) for j in range(i+1, min(i+6, n+1))}
    matching = {(i, i + 1) for i in range(1, n, 2)}
    bip = {(i, j) for i in range(1, n//2 + 1) for j in range(n//2 + 1, n + 1)}
    m4 = dict(max_changes=4)
    trials = {}
    trials['band_unchanged_m3'] = compare(n, band, band, dict(max_changes=3))
    trials['band_unchanged_m4'] = compare(n, band, band, m4)
    for a, c in [(1, 30), (61, 162), (235, 250)]:
        trials['band_switch_' + str(a)] = compare(n, band,
                                                   switch(band, a, a+1, c, c+1), m4)
    trials['band_add'] = compare(n, band, band | {(61, 162)}, dict(max_changes=1))
    trials['band_drop'] = compare(n, band, band - {(61, 62)}, dict(max_changes=1))
    trials['band_no_bound'] = compare(n, band, switch(band, 61, 62, 162, 163), {})
    many = set(band)
    for a in range(1, 128, 2):
        many = switch(many, a, a + 1, a + 128, a + 129)
    trials['band_64_switches'] = compare(n, band, many, dict(local_limit=2))
    trials['matching_unchanged'] = compare(n, matching, matching, m4)
    trials['matching_switch'] = compare(n, matching, switch(matching, 61, 62, 163, 164), m4)
    trials['bip_switch'] = compare(n, bip, switch(bip, 61, 189, 62, 190), m4)
    for level in (1, 5):
        count, old, new = balanced_collision(level)
        trials['collision_' + str(level)] = compare(count, old, new,
                                                    dict(max_changes=len(old ^ new)))

    rng = random.Random(531)
    batch = []
    for _ in range(48):
        a, c = sorted(rng.sample(range(1, n), 2))
        while c - a < 7:
            a, c = sorted(rng.sample(range(1, n), 2))
        batch.append(compare(n, band, switch(band, a, a+1, c, c+1), m4))
    summaries = {}
    for mode in ('static', 'old_strict', 'old_flexible'):
        assert all(row[mode]['status'] == 'exact' for row in batch)
        summary = {'count': len(batch)}
        for field in ('sums', 'rows', 'highest_order', 'raw_payload_bits'):
            values = [row[mode][field] for row in batch]
            summary[field] = dict(min=min(values), mean=mean(values), max=max(values),
                                  total=sum(values))
        summaries[mode] = summary

    assert trials['matching_unchanged']['old_strict']['sums'] == n // 2 - 1
    assert trials['band_unchanged_m3']['old_strict']['sums'] == 0
    assert trials['bip_switch']['static']['status'] == 'refused'
    assert trials['bip_switch']['old_strict']['status'] == 'refused'
    assert trials['bip_switch']['old_flexible']['status'] == 'exact'
    assert trials['collision_5']['old_flexible']['status'] == 'refused'
    return dict(fully_synthetic=True, degree_scalars_extra_per_case='n',
                other_costs_excluded=['prior graph', 'promise', 'indices', 'transport'],
                trials=trials, band_switch_batch_seed531=summaries)


if __name__ == '__main__':
    print(json.dumps(main(), sort_keys=True, indent=2))
