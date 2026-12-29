"""Compose the two pinned experiment sources in a fresh libtest and execute only the cross-reader case."""
from pathlib import Path
import json,runpy,sys,hashlib
P=Path(__file__).resolve().parent
MODE="--cross"
CROSS="temporal_trace_cross"
MODS=["temporal_trace_v2","coefficient","temporal_trace_exponential","relaxation","temporal_trace_precise",CROSS]
NAMES=["persisted_hte3_view_and_separate_hte4_replay"]
TARGET=[CROSS+"::tests::"+n for n in NAMES]
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,label):
    if not ok:raise ValueError(label)
def append(lib):
    return lib+b"".join(("\npub mod "+m+";\n").encode() for m in MODS)
def inspect():
    c=(P/"cross_plan.json").read_bytes()
    plan=json.loads(c)
    require(plan["selection"]==TARGET and plan["modules"]==MODS,"fixed registration")
    cfg={}
    projected={}
    for mode,digest,key in [("exponential","b68fed675cdeca6dde947c32d3d847b585386a4f1b3e924e05d1945b6d90df98","53dca293e208d18cb22c32529321ba6685215ddcdb7515ea320d98b1aed90af9"),
                            ("precise","d7193d9dc750b8e69ae094cd524ceeb99ca0024e7a2c3fe8a24fc83f46ceab56","7a88ca2ef682048bd74bdcd8d8d59ce99b87a1a2f388441829bf360b44aa7835")]:
        src=P/(mode+".py")
        require(sha(src.read_bytes())==digest,"experiment launcher")
        api=runpy.run_path(str(src))
        obj,modules,certificate=api["inspect"]()
        require(certificate==key,"prior plan")
        cfg[mode]=(api,obj)
        for m,b in modules.items():
            require(projected.get(m,b)==b,"common original")
            projected[m]=b
    projected[CROSS]=(P/(CROSS+".rs")).read_bytes()
    require({k:sha(v) for k,v in projected.items()}==plan["extra"],"combined module pins")
    return plan,cfg,projected,sha(c)
def configure(d,plan,cfg):
    for api,obj in cfg.values():api["configure"](d,obj)
    d["EXT"][CROSS]=(plan["extra"][CROSS],NAMES)
    d["MODES"][MODE]=MODS
def execute():
    plan,cfg,proj,digest=inspect()
    e=runpy.run_path(str(P/"extend.py"))
    d=e["d"]
    configure(d,plan,cfg)
    def inner(state,params):
        state.update(mode=MODE,selected=TARGET,cross_plan=digest)
        ws,deps=e["setup"](state,params)
        root=ws/d["B"]
        lib=root/"src/lib.rs"
        for m,b in proj.items():
            dest=lib.parent/(m+".rs")
            require(not dest.exists(),"new module")
            dest.write_bytes(b)
        lib.write_bytes(append(lib.read_bytes()))
        state.update(compiled_source=d["tree"](lib.parent),lib_blob=d["gitid"]("blob",lib.read_bytes()),extra={m:sha(b) for m,b in proj.items()})
        for k in ("compiled_source","lib_blob"):require(state[k]==plan[k],"source projection")
        image=d["build"](state,ws,d["B"],deps)
        require(state[d["B"]]["inputs"]==114,"project files")
        listing=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
        state["listing"]["count"]=len(listing.splitlines())
        state["listing"]["baseline"]=d["check_listing"](listing,d["tests"](MODS),TARGET)
        require(sha(listing)==plan["listing"] and len(listing.splitlines())==340,"joint enrollment")
        ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
        require(not ignored,"zero ignored")
        raw=d["run"](state,"test",[str(image),"--exact","--test-threads=1","--format","pretty",*TARGET],30,root)
        state["test"]["passed"]=d["passed"](raw,TARGET,339)
        state["test"]["stdout"]=raw.decode()
        require(sha(image.read_bytes())==state[d["B"]]["image"][1],"same executable")
        state["complete"]=True
    if sys.argv[1:]!=["inner"]:require(len(sys.argv)==4 and sys.argv[3]==MODE,"append --cross")
    files=["cross.py","cross_plan.json","exponential.py","exponential_plan.json","precise.py","precise_plan.json"]
    e["main"](inner,"cross.py",files+[k+".rs" for k in MODS])
def verify(path):
    plan,cfg,projected,digest=inspect()
    v=runpy.run_path(str(P/"verify.py"))
    d=v["d"]
    configure(d,plan,cfg)
    state=json.loads(path.read_bytes())
    require(state["mode"]==MODE and state["launcher"]==sha((P/"cross.py").read_bytes()),"combined run")
    require(state["cross_plan"]==digest and state["extra"]==plan["extra"],"plan binding")
    require(state["compiled_source"]==plan["compiled_source"] and state["lib_blob"]==plan["lib_blob"],"tree")
    require(state["listing"]["stdout_sha"]==plan["listing"] and state["listing"]["count"]==340,"all registered")
    base=P/"base.json"
    require(sha(base.read_bytes())=="d5ffc3ca76a1b79b34880ad6c38264dbbcfc9c03c698e4ba37e01adf80eb29ab","base")
    prev=json.loads(base.read_bytes())
    require(state["preflight"]==prev["preflight"],"retained artifacts")
    for k in ("inputs_sha","inputs","argv_sha","image"):
        require(state[d["A"]][k]==prev[d["A"]][k],"infer build")
    v["calculate"]([base])
    results=v["calculate"]([path])
    require(results["runs"][0]["passed"]==1 and results["runs"][0]["filtered"]==339,"cross-reader only")
    results.update(selected=TARGET,plan=digest)
    print(json.dumps(results,indent=2,sort_keys=True))
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:verify(Path(sys.argv[2]))
    else:execute()
