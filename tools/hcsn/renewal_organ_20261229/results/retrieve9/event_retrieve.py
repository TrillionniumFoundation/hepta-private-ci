"""Free-start bottleneck event search on prepared 20-D frames.
All clip coordinates in the API are zero-based, end-exclusive. No labels.
"""
from dataclasses import dataclass
import ctypes as ct
from pathlib import Path
import subprocess, tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
FIELDS=('ids','lengths','score','start','end')
def check(flag):
    if not flag: raise ValueError('event search precondition failed')
def gather(values,cols):
    return np.take_along_axis(values,cols,axis=1)
def offsets(lengths):
    return np.r_[0,np.cumsum(lengths,dtype=np.int64)].astype('<i4')
def layout(x):
    a,p=x
    check(a.ndim==2 and a.shape[1]==20 and len(a)<2**31 and a.dtype=='<f4'
          and p.ndim==1 and len(p)>1 and p.dtype=='<i4' and p[0]==0
          and p[-1]==len(a) and a.flags.c_contiguous and p.flags.c_contiguous
          and np.all((0<=p)&(p<=len(a))) and np.all((np.diff(p)>0)&(np.diff(p)<=4096))
          and np.isfinite(a).all() and np.max(np.abs(a))<=1.001)

@dataclass
class Events:
    data: tuple
    start: np.ndarray
    end: np.ndarray
    original_count: np.ndarray

    @property
    def clipped(self):
        return self.original_count>np.diff(self.data[1])

class EventKernel:
    def __init__(self,workers=1):
        check(type(workers)==int and 1<=workers<=4)
        self.workers=workers
        with tempfile.TemporaryDirectory() as tmp:
            lib=Path(tmp)/'event.so'
            subprocess.run(['gcc','-O3','-ffp-contract=off','-fopenmp','-std=c11',
                '-fPIC','-shared',str(HERE/'event_seek.c'),'-o',str(lib),'-lm'],check=True)
            self.lib=ct.CDLL(str(lib))
        self.pack=self.lib.pack_events
        self.pack.argtypes=[ct.c_void_p]*3+[ct.c_int,ct.c_double,ct.c_int]+[ct.c_void_p]*4
        self.pack.restype=None
        self.score=self.lib.event_search
        self.score.argtypes=[ct.c_void_p]*4+[ct.c_int]*3+[ct.c_void_p]*3
        self.score.restype=None
        self.dual=self.lib.event_dual
        self.dual.argtypes=self.score.argtypes+[ct.c_void_p]*3
        self.dual.restype=None

    def events(self,x,h=.28):
        layout(x)
        a,p=x
        check(0<h<=2)
        cap=(np.diff(p)+3)//4
        q=offsets(cap)
        b=np.empty((q[-1],20),'<f4')
        lo=np.empty(q[-1],'<i4');hi=np.empty_like(lo)
        count=np.empty(len(cap),'<i4')
        self.pack(*(v.ctypes.data for v in (a,p,q)),len(cap),h,self.workers,
                  *(v.ctypes.data for v in (b,lo,hi,count)))
        effective=np.minimum(count,cap)
        out=offsets(effective)
        keep=np.arange(len(b))<np.repeat(q[:-1]+effective,cap)
        check(keep.sum()==out[-1])
        return Events((b[keep],out),lo[keep],hi[keep],count)

    def search(self,x,y,dual=False):
        layout(x.data);layout(y.data)
        n=len(x.data[1])-1;w=len(y.data[1])-1
        check(n*w<=32000000)
        d=np.empty((n,w),'<f4');a=np.empty_like(d,dtype='<i4');b=np.empty_like(a)
        out=(d,a,b)
        if dual:out=out+tuple(np.empty_like(t) for t in out)
        call=self.dual if dual else self.score
        call(*(v.ctypes.data for v in (*x.data,*y.data)),n,w,self.workers,
             *(v.ctypes.data for v in out))
        for k in range(0,len(out),3):
            r,u,v=out[k:k+3]
            check(np.all((0<=u)&(u<v)&(v<=np.diff(x.data[1])[:,None])) and np.isfinite(r).all())
        return out

