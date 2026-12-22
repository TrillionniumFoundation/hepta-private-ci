import json,pathlib,hashlib,stat,os
from fractions import Fraction
ROOT=pathlib.Path("/private/tmp/hepta-p15-interval-sse-d01ae8c518bc-v1/delivery-v1/p15-interval-sse-qualified-v1")
OUT=pathlib.Path("/private/tmp/hepta-p15-interval-result-independent-review-d01ae8c518bc-v1")
if OUT.exists():raise RuntimeError("independent review output already exists")
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw(rel):return (ROOT/rel).read_bytes()
def js(rel):return json.loads(raw(rel))
def fq(q):
    n,d=int(q["numerator"]),int(q["denominator"])
    if d<=0:raise RuntimeError("nonpositive saved denominator")
    return Fraction(n,d)
checks=[]
def ck(name,condition):
    checks.append({"name":name,"ok":bool(condition)})
    if not condition:raise RuntimeError(name)
manifest_raw=raw("PACKAGE_MANIFEST.json")
ck("fixed complete package manifest",sha(manifest_raw)=="0d858a051a160702cbd3004218f53a76d7175b7592e8b834e291c124832d0fb7")
man=json.loads(manifest_raw)
ck("203 logical files / 202 nonself entries",man["file_count_including_self"]==203 and len(man["files"])==202 and man["self_excluded"] is True)
source_rows=[]
paths=[]
for item in man["files"]:
    rel=item["path"];p=pathlib.PurePosixPath(rel)
    ck("safe package member "+rel,not p.is_absolute() and ".." not in p.parts)
    fp=ROOT/rel;st=fp.lstat();b=fp.read_bytes()
    ck("member identity "+rel,stat.S_ISREG(st.st_mode) and not fp.is_symlink() and len(b)==item["bytes"] and sha(b)==item["sha256"] and blob(b)==item["git_blob"] and oct(stat.S_IMODE(st.st_mode))==item["mode"])
    paths.append(rel);source_rows.append({"path":str(fp),"relative_path":rel,"bytes":len(b),"sha256":sha(b),"git_blob":blob(b),"host_mode":oct(stat.S_IMODE(st.st_mode))})
ck("no duplicate package members",len(set(paths))==202)
actual=sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file())
ck("complete actual regular file roster",actual==sorted(paths+["PACKAGE_MANIFEST.json"]))
source_rows.append({"path":str(ROOT/"PACKAGE_MANIFEST.json"),"relative_path":"PACKAGE_MANIFEST.json","bytes":len(manifest_raw),"sha256":sha(manifest_raw),"git_blob":blob(manifest_raw),"host_mode":oct(stat.S_IMODE((ROOT/"PACKAGE_MANIFEST.json").stat().st_mode))})
inputs=js("input-bundle-v1/INPUT_MANIFEST.json")
ck("46 retained members plus input manifest",len(inputs["files"])==46 and inputs["cells"]==[4,5,6,7] and inputs["masks"]==[0,1,2,3] and inputs["selected_masks"]==[3,3,2,3] and inputs["columns"]==23 and inputs["rows_per_cell"]==2560)
original_sources=[]
prior_manifests=[]
prior_manifest_observations=[]
for p in inputs["original_package_manifests"]:
    pp=pathlib.Path(p["path"])
    try:
        b=pp.read_bytes()
    except FileNotFoundError as err:
        prior_manifests.append((pp.parent,None,p))
        prior_manifest_observations.append({"manifest":p,"direct_original_readback":"unavailable_ENOENT","error":str(err)})
    else:
        ck("available original prior manifest "+p["package"],len(b)==p["bytes"] and sha(b)==p["sha256"])
        prior_manifests.append((pp.parent,json.loads(b),p))
        prior_manifest_observations.append({"manifest":p,"direct_original_readback":"identical"})
