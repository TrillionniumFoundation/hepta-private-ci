"""Same-hour matched-pair transfer test. Only T influences fitted weights."""
from panels import LOCAL,panels,design,targets,csvout,dump,D,inventory,PINS,np,hashlib
import itertools

def groups(b,y):
    m=np.isfinite(y).all(1)
    for i,h in enumerate(b.hour):
        q=np.flatnonzero((b.ix//4==i)&m)
        if len(q)>1: yield h,q
def center(v):
    return v-v.mean(0)
def fit(x,y,gd=False):
    reg=len(x)*.5
    lhs=x.T@x+reg*np.eye(x.shape[1])
    rhs=x.T@y
    if gd:
        # Explicit linear-layer forward and squared-loss backward passes.
        w=np.zeros_like(rhs);step=1/np.linalg.eigvalsh(lhs)[-1]
        for _ in range(512):
            w-=step*(x.T@(x@w-y)+reg*w)
        return w
    return np.linalg.solve(lhs,rhs)
def freeze(T,get,masks):
    x=get(T);A={};gap=0.;same=True
    for k,y in targets(T).items():
        blocks=list(groups(T,y))
        xc=np.vstack([center(x[q])for h,q in blocks])
        yc=np.vstack([center(y[q])for h,q in blocks])
        A[k]={'zero':np.zeros((x.shape[1],y.shape[1]),'<f4')}
        for name,m in masks.items():
            w=fit(xc[:,m],yc);b=fit(xc[:,m],yc,True)
            gap=max(gap,np.max(abs(w-b)));same &= np.array_equal(w.astype('<f4'),b.astype('<f4'))
            img=np.zeros_like(A[k]['zero']);img[m]=w
            A[k][name]=img
    return A,gap,same

def evaluate(P,A,get):
    tape={};raw=[];err=0.
    for tag,b in P.items():
        x=get(b)
        for k,y in targets(b).items():
            weights=A[k];pred={name:x@w for name,w in weights.items()}
            for h,q in groups(b,y):
                yy=center(y[q]);total={}
                for name,z in pred.items():
                    xx=center(z[q]);r=yy-xx
                    risk=(r*r).sum()/(len(q)-1)
                    pair=sum(((z[i]-z[j])-(y[i]-y[j]))@((z[i]-z[j])-(y[i]-y[j]))
                             for i,j in itertools.combinations(q,2))/(len(q)*(len(q)-1))
                    err=max(err,abs(pair-risk))
                    total[name]=risk
                for name,risk in total.items():
                    if name=='full':continue
                    v=risk-total['full']
                    key=k,name
                    tape.setdefault(key,{}).setdefault(h,{})[tag]=np.array([risk,total['full'],v])
                    raw.append(dict(target=k,against=name,panel=tag,utc_hour=h,n=len(q),reference=risk,full=total['full'],gain=v))
    assert err<1.e-12
    return tape,raw,err
def selector(h,tags):
    return min(tags,key=lambda tag:hashlib.sha256(('WSP15/'+str(h)+'/'+tag).encode()).digest())
def bydate(data,subsample=False):
    per={}
    for h,r in data.items():
        a=r[selector(h,r)] if subsample else np.mean(list(r.values()),0)
        per.setdefault(h//24,[]).append(a)
    return {d:np.mean(v,0)for d,v in per.items()}
def exact(mat):
    norm=np.linalg.norm(mat,axis=0)
    q=mat/np.where(norm>0,norm,1)
    n=len(q);sign=np.arange(1<<n,dtype='i8')[:,None]
    flips=1.-2.*((sign>>np.arange(n))&1)
    this=abs(q.sum(0));allstats=abs(flips@q)
    assert np.max(abs(this-allstats[0]))<1.e-12
    return (allstats>=this-1.e-12).mean(0),(allstats.max(1)[:,None]>=this-1.e-12).mean(0)
def summarize(tape):
    days=sorted(set(h//24 for l in tape.values() for h in l))
    assert len(days)==16 and len(tape)==63
    rows=[];daily=[];vals=[];perpanel=[]
    for (k,name),data in tape.items():
        a=bydate(data);r=bydate(data,True)
        current=np.array([a[d][2] if d in a else 0. for d in days]);vals.append(current)
        for d,v in a.items():daily.append(dict(target=k,against=name,day=d,reference=v[0],full=v[1],gain=v[2],one_clock_gain=r[d][2]))
        m=np.mean(list(a.values()),0)
        counts=np.array([v[2] for v in a.values()])
        rows.append(dict(target=k,against=name,days=len(a),utc_hours=len(data),clock_hours=sum(map(len,data.values())),
                        reference=m[0],full=m[1],gain=m[2],positive_days=np.sum(counts>0),
                        leave_one_min=(counts.sum()-counts.max())/(len(counts)-1),
                        leave_one_max=(counts.sum()-counts.min())/(len(counts)-1),
                        one_clock_gain=np.mean(list(r.values()),0)[2]))
        for tag in 'AYWXZ':
            s=bydate({h:{tag:v[tag]} for h,v in data.items() if tag in v})
            z=np.mean(list(s.values()),0)
            perpanel.append(dict(target=k,against=name,panel=tag,days=len(s),reference=z[0],full=z[1],gain=z[2]))
    arr=np.array(vals).T
    for label,M in [('day',arr),('twodays',arr.reshape(-1,2,len(tape)).sum(1))]:
        p,adj=exact(M)
        for i,r in enumerate(rows):
            r[label+'_p']=p[i];r[label+'_maxT']=adj[i]
    csvout('timing.csv',rows);csvout('daily.csv',daily);csvout('by_panel.csv',perpanel)
    print('vs zero and strongest contrasts by date')
    for r in rows:
        if r['against']=='zero' or r['day_p']<=.05:
            print(r['target'],r['against'],*(round(float(r[k]),6)for k in ('gain','positive_days','one_clock_gain','day_p','day_maxT','twodays_maxT')))
    return rows

def main():
    T,P=panels()
    get,masks,meta=design(T)
    LOCAL.mkdir(parents=True,exist_ok=True)
    A,gap,same=freeze(T,get,masks)
    np.savez_compressed(LOCAL/'timing_weights.npz',**{k+'__'+name:w for k,d in A.items()for name,w in d.items()})
    tape,raw,err=evaluate(P,A,get)
    rows=summarize(tape)
    csvout('inventory.csv',inventory(T,P))
    dump('timing_checks.json',dict(pins=PINS,metadata=meta,gd512_max_gap=gap,gd512_equal_f32=same,
                                     max_pair_formula_gap=err,raw_records=len(raw),family=len(rows),
                                     sign_flips=2**16,paired_date_flips=2**8))
    print('gd512 max error',gap,'same f32',same)
if __name__=='__main__':main()
