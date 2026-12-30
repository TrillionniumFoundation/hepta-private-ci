"""Real V9 joint-selector domain check and full readback of the 36 dynamic rows."""
from pathlib import Path
from hashlib import sha256
from time import monotonic_ns
import sys,json
if __package__:
    from . import hia_joint as h, hia_joint_logic as b
else:
    import hia_joint as h, hia_joint_logic as b
l=b.l
need=l.need
HERE=Path(__file__).resolve().parent


def run(vm,folder):
    pins,plan,_=h.g.e.ancestor.pins(vm)
    parent=h.g.e.b.e.physical(folder)
    graph=h.graph(parent,plan)
    core=h.v.verify_program(graph)
    t0=monotonic_ns()
    outputs=[]
    steps=[]
    for op in range(3):
        for current in range(13):
            r=h.f.execute(core,"domain"+str(op),[current])
            outputs.append(r["values"])
            steps.append(r["steps"])
    elapsed=monotonic_ns()-t0
    oracle,expected=b.summary(plan)
    need(outputs==expected,"joint masks, switches and all coordinate merges")
    trace=[]
    checks=[]
    def step(live,op,expected=None):
        a=h.f.execute(core,"step",live+(expected or live)+[op])
        checks.append(a["steps"])
        return a["values"]
    def readback(live):
        a=h.f.execute(core,"batch",live[1:]+[e for j in range(946,982) for e in [j]+[982]*7])
        table=h.g.e.np.array(a["values"],dtype="<i8").reshape(36,64)[:,:60]
        need(h.g.e.np.array_equal(table,h.g.e.b.b.extra(live[1:])),"dynamic table")
        return dict(sha256=h.g.e.fp(table),ticks=a["steps"])
    for start in ([0,0,0],[4,4,1],[10,4,1],[12,12,12],[3,0,4]):
        live=[0]+start
        path=[live]
        first=readback(live)
        for op in (0,1,2):
            code,*state=step(live,op)
            vote=outputs[13*op+live[1+op]][0]
            wanted=live.copy()
            wanted[1+op]=vote
            changed=int(wanted!=live)
            wanted[0]+=changed
            need(code==changed and state==wanted,"direct transition")
            path.append(state)
            live=state
        trace.append(dict(path=path,initial=first,final=readback(live)))
    for live,want,op,code in [([1,3,0,4],[0,3,0,4],0,3),([1,3,0,4],[1,3,0,3],0,3),
                              ([65536,3,0,4],[65536,3,0,4],0,5)]:
        need(step(live,op,want)==[code]+live,"version guard")
    traps=[]
    for bad in (-1,13):
        try:
            h.f.execute(core,"domain0",[bad])
        except Exception as exc:
            need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"out of range")
            traps.append(bad)
        else:
            raise ValueError("missing trap")
    source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
            ("hia_joint.py","hia_joint_logic.py","hia_joint_eval.py")}
    return dict(schema="hia.joint.v1",source=pins,code=source,core=h.f.identity(core),
                size=len(core.canonical_bytes),blocks=sum(len(x["blocks"]) for x in graph["functions"]),
                domains=dict(calls=len(outputs),merges=len(outputs)*169,masks=len(outputs)*13*8,
                    ticks=sum(steps),peak=max(steps),elapsed_ns=elapsed,output=l.fp(outputs)),
                direct=dict(calls=len(checks),ticks=sum(checks),peak=max(checks),traps=traps,trace=trace),
                summary=oracle,physical_trunk_rerun=False,production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
