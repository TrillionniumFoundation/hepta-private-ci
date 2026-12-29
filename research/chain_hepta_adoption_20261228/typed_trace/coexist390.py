"""Attach the pinned HTE5 experiment to the genuine P389 V2 snapshot, without P367."""
from pathlib import Path
import hashlib,json,runpy,sys
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
PLAN="4fd2d15c4808c9a2ded94a60c20f50b16917183c18b259fce9b43e31e9198dd8"
for name,pin in [("upstream389.py","676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42"),("coexist_plan.json",PLAN)]:
    require(sha((P/name).read_bytes())==pin,"locked experiment")
u=runpy.run_path(str(P/"upstream389.py"))
d,e,B=u["d"],u["e"],u["B"]
info=json.loads((P/"coexist_plan.json").read_bytes())
require(info["base"]==u["plan"]["compiled_source"],"native tree")
C="temporal_trace_coexist"
MODS=["relaxation","temporal_trace_anchored",C]
def inputs():
    files={k:(P/(k+".rs")).read_bytes() for k in MODS}
    r=files["relaxation"]
    require(sha(r)=="689e9392f7453bda51fa0a21ae8c5fd8fcb4f1e16cf37a6c5752fef471696dbd","relaxation file")
    files["relaxation"]=r.partition(b"fn main() {")[0]
    require({k:sha(b) for k,b in files.items()}==info["inserted"],"two kernels and test")
    return files
def append(lib):
    return lib+b"".join(("\n"+("#[cfg(test)]\n" if k==C else "pub ")+"mod "+k+";\n").encode() for k in MODS)
def inner(state,params):
    ws,deps=u["setup"](state,params)
    root=ws/B
    src=root/"src"
    lib=src/"lib.rs"
    data=inputs()
    for k,b in data.items():
        f=src/(k+".rs")
        require(not f.exists(),"extension path")
        f.write_bytes(b)
    lib.write_bytes(append(lib.read_bytes()))
    state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),coexist_plan=PLAN,
                 extra={k:sha(b) for k,b in data.items()})
    require(state["compiled_source"]==info["tree"] and state["lib_blob"]==info["lib"],"augmented tree")
    image=d["build"](state,ws,B,deps)
    require(state[B]["inputs"]==117,"114 upstream + 3 experiment inputs")
    raw=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
    keys=u["labels"](raw)
    state["listing"]["count"]=len(keys)
    require(sha(raw)==info["registration"] and len(keys)==350,"predeclared list")
    selected=info["selected"]
    core=keys-set(selected["coexist"]+selected["anchored"])
    u["check_names"](core,u["plan"]["labels"]["current"])
    ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
    require(not ignored,"no ignored tests")
    state["groups"]={}
    for label in ["coexist","anchored","temporal","history"]:
        u["single"](state,root,image,label,selected[label],len(keys))
    state["complete"]=all(q["complete"] for q in state["groups"].values())
def verify(path):
    state=u["audit"](path,"coexist390.py")
    inputs()
    require(state["coexist_plan"]==PLAN and state["extra"]==info["inserted"],"source inputs")
    require(state["compiled_source"]==info["tree"] and state["lib_blob"]==info["lib"],"source identification")
    require(state[B]["inputs"]==117,"compiled input count")
    row=state["listing"]
    require(row["count"]==info["registered"] and row["stdout_sha"]==info["registration"] and row["stdout_bytes"]==info["listing_bytes"],"complete names")
    groups=u["recount"](state,info["selected"],row["count"])
    pure=P/"native389.json"
    prior=u["verify"](pure)
    require(prior["tree"]==info["base"],"same pure projection")
    for k in ("temporal","history"):
        require(info["selected"][k]==u["plan"]["selected"][k],"overlap with upstream")
    r=json.loads((P/"anchored.json").read_bytes())
    require(sha((P/"anchored.json").read_bytes())==json.loads((P/"anchored_output.json").read_bytes())["runs"][0]["receipt"],"earlier HTE5 receipt")
    require(r["complete"] and d["passed"](r["test"]["stdout"].encode(),info["selected"]["anchored"],332)==r["test"]["passed"],"four earlier HTE5 keys")
    for k in MODS[:2]:require(r["extra"][k]==state["extra"][k],"same two files as HTE5")
    count=sum(groups.values())
    return dict(upstream=prior["commit"],upstream_tree=prior["tree"],tree=info["tree"],inserted=info["inserted"],
                registered=row["count"],groups=groups,passed=count,unexecuted=row["count"]-count,
                distinct_new=groups["coexist"],repeated=count-groups["coexist"],
                inputs=[state[d["A"]]["inputs"],state[B]["inputs"]],image=state[B]["image"],
                native=prior["receipt"],receipt=sha(path.read_bytes()),plan=PLAN)
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    else:e["main"](inner,"coexist390.py",u["SUPPORT"]+["coexist390.py","coexist_plan.json"]+[k+".rs" for k in MODS])
