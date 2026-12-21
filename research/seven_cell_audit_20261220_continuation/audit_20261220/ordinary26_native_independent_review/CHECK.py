"""Independent retained-evidence review; no study imports, fit, native calls, or new panels."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,struct,sys,time
import numpy as np
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26")
STUDY=BASE/"regularization_v2_reproduction"
SRC=BASE/"ordinary26_hia_native"
BUILD=BASE/"ordinary26_native_build_v1"
EV=BASE/"ordinary26_native_evidence_v1"
OUT=BASE/"ordinary26_native_independent_review_v1"
START=time.perf_counter()
C=Counter();MAX=Counter()
def ok(value,label):
    if not value: raise AssertionError(label)
    C[label]+=1
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def arrays(p):
    with np.load(p,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def inventory(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob("*") if f.is_file()}
def frac(x):return F.from_float(float(x))
def pair(x):return [x.numerator,x.denominator]
def close(a,b,label,tol=3e-14):
    err=abs(float(a)-float(b));MAX[label]=max(MAX[label],err)
    ok(err<=tol,label)
def score(m,y):
    prob=np.exp(-np.logaddexp(0.,-m))
    return {"nll":float(np.mean(np.logaddexp(0.,-(2*y-1)*m))),
            "brier":float(np.mean((prob-y)**2)),
            "error":float(np.mean((m>0)!=y))}
def decode_trace_pair(before,after):
    ok(before["event"]=="before" and after["event"]=="after","trace_event_order")
    ok(before["call"]==after["call"] and before["label"]==after["label"],"trace_pair_identity")
    bb=[bytes.fromhex(x) for x in before["buffers_hex"]]
    aa=[bytes.fromhex(x) for x in after["buffers_hex"]]
    ok(before["guards_hex"]==after["guards_hex"],"guards_preserved")
    expected=[[ (bytes([0x91+i])*16).hex(),(bytes([0xd1+i])*16).hex()] for i in range(3)]
    ok(before["guards_hex"]==expected,"guard_initialization")
    ok(bb[0]==aa[0] and bb[2]==aa[2],"input_buffers_preserved")
    ok(after["native_ns"]>=0,"native_time_nonnegative")
    return bb,aa
PINS={"SOURCE_MANIFEST.json":"0abce0d5bb704a05f0d1dcbbf50851501bf1cfa40ea7bf30edd0cdc87a30b971",
      "RESULT.json":"2592840e1449df18ef0e4e4b579585ce3eed111ada7eac6e33457b868d0f40d1"}
before={str(p):inventory(p) for p in (STUDY,SRC,BUILD,EV)}
for name,pin in PINS.items():ok(sha(EV/name)==pin,"external_evidence_pin")
ok(sha(BUILD/"BUILD_RESULT.json")=="83863749820d1549dc6f0a2edd8390da7876b664adfb61e370f729b4e1d1c0f5","external_build_pin")
res=read(EV/"RESULT.json");manifest=read(EV/"SOURCE_MANIFEST.json");build=read(BUILD/"BUILD_RESULT.json")
ok(res["status"]==build["status"]=="PASS","author_result_status")
ok(manifest["build_result_sha256"]==sha(BUILD/"BUILD_RESULT.json"),"source_to_build_binding")
ok(manifest["files"]==build["source_files"]==res["source_files"],"all_source_manifests_equal")
for n,h in manifest["files"].items():
    ok(sha(SRC/n)==h and sha(BUILD/"source_snapshot"/n)==h,"source_and_build_snapshot")
ok(sha(SRC/"memory_cell_q12_dot.hepta")=="1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d","unchanged_product_kernel")
ok(sha(BUILD/build["library"])==build["library_sha256"]==res["library_sha256"],"library_binding")
for n,k in (("SOURCE_MANIFEST.json","source"),("FIT_SEAL.json","fit"),("CALIBRATION_SEAL.json","calibration"),("RESULT.json","result")):
    ok(sha(STUDY/n)==res["input_pins"][k],"upstream_seals")
inv=read(EV/"INPUT_INVENTORY.json")
ok(inv["pins"]==res["input_pins"],"input_inventory_pins")
ok({n:v["sha256"] for n,v in inv["files"].items()}==before[str(STUDY)],"entire_retained_study_inventory")
modelmeta=read(EV/"MODELS_ADMITTED.json");panels=read(EV/"PANEL_RESULTS.json")
rowchecks=[json.loads(l) for l in (EV/"ROW_CHECKS.jsonl").read_text().splitlines()]
traces=[json.loads(l) for l in (EV/"NATIVE_TRACE.jsonl").read_text().splitlines()]
ok(len(modelmeta)==24 and len(panels)==96 and len(rowchecks)==6144 and len(traces)==12296,"complete_evidence_counts")
ok([t["call"] for t in traces]==[i for i in range(1,6149) for _ in range(2)],"contiguous_native_calls")
durations=[]
for i,label in enumerate(("short-source","short-output","short-workspace","late-range")):
    b,a=traces[2*i:2*i+2];bb,aa=decode_trace_pair(b,a)
    ok(b["label"]==label and b["expect_rejection"],"native_control_identity")
    ok(a["status"]==0xffffffff and bb==aa,"native_rejection_no_mutation")
    durations.append(a["native_ns"])
native_pairs={traces[i]["label"]:(traces[i],traces[i+1]) for i in range(8,len(traces),2)}
rows={x["label"]:x for x in rowchecks}
ok(len(native_pairs)==len(rows)==6144,"unique_scientific_labels")
results={};uncertified={"raw":set(),"calibrated":set()};flips=Counter()
maxima=Counter();roundtrip_models=[];scientific=0
for panel in panels:
    name=panel["case"]["name"];stem=panel["name"];directory=STUDY/"confirmation"/name
    pp=directory/"panels"/(stem+".npz");predpath=directory/"predictions"/(stem+".npz")
    ok(sha(pp)==panel["input_sha256"] and sha(predpath)==panel["predictions_sha256"],"panel_prediction_pins")
    data=arrays(pp);saved=arrays(predpath);y=data["labels"];ep=data["episodes"]
    ok(ep.shape==(64,6,5) and np.array_equal(saved["labels"],y),"panel_shape_labels")
    context=ep[:,0,2:4]
    ok(np.all(np.logical_or(context==0,context==1)) and np.all(context.sum(axis=1)==1),"task_indicator")
    base=np.column_stack((np.ones(64),ep[:,:,:2].reshape(64,12)))
    phi=np.concatenate((base*context[:,0,None],base*context[:,1,None]),axis=1)
    fdir=STUDY/"fit"/name;mrecord=read(fdir/"MODELS.json")["ordinary26"]
    beta=arrays(fdir/mrecord["path"])["beta"]
    alpha=read(STUDY/"calibration"/name/"PROFILES.json")["ordinary26"]["alpha"]
    mm=modelmeta[name]
    ok(np.array_equal(beta,np.array(mm["beta"])) and alpha==mm["alpha"],"original_beta_alpha")
    w=frac(mm["W"]);scale=frac(mm["scale"]);af=frac(alpha);bbeta=list(map(frac,beta))
    maximum=max(map(abs,bbeta))
    ok(w>0 and w.numerator&(w.numerator-1)==0 and w.denominator&(w.denominator-1)==0,"binary_W")
    ok((w==1 if maximum==0 else w/2<maximum<=w),"minimal_head_scale")
    ok(scale==F(16,4096**2)*w,"scale_formula")
    weights=[round(x*4096/w) for x in bbeta]
    ok(weights==mm["quantized_weights"] and max(map(abs,weights))<=4096,"independent_head_quantizer")
    ex=math.frexp(mm["scale"])[1]-1
    ok(-1022<=ex and ex+29<=1023,"dequantization_exponent")
    ok(np.array_equal(phi@beta,saved["ordinary26__raw"]),"independent_feature_forward")
    ok(np.array_equal(alpha*saved["ordinary26__raw"],saved["ordinary26__calibrated"]),"saved_alpha_binding")
    raw=[];cal=[];bounds={"raw":[],"calibrated":[]};diffs={"raw":[],"calibrated":[]}
    for j in range(64):
        label=f"{name}/{stem}/{j}";check=rows[label];b,a=native_pairs[label]
        source,output,workspace=decode_trace_pair(b,a)[0];after=[bytes.fromhex(x) for x in a["buffers_hex"]]
        ok(not b["expect_rejection"] and a["status"]==16 and list(map(len,(source,output,workspace)))==[52,16,52],"scientific_ABI")
        ok(output==b"\x6d"*16,"output_initialized")
        f=list(map(frac,phi[j]));qf=[round(x*4096/16) for x in f]
        ok(max(map(abs,f))<=16 and max(map(abs,qf))<=4096,"feature_admitted")
        ok(list(struct.unpack("<26h",source))==weights and list(struct.unpack("<26h",workspace))==qf,"native_exact_input_bytes")
        integer=sum(a*b for a,b in zip(weights,qf));u,tail=struct.unpack("<QQ",after[1])
        ok(u-(1<<40)==integer==check["S"] and tail==0 and abs(integer)<=26*4096**2,"independent_integer_oracle")
        exact=sum((x*b for x,b in zip(f,bbeta)),F())
        quant=F(integer)*scale
        epsilon=F(16,8192)*sum(map(abs,bbeta))+w/8192*sum(map(abs,f))+F(26*16,4*4096**2)*w
        error=abs(quant-exact);sr=frac(saved["ordinary26__raw"][j]);sc=frac(saved["ordinary26__calibrated"][j])
        nr=float(quant);nc=float(alpha*nr);cr=abs(frac(nc)-af*quant)
        se=abs(sr-exact);sce=abs(sc-af*exact)
        vals={"exact_margin":exact,"quantized_margin":quant,"quantization_error":error,
              "epsilon":epsilon,"saved_dot_error":se,"native_calibration_rounding":cr,
              "saved_calibration_total_error":sce}
        for key,value in vals.items():ok(check[key]==pair(value),"exact_saved_fraction_"+key)
        ok(frac(nr)==quant and error<=epsilon,"exact_conversion_and_error")
        bound={"raw":epsilon+se,"calibrated":af*epsilon+cr+sce}
        value={"raw":nr,"calibrated":nc}
        for profile in ("raw","calibrated"):
            sm=saved["ordinary26__"+profile][j];nm=value[profile];bd=bound[profile]
            ok(check["comparison_bounds"][profile]==pair(bd),"exact_comparison_bound")
            ok(check["saved_"+profile]==float(sm) and check["native_"+profile]==nm,"saved_native_margin_binding")
            delta=abs(frac(sm)-frac(nm));ok(delta<=bd,"comparison_bound_holds")
            bounds[profile].append(bd);diffs[profile].append(delta)
            cert=abs(frac(sm))>bd;flip=(sm>0)!=(nm>0)
            if not cert:uncertified[profile].add(label)
            flips[(panel["task"],profile)]+=int(flip)
            ok(not cert or not flip,"certified_sign_preservation")
        raw.append(nr);cal.append(nc);durations.append(a["native_ns"]);scientific+=1
        for key,v in (("feature_abs",max(map(abs,f))),("weight_abs",maximum),
                      ("quantization_error",error),("quantization_bound",epsilon),("saved_dot_error",se),
                      ("native_calibration_rounding",cr),("saved_calibration_total_error",sce)):
            maxima[key]=max(maxima[key],v)
    for profile,ns in (("raw",np.array(raw)),("calibrated",np.array(cal))):
        ss=saved["ordinary26__"+profile];oldscore=score(ss,y);newscore=score(ns,y);datares=panel[profile]
        for m in oldscore:
            close(oldscore[m],datares["saved"][m],"retained_saved_metric")
            close(newscore[m],datares["native"][m],"retained_native_metric")
        meanbd=sum(bounds[profile],F())/64
        ok(datares["mean_margin_bound"]==pair(meanbd),"exact_mean_bound")
        ok(datares["max_margin_difference"]==float(max(diffs[profile])) and datares["mean_margin_difference"]==float(sum(diffs[profile],F())/64),"margin_diff_summary")
        nc=sum(f"{name}/{stem}/{j}" in uncertified[profile] for j in range(64))
        ok(datares["uncertified_rows"]==nc and datares["sign_flips"]==int(((ss>0)!=(ns>0)).sum()),"panel_sign_counts")
        for metric,factor in (("nll",F(1)),("brier",F(1,2))):
            sc=datares["score_checks"][metric];bnd=factor*meanbd
            ok(sc["analytic_bound"]==pair(bnd) and frac(sc["bound_upward"])>=bnd,"metric_analytic_upward_bound")
            expected=64*max(math.ulp(datares["saved"][metric]),math.ulp(datares["native"][metric]),math.ulp(1.0))
            ok(sc["numeric_rounding_allowance"]==expected,"declared_metric_rounding_allowance")
            ok(abs(datares["native"][metric]-datares["saved"][metric])<=sc["bound_upward"]+expected,"recorded_metric_bound")
        results[(name,stem,profile)]=(oldscore,newscore)

ok(scientific==6144 and len(results)==192,"complete_scientific_registry")
ok({x["label"] for x in rowchecks}==set(native_pairs),"row_trace_same_registry")
prepared=b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n"+(SRC/"memory_cell_q12_dot.hepta").read_bytes().split(b"\n",1)[1]
ok(hashlib.sha256(prepared).hexdigest()==build["compiler_receipt"]["input_sha256"],"only_module_header_prepared")
ok(build["compiler_sha256"]=="8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a","fixed_B3_build_receipt")
ok(build["compiler_receipt"]["source_unchanged"] and build["compiler_receipt"]["status"]=="returned","compiler_receipt_completion")
ok(sum(durations)==res["native_call_ns"] and len(durations)==res["native_calls"]==6148,"native_cost_sum")
ok(float(np.median(durations))==res["native_call_median_ns"] and float(np.percentile(durations,95))==res["native_call_p95_ns"],"native_duration_summary")
ok(res["scientific_native_calls"]==6144 and res["native_integer_mac"]==159744,"scientific_MAC_count")
ok(res["tensor_bytes_per_call"]==52+52+16,"tensor_buffer_cost")
ok(res["training_calls"]==res["generated_panels"]==res["adoptions"]==0 and not res["new_independent_benchmark"],"scope_flags")
for k,value in maxima.items():
    if k=="quantization_bound":
        display=frac(res["maxima"][k]);ok(display>=value,"global_bound_upward")
        ok(display-value<=frac(math.ulp(res["maxima"][k])),"upward_within_one_ulp")
    else:ok(res["maxima"][k]==float(value),"exact_maximum_display")
summaries={}
for task in (0,1):
    taskpanels=[p for p in panels if p["task"]==task]
    ok(len(taskpanels)==48,"balanced_task_panels")
    for profile in ("raw","calibrated"):
        old={m:float(np.mean([results[(p["case"]["name"],p["name"],profile)][0][m] for p in taskpanels])) for m in ("nll","brier","error")}
        new={m:float(np.mean([results[(p["case"]["name"],p["name"],profile)][1][m] for p in taskpanels])) for m in old}
        stored=res["summary"][f"task{task}:{profile}"]
        for m in old:close(old[m],stored["saved"][m],"task_saved_summary");close(new[m],stored["native"][m],"task_native_summary")
        labels={f'{p["case"]["name"]}/{p["name"]}/{i}' for p in taskpanels for i in range(64)}
        uc=len(labels&uncertified[profile])
        ok(stored["uncertified_rows"]==uc and stored["sign_flips"]==flips[(task,profile)]==0 and stored["certified_sign_flips"]==0,"task_sign_summary")
        summaries[f"task{task}:{profile}"]={"saved":old,"native":new,"uncertified_rows":uc,"actual_sign_flips":flips[(task,profile)]}
for k,n in res["host_scoring_costs"].items():
    if k.endswith("_metric_rows"):ok(n==6144,"metric_scoring_rows")
    if k.endswith("_bce_rows"):ok(n==6144,"bce_scoring_rows")
    if "probability" in k and k.endswith("_sigmoid_rows"):ok(n==12288,"additional_probability_scoring_rows")
for p in (STUDY,SRC,BUILD,EV):ok(inventory(p)==before[str(p)],"all_reviewed_trees_unchanged")
report={"schema":"hepta.ordinary26-native-independent-review.v1","status":"PASS",
        "method":"independent read-only array, byte trace and exact Fraction recomputation; no product imports or native execution",
        "evidence_pins":PINS,"build_pin":sha(BUILD/"BUILD_RESULT.json"),
        "source_manifest_files":manifest["files"],"upstream_pins":res["input_pins"],
        "scientific_rows":scientific,"panels":96,"models":24,"retained_native_calls":6148,
        "new_native_calls":0,"new_training_calls":0,"new_calibration_calls":0,"new_panels":0,
        "checked_exact_fraction_records":6144,"uncertified_raw":len(uncertified["raw"]),
        "uncertified_calibrated":len(uncertified["calibrated"]),
        "same_uncertified_row_sets":uncertified["raw"]==uncertified["calibrated"],
        "union_uncertified_scientific_rows":len(uncertified["raw"]|uncertified["calibrated"]),
        "quantization_maxima_exact":{k:pair(v) for k,v in maxima.items()},
        "metric_recompute_max_differences":dict(MAX),"summary":summaries,
        "checks":dict(C),"immutable_file_counts":{k:len(v) for k,v in before.items()},
        "all_reviewed_trees_unchanged":True,"review_wall_seconds":time.perf_counter()-START,
        "limitations":["Retained execution traces checked without repeating native calls.",
          "The 64-ULP score allowance is a declared numerical acceptance tolerance, not a proved universal libm bound.",
          "R=16 is post-research finite-domain engineering qualification, not independent generalization evidence.",
          "Call durations include ctypes and four control calls; 120 bytes excludes guards, Python and process memory.",
          "No learning, adoption, native gradients, whole system deployment or RSI demonstrated."]}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
print(json.dumps({"status":report["status"],"scientific_rows":scientific,"exact_fraction_records":6144,
                  "uncertified_union":report["union_uncertified_scientific_rows"],
                  "review_wall_seconds":report["review_wall_seconds"],"result_sha256":sha(OUT/"REVIEW_RESULT.json")}))
