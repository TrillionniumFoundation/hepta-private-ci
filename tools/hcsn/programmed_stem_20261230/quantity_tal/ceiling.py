"""Post-seal, no-key reachability check. Holds text, parser and all solvers fixed."""
from pathlib import Path
from collections import Counter
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import lock,fields,paths,verified,pack,sha,display,need
from quantity_chain.scope import Complete
from quantity_bridge.routes import normalize,OPS
from quantity_bridge.model import repaired,route
from quantity_symbolic.exact import checked,Outside,need as domain
from quantity_symbolic.field import Bank

class Meter:
    def __init__(self,f):self.f=f;self.calls=0
    def step(self,*args):
        self.calls+=1
        return self.f.step(*args)

def candidates(q,bank):
    try:t=repaired(normalize(q),"guarded")
    except Outside:return None
    emitted=set()
    for op in OPS:
        try:
            z=checked(route(op,t,bank))
            domain(abs(z)<=10**12 and z.denominator<=10**6)
            emitted.add(str(z))
        except (ValueError,ArithmeticError,TypeError,KeyError,IndexError,RecursionError):pass
    return emitted

def estimate(w,panel,sealed):
    folder,area=paths(w)
    meta=json.loads(verified(folder/"panel.json",panel))
    pred=json.loads(verified(area/"first/SEALED.json",sealed))
    need(lock(w)==meta["plan"]==pred["plan"])
    q=json.loads(verified(area/"heldout.json",meta["questions"]))
    links=json.loads(verified(folder/"mapping.json",meta["mapping"]))
    symbol,bridge,chain=fields(w)
    model=Complete(symbol,bridge,chain)
    model.ops=Meter(model.ops)
    numeric=Bank(symbol)
    parent=json.loads(verified(area/"first/symbolic.json",pred["runs"]["symbolic"]["digest"]))
    bridge_out=json.loads(verified(area/"first/bridge.json",pred["runs"]["bridge"]["digest"]))
    groups={"all":Counter(),"numeric":Counter()}
    actual=[]
    for s,r,p,old in zip(q,links,parent,bridge_out,strict=True):
        before=model.ops.calls
        actual.append(model.answer(s))
        delta=model.ops.calls-before
        options=candidates(s,numeric)
        need(old is None or (options and old in options))
        for g in (["all","numeric"] if r["numeric"] else ["all"]):
            counts=groups[g]
            counts["n"]+=1
            counts["step_calls"]+=delta
            counts["touched"]+=int(delta>0)
            counts["normalized"]+=int(options is not None)
            counts["any_solver"]+=int(bool(options))
            counts["multiple_values"]+=int(bool(options) and len(options)>1)
            counts["active"]+=int(old is not None)
            counts["symbolic_or_any"]+=int(p is not None or bool(options))
    need(sha(pack(actual))==pred["runs"]["strict"]["digest"])
    return dict(post_prediction=True,page_edited=False,labels_read=False,operators=len(OPS),
                sealed=sealed,groups=groups,quarantined=meta["total"]-len(q))

if __name__=="__main__":
    _,w,panel,sealed=sys.argv
    sys.stdout.buffer.write(display(estimate(Path(w).resolve(),panel,sealed)))