for item in inputs["files"]:
    a=raw("input-bundle-v1/"+item["path"]);sp=pathlib.Path(item["source"])
    ck("retained input identity "+item["path"],len(a)==item["bytes"] and sha(a)==item["sha256"])
    possible=[]
    for prefix,pm,pin in prior_manifests:
        try: rel=str(sp.relative_to(prefix))
        except ValueError: continue
        possible.append((len(str(prefix)),rel,pm,pin))
    ck("source names declared prior package "+item["path"],bool(possible))
    _,rel,pm,pin=max(possible,key=lambda x:x[0])
    original_manifest_match=None
    if pm is not None:
        matching=[x for x in pm["files"] if x["path"]==rel]
        ck("available prior original manifest membership "+item["path"],len(matching)==1)
        entry=matching[0]
        ck("available prior original manifest agrees "+item["path"],entry["bytes"]==len(a) and entry["sha256"]==sha(a))
        original_manifest_match=True
    observation={"relative_input":item["path"],"original_source":str(sp),"bytes":len(a),"sha256":sha(a),"retained_input_manifest_matches":True,"direct_original_manifest_match":original_manifest_match,"prior_manifest":pin}
    try:
        b=sp.read_bytes()
    except FileNotFoundError as err:
        observation.update({"direct_original_readback":"unavailable_ENOENT","error":str(err)})
    else:
        ck("direct original input bytes reused "+item["path"],a==b)
        observation["direct_original_readback"]="identical"
    original_sources.append(observation)
q=js("execution/qualification-v1/RESULT.json")
c=js("execution/qualification-v1/checker-output/RESULT.json")
n=js("execution/qualification-v1/native-output/RESULT.json")
s=js("summary/WIDTH_AND_MARGIN_SUMMARY_V1.json")
old=js("input-bundle-v1/reference/ORIGINAL_EXACT_RESULT.json")
comp=js("compile-and-binding/build-v1-codegen1/RESULT.json")
binding=js("compile-and-binding/qualification-binding-v1/BINDING.json")
ck("actual success scopes",q["status"]=="SUCCEEDED" and c["status"]=="QUALIFIED_FIXED_SSE_INTERVALS" and n["status"]=="COMPLETE_INTERVAL_BOUNDS" and comp["status"]=="SUCCEEDED")
ck("320 individually true uniquely named saved checks",len(c["checks"])==320 and len({x["name"] for x in c["checks"]})==320 and all(x["ok"] is True for x in c["checks"]))
ck("coverage and postcheck completed",c["coverage_gate_reached"] is True and c["post_identity_rechecks_completed"] is True and c["structural_error"] is None)
ck("fixed face roster complete",[(x["cell"],x["mask"]) for x in c["faces"]]==[(i,j) for i in [4,5,6,7] for j in range(4)])
face_rows=[]
for item in c["faces"]:
    cell,mask=item["cell"],item["mask"]
    rel="execution/qualification-v1/checker-output/cell_%d/mask_%d.json"%(cell,mask)
    f=js(rel);prior=js("input-bundle-v1/reference/exact/cell_%d/mask_%d.json"%(cell,mask))
    sf=next(x for x in s["faces"] if (x["cell"],x["mask"])==(cell,mask))
    ck("saved prior exact SSE unchanged %d/%d"%(cell,mask),f["prior_SSE_exact"]==prior["SSE_actual_exact"])
    ck("same actual coefficient identity %d/%d"%(cell,mask),f["actual_coefficient_sha256"]==prior["actual_coefficient_sha256"]==sha(raw("input-bundle-v1/coefficients/cell_%d/mask_%d.f64le"%(cell,mask))))
    ck("same feasibility class %d/%d"%(cell,mask),f["gain_feasible"]==prior["gain_feasible_exact"]==item["gain_feasible"]==sf["gain_feasible"])
    lo,hi,exact=fq(f["lower_exact"]),fq(f["upper_exact"]),fq(f["prior_SSE_exact"])
    ck("saved scalar enclosure %d/%d"%(cell,mask),lo<=exact<=hi and lo>=0 and item["enclosed"] is True and f["encloses_prior_exact_SSE"] is True)
    ck("saved scalar width and slack identities %d/%d"%(cell,mask),hi-lo==fq(f["interval_width_exact"]) and exact-lo==fq(f["lower_slack_exact"]) and hi-exact==fq(f["upper_slack_exact"]))
    ck("summary face fields %d/%d"%(cell,mask),all(sf[k]==f[k] for k in ["lower_exact","upper_exact","interval_width_exact","encloses_prior_exact_SSE","gain_feasible"]) and sf["source"]["sha256"]==sha(raw(rel)))
    face_rows.append({"cell":cell,"mask":mask,"enclosed":True,"gain_feasible":f["gain_feasible"],"saved_width_decimal":sf["interval_width_decimal"],"saved_scalar_comparison_only":True,"prior_sse_recomputed":False})
