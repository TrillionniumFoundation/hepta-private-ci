"""Exact four-label readout tie witness. The Q24 state is synthetic."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

NATIVE = '8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'
U = 1 << 24


def guard_history(repo):
    source=repo/'research/hcsn_owner_tick_20261228/successors.jsonl'
    archive=repo/'research/hcsn_owner_pft_20261228/ENVELOPE.json'
    raw, stored = source.read_bytes(), archive.read_bytes()
    if (sha256(raw).hexdigest()!='3140e5bb08bd55c760af1e3e68d69a111d90aec100941929bbaf7f168a14e230' or
        sha256(stored).hexdigest()!='8dd12ce3481119fe7d07222c32cb6049aa14fd509e01bc22c4e6101117ade9c3'):
        raise ValueError('history source')
    bounds=[r['brier_and_root_bound_exclusive'] for r in json.loads(stored)
            if r['size']=='0.1B' and r['hidden_abs_bound']==8]
    if len(bounds)!=5:
        raise ValueError('PRED support')
    threshold=max(bounds)+1.e-10
    adopted, retained, uncertain = [], [], []
    for line in raw.splitlines():
        record=json.loads(line)
        old,new=record['qualify']
        gap=min(a-b for a,b in zip(old,new,strict=True))
        if not math.isfinite(gap) or record['take'] != (gap>0):
            raise ValueError('stored dual gate')
        if gap>threshold:
            adopted.append(gap)
        elif gap< -threshold:
            retained.append(-gap)
        else:
            uncertain.append(gap)
    return dict(post_hoc=True,maximum_metric_bound=max(bounds),rounding_margin=1.e-10,
                stable_take=len(adopted),stable_retain=len(retained),uncertain=len(uncertain),
                smallest_take_gap=min(adopted),smallest_retain_gap=min(retained))


def tie(repo):
    raw=(repo/'research/hcsn_owner_tick_20261228/native.json').read_bytes()
    if sha256(raw).hexdigest()!=NATIVE:
        raise ValueError('native input')
    summaries=[]
    for spec, d in zip(json.loads(raw)['results'],[1024,2048,2560],strict=True):
        row=spec['rows'][2]
        # Sparse hidden input is -1 Q24 unit in dimension zero, all others zero.
        w=[(2*math.sqrt(2)/d)*(math.cos(32*t)+math.cos(36*t))
           for t in [math.pi*(i+.5)/d for i in range(d)]]
        base=struct.pack(f'<{d+1}f',*w,.5)
        w=struct.unpack(f'<{d+1}f',base)
        child=struct.pack(f'<{d+1}f',*[x*.5 for x in w[:-1]],.5)
        if row['successes']!=2 or sha256(child).hexdigest()!=row['patch']:
            raise ValueError('PRED child mismatch')
        def q(blob):
            k=round(struct.unpack('<f',blob[:4])[0]*U)
            b=round(struct.unpack('<f',blob[-4:])[0]*U)
            if not 0<k<U or b!=U//2:
                raise ValueError('domain')
            return k,(b*U-k)//U
        k,x=q(base)
        v,z=q(child)
        y=(Fraction(x)+U//2)/2
        if not x==z<y<U:
            raise ArithmeticError('no strict decision difference')
        # Four identical binary targets of 1 imply a constant loss vector.
        # Its log-mean-exp at every risk parameter equals the same Brier score.
        margin=(1-Fraction(x,U))**2-(1-y/U)**2
        summaries.append(dict(size=spec['size'],patch=row['patch'],old_weight_q24=k,new_weight_q24=v,
                              old_q24=x,new_q24=z,readonly_q24=str(y),
                              readonly_gain_exact=str(margin),readonly_gain=float(margin),
                              direct_gate=False,readonly_gate=True))
    return dict(prefix=[1,0,1,0],qualification=[1,1,1,1],synthetic_hidden_q24={'0':-1},
                other_coordinates=0,reachable_from_tasks=None,cases=summaries,history=guard_history(repo))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path,nargs='?',default=Path(__file__).resolve().parents[3])
    print(json.dumps(tie(parser.parse_args().repo),indent=2))
