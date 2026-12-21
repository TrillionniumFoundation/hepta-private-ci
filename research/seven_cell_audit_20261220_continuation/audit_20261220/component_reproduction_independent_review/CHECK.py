"""Independent read-only scoring audit over saved posthoc component artifacts.
No model fitting, calibration, data generation, or native execution.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import product
import gzip,hashlib,json,math,time
import numpy as np
ROOT=Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26/regularization_v2_reproduction")
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-component-reproduction")
EV=BASE/"output_v1"
OUT=Path(__file__).resolve().parent
START=time.perf_counter()
C=Counter();ERR=Counter()
PINS={
"SOURCE_MANIFEST.json":"5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331",
"FIT_SEAL.json":"11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0",
"CALIBRATION_SEAL.json":"840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3",
"RESULT.json":"28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546"}
SCRIPT_PIN="491f0f6366921ae0e478253ecf9a1909e9bc9911c778634b220d635d97fc36e9"
RESULT_PIN="321e416f3054beaccd5eb377e22d730da488ed439ebd35cb45b46bf2bfa5212b"
ARMS=("zero_jacobi","zero_sequential","reg_jacobi","reg_sequential")
COMPS=("full","memory_only","prediction_residual")
PROFILES=("raw","original_full_alpha")
FIELDS=("nll","brier","accuracy","mean_square_margin","panel_rms")
SEEDS=tuple(range(2026122201,2026122209))
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    p=Path(p);raw=p.read_bytes()
    return json.loads(gzip.decompress(raw) if p.suffix==".gz" else raw)
def inventory(p):
    return {str(f.relative_to(p)):{"bytes":f.stat().st_size,"sha256":sha(f)}
            for f in sorted(p.rglob("*")) if f.is_file()}
def arrays(p):
    with np.load(p,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def close(a,b,k):
    a,b=float(a),float(b)
    ok(math.isfinite(a) and math.isfinite(b),k+"_finite")
    e=abs(a-b);ERR[k]=max(ERR[k],e)
    ok(e<=3e-12*max(1.,abs(b)),k)
def eqarr(a,b,k):
    ok(a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all()
       and np.array_equal(a,b),k)
def score(m,y):
    # Scalar stable softplus/logistic and fsum differ from the producer's
    # vectorized logaddexp/exp/mean implementation and reduction order.
    losses=[];squares=[];bs=[];correct=0
    for x,label in zip(m,y):
        x=float(x);label=int(label);u=-(2*label-1)*x
        losses.append(max(u,0.)+math.log1p(math.exp(-abs(u))))
        z=math.exp(-abs(x));p=1/(1+z) if x>=0 else z/(1+z)
        bs.append((p-label)**2);squares.append(x*x)
        correct+=int((x>0)==bool(label))
    n=len(losses);second=math.fsum(squares)/n
    return dict(nll=math.fsum(losses)/n,brier=math.fsum(bs)/n,
                accuracy=correct/n,mean_square_margin=second,panel_rms=math.sqrt(second))
def check_index(directory,pin):
    ok(sha(directory/"INDEX.json")==pin,"phase_case_index_pin")
    files=read(directory/"INDEX.json")["files"]
    actual={str(f.relative_to(directory)) for f in directory.rglob("*")
            if f.is_file() and f.name!="INDEX.json"}
    ok(actual==set(files),"phase_case_complete_file_set")
    for n,item in files.items():
        f=directory/n
        ok(f.stat().st_size==item["bytes"] and sha(f)==item["sha256"],"phase_case_file_bytes")
before=inventory(ROOT);ev_before=inventory(EV)
ok(sha(BASE/"COMPONENT_REPLAY.py")==SCRIPT_PIN,"external_component_script_pin")
ok(sha(EV/"RESULT.json")==RESULT_PIN,"external_component_result_pin")
r=read(EV/"RESULT.json");inputs=read(EV/"INPUTS.json.gz")
ok(inputs["files"]==before and len(before)==1165,"all_1165_upstream_files_match_saved_inventory")
ok(inputs["pins"]==r["upstream_pins"]==PINS,"upstream_pin_registry")
for n,pin in PINS.items():ok(sha(ROOT/n)==pin,"external_upstream_pin")
source=read(ROOT/"SOURCE_MANIFEST.json");protocol=read(ROOT/"PROTOCOL.json")
ok(len(source["files"])==141,"source_count_141")
for n,item in source["files"].items():
    p=ROOT/"source"/n
    ok(p.stat().st_size==item["bytes"] and sha(p)==item["sha256"],"all_frozen_source_bytes")
ok(sha(ROOT/"PROTOCOL.json")==source["protocol_sha256"]
   =="fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34","protocol_binding")
ok(protocol["seeds"]==list(SEEDS) and protocol["case_count"]==24
   and protocol["sampling_unit"]=="seed","original_case_and_sampling_design")

seals=[read(ROOT/n) for n in ("FIT_SEAL.json","CALIBRATION_SEAL.json","RESULT.json")]
cases=[dict(index=i*3+j,seed=s,rho=j,name=f"{s}-{j}") for i,s in enumerate(SEEDS) for j in range(3)]
for seal in seals:ok([x["case"] for x in seal["cases"]]==cases,"sealed_24_case_registry")
ok(seals[1]["fit_pin"]==PINS["FIT_SEAL.json"] and seals[2]["fit_pin"]==PINS["FIT_SEAL.json"]
   and seals[2]["calibration_pin"]==PINS["CALIBRATION_SEAL.json"],"sealed_upstream_chain")
rows=read(EV/"PANELS.json.gz");seedrows=read(EV/"SEEDS.json")
panel_fields=("seed","rho_index","task","family","arm","component","profile")
seed_fields=("seed","task","arm","component","profile")
pk=lambda x:tuple(x[f] for f in panel_fields)
sk=lambda x:tuple(x[f] for f in seed_fields)
saved={pk(x):x for x in rows};savedseed={sk(x):x for x in seedrows}
expected=set(product(SEEDS,range(3),(0,1),(0,1),ARMS,COMPS,PROFILES))
expectedseed=set(product(SEEDS,(0,1),ARMS,COMPS,PROFILES))
ok(len(rows)==len(saved)==2304 and set(saved)==expected,"complete_unique_2304_panel_keys")
ok(len(seedrows)==len(savedseed)==384 and set(savedseed)==expectedseed,"complete_unique_384_seed_groups")
margins=arrays(EV/"RAW_COMPONENT_MARGINS.npz")
values={};expected_margin_keys=set();unique=mac=feature_products=0
for num,case in enumerate(cases):
    fdir,cdir,qdir=(ROOT/p/case["name"] for p in ("fit","calibration","confirmation"))
    for d,seal in zip((fdir,cdir,qdir),seals):check_index(d,seal["cases"][num]["index_pin"])
    paths=read(fdir/"MODELS.json");profiles=read(cdir/"PROFILES.json")
    models={a:arrays(fdir/paths[a]["path"]) for a in ARMS}
    for a in ARMS:
        p=profiles[a]
        ok(p["fit_pin"]==PINS["FIT_SEAL.json"] and p["source_pin"]==PINS["SOURCE_MANIFEST.json"]
           and p["model_identity"]==paths[a]["identity"],"original_alpha_model_binding")
        ok(sha(fdir/paths[a]["path"])==paths[a]["sha256"],"saved_model_file_binding")
        ok(0<=p["alpha"]<=1 and p["alpha"]==p["calibration"]["alpha"],"saved_alpha_range")
    for task,family in product((0,1),repeat=2):
        stem=f"task{task}-family{family}"
        d=arrays(qdir/"panels"/(stem+".npz"));p=arrays(qdir/"predictions"/(stem+".npz"))
        ep,y=d["episodes"],d["labels"]
        ok(ep.shape==(64,6,5) and y.shape==(64,) and np.isfinite(ep).all()
           and set(y).issubset({0,1}),"saved_panel_shape_and_labels")
        eqarr(y,p["labels"],"saved_prediction_label_identity")
        # Construct the eleven public features explicitly, without the producer's column-stack expression.
        feat=np.empty((64,11))
        for n in range(64):
            u,v=ep[n,0,:2];cx,cy,cz=ep[n,0,2:]
            feat[n]=[u,v,cx,cy,cz,cx*u,cx*v,cy*u,cy*v,cz*u,cz*v]
        eqarr(feat,d["features"],"public_feature_exact_binding")
        unique+=64;feature_products+=64*6
        for arm in ARMS:
            model=models[arm];alpha=profiles[arm]["alpha"]
            w,b=model["mem_weight"],model["mem_bias"]
            ok(w.shape==(11,2) and b.shape==(2,),"memory_model_dimensions")
            z=feat@w+b;mem=z[:,1]-z[:,0]
            scalar=np.array([(math.fsum(float(x)*float(y) for x,y in zip(row,w[:,1]))+float(b[1]))
                            -(math.fsum(float(x)*float(y) for x,y in zip(row,w[:,0]))+float(b[0]))
                            for row in feat])
            for x,z0 in zip(scalar,mem):close(x,z0,"scalar_memory_dot")
            mac+=64*11*2
            full=p[arm+"__raw"]
            eqarr(alpha*full,p[arm+"__calibrated"],"original_full_alpha_prediction_exact")
            for component,raw in (("full",full),("memory_only",mem),("prediction_residual",full-mem)):
                key=f'{case["name"]}_{stem}_{arm}_{component}';expected_margin_keys.add(key)
                eqarr(raw,margins[key],"all_saved_component_margins_exact")
                for profile in PROFILES:
                    k=(case["seed"],case["rho"],task,family,arm,component,profile)
                    row=saved[k]
                    ok(row["alpha"]==alpha,"all_panel_alpha_values_unchanged")
                    v=score(raw if profile=="raw" else alpha*raw,y);values[k]=v
                    for field in FIELDS:close(v[field],row[field],"panel_"+field)
ok(set(margins)==expected_margin_keys and len(margins)==1152,"complete_1152_component_vectors")
ok(unique==6144 and len(values)*64==147456 and mac==540672 and feature_products==36864,"recomputed_exact_cost_counts")

groups=defaultdict(list)
for k,v in values.items():groups[(k[0],k[2],k[4],k[5],k[6])].append(v)
computedseed={}
for k,g in groups.items():
    ok(len(g)==6,"six_rho_family_panels_per_seed")
    v={f:math.fsum(x[f] for x in g)/6 for f in FIELDS};computedseed[k]=v
    for f in FIELDS:close(v[f],savedseed[k][f],"seed_"+f)
gf=("task","arm","component","profile")
grand={tuple(x[f] for f in gf):x for x in r["grand_means"]}
ok(len(r["grand_means"])==len(grand)==48 and set(grand)==set(product((0,1),ARMS,COMPS,PROFILES)),
   "complete_unique_48_grand_groups")
computedgrand={}
for k,stored in grand.items():
    g=[computedseed[(seed,*k)] for seed in SEEDS]
    means={f:math.fsum(v[f] for v in g)/8 for f in FIELDS};computedgrand[k]=means
    for f in FIELDS:close(means[f],stored[f],"grand_"+f)
    close(math.sqrt(means["mean_square_margin"]),stored["pooled_rms"],"pooled_rms")
contrasts={tuple(x[f] for f in ("task","arm","profile")):x for x in r["paired_seed_contrasts"]}
ok(len(r["paired_seed_contrasts"])==len(contrasts)==16
   and set(contrasts)==set(product((0,1),ARMS,PROFILES)),"complete_unique_16_seed_contrasts")
computedcontrasts={}
for k,stored in contrasts.items():
    task,arm,profile=k
    byseed={str(s):computedseed[(s,task,arm,"full",profile)]["nll"]
            -computedseed[(s,task,arm,"memory_only",profile)]["nll"] for s in SEEDS}
    ok(set(stored["by_seed"])==set(byseed),"contrast_seed_identities")
    for s,v in byseed.items():close(v,stored["by_seed"][s],"paired_seed_difference")
    mean=math.fsum(byseed.values())/8
    close(mean,stored["mean"],"paired_eight_seed_mean")
    counts={name:sum(test(v) for v in byseed.values()) for name,test in
            (("positive",lambda x:x>0),("negative",lambda x:x<0),("equal",lambda x:x==0))}
    ok(all(stored[n]==v for n,v in counts.items()),"paired_sign_counts")
    ok(stored["contrast"]=="full_minus_jointly_trained_memory_only_nll","contrast_definition")
    computedcontrasts[k]=dict(mean=mean,by_seed=byseed,**counts)

expectedcounts={"input_files_unchanged":1165,"unique_observations":unique,"panel_keys":len(values),
    "seed_groups":len(groups),"scored_row_uses":147456,"scoring_rows":147456,
    "memory_matmul_mac":mac,"public_feature_scalar_products":feature_products}
ok(all(r[k]==v for k,v in expectedcounts.items()),"all_reported_count_fields")
ok(r["sampling_unit"]=="seed" and r["independent_confirmation"] is False and r["adoption"] is False,
   "exploratory_scope_explicit")
ok(all(r[k]==0 for k in ("research_samples_generated","fitting_calls","calibration_calls","native_calls")),
   "no_new_experiment_claimed")
ok(r["source_script_sha256"]==SCRIPT_PIN,"diagnostic_result_script_binding")
ok(inventory(ROOT)==before and inventory(EV)==ev_before
   and sha(BASE/"COMPONENT_REPLAY.py")==SCRIPT_PIN,"all_inputs_outputs_and_script_unchanged")
key=(1,"reg_jacobi","original_full_alpha")
selected={
 "task":1,"arm":"reg_jacobi","profile":"original_full_alpha",
 "independent_full_nll":computedgrand[(1,"reg_jacobi","full","original_full_alpha")]["nll"],
 "independent_joint_memory_nll":computedgrand[(1,"reg_jacobi","memory_only","original_full_alpha")]["nll"],
 "independent_residual_nll":computedgrand[(1,"reg_jacobi","prediction_residual","original_full_alpha")]["nll"],
 "independent_full_minus_memory":computedcontrasts[key],
 "producer_full_minus_memory":contrasts[key]}
report={"schema":"hepta.component-replay.independent-review.v1","status":"PASS_SCOPED_REVIEW",
 "review_method":"Read-only saved-array recomputation with explicit public features, scalar dot cross-check, scalar stable softplus/logistic and fsum reductions; no producer code imported.",
 "external_script_sha256":SCRIPT_PIN,"external_result_sha256":RESULT_PIN,"upstream_pins":PINS,
 "inputs_checked":expectedcounts,"frozen_source_files_checked":141,"phase_case_indexes_checked":72,
 "complete_component_vectors":1152,"complete_grand_groups":48,"complete_seed_contrasts":16,
 "all_panel_and_seed_metrics_checked":list(FIELDS),"max_absolute_numeric_differences":dict(ERR),
 "checks":dict(C),"selected_task1_reg_jacobi":selected,
 "producer_wall_ns":r["wall_ns"],"review_wall_seconds":time.perf_counter()-START,
 "inputs_unchanged":True,"producer_artifacts_unchanged":True,
 "reviewer_native_calls":0,"reviewer_fit_calls":0,"reviewer_calibration_calls":0,
 "independent_scientific_confirmation":False,"adoption_supported":False,
 "limitations":["New explicitly posthoc replay over already seen fixed-protocol reproduction data, not recovered original diagnostic code.",
 "memory_only uses the jointly trained MEM checkpoint; removal does not identify the performance of an independently trained MEM.",
 "prediction_residual is saved full minus recomputed MEM and includes floating subtraction/recomputation roundoff.",
 "All component profiles reuse the original full-model alpha, with no independent component calibration.",
 "6144 unique observations are scored 24 ways; 147456 row uses are not independent samples.",
 "MAC counts cover MEM matrix products only; separate feature products and elapsed time do not provide whole-system cost equality.",
 "Finite binary64 metric comparisons use tolerance 3e-12*max(1,abs(saved)); this is an audit tolerance, not a universal libm error proof."]}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
print(json.dumps({"status":report["status"],"result_sha256":sha(OUT/"REVIEW_RESULT.json"),
 "counts":expectedcounts,"selected":selected,"max_errors":dict(ERR),"review_wall_seconds":report["review_wall_seconds"]}))
