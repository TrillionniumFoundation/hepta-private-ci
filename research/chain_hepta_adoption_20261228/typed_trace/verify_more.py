"""Recount the original P366 libtest plus two orthogonal ordinary replays, without Rust or fixture data."""
from decimal import Decimal as D
from pathlib import Path
import json,re,runpy,sys
P=Path(__file__).resolve().parent
base_api=runpy.run_path(str(P/"verify.py"))
u=runpy.run_path(str(P/"units.py"))
d,e,sha,require=(u[k] for k in ("d","e","sha","require"))
A,B=d["A"],d["B"]
def working(r,base,script):
    require(r["complete"] and r["sandbox"]["rc"]==0 and r["jobs"]==1 and r["nice"]>=15,"successful restricted run")
    require(r["load"]<1.15*r["cpu"] and r["available_kib"]>16*1024**2 and r["tmp_free"]>=1024**3,"admitted")
    require(r["launcher"]==sha((P/script).read_bytes()),"launcher")
    for k in ["preflight","lock_after","pre","plan","driver","version","compiled_source","lib_blob","after","extra"]:
        require(r[k]==base[k],k)
    for k in ["inputs","inputs_sha","image","argv_sha"]:require(r[A][k]==base[A][k],"infer-core")
    require(r[A]["rc"]==0,"rebuild")
def metrics(t):
    pen=t["hcsn_pen_phase"]["aggregate"]
    m=re.fullmatch(r"frozen raw rows=8 scalar max_logit_abs=([0-9.eE+-]+)",pen[0])
    require(len(pen)==1 and m and D(0)<=D(m[1])<=D("0.003"),"PEN")
    shadow=t["hcsn_shadow_readout"]["aggregate"]
    s=re.fullmatch(r"held=48 max_abs_py=([0-9.eE+-]+) rust_mse=([0-9.eE+-]+) base_mse=([0-9.eE+-]+)",shadow[0])
    require(len(shadow)==1 and s and D(0)<=D(s[1])<D("2e-15"),"shadow agreement")
    require(abs(D(s[2])-D("0.043619512098774745"))<D("1e-15") and abs(D(s[3])-D("0.026641954926823152"))<D("1e-15"),"shadow baseline")
    law=t["hcsn_qvi_golden"]["aggregate"]
    record=json.loads(law[0].removeprefix("HCSN_NATIVE_PARITY "),parse_float=D)
    errors=record["max_errors"]
    require(len(law)==1 and record["cases"]==7 and record["steps"]>0 and len(errors)==12,"golden")
    require(0<=min(errors)<=max(errors)<=record["tolerance"]==D("2e-11"),"per-step error")
    shape=(P/"qvi.json").read_bytes()
    require(sha(shape)=="2fa26aa96d3a373cbb6739f8e8b4cde4190463665912f6ecfc602433142d3c8d","QVI shape")
    geometry=json.loads(shape)
    batches=geometry["shape_batch_steps_bytes"]
    require(len(batches)==7 and all(16+8*b*(n*(448+5)+26)==size for b,n,size in batches),"framing")
    ticks=sum(b*n for b,n,_ in batches)
    require(ticks==record["steps"] and not geometry["official_test_used"] and not geometry["training_executed"],"export scope")
    sequences=sum(b for b,n,_ in batches)
    outputs=t["hcsn_qvi_trained_predictions"]["aggregate"]
    require(len(outputs)==2,"two QVI exports")
    qvi={}
    for line,(name,expected,top,rms) in zip(outputs,[("trained_raw",1135,"3e-5","4e-6"),("trained_anchored_folded",1357,"2e-4","3e-5")]):
        r=json.loads(line.removeprefix("HCSN_TRAINED_PARITY "),parse_float=D)
        require(r["model"]==name and r["examples"]==1495 and r["native_correct"]==r["torch_correct"]==expected,"frozen hits")
        require(r["precision"]=="native-f64-versus-retained-torch-f32" and r["argmax_disagreements"]==0,"argmax parity")
        require(0<=r["max_logit_error"]<=D(top) and 0<=r["rms_logit_error"]<=D(rms) and 0<=r["maximum_mass_error"]<D("1e-11"),"logit bounds")
        qvi[name]={k:str(v) if isinstance(v,D) else v for k,v in r.items() if k not in ["model","seconds"]}
    return dict(pen_rows=8,pen_max=m[1],shadow_rows=48,shadow_max=s[1],shadow_mse=s[2],baseline_mse=s[3],
                shadow_mse_minus_baseline=str(D(s[2])-D(s[3])),golden_cases=record["cases"],golden_steps=record["steps"],golden_max=str(max(errors)),golden_sequences=sequences,
                golden_bytes=sum(a[2] for a in batches),trace_and_output_scalars=ticks*448+sequences*26,qvi=qvi)