selected_rows=[]
for cell,mask in zip([4,5,6,7],[3,3,2,3]):
    rel="execution/qualification-v1/checker-output/cell_%d/SELECTED_BOUND.json"%cell
    f=js(rel);prior=js("input-bundle-v1/reference/exact/cell_%d/SELECTION.json"%cell)
    face=js("execution/qualification-v1/checker-output/cell_%d/mask_%d.json"%(cell,mask));ss=next(x for x in s["selected"] if x["cell"]==cell)
    ck("selected identity and no reselection %d"%cell,f["selected_mask"]==prior["selected_mask"]==mask and f["actual_coefficient_sha256"]==prior["selected_coefficient_sha256"]==face["actual_coefficient_sha256"] and f["selection_repeated"] is False)
    ck("prior lower and selected upper retained %d"%cell,f["old_unconstrained_lower_exact"]==prior["old_unconstrained_lower"] and f["selected_interval_upper_exact"]==face["upper_exact"] and face["gain_feasible"] is True)
    margin=fq(f["old_unconstrained_lower_exact"])-fq(f["selected_interval_upper_exact"])
    ck("strict saved scalar margin %d"%cell,margin>0 and margin==fq(f["strict_interval_margin_exact"]) and f["strict_interval_bound"] is True)
    ck("summary selected fields %d"%cell,all(ss[k]==f[k] for k in ["old_unconstrained_lower_exact","selected_interval_upper_exact","selected_mask","strict_interval_bound","strict_interval_margin_exact"]) and ss["source"]["sha256"]==sha(raw(rel)))
    selected_rows.append({"cell":cell,"mask":mask,"strict":True,"saved_margin_decimal":ss["strict_interval_margin_decimal"],"old_lower_recomputed":False})
