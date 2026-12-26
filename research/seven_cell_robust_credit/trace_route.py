"""Place all counterfactual orders from the free channel alone. No training of C policies."""
from pathlib import Path
import json
import sys
from dialogue_credit import apply_tree
from stack_live import Stack
from trace_fit import readout
from trace_source import HERE,check,digest,dump,put,rows
from trace_state import Tree,features,OPTIONS,NARROW
from trace_text import predict

PRIOR="91cb3f7f2a9be0697aa3757bc8944a60ae5b69c4a66a309e0534e556e80cbb35"


def route(api,models,fit,free,out,*selection):
    out.mkdir(mode=0o700)
    prior=HERE/"trace_a.json"
    lock=json.loads(prior.read_bytes())
    check(digest(prior)==PRIOR and lock["supply"]==api.inventory["lock"],"frozen A")
    for k,v in lock["inputs"].items():
        check(digest(HERE/k)==v,"training source")
    file=fit/"trees.json"
    check(digest(file)==lock["policy"],"tree family")
    parameters=json.loads(file.read_bytes())
    trees=parameters["policies"]
    subjects=list(rows(free/"turns"))
    base,levels=predict(models,readout(),"free",subjects,[[]]*len(subjects))
    signals,activity=features(api,subjects,levels)
    check(activity["dimensions"]==lock["state"]["dimensions"],"readout ABI")
    eligible=[int(t[3]>0) for t in subjects]
    widths=[x[0] for x in signals["instant"]]
    def threshold(cut):
        return bytes(int(b and m<=cut) for b,m in zip(eligible,widths,strict=True))
    issued=dict(free=bytes(len(eligible)),full=bytes(eligible),margin=threshold(parameters["threshold"]))
    diagnostics={}
    for name in OPTIONS:
        tree=trees[name]
        x=signals[name]
        ref=apply_tree(tree,x)
        if name in NARROW:
            engine=Tree(api,tree)
            lower=None
            values=bytearray()
            diff=0
            for row,enabled,score in zip(x,eligible,ref,strict=True):
                q,order=engine.evaluate(row)
                if lower is None or abs(q)<lower:
                    lower=abs(q)
                diff+=int(order!=int(score>0))
                values.append(order*enabled)
            engine.verify()
            diagnostics[name]=dict(min_abs=lower,float_disagreements=diff)
            issued[name]=bytes(values)
        else:
            issued[name]=bytes(int(s>0)*b for b,s in zip(eligible,ref,strict=True))
    selected=None
    if selection:
        b,expected=selection
        check(digest(Path(b))==expected,"committed validation")
        record=json.loads(Path(b).read_bytes())
        selected=record["decision"]
        check(record["phase"]=="B" and selected["pick"] in ("instant","dual"),"locked switch")
        issued["Bmargin"]=threshold(selected["cut"])
        issued["chosen"]=issued[selected["pick"]]
    put(out/"base",b"".join(dump([i,g,w]) for i,(g,w) in enumerate(zip(base,widths,strict=True))))
    for arm,bits in issued.items():
        put(out/(arm+".bin"),bits)
    return dict(orders={k:digest(out/(k+".bin")) for k in issued},base=digest(out/"base"),free=digest(free/"turns"),
                state=activity,selection=selected,prior=PRIOR,diagnostics=diagnostics,code=digest(Path(__file__)))


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    try:
        print(json.dumps(route(api,*map(Path,sys.argv[2:6]),*sys.argv[6:]),sort_keys=True,indent=2))
    finally:
        api.close()
