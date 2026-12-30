"""Frozen views and heads. No optimization against task labels."""
import sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clock as C
from clock import PLAN,D,need,quant,sha


def templates(weights):
    xy,y=D.pen_cell.prototypes(False)
    mu=float(C.lengths(xy).sum(1).mean())
    full,ids,_,_=C.compress(weights)
    z,labels=full['pen']
    need(np.array_equal(labels,y),'template order')
    selected=np.array(ids['pen']['gain']).T.ravel()
    need(len(set(selected))==40,'four keys per class')
    families={}
    for method in PLAN['methods']:
        v=C.batch(xy,'original',method,mu)
        q=quant(v)
        if method=='nominal':
            need(np.array_equal(q,z) and np.array_equal(v,D.field(D.pen(xy),'full')),
                 'existing templates')
        families[method]=q
    return mu,y,selected,z,families


def scores(q,w,y,selected):
    # Every product and every partial sum is an exactly representable integer.
    # quant() checks norm <= 2**24 + 10, so Cauchy bounds absolute sums below 2**49.
    vals=q.astype('f8')@w.astype('f8').T
    need(np.array_equal(vals[:12],q[:12]@w.T) and np.isfinite(vals).all(),'integer dots')
    out=[]
    for indices in [selected,np.arange(len(y))]:
        s=np.stack([vals[:,indices[y[indices]==d]].max(1) for d in range(10)],axis=1)
        out.append(s.astype('i8'))
    return out


def leads(z):
    return np.where((z==z.max(1,keepdims=True)).sum(1)==1,z.argmax(1),-1)


def compare(ref,z,y):
    p,r=leads(ref),leads(z)
    gain=(p!=y)&(r==y)
    loss=(p==y)&(r!=y)
    delta=np.bincount(y[gain],minlength=10)-np.bincount(y[loss],minlength=10)
    return dict(changed=int(np.sum(p!=r)),score_rows=int(np.any(ref!=z,axis=1).sum()),
        gain=int(gain.sum()),loss=int(loss.sum()),by_class=delta.tolist())


def record(z,base,prior,y):
    p=leads(z)
    return dict(correct=int(np.sum(p==y)),reject=int(np.sum(p==-1)),
        scores=sha(z.tobytes()),vs_nominal=compare(base,z,y),vs_original=compare(prior,z,y))


def run(data,weights):
    mu,y,sel,parent,keys=templates(weights)
    raw=(data/'pendigits.tes').read_bytes()
    need(sha(raw)==PLAN['pins']['data/pendigits.tes'],'known panel')
    x,labels=D.pen_cell.read_rows(data,'test')
    d=C.lengths(x)
    meta=dict(protocol=C.LOCK,source=sha(raw),n=len(x),counts=np.bincount(labels).tolist(),
       prototype_mean_length=mu,template_count=len(y),zero_segments=int((d==0).sum()),
       zero_examples=int((d.sum(1)==0).sum()),affected=int((d==0).any(1).sum()),
       mean_length=float(d.sum(1).mean()),selected=sha(sel.astype('<i8').tobytes()),
       template_keys={m:sha(w.tobytes()) for m,w in keys.items()})
    observed={}
    original={}
    original_vectors={}
    for view in PLAN['views']:
        panel={}
        baseline={}
        for method in PLAN['methods']:
            a=C.batch(x,view,method,mu)
            q=quant(a)
            if view=='original':
                original_vectors[method]=a
                if method=='nominal':
                    native=D.field(D.pen(x),'full')
                    need(np.array_equal(q,quant(native)),'original input recurrence')
                    meta['max_native_difference']=float(np.max(abs(a-native)))
            fixed=scores(q,parent,y,sel)
            matched=scores(q,keys[method],y,sel)
            lines={}
            for name,z in zip(PLAN['heads'],[fixed[0],matched[0],fixed[1],matched[1]],strict=True):
                if method=='nominal':
                    baseline[name]=z
                if view=='original':
                    original[method,name]=z
                lines[name]=record(z,baseline[name],original[method,name],labels)
            v=original_vectors[method]
            panel[method]=dict(heads=lines,f32_max=float(np.max(abs(a-v))),
                               q24_change=int(np.any(q!=quant(v),axis=1).sum()))
            print(view,method,lines['four_fixed']['correct'],
                  lines['four_fixed']['vs_original']['score_rows'],flush=True)
        observed[view]=panel
    return dict(meta=meta,observed=observed)


if __name__=='__main__':
    y=run(Path(sys.argv[1]),Path(sys.argv[2]))
    with Path(sys.argv[3]).open('x') as out:
        out.write(json.dumps(y,sort_keys=True,separators=(',',':'))+'\n')
