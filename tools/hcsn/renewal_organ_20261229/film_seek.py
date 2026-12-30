"""Localize a spoken name in a question with the complete official entity gallery."""
from pathlib import Path
import ctypes as ct
import json,time,tempfile,subprocess,sys,os
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from core_small import step
from film_ear import file,check,unit
SCALE=np.array([175,90,72,56,45,41,40,34,33,30,30,25,25,22,23,22,19,20,19,18],dtype='<f4')
CENTER=np.array([-280,118,-30,24,-10,4,-20,-7,-12,-3,-8,0,-11,2,-6,-5,0,-7,-1,-5],dtype='<f4')

def prepare(x):
    idx=np.where(x[:,0]>np.min(x[:,0])+.12*np.ptp(x[:,0]))[0]
    if len(idx)<4:return np.zeros((4,20),dtype='f4')
    return ((x[idx[0]:idx[-1]+1].astype('f4')-CENTER)/SCALE).clip(-3,3)
def response(rows):
    order=sorted(range(len(rows)),key=lambda i:len(rows[i]))
    out=[None]*len(order)
    for k in range(0,len(order),768):
        batch=order[k:k+768]
        n=max(len(rows[j]) for j in batch)
        block=np.zeros((n,len(batch),20),dtype='f4')
        for i,j in enumerate(batch):block[:len(rows[j]),i]=rows[j]
        b=r=np.full((len(batch),40),.5,dtype='f4')
        res=np.empty_like(block)
        for t,x in enumerate(block):
            b,r=step(b,r,np.float32(.825)+np.concatenate((x,-x),axis=-1))
            res[t]=r[:,20:]-r[:,:20]
        for i,j in enumerate(batch):out[j]=res[:len(rows[j]),i].copy()
    return out
def frames(rows,stride):
    lens=np.array([len(x) for x in rows],dtype=np.int64)
    check(len(rows) and min(lens)>0 and max(lens)<=4096 and lens.sum()<2**31,'length')
    n=(lens+stride-1)//stride
    spans=np.concatenate(([0],np.cumsum(n))).astype('<i4')
    values=np.concatenate(rows)
    check(values.shape==(lens.sum(),20) and np.isfinite(values).all(),'shape')
    if stride!=1:
        starts=np.concatenate([np.arange(0,len(x),stride,dtype='<i4') for x in rows])
        starts+=np.repeat(np.cumsum(lens)-lens,n).astype('<i4')
        values=np.add.reduceat(values,starts,axis=0)/np.diff(np.append(starts,len(values)))[:,None].astype('f4')
    return np.ascontiguousarray(unit(values),dtype='<f4'),spans

class Search:
    def __init__(self,workers=6):
        check(1<=workers<=10,'workers')
        self.workers=workers
        self.source=ROOT/'film_seek.c'
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'seek.so'
            subprocess.run(['gcc','-O3','-ffp-contract=off','-fopenmp','-shared','-fPIC',
                            '-std=c11',str(self.source),'-o',str(p)],check=True)
            self.lib=ct.CDLL(str(p))
        self.invoke=self.lib.seek
        self.invoke.argtypes=[ct.c_void_p]*5+[ct.c_int]*3+[ct.c_float,ct.c_int]+[ct.c_void_p]*3
        self.invoke.restype=None
    def score(self,x,y,gap,choice=None):
        data,offset=x
        bank,refs=y
        for a,v in (x,y):
            check(a.ndim==2 and a.shape[1]==20 and len(a)<2**31 and a.dtype=='<f4' and
                  v.ndim==1 and len(v)>1 and v[0]==0 and v[-1]==len(a) and v.dtype=='<i4'
                  and np.all((np.diff(v)>0)&(np.diff(v)<=4096)) and
                  a.flags.c_contiguous and v.flags.c_contiguous,'layout')
        n=len(offset)-1
        w=len(refs)-1
        if choice is not None:
            check(choice.ndim==2 and len(choice)==n and choice.dtype.kind in ('i','u')
                  and choice.min()>=0 and choice.max()<w,'indices')
            w=choice.shape[1]
            ids=np.ascontiguousarray(choice,dtype='<i4')
        else:ids=np.zeros(1,dtype='<i4')
        check(0<n*w<=32000000,'size')
        d=np.empty((n,w),dtype='<f4')
        a=np.empty((n,w),dtype='<i4')
        b=np.empty_like(a)
        self.invoke(*(v.ctypes.data for v in (data,offset,bank,refs,ids)),n,w,int(choice is not None),
                    gap,self.workers,*(v.ctypes.data for v in (d,a,b)))
        check((a>=0).all() and (a<b).all() and (b<=np.diff(offset)[:,None]).all() and
              np.isfinite(d).all(),'outputs')
        return d,a,b

def reference(x,y,gap):
    zero=np.float32(0)
    last=[(zero,k) for k in range(len(x)+1)]
    for t in y:
        nxt=[(np.float32(1e8),0)]
        for j,p in enumerate(x,1):
            score,s=min((last[j-1],(last[j][0]+gap,last[j][1]),
                       (nxt[-1][0]+gap,nxt[-1][1])),key=lambda pair:pair[0])
            g=(p*t).reshape(5,4).sum(axis=0)
            v=(g[0]+g[1])+(g[2]+g[3])
            nxt.append((score+max(zero,np.float32(1)-v),s))
        last=nxt
    end=min(range(1,len(last)),key=lambda k:last[k][0])
    return (np.float32(last[end][0]/np.float32(len(y))),last[end][1],end)
def verify():
    c=Search(2)
    rng=np.random.default_rng(2912)
    x=[rng.standard_normal((n,20),dtype=np.float32) for n in (1,3,19,21,41,59)]
    y=[r.copy() for r in x]+[x[-1][2:21],x[2][-3:],np.zeros((5,20),dtype='f4')]
    count=0
    for seq,bank in ((x,y),(response(x),response(y))):
        for stride in (1,4,7):
            u,v=frames(seq,stride),frames(bank,stride)
            g=np.float32(.18)
            d,a,b=c.score(u,v,g)
            ids=rng.integers(len(y),size=(len(x),5))
            picked=c.score(u,v,g,ids)
            for src,dst in zip((d,a,b),picked):
                check(np.array_equal(np.take_along_axis(src,ids,axis=1),dst),'subset')
            for i in range(len(x)):
                for j in range(len(y)):
                    p=u[0][u[1][i]:u[1][i+1]]
                    q=v[0][v[1][j]:v[1][j+1]]
                    z=reference(p,q,g)
                    check(z==(d[i,j],a[i,j],b[i,j]),'reference')
                    count+=1
    return dict(pairs=count,filtered=180,kernel=file(c.source),source=file(Path(__file__)))
if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,indent=1))
