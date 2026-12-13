"""Use four unlabeled reference clips from one familiar prompt for person calibration."""
import argparse
from pathlib import Path
import numpy as np
from .frame import data, PREFIX, shape, acoustic, frames, channel, summary, normalize, krr
from .study import save, reports, summarize, HERE
from .inference import comparisons

MODES=('stats','hx','leak','poly','none','no_call','no_risk')
TESTS=(
    ('hx/tuned','hx/raw'),('hx/tuned','hx/audio'),('hx/tuned','hx/video'),
    ('hx/tuned','stats/tuned'),('hx/tuned','poly/tuned'),('hx/tuned','leak/tuned'),
    ('hx/tuned','none/tuned'),('hx/tuned','no_call/tuned'),('hx/tuned','no_risk/tuned'),
    ('hx/one','hx/raw'),('stats/tuned','stats/raw'),('stats/tuned','stats/audio'),
    ('stats/tuned','stats/video'),('stats/one','stats/raw'))
LEVELS=(0.,.5,1.)


def sample(root):
    x,y,a=data(root)
    local=np.fromfile(Path(root)/'model'/'clips.u8',np.uint8).reshape(-1,243)[:,1]
    support=(np.arange(len(a))<PREFIX+324)&(local==0)
    assert np.all(np.bincount(a[support])==4)
    ids=np.flatnonzero(support).reshape(-1,4)
    assert np.all(a[ids]==np.arange(91)[:,None])
    assert np.all(local[ids]==0)
    # Independent of individual targets. This archive orders clips by class.
    selected=np.random.default_rng(91652).integers(0,4,size=91)
    one=ids[np.arange(91),selected]
    q=np.where(~support)[0]
    assert len(q)==943 and (a[q]<64).sum()==511
    assert (a[q[511:727]]>=64).all() and (q[727:]>=PREFIX+324).all()
    return x,y[q],a[q],q,ids,one


def center_kernel(f,ids,who,n,scenario):
    """Distances to training queries after shifting by a speaker reference."""
    u=normalize(f[ids],n)
    rows=len(who)
    total=int((rows+4*rows+rows))
    assert len(u)==total
    p=u[:rows]
    anchor=u[rows:rows*5].reshape(rows,4,-1).mean(1)
    one=u[rows*5:]
    if scenario=="wrong":
        speakers=np.unique(who[n:])
        mapping={int(i):int(j)for i,j in zip(speakers,np.roll(speakers,7))}
        alt=np.array([np.where(who==mapping[int(i)])[0][0] for i in who[n:]])
        assert np.all(who[alt]!=who[n:])
        anchor[n:]=anchor[alt]
    elif scenario=="one":
        anchor[n:]=one[n:]
    return p,anchor


def distances(pair,n):
    p,anchor=pair
    width=p.shape[-1]
    def form(z):
        d=(z*z).mean(1)
        return np.maximum(d[:,None]+d[:n]-2*(z@z[:n].T)/width,0.)
    a=form(p)
    b=form(anchor)
    c=form(p-anchor)-a-b
    def evaluate(level):
        sq=np.maximum(a+c*level+b*level**2,0.)
        return .5*(np.exp(-sq/3)+np.exp(-sq))
    # Cross-check the shift expansion against an explicit direct shift.
    assert np.max(abs(form(p-.5*anchor)-(a+.5*c+.25*b)))<1e-10
    return evaluate


def candidates(x,q,who,ref,one,y,scenario):
    n=len(y)
    ids=np.r_[q,ref[who].reshape(-1),one[who]]
    z=x[ids]
    a,v=z[:,:,:10],z[:,:,10:]
    af,vf=frames(a,n),frames(v,n)
    def bank(z):
        r=center_kernel(z,np.arange(len(z)),who,n,scenario)
        return distances(r,n)
    raw=bank(shape(a)),bank(acoustic(a)),bank(shape(v))
    for mode in MODES:
        if mode=='stats':
            ka,kb,kv=raw
        else:
            ka=bank(summary(channel(af,mode)))
            kb=None
            kv=bank(summary(channel(vf,mode)))
        for s in LEVELS:
            A=ka(s) if kb is None else .5*(ka(s)+kb(s))
            V=kv(s)
            for task,k,pen in [('audio',A,.5),('video',V,1.),('both',A+.5*V,.5)]:
                yield (mode,task,s),krr(k,y,pen)


def tune(x,q,who,ref,one,y):
    index=np.random.default_rng(915613).permutation(64)%4
    records=[];held={}
    for i in range(4):
        hide=index[who]==i
        ids=np.r_[np.where(~hide)[0],np.where(hide)[0]]
        assert set(who[hide]).isdisjoint(who[~hide])
        for k,v in candidates(x,q[ids],who[ids],ref,one,y[~hide],'correct'):
            if k not in held:
                held[k]=np.full_like(y,np.nan)
            held[k][hide]=v
        print("support selection fold",i,flush=True)
    chosen={}
    for mode in MODES:
        for task in ('audio','video','both'):
            items=[(mode,task,l)for l in LEVELS]
            risks=[float(np.sum((y-held[k])**2)/len(y))for k in items]
            assert np.all(np.isfinite(risks))
            s=int(np.argmin(risks))
            chosen[mode,task]=items[s]
            for j,k in enumerate(items):
                records.append(dict(mode=mode,task=task,level=k[2],risk=risks[j],selected=int(s==j)))
    return chosen,records


def run(root,out,release):
    x,y,who,q,ref,one=sample(root)
    n=511
    fit=tune(x,q[:n],who[:n],ref,one,y[:n])
    chosen,rows=fit
    save(out/'support_lock.csv',rows)
    if not release:
        return
    z={}
    for scenario in ['correct','one','wrong']:
        for (mode,task,s),v in candidates(x,q,who,ref,one,y[:n],scenario):
            if scenario=='correct' and task=='both' and s==0:
                z[mode+'/raw']=v
            if (mode,task,s)==chosen[mode,task]:
                if task=='both':
                    name='tuned' if scenario=='correct' else scenario
                    z[mode+'/'+name]=v
                elif scenario=='correct':
                    z[mode+'/'+task]=v
    report=[];stats=[]
    for name,sl in [('all',slice(None)),('familiar',slice(216)),('new',slice(216,None))]:
        scores={k:v[sl] for k,v in z.items()}
        labels=y[n:][sl]
        people=who[n:][sl]
        r,person=reports(name,scores,labels,people)
        report+=r
        save(out/('support_actors_'+name+'.csv'),person)
        stats+=comparisons(name,summarize(scores,labels,people),TESTS)
    save(out/'support_summary.csv',report)
    save(out/'support_paired.csv',stats)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--release',action='store_true')
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.release)
