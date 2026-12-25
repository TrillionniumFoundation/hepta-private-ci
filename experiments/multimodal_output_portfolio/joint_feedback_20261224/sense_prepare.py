"""Offline staging only. Labels and group identities are absent from the execution inputs."""
from pathlib import Path
import os
import time
import json

from grid_stream import panels
from demand_plans import prepare,Compressed,reconstruct,read,check_sources,digest,dump,CUTOFF,torch,np,require


def stage(code,train,raw,folder):
    folder.mkdir(mode=0o700)
    space=code["Finer"].__init__.__globals__
    old=space["Tree"]
    space["Tree"]=Compressed
    try:
        p=code["Finer"](reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    finally:
        space["Tree"]=old
    x=p.features[p.tree.groups[-1]].numpy().copy()
    extra=(2*(x[:,2,12]>0)+(x[:,2,13]>0)).astype(np.uint8)
    x[:,2,12:14]=0.
    require(x.shape==(len(raw),4,15) and x.min()>=-1 and x.max()<=1 and
            np.array_equal(x.astype(np.int8),x),"free fields")
    for t in range(4):
        (folder/f"t{t}").write_bytes(x[:,t].astype(np.int8).tobytes())
    (folder/"paid").write_bytes(extra.tobytes())
    return dict(n=len(raw),files={k.name:digest(k)for k in folder.iterdir()}),p.start,p.scale


def run(root,home):
    start=time.monotonic()
    inputs=home/"free"
    inputs.mkdir(mode=0o700)
    weights=root/"demand-weights.pt"
    code,train,_=prepare()
    plan=read("demand-plans.json")
    check_sources(plan)
    report={}
    first=None
    for key,(x,g) in panels(root).items():
        report[key],s,sc=stage(code,train,x,inputs/key)
        if first is None:
            first=s,sc
        require(torch.equal(first[0],s) and torch.equal(first[1],sc),"normalization")
    # Copy only the active weights, normalization and policy bits.
    table={k:dict(pay=v["optional"]["pay"],send=v["optional"]["send"])for k,v in plan["plans"].items()}
    packed=dict(codes=plan["codes"],plans=table,weights=digest(weights),start=s.tolist(),
                scale=sc.tolist(),panels=report)
    dump(inputs/"index.json",packed)
    (inputs/"weights.pt").write_bytes(weights.read_bytes())
    require(digest(inputs/"weights.pt")==read("demand-training.json")["checkpoint"],"weights")
    print("panels",len(report),round(time.monotonic()-start,3),flush=True)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]),Path(os.environ["SENSE_HOME"]))
