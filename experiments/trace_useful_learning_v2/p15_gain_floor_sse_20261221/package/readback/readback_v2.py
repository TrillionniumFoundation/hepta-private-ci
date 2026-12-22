import hashlib,json,math,os,struct,sys,time
from pathlib import Path
from fractions import Fraction
BASE=Path("/home/qian-qi/hepta-p15-gain-floor-sse-d01ae8c518bc-v1")
SRC=BASE/"source-v1"; OUT=SRC/"execution-v1"; DST=BASE/"independent-readback-v2"
TEXT=sys.stdin.read() if False else None
started=time.monotonic()
expected_freeze="ffbd6eb795adfd6e905405b08edb0b6033e5eea5f5aada85861a6217d99823fe"
expected_manifest="bb64899b4984d1190203fa0e159a3ae32b5e9681435d2bcfbb99c842c7c1e2e3"
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p):
    assert not p.is_symlink() and p.is_file(),str(p)
    assert p.stat().st_nlink==1,str(p)
    return p.read_bytes()
def J(p): return json.loads(read(p))
def safe(rel):
    p=Path(rel); assert not p.is_absolute() and ".." not in p.parts and str(p)==rel
    return p
def frac(x): return Fraction(int(x["numerator"]),int(x["denominator"]))
checks=[]
def ck(name,ok): 
    checks.append({"name":name,"passed":bool(ok)})
    if not ok: raise AssertionError(name)
freeze_raw=read(SRC/"FREEZE.json"); ck("freeze_identity",sha(freeze_raw)==expected_freeze)
freeze=json.loads(freeze_raw)
for f in freeze["files"]:
    b=read(SRC/safe(f["path"])); ck("source:"+f["path"],len(b)==f["bytes"] and sha(b)==f["sha256"])
mf_raw=read(OUT/"FINAL_OUTPUT_MANIFEST.json"); ck("final_manifest_identity",sha(mf_raw)==expected_manifest)
mf=json.loads(mf_raw); ck("streams_closed",mf["all_child_streams_closed_before_manifest"] is True)
names=[f["path"] for f in mf["files"]]
ck("manifest_unique_paths",len(names)==len(set(names)))
actual=[]
for p in OUT.rglob("*"):
    ck("nonsymlink:"+str(p.relative_to(OUT)),not p.is_symlink())
    if p.is_file(): actual.append(str(p.relative_to(OUT)))
ck("exact_output_inventory",set(actual)==set(names)|{"FINAL_OUTPUT_MANIFEST.json"})
jsons={}; fraction_records=0; jsonl_records=0; raw_counts={}
def walk(x):
    global fraction_records
    if isinstance(x,dict):
        if isinstance(x.get("numerator"),str) and isinstance(x.get("denominator"),str):
            a=int(x["numerator"]); b=int(x["denominator"])
            if b<=0 or math.gcd(a,b)!=1: raise AssertionError("noncanonical fraction")
            fraction_records+=1
        for z in x.values(): walk(z)
    elif isinstance(x,list):
        for z in x: walk(z)
