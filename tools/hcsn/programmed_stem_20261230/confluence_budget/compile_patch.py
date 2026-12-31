"""Directly compile residual coefficients from frozen original keys, without cases."""
import argparse
import base64
import json
from pathlib import Path

import numpy as np

from budget import (HERE, Reader, SHAPE, TAIL, SIZE, FLAVORS, R, base, extra,
                    directions, divide, masks, norms, place, profile, digest, check)
from seed.sense import Digit


def pack(values, width):
    z = np.asarray(values, dtype='i8').ravel()
    check(z.max() < (1<<width) and z.min() >= 0)
    return ((z[:,None] >> np.arange(width)) & 1).astype('u1').ravel()


def plane_bits(c, r, w, groups):
    lo, hi = c-r, c+r
    pieces = []
    for active in groups:
        mid = (lo[active]+hi[active])//2
        high = w[active] > mid
        pieces.append(high.astype('u1'))
        lo[active] = np.where(high, mid+1, lo[active])
        hi[active] = np.where(high, hi[active], mid)
    check((lo<=w).all() and (w<=hi).all())
    return pieces, dict(active=int(groups[0].sum()), splitAgain=int(groups[1].sum()))


def span_bits(c, w, flavor):
    B = directions(c, flavor)
    residual = w-c
    true_projection = residual @ B.T
    # Smallest positive multiple of 32 admitting a symmetric six-bit code.
    step = 32*np.maximum(1, (np.max(abs(true_projection),axis=1)+991)//992)
    q = divide(true_projection,step[:,None])
    check(abs(q).max() <= 31)
    T = q*step[:,None]
    check((2*abs(T-true_projection)<=step[:,None]).all())
    estimate = divide(T @ B, R*R)
    bound = norms(residual-estimate)
    check(((residual-estimate)**2).sum(1).max() <= int(bound.max())**2)
    check(np.all(((residual-estimate)**2).sum(1) <= bound*bound))
    return [pack(step//32,22),pack(bound,19),pack(q & 63,6)], dict(
        coefficients=q.size, largestStep=int(step.max()), largestErrorNorm=int(bound.max()),
        maxGramRowSum=int(abs(B @ B.T).sum(1).max()),
        basis=digest(B.astype('<i4').tobytes()))


def compile_patch(t, flavor, old):
    source = Reader(t.tobytes())
    check(not extra(t).any())
    groups = masks(source.keys)
    pieces = [pack(profile(flavor),28)]
    detail = []
    for i,(c,r,_) in enumerate(source.keys):
        w = old.rows[i][0].astype('i8')
        check(np.all(abs(w-c) <= r))
        if flavor == 'halves':
            part,meta = plane_bits(c,r,w,groups[i])
        else:
            part,meta = span_bits(c,w,flavor)
        pieces.extend(part)
        detail.append(meta)
    data = np.concatenate(pieces)
    used = len(data)
    check(used == (SIZE if flavor=='halves' else SIZE-21))
    data = np.pad(data, (0,SIZE-used))
    raw = np.packbits(data,bitorder='little').tobytes()
    out = place(t,data)
    check(np.array_equal(t,base(out)))
    desc = dict(payload=used, padding=SIZE-used, ones=int(data.sum()), packed=digest(raw),
                stream=digest(out.tobytes()), sensors=detail)
    return data, raw, desc


def build(t):
    verify = json.loads((HERE.parent/'confluence_sense/RESULTS.json').read_bytes())
    teacher = Digit()
    check(digest(t.tobytes()) == verify['decoded'])
    check(teacher.child_hash == verify['augmented'])
    info = dict(parent=verify['decoded'], augmented=teacher.child_hash, tails=[list(z) for z in TAIL],
                available=SIZE, compiler=digest((HERE/'compile_patch.py').read_bytes()),
                runtime=digest((HERE/'budget.py').read_bytes()),
                plan=digest((HERE/'PLAN_ZH.md').read_bytes()))
    bits, packed = {}, {}
    for mode in FLAVORS:
        bits[mode], packed[mode], info[mode] = compile_patch(t,mode,teacher)
    return bits, packed, info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('decoded',type=Path)
    parser.add_argument('--freeze',action='store_true')
    parser.add_argument('--write',type=Path)
    args = parser.parse_args()
    t = np.fromfile(args.decoded,dtype='u1').reshape(SHAPE)
    bits, packed, info = build(t)
    artifacts = {
        'PATCH.bits.base64':base64.b64encode(packed['span'])+b'\n',
        'FROZEN.json':(json.dumps(info,sort_keys=True,indent=2)+'\n').encode()}
    for name,b in artifacts.items():
        path = HERE/name
        if args.freeze:
            with path.open('xb') as f:
                f.write(b)
        else:
            check(path.read_bytes()==b)
    if args.write:
        with args.write.open('xb') as f:
            f.write(place(t,bits['span']).tobytes())
    print(info['span']['stream'])


if __name__ == '__main__':
    main()
