"""Blind multi-address hand-written HCSN span cells and certified decoders."""
import os,sys,json,math,hashlib,itertools
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
from functools import lru_cache
F=np.float32
LIMS=(16,48)
Q24=math.floor(math.exp(-.75*.21)*2**24)
WIDTHS=(1024,2048,2560)
BOX=np.array([[.187,.44],[.55,1.001]],dtype='f4')
def digest(a):
    return hashlib.sha256(np.asarray(a).tobytes()).hexdigest()
def logit(t):
    return 128. if t==1 else (-128. if t==.05 else math.log((t-.05)/(1-t)))
def observed(b):
    return F(6)*(b-F(.375))
def local(d,t):
    dt=F(.05)+F(.95)/(F(1)+np.exp(np.minimum(-t,F(88))))
    y=np.maximum(F(.825)-d,F(0))
    hit=np.where(d>0,F(1),(F(.625)+F(.5)*y)*np.exp(-F(2)*y)).astype('f4')
    lam=F(.5)+hit
    eq=F(.5)/lam
    steady=np.where(d>0,F(9)+F(4)*eq*hit,F(3)+F(4)*eq*hit)/F(16)
    db,da=np.exp(-F(.75)*dt),np.exp(-lam*dt)
    gap=(lam-F(.75))*dt
    tail=np.where(gap>=0,db,da)*(-np.expm1(-abs(gap))/abs(gap))
    g=F(.1875)*hit*dt*tail
    rb=-np.expm1(-F(.75)*dt)*steady-g*eq
    ra=-np.expm1(-lam*dt)*eq
    return np.column_stack([db,g,rb,da,ra]).astype('f4')
def controls(width,M,tau,grid=None):
    """Indices 0 high, 1 clear, 2 age, 3 leaky control, 4.. release."""
    pre=np.array([128,128,logit(tau),-128]+[logit(1-tau*(M-1-i)/M)for i in range(M)],dtype='f4')
    if grid is not None:pre[4:]=grid
    z=np.zeros((len(pre),32),dtype='f4')
    z[:,14:24]=1;z[:,24]=-1;z[0,24]=1
    z[:,25]=pre/128;z[:,26]=np.sqrt(1-z[:,25]**2)
    assert abs((z*z).sum(-1)-12).max()<.00001
    x=z*F(math.sqrt(width)/8)
    x=x/np.sqrt((x*x).sum(-1,keepdims=True)/width+F(1e-6))
    f=float(x[0,24])
    d=np.zeros(32,dtype='f4');t=d.copy()
    d[24]=32/f;t[25]=128/f
    return z,d,t,x[:,24]*d[24],x[:,25]*t[25]
def maps(width,M=16,tau=.21):
    z,d,t,D,T=controls(width,M,tau)
    assert abs(abs(D)-32).max()<.0001
    return local(D,T)
def repeat(m,n,s):
    b,r=s
    d,g,c,a,f=m
    for _ in range(n):b,r=d*b+g*r+c,a*r+f
    return np.array([b,r],dtype='f4')
def releases(p,k=6):
    high=repeat(p[0],k,BOX)
    return np.array([repeat(m,1,high)for m in p[4:]],dtype='f4').transpose(1,0,2).copy()
def intervals(p,k=6):
    y=releases(p,k)
    tr=[]
    for _ in range(50):
        tr.append(y)
        y=repeat(p[2],1,y)
    return np.array(tr,dtype='f4')
def in_box(y):
    a=y.reshape(2,-1)
    return (a.min(axis=1)>=BOX[:,0]).all() and (a.max(axis=1)<=BOX[:,1]).all()
def ngap(a):
    return (a[:-1,0]-a[1:,1])
def bad_count(a):
    return int((ngap(a)<=0).sum())
def expander(p,ns=11):
    return repeat(p[1],ns,BOX),repeat(p[1],ns,np.array([.5,.5],dtype='f4'))
