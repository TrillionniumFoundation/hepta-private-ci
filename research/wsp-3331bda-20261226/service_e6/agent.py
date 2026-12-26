"""A simulation-only causal driver for the frozen mandatory-service policy."""
import sys
sys.dont_write_bytecode=True
from fractions import Fraction as F
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
if not __debug__:
    raise SystemExit("Keep assertions enabled")
RISK = Path(__file__).resolve().parent.parent / "risk_e6"
assert sha256((RISK/"oracle.py").read_bytes()).hexdigest() == (
    "d51c28fd46a1176db0c115a48a80023bc6cb5d9db07a2f54f0c338aa0516a5d8")
sys.path.insert(0,str(RISK))
from oracle import context, ex, OWN, build, bellman

# The threshold is chosen once on the development panel. No test outputs needed.
ETA = F(54500007,50000000)


def compile_plan(public):
    """Known public schedule, learned transition tables only, no future outcomes."""
    ex.CTX.validate_public(public)
    graph=build(public,OWN,policy=False)
    forced=bytes(4 if 2*graph.p[i]<=1 else 5 for i,c in graph.aug["keys"])
    actions,_=bellman(replace(graph,forced=forced),ETA,"fixed_terminal")
    assert set(actions)<={1,2,3,4,5}
    states=sorted(ex.ENUM(ex.CTX, public, True,5461).values(),key=lambda p:p["tick"])
    index={context.canonical(state): i for i,state in enumerate(states)}
    assert len(index)==len(states)==graph.law["n"]
    assert graph.binding==sha256(context.canonical(
        [states,graph.law["masks"],[(i,str(f)) for i,f in graph.aug["keys"]]]).encode()).hexdigest()
    return {(context.canonical(states[i]),fee):actions[n]
            for n,(i,fee) in enumerate(graph.aug["keys"])}


def stream(public):
    """Yield one action. Respond with None except when a completion is due."""
    p=json.loads(context.canonical(public))
    plan=compile_plan(p)
    state=ex.CTX.initial(p)
    fee=F(0)
    while True:
        a=plan[context.canonical(state),fee]
        if a not in (1,2,3,4,5) or not ex.CTX.legal(p,state)[a]:
            raise ValueError("invalid plan action")
        due=ex.CTX.due_request(p,state,a)
        event=yield dict(tick=state["tick"],action=a,due=due,terminal=a in (4,5))
        if due is None:
            if event is not None:
                raise ValueError("no observation due")
        else:
            if type(event) is not dict or type(event.get("observation_tick")) is not int or event["observation_tick"]!=due:
                raise ValueError("completion must match the requested observation tick")
            if set(event)=={"observation_tick","failure"}:
                if event["failure"] is not True:
                    raise ValueError("invalid failure")
            elif set(event)=={"observation_tick","observation"}:
                if type(event["observation"]) is not int or event["observation"] not in (0,1):
                    raise ValueError("observation must be an integer 0 or 1")
            else:
                raise ValueError("unexpected completion field")
        if a in (4,5):
            return
        after=ex.CTX.successor(p,state,a,event)
        fee+=F(after["charges"]-state["charges"])
        state=after
