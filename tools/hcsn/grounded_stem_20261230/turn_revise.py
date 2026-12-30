"""One coordinate at a time using past dev feedback and published synthetic cases."""
from pathlib import Path
import sys,json,types,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_patch as patch,turn_probe,turn_dev_check
import sgd_eval as evaluator
from hia_action import choose
import turn_transaction as policy


from turn_select import get,rank,summary
from turn_patch import v2
import turn_select as first


def result(rows,mask,mode="theta"):
    correct=mistake=hit=out=0
    for i,(seq,y,x) in enumerate(rows):
        p=policy.infer(seq,mask,mode)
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


def select(cache):
    turn_dev_check.verify()
    data,skipped=get(cache)
    def run(mask):
        if patch.mask_for(patch.table_for(mask))!=mask:
            raise ValueError("field")
        return {k:result(rows,mask) for k,rows in data.items()}
    origin=json.loads((HERE/"turn_patch_physical.json").read_bytes())
    mask=patch.mask_for(origin["table"])
    if mask!=origin["mask"] or mask!=231:
        raise ValueError("unexpected parent")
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
    prior={name:first.result(rows,origin["mask"]) for name,rows in data.items()}
    def change(before,after):
        return {name:[[int((p&~q).bit_count()),int((q&~p).bit_count())] for p,q in zip(before[name],after[name],strict=True)] for name in data}
    return dict(from_previous=change(prior,prev),redesign=change(prior,base),omitted_clear=skipped,cohort={k:len(v) for k,v in data.items()},
        fixed=origin["mask"],initial=summary(base),all_on=summary(run(patch.FULL)),
        path=path,selected=mask,final=summary(prev),controls=ablate,
        device_actions=0,production=False)


if __name__=="__main__":
    print(json.dumps(select(Path(sys.argv[1])),sort_keys=True))