@lru_cache(maxsize=2)
def gridfit(tau=.165,n=16384,safety=1):
    grid=np.array([logit(1-tau*j/n)for j in range(n)],dtype='f4')
    lo=np.full((49,n),np.inf,dtype='f4')
    hi=np.full((49,n),-np.inf,dtype='f4')
    for w in WIDTHS:
        _,_,_,D,T=controls(w,n,tau,grid)
        p=local(D,T)
        d,g,c,a,f=p[4:].T[:,:,None]
        b,r=repeat(p[0],10,BOX)
        b,r=d*b+g*r+c,a*r+f
        for j in range(49):
            lo[j]=np.minimum(lo[j],observed(b[:,0]))
            hi[j]=np.maximum(hi[j],observed(b[:,1]))
            b,r=repeat(p[2],1,(b,r))
    assert np.all(np.diff(lo,axis=1)>=0)
    chosen=[0]
    for v in range(255):
        j=chosen[-1]
        tgt=hi[:,j].copy()
        for _ in range(safety-1):tgt=np.nextafter(tgt,F(np.inf))
        nxt=max(np.searchsorted(row,pivot,side='right')for row,pivot in zip(lo,tgt))
        if nxt>=n:break
        chosen.append(int(nxt))
    return chosen,grid[chosen[::-1]],float(np.min(lo[:-1,0]-hi[1:,chosen[-1]]))
def proof_by_packing(p,M,H):
    # Sufficient rejection for shorter blind writes within the rectangular model.
    # Bound assumes d>=.472 for writes, a common fixed age d in (d0,d1).
    age=float(p[2,0])
    d0=math.floor(age*1000)/1000
    d1=d0+.001
    w=float(BOX[0,1])-float(BOX[0,0])
    def minimum(k):
        eps=2*3*1.001*2**-24*max(k,1/(1-d1))
        return M*sum(max(0.,w*.472**k*d0**j-eps)for j in range(H+1))
    k=next(j for j in range(1,32)if minimum(j)<=w)
    return dict(width=w,age_down=d0,age_up=d1,lower=k,span_one_short=minimum(k-1),span_at_lower=minimum(k))
def certify(p,highs):
    M=len(p)-4
    assert p.shape==(M+4,5) and p.dtype==F
    assert (p>=0).all() and (p[:,0]>=.472).all()
    d,g,c,a,f=p.T
    high=F(1.001)
    assert ((d*high+g*high+c)<=high).all() and ((a*high+f)<=high).all()
    y=intervals(p,highs)
    assert in_box(y.transpose(1,0,2,3)) and in_box(repeat(p[2],1,BOX))
    clear,boot=expander(p)
    assert in_box(clear) and in_box(boot)
    stats={}
    cuts=None
    for H in LIMS:
        expire_b=max(y[H+1,0,0,1],clear[0,1],boot[0])
        cap=observed(expire_b)
        assert repeat(p[2],1,(expire_b,BOX[1,1]))[0]<=expire_b
        # The expiring state's maximum b is the first code's upper endpoint.
        assert y[H+1,0,:,1].max()<=expire_b
        u=observed(y[:H+1,0].reshape(-1,2))
        lo=u[:,0];below=np.append(u[1:,1],cap)
        gap=lo-below
        assert np.all(gap>0),(M,H,gap.min())
        mid=((lo.astype('f8')+below.astype('f8'))/2).astype('f4')
        mid=np.where(mid>below,mid,lo)
        assert np.all((lo>=mid)&(mid>below))
        assert np.array_equal(np.searchsorted(-mid,-u,side='left'),np.broadcast_to(np.arange(len(mid))[:,None],u.shape))
        assert np.searchsorted(-mid,-cap,side='left')==len(mid)
        if cuts is not None:assert np.array_equal(mid[:len(cuts)],cuts)
        cuts=mid
        minclear=next(i for i in range(1,12)if max(expander(p,i)[0][0,1],expander(p,i)[1][0])<=expire_b)
        stats[H]=dict(min_h_gap=float(gap.min()),expiry_gap=float(gap[-1]),
            min_threshold_radius=float(np.minimum(lo-mid,mid-below).min()),
            intervals=len(u),clear_and_boot_pulses=minclear,
            packing=proof_by_packing(p,M,H))
    return cuts,dict(pulse_digest=digest(p),cut_digest=digest(cuts),native_bytes=p.nbytes+cuts.nbytes,limits=stats)
