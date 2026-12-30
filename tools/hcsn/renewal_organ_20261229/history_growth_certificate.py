"""Readout scores only. No execution surface, optimizer, training data or model loader."""
from itertools import product
from pathlib import Path
import json

Q = 1 << 24


def check(ok):
    if not ok:
        raise ValueError('invalid numeric certificate')


def scores(x, w):
    """Q24 feature vector to signed Q24 scores. The last two coordinates are binary flags."""
    check(len(x) == 28 and x[0] == Q and all(type(v) is int and 0 <= v <= Q for v in x))
    check(x[26] in (0, Q) and x[27] in (0, Q))
    check(len(w) == 4 and all(len(row) == 28 and all(type(e) is int for e in row) for row in w))
    y = []
    for row in w:
        check(Q * sum(map(abs, row)) < 2**63)
        s = sum(a * b for a, b in zip(x, row))
        y.append((1 if s >= 0 else -1) * (abs(s) // Q))
    return y


def verify(d):
    check(d['unit'] == Q and d['base_decision'] == [[-10066330,-8388608,3355443,0,0,1677722,0,0,0,0,16777216,0,0,0,0,0,-5033165,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[-8388608,0,-3355443,0,33554432,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[-15938355,0,0,16777216,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]])
    w = d['base_decision']
    coords = [i for i in range(1, 26) if any(r[i] for r in w)]
    check(len(coords) == 7)
    for a, b in product(range(4), repeat=2):
        if a != b:
            check(all(w[a][i] * w[b][i] <= 0 for i in coords))
    require = [59*Q//100+1, 49*Q//100+1, 49*Q//100+1]
    original = [[0,0,2*Q,0],[0,4*Q,0,0]]
    check(d['former'] == original)

    def apply(patch):
        check(len(patch) == 2 and all(len(v) == 4 for v in patch))
        return [row+[patch[0][k],patch[1][k]] for k,row in enumerate(w)]

    def verify_patch(patch, lower):
        m = apply(patch)
        peak = max(abs(x) for row in patch for x in row)
        mins = [2**60] * 3
        b1 = b2 = -(2**60)
        for values in product((0,Q), repeat=len(coords)):
            x = [Q] + [0]*25
            for i,v in zip(coords, values):
                x[i] = v
            y = scores(x+[0,0],m)
            check(y == scores(x+[0,0],apply(original)))
            b1 = max(b1, y[1]-y[2])
            b2 = max(b2, y[2]-y[1])
            for j, (f,t) in enumerate(((Q,0),(0,Q),(Q,Q))):
                y = scores(x+[f,t],m)
                target = 1 if t else 2
                mins[j] = min(mins[j], y[target]-max(v for i,v in enumerate(y) if i != target))
        if lower:
            check(all(a >= b for a,b in zip(mins,lower)))
            bound = max(b2+lower[1], b2+lower[2]+b1+lower[0])
            check(2*(peak-1) < bound <= 2*peak)
        return mins, peak

    orig,_ = verify_patch(original,None)
    check(orig == d['old_margin'])
    result = {}
    for key, target in [('patch',require), ('taskFloor',[orig[0],min(orig[1:]),min(orig[1:])]), ('perCaseFloor',orig)]:
        p = d[key] if key=='patch' else d[key]['weights']
        mins,peak = verify_patch(p,target)
        check(mins == (d['new_margin'] if key=='patch' else d[key]['margins']))
        check(peak == (d['max_abs_after'] if key=='patch' else d[key]['peak']))
        result[key] = {'peak':peak,'gap':mins}
    return result


if __name__=='__main__':
    print(json.dumps(verify(json.loads(Path(__file__).with_name('history_growth.json').read_bytes())),sort_keys=True))
