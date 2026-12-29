"""Bind real four-frame Rust identities, round-trip compressed storage, recompute every requested readout."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import hashlib,itertools,json,runpy,struct,sys,tempfile
P=Path(__file__).resolve().parent
store=runpy.run_path(str(P/"rows404.py"))
need=store["need"]
sha=lambda b:hashlib.sha256(b).hexdigest()
WIDTH,ROW=256,26
S,U=1<<102,1<<48

def reproduce(collector,records,outer):
    # Independent closed-form row reconstruction from the four frozen synthetic cases.
    single=runpy.run_path(str(P/"coordinates398.py"))["single"]
    files=collector["files"]
    rates=collector["c"]["get_rates"](files)
    pin=files["owner396.pin"]
    result=[]
    for i,(frame,edge) in enumerate(zip(records,outer)):
        now=frame["micros"]
        data=[single(j,now,r) for j,r in enumerate(rates)]
        rows=b"".join(a.to_bytes(10,"big",signed=True)+struct.pack(">Qii",when,d,d) for a,when,d,_ in data)
        wire=edge[:285]+rows+edge[285:]
        need(sha(rows)==frame["rows"] and sha(wire)==frame["checkpoint"],"full Rust output")
        need(wire[-32:].hex()==sha(wire[:-32])==frame["checkpoint_id"],"checkpoint id")
        need(wire[5:37]==pin and wire[69:101]==(result[-1][-32:] if i else bytes(32)),"config and predecessor")
        need(struct.unpack(">QQQ",wire[261:285])==(i+1,now,256),"sequence/time")
        result.append(wire)
    return result

def numeric(frame,rates,ref,step,prior=None):
    rows=store["split"](frame)[1]
    t=struct.unpack_from(">Q",frame,269)[0]
    state=[]
    visible=[]
    counts=Counter()
    for j,(row,rate) in enumerate(zip(rows,rates)):
        anchor=int.from_bytes(row[:10],"big",signed=True)
        start,drive,_=struct.unpack(">Qii",row[10:])
        dt=t-start
        need(dt>=0,"anchor time")
        same=prior is not None and prior[0][j]==row
        if dt==0:
            value=anchor
            category="origin"
        elif rate==0:
            value=anchor
            category="zero_rate"
        elif anchor==drive*U:
            value=anchor
            category="at_target"
        elif rate*dt>64*S:
            value=drive*U
            category="cutoff"
        else:
            value=step(anchor,drive,rate,dt)
            category="evaluate"
        counts[category]+=1
        y=round(Fraction(value,U))
        if prior:
            changed=value!=prior[1][j]
            changed_q=y!=prior[2][j]
            counts["different_rows"]+=int(not same)
            counts["different_hidden"]+=int(changed)
            counts["different_visible"]+=int(changed_q)
            counts["same_row_reevaluated"]+=int(same and category=="evaluate")
            counts["stale_hidden_if_reused"]+=int(same and changed)
            counts["stale_visible_if_reused"]+=int(same and changed_q)
        state.append(value)
        visible.append(y)
    raw=b"".join(z.to_bytes(16,"big",signed=True) for z in state)
    need(sha(raw)==ref["hidden"] and sha(struct.pack(">256q",*visible))==ref["visible"],"Rust states")
    types=["origin","zero_rate","at_target","cutoff","evaluate"]
    need(sum(counts[c] for c in types)==256,"full partition")
    return (rows,state,visible),dict(sequence=ref["sequence"],t=t,
             classes={k:counts[k] for k in types},**{k:v for k,v in counts.items() if k not in types})

def enumeration(frames,bound,coded):
    opts=[store["options"](x,frames[i-1] if i else None,coded) for i,x in enumerate(frames)]
    best=None
    count=0
    for path in itertools.product(*opts):
        depth=0
        sum_depth=0
        for rec in path:
            depth=depth+1 if rec[0]>=2 else 0
            sum_depth+=depth
            if depth>bound:break
        else:
            key=(sum(map(len,path)),sum_depth,tuple(rec[0] for rec in path))
            best=min(best,key) if best is not None else key
            count+=1
    return best,count

def compare(frames,records,collector):
    files=collector["files"]
    ref=collector["c"]
    wire,pin=files["owner396.hrq"],files["owner396.pin"]
    need(len(pin)==32 and len(wire)==896,"fixed sidecar")
    rates=ref["get_rates"](files)
    step=ref["advance"]
    baseline=store["serialize"](wire,frames,True)
    outputs=[]
    prev=None
    for item,key in zip(frames,records):
        prev,stats=numeric(item,rates,key,step,prev)
        outputs.append(stats)
    info=[]
    with tempfile.TemporaryDirectory() as temp:
        for policy in ["flat","patch","dictionary"]:
            for bound in ([0] if policy=="flat" else range(4)):
                if policy=="flat":
                    seq=frames
                    names=["flat"]*4
                    candidates=1
                    blob=baseline
                else:
                    coded=policy=="dictionary"
                    seq=store["select"](frames,bound,coded)
                    names=[store["MODES"][item[0]] for item in seq]
                    best,candidates=enumeration(frames,bound,coded)
                    blob=store["encode"](wire,frames,bound,coded)
                    need(sum(map(len,seq))==best[0] and tuple(item[0] for item in seq)==best[2],"enumerated optimum")
                path=Path(temp)/(policy+str(bound))
                with path.open("xb") as out:out.write(blob)
                del blob
                read_sizes=[0]*4
                depths=[0]*4
                cold=[0]*4
                for idx in [3,0,2,1]:
                    with path.open("rb",buffering=0) as stream:
                        config,recovered,dep,nbytes,charged=store["read_file"](stream,idx)
                    need(charged==906+nbytes+4*(1+dep+(idx<3)),"logical reads")
                    cold[idx]=charged
                    need(dep<=bound and config==wire and recovered==frames[idx],"byte replay")
                    need(recovered[5:37]==pin and sha(recovered)==records[idx]["checkpoint"],"archive binding")
                    numeric(recovered,rates,records[idx],step)
                    read_sizes[idx]=nbytes
                    depths[idx]=dep
                payload=path.read_bytes()
                need(len(payload)==906+16+sum(map(len,seq)),"physical payload budget")
                info.append(dict(format=policy,depth_limit=bound,admissible_paths=candidates,record_types=names,
                            record_sizes=list(map(len,seq)),ancestors=depths,record_span_bytes=read_sizes,logical_file_read_bytes=cold,
                            archive_bytes=len(payload),with_external_pin=len(payload)+32,sha256=sha(payload),
                            saved_vs_flat=len(baseline)-len(payload)))
    return dict(reference_checkpoint_bytes=sum(map(len,frames)),outer_bytes=4*317,hrq_bytes=len(wire),pin_bytes=len(pin),
                table_and_header=26,charged_flat=len(baseline)+32,layouts=info,frames=outputs,
                prudent_exponential_calls=sum(f["classes"]["evaluate"] for f in outputs))

def main(path):
    collector=runpy.run_path(str(P/"collect404.py"))
    state,outer=collector["verify"](path)
    frames=reproduce(collector,state["control"],outer)
    data=compare(frames,state["control"],collector)
    data.update(receipt=sha(path.read_bytes()),rust_image=state["hepta-neuron"]["image"][1],
                fully_verified=sum(len(z) for z in frames),checks=len(data["layouts"])*len(frames))
    return data
if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]) if sys.argv[1:] else P/"sample404.json"),indent=2,sort_keys=True))
