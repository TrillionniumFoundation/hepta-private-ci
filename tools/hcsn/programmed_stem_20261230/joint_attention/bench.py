"""Equal work, equal persistent F32 payload and equal process-time comparisons."""
from pathlib import Path
from types import SimpleNamespace
import json,os,sys,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field import Field,Direct,Reduced,DT,events,check,C,h
from causal import Net

CPU_NS=30_000_000


class Program:
    """One fixed-size array plus common geometry. Rebuild extra weights per call."""
    def __init__(self,field,name):
        self.g=g=field.g
        self.name=name
        data=field.kernel if name=='hcsn' else field.content
        self.packet=data.tobytes()
        assert len(self.packet)==4*g.I*C

    def __call__(self,x):
        g=self.g
        loaded=np.frombuffer(self.packet,DT).reshape(g.L,g.N,128,C)
        source=SimpleNamespace(g=g,content=loaded,kernel=loaded)
        if self.name=='hcsn':
            return Reduced(source,borrow=True)(x)
        if self.name=='table':
            return Direct(source,borrow=True)(x)
        return Net(source,borrow=True).forward(x,skip=True)


def timing(folder,code):
    f=Field(folder,code)
    g=f.g
    dense,tied=Net(f,True),Net(f)
    arms=dict(dense=lambda x:dense.forward(x,full=True),tied=lambda x:tied.forward(x,full=True),
              skip=lambda x:tied.forward(x,skip=True),reduced=Reduced(f),
              direct=Direct(f),packed=Direct(f,True))
    for key in ('hcsn','attention','table'):
        arms['packet_'+key]=Program(f,key)
    ref=f.reference()
    rng=np.random.default_rng(723104)
    order=rng.permutation(g.I)[:8192]
    x=events(g,order)
    check(g,x)
    truth=ref[order]>0
    def verify(y,t):
        assert y.dtype==DT and abs(y).min()>.90 and np.array_equal(y>0,t)
    for reader in arms.values():
        verify(reader(x[:1]),truth[:1])
        verify(reader(x[:64]),truth[:64])
    names=list(arms)
    rows={name:{k:[] for k in ('singleWall','singleCPU','batchWall','batchCPU','withinBudget')}
          for name in names}
    for repeat in range(len(names)):
        start=repeat*64
        selection=x[start:start+64]
        current=truth[start:start+64]
        for mode in ('single','batch'):
            batch=([selection[i:i+1] for i in range(5)] if mode=='single' else [selection])
            n=5 if mode=='single' else 64
            for name in names[repeat:]+names[:repeat]:
                fn=arms[name]
                cpu=time.process_time_ns()
                wall=time.perf_counter_ns()
                ans=[fn(v) for v in batch]
                t=time.perf_counter_ns()-wall
                cost=time.process_time_ns()-cpu
                verify(np.vstack(ans),current[:n])
                rows[name][mode+'Wall'].append(round(t/n/1000,4))
                rows[name][mode+'CPU'].append(round(cost/n/1000,4))
        # Same rotated ascending legal queue. A call ending outside the time
        # window is not counted. No verification or answer-dependent branching
        # is done within the timed portion other than the algorithm itself.
        for name in names[repeat:]+names[:repeat]:
            reader=arms[name]
            answers=[]
            i=start
            end=time.process_time_ns()+CPU_NS
            while True:
                y=reader(x[i:i+1])
                if time.process_time_ns()>=end:
                    break
                answers.append(y)
                i+=1
                assert i<len(x)
            if answers:
                verify(np.vstack(answers),truth[start:i])
            rows[name]['withinBudget'].append(len(answers))
    medians={name:{k:round(float(np.median(v)),4) for k,v in values.items()}
             for name,values in rows.items()}
    return dict(prevalidatedLegalOnly=True,rounds=len(arms),samplesPerRound=[5,64],
                cpuWindowNS=CPU_NS,input=h(x.tobytes()),geometryArraysBytes=sum(
                    arr.nbytes for arr in vars(g).values() if type(arr) is np.ndarray),
                packetBytes=4*g.I*C,units='us per query, or completed queries in CPU window',
                measurements=rows,medians=medians)


if __name__=='__main__':
    assert os.environ.get('OPENBLAS_NUM_THREADS')=='1'
    print(json.dumps({k:timing(Path(sys.argv[1]),k) for k in ('05','10')},sort_keys=True,indent=2))
