"""Freeze menus on training data, dispatch outer rows, then measure controls and bounds."""
from policy import *
from collections import defaultdict
import io

def csvbytes(rows):
    b=io.StringIO()
    writer=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
    return b.getvalue().encode()

def jsonbytes(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()

def measures(p,pred,units,actual):
    hit=(pred==actual).astype(int)
    false=((pred!=0)&(actual==0)).astype(int)
    payoff=(hit-false)*U-p*units
    return np.column_stack((hit,false,units,payoff))

def summary(values,picks):
    a,b,c,e=map(int,values.sum(0))
    return dict(n=len(values),hit=a,false_fire=b,net=a-b,units=c,paid_numerator=e,
                **dict(zip(ARMS,np.bincount(picks,minlength=K).tolist())))

def relative(a,b,draw,den,owner):
    def band(v):
        mass=np.bincount(owner,weights=v)
        return np.round(np.quantile(100*mass[draw].sum(1)/den,[.025,.975]),5).tolist()
    delta=a-b
    return dict(hit_delta=int(delta[:,0].sum()),net_delta=int(delta[:,0].sum()-delta[:,1].sum()),
                paid_delta_numerator=int(delta[:,3].sum()),hit_pp=band(delta[:,0]),
                paid_pp=band(delta[:,3]/U))

def run(tau):
    files=('design.md','train.py','policy.py','study.py')
    pins={p:sha(HERE/p)for p in files}
    records=[];bounds=[];cal=[]
    results=defaultdict(lambda:np.zeros((N,4),dtype=np.int64))
    selections=defaultdict(lambda:np.full(N,-1,int))
    for f,trial,te,h,t,n,v,details in folds(tau):
        menu=Menu(t,n,v)
        cal.append(menu.diagnostic(f,details))
        output,group,pred=simulate(trial,h,menu)
        actual=d.y[te]
        for p,part in output.items():
            bound,local=oracle(p,group,pred,actual)
            bounds.append(dict(fold=f,price=p,route_upper=bound,local_constant_upper=local))
            for name,(choice,charge,pick)in part.items():
                key=(p,name)
                assert np.all(selections[key][te]==-1)
                values=measures(p,choice,charge,actual)
                selections[key][te]=pick;results[key][te]=values
                r=summary(values,pick)
                if name in ('route','no_history','independent'):
                    assert r['paid_numerator']<=bound
                if name=='local_fixed':
                    assert r['paid_numerator']<=local
                if name.startswith('raw_'):
                    ref=old[f,name[4:]]
                    assert all(r[k]==int(ref[k])for k in ('hit','false_fire','net'))
                if p==2 or name in ('route','fixed','local_fixed'):
                    records.append(dict(fold=f,price=p,method=name,**r))
        print(f,'calibration',sum(n),'outer',len(te),flush=True)
    assert all((p>=0).all()for p in selections.values())
    total=[];comparison={}
    _,owner=np.unique(d.owner,return_inverse=True)
    counts=np.bincount(owner)
    draw=np.random.default_rng(20261214).integers(len(counts),size=(10000,len(counts)))
    den=counts[draw].sum(1)
    for (p,name),values in sorted(results.items()):
        for k,r in (('all',np.arange(N)),('airline',np.flatnonzero(w.DOMAIN==0)),
                    ('retail',np.flatnonzero(w.DOMAIN==1))):
            if k=='all'or p==2:
                total.append(dict(price=p,method=name,domain=k,**summary(values[r],selections[p,name][r])))
        if p==2:
            comparison[name]=relative(results[p,'route'],values,draw,den,owner)
    assert pins=={p:sha(HERE/p)for p in files}
    return {'totals.csv':csvbytes(total),'folds.csv':csvbytes(records),'bounds.csv':csvbytes(bounds),
            'training.json':jsonbytes(dict(pins=pins,arms=ARMS,calibration=cal)),
            'paired.json':jsonbytes(dict(reference='route minus comparator at price 2',denominator=U,comparisons=comparison))}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for name,raw in run(Path(sys.argv[1])).items():
        path=HERE/name
        if sys.argv[2:]==['--write']:path.write_bytes(raw)
        assert path.read_bytes()==raw
        print(name,sha(path))
