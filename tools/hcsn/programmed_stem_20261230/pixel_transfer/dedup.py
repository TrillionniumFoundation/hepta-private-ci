"""Post hoc, byte-exact control overlap removal on a fresh replay of the pinned experiment."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import subprocess
import tempfile
import run


def main():
    here=run.HERE
    r=json.loads((here/"RESULTS.json").read_text())
    lock=(here/"FROZEN.json").read_bytes()
    assert hashlib.sha256(lock).hexdigest()==r["lock_sha256"] and run.hashes()==json.loads(lock)
    data,names=run.packet()
    assert hashlib.sha256(data).hexdigest()==r["packet_sha256"]

    def block(f):
        size=4*21*1600
        return data[8+size*f:8+size*(f+1)]

    # Match all digits in all four poses, and check all 21 alpha planes too.
    def digits(f):
        raw=block(f)
        return {raw[(i*21+d)*1600:(i*21+d+1)*1600] for i in range(4) for d in range(10)}

    controls=digits(0)|digits(1)
    overlap={f:len(digits(f)&controls) for f in range(2,10)}
    keep=[f for f,n in overlap.items() if n==0]
    excluded=[f for f,n in overlap.items() if n>0]
    assert all(overlap[f]==40 for f in excluded)
    assert len(set.union(*(digits(f) for f in keep)))==40*len(keep)
    full_equal=[[f,k] for f in excluded for k in range(2) if block(f)==block(k)]
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        root=Path(tmp)
        run.compile_trial(root)
        text=subprocess.check_output(run.JAVA+["-cp",str(root),"lab.hepta.eye.Transfer",str(r["seed"])],
                                     input=data,cwd=root).decode("ascii")
    assert hashlib.sha256(text.encode()).hexdigest()==r["trace_sha256"]
    tasks=defaultdict(dict)
    singles=defaultdict(dict)
    confusions=defaultdict(Counter)
    overlap_masks=Counter()
    reject=[]
    for line in text.splitlines():
        fields=line.split("\t")
        tag,f,p=fields[:3]
        f=int(f)
        if f not in keep:
            continue
        if tag=="C":
            i=int(fields[3])
            chars=run.CHARS[i]
            preds=json.loads(fields[4])
            cat="digit" if i<10 else "symbol" if i<20 else "blank"
            for a,y in zip(run.ARMS,preds):
                run.bump(singles[cat],a,[1,int(y==i),int(y>=0 and y!=i),int(y<0)])
            if i>=10:
                confusions[chars][str(preds[2])]+=1
            if i<10 and preds[2]<0:
                reject.append([f,int(p),i,float(fields[6]),float(fields[7])])
            if i<20 and not int(fields[8]):
                overlap_masks[chars]+=1
        elif tag=="T":
            _,_,_,case,role,i,a,history,counts,foreign=fields
            v=json.loads(counts)
            items=[1,*v[:11],v[9]-v[0],int(v[2]>v[5]),1-v[8],int(foreign)>0,int(foreign)]
            bucket=run.ROLES[int(role)-1] if case=="normal" else case
            run.bump(tasks[bucket],a,items)
    print(json.dumps({"control_overlap_digits":overlap,"fully_identical_alpha_blocks":full_equal,
                      "retained":keep,"retained_fonts":[names[i] for i in keep],
                      "same_replay_sha256":r["trace_sha256"],
                      "tasks":tasks,"singles":singles,"gate_non_digits":confusions,
                      "gate_reject_digits":reject,"invalid_nonblank":overlap_masks},
                     separators=(",",":"),sort_keys=True))


if __name__=="__main__":
    main()