def fixtures(incomplete,restored):
    extra=runpy.run_path(str(P/"resupply.py"))
    raw=(P/"fixture_ids.json").read_bytes()
    table=extra["manifest"](raw)
    expect={k:v for k,v in table.items() if not k.endswith((".md","MANIFEST.json","TRAINED_EXPORT.json","plasticity_allocation_probe.rs"))}
    require(len(expect)==24 and sha(raw)==restored["manifest_sha"],"fixture manifest")
    check=restored["prepared"]
    require(check["installed"]==extra["project"](expect) and check["sources"]==dict(extra=14,p196=9,restored=1),"projection of exact declared sources")
    require(check["available"]=={"hcsn_pen_phase":[2,2],"hcsn_shadow_readout":[3,3],"hcsn_qvi_golden":[12,12],"hcsn_qvi_trained_predictions":[5,5]},"all declared fixtures")
    require(incomplete["complete"] is False and incomplete["detail"]=="fixture and upstream integration trees" and "targets" not in incomplete,"original stop")
    require(incomplete["launcher"]==sha((P/"extend.py").read_bytes()),"first attempt")
    require(incomplete["preflight"]==restored["preflight"] and incomplete["lock_after"]==restored["lock_after"],"same checkout")
    require([incomplete["original_tests"],incomplete["frozen_tree"]]==restored["sparse"],"original sparse trees")
    require(incomplete["original_tests"]!=restored["original_tests"] and incomplete["frozen_tree"]!=restored["frozen_tree"],"mismatch retained")
    return dict(first_attempt="stopped before test compilation",stock_projection_files=9,additional_files=14,restored_test=1,
                declared_includes=22,distinct_includes=20,after=check["installed"])
def calculate(paths):
    require(len(paths) in (2,4),"base ordinary [integration restored]")
    base_api["calculate"]([paths[0]])
    base,ordinary=(json.loads(f.read_bytes()) for f in paths[:2])
    working(ordinary,base,"units.py")
    for k in ["inputs","inputs_sha","argv_sha","image"]:require(ordinary[B][k]==base[B][k],"same libtest")
    require(ordinary["selection"]==sha(u["raw"]) and ordinary[B]["rc"]==0,"frozen plan")
    require(ordinary["listing"]["stdout_sha"]==base["listing"]["stdout_sha"]==d["plan"]["listing"],"all library keys")
    require(ordinary["ignored"]["stdout_sha"]==sha(b"") and ordinary["ignored"]["rc"]==ordinary["listing"]["rc"]==0,"no ignored")
    unit_n=d["plan"]["tests"]
    row=ordinary["test"]
    raw=row["stdout"].encode()
    require(sha(raw)==row["stdout_sha"] and len(raw)==row["stdout_bytes"] and row["rc"]==0,"unit output")
    selected=u["selected"]
    require(row["passed"]==d["passed"](raw,selected,unit_n-len(selected)),"ordinary pass set")
    union=sorted(set(row["passed"]+base["test"]["passed"]))
    require(len(union)==len(selected)+len(d["BASE"]),"unique production-tree units")
    stock={"compiled":unit_n,"first":len(d["BASE"]),"additional":len(selected),"unique_passed":len(union),
           "module_groups":len(set(k.split("::")[0] for k in union)),"other":unit_n-len(union),
           "image":ordinary[B]["image"],"earlier_selection_counts":u["units"]["source"]}
    if len(paths)==2:return stock
    incomplete,integration=(json.loads(f.read_bytes()) for f in paths[2:])
    working(integration,base,"resupply.py")
    recovery=fixtures(incomplete,integration)
    require(integration["current_tests"]=="dd2bd56b70ce83fdfe2a9b52c65a2321d21b5139","current tests")
    require(integration["original_tests"]==e["OLD_TESTS"] and integration["frozen_tree"]==e["FIXTURES"],"fixture tree")
    require(integration[B]["build"]["rc"]==0 and integration[B]["build"]["inputs"]==53,"ordinary rlib")
    hits=registered=0
    t=integration["targets"]
    require(set(t)==set(e["REG"]),"four selected integration targets")
    for name,(blob,n,listing,allowed) in e["REG"].items():
        r=t[name]
        require(r["complete"] and r["blob"]==blob and r["listed"]==n and r["listing"]["stdout_sha"]==listing,"test target")
        require(all(r[k]["rc"]==0 for k in ["build","listing","ignored","test"]) and r["ignored"]["stdout_sha"]==sha(b""),"steps")
        require(r["build"]["inputs"]==1+integration["prepared"]["available"][name][0],"compiled fixture inputs")
        raw=r["stdout"].encode()
        require(sha(raw)==r["test"]["stdout_sha"] and len(raw)==r["test"]["stdout_bytes"],"stdout")
        require(r["passed"]==d["passed"](raw,allowed,n-len(allowed)),"named outcomes")
        expected=[s for s in raw.decode().splitlines() if s.startswith(("frozen raw rows=","held=48 ","HCSN_NATIVE_PARITY ","HCSN_TRAINED_PARITY "))]
        require(expected==r["aggregate"],"per-target observations")
        registered+=n
        hits+=len(allowed)
    require((registered,hits)==(16,6),"integration scope")
    total=len(union)+hits
    return {"base_commit":d["plan"]["commit"],"receipts":[sha(f.read_bytes()) for f in paths],
        "stock_units":stock,"recovery":recovery,
        "integration":{"registered":19,"compiled":registered,"unique_passed":hits,"not_run":19-hits},
        "package":{"upstream_enrolled":unit_n+19,"here_passed":total,"not_run":unit_n+19-total},
        "excluded_research_extensions":True,"aggregate":metrics(t)}
if __name__=="__main__":print(json.dumps(calculate([Path(f) for f in sys.argv[1:]]),sort_keys=True,indent=2))