for f in mf["files"]:
    p=OUT/safe(f["path"]); b=read(p)
    ck("output:"+f["path"],len(b)==f["bytes"] and sha(b)==f["sha256"])
    if p.suffix==".json":
        x=json.loads(b); walk(x); jsons[f["path"]]=x
    elif p.suffix==".jsonl":
        for line in b.splitlines(): walk(json.loads(line)); jsonl_records+=1
    elif p.suffix==".f64le":
        ck("raw_alignment:"+f["path"],len(b)%8==0)
        vals=struct.unpack("<"+"d"*(len(b)//8),b)
        want=23 if p.name=="COEFFICIENTS.f64le" else 2560
        ck("raw_shape:"+f["path"],len(vals)==want)
        raw_counts[f["path"]]={"count":len(vals),"finite":sum(math.isfinite(v) for v in vals)}
sci=jsons["CHECKS.json"]
ck("science_check_count",len(sci["checks"])==sci["logical_count"])
ck("science_all_checks_passed",sci["failed"]==0 and all(x["passed"] is True for x in sci["checks"]))
ck("science_no_errors",jsons["ERRORS.json"]==[])
ck("before_after_inputs",jsons["INPUTS_BEFORE.json"]==jsons["INPUTS_AFTER.json"])
launch=jsons["LAUNCH_RESULT.json"]; report=jsons["REPORT.json"]
ck("complete_exit0",launch["process_exit_code"]==0 and launch["process_completed_with_intact_evidence"] and not launch["timed_out"] and report["status"]=="completed")
ck("all_faces_done",launch["all_16_faces_completed"] and report["face_attempts_started"]==16 and report["faces_fully_completed_by_counter"]==16)
counts=jsons["COUNTS.json"]
for k,v in counts["expected_complete_counts"].items(): ck("count:"+k,counts["counts"].get(k)==v)
floor=Fraction.from_float(1e-8)
summaries=[]
for c in report["cells_in_protocol_order"]:
    cell=c["cell"]; root="cell_"+str(cell)
    ck("cell_report_matches:"+str(cell),jsons[root+"/CELL_REPORT.json"]==c)
    oldL=frac(c["old_unconstrained_lower"]); oldU=frac(c["old_unconstrained_upper"])
    face_rows=[]
    for mask in range(4):
        pre=root+"/mask_"+str(mask)
        face=jsons[pre+"/FACE.json"]; r=jsons[pre+"/RATIONAL_SOLUTION.json"]; f=jsons[pre+"/FLOAT_CANDIDATE.json"]
        ck("face_status:"+pre,face["status"]=="complete")
        raw=read(OUT/pre/"COEFFICIENTS.f64le"); vals=struct.unpack("<23d",raw)
        ck("finite_coefficients:"+pre,all(math.isfinite(v) for v in vals))
        ck("coefficients_hex:"+pre,[v.hex() for v in vals]==f["coefficients_hex"])
        ck("coefficients_exact:"+pre,all(Fraction.from_float(v)==frac(z) for v,z in zip(vals,f["coefficients_exact"])))
        feasible=all(Fraction.from_float(vals[j])>=floor for j in (6,7))
        ck("gain_flag:"+pre,feasible==f["gain_feasible_exact"])
        U=frac(f["SSE_exact_direct"])
        ck("saved_moments_agree:"+pre,U==frac(f["SSE_exact_moments"]))
        ck("stored_strict_flag:"+pre,(feasible and U<oldL)==f["finite_binary64_upper_strictly_below_old_lower"])
        ck("rounding_gap:"+pre,U-frac(r["SSE"])==frac(f["rounding_sse_change"]))
        if r["kkt_exact"]:
            ck("stored_kkt_primal_dual:"+pre,r["primal_feasible"] and r["dual_feasible"])
            ck("stored_kkt_scalar_gap:"+pre,frac(r["SSE"])==frac(r["dual_expression"]) and all(frac(z)==0 for z in r["complement_products"]))
        face_rows.append({"mask":mask,"status":face["status"],"rational_primal_feasible":r["primal_feasible"],"rational_dual_feasible":r["dual_feasible"],"kkt_exact":r["kkt_exact"],"binary64_gain_feasible":feasible,"binary64_upper_display":float(U),"binary64_U_lt_oldL":feasible and U<oldL,"gain_values":[vals[6],vals[7]],"rounding_sse_change_display":float(frac(f["rounding_sse_change"]))})
    select=c["selected_binary64_mask"]; sf=jsons[root+"/mask_"+str(select)+"/FLOAT_CANDIDATE.json"]
    U=frac(sf["SSE_exact_direct"]); opt=frac(c["exact_real_minimum"])
    ck("selected_upper_matches:"+str(cell),U==frac(c["selected_binary64_upper"]))
    ck("selected_strict_exact:"+str(cell),U<oldL)
    ck("rational_optimum_bound:"+str(cell),opt<=U and opt==frac(c["best_exact_lower_bound"]))
    summaries.append({"cell":cell,"selected_mask":select,"exact_kkt_masks":c["exact_kkt_masks"],"old_lower":c["old_unconstrained_lower"],"old_upper":c["old_unconstrained_upper"],"actual_binary64_upper":c["selected_binary64_upper"],"rational_minimum":c["exact_real_minimum"],"oldL_minus_floatU":{"numerator":str((oldL-U).numerator),"denominator":str((oldL-U).denominator),"display":float(oldL-U)},"fractional_decrease_relative_to_old_lower_display":float((oldL-U)/oldL),"faces":face_rows})
result={"schema":"hepta.p15.gain-floor-sse.readback.v1","scientific_reexecution":False,"new_solver_calls":0,"new_matrix_products":0,"scope":"All frozen and output bytes read and verified; stored fractions, coefficient representations and scalar claims compared. No residual/SSE/normal-equation or solver recomputation; not an independent proof of source arithmetic.","source_freeze_sha256":expected_freeze,"source_files_including_freeze":len(freeze["files"])+1,"source_bytes_including_freeze":sum(f["bytes"] for f in freeze["files"])+len(freeze_raw),"final_manifest_sha256":expected_manifest,"output_files_including_manifest":len(actual),"output_bytes_including_manifest":sum((OUT/p).stat().st_size for p in actual),"output_json_files":len(jsons),"output_jsonl_records":jsonl_records,"canonical_fraction_records_parsed":fraction_records,"raw_arrays":raw_counts,"scientific_check_count":sci["logical_count"],"scientific_failed_checks":sci["failed"],"readback_check_count":len(checks),"readback_failed_checks":sum(not c["passed"] for c in checks),"elapsed_seconds_before_receipt":time.monotonic()-started,"cells":summaries}
DST.mkdir(exist_ok=False)
def put(n,x):
    b=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (DST/n).open("xb") as f:f.write(b)
    return {"path":str(DST/n),"bytes":len(b),"sha256":sha(b)}
pins=[put("READBACK_RESULT.json",result),put("READBACK_CHECKS.json",checks),put("CELL_SUMMARY.json",summaries)]
print(json.dumps({"pins":pins,"readback_check_count":result["readback_check_count"],"scientific_check_count":sci["logical_count"],"files":len(actual),"bytes":result["output_bytes_including_manifest"],"fraction_records":fraction_records,"cells":[{"cell":c["cell"],"mask":c["selected_mask"],"strict_reduction":c["fractional_decrease_relative_to_old_lower_display"],"faces":c["faces"]} for c in summaries]},allow_nan=False))
