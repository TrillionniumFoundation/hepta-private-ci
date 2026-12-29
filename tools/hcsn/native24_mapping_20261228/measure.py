"""No labels. Round trip numerical subrecords and audit transfer."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from .transfer import (POINTS,encode,decode,grid,extension,calibrated,retarget,same)
from .test_transfer import residual


def inputs(source,receipts):
    data = []
    index = []
    for phase in ('first','second','reserve'):
        for size in ('0.1B','0.5B','1B'):
            path = source/phase/(size+'.npz')
            sig = sha256(path.read_bytes()).hexdigest()
            meta = json.loads((receipts/phase/(size+'.json')).read_bytes())
            if sig!=meta['artifact_sha256'] or meta['size']!=size:
                raise ValueError("source")
            with np.load(path,allow_pickle=False) as z:
                theta,x,y = z['weights'],z['features'],z['events'][:,0]
            if (theta.shape!=x.shape or theta.shape!=(len(y),3) or theta.dtype!='<f4' or
                    x.dtype!='<f4' or not np.isfinite(x).all() or not np.isfinite(theta).all()
                    or len(y)!=meta['score_count'] or not (x[:,2]==1.).all()):
                raise ValueError("source layout")
            if not np.array_equal(np.clip(np.sum(theta*x,axis=1,dtype='<f4'),0.,1.),y):
                raise ValueError("old prediction")
            index.append(dict(phase=phase,size=size,source=sig,count=len(y)))
            data.append(np.column_stack((theta[:,[2,0,1]],x[:,:2],y)))
    joined = np.vstack(data).astype(float)
    if joined.shape!=(23865,6):
        raise ValueError("panel count")
    return index,joined[:,:3],joined[:,3:5],joined[:,5]


def errors(actual,expected):
    gap = np.abs(actual-expected)
    if not np.isfinite(gap).all():
        raise ArithmeticError("gap")
    return dict(n=gap.size,mean=float(gap.mean()),maximum=float(gap.max()),
                outside=int((gap>1.e-7).sum()),
                flips=int(np.sum((actual>=.5)!=(expected>=.5))))


def score(w,origin,x,y):
    actual = grid(w)
    return dict(anchors=errors(actual[:,:3],origin[:,:3]),extra=errors(actual[:,3:],origin[:,3:]),
                five=errors(actual,origin),unsupported_extension=errors(extension(w,x),y))


def experiment(source,receipts,out):
    res = residual()
    if not np.all(res<=1.e-26):
        raise ArithmeticError("reference")
    index,theta,x,y = inputs(source,receipts)
    b,u,v = theta.T
    origin = np.clip((b[:,None]+u[:,None]*POINTS[:,0])+v[:,None]*POINTS[:,1],0.,1.)
    legal = (x[:,None,:]==POINTS).all(axis=2).any(axis=1)
    a,s = calibrated(origin[:,:3])
    adj,t = retarget(a,x,y)
    copies = np.clip(theta,-3.,3.)
    limits = [same(-3.*(1.+POINTS.sum(axis=1))),same(3.*(1.+POINTS.sum(axis=1)))]
    too_far = np.maximum(np.maximum(limits[0]-origin,origin-limits[1]),0.)
    info = dict(reference=res.tolist(),rows=len(x),inputs_in_domain=int(legal.sum()),
                unclipped_weight_violations=int((copies!=theta).sum()),
                noninvertible_anchors=s.sum(axis=0).tolist(),
                noninvertible_current=int(t.sum()),limits=np.array(limits).tolist(),
                unavoidable_outside=(too_far>1.e-7).sum(axis=0).tolist(),
                lower_bound_mean=float(too_far.mean()),
                order=index,methods={})
    out.mkdir(parents=True)
    for name,cell in [('copy',copies),('three',a),('continuous',adj)]:
        path = out/(name+'.bin')
        w = np.repeat(cell[:,None,:],2,axis=1)
        path.write_bytes(encode(w))
        raw = path.read_bytes()
        loaded = decode(raw,len(w))
        if not np.array_equal(loaded,w):
            raise ValueError("round trip")
        scores = score(loaded,origin,x,y)
        summaries = []
        pos = 0
        for entry in index:
            span = slice(pos,pos+entry['count'])
            summaries.append(score(loaded[span],origin[span],x[span],y[span]))
            pos = span.stop
        passed = bool(legal.all() and all(not scores[k]['outside'] and not scores[k]['flips']
                                           for k in ['five','unsupported_extension']))
        info['methods'][name] = dict(**scores,necessary=passed,by_source=summaries,
                                     bytes=len(raw),sha256=sha256(raw).hexdigest())
    (out/'result.json').write_text(json.dumps(info,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    return info


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['source','receipts','out']:
        p.add_argument(name,type=Path)
    a = p.parse_args()
    report = experiment(a.source,a.receipts,a.out)
    print({k:v for k,v in report.items() if k not in ('order','methods')})
    for name,v in report['methods'].items():
        print(name,{k:v[k] for k in ('anchors','extra','five','unsupported_extension')})
