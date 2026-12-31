"""After the first prediction freeze only. No answer field, no text rewriting."""
from pathlib import Path
from collections import Counter
import re,json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import lock,fields,paths,verified,pack,display,sha,need,PAGE,BITS,BRIDGE,LAYER
from quantity_chain.scope import Complete
from quantity_chain.binding import normal,locate,parse
from quantity_chain.page import Reject

def diagnose(work,panel,seal):
    private,area=paths(work)
    meta=json.loads(verified(private/"panel.json",panel))
    receipt=json.loads(verified(area/"first/SEALED.json",seal))
    need(meta["plan"]==lock(work)==receipt["plan"])
    need(receipt["pages"]==[BITS,BRIDGE,PAGE] and receipt["readout"]==LAYER)
    need(meta["questions"]==receipt["questions"])
    qs=json.loads(verified(area/"heldout.json",receipt["questions"]))
    links=json.loads(verified(private/"mapping.json",meta["mapping"]))
    model=Complete(*fields(work))
    expect={"strict":[],"bridge":[]}
    stats={}
    for q,r in zip(qs,links,strict=True):
        y,reason,tree=model.prove(q)
        v=model.cell.trace(q)
        expect["strict"].append(y)
        expect["bridge"].append(v[0])
        flag="no_anchor"
        try:
            s=normal(q)
            k=locate(s)
            if k is not None:
                flag="complete_syntax" if parse(s,k) else "no_program"
        except Reject as problem:flag=str(problem)
        groups=["all_candidates","numeric" if r["numeric"] else "other"]
        if r["scope"]:groups.append("anchor")
        for group in groups:
            z=stats.setdefault(group,{k:Counter() for k in ("command","command_state","bridge_state","aggregate")})
            z["command"][flag]+=1
            z["command_state"][reason]+=1
            z["bridge_state"][v[3]]+=1
            f=z["aggregate"]
            f["n"]+=1
            f["saw_bridge_route"]+=int(bool(v[1]))
            f["surface_number"]+=int(bool(re.search("[0-9]",q)))
            f["surface_tex"]+=int(bool(re.search(r"\\[a-z]+|\$",q)))
            f["surface_image"]+=int(bool(re.search(r"<img|如图|如圖|见图|下图|图中|如下图",q)))
            f["surface_symbol"]+=int(bool(re.search(r"[+\-*×÷=/^≤≥<>]",q)))
    for name,values in expect.items():
        need(sha(pack(values))==receipt["runs"][name]["digest"])
    return dict(sealed=seal,groups=stats,replay=list(expect),labels_used=False,
                post_prediction_diagnostic=True,rewritten=0)

if __name__=="__main__":
    _,w,panel,seal=sys.argv
    sys.stdout.buffer.write(display(diagnose(Path(w).resolve(),panel,seal)))
