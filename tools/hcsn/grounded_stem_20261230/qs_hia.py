"""VM readout of the Boolean table and independent bounded-inventory replay."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import SOURCE, compile_ops
from sv_hia import need, _load, _check

SPEC = 'ab75392c41005fdc8a62d68d5be930c2416aca986147ffc80d8bfa3e35c5a355'
CHECK = 'af5c406192b09f70fbf1e08aa52cec01a80cd66310b2ce1d7ec6fa31336a6ad0'


def payload():
    return _load('qs_membership.json', SPEC)['weights']


def _brute(cap, keys):
    out = {}
    for a, b, c, d in product(range(cap+1), repeat=4):
        y = (a+b+c+d, c+d, b+d, d)
        v = [sum(x*t for x, t in zip((a, b, c, d), coeff)) for coeff in keys]
        for u in range(16):
            data = tuple(z if u & (1 << j) else -1 for j, z in enumerate(y))
            if max(data) > 5:
                continue
            if data not in out:
                out[data] = [[z, z] for z in v]
            else:
                for row, z in zip(out[data], v):
                    row[0] = min(row[0], z)
                    row[1] = max(row[1], z)
    return out


def verify(weights=None):
    w = payload() if weights is None else weights
    _check(w)
    need(w == payload(), 'physical readback')
    op, log = compile_ops()
    first = [op(list(range(16)), w[i]) for i in range(4)]
    state = [[op(v, w[j]) for j in range(4)] for v in first]
    keys = []
    for code in range(12):
        coeff = []
        for j in range(4):
            outputs = op(state[code % 4][j], w[4+code//4])
            a, b = bool(j & 2), bool(j & 1)
            k = int([True, a, b, a and b, a or b, a and not b, not a and not b,
                     not a, not b, not a and b, a != b, a == b][code])
            need(outputs == [k]*16, 'membership')
            coeff.append(k)
        keys.append(coeff)
    a, b = _brute(5, keys), _brute(6, keys)
    trace = []
    for i in range(7**4):
        y = tuple((i//(7**j)) % 7 - 1 for j in range(4))
        for j in range(12):
            if y not in a:
                need(y not in b, 'conflict')
                trace.append([0])
            elif a[y][j][1] < b[y][j][1]:
                trace.append([1, a[y][j][0]])
            else:
                trace.append([2]+a[y][j])
    check = _load('qs_check.json', CHECK)
    stamp = sha256(json.dumps(trace, separators=(',', ':')).encode('ascii')).hexdigest()
    need(stamp == check['oracle'] and len(trace) == 28812 and log['good'] == 68, 'oracle')
    SOURCE.check()
    return dict(vm=log, oracle=stamp, checked=len(trace), physical=weights is not None)


if __name__ == '__main__':
    print(json.dumps(verify(), sort_keys=True, separators=(',', ':')))
