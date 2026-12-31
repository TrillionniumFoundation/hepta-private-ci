"""Fresh paired assessment. Fixed directional e-values over within-scenario paired differences."""
import numpy as np,math,json,time,hashlib
from r2_assign import m,open_fields,save,sha,draw,initial,trace,need,families,ROW
N=131072
CHUNK=4096
SEED=36122619013
TESTS=24
LIMIT=20*TESTS
BETS=np.array([.0125,.025,.05,.1,.2,.4,.8])
def evidence(values,counts,target):
    # H0 mean <= target. Every factor is nonnegative on [-1,1] for the targets used.
    logs=np.log1p(BETS[:,None]*(values-target))@counts
    return float(np.logaddexp.reduce(logs)-math.log(len(BETS)))
def compare(left,right,target):
    v=(left-right).astype('i1')
    counts=np.bincount(v+2,minlength=5)
    x=np.arange(-2,3)/2.
    log=evidence(x,counts,target)
    lo,hi=-1.,.2
    for _ in range(50):
        mid=(lo+hi)*.5
        if evidence(x,counts,mid)>=math.log(LIMIT):lo=mid
        else:hi=mid
    return dict(delta=float(v.mean()*.5),counts=counts.tolist(),target=target,
        log_e=log,passed=log>=math.log(LIMIT),lower=lo)
def run(d,src):
    f=open_fields(src)
    bank,decays=initial()
    data={};g=hashlib.sha256()
    rng=np.random.default_rng(SEED)
    start=time.process_time()
    for law in families:
        choices={};gap=1.
        for _ in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            g.update(x.tobytes());g.update(y.tobytes())
            h,e=trace(x,bank,decays)
            for k,u in (('hcsn',h),('ewma',e)):
                # Both members are actually run through the readout. The mirror trajectory is
                # the exchange of the two lanes of each cell. The EWMA is sign-antisymmetric.
                a=m.features(np.concatenate([u,-u]))
                z=np.concatenate([y,-y])
                for tag in ('prior',*ROW):
                    w=f['prior_'+k if tag=='prior'else tag]
                    margin=m.score(w,a)
                    need(np.array_equal(margin[:CHUNK],-margin[CHUNK:]),'score symmetry')
                    gap=min(gap,float(abs(margin).min()))
                    exact=((margin>0)==(z>0)).astype('i1').reshape(2,CHUNK)
                    choices.setdefault(k+'_'+tag,[]).append(exact.sum(axis=0,dtype='i1'))
        a={k:np.concatenate(v)for k,v in choices.items()}
        target=.05 if law.kind=='static'else -.02
        tests={k:compare(a[k+'_coupled'],a[k+'_prior'],target)for k in ('hcsn','ewma')}
        tests['h_minus_e']=compare(a['hcsn_coupled'],a['ewma_coupled'],0.)
        tests['e_minus_h']=compare(a['ewma_coupled'],a['hcsn_coupled'],0.)
        data[law.name]=dict(tests=tests,pairs=N,correct={k:int(v.sum())for k,v in a.items()},
             choices={k:sha(v.tobytes())for k,v in a.items()},min_abs=gap)
        print('scored',law.name,flush=True)
    save(d,'assessment.json',dict(results=data,n=N,seed=SEED,chunk=CHUNK,design=g.hexdigest(),
         program=sha(__import__('pathlib').Path(__file__).read_bytes()),threshold=LIMIT,
         qualify={k:all(row['tests'][k]['passed']for row in data.values())for k in ('hcsn','ewma')}))
    print('cpu',time.process_time()-start,flush=True)
