"""Interleaved CPU cost of holding a synchronous batch and querying the same frozen HCSN readout."""
import sys,time,os,tempfile,json,statistics
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import numpy as np
from cell import Kernel,Cell,need
from experiment import panel,cases
from latest import Latest
from pulse import Pulse
from controls_extra import Nibbles

def stats(v):
    return dict(wall_us=v,min=min(v),median=statistics.median(v),max=max(v))
def profile(kernel,x,y,expected):
    seq=cases()[3][1][:96]
    factories={
       'hia_unit':lambda:Cell(kernel,x),
       'sum':lambda:Cell(kernel,x,'sum'),
       'fixed8':lambda:Cell(kernel,x,'fixed8'),
       'pulse8':lambda:Cell(kernel,x,'pulse8'),
       'fixed9_pre':lambda:Latest(kernel,x,'every9'),
       'latest_hia':lambda:Latest(kernel,x),
       'latest_pulse':lambda:Pulse(kernel,x),
       'latest_host':lambda:Latest(kernel,x,'host'),
       'raw':lambda:Cell(kernel,x,'replay'),
       'register':lambda:Cell(kernel,x,'register'),
       'packed':lambda:Nibbles(kernel,x)}
    keys=list(factories)
    records={key:{'hold':[],'read':[]} for key in keys}
    for repeat in range(-1,9):
        for j in range(len(keys)):
            key=keys[(j+repeat)%len(keys)]
            c=factories[key]()
            start=time.perf_counter_ns()
            for d in seq:
                ok=c.advance(c.age+d)
            middle=time.perf_counter_ns()
            need(ok and c.steps==len(seq) and c.failure is None)
            n=8 if len(y)>1 else 32
            t=time.perf_counter_ns()
            for _ in range(n):scores=c.read(c.age,y)
            end=time.perf_counter_ns()
            need(np.array_equal(scores,expected))
            if repeat<0:continue
            r=records[key]
            r['hold'].append((middle-start)/1000/len(seq))
            r['read'].append((end-t)/1000/n)
            r['refreshes']=c.gen
            r['retained_arrays']=c.bytes()
            r['native']=getattr(c,'native',len(seq) if key=='hia_unit' else 0)
    for k,row in records.items():
        row['hold']=stats(row['hold'])
        row['read']=stats(row['read'])
    return dict(sources=len(x),words=len(y),steps=len(seq),rounds=9,records=records)
def run():
    need(all(os.getenv(k)=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')))
    k=Kernel()
    x,y,expected=panel(k)
    # BLAS dot-product reductions need not be bitwise equal across different batch shapes.
    singles=np.empty_like(expected)
    for i in range(11):
        for j in range(128):singles[i,j]=k.terminal(x[i:i+1],y[j:j+1])[0,0]
    from controls import tier
    need(tier.check(singles)['pass'])
    return dict(single=profile(k,x[:1],y[:1],singles[:1,:1]),batch=profile(k,x,y,expected),
                cross_shape_error=float(np.max(abs(singles-expected))),single_checks=tier.check(singles),
                lookup_bytes=k.t.nbytes,threads=1,numpy=np.__version__,python=sys.version.split()[0])
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run(),indent=1,sort_keys=True))
