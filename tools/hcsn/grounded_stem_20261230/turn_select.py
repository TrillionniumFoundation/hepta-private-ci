"""One coordinate at a time using past dev feedback and published synthetic cases."""
from pathlib import Path
import sys,json,types,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_patch as patch,turn_probe,turn_dev_check
import sgd_eval as evaluator
from hia_action import choose


def get(cache):
    args=types.SimpleNamespace(cache=cache,split="dev",shards=None,limit=None)
    rows=[]
    omitted=0
    for d in evaluator.dataset(args):
        for raw,(y,x) in zip(evaluator.inputs(d,"history"),evaluator.references(d,"dev"),strict=True):
            h,t=json.loads(raw)
            seq=patch.parts(h,t)
            # If there is no direct activation anywhere, zero state implies output clear by induction.
            if not any(v["clock_anchor"]>=8 for _,_,v,*rest in seq):
                if y==patch.v2.clear() and not x["unknown"]:
                    omitted+=1
                    continue
            rows.append((seq,y,x))
    topics=turn_probe.prepare(HERE/"turn_probe_blind.jsonl")
    probe=[(patch.parts(r["history"],r["utterance"]),r["expected"],None) for r in topics]
    if omitted+len(rows)!=24363:
        raise ValueError("coverage")
    return dict(dev=rows,probe=probe),omitted


def result(rows,mask,mode="theta"):
    correct=mistake=hit=out=0
    for i,(seq,y,x) in enumerate(rows):
        p=patch.infer(seq,mask,mode)
        bit=1<<i
        expected=y["time"] if x is None else x["executed"]
        bound=bool(p["intent"]=="set" and expected and p["time"]==expected)
        if p==y and (not x or not x["unknown"]) and (not y["commit"] or bound):
            correct|=bit
        if p["commit"]:
            if y["commit"] and bound:
                hit|=bit
            else:
                mistake|=bit
        if y["intent"] is None and p["intent"] is not None:
            out|=bit
    return correct,hit,mistake,out


def summary(state):
    return {k:[n.bit_count() for n in a] for k,a in state.items()}


def rank(old,updated):
    # Strict preservation on every observed correct turn and valid commitment.
    # No fresh wrong commitments or out-of-service activations permitted.
    gain=[]
    for k,(a,b,c,d) in old.items():
        u,v,w,z=updated[k]
        if (a&~u) or (b&~v) or (w&~c) or (z&~d):
            return None
        gain.append((u&~a).bit_count()+2*(v&~b).bit_count()+2*(c&~w).bit_count()+(d&~z).bit_count())
    return sum(gain)


def select(cache):
    turn_dev_check.verify()
    data,skipped=get(cache)
    def run(mask):
        if patch.mask_for(patch.table_for(mask))!=mask:
            raise ValueError("field")
        return {k:result(rows,mask) for k,rows in data.items()}
    mask=patch.BASE
    base=prev=run(mask)
    path=[]
    while True:
        candidates=[]
        records=[]
        for i,label in enumerate(patch.NAMES):
            if mask>>i&1:
                continue
            candidate=mask|(1<<i)
            new=run(candidate)
            gain=rank(prev,new)
            records.append([label,gain,summary(new)])
            if gain:
                candidates.append((i,gain,new))
        key=dict(start=mask,options=records)
        path.append(key)
        if not candidates:
            break
        # Tie-break by fixed address, smaller wins. HIA executes the integer selection.
        matrix=[[g,len(patch.EVENTS)-i] for i,g,_ in candidates]
        w=[len(patch.EVENTS)+1,1]
        j,scores=choose(matrix,w,1,1)
        i,gain,new=candidates[j]
        if j<0 or (gain,-i)!=max((g,-r) for r,g,_ in candidates):
            raise ValueError("rank")
        mask|=1<<i
        key.update(selected=i,after=mask,gain=gain,scores=scores,summary=summary(new))
        prev=new
    ablate={k:summary({name:result(rows,mask,k) for name,rows in data.items()})
            for k in ("single","recent","never")}
    return dict(omitted_clear=skipped,cohort={k:len(v) for k,v in data.items()},
        fixed=patch.BASE,initial=summary(base),all_on=summary(run(patch.FULL)),
        path=path,selected=mask,final=summary(prev),controls=ablate,
        device_actions=0,production=False)


if __name__=="__main__":
    print(json.dumps(select(Path(sys.argv[1])),sort_keys=True))
