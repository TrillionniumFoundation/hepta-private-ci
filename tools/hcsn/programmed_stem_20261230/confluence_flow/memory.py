"""Terminal-state certificate. Integer dyadic coordinates avoid numerical LP tolerances."""
import sys,math,json,tempfile
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carry import check,D,J,bank,h,sources,read,sigmoid,inputs,K,L,W,scan
DTYPE='<f4'
def determinant(x,y):
    return int(x[0])*int(y[1])-int(y[0])*int(x[1])
def find(v):
    # For each history ending in 1 subtract the channel for symbol 0 from the channel for 1.
    # A positive dependence certifies that there is no separating linear readout.
    best=Fraction(0);result=None
    for a,b,c in combinations(range(len(v)),3):
        coeff=[determinant(v[i],v[j]) for i,j in [(b,c),(c,a),(a,b)]]
        if max(coeff)<0:coeff=[-c for c in coeff]
        if min(coeff)<=0:continue
        value=Fraction(min(coeff),sum(coeff))
        if value>best:
            g=math.gcd(*coeff)
            result=([a,b,c],[t//g for t in coeff])
            best=value
    return result
def branch(b,a,d,dt):
    b,a=bank.step(d,dt,b,a)
    return bank.step(np.zeros_like(d),dt,b,a)
def build(table):
    src=np.eye(8,W,dtype=DTYPE)
    norm=src/np.sqrt(np.mean(src*src,axis=1,keepdims=True)+1e-6)
    drive=(norm@table['blocks.0.drive.weight'].T)[:,::128]
    dt=.05+.95*sigmoid(table['blocks.0.time.bias'][:1])
    hi=drive[0,0]
    assert np.array_equal(drive,hi*np.eye(8))
    b=a=np.full(1,.5,DTYPE)
    failures=[];sizes=[]
    for k in range(1,9):
        stimulus=np.tile(np.array([0,hi],DTYPE),len(b))
        b,a=branch(b.repeat(2),a.repeat(2),stimulus,dt)
        xy=np.stack([b,a],1).astype('f8')
        assert np.all((xy*2**30)%1==0)
        z=(xy*2**30).astype('i8')
        v=z[1::2]-z[::-1][1::2]
        failures.append(int((v[:,0]<=0).sum()))
        sizes.append(len(v))
    inds,weights=find(v)
    ids=[2*j+1 for j in inds]
    mirror=[255-j for j in ids]
    assert np.all(np.array(weights,dtype=object)@v[inds].astype(object)==0)
    return dict(length=8,mantissa_denominator=2**30,stimulus=float(hi),dt=float(dt[0]),
        pairs=sizes,boundary_failures=failures,one=[format(j,'08b') for j in ids],
        zero=[format(j,'08b') for j in mirror],weights=weights,delta=v[inds].tolist()),xy,dt,drive
def tail_check(table,certificate,xy):
    groups=certificate['one']+certificate['zero']
    ids=np.array([[int(g[k])*128+11 for g in groups] for k in range(8)])
    z=np.vstack([inputs(i) for i in ids])
    def linear(y,key):return y@table[key+'.weight'].T+table[key+'.bias']
    u=linear(z,'input_projection')
    witness=[];expected=np.array([[xy[255-int(p,2)],xy[int(p,2)]]+[xy[0]]*6 for p in groups])
    projection=[]
    for i in range(L):
        k=f'blocks.{i}.'
        y=u/np.sqrt(np.mean(u*u,axis=1,keepdims=True)+1e-6)
        drive=linear(y,k+'drive')
        delta=.05+.95*sigmoid(linear(y,k+'time'))
        mix=sigmoid(linear(y,k+'gate'))
        b=a=np.full((6,W),.5,DTYPE)
        for j in range(16):
            s=slice(j*6,(j+1)*6)
            b,a=bank.step(drive[s],delta[s],b,a)
            mix[s]*=6*(b-.375)
        u+=linear(mix,k+'out')*np.float32(1/np.sqrt(L))
        assert np.array_equal(z,u[:,:32])
        final=np.stack([b,a],-1)
        assert np.array_equal(final,expected.repeat(128,axis=1))
        witness.append(final)
        scaled=(final.astype('f8')*2**30).astype('i8')
        weights=np.asarray(certificate['weights'],dtype=object)
        assert not np.any(weights@(scaled[:3]-scaled[3:]).reshape(3,-1).astype(object))
        projection.append(float(np.max(abs(u[-6:,:32]-u[-1,:32]))))
    # The measured statement concerns terminal (b,a) only, not the entire residual stream.
    return dict(layers=L,channels=L*W*2,sha256=h(np.stack(witness).tobytes()),
                matching_current_query=max(projection)==0,groups=len(groups))
def retention(dt,drive):
    # For a fixed common suffix, count distinct finite states for eight possible first sources.
    results={}
    patterns={'zero':[0]*128,'cycle':list(range(8))*16,'mixed':np.random.default_rng(214).integers(0,8,128).tolist()}
    for name,suffix in patterns.items():
        b=a=np.full((8,8),.5,DTYPE)
        b,a=branch(b,a,drive,dt)
        trace=[]
        for k in range(129):
            trace.append(len({x.tobytes() for x in np.stack([b,a],-1)}))
            if k<128:b,a=branch(b,a,drive[suffix[k]][None,:],dt)
        assert all(x>=y for x,y in zip(trace,trace[1:]))
        collisions=[k for k in range(129) if trace[k]<8]
        collapse=[k for k in range(129) if trace[k]==1]
        results[name]=dict(collision=min(collisions,default=None),collapse=min(collapse,default=None),
            transitions=[[k,v] for k,v in enumerate(trace) if k==0 or v!=trace[k-1]],at_end=trace[-1])
    return results
def observer(dt,drive):
    # Enumerate all 8^5 source histories and decode from the two-state traces, with no output labels.
    n=8**5
    sources=(np.arange(n)[None,:]>>(3*np.arange(4,-1,-1)[:,None]))&7
    stim=np.stack([drive[sources],np.zeros((5,n,8),DTYPE)],1)
    streams=np.broadcast_to(stim[:,:,None],(5,2,4,n,8))
    view,errors,_=scan(streams,np.broadcast_to(dt,streams.shape))
    out={}
    for arm,name in enumerate(('reset','carry','boundary','observer')):
        u=view[:,1,arm]
        top=np.argmax(u,axis=-1)
        valid=(top==sources)&((u==u.max(-1,keepdims=True)).sum(-1)==1)
        out[name]=dict(correct=valid.sum(1).tolist(),total=n,minimum_gap=float(np.diff(np.sort(u,axis=-1)[:,:,-2:],axis=-1).min()),
                       worst=float(errors[:,arm].max()))
    assert out['observer']['correct']==[n]*5
    return out
def main(work):
    check()
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(work/'base',Path(td))
        table=read(store,work/'confluence/child',json.loads((J/'CHILD.json').read_bytes()))
        cert,xy,dt,drive=build(table)
        cert['physical']=tail_check(table,cert,xy)
        return dict(certificate=cert,retention=retention(dt,drive),observer=observer(dt,drive))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
