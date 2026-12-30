"""Standard-library audit. Recompute scalar results and witnesses without executing the VM."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from importlib.util import find_spec
import sys,json
if __package__:
    from . import hia_turn_cases as c
else:
    import hia_turn_cases as c

HERE=Path(__file__).resolve().parent
need=c.need


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pulse(path,mode):
    state=[0,0,0]
    live=0
    def recalled():
        return (state[2]>=512 if mode=="single" else bool(live) if mode=="recent" else
                state[0]+state[1]>=1024)
    for u in map(int,path):
        if u or recalled():
            state=[(a*b+(16-a)*8192*u+8)//16 for a,b in zip((8,14,11),state,strict=True)]
            live=1
        else:
            state=[0,0,0]
            live=0
    memory=int(recalled())
    return dict(before=state,attached=memory,pending=memory,commit=int(memory and mode!="never"))


def reference():
    probes=list(c.boundaries())
    expected=[c.expected(row) for row in probes]
    for j in range(3):
        need(set(r[j] for r in probes)==set(range(8193)),"state extent")
    need(set(x+y for x,y,*_ in probes)==set(range(16385)) and len({tuple(r[4:]) for r in probes})==256,
         "gate extent")
    for r in expected:
        need(all(0<=x<=8192 for x in r[:6]) and r[6]==r[9],"range and never mode")
    need([min((8-(a*x+8)%16) for x in range(8193)) for a in (8,14,11)]==[0,-6,-7],"error minima")
    need([max((8-(a*x+8)%16) for x in range(8193)) for a in (8,14,11)]==[8,8,8],"error maxima")
    witnesses=c.shortest()
    suite=list(c.suite())
    need(len(suite)==1456 and sum(len(t) for _,_,t,_ in suite)==9584,"suite shape")
    return dict(inputs=c.fp(probes),outputs=c.fp(expected),suite=c.fp(suite),witnesses=witnesses)


def audit(source,r,a,b,z):
    need(a["schema"]=="hia.turn.controls.v1" and b["schema"]=="hia.turn.v1" and
         z["schema"]=="hia.turn.switch.v1","versions")
    pins=b["pins"]
    names={"turn_policy.py","turn_roles.py","turn_events.py","turn_clock.py","turn_role_physical.json",
           "hia_action.py","hia-vm-sources.sha256"}
    need(set(pins)==names and pins==a["pins"]==z["pins"]=={k:digest(source/k) for k in names},"frozen pins")
    need(pins["turn_policy.py"]=="98f00be3c451ae01e195b404d49d50ac2a4e7a78300ce9b8f9c547ceae22f8e8"
         and pins["hia_action.py"]=="89a39bb827b5b4c483d64ff25f4a1ef2849dc587cd33b543fb8e4a44dacffc0d",
         "reference identity")
    need(a["code"]=={k:digest(HERE/k) for k in ("hia_turn.py","hia_turn_cases.py","hia_turn_controls.py")}
         and b["code"]=={**a["code"],"hia_turn_eval.py":digest(HERE/"hia_turn_eval.py")}
         and z["source"]==digest(HERE/"hia_turn_switch.py"),"source")
    need(a["program"]["kernels"]==b["program"]["kernels"]=="a07fe8a9156e0089afd833faf5ae781469a07540079ee358284c692e21feb3b0"
         and a["program"]["identity"]=="60a7f60db536cd671f3d6b23e4007163a5cde99126ce87478f2d5ab92c6a9a68"
         and b["program"]["identity"]=="643f199ebc7aba32c7fd6f802890189cf0bff484f31fb56d04627b18813e7560","cores")
    need(a["rows"]==16640 and a["calls"]==260 and a["ticks"]==8188440 and a["peak"]==31494 and
         a["elapsed_ns"]>0 and len(a["traps"])==28 and all(a[k]==r[k] for k in ("inputs","outputs","witnesses")),
         "boundary results")
    need(b["rows"]==9584 and b["episodes"]==1456 and r["suite"]==b["suite"] and
         b["observed"]==b["reference"]=="33e0474124de58cf425a50fac26517bd5356be9dfc113fe26b4a15c29e8a0a19" and
         len(b["traps"])==9 and not any(b[k] for k in ("production","physical_trunk_rerun","device_actions","real_dialogues")),
         "turn results")
    cost=b["cost"]
    need(cost["calls"]==599 and cost["padding"]==0 and cost["ticks"]==10449555 and cost["peak"]==17445 and
         cost["elapsed_ns"]>0,"cost")
    stats=b["stats"]
    for i,mode in enumerate(c.MODES):
        v=stats["arms"][mode]
        need(v["episodes"]==364 and v["anchors"]+v["inactive"]==v["turns"]==2396 and
             v["commit"]==(62,60,66,0)[i] and v["final_commits"]==(54,52,58,0)[i] and
             v["fully_permitted"]==(62,60,66,64)[i],"commits")
        for path in c.PULSES:
            need(stats["pulse"][path][mode]==pulse(path,mode),"timing witness")
    need(stats["unequal_timing"]==dict(theta_single=6,theta_recent=4,single_recent=6),"mode comparison")
    need(z["episodes"]==28 and z["rows"]==140 and z["device_actions"]==z["real_dialogues"]==0,"diagnostics")
    need(z["variants"]["original"]["program"]==b["program"]["identity"] and
         len({x["program"] for x in z["variants"].values()})==3,"variants")
    for name,vals in dict(plain=(4,4,4),mixed_switch=(6,0,0),mixed_old=(4,4,0),topic_switch=(2,0,0),
                          topic_old=(2,2,0),negative=(0,0,0)).items():
        for where,value in zip(("original","switch","both"),vals,strict=True):
            row=z["variants"][where]["counts"][name]
            need(row["first"]==value and row["n"]==(10 if name=="negative" else vals[0])
                 and row["reconfirm"]+value==row["n"],"mixed service")
    return dict(turns=b["rows"],values=b["rows"]*23,scalar_rows=a["rows"],shortest=c.PULSES,
                guard_cases=z["episodes"])


if __name__=="__main__":
    if len(sys.argv)>1:
        source=Path(sys.argv[1])
    elif (HERE/"turn_policy.py").is_file():
        source=HERE
    else:
        source=Path(find_spec("turn_policy").origin).parent
    r=reference()
    docs=[json.loads((HERE/("hia_turn_"+k+".json")).read_bytes()) for k in ("controls","results","switch")]
    print(audit(source,r,*docs))
    routes=[(0,"outputs"),(0,"witnesses","rows",0,"denominator"),(1,"observed"),
            (1,"program","kernels"),(1,"stats","pulse","10000","theta","commit"),
            (1,"stats","arms","recent","commit"),(1,"cost","ticks"),
            (2,"variants","both","counts","mixed_old","first")]
    for path in routes:
        bad=deepcopy(docs)
        x=bad
        for key in path[:-1]:
            x=x[key]
        x[path[-1]]=None
        try:
            audit(source,r,*bad)
        except ValueError:
            continue
        raise AssertionError("modified record accepted")
    print("altered records rejected",len(routes))
