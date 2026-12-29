"""Compile the corrected upstream production rlib and replay the same six original integration keys."""
from pathlib import Path
from decimal import Decimal
import hashlib,json,re,runpy,sys
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
PINS={
"upstream389.py":"676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42",
"resupply.py":"6bef5002629069fd2f241ceb2258e1f3e3d08b3fb01cf5af75835193caf1796e",
"fixture_ids.json":"6e4fd0bcdbe4735491a08e8b70e5feaa1ab53460b5ce81a614c7d2d2bcf5610c"}
for f,pin in PINS.items():require(sha((P/f).read_bytes())==pin,"pinned support "+f)
u=runpy.run_path(str(P/"upstream389.py"))
s=runpy.run_path(str(P/"resupply.py"))
d,e,A,B=u["d"],u["e"],u["A"],u["B"]
SPARSE=["d543a528035bd7a0517c8bf9ba4855d29cd78ef3","fad946e088d52560142ed44edf08635c274686fc"]
def prepare(state,old,root):
    observed=[d["tree"](old/"tests"),d["tree"](old/"fixtures")]
    require(observed==SPARSE,"original sparse copy")
    raw=(P/"fixture_ids.json").read_bytes()
    table=s["manifest"](raw)
    state.update(sparse=observed,original_tests=e["OLD_TESTS"],current_tests=s["CURRENT"],
                 frozen_tree=e["FIXTURES"],manifest_sha=sha(raw))
    res=s["prepare"](old,P/"supplement",root,P/"hcsn_pen_phase.rs",table)
    state["prepared"]=res
    require(res["installed"]=="0cdb235a6dd5276790992014e6f80b822714b966","all exact inputs")
    require(res["sources"]==dict(p196=9,extra=14,restored=1),"unchanged physical source sets")
    require(all(v and v[0]==v[1] for v in res["available"].values()),"all retained fixtures present")
def inner(state,params):
    ws,deps=u["setup"](state,params)
    state.update(compiled_source=state["upstream_source"],lib_blob=state["upstream_lib"])
    prepare(state,Path("/orig")/B,ws/B)
    state[B]={}
    lib=e["build"](state[B],ws,"codex_hepta_neuron",{k:v for k,v in deps.items() if k!="pretty_assertions"},True)
    require(state[B]["build"]["inputs"]==54,"53 prior production inputs + V2")
    targets=state["targets"]={}
    for name in e["REG"]:
        row=targets[name]={"complete":False}
        try:e["one"](row,ws,name,dict(deps,codex_hepta_neuron=lib))
        except Exception as error:e["failed"](row,error)
    require(sha(lib.read_bytes())==state[B]["build"]["image"][1],"unchanged production library")
    require(d["tree"](ws/B/"src")==state["compiled_source"],"unchanged production sources")
    state["complete"]=all(t["complete"] for t in targets.values())
def normalize(lines):
    def one(line):
        if line.startswith("HCSN_TRAINED_PARITY "):
            record=json.loads(line.split(" ",1)[1],parse_float=Decimal)
            require(record.pop("seconds")>0,"measured elapsed")
            return record
        return line
    return [one(x) for x in lines]
