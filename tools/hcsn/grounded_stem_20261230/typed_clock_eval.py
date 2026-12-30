"""Synthetic direct-parameter comparison. Run under CPU BLAS with one thread."""
from pathlib import Path
from hashlib import sha256
from math import prod
from time import perf_counter_ns,process_time_ns
import os,sys,json
import numpy as np
if __package__:
    from . import typed_clock as c,typed_clock_models as m,typed_clock_cases as cases
else:
    import typed_clock as c,typed_clock_models as m,typed_clock_cases as cases

need=c.need
ROOT=Path(__file__).resolve().parent
VM_SHA="36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"


def digest(value):
    return sha256(np.asarray(value,dtype="<i8").tobytes()).hexdigest()


def hashfile(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def pin(manifest):
    need(hashfile(manifest)==VM_SHA,"VM manifest")
    base=Path(c.vm.__file__).resolve().parents[1]
    for row in manifest.read_text().splitlines():
        h,key=row.split()
        need(hashfile(base/key)==h,"HIA source drift")
    files=[ROOT/name for name in ("typed_clock.py","typed_clock_models.py","typed_clock_cases.py","typed_clock_eval.py")]
    files.extend([Path(c.d.__file__),Path(m.flow.__file__)])
    return {p.name:hashfile(p) for p in files}


def parameter_report(weights):
    return dict(scalars=sum(a.size for a in weights.values()),bytes=sum(a.nbytes for a in weights.values()),
                nonzero=sum(int(np.count_nonzero(a)) for a in weights.values()),
                digest=sha256(b"".join(a.tobytes() for a in weights.values())).hexdigest())


def witnesses():
    # Distinguishing experiments per slot. Mask membership observed by PUT, ASK(t), YES(t).
    locales=[]
    for limit in c.CAP[:3]:
        current=set()
        lifetime=set()
        for mask in range(8):
            accepted=tuple(int(not mask&(1<<i)) for i in range(3))
            for value in range(limit+1):
                for pending in range(4 if value else 1):
                    answer=tuple(value if pending==i else 0 for i in range(1,4))
                    sig=(value,*answer)
                    current.add(sig)
                    if pending==0 or mask&(1<<(pending-1)):
                        lifetime.add((*sig,*accepted))
        need(len(current)==1+4*limit and len(lifetime)==8+20*limit,"witness signatures")
        locales.append([len(current),len(lifetime)])
    need(prod(u[0] for u in locales)**2==c.COUNT and prod(u[1] for u in locales)**2==c.GUARDED,"product")
    return dict(slot_signatures=locales,states=c.COUNT,guarded=c.GUARDED,bits=(c.COUNT-1).bit_length(),
                guarded_bits=(c.GUARDED-1).bit_length())


def boundary():
    rejects=0
    for guard in (False,True):
        core=c.core(guard)
        for row in cases.invalid():
            try:
                c.d._execute(core,"clock",list(row))
            except Exception as exc:
                need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"raw guard")
            else:
                raise ValueError("invalid HIA acceptance")
            rejects+=1
    top=c.COUNT-1
    # All slots maximal and armed with ticket 3. Demonstrate worst-case arithmetic.
    checks=[]
    for guard in (False,True):
        mask=(1<<18)-1 if guard else 0
        for j in range(6):
            for event in [(c.GET,j,0,0),(c.YES,j,c.CAP[j],3),(c.DROP,j,0,0),
                          (c.PUT,j,1,0),(c.CLEAR,3*(j//3),0,0),(c.RESET,0,0,0)]:
                q=c.transition(top,mask,event,guard)
                prefix=[(op,i,v,t) for i,cap in enumerate(c.CAP)
                        for op,v,t in [(c.PUT,cap,0),(c.ASK,0,1),(c.ASK,0,2),(c.ASK,0,3)]]
                need(tuple(list(c.oracle(prefix+[event],guard))[-1])==q,"maximal packed state")
                checks.append(q)
    return dict(invalid=rejects,maximal=len(checks),outputs=digest(checks))


def counter():
    s=2**24
    events=np.array([[(c.PUT,0,1,0),(c.PUT,0,2,0),(c.GET,0,0,0)]],np.int32)
    observed={}
    for dtype in ("<f4","<f8"):
        w=m.attention_weights(s+2,dtype=dtype)
        y,_,_=m.attention(events,w,positions=[s,s+1,s+2])
        observed[dtype]=int(y[0,-1,0])
    need(observed=={"<f4":0,"<f8":2},"position collision")
    # Positive dyadic modes with the original integer rounding and with IEEE binary32.
    integer={}
    for r in ((11,),(8,14)):
        v=np.array([(16-a)*512 for a in r])
        threshold=512 if len(r)==1 else 1024
        first=None
        for i in range(1000):
            if first is None and v.sum()<threshold:
                first=i
            v=(v*np.array(r)+8)//16
        integer[str(r)]=dict(below_at=first,fixed=v.tolist())
    floating=[]
    for rate in (.5,.6875,.875):
        x=np.float32(1-rate)
        for tick in range(2001):
            y=np.float32(x*np.float32(rate))
            if y==x:
                break
            x=y
        floating.append([rate,tick,int(x.view(np.uint32))])
    need(floating[0][2]==0 and all(z[2]>0 for z in floating[1:]),"requires IEEE gradual underflow")
    replay=[(c.PUT,0,1,0),(c.ASK,0,0,1),(c.YES,0,0,1),(c.RESET,0,0,0),(c.PUT,0,2,0),
            (c.ASK,0,0,1),(c.YES,0,0,1)]
    observed_replay=[[r[3] for r in c.stream(replay,guard,8)[0]] for guard in (False,True)]
    need([v[-1] for v in observed_replay]==[2,0],"stale alias witness")
    return dict(first_index=s,compressed_keys=3,precision=observed,f32_fixed=floating,
                q13=integer,replay_unguarded_then_guarded=observed_replay)


def hia_run(rows,guard):
    block=min(32,len(rows[0]))
    core=c.core(guard,block)
    output=[]
    ticks=peak=padding=0
    for events in rows:
        observed,rec=c.stream(events,guard,block)
        output.append(observed)
        ticks+=rec["ticks"]
        peak=max(peak,rec["peak_ticks"])
        padding+=rec["pad"]
    return np.asarray(output,np.int64),dict(sha=sha256(core.canonical_bytes).hexdigest(),
        core_bytes=len(core.canonical_bytes),block=block,pad=padding,ticks=ticks,peak_ticks=peak)


def report(result,truth,state,carry):
    get,publish=result[:,:,0],result[:,:,1]
    target=truth[:,:,2:]
    wrong=(result!=target).any(axis=2)
    false=(publish!=0)&(publish!=target[:,:,1])
    return dict(output_sha=digest(result),storage_bytes=carry,
        exact_sequences=int((~wrong.any(axis=1)).sum()),wrong_steps=int(wrong.sum()),
        wrong_get=int((get!=target[:,:,0]).sum()),false_proposals=int(false.sum()),
        missed=int(((publish==0)&(target[:,:,1]!=0)).sum()),
        wrong_states=None if state is None else int((state!=truth[:,:,0]).sum()))


def compare(group,rows,names,hw,aw):
    events=np.asarray(rows,np.int32)
    reference=np.asarray([list(c.oracle(r)) for r in rows],np.int64)
    guarded=np.asarray([list(c.oracle(r,True)) for r in rows],np.int64)
    n,b=events.shape[:2]
    need(b<=4096,"context")
    out=dict(sequences=n,steps=n*b,length=b,input_sha=digest(events),target_sha=digest(reference[:,:,2:]),
             positive=int((reference[:,:,3]>0).sum()),guarded_positive=int((guarded[:,:,3]>0).sum()),
             guarded_target_sha=digest(guarded),state_sha=digest(reference[:,:,0]),arms={})
    def timed(name,fn):
        wall,cpu=perf_counter_ns(),process_time_ns()
        result=fn()
        return result,dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-wall)
    for guard,truth in ((False,reference),(True,guarded)):
        label="hia_guard" if guard else "hia"
        c.core(guard,min(32,b))
        (actual,cost),timing=timed(label,lambda:hia_run(rows,guard))
        need(np.array_equal(actual,truth),"HIA all states and proposals")
        out["arms"][label]=dict(**cost,**timing,all_sha=digest(actual),
            **report(actual[:,:,2:],truth,actual[:,:,0],16))
    for mode in (*m.MODES,"kv64"):
        if mode in ("kv","kv8","alias","kv64"):
            fn=lambda:m.attention(events,aw[mode],8 if mode=="kv8" else None)
        else:
            fn=lambda:m.recurrent(events,mode,hw)
        (result,state,size),timing=timed(mode,fn)
        score=report(result,reference,state,size)
        if mode in ("direct","hcsn","dual_replace","kv","kv64"):
            need(score["wrong_steps"]==0 and not score["wrong_states"],"read failure "+mode)
        if group=="hazards":
            missed=(result!=reference[:,:,2:]).any(axis=(1,2))
            score["failed_families"]={k:sum(1 for i,v in enumerate(names) if v==k and missed[i])
                for k in sorted(set(names)) if any(missed[i] for i,v in enumerate(names) if v==k)}
        out["arms"][mode]=dict(**score,**timing)
    print(group,n*b,"events complete",file=sys.stderr,flush=True)
    return out


def main(manifest):
    pins=pin(manifest)
    groups,names=cases.groups()
    hw=m.circuit()
    scores=m.pulse(np.arange(120),hw)
    max_error=float(abs(scores-m.table()).max())
    need(max_error<.25 and np.array_equal(np.rint(scores),m.table()),"cold gate")
    w=m.attention_weights()
    aw=dict(kv=w,kv8=w,alias=m.attention_weights(alias=True),kv64=m.attention_weights(dtype="<f8"))
    result=dict(schema="typed_clock.v1",proof=witnesses(),limits=boundary(),counter=counter(),
        weights=dict(hcsn=parameter_report(hw),attention=parameter_report(w),alias=parameter_report(aw["alias"])),
        field=dict(rows=120,checked_cells=720,max_error=max_error),
        groups={g:compare(g,items,names,hw,aw) for g,items in groups.items()},
        vm_manifest=VM_SHA,python=sys.version.split()[0],numpy=np.__version__,pins=pins,
        cpu_threads={k:os.getenv(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
        real_utterances=0,production_actions=0)
    need(pins==pin(manifest),"source drift")
    return result


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
