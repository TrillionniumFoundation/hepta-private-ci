"""Author sparse signed templates and materialize centered class weights. No solver call."""
from pathlib import Path
import sys,math,json,itertools
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_belief_gate')]
from gate import *
from inputs import read,problem

def load_raw(obs):
    return np.array([[{'+':1,'-':-1}[ch] for ch in r['observations']]for r in obs],dtype='i1')
def pack(x):
    check(x.ndim==2 and x.shape[1]==64 and np.isin(x,[-1,1]).all())
    return np.packbits(x>0,axis=1,bitorder='little').copy().view('<u8').ravel()
def lookup(tokens,memory,r):
    check(0<=r<32)
    if tokens.shape[1]<64:return np.zeros(len(tokens),dtype='i1')
    x=tokens[:,-64:]
    d=np.bitwise_count(pack(x)[:,None]^pack(memory)[None,:]).astype('i2')
    score=x.astype('i2')@memory.astype('i2').T
    check(np.array_equal(64-2*d,score))
    hi=np.min(d,axis=1)
    lo=64-np.max(d,axis=1)
    win=np.where(hi<lo,1,np.where(lo<hi,-1,0))
    return np.where(np.minimum(hi,lo)<=r,win,0).astype('i1')

def lift(H,mass,legacy,name):
    g=switch(legacy,name,H,mass)
    return np.column_stack((H[:,:24],H[:,[0,3]]*g[:,None]))
def coefficients(legacy,name):
    switch_field=legacy[name+'_switch']
    bound=float(abs(to_delta(switch_field)).sum())
    c=2**max(0,math.ceil(math.log2(bound)))
    old=np.pad(legacy[name+'_prior'],((0,0),(0,4)))
    full=old.copy()
    full[:,:26]=switch_field
    full[:,26]=[-.125,.125]
    full[:,27]=[c/2,-c/2]
    return old,full
def combine(F,W,vote):
    old=prediction(F,W[:,:26])
    c=float(W[0,27])*2
    h=np.column_stack((F,vote,(vote!=0)*old/c))
    z=prediction(h,W)
    check(np.allclose(z,np.where(vote!=0,vote*.25,old),atol=1e-13,rtol=0.))
    check(np.array_equal(z[vote==0],old[vote==0]))
    return h,z,old

def ball(k):
    return sum(math.comb(64,j) for j in range(k+1))
def near_prob(template,path,p,r):
    probs=np.where(template==path,p,1-p)
    coeff=np.array([1.])
    for u in probs:coeff=np.convolve(coeff,[u,1-u])
    return float(coeff[:r+1].sum()+coeff[-r-1:].sum())
def safety(memory,rd):
    path=np.ones(64,'i1')
    out={}
    for r in sorted(set([0,6,12,18,24,rd])):
        out[r]=dict(uniform_upper=min(1.,8*ball(r)/2**64),static65_upper=min(1.,sum(near_prob(t,path,.65,r) for t in memory)))
    return out
def run(folder):
    rows,priors,plans=read(folder)
    x=load_raw(rows)
    legacy=consume(load())
    repair=plans['hcsn']['selected_target_row_indices']
    check(repair==plans['ewma']['selected_target_row_indices'] and len(repair)==8)
    protected=sorted(set(plans['hcsn']['constraint_row_indices'])-set(repair))
    check(len(protected)==346 and plans['hcsn']['constraint_row_indices']==plans['ewma']['constraint_row_indices'])
    ids=[i for i in repair if rows[i]['mirror']==1]
    check(len(ids)==4 and len(set(rows[i]['seed'] for i in ids))==4)
    memory=np.stack([x[i]*rows[i]['label'] for i in ids]).astype('i1')
    check(len(set(map(int,pack(np.vstack([memory,-memory])))))==8)
    dist=np.bitwise_count(pack(x[protected])[:,None]^pack(memory)[None,:]).astype('i2')
    nearest=int(np.minimum(dist,64-dist).min())
    safe=min(12,nearest-1)
    check(safe>=0)
    trials={}
    for n in (1,2):
        batch=[]
        for v in memory:
            for flips in itertools.combinations(range(64),n):
                a=v.copy();a[list(flips)]*=-1;batch.extend((a,-a))
        y=np.tile([1,-1],len(batch)//2)
        v=lookup(np.array(batch),memory,safe)
        trials[n]=[int((v==y).sum()),int((v==-y).sum()),int((v==0).sum())]
    effects=[]
    for j in range(4):
        vote=lookup(x,np.delete(memory,j,axis=0),safe)
        removed=[i for i in repair if vote[i]==0]
        effects.append(dict(unmatched=removed,wrong=sum(int(vote[i]==-rows[i]['label']) for i in repair)))
    unit=dict(radius=safe,min_protected=nearest,templates=data(pack(memory)),changes=trials,
              deletion=effects,coverage=safety(memory,safe),readouts={})
    mass=evidence(legacy,x).sum(axis=2)
    for name in NAMES:
        p=problem(rows,priors[name],plans[name],name)
        H=lift(p['H'][:,:24],mass,legacy,name)
        prior,full=coefficients(legacy,name)
        check(np.array_equal(prior[:,:24],priors[name]))
        tests={}
        for r in sorted(set((safe,0,6,12,18,24))):
            vote=lookup(x,memory,r)
            mat,z,old=combine(H,full,vote)
            check(np.array_equal(old,prediction(H,legacy[name+'_switch'])))
            rms=np.r_[p['rms'][:24],np.sqrt(np.maximum(np.mean(mat[:,24:]**2,axis=0),1e-12))]
            rec=verify(rows,prior,plans[name],full,np.zeros(354),mat,rms)
            tests[r]=dict(certificate=rec,active=int((vote!=0).sum()),touched=int((vote[protected]!=0).sum()),
                          old_sha=sha(old.tobytes()),scores=sha(z.tobytes()))
        unit['readouts'][name]=dict(weights=data(full),tests=tests)
    return unit
if __name__=='__main__':
    result=run(Path(sys.argv[1]))
    print(json.dumps(result,indent=1,sort_keys=True))
