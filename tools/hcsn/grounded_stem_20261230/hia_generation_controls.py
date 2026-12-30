"""Independent process. Exhaust every profile/operation/current-value pair on the real immutable VM."""
from pathlib import Path
from time import monotonic_ns
from hashlib import sha256
import sys,json
if __package__:
    from . import hia_generation as g, hia_generation_logic as l
else:
    import hia_generation as g, hia_generation_logic as l

HERE=Path(__file__).resolve().parent


def compile_core(vm,folder):
    pins,plan,ref=g.e.ancestor.pins(vm)
    parent=g.e.b.e.physical(folder)
    program=g.graph(parent,plan)
    core=g.v.verify_program(program)
    return pins,plan,parent,program,core


def controls(vm,folder):
    pins,plan,parent,program,core=compile_core(vm,folder)
    start=monotonic_ns()
    def execute(live,request):
        return g.transition(core,"advance",live,request)
    grid,ticks=l.grid(plan,execute)
    elapsed=monotonic_ns()-start
    live=[21,10,4,1]
    base=live+[2,0]+g.counts(plan,2,0)
    cases=[]
    def case(state,kind,request,expected):
        answer=g.transition(core,kind,state,request)
        a=answer.copy()
        a.pop("ticks")
        l.need(a==l.judge(plan,state,kind,request) and a["status"]==expected and a["state"]==state,"fail closed")
        cases.append(dict(kind=kind,status=expected,output=l.fp(answer)))
    case(live,"advance",base,"veto")
    case(live,"advance",base[:1]+[9]+base[2:],"stale")
    case(live,"advance",[20]+base[1:],"stale")
    case(live,"advance",base[:4]+[0]+base[5:],"mismatch")
    case(live,"advance",base[:5]+[1]+base[6:],"mismatch")
    for pos in (0,1,2,38,39,52,77):
        changed=base.copy()
        changed[pos+6]+=1
        case(live,"advance",changed,"mismatch")
    full=[65536]+live[1:]
    case(full,"advance",full+[0,0]+g.counts(plan,0,0),"cap")
    case(full,"restore",full+[0]*8,"cap")
    case(live,"restore",live+live+live,"target")
    case(live,"restore",live+[22,1,2,3]*2,"target")
    case(live,"restore",live+[1,1,1,1]+[1,1,0,1],"target")
    case(live,"restore",live+[1,10,4,1]*2,"fixed")
    case(live,"restore",[20]+live[1:]+[0]*8,"stale")
    traps=[]
    for pos,bad in [(0,-1),(1,13),(4,65537),(7,-1),(8,6),(9,3),(10,65537),(-1,-1)]:
        data=live+base
        data[pos]=bad
        try:
            g.transition(core,"advance",data[:4],data[4:])
        except Exception as exc:
            l.need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"bounds")
            traps.append([pos,bad])
        else:
            raise ValueError("trap missing")
    return dict(schema="hia.generation.controls.v1",source=pins,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                       ("hia_generation.py","hia_generation_controls.py","hia_generation_logic.py")},
                core=g.f.identity(core),size=len(core.canonical_bytes),
                graph={fn["name"]:[len(fn["blocks"]),len(fn["params"]),len(fn["returns"])]
                     for fn in program["functions"]},grid=grid,ticks_sum=sum(ticks),ticks_max=max(ticks),
                ticks_min=min(ticks),elapsed_ns=elapsed,negative=cases,traps=traps)


if __name__=="__main__":
    print(json.dumps(controls(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
