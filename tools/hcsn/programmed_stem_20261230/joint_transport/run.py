"""CPU-only transport and counterexample replay. Does not train or update a model."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from coordinates import inputs,physical,name,sha,require

def run(work,source):
    M,T=inputs(work,source)
    from experiment import changed,clock
    layout,P,C,r=physical(work)
    def id_for(tag):
        return name(manifest=sha((D.parent/"joint_export/TEN.json").read_bytes()),
                    flags=tag,vocabulary="+lane0..27,-lane0..27",
                    order="128*source+query",observation="signed bits after reset",
                    reset="b=a=0.5; source then query 0.35 unless tag overrides",
                    target=("paired ten_linked signs" if tag.startswith("signed pair linked clock ") else
                            "two-worlds centered synthetic" if tag=="two-worlds-rule" else "paired ten_parent signs"))
    out=dict(physical=r,
        semantic=changed(M,T,P["parent"],P["linked"],id_for),
        dynamics=clock(M,T,layout,P["linked"],C["linked"],
           lambda z:id_for("signed pair linked clock "+z)))
    from recode import evaluate
    out["centered"]=evaluate(work,layout,C,P,r)
    return out

if __name__=="__main__":
    _,workspace,upstream=sys.argv
    print(json.dumps(run(Path(workspace).resolve(),Path(upstream).resolve()),
                     sort_keys=True,indent=2,allow_nan=False))
