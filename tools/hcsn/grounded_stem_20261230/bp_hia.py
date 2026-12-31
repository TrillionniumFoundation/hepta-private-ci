"""Single-bank replay. A private sealed prediction trace is optional."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, _check, need

SPEC = '5469a168b033c58142e924943acd72a3b37d5621e9eb6bc0a21b622640d86857'
OUT = '5eef7dc3be4d3f6210b9cbd6c9a8da36c13a341451fa03ecfaf4d51809544395'


def payload():
    return _load('bp_weights.json', SPEC)['weights']


def verify(weights=None, path=None):
    w = payload() if weights is None else weights
    _check(w)
    need(w == payload(), 'bank')
    op, log = compile_ops()
    I = list(range(16))
    prefix = [op(I, w[i]) for i in range(4)]
    states = [op(prefix[i//4], w[i%4]) for i in I]
    read = []
    for row in w[4:]:
        got = []
        for i, s in enumerate(states):
            ans = op(s, row)
            need(ans == [row[i]]*16, 'address')
            got.append(ans[0])
        read.append(got)
    parent, left, right, truth = read
    ancestor = op(parent, parent)
    steps = [left, right, op(left, left), op(right, right)]

    def get(kind, a, b):
        if kind == 0:
            return int(b in (a, parent[a], ancestor[a]))
        if kind == 1:
            return steps[b-4][a]
        need(kind == 2, 'trace opcode')
        return (truth[a] >> b) & 1

    values = []
    for i in I:
        for j in I:
            z = get(0, i, j)
            need(z == int(j in (i, 0) or i in (2, 15) and j == 1 or
                          i in (3, 4) and j == 10), 'taxonomy')
            values.append(z)
    for i in I:
        for j in [6, 4, 5, 7]:
            z = get(1, i, j)
            k = i+[-1, 1, -2, 2][j-4]
            need(z == (k if i != 15 and 0 <= k < 15 else 15), 'position')
            values.append(z)
    for i in range(12):
        for j in range(4):
            a, b = bool(j & 2), bool(j & 1)
            z = get(2, i, j)
            need(z == int([True, a, b, a and b, a or b, a and not b, not a and not b,
                           not a, not b, not a and b, a != b, a == b][i]), 'set')
            values.append(z)
    proof = _load('bp_trace.json', OUT)
    fingerprint = sha256(json.dumps(values, separators=(',', ':')).encode('ascii')).hexdigest()
    need(len(values) == 368 and proof['equal'] == fingerprint and log['good'] == 87, 'all calls')
    uses = None
    if path is not None:
        raw = Path(path).read_bytes()
        need(sha256(raw).hexdigest() == proof['trace']['expected'], 'sealed trace')
        uses = [0, 0, 0]
        for t in json.loads(raw)['items']:
            for k, a, b, v in t['trace']:
                need(get(k, a, b) == v, 'trace')
                uses[k] += 1
        need(uses == proof['trace']['uses'], 'counts')
    SOURCE.check()
    return dict(vm=log, operations=len(values), fingerprint=fingerprint,
                private_calls=uses, physical=weights is not None)


if __name__ == '__main__':
    print(json.dumps(verify(path=sys.argv[1] if len(sys.argv) > 1 else None),
                     sort_keys=True, separators=(',', ':')))
