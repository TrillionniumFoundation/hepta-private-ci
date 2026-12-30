"""Local CPU timing, not a platform-independent claim."""
from pathlib import Path
import sys,statistics,time,json,random,platform
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_projection import *
def run(root,so):
    core,mq=attach(root)
    hold,_,_,ops=init(core)
    full=Span(so,*stream_weights(hold,ops))
    q=read_compact(hold,ops)
    condensed=Projected(so,*q)
    data=np.random.default_rng(194701)
    block=np.column_stack([data.integers(0,t,4096)for t in (40,4,2)]).astype('<u8')
    block[0]=RESET
    gold=np.array(list(direct(block.tolist())),dtype='u8')
    matrix=block.astype(int)
    address=(1<<11)|(matrix[:,0]<<4)|(matrix[:,2]<<3)|np.take([0,1,2,4],matrix[:,1])
    def fixed():
        a=2*(address&1)-2*((address>>3)&1)-1
        b=2*((address>>1)&1)-2*((address>>3)&1)-1
        return np.where(a>0,1,np.where(b>0,2,0))
    def scalar():return condensed.apply(block)[:,2]
    def native():return full.apply(block)[:,2]
    assert np.array_equal(scalar(),gold)and np.array_equal(native(),gold)
    timing={}
    for k,fun in (('static_numpy',fixed),('hcsn_q38',native),('scalar_hia',scalar)):
        t=[]
        for j in range(9):
            p=time.process_time_ns();w=time.perf_counter_ns()
            for i in range(80):y=fun()
            t.append(((time.process_time_ns()-p)/(len(y)*80),(time.perf_counter_ns()-w)/(len(y)*80)))
        timing[k]=dict(hits=int((y==gold).sum()),cpu_ns=statistics.median(p for p,w in t),wall_ns=statistics.median(w for p,w in t),
                       wall_range=[min(w for p,w in t),max(w for p,w in t)])
    return dict(rows=len(gold),rounds=9,iterations=80,numpy=np.__version__,python=platform.python_version(),stats=timing)
def read_compact(hold,ops):
    p=17
    w=fp_rows(profiles(hold,ops),p,True)
    rec=closures(w,p)
    b,u,v,a=rec['envelope']
    assert rec['possible']and b<u<=v<a
    return (v,u),w,p
if __name__=='__main__':print(json.dumps(run(*(Path(a).resolve()for a in sys.argv[1:])),sort_keys=True,separators=(',',':')))
