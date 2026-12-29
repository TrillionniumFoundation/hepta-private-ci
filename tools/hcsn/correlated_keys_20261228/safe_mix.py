"""Clip sharing by a worst-direction bound or a finite list of variants."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from .drift import swaps, token_key, Physical, Reader, DRIVE, SIZES, compile_field


def variants(terms, bins, operation):
    ids = []
    features = []
    for i, term in enumerate(terms):
        for s in sorted(set(operation(term))):
            ids.append(i)
            features.append(token_key(s,bins))
    return np.array(ids), np.array(features,dtype='f4')*np.float32(np.sqrt(.75))


def deletion(s):
    for start,c in enumerate(s):
        if c.isalpha() and start>0 and start+1<len(s) and s[start-1].isalpha() and s[start+1].isalpha():
            yield s[:start]+s[start+1:]


def limits(y,shared,x,ids,variants):
    """Worst absolute movement: finite transpositions or any nonnegative vector of norm <= sqrt(.75)."""
    base = x@shared.T
    envelope = np.max(abs(variants@shared.T-base[ids]),axis=0)
    radius = np.sqrt(.75)
    hi = radius*np.linalg.norm(np.maximum(shared,0),axis=1)
    lo = -radius*np.linalg.norm(np.minimum(shared,0),axis=1)
    worst = np.maximum(hi-base.min(axis=0),base.max(axis=0)-lo)
    if (not np.isfinite(base).all() or not np.isfinite(envelope).all()
            or not np.isfinite(worst).all() or not np.isfinite(y).all()
            or y.shape!=base.shape or (x<0).any() or (variants<0).any()):
        raise ValueError("unexpected shape, sign or value")
    return envelope,worst


def restrict(y,shared,x,bound,limit=.04):
    if not (0<limit<.05) or not np.isfinite(bound).all() or np.any(bound<0):
        raise ValueError('invalid margin')
    scale = limit/np.maximum(limit,bound)
    right = (scale[:,None]*shared).astype('<f4')
    left = (2*(y-x@right.astype(float).T)).T.astype('<f4')
    return np.column_stack((left,right)),scale


def field(W,features,ids,n):
    return W[:,:n].T[ids].astype(float)*.5+features@W[:,n:].astype(float).T


def physical(m,pairs,fields,y,n,batch=448):
    reports = {}
    for key,(ids,z) in pairs.items():
        result = {}
        truth = np.searchsorted(DRIVE,y[ids])
        for method,u in fields.items():
            error = abs(field(u,z,ids,n)-y[ids])
            result[method] = dict(max_linear_error=float(error.max()),
                                changed_addresses=0,query_errors=0,flip_ids=set(),peak_drive=0.)
        for start in range(0,len(z),batch):
            s = slice(start,start+batch)
            names = ids[s]
            q = np.zeros((len(names),n+z.shape[1]),dtype=float)
            q[:,n:] = z[s]
            q[np.arange(len(names)),names] = .5
            circuit = Physical(m,q)
            for method,u in fields.items():
                decoded,peak = circuit.evaluate(u)
                pos = result[method]
                bad = (decoded!=truth[s]).any(axis=1)
                pos['query_errors'] += int(bad.sum())
                pos['flip_ids'].update(names[bad].tolist())
                pos['peak_drive'] = max(pos['peak_drive'],peak)
        for item in result.values():
            item['changed_addresses'] = len(item.pop('flip_ids'))
        reports[key] = dict(queries=len(z),addresses=len(set(ids)),results=result)
    return reports


def run(repaired, models, out, size):
    vocab,_ = compile_field()
    n = len(vocab)
    with np.load(repaired/(size+'.npz'),allow_pickle=False) as z:
        y,first = z['source'].astype(float),z['first']
        x = z['x'][:,n:].astype(float)
    shared = first[:,n:].astype(float)
    t = variants(vocab,x.shape[1],swaps)
    exact,box = limits(y,shared,x,*t)
    finite,a = restrict(y,shared,x,exact)
    universal,b = restrict(y,shared,x,box)
    configurations = dict(finite=finite,nonnegative=universal)
    isolated = np.column_stack((2*y.T,np.zeros_like(shared))).astype('f4')
    for u in [first,isolated,finite,universal]:
        if abs(field(u,x,np.arange(n),n)-y).max()>1.e-5:
            raise ArithmeticError('incorrect nominal mapping')
    energies = {k:float(np.sum(v.astype(float)**2)) for k,v in
                dict(minimum=first,isolated=isolated,**configurations).items()}
    # Deletions were not in the finite bound. Their scores never change the constructed fields.
    p = variants(vocab,x.shape[1],deletion)
    pairs = dict(clean=(np.arange(n),x),transpose=t,deletion=p)
    np.savez_compressed(out/(size+'.npz'),**configurations)
    with Reader(models/size) as m:
        scores = physical(m,pairs,configurations,y,n)
        return dict(size=size,source=m.identity,energy=energies,finite_factor=a.tolist(),
                nonnegative_factor=b.tolist(),finite_envelope=exact.tolist(),
                nonnegative_envelope=box.tolist(),results=scores,
                hashes={k:sha256(v.tobytes()).hexdigest() for k,v in configurations.items()})


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    for arg in ('repaired','models','dest'):
        ap.add_argument(arg,type=Path)
    ap.add_argument('sizes',choices=SIZES,nargs='+')
    a = ap.parse_args()
    a.dest.mkdir(exist_ok=True)
    for size in a.sizes:
        res = run(a.repaired,a.models,a.dest,size)
        (a.dest/(size+'.json')).write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
        print(size,res['energy'],flush=True)
