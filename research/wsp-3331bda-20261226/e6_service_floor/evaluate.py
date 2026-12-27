"""Score fixed policy mixtures after authenticating all causal trees."""
from plan import *
import value as val
from schedule_scoring import shortfall
from math import fsum
SEAL='4e8e273fb401e1d006ac3179def48be7e87a829fc3080fcb85a27ff622ca7b39'
POLICY=ARMS+tuple(k for e in GRID for k in pair(e))
val.ARMS=POLICY
SEED_BOOT=1081341221
B=1999

def read_plans():
    assert digest(DIR/'seal.json')==SEAL
    s=json.loads((DIR/'seal.json').read_bytes())
    assert s['design']==LOCK and s['code']==digest(DIR/'plan.py')
    for f,h in s['source'].items():assert digest(HERE/f)==h
    panels={}
    for name,batch in sample(SEED,1024).items():
        z=s['panels'][name]
        assert z['public']==tag(batch)
        f=DIR/('policies_'+name+'.json')
        assert digest(f)==z['plans']
        trees=[]
        for p,row in zip(batch,json.loads(f.read_bytes()),strict=True):
            out={k:tuple((tuple(map(tuple,path)),a,c) for path,a,c in v) for k,v in row.items()}
            assert set(out)==set(POLICY)
            for tr in set(out.values()):replay(p,tr)
            for e in GRID:assert all(a in (4,5) for h,a,c in out[pair(e)[1]])
            trees.append(out)
        panels[name]=batch,trees
    return panels

def combine(tree,r,common):
    e=RATES[str(r)]['eta']
    a=pair(e if common else RATES['0']['eta'])[0]
    b=pair(e if common else RATES['1']['eta'])[1]
    (x,l),(y,t)=tree[a],tree[b]
    d=r.denominator
    v=r.numerator
    u=d-v
    assert y[3]==1
    pmf=Counter()
    for k,n in l.items():pmf[k]+=u*n
    for k,n in t.items():pmf[k]+=v*n
    assert sum(pmf.values())==d*val.UNIT
    z=[(u*p+v*q)/d for p,q in zip(x,y,strict=True)]
    assert z[3]>=float(r)
    return z,pmf

def grouped(rows):
    totals=val.combined(rows)
    m=np.array([[z['mean'],-z['CVaR95'],-z['calls'],z['J']] for z in map(val.summary,rows)])
    return totals,m

def boot(g,w):
    n=len(g)//2
    V=np.array([v for v,c in g])
    losses=sorted(set().union(*(c.keys() for v,c in g)),reverse=True)
    mass=sum(g[0][1].values())
    assert all(sum(c.values())==mass for v,c in g)
    rows=np.array([[c[v]/mass for v in losses] for q,c in g])
    stats=w@((V[:n]+V[n:])/(2*n))
    # Compress only by exact loss key; preserve paired draws.
    D=(rows[:n]+rows[n:])/(2*n)
    ans=[]
    for lo in range(0,len(w),128):
        z=w[lo:lo+128]@D
        assert np.max(np.abs(z.sum(1)-1))<1.e-10
        ans.append(shortfall(np.asarray(losses),z))
    return stats[:,0]-.01*stats[:,2]-.25*np.concatenate(ans)

def analyze(panels,name,law,weights):
    x=[]
    for domain in ('plain','stress'):
        batch,plans=panels[domain]
        for p,t in zip(batch,plans,strict=True):
            x.append(val.world(p,law,t)[0])
    n=len(x)//2
    out={}
    ref={}
    samples={}
    def one(key,g,do_boot):
        s={}
        for k,y in [('plain',g[:n]),('stress',g[n:])]:
            totals,m=grouped(y)
            if key=='base':ref[k]=m
            d=m-ref[k]
            loss=d< -1.e-10
            s[k]=dict(total=totals,losses=loss.sum(0).tolist(),gains=(d>1.e-10).sum(0).tolist(),
                failure_any=int(loss[:,:3].any(1).sum()),minima=d.min(0).tolist(),
                min_completion=min(v[3] for v,c in y))
        s['joint']=val.combined(g)
        if do_boot:samples[key]=boot(g,weights)
        out[key]=s
    for k in ARMS:one(k,[row[k] for row in x],True)
    for rate in FLOORS:
        for same in (False,True):
            key=('joint_' if same else 'naive_')+str(rate)
            arm=[combine(row,rate,same) for row in x]
            one(key,arm,rate in (F(19,20),F(1)))
            assert out[key]['joint']['submit']>=float(rate)-1.e-12
    for rate in ('19/20','1'):
        key='joint_'+rate
        contrasts={}
        for target in ('base','greedy','naive_'+rate):
            z=samples[key]-samples[target]
            delta=out[key]['joint']['J']-out[target]['joint']['J']
            contrasts[target]=dict(delta=delta,percentile=np.quantile(z,[.025,.5,.975]).tolist())
        out[key]['paired']=contrasts
    assert out['joint_1']==out['naive_1']|{'paired':out['joint_1']['paired']}
    assert out['joint_0']==out['naive_0']
    print(name,[(k,round(z['joint']['J'],7),round(z['joint']['submit'],5))
          for k,z in out.items() if not k.startswith('naive')],flush=True)
    return out
def main():
    dev=sys.argv[1]=='dev'
    data=prepare(True,False) if dev else read_plans()
    n=len(data['plain'][0])
    draws=np.random.default_rng(SEED_BOOT).multinomial(n,[1/n]*n,size=31 if dev else B)
    out=dict(evidence=SEAL,code=digest(DIR/'evaluate.py'),B=len(draws),seed=SEED_BOOT,values={})
    for name,law in val.both_laws():out['values'][name]=analyze(data,name,law,draws)
    if not dev:write('results.json',out)
if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['run'])
    main()
