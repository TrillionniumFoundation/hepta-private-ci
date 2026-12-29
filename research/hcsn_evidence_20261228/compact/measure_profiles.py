"""Numerical transfer study without reading labels or issuing runtime artifacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from tools.hcsn.native24_mapping_20261228.measure import errors,inputs
from tools.hcsn.native24_mapping_20261228.limits import bounds
if __package__:
    from .profiles import (CONTEXTS, Link, affine, compact_weights, current, decode, drive, encode,
                          grid, linked_weights, polynomial_weights, solve_a, support)
    from .test_profiles import references
else:
    from profiles import (CONTEXTS, Link, affine, compact_weights, current, decode, drive, encode,
                          grid, linked_weights, polynomial_weights, solve_a, support)
    from test_profiles import references


def summary(q, target, compact, current_q=None, y=None):
    result = dict(eleven=errors(q,target), five=errors(q[:,:5],target[:,:5]),
                  sixth=errors(q[:,5],target[:,5]), six=errors(q[:,:6],target[:,:6]),
                  later=errors(q[:,6:],target[:,6:]))
    if compact:
        result['extra_six'] = errors(q[:,5:],target[:,5:])
        cur = errors(current_q,y)
        cur['f32_mismatch'] = int((current_q.astype('<f4').view('<u4') != y.astype('<f4').view('<u4')).sum())
        result['continuous'] = cur
    return result


def experiment(source,receipts,emit=None):
    index,theta,x,y = inputs(source,receipts)
    n = len(theta)
    region = support(x)
    target = np.clip(np.column_stack([affine(theta,*pt) for pt in CONTEXTS]),0.,1.)
    event = affine(theta,*x.T)
    comp = theta.copy()
    comp[:,0] += y-event
    drives,bad = solve_a(target[:,:6])
    desired,unreachable = solve_a(y)
    wc,nc = compact_weights(drives,desired,region)
    wp,np_ = polynomial_weights(drives)
    link = Link()
    adjusted = Link(quadratic=True)
    z = np.linspace(0.,1.,65537)
    _,high = bounds()['enclosure']
    legal = (x[:,None,:]==CONTEXTS).all(axis=2).any(axis=1)
    info = dict(polynomial_fixture=references(), order=index, rows=n,
                continuous_finite=int(np.isfinite(x).all(axis=1).sum()),
                continuous_in_eleven=int(legal.sum()), in_disk=int((region[0]>0).sum()),
                centers=int(region[2].sum()), min_constant_fraction=float((1.-region[1]).min()),
                baseline_f64=errors(np.clip(event,0.,1.),y),
                lower_bound_above_upper_by_point=(target>high+1.e-7).sum(axis=0).tolist(),
                lower_bound_above_upper_continuous=int((y>high+1.e-7).sum()),
                bounded_solve_outside=bad.sum(axis=0).tolist(),
                bounded_solve_outside_continuous=int(unreachable.sum()),
                clipped_a0=nc,clipped_polynomial_coefficients=np_,
                link=dict(**link.info,probe=errors(link(drive(.25,z)),z)),
                adjusted=dict(**adjusted.info,probe=errors(adjusted(drive(.25,z)),z)),
                bias_change_max=float(np.max(np.abs(comp[:,0]-theta[:,0]))),methods={})
    for compact,model,start in [(True,'HCSNCF01',wc),(False,'HCSNPY01',wp)]:
        for mode,w in [('original',start),('linked',linked_weights(theta,compact)),
                       ('linked_bias',linked_weights(comp,compact)),
                       ('quadratic_bias',linked_weights(comp,compact))]:
            raw = encode(w)
            loaded = decode(raw,n)
            if loaded.tobytes()!=w.tobytes():
                raise ValueError('round trip')
            q = grid(loaded,compact)
            actual = current(loaded,x,region) if compact else None
            if mode!='original':
                reader = adjusted if mode == "quadratic_bias" else link
                q = reader(q)
                if compact:
                    actual = reader(actual)
            score = summary(q,target,compact,actual,y)
            parts = []
            pos = 0
            for entry in index:
                span = slice(pos,pos+entry['count'])
                parts.append(summary(q[span],target[span],compact,
                                     actual[span] if compact else None,y[span]))
                pos = span.stop
            ok = compact and all(not score[k]['outside'] and not score[k]['flips']
                                 for k in ('eleven','continuous'))
            info['methods'][model+'_'+mode] = dict(**score, rows=n, score_pass=ok,
                changed_readout=(mode!='original'), by_source=parts,
                bytes=len(raw),sha256=sha256(raw).hexdigest())
    if emit is not None:
        if __package__:
            from .replay import readout
        else:
            from replay import readout
        emit.mkdir(parents=True)
        (emit/'records.bin').write_bytes(encode(linked_weights(comp, True)))
        (emit/'lookup.bin').write_bytes(adjusted.encode())
        (emit/'result.json').write_text(json.dumps(info, ensure_ascii=False,indent=2,allow_nan=False)+'\n')
        restored = readout(emit,x,emit/'result.json')
        if (restored.astype('<f4').tobytes() != y.astype('<f4').tobytes() or
                errors(restored,y)['outside'] or errors(restored,y)['flips']):
            raise ArithmeticError('offline replay mismatch')
    return info


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('source','receipts','output'):
        p.add_argument(k,type=Path)
    p.add_argument("--emit",type=Path)
    args = p.parse_args()
    info = experiment(args.source,args.receipts,args.emit)
    args.output.write_text(json.dumps(info,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print({k:v for k,v in info.items() if k not in ['order','methods']})
    for k,v in info['methods'].items():
        print(k,{f:s for f,s in v.items() if f in ['eleven','continuous','five','six','later']})
