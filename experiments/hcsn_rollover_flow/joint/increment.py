"""Cross-fitted residual probe of HX beyond generic or ablated encoders."""
from pathlib import Path
import argparse
import numpy as np
from .frame import PREFIX,data,make_views
from .study import nested,predict,save,reports,summarize,HERE,PEN
from .inference import comparisons


def features(mode,gap=0):
    out=[(mode,k)for k in ('a','v','sum','tensor')]
    if mode!='stats':
        out.append((mode,'gap'+str(gap)))
    return out


STATS=features('stats')
BASIC=STATS+features('none')+features('leak')+features('poly')
REDUCED=BASIC+features('no_call')+features('no_risk')
BASES={'sum':[('stats','sum')],'stats':STATS,'generic':BASIC,'ablated':REDUCED}
EXTRAS={'hx':features('hx'),'late':features('hx',6)}
PAIRS=tuple((k+'/'+m,k+'/base')for k in BASES for m in EXTRAS)+(
    ('generic/hx','generic/late'),('ablated/hx','ablated/late'))


def solve(x,y):
    return np.linalg.solve(x.T@x+len(x)*PEN*np.eye(x.shape[1]),x.T@y)


def compose(tr,y,projectors=None):
    rows=[]
    models={}
    n=len(y)
    for key,b in BASES.items():
        B=np.column_stack([tr[i]for i in b])
        v=np.eye(4) if key=='sum' else solve(B,y)
        models[key,'base']=(b,v)
        residual=y-B@v
        for kind,z in EXTRAS.items():
            Z=np.column_stack([tr[i]for i in z])
            p,_,rank,_=np.linalg.lstsq(B,Z,rcond=1.e-9)
            if projectors is not None:
                projectors[key,kind]=(b,z,p)
            u=Z-B@p
            assert np.max(abs(B.T@u))/n<1.e-8
            w=solve(u,residual)
            t=np.vstack([v-p@w,w])
            models[key,kind]=(b+z,t)
            assert np.max(abs(B@v+u@w-np.column_stack([B,Z])@t))<1.e-9
            gain=(np.sum(residual**2)-np.sum((residual-u@w)**2))/n-PEN*np.sum(w*w)
            assert gain>=-1.e-12 and abs(gain-np.sum((u.T@residual)*w)/n)<1.e-12
            # Duplicate predictors must yield zero independent signal.
            c=B[:,:4]-B@np.linalg.lstsq(B,B[:,:4],rcond=1.e-9)[0]
            assert np.sum(c*c)/n<1.e-15
            rows.append(dict(base=key,added=kind,base_columns=B.shape[1],base_rank=rank,
                           own_columns=Z.shape[1],fraction_left=np.sum(u*u)/np.sum(Z*Z),
                           calibration_gain=gain,coefficient_norm=np.linalg.norm(w)))
    return models,rows


def run(root,out):
    x,y,a=data(root)
    projectors={}
    dev,locks,fit=nested(x[:PREFIX],y[:PREFIX],a[:PREFIX],
                         lambda tr,h:compose(tr,h,projectors))
    # Clip the one-dimensional OOF line optimum to a convex correction.
    shrink={}
    for k in BASES:
        for name in EXTRAS:
            b=dev[k+'/base']
            delta=dev[k+'/'+name]-b
            z=np.sum((y[:PREFIX]-b)*delta)
            shrink[k,name]=np.clip(z/max(np.sum(delta*delta),1.e-15),0.,1.)
    anchors=[dict(base=k,extra=n,weight=w) for (k,n),w in shrink.items()]
    save(out/'increment_scale.csv',anchors)
    save(out/'increment_lock.csv',locks)
    exp=make_views(x,y[:PREFIX])
    held=predict(fit,exp)
    tests=[];parts=[]
    scores=reports('development',dev,y[:PREFIX],a[:PREFIX])[0]
    for name,s in [('all',slice(None)),('familiar',slice(324)),('new',slice(324,None))]:
        v={k:t[s]for k,t in held.items()}
        target=y[PREFIX:][s]
        who=a[PREFIX:][s]
        rows,actors=reports(name,v,target,who)
        scores+=rows
        save(out/('increment_actors_'+name+'.csv'),actors)
        tests+=comparisons(name,summarize(v,target,who),PAIRS)
        for key in BASES:
            for mode in EXTRAS:
                b=v[key+'/base']
                z=v[key+'/'+mode]
                delta=z-b
                xterm=2*np.sum((target-b)*delta)/len(target)
                energy=np.sum(delta**2)/len(target)
                assert abs((np.sum((target-b)**2)-np.sum((target-z)**2))/len(target)-(xterm-energy))<1.e-11
                B,Z,p=projectors[key,mode]
                u=np.column_stack([exp[i][s] for i in B])
                h=np.column_stack([exp[i][s] for i in Z])
                fraction=np.sum((h-u@p)**2)/np.sum(h*h)
                rate=shrink[key,mode]
                adj=b+rate*delta
                realized=np.sum((target-adj)**2)/len(target)
                reduction=rate*xterm-rate**2*energy
                assert abs(realized+reduction-np.sum((target-b)**2)/len(target))<1e-11
                parts.append(dict(split=name,base=key,added=mode,alignment=xterm,energy=energy,
                                  net_reduction=xterm-energy,fraction_left=fraction,
                                  shrink_risk=realized,shrink_reduction=reduction,
                                  shrink_acc=np.mean(adj.argmax(1)==target.argmax(1))))
    save(out/'increment_summary.csv',scores)
    save(out/'increment_paired.csv',tests)
    save(out/'increment_breakdown.csv',parts)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
