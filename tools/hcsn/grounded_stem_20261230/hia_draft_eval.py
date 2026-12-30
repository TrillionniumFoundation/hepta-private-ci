"""Actual HIA V9 complete quotient, state signatures, invalid inputs and chained replay."""
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns
import sys,json
from hepta import hia_program as vm
if __package__:
    from . import hia_draft as d, hia_draft_cases as c
else:
    import hia_draft as d, hia_draft_cases as c

need=c.need
HERE=Path(__file__).resolve().parent
PIN="36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"


def hashfile(path):
    return sha256(path.read_bytes()).hexdigest()


def pins(path):
    need(hashfile(path)==PIN,"VM manifest")
    files=path.read_text().splitlines()
    need(len(files)==26,"file count")
    root=Path(vm.__file__).resolve().parents[1]
    for line in files:
        digest,key=line.split()
        need(hashfile(root/key)==digest,"loaded HIA version")


def identity(core):
    return dict(bytes=len(core.canonical_bytes),digest=sha256(core.canonical_bytes).hexdigest())


def roll(core,events,linked):
    block=64 if linked else 256
    raw="stream" if linked else "batch"
    padding=(7,1440) if linked else (0,7,1440)
    ticks=[]
    observed=[]
    carry=0
    start=monotonic_ns()
    for k in range(0,len(events),block):
        rows=events[k:k+block]
        data=([carry] if linked else [])+[v for group in rows+[padding]*(block-len(rows)) for v in group]
        r=d._execute(core,raw,data)
        need(r["resources"]["peak_bytes"]==0 and r["program_sha256"]==identity(core)["digest"],"receipt")
        y=r["values"]
        need(len(y)==block*2,"batch")
        observed.extend(zip(y[:2*len(rows):2],y[1:2*len(rows):2]))
        carry=observed[-1][0]
        ticks.append(r["steps"])
    cost=dict(rows=len(events),calls=len(ticks),padding=len(ticks)*block-len(events),
              ticks=sum(ticks),peak=max(ticks),elapsed_ns=monotonic_ns()-start)
    return observed,dict(inputs=c.fp(events),outputs=c.fp(observed),proposals=sum(y!=1440 for x,y in observed),
                         cost=cost)


def main(pin):
    pins(pin)
    need(d.EVENTS==c.NAMES and d.MISSING==1440,"protocol")
    singleton,batch,stream=(d._program(a,b) for a,b in ((0,0),(256,0),(0,64)))
    modes=[d.graph(a,b) for a,b in ((0,0),(256,0),(0,64))]
    need(all(x["functions"][0]==d.functions()[0] for x in modes),"same transition")
    rows=list(c.cases())
    got,detail=roll(batch,rows,False)
    need(got==[c.rule(*x) for x in rows],"VM classes")
    relation=dict(zip(rows,got,strict=True))
    need(len(relation)==len(rows),"duplicate input")
    reach={0}
    for minute in range(1440):
        draft,_=relation[0,0,minute]
        ask,_=relation[draft,1,1440]
        reach.update((draft,ask))
    need(reach==set(range(2881)),"reachability")
    signs=[(relation[s,2,1440][1],relation[relation[s,1,1440][0],2,1440][1]) for s in range(2881)]
    need(signs==c.signatures() and len(set(signs))==2881,"lower bound")
    seq=list(c.mixed())
    actual,record=roll(stream,seq,True)
    need(actual==c.history(seq),"stream parity")
    bad=list(c.invalid())
    for triple in bad:
        try:
            d._execute(singleton,"draft_turn",list(triple))
        except Exception as exc:
            need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"invalid VM")
        else:
            raise ValueError("invalid raw input accepted")
    malformed=[(True,"ask",None),(0,"ask",True),(0,"ask",1440),(0,"draft",None),(0,"repeat",None),
               (0,"switch",0),(1,"yes",-1),(1,"ask",0.0),(0,"unknown",None),(0,"receipt_fail",7)]
    for triple in malformed:
        for func in (d.step,d.vm_step):
            try:
                func(*triple)
            except ValueError:
                continue
            raise ValueError("invalid wrapper input")
    for n in (0,1,63,64,65,257):
        seq0=[(c.NAMES[i],None if m==1440 else m) for i,m in seq[:n]]
        need(d.vm_steps(0,seq0)==[(s,None if m==1440 else m) for s,m in actual[:n]],"padded API")
    for x in (0,1439):
        need(d.vm_step(2*x+2,"yes",x)==(0,x),"boundary minute")
    # An independently named embedding compiles in a separate module.
    injected=vm.verify_program(dict(schema=vm.SCHEMA_V9,module="outer",functions=d.functions("memory"),
                                   exports=["memory_turn"]))
    need(d._execute(injected,"memory_turn",[2,2,1440])["values"]==[0,0],"embedded midnight")
    start=monotonic_ns()
    full=c.full_digest(d.step)
    full["elapsed_ns"]=monotonic_ns()-start
    return dict(schema="hia.draft.v1",core=[identity(a) for a in (singleton,batch,stream)],
                kernel=c.fp(d.functions()),pins=PIN,python=sys.version.split()[0],classes=detail,stream=record,
                reached=len(reach),distinguished=len(set(signs)),signatures=c.fp(signs),full=full,
                invalid=dict(vm=len(bad),python=len(malformed)*2,inputs=c.fp(bad)),embedded=identity(injected),
                code={k:hashfile(HERE/k) for k in ("hia_draft.py","hia_draft_cases.py","hia_draft_eval.py")},
                production=False,device_actions=0,real_dialogues=0)


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
