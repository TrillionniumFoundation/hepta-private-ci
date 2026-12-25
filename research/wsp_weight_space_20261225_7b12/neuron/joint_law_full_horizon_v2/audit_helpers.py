"""Exact helper definitions copied from completed saved-only audit v3."""
from fractions import Fraction as F
import hashlib
import json
import os


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def document(entries, name, decoder):
    obj = json.loads(entries[name + '.json'])
    values = []
    for i, expected in enumerate(obj['fraction_parts']):
        raw = entries[name + '.fractions.' + str(i).zfill(3) + '.bin']
        assert pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}
        first, rows = decoder.slots(raw)
        assert first == len(values) == expected['first'] and len(rows) == expected['count']
        assert all(len(row) == 1 for row in rows)
        values.extend(row[0] for row in rows)
    assert len(values) == obj['fraction_count']
    def walk(x):
        if type(x) is dict:
            if set(x) == {'$fraction'}:
                assert type(x['$fraction']) is int and 0 <= x['$fraction'] < len(values)
                return values[x['$fraction']]
            return {k: walk(v) for k, v in x.items()}
        if type(x) is list:
            return [walk(v) for v in x]
        return x
    return walk(obj['document']), len(values)


def at(vector, theta):
    return theta * vector[0] + (1 - theta) * vector[1]


def metrics(values, eta, prefix):
    mean = sum((r * p for (r, n), p in values.items()), F(0))
    calls = sum((n * p for (r, n), p in values.items()), F(0))
    remaining, loss = F(1, 20), F(0)
    for (reward, _), probability in sorted(values.items()):
        take = min(remaining, probability)
        loss -= take * reward
        remaining -= take
        if not remaining:
            break
    assert remaining == 0
    risk = loss * 20
    fixed = mean - 5 * sum((p * max(-r - eta, F(0)) for (r, n), p in values.items()), F(0))
    fixed -= calls / 100 + eta / 4
    value = mean - risk / 4 - calls / 100
    assert value >= fixed
    return dict(mean=mean, calls=calls, CVaR95=risk, research_J=value,
                fixed_eta_lower_bound=fixed, eta_gap=value-fixed, prefix_calls=prefix)


def canonical(values):
    return [[str(r), n, str(p)] for (r, n), p in sorted(values.items())]


def save_new(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