def verify(path):
    for f,h in [("restored.json","913104b94233dfb1cba58e7ef777abefe0166c68894a26bd0c8bbd5c51a8232a"),
                ("verify_more.py","33f1f659b00d3de6dfdb13fdea0fb4a06800dd6146b65c5697af0839ed819d3d"),
                ("verify.py","55597a3fa63b677a96704a000e1e370121fecc249f0f786c6a0a5a91acc2697b"),
                ("units.py","432cbe9230230ef3733dfb6cc41f9f18591c01e98f598d1a06df877631b55bf2")]:
        require(sha((P/f).read_bytes())==h,"previous accepted inputs")
    v=runpy.run_path(str(P/"verify_more.py"))
    old_summary=v["calculate"]([P/f for f in ("base.json","ordinary.json","integration.json","restored.json")])
    older=json.loads((P/"restored.json").read_bytes())
    native=u["verify"](P/"native389.json")
    new=json.loads(path.read_bytes())
    require(new["complete"] and new["sandbox"]["rc"]==0 and not new["extra"],"native successful")
    require(new["launcher"]==sha((P/"replay392.py").read_bytes()),"launcher identity")
    require(new["jobs"]==1 and new["nice"]>=15 and new["load"]<1.15*new["cpu"] and new["available_kib"]>16*1024**2 and new["tmp_free"]>=1024**3,"bounded replay")
    for k in ["after","preflight","lock_after","pre","plan","driver","version","sparse","original_tests","current_tests","frozen_tree","manifest_sha","prepared"]:
        require(new[k]==older[k],"matched baseline "+k)
    for k in ["inputs","inputs_sha","argv_sha","image"]:
        require(new[A][k]==older[A][k],"recompiled core")
    require(new["upstream_plan"]==u["PLAN"] and new["upstream"]==native["commit"],"upstream identity")
    require(new["compiled_source"]==new["upstream_source"]==native["tree"],"same tree as upstream libtest")
    require(new["lib_blob"]==new["upstream_lib"]==u["plan"]["files"]["lib.rs"]["blob"],"production root")
    require(new["upstream_files"]=={k:v["blob"] for k,v in u["plan"]["files"].items()},"10 current objects")
    b=new[B]["build"]
    require(new[A]["rc"]==b["rc"]==0 and b["inputs"]==54 and b["image"]!=older[B]["build"]["image"],"new rlib")
    require(set(new["targets"])==set(e["REG"]),"four integration binaries")
    keys={}
    matches={}
    for name,(blob,n,listing,chosen) in e["REG"].items():
        r=new["targets"][name]
        before=older["targets"][name]
        require(r["complete"] and r["blob"]==blob and r["listed"]==n and r["listing"]["stdout_sha"]==listing,"registry")
        require(all(r[k]["rc"]==0 and r[k]["elapsed_ns"]>0 for k in ["build","listing","ignored","test"]),"phases")
        require(r["ignored"]["stdout_sha"]==sha(b"") and r["ignored"]["stdout_bytes"]==0,"ignored")
        for field in ["inputs","inputs_sha"]:require(r["build"][field]==before["build"][field],"same test and fixture inputs")
        raw=r["stdout"].encode()
        require(sha(raw)==r["test"]["stdout_sha"] and len(raw)==r["test"]["stdout_bytes"],"libtest transcript")
        require(r["passed"]==before["passed"]==d["passed"](raw,chosen,n-len(chosen)),"same passing keys")
        expected=[x for x in r["stdout"].splitlines() if x.startswith(("frozen raw rows=","held=48 ","HCSN_NATIVE_PARITY ","HCSN_TRAINED_PARITY "))]
        require(expected==r["aggregate"],"aggregate receipt")
        matches[name]=normalize(expected)==normalize(before["aggregate"])
        keys[name]=r["passed"]
    metric=v["metrics"](new["targets"])
    n=sum(v[1] for v in e["REG"].values())
    hits=sum(map(len,keys.values()))
    require((n,hits)==(16,6),"compiled and selected")
    total=native["passed"]+hits
    return dict(commit=native["commit"],tree=native["tree"],rlib=b["image"],production_inputs=b["inputs"],
                selected=keys,retained_six=hits,compiled_integrations=n,available_integrations=19,not_run_integrations=19-hits,
                combined=dict(library_passed=native["passed"],integration_passed=hits,distinct_passes=total,registered=363,not_run=363-total),
                aggregate_exact_except_timing=matches,metric_summary_unchanged=metric==old_summary["aggregate"],
                aggregate=metric,previous_development_receipt=sha((P/"restored.json").read_bytes()),
                native_receipt=native["receipt"],new_receipt=sha(path.read_bytes()))
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    else:e["main"](inner,"replay392.py",u["SUPPORT"]+["replay392.py","fixture_ids.json","resupply.py","hcsn_pen_phase.rs","supplement"])
