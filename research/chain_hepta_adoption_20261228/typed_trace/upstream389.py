"""Bind the ten upstream source objects to the original P366 isolated build. Never load a research kernel."""
from pathlib import Path
import gzip,hashlib,json,re,runpy,sys
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,label):
    if not ok:raise ValueError(label)
PLAN="8d178f32aeb7104b8b20e037bbcb77f94ba9bad56f98e5ac41d21a53cdf44fcf"
PINS={"driver.py":"ec0d77c5186fe7a4e270f1a6c617a4af8d6fe142c1cbdb2151cc21977c3faa37",
      "extend.py":"edfd4d55b0841d1991987d7bc6e88eb2720c8aaa56a1ad367771a1baba4dee6c",
      "pre.py":"1ac1d1508b82c49b73b7a5ff32b4c482f991f5ee140672a56cc57bba2b24c7c0",
      "plan.json":"6d4e2d0f82106c2173178be3ff0b5c3d894cd149f461ac05f6d54bdc9df9fd28",
      "upstream_plan.json":PLAN}
for f,h in PINS.items():require(sha((P/f).read_bytes())==h,"fixed support "+f)
plan=json.loads((P/"upstream_plan.json").read_bytes())
e=runpy.run_path(str(P/"extend.py"))
d=e["d"]
B,A=d["B"],d["A"]
SUPPORT=["upstream389.py","upstream_plan.json","upstream389.gz"]
def load_delta():
    raw=gzip.decompress((P/"upstream389.gz").read_bytes())
    require(sha(raw)==plan["payload_sha256"],"private payload")
    data={k:v.encode() for k,v in json.loads(raw).items()}
    require(set(data)==set(plan["files"]) and len(data)==10,"upstream scope")
    for k,v in data.items():
        spec=plan["files"][k]
        require(re.fullmatch("[a-z0-9_]+[.]rs",k) and sha(v)==spec["sha256"] and d["gitid"]("blob",v)==spec["blob"] and len(v)==spec["size"],"upstream file")
    return data
def setup(state,params):
    ws,deps=e["setup"](state,params)
    require(state["after"]==plan["original"] and not state["extra"],"prior libraries")
    src=ws/B/"src"
    require(d["tree"](src)==plan["original"][B],"old projection")
    data=load_delta()
    for k,b in data.items():
        p=src/k
        old=d["gitid"]("blob",p.read_bytes()) if p.exists() else None
        require(old==plan["files"][k]["before"],"predecessor blob")
        p.write_bytes(b)
    observed={k:d["gitid"]("blob",(src/k).read_bytes()) for k in data}
    require(observed=={k:v["blob"] for k,v in plan["files"].items()},"ten installed files")
    current=d["tree"](src)
    require(current==plan["compiled_source"],"latest neuron tree")
    state.update(upstream=plan["commit"],upstream_plan=PLAN,upstream_source=current,
                 upstream_lib=observed["lib.rs"],upstream_files=observed)
    return ws,deps
def labels(raw):
    lines=raw.decode().splitlines()
    require(all(q.endswith(": test") for q in lines) and lines==sorted(set(lines)),"ordered libtest keys")
    keys={q[:-6] for q in lines}
    require(len(keys)==len(lines),"unique keys")
    return keys
def check_names(keys,record):
    data="".join(k+": test\n" for k in sorted(keys)).encode()
    plain="".join(k+"\n" for k in sorted(keys)).encode()
    require(dict(count=len(keys),sha256=sha(plain),listing_sha=sha(data),listing_bytes=len(data))==record,"complete registered sets")
def inspect_listing(raw):
    keys=labels(raw)
    new={k for k in keys if k.startswith(("temporal_trace_v2::tests::","cell_journal::tests::temporal::v2::"))}
    hist=set(plan["selected"]["history"])
    for k,x in (("current",keys),("intermediate",keys-hist),("original",keys-new),("added",new)):
        check_names(x,plan["labels"][k])
    chosen=[v for group in plan["selected"].values() for v in group]
    require(len(chosen)==len(set(chosen))==105 and set(chosen)<=keys,"reviewed tests")
    return keys
def single(state,root,image,name,selected,count):
    row=state["groups"][name]={}
    row["selected"]=selected
    try:
        out=d["run"](row,"test",[str(image),"--exact","--test-threads=1","--format","pretty",*selected],65,root)
        row["test"]["passed"]=d["passed"](out,selected,count-len(selected))
        row["test"]["stdout"]=out.decode()
        require(sha(image.read_bytes())==state[B]["image"][1],"unchanged executable")
        row["complete"]=True
    except Exception as error:
        row["complete"]=False
        e["failed"](row,error)
        if sha(image.read_bytes())!=state[B]["image"][1]:raise