counts={"input_row_values":245760,"input_coefficients":368,"cells_started":4,"cells_completed":4,"faces_started":16,"faces_completed":16,"residual_rows_completed":40960,"point_products":942080,"square_products":81920,"endpoint_adds":1966080,"endpoint_subtracts":81920,"next_down_calls":2007040,"next_up_calls":2007040,"zero_crossing_rows":0,"fp_environment_reads":10,"fp_probe_operations":4,"output_bound_values":32}
ck("all native counts exact across saved records",n["counts"]==counts==c["native_saved_counts"]==q["native_actual_saved_outcome"]["counts"]==q["byte_and_ieee_records"]["actual_counts"]==s["native_counts"])
ck("all source/runtime before-after records equal",q["precheck"]==q["postcheck"] and comp["precheck"]==comp["postcheck"])
ck("one core/checker and no models/solves/targets",q["core_calls_attempted"]==q["checker_calls_attempted"]==1 and all(q[x]==0 for x in ["new_mask_selections","new_model_calls","new_solver_calls","new_target_calls"]) and all(n[x]==0 for x in ["model_calls","solver_calls","target_calls","exact_oracle_calls"]) and all(c[x]==0 for x in ["new_exact_moment_evaluations","new_mask_selections","new_model_calls","new_solver_calls","new_targets"]))
ck("one compile no numerical calls",comp["compiler_calls_attempted"]==1 and all(comp[x]==0 for x in ["new_checker_execute_calls","new_interval_core_calls","new_model_calls","new_solver_calls"]))
ck("actual compiled ELF reused",binding["elf"]==comp["elf"]==q["precheck"]["native_runtime"]["elf"] and binding["compile_result"]["sha256"]==sha(raw("compile-and-binding/build-v1-codegen1/RESULT.json")) and q["compile_binding_sha256"]==sha(raw("compile-and-binding/qualification-binding-v1/BINDING.json")))
ck("native report references match bytes",q["native_actual_saved_outcome"]["pin"]["sha256"]==s["native_result"]["sha256"]==sha(raw("execution/qualification-v1/native-output/RESULT.json")))
ck("checker report references match bytes",q["checker_actual_saved_outcome"]["pin"]["sha256"]==s["checker_result"]["sha256"]==sha(raw("execution/qualification-v1/checker-output/RESULT.json")))
ck("summary cost fields unchanged",s["core_stage"]==q["core_stage"] and s["checker_stage"]==q["exact_reference_checker_stage"] and s["parent_work"]==q["parent_work"] and s["actual_resources_before_final_control"]==q["actual_resources_before_final_control"])
ck("saved direct child receipts unchanged",q["core_stage"]==js("execution/qualification-v1/interval_core.PROCESS_RESULT.json") and q["exact_reference_checker_stage"]==js("execution/qualification-v1/exact_reference_checker.PROCESS_RESULT.json"))
ck("successful direct process receipts",all(x["exit_code"]==0 and not x["timed_out"] and x["control_failure"] is None and x["logs_complete"] for x in q["stages"]+comp["stages"]))
ck("ten saved fp snapshots agree",n["fp_observations"]==q["byte_and_ieee_records"]["fp_observations"] and len(n["fp_observations"])==10)
nativefiles=[p for p in paths if p.startswith("execution/qualification-v1/native-output/")]
checkerfiles=[p for p in paths if p.startswith("execution/qualification-v1/checker-output/")]
ck("34 native and21 checker files",len(nativefiles)==34 and len(checkerfiles)==21)
oldq=js("input-bundle-v1/reference/ORIGINAL_QR_QUALIFICATION.json")
oldstage=next(x for x in oldq["stages"] if x["name"]=="exact-checker")
authority_paths=[p for p in paths if p.startswith("execution/authority-v1/")]
summary={"schema":"interval-result-independent-saved-record-readback-v1","status":"PASS","scope":"Existing byte identities and saved JSON scalar consistency only; no interval/core/checker/oracle/model/solver execution and no SSE reconstruction from rows or moments. Missing older source paths are recorded, never restored or counted as directly read.","package_regular_files_verified":203,"package_manifest_sha256":sha(manifest_raw),"retained_input_members_verified":46,"available_prior_manifest_input_relations_verified":sum(x["direct_original_manifest_match"] is True for x in original_sources),"direct_original_inputs_identical":sum(x["direct_original_readback"]=="identical" for x in original_sources),"direct_original_inputs_unavailable":[x for x in original_sources if x["direct_original_readback"]!="identical"],"original_prior_manifests_verified":sum(x["direct_original_readback"]=="identical" for x in prior_manifest_observations),"original_prior_manifest_observations":prior_manifest_observations,"record_checks":checks,"record_checks_count":len(checks),"faces":face_rows,"selected":selected_rows,"saved_checks":{"count":320,"all_true":True,"unique_names":320},"actual_native_counts":counts,"actual_checker_counts":c["actual_counts_before_result"],"cost":{"core":q["core_stage"],"checker":q["exact_reference_checker_stage"],"parent_work":q["parent_work"],"q_managed":q["actual_resources_before_final_control"],"native_instant_wall_seconds":n["wall_seconds"],"checker_internal_cpu_before_result":c["cpu_seconds_before_result"],"checker_internal_wall_before_result":c["wall_seconds_before_result"],"compile":comp["compiler_stage"],"compile_managed":comp["actual_resources_before_final_control"],"prior_broader_exact_checker":oldstage},"authority_paths":authority_paths,"original_exact_result_status":old.get("status"),"original_exact_result_top_keys":list(old),"new_numerical_program_calls":0,"new_sse_reconstruction_from_rows_or_moments":0,"new_lower_bound_computation":0,"source_unchanged":True}
OUT.mkdir(mode=0o700)
def save(name,obj):
    b=(json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode()
    fd=os.open(str(OUT/name),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {"path":str(OUT/name),"bytes":len(b),"sha256":sha(b)}
r1=save("SAVED_RECORD_READBACK.json",summary)
r2=save("SOURCE_MAP.json",{"schema":"interval-result-review-source-map-v1","source_root":str(ROOT),"sources":source_rows,"original_input_relations":original_sources,"scope":"Verified byte identities; application code not imported or executed."})
print(json.dumps({"status":"PASS","checks":len(checks),"package_files":203,"saved320":True,"faces":face_rows,"selected":selected_rows,"files":[r1,r2],"authority_paths":authority_paths},ensure_ascii=False,indent=2))
