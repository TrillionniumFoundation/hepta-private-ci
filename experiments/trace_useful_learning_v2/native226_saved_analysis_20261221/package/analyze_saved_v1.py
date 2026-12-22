"""One descriptive analysis of immutable native226 outputs; no model imports."""
import csv,hashlib,json,math,os,resource,signal,struct,sys,time
from fractions import Fraction as F
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE=Path("/home/qian-qi/hepta-p15-native226-d01ae8c518bc-v1/result-delivery-v2/native226-forward-results-v2")
B=SOURCE/"frozen-execution-and-results"
N=B/"execution-v2/native"
OUT=HERE/"analysis-v1"
CPU=30
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return h.hexdigest()
def save(p,x):
 with p.open("x") as f:json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
def raw(p):
 b=p.read_bytes();assert len(b)%8==0
 return b,[v[0] for v in struct.iter_unpack("<d",b)]
def ratio(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
def distribution(z):
 m=max(z);exp=[math.exp(v-m) for v in z];s=0.0
 for v in exp:s+=v
 return [v/s for v in exp],m+math.log(s)
def main():
 if sys.argv[1:]!=["--analyze-saved-once"]:raise ValueError("explicit flag required")
 assert not OUT.exists(),"create-only analysis"
 freeze=json.loads((HERE/"ANALYSIS_FREEZE.json").read_bytes())
 assert sha(HERE/"analyze_saved_v1.py")==freeze["code"]["sha256"]
 assert sha(SOURCE/"PACKAGE_MANIFEST.json")==freeze["source_package_manifest_sha256"]
 for x in freeze["inputs"]:
  p=SOURCE/x["path"];assert p.stat().st_size==x["bytes"] and sha(p)==x["sha256"]
 OUT.mkdir()
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
 resource.setrlimit(resource.RLIMIT_CPU,(CPU,CPU))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
 signal.alarm(30)
 start=time.perf_counter();cpu0=time.process_time()
 readback=json.loads((B/"execution-v2/READBACK.json").read_bytes())
 _,theta=raw(N/"BASELINE166.f64le")
 W=[[F.from_float(theta[76+10*k+j]) for k in range(8)] for j in range(10)]
 bias=[F.from_float(theta[156+j]) for j in range(10)]
 counts={"new_model_calls":0,"solver_calls":0,"target_generation":0,"softmax_logsumexp_evaluations":0,
         "exp_evaluations":0,"exact_readout_products":0,"population_abs_differences":0,
         "live_feature_abs_differences":0,"saved_sample_pairs":0,"dynamics_rows":0}
 per=[];exact=[];checks=[];first_x={"baseline":set(),"edited":set()}
 global_mass=0.0;global_min_p=1.0
 exact_max=F(0);exact_individual_max=F(0)
 total_rows=0
 csvpath=OUT/"DYNAMICS_BY_TICK.csv"
 with csvpath.open("x",newline="") as cf:
  writer=csv.writer(cf);writer.writerow(["position","sample","completed_tick"]+
   [f"delta_boundary_cell_{c}" for c in range(4,8)]+
   [f"delta_drive_cell_{c}" for c in range(4,8)]+
   [f"native_population_l1_cell_{c}" for c in range(4,8)]+["max_abs_delta_live_feature"])
  for pos,pair in enumerate(readback["samples"]):
   dirs={g:N/g/f"sample_{pos:02}" for g in ("baseline","edited")}
   arrays={g:{name:raw(dirs[g]/name) for name in
     ("STATE.f64le","CONTROLS.f64le","UPPER_FEATURES.f64le","FEATURES_AND_LOGITS.f64le")} for g in dirs}
   for g in dirs:
    first_x[g].add(arrays[g]["UPPER_FEATURES.f64le"][0][:4*23*8])
    dyn=json.loads((dirs[g]/"DYNAMICS.json").read_bytes())
    global_mass=max(global_mass,dyn["maximum_mass_error"])
    global_min_p=min(global_min_p,dyn["minimum_probability"])
   assert arrays["baseline"]["STATE.f64le"][0][:3200]==arrays["edited"]["STATE.f64le"][0][:3200]
   sb,se=(arrays[g]["STATE.f64le"][1] for g in ("baseline","edited"))
   cb,ce=(arrays[g]["CONTROLS.f64le"][1] for g in ("baseline","edited"))
   xb,xe=(arrays[g]["UPPER_FEATURES.f64le"][1] for g in ("baseline","edited"))
   max_b=max_drive=max_population=max_live=0.0
   first_change=None
   for tick in range(80):
    db=[];dd=[];dp=[]
    for c in range(4,8):
     offset=(tick+1)*400+c*50
     db.append(se[offset]-sb[offset])
     dd.append(ce[tick*56+16+c]-cb[tick*56+16+c])
     dp.append(math.fsum(abs(se[offset+k]-sb[offset+k]) for k in range(1,50)))
     counts["population_abs_differences"]+=49
     if first_change is None and se[offset]!=sb[offset]:first_change=tick+1
    df=max(abs(xe[tick*92+k]-xb[tick*92+k]) for k in range(92))
    counts["live_feature_abs_differences"]+=92
    max_b=max(max_b,max(map(abs,db)));max_drive=max(max_drive,max(map(abs,dd)))
    max_population=max(max_population,max(dp));max_live=max(max_live,df)
    writer.writerow([pos,pair["sample"],tick+1]+db+dd+dp+[df])
    counts["dynamics_rows"]+=1
   vb,ve=(arrays[g]["FEATURES_AND_LOGITS.f64le"][1] for g in ("baseline","edited"))
   fb,fe=vb[:8],ve[:8];zb,ze=vb[8:],ve[8:]
   p0,A0=distribution(zb);p1,A1=distribution(ze)
   counts["softmax_logsumexp_evaluations"]+=2;counts["exp_evaluations"]+=20
   dz=[e-b for b,e in zip(zb,ze)]
   pd=math.fsum(p*d for p,d in zip(p0,dz))
   first_order=pd-dz[pair["label"]]
   curvature=A1-A0-pd
   delta=pair["edited_minus_baseline_ce"]
   identity_residual=delta-(first_order+curvature)
   residual_max=F(0);native_rounding_bound=F(0)
   r0max=r1max=F(0)
   for j in range(10):
    ideal=[]
    for feature in (fb,fe):
     acc=bias[j]
     for k in range(8):
      acc+=W[j][k]*F.from_float(feature[k])
      counts["exact_readout_products"]+=1
     ideal.append(acc)
    r0=F.from_float(zb[j])-ideal[0]
    r1=F.from_float(ze[j])-ideal[1]
    resid=r1-r0
    residual_max=max(residual_max,abs(resid))
    r0max=max(r0max,abs(r0));r1max=max(r1max,abs(r1))
    exact.append({"position":pos,"sample":pair["sample"],"logit":j,
                  "baseline_rounding_defect":ratio(r0),"edited_rounding_defect":ratio(r1),
                  "delta_rounding_defect":ratio(resid),
                  "exact_ideal_readout_delta":ratio(ideal[1]-ideal[0]),
                  "exact_recorded_logit_delta":ratio(F.from_float(ze[j])-F.from_float(zb[j]))})
   native_rounding_bound=2*(r0max+r1max)
   exact_max=max(exact_max,residual_max)
   exact_individual_max=max(exact_individual_max,r0max,r1max)
   diagnostic_ok=(abs(identity_residual)<=5e-13 and curvature>=-5e-13)
   checks.append({"position":pos,"softmax_decomposition_tolerance":5e-13,
                  "identity_residual":identity_residual,"curvature":curvature,"ok":diagnostic_ok})
   per.append({**pair,"first_order_ce_term":first_order,
      "logsumexp_bregman_kl_numeric":curvature,"ce_identity_residual_numeric":identity_residual,
      "maximum_delta_logit_infinity":max(map(abs,dz)),
      "maximum_delta_final_features":max(abs(e-b) for b,e in zip(fb,fe)),
      "maximum_upper_boundary_delta":max_b,"maximum_upper_drive_delta":max_drive,
      "maximum_native_population_l1":max_population,"maximum_live_23_feature_delta":max_live,
      "first_upper_boundary_change_completed_tick":first_change,
      "exact_max_delta_readout_rounding_defect":ratio(residual_max),
      "real_ce_readout_rounding_bound":ratio(native_rounding_bound),
      "rounding_bound_scope":"real CE on exact binary-rational recorded logits versus ideal readout; not native libm error"})
   counts["saved_sample_pairs"]+=1
 assert counts["exact_readout_products"]==5120
 assert counts["population_abs_differences"]==501760
 assert counts["live_feature_abs_differences"]==235520
 assert counts["dynamics_rows"]==2560
 changes=[x["edited_minus_baseline_ce"] for x in per]
 first_order_mean=math.fsum(x["first_order_ce_term"] for x in per)/32
 curvature_mean=math.fsum(x["logsumexp_bregman_kl_numeric"] for x in per)/32
 ce_lower=sum(x<0 for x in changes);ce_higher=sum(x>0 for x in changes)
 improved=[x["position"] for x in per if not x["baseline_correct"] and x["edited_correct"]]
 regressed=[x["position"] for x in per if x["baseline_correct"] and not x["edited_correct"]]
 summary={"scope":"post-run descriptive analysis of all 32 saved pairs; no model/fit/target/selection",
  "all_32_included":True,"ce_decreased_examples":ce_lower,"ce_increased_examples":ce_higher,
  "ce_equal_examples":sum(x==0 for x in changes),
  "minimum_per_example_ce_delta":min(changes),"maximum_per_example_ce_delta":max(changes),
  "mean_stored_ce_delta":math.fsum(changes)/32,"first_order_mean":first_order_mean,
  "positive_curvature_mean":curvature_mean,
  "correctness_improved_positions":improved,"correctness_regressed_positions":regressed,
  "argmax_changed_positions":[x["position"] for x in per if x["baseline_argmax"]!=x["edited_argmax"]],
  "initial_live23_bit_groups_baseline":len(first_x["baseline"]),
  "initial_live23_bit_groups_edited":len(first_x["edited"]),
  "same_pre_step_live_features_for_both_models":first_x["baseline"]==first_x["edited"],
  "maximum_observed_mass_error":global_mass,"minimum_observed_population":global_min_p,
  "maximum_observed_upper_boundary_change":max(x["maximum_upper_boundary_delta"] for x in per),
  "maximum_observed_upper_drive_change":max(x["maximum_upper_drive_delta"] for x in per),
  "maximum_observed_native_population_l1":max(x["maximum_native_population_l1"] for x in per),
  "maximum_observed_live_feature_change":max(x["maximum_live_23_feature_delta"] for x in per),
  "maximum_observed_final_feature_change":max(x["maximum_delta_final_features"] for x in per),
  "maximum_observed_logit_change":max(x["maximum_delta_logit_infinity"] for x in per),
  "exact_max_delta_readout_rounding_defect":ratio(exact_max),
  "exact_max_delta_readout_rounding_defect_f64":float(exact_max),
  "exact_max_individual_readout_rounding_defect":ratio(exact_individual_max),
  "diagnostic_checks_passed":sum(x["ok"] for x in checks),"diagnostic_checks_total":len(checks),
  "numerical_scope":"Fraction readout identities exact for saved binary64; softmax/state norms binary64 diagnostics, no interval claim"}
 save(OUT/"SUMMARY.json",summary);save(OUT/"PER_EXAMPLE.json",per)
 save(OUT/"READOUT_EXACT.json",exact);save(OUT/"CHECKS.json",checks);save(OUT/"COUNTS.json",counts)
 for x in freeze["inputs"]:
  p=SOURCE/x["path"];assert p.stat().st_size==x["bytes"] and sha(p)==x["sha256"]
 elapsed=time.perf_counter()-start;cpu=time.process_time()-cpu0
 save(OUT/"EXECUTION_RESULT.json",{"exit_code":0,"cpu_seconds":cpu,"wall_seconds":elapsed,
  "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"inputs_unchanged":True,
  "model_calls":0,"source_freeze_sha256":sha(HERE/"ANALYSIS_FREEZE.json")})
 signal.alarm(0)
 rows=[{"path":str(p.relative_to(OUT)),"bytes":p.stat().st_size,"sha256":sha(p)}
       for p in sorted(OUT.rglob("*")) if p.is_file()]
 assert sum(x["bytes"] for x in rows)<4*1024*1024
 save(OUT/"OUTPUT_MANIFEST.json",{"files":rows,"self_excluded":True})
 print(json.dumps({"output":str(OUT),"summary":summary,"counts":counts,
                   "cpu_seconds":cpu,"wall_seconds":elapsed,"manifest_sha256":sha(OUT/"OUTPUT_MANIFEST.json")},sort_keys=True))
if __name__=="__main__":
 try:main()
 except BaseException as exc:
  if OUT.exists() and not (OUT/"FAILED.json").exists():
   save(OUT/"FAILED.json",{"error":type(exc).__name__+": "+str(exc),"model_calls":0,"automatic_retry":False})
  raise