def qc(M):
    assert M in (16,256)
    s=np.array([2**36-i*(2**33//M) for i in range(M)],dtype=np.uint64)
    seq=[]
    for i in range(50):
        seq.append(s)
        s=(Q24*s)>>24
    y=np.concatenate(seq)
    hi=y[:M*49];lo=y[1:M*49+1]
    assert (hi>lo).all()
    cuts=(hi+lo+1)//2
    # Decreasing search checked independently without negating unsigned zero.
    for H in LIMS:
        n=M*(H+1)
        rank=n-np.searchsorted(cuts[:n][::-1],y,side='right')
        assert np.array_equal(rank,np.minimum(n,np.arange(len(y))))
    return cuts,dict(bytes=cuts.nbytes,minimum=int((hi-lo).min()),Q24=Q24,digest=digest(cuts))
def charge(M):
    return (.21,6)if M==16 else (.10,11)
def fast_maps(width):
    seq,grid,gap=gridfit()
    assert len(seq)==256 and gap>0
    _,_,_,d,t=controls(width,256,.165,grid)
    return local(d,t)
def compile_bank(width,M,fast=False):
    if fast:
        if M!=256:raise ValueError('fast profile needs M=256')
        p=fast_maps(width)
        tau,k=.165,10
    else:
        tau,k=charge(M)
        p=maps(width,M,tau)
    cuts,stat=certify(p,k)
    q,stq=qc(M)
    return p,cuts,q,k,dict(M=M,width=width,tau=tau,highs=k,fp=stat,q=stq)
class Bank:
    """No decoder access occurs in push. Limits alternate short/long."""
    def __init__(self,lanes,width=1024,M=16,fast=False):
        if M not in (16,256) or lanes<1:raise ValueError('size')
        self.M=M
        self.p,self.cuts,self.q,self.k,self.info=compile_bank(width,M,fast)
        self.cells=np.repeat(expander(self.p)[1][:,None],lanes,axis=1)
    def push(self,gap,lane,value,denied=False):
        if gap<0 or not 0<=lane<self.cells.shape[1] or not 0<=value<=self.M+1 or denied not in (0,1):
            raise ValueError('event')
        if gap:self.cells=repeat(self.p[2],min(int(gap),49),self.cells)
        if denied or value==self.M+1:return
        pair=self.cells[:,lane]
        if value:
            pair=repeat(self.p[0],self.k,pair)
            pair=repeat(self.p[3+value],1,pair)
        else:pair=repeat(self.p[1],11,pair)
        self.cells[:,lane]=pair
    def read(self):
        s=np.searchsorted(-self.cuts,-observed(self.cells[0]),side='left')
        n=np.resize(np.array(LIMS),len(s))
        return np.where(s<(n+1)*self.M,1+s%self.M,0)
def rejection(p,k):
    # Puncturing one high pulse gives these intersecting envelopes.
    y=intervals(p,k-1)
    bad=bad_count(observed(y[:49,0].reshape(-1,2)))
    assert bad>0
    return dict(k=k-1,overlaps=bad)
def orders():
    # Adjacent pair comparisons under deterministic monotone overwrite of either coordinate.
    states=list(itertools.product(range(2),repeat=2))
    feasible=0
    for a in itertools.permutations(states):
        if all(all(a.index(y)<=a.index(z)for y,z in zip(r,r[1:])) for r in [
            [((v,j)if l==0 else (i,v))for i,j in a]for l,v in states]):
            feasible+=1
    assert feasible==0
    return dict(orders=24,feasible=0)
def run():
    banks=[]
    for M in (16,256):
        for width in WIDTHS:
            p,_,_,k,info=compile_bank(width,M)
            info['undershoot']=rejection(p,k)
            banks.append(info)
    for width in WIDTHS:
        p,_,_,k,info=compile_bank(width,256,True)
        info['undershoot']=rejection(p,k)
        info['linear_failed']=bad_count(observed(intervals(maps(width,256,.165),10)[:49,0].reshape(-1,2)))
        info['grid_digest']=digest(np.array(gridfit()[0],dtype='i4'))
        assert info['linear_failed']>0
        banks.append(info)
    front=[]
    for bits in range(2,11):
        M=1<<bits
        for tau in (.21,.1,.065):
            p=[maps(w,M,tau)for w in WIDTHS]
            result=dict(bits=bits,tau=tau,packing=proof_by_packing(p[0],M,48)['lower'])
            for k in range(3,17):
                yy=[observed(intervals(x,k)[:,0].reshape(-1,2)) for x in p]
                if all((ngap(a)[:49*M]>0).all()for a in yy) and all(in_box(releases(x,k))for x in p):
                    details=[certify(x,k)[1]['limits'][48] for x in p]
                    result.update(pulses=k+1,gap=min(d['min_h_gap']for d in details))
                    break
            front.append(result)
    # Full immediate logical state count, independent of encoding.
    totals={M:{m:(((M*17+1)*(M*49+1))**(m//2)-1).bit_length()for m in (2,8,64)}for M in (16,256)}
    return dict(monotone=orders(),banks=banks,frontier=front,state_bits=totals)
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=1))
