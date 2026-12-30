"""Measured branch-independent streaming costs and finite-state distinguishability."""
import os,sys,json
from time import process_time_ns,monotonic_ns
from pathlib import Path
from hashlib import sha256
from statistics import median
if __package__:
    from . import hia_compare_eval as e
else:
    import hia_compare_eval as e
m,np,c=e.m,e.np,e.c
need=c.need
HERE=Path(__file__).resolve().parent
MODES=m.ARM+("packed",)
SIZES=(16,64,256,1024,2048,4096)


def packed(x):
    # Index 0 = empty. 1+2*minute+pending indexes the other 2880 distinguishable states.
    b,t,_=x.shape
    index=np.zeros(b,dtype=np.uint16)
    answer=np.empty((b,t),np.int32)
    for j in range(t):
        event=x[:,j]
        own=(event[:,1:3]*event[:,9:11]).sum(axis=1)>0
        setting=event[:,1:3].sum(axis=1)>0
        filled=index>0
        pending=filled&((index&1)==0)
        slot=(index.astype(np.int32)-1)//2
        said=m.minutes(event[:,11:22])
        accept=(event[:,c.YES]>0)|((event[:,c.YES_AT]>0)&(slot==said))
        answer[:,j]=np.where(pending&accept,slot,-1)
        minute=np.where(setting|(event[:,c.REV]>0),said,slot)
        active=np.where(setting,own,filled)
        index=np.where(active,1+2*minute+(event[:,c.ECHO]>0),0).astype(np.uint16)
    return answer,index.nbytes//b,index


def measured(x,arm,w):
    return packed(x) if arm=="packed" else m.run(x,arm,w)


def lower_bound(w):
    # The two continuations are identical across all prefixes in their respective test.
    prefixes=[[c.F,c.F]]+[[(c.ALARM,n),last] for n in range(1440) for last in (c.F,c.C)]
    def pack(suffix):
        return m.encode([("witness",0,0,prefix+suffix,0) for prefix in prefixes])
    states=packed(pack([]))[2]
    need(states.tolist()==list(range(2881)),"all prefix states")
    signatures=[]
    for suffix in ([c.Y],[c.C,c.Y]):
        x=pack(suffix)
        ref=packed(x)[0]
        for arm in ("kv","recent","replace"):
            need(np.array_equal(measured(x,arm,w)[0],ref),"continuations")
        signatures.append(ref[:,-1].tolist())
    pairs=list(zip(*signatures))
    need(len(set(pairs))==2881,"distinct continuations")
    return dict(prefixes=len(pairs),suffixes=2,digest=c.fp(pairs),bits=(2880).bit_length())


def histories(w):
    findings={}
    for path in ("1","10000","100000","1101000000","11100100100000000"):
        items=[]
        for d in (0,1):
            for moment in (0,75,1111,1439):
                seq=[(c.ALARM+d,moment) if a=="1" else c.F for a in path]+[c.C,c.Y]
                items.append(("sequence",0,d,seq,moment))
        x=m.encode(items)
        ref=e.reference(items)
        findings[path]={}
        for arm in MODES:
            pred=measured(x,arm,w)[0][:,-1].tolist()
            if arm in ref:
                need(ref[arm]==pred,"history parity")
            findings[path][arm]=sum(i==row[-1] for i,row in zip(pred,items))
    return findings


def robustness():
    def pair(rounding):
        values=[4096,1024]
        chain=[values]
        while True:
            values=[(x*a+rounding)//16 for x,a in zip(values,(8,14))]
            if values==chain[-1]:
                return dict(after=len(chain)-1,fixed=values,minimum_margin=sum(values))
            chain.append(values)
    return dict(ties_up=pair(8),truncate=pair(0))


def batch(length):
    need(length>=5,"length")
    x=[(c.ALARM,781),c.C,(c.REV,703)]
    y=[(c.CALENDAR,792),c.C,(c.REV,792)]
    z=[(c.ALARM,7),(c.CALENDAR,781),(c.REV,8)]
    u=[(c.CALENDAR,728),(c.CALENDAR,729),c.F]
    cases=[]
    for d,start,last in ((0,x,c.Y),(1,y,c.Y),(0,z,c.Y),(1,u,(c.YES_AT,728))):
        cases.append(("timing",length-5,d,start+[c.F]*(length-5)+[c.C,last],0))
    return m.encode(cases)


def timing(w):
    # Same full input, one host thread requested, no early exit; CPU and wall measured separately.
    trials=[]
    warm=batch(16)
    for mode in MODES:
        measured(warm,mode,w)
    for n in SIZES:
        x=batch(n)
        stored={k:[] for k in MODES}
        for rep in range(3):
            order=MODES[rep*3:]+MODES[:rep*3]
            for mode in order:
                start=monotonic_ns()
                cpu=process_time_ns()
                out,memory,_=measured(x,mode,w)
                consumed=process_time_ns()-cpu
                elapsed=monotonic_ns()-start
                need(not np.any(out[:,:-1]>=0),"early commit")
                if mode in ("kv","recent","replace","packed"):
                    need(out[:,-1].tolist()==[703,792,-1,-1],"timing labels")
                stored[mode].append((consumed,elapsed,memory,c.fp(out[:,-1].tolist())))
        rows={}
        for mode,xs in stored.items():
            need(len({row[2:] for row in xs})==1,"repeat output")
            rows[mode]=dict(cpu_ns=int(median([x[0] for x in xs])),wall_ns=int(median([x[1] for x in xs])),
                            bytes=xs[0][2],predictions=xs[0][3])
        trials.append(dict(n=n,inputs=sha256(x.tobytes()).hexdigest(),modes=rows))
    return trials


def main():
    pins=e.pins()
    w=m.weights()
    all_items=list(c.suite())
    answers=[None]*len(all_items)
    for ids,x in e.events(all_items):
        out,_,_=packed(x)
        need(np.all(out[:,:-1]==-1),"packed prefix")
        for i,k in enumerate(ids):
            answers[k]=int(out[i,-1])
    need(answers==[row[-1] for row in all_items],"packed labels")
    settings={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")}
    return dict(schema="hia.compare.bench.v1",pins=pins,source=e.file_hash(HERE/"hia_compare_bench.py"),
                python=sys.version.split()[0],numpy=np.__version__,threads=settings,batch=4,repeats=3,
                packed=c.fp(answers),lower=lower_bound(w),history=histories(w),noise=robustness(),timing=timing(w))


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
