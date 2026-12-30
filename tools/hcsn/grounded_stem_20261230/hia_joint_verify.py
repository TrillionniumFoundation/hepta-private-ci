"""Pure Python finite-order audit. This does not execute HIA."""
from pathlib import Path
from hashlib import sha256
from itertools import product
from collections import deque
from copy import deepcopy
import json
if __package__:
    from . import hia_joint_logic as b, hia_generation_verify as g
else:
    import hia_joint_logic as b, hia_generation_verify as g

need=b.need
HERE=Path(__file__).resolve().parent


def explicit(rows):
    """Independent Kahn pass on all 2197 states rather than a product of scalar graphs."""
    states=list(product(range(13),repeat=3))
    predecessors=dict.fromkeys(states,0)
    depth=dict.fromkeys(states,0)
    def neighbors(state):
        for op,x in enumerate(state):
            for y in rows[op][x]:
                yield state[:op]+(y,)+state[op+1:]
    fixed=0
    for state in states:
        fixed+=int(not any(rows[j][x] for j,x in enumerate(state)))
        for successor in neighbors(state):
            predecessors[successor]+=1
    number=sum(predecessors.values())
    todo=deque(s for s in states if not predecessors[s])
    seen=0
    while todo:
        node=todo.popleft()
        seen+=1
        for target in neighbors(node):
            depth[target]=max(depth[target],depth[node]+1)
            predecessors[target]-=1
            if predecessors[target]==0:
                todo.append(target)
    return dict(transitions=number,fixed=fixed,longest=max(depth.values()) if seen==len(states) else None)


def reference(plan):
    summary,outputs=b.summary(plan)
    tables=[b.matrix(plan,op) for op in range(3)]
    for key,computed in summary["graphs"].items():
        rows=[]
        for table,_ in tables:
            def possible(i,v,flags):
                if key=="selected":
                    return {v[0]}-{i}
                if key=="switch":
                    return {v[k+1] for k in b.USABLE}-{i}
                return {j for j,mask in enumerate(flags) if mask[b.RULES.index(key)]}
            rows.append([possible(i,*pair) for i,pair in enumerate(table)])
        need(explicit(rows)=={k:computed[k] for k in ("fixed","transitions","longest")},"order")
    for op,(table,grid) in enumerate(tables):
        allowed=[j for j,mask in enumerate(table[0][1]) if mask[0]]
        axis=b.AXES.index(summary["conflicts"][op]["minimum_peer_block"][0])
        need(min(grid[0,j][axis] for j in allowed)==(8,3,3)[op],"zero obstruction")
        if op==1:
            pairs=[(i,j) for i,(v,flags) in enumerate(table) for j,mask in enumerate(flags) if mask[0]]
            need(len(pairs)==73 and all(sum(grid[p][k]>0 for p in pairs)==67 for k in (6,9)) and
                 all(grid[p][6]>0 or grid[p][9]>0 for p in pairs),"delete obstruction")
    return summary,outputs


def audit(d,source,summary,outputs):
    need(d["schema"]=="hia.joint.v1" and d["source"]==source and
         d["core"]=="ce53d0e6ae79aaafaa373ff11bc761c1fc519460587a7121a123c0b835968268" and
         d["size"]==2322897 and d["blocks"]==2026 and
         not any((d["device_actions"],d["production"],d["physical_trunk_rerun"])),"identity")
    need(d["code"]=={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
          ("hia_joint.py","hia_joint_eval.py","hia_joint_logic.py")},"source")
    cost=d["domains"]
    need(cost["calls"]==39 and cost["merges"]==6591 and cost["masks"]==4056 and
         cost["ticks"]==1466777 and cost["peak"]==37657 and cost["elapsed_ns"]>0 and
         cost["output"]==summary["domain_outputs"] and d["summary"]==summary,"domain")
    direct=d["direct"]
    need(direct["calls"]==18 and direct["traps"]==[-1,13] and
         direct["ticks"]==282322 and direct["peak"]==15724,"step")
    read_ticks=0
    for trial,initial in zip(direct["trace"],([0,0,0],[4,4,1],[10,4,1],[12,12,12],[3,0,4]),strict=True):
        live=[0]+initial
        expected=[live.copy()]
        for j in range(3):
            nxt=outputs[13*j+live[j+1]][0]
            live[0]+=int(nxt!=live[j+1])
            live[j+1]=nxt
            expected.append(live.copy())
        need(trial["path"]==expected and trial["initial"]["sha256"]==g.f.extra(initial)
             and trial["final"]["sha256"]==g.f.extra(live[1:]),"trace")
        read_ticks+=sum(trial[k]["ticks"] for k in ("initial","final"))
    need(read_ticks==425420,"batch")
    return {k:[a["transitions"],a["fixed"],a["longest"]] for k,a in summary["graphs"].items()}


if __name__=="__main__":
    prior=g.dependencies()
    manifest=g.HERE/"hia_generation.sha256"
    need(g.digest(manifest)=="7c6a021565253a1147cd6f6569aca6f55d87d9e0afcd7696ddb87e7a77e57c85","dependency")
    for line in manifest.read_text().splitlines():
        value,name=line.split()
        need(g.digest(g.HERE/name)==value,"file")
    plan=g.load(g.f.BASE/"bind_plan.json")
    summary,outputs=reference(plan)
    data=g.load(HERE/"hia_joint_results.json")
    print(json.dumps(audit(data,prior["origin"],summary,outputs),sort_keys=True))
    changes=[("core",),("domains","merges"),("summary","graphs","TPS","fixed"),
             ("summary","conflicts",1,"all_true_edges_blocked_by_main"),
             ("summary","violations",0,"net","true_harm"),("direct","trace",3,"final","sha256")]
    for keys in changes:
        altered=deepcopy(data)
        v=altered
        for k in keys[:-1]:
            v=v[k]
        v[keys[-1]]=None
        try:
            audit(altered,prior["origin"],summary,outputs)
        except ValueError:
            continue
        raise AssertionError("altered record accepted")
    print("altered records rejected",len(changes))
