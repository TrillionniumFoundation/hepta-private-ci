"""Replay class, position and set lookups from a private BBH prediction trace."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, need, _check

WEIGHTS = 'f55bb10433f4bef8e8f1992794480c13a3fa17fce4510e4fb79e1b5d40132647'
SETS = 'ab75392c41005fdc8a62d68d5be930c2416aca986147ffc80d8bfa3e35c5a355'


def payload(which='taxonomy'):
    need(which in ('taxonomy', 'order', 'sets'), 'which bank')
    if which == 'sets':
        return _load('qs_membership.json', SETS)['weights']
    return _load('bc_weights.json', WEIGHTS)[which]


def verify(path, expected, taxonomy=None, order=None, sets=None):
    raw = Path(path).read_bytes()
    need(sha256(raw).hexdigest() == expected, 'binding')
    panel = json.loads(raw)
    need(len(panel['items']) == 500 and panel['methods'][:4] ==
         ['naive', 'typed', 'strict', 'direct'], 'panel')
    maps = []
    supplied = [taxonomy, order, sets]
    for key, value in zip(['taxonomy', 'order', 'sets'], supplied):
        ref = payload(key)
        w = ref if value is None else value
        _check(w)
        need(w == ref, 'bank')
        maps.append(w)
    shared = maps[0][:4]
    need(all(x[:4] == shared for x in maps), 'transitions')
    op, log = compile_ops()
    first = [op(list(range(16)), t) for t in shared]
    state = [op(first[j//4], shared[j%4]) for j in range(16)]
    cache = {}
    for k, w in enumerate(maps):
        for row in range(4, 8):
            for col in range(16):
                y = op(state[col], w[row])
                need(y == [w[row][col]]*16, 'map')
                cache[k, row, col] = y[0]
    calls = [[0, 0, 0], [0, 0, 0]]
    for i, record in enumerate(panel['items']):
        need(record['out'][1] == record['out'][3], 'host disagreement')
        for kind, a, b, value in record['trace']:
            if kind == 0:
                actual = (cache[0, 4+b//4, a] >> (b % 4)) & 1
                direct = int(b in (0, a) or b == 1 and a in (2, 15) or b == 10 and a in (3, 4))
            elif kind == 1:
                actual = cache[1, b, a]
                pos = a+[-1, 1, -2, 2][b-4]
                direct = pos if a < 15 and 0 <= pos < 15 else 15
            elif kind == 2:
                actual = cache[2, 4+a//4, 4*(a % 4)+b]
                x, y = bool(b & 2), bool(b & 1)
                direct = int([True, x, y, x and y, x or y, x and not y, not x and not y,
                              not x, not y, not x and y, x != y, x == y][a])
            else:
                raise ValueError('unknown operation')
            need(actual == value == direct, 'operator agreement')
            calls[i//250][kind] += 1
    need(log['good'] == 212, 'VM call count')
    SOURCE.check()
    return dict(pin=expected, physical=[v is not None for v in supplied], vm=log, calls=calls)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(',', ':')))
