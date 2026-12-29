"""Compose the two pinned experiment sources in a fresh libtest and execute only the segmented-span case twice in consecutive processes."""
from pathlib import Path
import json,runpy,sys,hashlib
P=Path(__file__).resolve().parent
MODE="--span"
SPAN="temporal_trace_span"
MODS=["temporal_trace_v2","relaxation","temporal_trace_precise","temporal_trace_anchored",SPAN]
NAMES=["q102_single_span_and_split_reopen"]
TARGET=[SPAN+"::tests::"+n for n in NAMES]
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,label):
    if not ok:raise ValueError(label)
def append(lib):
    return lib+b"".join(("\npub mod "+m+";\n").encode() for m in MODS)
def inspect():
    c=(P/"span_plan.json").read_bytes()
    plan=json.loads(c)
    require(plan["selection"]==TARGET and plan["modules"]==MODS,"fixed registration")
    cfg={}
    projected={}
    for mode,digest,key in [("anchored","8498878198da93fc6dcf3176c79e512cc15a02373a7b5d8d3088ab71b0786767","c308a07ed87eb5a5fd5f020d9be981bab9ff60eca42e4adfd8efdfdc7334f58d"),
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
    projected[SPAN]=(P/(SPAN+".rs")).read_bytes()
    require({k:sha(v) for k,v in projected.items()}==plan["extra"],"combined module pins")
    return plan,cfg,projected,sha(c)
def configure(d,plan,cfg):
    for api,obj in cfg.values():api["configure"](d,obj)
    d["EXT"][SPAN]=(plan["extra"][SPAN],NAMES)
    d["MODES"][MODE]=MODS
def artifacts(folder):
    blobs={}
    pins={}
    for case in ("0","1"):
        for sign in ("-1","1"):
            for key,size in [("middle4",357),("last4",357),("middle5",343),("last5",343)]:
                path=folder/(case+"_"+sign)/key
                data=path.read_bytes()
                pin=path.with_suffix(".pin").read_bytes()
                require(len(data)==size and len(pin)==32 and pin==data[-32:] and data[:5]==b"HTE"+key[-1].encode()+b"\x01","checkpoint wire and pin")
                name=path.relative_to(folder).as_posix()
                blobs[name]=data
                pins[name+".pin"]=pin
    require(len(set(pins.values()))==16,"independent checkpoint identities")
    files={**blobs,**pins}
    require(set(files)=={f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()},"fixed file list")
    manifest="".join(k+" "+sha(files[k])+"\n" for k in sorted(files)).encode()
    return dict(checkpoints=len(blobs),payload_bytes=sum(map(len,blobs.values())),pins=len(pins),
                pin_bytes=sum(map(len,pins.values())),manifest_sha256=sha(manifest))
def execute():
    plan,cfg,proj,digest=inspect()
    e=runpy.run_path(str(P/"extend.py"))
    d=e["d"]
    configure(d,plan,cfg)
    def inner(state,params):
        state.update(mode=MODE,selected=TARGET,span_plan=digest)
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
        require(state[d["B"]]["inputs"]==113,"project files")
        listing=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
        state["listing"]["count"]=len(listing.splitlines())
        state["listing"]["baseline"]=d["check_listing"](listing,d["tests"](MODS),TARGET)
        require(sha(listing)==plan["listing"] and len(listing.splitlines())==341,"joint enrollment")
        ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
        require(not ignored,"zero ignored")
        folder=Path("/tmp/span386")
        require(not folder.exists(),"fresh staging")
        for label in ["writer","test"]:
            raw=d["run"](state,label,[str(image),"--exact","--test-threads=1","--format","pretty",*TARGET],30,root)
            state[label]["passed"]=d["passed"](raw,TARGET,340)
            state[label]["stdout"]=raw.decode()
            state[label]["artifacts"]=artifacts(folder)
            require(sha(image.read_bytes())==state[d["B"]]["image"][1],"same executable")
        require(state["writer"]["artifacts"]==state["test"]["artifacts"],"inputs preserved")
        state["complete"]=True
    if sys.argv[1:]!=["inner"]:require(len(sys.argv)==4 and sys.argv[3]==MODE,"append --span")
    files=["span.py","span_plan.json","anchored.py","anchored_plan.json","precise.py","precise_plan.json"]
    e["main"](inner,"span.py",files+[k+".rs" for k in MODS])
def verify(path):
    plan,cfg,projected,digest=inspect()
    v=runpy.run_path(str(P/"verify.py"))
    d=v["d"]
    configure(d,plan,cfg)
    state=json.loads(path.read_bytes())
    require(state["mode"]==MODE and state["launcher"]==sha((P/"span.py").read_bytes()),"combined run")
    require(state["span_plan"]==digest and state["extra"]==plan["extra"],"plan binding")
    require(state["compiled_source"]==plan["compiled_source"] and state["lib_blob"]==plan["lib_blob"],"tree")
    require(state["listing"]["stdout_sha"]==plan["listing"] and state["listing"]["count"]==341,"all registered")
    base=P/"base.json"
    require(sha(base.read_bytes())=="d5ffc3ca76a1b79b34880ad6c38264dbbcfc9c03c698e4ba37e01adf80eb29ab","base")
    prev=json.loads(base.read_bytes())
    require(state["preflight"]==prev["preflight"],"retained artifacts")
    for k in ("inputs_sha","inputs","argv_sha","image"):
        require(state[d["A"]][k]==prev[d["A"]][k],"infer build")
    v["calculate"]([base])
    results=v["calculate"]([path])
    require(results["runs"][0]["passed"]==1 and results["runs"][0]["filtered"]==340,"span-reader only")
    writer=state["writer"]
    raw=writer["stdout"].encode()
    require(writer["rc"]==0 and writer["elapsed_ns"]>0 and len(raw)==writer["stdout_bytes"] and sha(raw)==writer["stdout_sha"],"writer transcript")
    require(d["passed"](raw,TARGET,340)==writer["passed"]==state["test"]["passed"],"two executions of one key")
    files=writer["artifacts"]
    require(files==state["test"]["artifacts"] and len(files["manifest_sha256"])==64,"preserved checkpoint and pin manifest")
    require((files["checkpoints"],files["payload_bytes"],files["pins"],files["pin_bytes"])==(16,5600,16,512),"exact bytes")
    results.update(selected=TARGET,plan=digest,processes=["write","cold"],distinct_keys=1,artifacts=files)
    print(json.dumps(results,indent=2,sort_keys=True))
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:verify(Path(sys.argv[2]))
    else:execute()