class EventBank:
    """Wrap an existing Search, frames, film_span_budget.choose. Cache immutable bank.
    Call propose(clips) for the same 5 fields as film_span_direct.forward.
    Pass details=True for event intervals, raw intervals and candidate provenance.
    """
    def __init__(self,engine,bank,frames,choose=None,workers=1,h=.28):
        if choose is None:
            from film_span_budget import choose
        check(len(bank)>=160)
        self.engine,self.frames,self.choose=engine,frames,choose
        self.ev=EventKernel(workers)
        self.h=h
        self.gallery=frames(bank,1)
        self.Y=self.ev.events(self.gallery,h)
        self.n=np.diff(self.gallery[1]).astype('<f4')

    def propose(self,clips,details=False,promote=True,event_bounds=False,metric='dual'):
        """Call on at most 256 rows or use batches(). Score always means the old
        free-end raw score. event_bounds=True replaces only the promoted span.
        'dual' uses minimax on separated queries, additive on the rest.
        'max' and 'sum' are individual metric ablations.
        """
        check(1<=len(clips)<=256 and metric in ('max','sum','dual'))
        x=self.frames(clips,1)
        X=self.ev.events(x,self.h)
        check(not (metric=='sum' and promote))
        if metric=='sum':
            d,a,b=self.engine.score(X.data,self.Y.data,.14)
            strong=np.zeros(len(clips),bool)
        else:
            both=self.ev.search(X,self.Y,metric=='dual')
            d,a,b=both[:3]
            win=d.argmin(axis=1)
            top2=np.array([np.partition(row,1)[1] for row in d],dtype='<f4')
            # An observable separation test, never a semantic accuracy certificate.
            strong=(~X.clipped)&(~self.Y.clipped[win])&(self.Y.original_count[win]>=3)&(
                d[np.arange(len(clips)),win]<=.04)&(top2>=.08)
            if metric=='dual':
                for row in np.flatnonzero(~strong):
                    for arr,src in zip(both[:3],both[3:]):arr[row]=src[row]
            del both
        ids=np.stack([np.argsort(r,kind='stable')[:160].copy() for r in d]).astype('i4')
        ed=gather(d,ids)
        pos=X.data[1][:-1,None]
        ca=X.start[pos+gather(a,ids)]
        cb=X.end[pos+gather(b,ids)-1]
        del d,a,b
        lengths=self.n[ids]
        raw,start,end=self.engine.score(x,self.gallery,.16,ids)
        data=dict(ids=ids,lengths=lengths,raw=raw,rawa=start,rawb=end,ca=ca,cb=cb)
        keep=self.choose(data,np.tile(np.arange(160),(len(clips),1)),'guard_half')
        before=keep.copy()
        for i in np.flatnonzero(strong & bool(promote)):
            keep[i]=np.r_[0,keep[i,keep[i]!=0][:15]]
        result={k:gather(v,keep) for k,v in zip(FIELDS,(ids,lengths,raw,start,end))}
        if event_bounds and promote:
            result['start'][strong,0]=ca[strong,0]
            result['end'][strong,0]=cb[strong,0]
        if not details:return result
        info=dict(candidate=ids,event_cost=ed,event_start=ca,event_end=cb,
                  strong=strong,raw_before=gather(ids,before),clipped=X.clipped,
                  fine_start=start,fine_end=end,coarse_cells=int(len(X.start))*len(self.Y.start),
                  fine_cells=int(np.sum(np.diff(x[1])[:,None]*lengths.astype('i8'))))
        return result,info

    def batches(self,clips,batch_size=64,**kwargs):
        check(len(clips)>0 and type(batch_size)==int and 1<=batch_size<=256
              and not kwargs.get('details',False))
        rows=[self.propose(clips[i:i+batch_size],**kwargs) for i in range(0,len(clips),batch_size)]
        return {k:np.concatenate([r[k] for r in rows]) for k in FIELDS}
