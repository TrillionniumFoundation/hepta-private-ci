"""Synthetic host replay in new interpreters. Requires the separate dry-run directory."""
from pathlib import Path
from copy import deepcopy
import json,os,random,subprocess,sys
from lineage_source import check,digest,wire
from reg124_freeze import data,rows,ids,GEN
from reg125_cold import restore,verify


def trial(path):
    v=rows()
    actions,proof,refs=restore(None,v)
    check(data("reg124_frozen")["simulated"] is True)
    rng=random.Random(128)
    b=dict(input=digest(v),frozen=digest(refs),positions=digest([ids(g,"b") for g in GEN]),
           labels=["".join(str(rng.randrange(2)) for _ in ids(g,"b")) for g in GEN])
    with Path("reg125_b.json").open("xb") as out:
        out.write(wire(b))
    def call(action,use):
        raw=subprocess.check_output([sys.executable,"-B","reg125_cold.py",action,*([path] if use else [])])
        doc=json.loads(raw)
        check(wire(doc)==raw)
        return doc
    sel=call("select",True)
    check(sel==call("select",False))
    with Path("reg125_selection.json").open("xb") as out:
        out.write(wire(sel))
    c=call("cold",True)
    check(c==call("cold",False))
    changed=0
    for g in GEN:
        for key in ("carry","reset_rate","uniform","batch_vote","full_lr"):
            for pos in range(5):
                wrong=deepcopy(sel)
                info=wrong["path"][g-1][key]
                info[pos]="0"*64 if pos==4 else info[pos]+1
                try:
                    verify(v,actions,wrong,b)
                except ValueError:
                    changed+=1
                else:
                    raise ValueError("invalid decision survived")
    check(changed==200)
    return dict(simulated=True,proof=proof,sel=digest(sel),cold=digest(c),rejected=changed,
                versions=[d["carry"] for d in c["versions"]])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(trial(sys.argv[1])))