def inner(state,params):
    ws,deps=setup(state,params)
    state["compiled_source"]=state["upstream_source"]
    state["lib_blob"]=state["upstream_lib"]
    image=d["build"](state,ws,B,deps)
    require(state[B]["inputs"]==114,"108 original + 6 new upstream inputs")
    root=ws/B
    raw=d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
    state["listing"]["count"]=len(raw.splitlines())
    keys=inspect_listing(raw)
    require(sha(raw)==plan["labels"]["current"]["listing_sha"],"observed roster")
    ignored=d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
    require(not ignored,"no ignored tests")
    state["groups"]={}
    for name in ("temporal","history","existing"):
        single(state,root,image,name,plan["selected"][name],len(keys))
    state["complete"]=all(r["complete"] for r in state["groups"].values())
def audit(path,script="upstream389.py"):
    base=P/"base.json"
    old=P/"ordinary.json"
    require(sha(base.read_bytes())=="d5ffc3ca76a1b79b34880ad6c38264dbbcfc9c03c698e4ba37e01adf80eb29ab","seven prior tests")
    require(sha(old.read_bytes())=="5d1357c03d18aa6d88f662662c3cc6843f4ea71508bde2b6b154c38dffc8916c","88 prior tests")
    previous=json.loads(base.read_bytes())
    ordinary=json.loads(old.read_bytes())
    q=previous["test"]
    z=ordinary["test"]
    for t in [q,z]:
        raw=t["stdout"].encode()
        require(sha(raw)==t["stdout_sha"] and len(raw)==t["stdout_bytes"] and t["rc"]==0,"previous outcome")
        require(t["passed"]==d["passed"](raw,t["passed"],329-len(t["passed"])),"old keys")
    require(sorted(q["passed"]+z["passed"])==plan["selected"]["existing"],"95 retained")
    state=json.loads(path.read_bytes())
    require(state["complete"] and state["sandbox"]["rc"]==0,"completed host test")
    require(state["launcher"]==sha((P/script).read_bytes()),"launcher")
    for k in ["preflight","lock_after","pre","plan","driver","version","after"]:
        require(state[k]==previous[k],"retained P366 inputs "+k)
    require(state["jobs"]==1 and state["nice"]>=15 and state["available_kib"]>16*1024**2 and state["tmp_free"]>=1024**3 and state["load"]<state["cpu"]*1.15,"bounded")
    require(state["upstream"]==plan["commit"] and state["upstream_plan"]==PLAN,"commit")
    require(state["upstream_source"]==plan["compiled_source"] and state["upstream_lib"]==plan["files"]["lib.rs"]["blob"],"projection")
    require(state["upstream_files"]=={k:v["blob"] for k,v in plan["files"].items()},"installed upstream objects")
    for k in ("inputs","inputs_sha","argv_sha","image"):
        require(state[A][k]==previous[A][k],"infer-core")
    require(state[B]["argv_sha"]==previous[B]["argv_sha"],"same neuron build command")
    for k in (A,B,"ignored","listing"):
        require(state[k]["rc"]==0 and state[k]["elapsed_ns"]>0,"successful step")
    require(state["ignored"]["stdout_bytes"]==0 and state["ignored"]["stdout_sha"]==sha(b""),"ignored")
    return state
def recount(state,selected,count):
    require(set(state["groups"])==set(selected),"all groups")
    result={}
    for k,x in selected.items():
        row=state["groups"][k]
        r=row["test"]
        raw=r["stdout"].encode()
        require(row["complete"] and r["rc"]==0 and r["elapsed_ns"]>0 and row["selected"]==x,"successful group")
        require(sha(raw)==r["stdout_sha"] and len(raw)==r["stdout_bytes"],"output")
        require(d["passed"](raw,x,count-len(x))==r["passed"],"passes")
        result[k]=len(x)
    require(sum(result.values())==len({s for x in selected.values() for s in x}),"no duplicate passes")
    return result
def verify(path):
    state=audit(path)
    require(not state["extra"] and state["compiled_source"]==state["upstream_source"] and state["lib_blob"]==state["upstream_lib"],"no experiments")
    require(state[B]["inputs"]==114,"sources")
    info=plan["labels"]["current"]
    l=state["listing"]
    require(l["count"]==info["count"] and l["stdout_sha"]==info["listing_sha"] and l["stdout_bytes"]==info["listing_bytes"],"library registry")
    count=info["count"]
    groups=recount(state,plan["selected"],count)
    return dict(commit=plan["commit"],tree=state["compiled_source"],installed_paths=len(state["upstream_files"]),
                original_projection=plan["original"],roster=info,previous_roster=plan["labels"]["original"],
                added=plan["labels"]["added"]["count"],inputs=[state[A]["inputs"],state[B]["inputs"]],
                image=state[B]["image"],groups=groups,passed=sum(groups.values()),unexecuted=count-sum(groups.values()),
                passed_upstream_additions=groups["temporal"]+groups["history"],original_not_replayed=329-groups["existing"],
                receipt=sha(path.read_bytes()),plan=PLAN)
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    else:e["main"](inner,"upstream389.py",SUPPORT)
