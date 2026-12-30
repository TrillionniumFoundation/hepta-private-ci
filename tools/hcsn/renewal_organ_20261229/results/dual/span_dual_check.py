"""Exhaustive finite checks and executable examples for two independent 4-bit slots."""
from pathlib import Path
import json,sys,random,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_dual import *

def digest(b):return hashlib.sha256(b).hexdigest()
def challenge(cell,seed):
    compact=Store(cell.maps,True)
    rng=random.Random(seed)
    state=ZERO
    changed=refused=edits=0
    sample=[]
    seq=[(0,0,11,False),(9,1,15,False),(7,None,0,False),(1,None,0,False),(0,0,6,False),
         (1,1,0,True),(0,0,0,False),(39,None,0,False),(1,None,0,False)]
    for k in range(2000):
        seq.append((rng.choice((0,0,1,1,2,5,9,16,17,31,48,49,2**48)),
            rng.choice((0,1,None)),rng.randrange(17),rng.randrange(4)==0))
    for i,(delay,z,v,no) in enumerate(seq):
        state=advance(state,delay)
        if z is not None and not no:
            old=state
            state=edit(state,z,v)
            if (z==0 and old[2])or(z==1 and old[0]):changed+=1
            edits+=1
        elif z is not None:refused+=1
        pred=cell.operate(delay,z,v,no)
        assert pred==state==compact.operate(delay,z,v,no)
        if i<9:sample.append([int(x)for x in pred])
    return dict(steps=len(seq),committed=edits,with_another_live=changed,denied=refused,sample=sample)
def writes(mats):
    # Reach each canonical immediate state from .5 by at most two named edits.
    # The older item is written first, with its true age advanced before the latest edit.
    a=np.array(CODE)
    s,i,l,j=a.T
    first=np.array([encode((v,t,w,q))for v,t,w,q in [
        (s1,0,0,0)if i1>0 else (0,0,l1,0)if l1 else (1,0,0,0)for s1,i1,l1,j1 in CODE]])
    upper=(i>0).astype('i8')
    # Check the abstract transition independent of the numeric code.
    for k in range(SIZE):
        prior=advance(CODE[first[k]],int(i[k]+j[k]))
        assert edit(prior,int(upper[k]),int(a[k,2*upper[k]]))==CODE[k]
    reset,idle,pulse=(tuple(x[q]for x in mats)for q in range(3))
    val=(np.full(SIZE,.5,dtype='f4'),)*2
    for ix in (first,np.arange(SIZE)):
        for _ in range(RESET_TICKS):val=one(val,reset)
        val=one(one(val,pulse),tuple(x[ix+2]for x in mats))
        if ix is first:
            for t in range(HL):
                v=one(val,idle)
                val=tuple(np.where(t<i+j,b,c)for b,c in zip(v,val))
    return val,idle
def collisions(mats):
    (b,r),idle=writes(mats)
    first=None
    code=np.array(CODE)
    for n in range(HL+1):
        target=rank(aged(code,n));y=h(b)
        d=np.flatnonzero((y[:-1]==y[1:])&(target[:-1]!=target[1:]))
        if d.size and first is None:
            at=int(d[0]);two=[at,at+1]
            first=dict(age=n,immediate=code[two].tolist(),semantic=aged(code[two],n).tolist(),
                     response=float(y[at]),ready=[float(x)for x in r[two]])
        b,r=one((b,r),idle)
    return first

def test_transfer(local_maps,physical_maps):
    shared=True
    x=initial(local_maps);y=initial(physical_maps)
    b0=x[1][0];b1=y[1][0]
    a0=x[2];a1=y[2]
    faults=0;lowest=np.inf
    for age in range(HL+1):
        lo=np.minimum(h(b0[:,0]),h(b1[:,0]));hi=np.maximum(h(b0[:,1]),h(b1[:,1]))
        if age>HS:
            lo=np.minimum.reduceat(lo,GROUP_START);hi=np.maximum.reduceat(hi,GROUP_START)
        m=lo[1:]-hi[:-1]
        lowest=min(lowest,float(m.min()))
        faults+=int((m<=0).sum())
        b0,_=one((b0,np.array([0,BOX],dtype='f4')),a0)
        b1,_=one((b1,np.array([0,BOX],dtype='f4')),a1)
    return dict(shared_bad=faults,min_gap=lowest)
def quant(cell):
    rec={}
    for p in (15,18,19,20,21,22,23,24):
        count=0
        for lo,hi in cell.bands:
            count+=int((np.rint(lo[1:]*2**p)<=np.rint(hi[:-1]*2**p)).sum())
        rec[p]=count
    return rec
def all_torch(model,width,mat,cell):
    # Pinned full vector coefficients. Use actual upstream sequential scan.
    import torch
    d,t=torch_maps(model,width,physical=True)
    controls=[0]*RESET_TICKS+[2]
    # Two opposite endpoints certify every continuous state in the box.
    start=torch.tensor([0.,float(BOX)]).expand(SIZE,2)
    nd=torch.cat((d[torch.tensor(controls)].expand(SIZE,-1),d[2:,None],d[1].expand(SIZE,49)),dim=1)
    nt=torch.cat((t[torch.tensor(controls)].expand(SIZE,-1),t[2:,None],t[1].expand(SIZE,49)),dim=1)
    params=model.affine_coefficients(nd[:,:,None],nt[:,:,None],.05,1.)
    # No uncontrolled variation in coefficient tables from a different batch shape.
    for j,k in enumerate(('db','g','rb','da','ra')):
        a=params[k][:,:,0]
        assert torch.equal(a[:,RESET_TICKS+1],torch.from_numpy(mat[j][2:]))
        assert (a[:,:RESET_TICKS]==float(mat[j][0])).all() and (a[:,RESET_TICKS]==float(mat[j][2])).all()
        assert (a[:,RESET_TICKS+2:]==float(mat[j][1])).all()
    maps={k:params[k].expand(-1,-1,2)for k in ('db','g','rb','da','ra')}
    b,r=model.renewal_scan(maps,(start,start),'sequential')
    value=(6*(b[:,RESET_TICKS+1:]-.375)).numpy()
    for age,(lo,hi)in enumerate(cell.bands):
        obs=value[:,age,:]
        ids=np.arange(SIZE)if age<=HS else GROUP
        assert (obs[:,0]>=lo[ids]).all() and (obs[:,1]<=hi[ids]).all()
    assert (value[:,49,1]<cell.bands[-1][0][0]).all()
    return int(value.size)
def summary(cell):
    return {k:v for k,v in cell.report.items()if k!='ends'}
def run(root=None):
    assert __debug__
    backend=load(root)if root else None
    record=dict(compiled=SIZE,states=NUMS,actions=logical(),wordmax=int(ADDR[-1]),widths={})
    if backend:
        import torch
        torch.set_num_threads(1)
        record['torch']=str(torch.__version__)
        record['upstream']=PINS
    for width in (1024,2048,2560):
        def compute(addr=ADDR,step=DT):
            return torch_maps(backend,width,addr,step)if backend else maps(width,addr,step)
        data=compute()
        cell=Store(data)
        no_gap=compute(np.arange(SIZE),np.float32(17e-6))
        row=summary(cell)
        row.update(interaction=challenge(cell,41000+width),unguarded=collisions(no_gap),
                   quant_bad=quant(cell),table_sha=digest(b''.join(z.tobytes()for z in data)))
        if backend:
            row.update(upstream_values=all_torch(backend,width,data,cell),
                       transfer=test_transfer(maps(width),data))
        record['widths'][width]=row
    return record
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None),sort_keys=True,separators=(',',':')))
