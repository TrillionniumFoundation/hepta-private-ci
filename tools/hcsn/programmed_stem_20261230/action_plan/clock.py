"""Structural and timing audit only. Count natural episodes without exporting text or identities."""
from pathlib import Path
import json,sys
from collections import Counter
DIR=Path(__file__).resolve().parent
SELECT=DIR.parent/"action_select"
sys.path.insert(0,str(SELECT))
from decode import one,many,fields,text,var,window,prefixes,records
from fetch import check,sha


def packed(data):
    values=[]
    for k,v in fields(data):
        check(k==1,"list")
        if isinstance(v,int):
            values.append(v)
        else:
            j=0
            while j<len(v):
                x,j=var(v,j)
                values.append(x)
    return values


def features(record):
    out={}
    for entry in many(one(memoryview(record),1),1):
        k=text(one(entry,1))
        check(k not in out,"duplicate")
        dtype,d=next(fields(one(entry,2)))
        check(dtype in (1,3),"type")
        out[k]=many(d,1) if dtype==1 else packed(d)
    return out


def track(record):
    """Do not unmarshal actions or step instructions. Emit all frames including the final one."""
    data={}
    for entry in many(one(memoryview(record),1),1):
        k=text(one(entry,1))
        if k in ("goal","accessibility_trees"):
            check(k not in data,"duplicate field")
            data[k]=many(one(one(entry,2),1),1)
    check(len(data["goal"])==1,"one global instruction")
    return text(data["goal"][0]),iter(data["accessibility_trees"])


def audit(root):
    report={}
    for split in ("dev","hold"):
        known=json.loads((SELECT/("CRC_"+("DEV" if split=="dev" else "HOLD")+".json")).read_bytes())
        acc=Counter()
        names=Counter()
        contents=Counter()
        for (path,meta),want in zip(prefixes(root,split),known,strict=True):
            check(meta["sha256"]==want["sha256"],"source")
            for record in records(path,meta):
                f=features(record)
                names.update(f.keys())
                contents.update({k:len(z) for k,z in f.items()})
                act=len(f.get("actions",()))
                check(len(f.get("step_instructions",()))==act,"instruction alignment")
                check(len(f["goal"])==len(f["episode_id"])==1,"identity")
                for key in ("accessibility_trees","screenshots","screenshot_widths","screenshot_heights"):
                    check(len(f[key])==act+1,"observation alignment")
                goal,it=track(record)
                check(goal==text(f["goal"][0]),"goal")
                prev=last=None
                for i,b in enumerate(it):
                    check(bytes(b)==bytes(f["accessibility_trees"][i]),"index")
                    if i==act:
                        continue
                    state=window(b)
                    acc.update(rows=1,with_past=int(i>0),same_tree=int(prev==b),same_candidates=int(last==state))
                    prev,last=b,state
                acc.update(episodes=1,with_actions=int(act>0),single_observation=int(act==0))
            check(meta["complete"]==want["complete"],"whole records")
        report[split]=dict(fields=dict(sorted(names.items())),values=dict(sorted(contents.items())),stats=dict(acc))
    return report


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
