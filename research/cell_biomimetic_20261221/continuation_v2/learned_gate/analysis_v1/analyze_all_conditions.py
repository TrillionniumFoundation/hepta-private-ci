"""Descriptive aggregation of original frozen metrics; no fitting, sampling or scoring."""
import argparse,csv,hashlib,io,json,math,statistics,time
from pathlib import Path
EXPECTED_MANIFEST="472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414"
EXPECTED_VERIFICATION="f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014"
EXPECTED_REPLAY="02248831715528f87220e6dbccb5d2495a8d75ed4b59e58c1b48801978d57da3"
POLICIES=("learned_float","learned_q24","learned_margin_hold_q24","fixed_centroid","always_hold","history2_no_gate","oracle_gate")
FAMILIES=("hold_suffix_iid","hold_suffix_shared","mixed_iid","mixed_shared","noise_shift_iid","noise_shift_shared")
HORIZONS=(32,128,512)
COMPARISONS=(("learned_q24","fixed_centroid"),("learned_margin_hold_q24","learned_q24"),("learned_q24","history2_no_gate"),("learned_float","learned_q24"))
DIRECT=("first_nmse","latest_nmse","two_slot_mean_nmse","first_cue_id_correct_fraction","latest_cue_id_correct_fraction","first_valid_mismatch_fraction","latest_valid_mismatch_fraction","false_write_given_hold","false_reset_given_hold","miss_write","miss_reset")
PAIRED=("first_nmse","latest_nmse","two_slot_mean_nmse","first_cue_id_correct_fraction","latest_cue_id_correct_fraction","initial_write_recognition_fraction","gate_error_fraction","projected_microcommands_per_episode","projected_owner_work_per_episode")
def require(value,message):
 if not value:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load_pin(path,pin,size=None):
 raw=path.read_bytes();require(sha(raw)==pin and (size is None or len(raw)==size),"original content binding: "+str(path));return raw
def parse(raw):return list(csv.DictReader(io.StringIO(raw.decode())))
def write_csv(path,rows):
 require(bool(rows),"nonempty table")
 with path.open("x",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def write_json(path,value):
 with path.open("x",encoding="utf-8") as f:
  json.dump(value,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
def average(values):return math.fsum(values)/len(values)
def stats(values):
 if not values:return dict(mean=None,sd_ddof1=None,min=None,max=None,count=0)
 return dict(mean=average(values),sd_ddof1=statistics.stdev(values) if len(values)>1 else None,min=min(values),max=max(values),count=len(values))
def numeric(value):return None if value=="" else float(value)
def divided(row,key,denominator):
 value=numeric(row[key]);return None if value is None else value/denominator
def normalized(row):
 d={k:numeric(row[k]) for k in DIRECT}
 n=int(row["episodes"]);h=int(row["horizon_events"]);require(n==64,"fixed original episode count")
 d.update(initial_write_recognition_fraction=divided(row,"initial_write_recognized_count",n),
          gate_error_fraction=divided(row,"gate_errors",n*h),
          projected_microcommands_per_episode=divided(row,"projected_hia_microcommands_query_only_at_this_horizon",n),
          projected_owner_work_per_episode=divided(row,"projected_hia_owner_work_including_one_query",n),
          head_parameter_bytes=int(row["gate_parameter_bytes_independent_deployment"]),
          actual_reference_online_state_bytes_per_episode=int(row["actual_reference_online_state_array_bytes_per_episode"]))
 return d
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--run",type=Path,required=True);ap.add_argument("--replay",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
 args=ap.parse_args();require(not args.out.exists(),"create-only derived analysis")
 args.out.mkdir(parents=True);start=time.perf_counter_ns();cpu=time.process_time_ns()
 ev=args.run/"evidence_v1";verified=json.loads(load_pin(args.run/"verification_v1/VERIFICATION.json",EXPECTED_VERIFICATION))
 require(verified["status"]=="PASS_SAVED_DATA_VERIFICATION" and verified["evidence_manifest_sha256"]==EXPECTED_MANIFEST,"original independent verifier")
 manifest=json.loads(load_pin(ev/"MANIFEST.json",EXPECTED_MANIFEST));pins={p["path"]:p for p in manifest["files"]}
 rows=[];input_pins=[]
 for s in range(8):
  pin=pins[f"metrics_s{s}.csv"];raw=load_pin(ev/pin["path"],pin["sha256"],pin["bytes"]);batch=parse(raw)
  require(len(batch)==126 and {int(r["seed_index"]) for r in batch}=={s},"original complete seed metrics")
  require({int(r["train_seed"]) for r in batch}=={2026122151+s} and {int(r["confirmation_seed"]) for r in batch}=={2026122171+s},"original seed pairing")
  rows+=batch;input_pins.append(pin)
 lookup={(int(r["seed_index"]),r["family"],int(r["horizon_events"]),r["policy"]):r for r in rows}
 expected={(s,f,h,p) for s in range(8) for f in FAMILIES for h in HORIZONS for p in POLICIES}
 require(len(rows)==len(lookup)==1008 and set(lookup)==expected,"full factorial, no selected subset")
 norm={key:normalized(row) for key,row in lookup.items()};summary=[];paired=[];confusions=[]
 for family in FAMILIES:
  for horizon in HORIZONS:
   for policy in POLICIES:
    data=[norm[s,family,horizon,policy] for s in range(8)]
    row=dict(family=family,horizon_events=horizon,policy=policy,seed_pairs=8,episodes_per_seed=64)
    for field in data[0]:
     vals=[r[field] for r in data if r[field] is not None]
     for name,value in stats(vals).items():row[field+"_"+name]=value
    summary.append(row)
    c=dict(family=family,horizon_events=horizon,policy=policy)
    for truth in range(3):
     for chosen in range(3):
      field=f"cm_{truth}_{chosen}";raw=[lookup[s,family,horizon,policy][field] for s in range(8)]
      c[field]=sum(int(v) for v in raw) if all(v!="" for v in raw) else None
    confusions.append(c)
   for candidate,baseline in COMPARISONS:
    for field in PAIRED:
     values=[]
     for s in range(8):
      a,b=norm[s,family,horizon,candidate][field],norm[s,family,horizon,baseline][field]
      values.append(None if a is None or b is None else a-b)
     known=[x for x in values if x is not None];st=stats(known)
     paired.append(dict(family=family,horizon_events=horizon,candidate=candidate,baseline=baseline,metric=field,
                        **st,negative=sum(x<0 for x in known),zero=sum(x==0 for x in known),positive=sum(x>0 for x in known),
                        **{f"paired_seed_{s}_difference":v for s,v in enumerate(values)}))
 primary=[]
 for s in range(8):
  means={p:average([norm[s,f,512,p]["two_slot_mean_nmse"] for f in FAMILIES[:2]]) for p in ("learned_q24","fixed_centroid")}
  primary.append(means["learned_q24"]-means["fixed_centroid"])
 primary_pin=pins["PRIMARY_RESULT.json"];original_primary=json.loads(load_pin(ev/primary_pin["path"],primary_pin["sha256"],primary_pin["bytes"]))
 require(all(math.isclose(v,original_primary["paired_seed_rows"][s]["paired_difference"],rel_tol=1e-13,abs_tol=1e-14) for s,v in enumerate(primary)),"original primary per-seed values")
 require(math.isclose(average(primary),original_primary["paired_difference_mean"],rel_tol=1e-13,abs_tol=1e-14),"original primary average")
 write_json(args.out/"ORIGINAL_PRIMARY_RESULT.json",original_primary)
 write_csv(args.out/"ALL_CONDITIONS.csv",summary);write_csv(args.out/"PAIRED_DIAGNOSTICS.csv",paired);write_csv(args.out/"AGGREGATE_CONFUSIONS.csv",confusions)
 replay_raw=load_pin(args.replay/"PATHWISE_METRICS.csv",EXPECTED_REPLAY);replay=parse(replay_raw)
 require(len(replay)==144,"complete original pathwise diagnostic rows")
 rlookup={(int(r["seed_index"]),r["family"],int(r["horizon_events"])):r for r in replay}
 require(set(rlookup)=={(s,f,h) for s in range(8) for f in FAMILIES for h in HORIZONS},"complete replay factorial")
 pathwise=[]
 for family in FAMILIES:
  for horizon in HORIZONS:
   selected=[rlookup[s,family,horizon] for s in range(8)]
   out=dict(family=family,horizon_events=horizon,seed_pairs=8,episodes=512)
   for field in selected[0]:
    if field in ("seed_index","family","horizon_events","episodes"):continue
    vals=[float(row[field]) for row in selected if row[field]!=""]
    is_count=not field.endswith("_difference")
    out[field+("_sum" if is_count else "_mean")]=(math.fsum(vals) if is_count else average(vals)) if vals else None
   pathwise.append(out)
 write_csv(args.out/"PATHWISE_DIAGNOSTICS.csv",pathwise)
 terminal=[lookup[s,f,512,"learned_q24"] for s in range(8) for f in FAMILIES]
 numerics={field:sum(int(r[field]) for r in terminal) for field in ("head_certified_observations","head_float_q24_disagreements","head_certified_disagreements","head_low_q24_gap_observations")}
 require(sum(int(r["native_calls_actual"]) for r in terminal)==0,"original source-level study has no native execution")
 report=dict(status="PASS_DESCRIPTIVE_ORIGINAL_ALL_CONDITIONS",original_metric_rows=len(rows),summary_rows=len(summary),
 paired_diagnostic_rows=len(paired),pathwise_summary_rows=len(pathwise),original_seed_pairs=8,
 primary_recomputed_from_original_csv=stats(primary),primary_negative_seed_pairs=sum(x<0 for x in primary),
 original_primary_unchanged=True,unique_observations_for_numerical_parity=1572864,numerical_parity=numerics,
 new_fits=0,new_generated_data=False,new_scoring=False,native_calls=0,
 scope="all six fixed families, all seven policies, all three nested horizons; descriptive paired-seed diagnostics, no post-hoc significance or candidate selection",
 inferential_limits=["Nested horizons and shared-family draws are not independent replications.","The primary statistical unit is the eight frozen train/confirmation seed pairs.","Oracle has privileged labels; fixed centroid uses generator priors.","Expected pathwise payload error and realized finite-sample error remain separate.","Projected native/owner counts are not actual wall-time benchmarks.","Unavailable gate and native-cost quantities for raw-history baseline remain NA."],
 wall_ns=time.perf_counter_ns()-start,process_cpu_ns=time.process_time_ns()-cpu,
 inputs=dict(evidence_manifest_sha256=EXPECTED_MANIFEST,verification_sha256=EXPECTED_VERIFICATION,pathwise_csv_sha256=EXPECTED_REPLAY,metrics=input_pins))
 write_json(args.out/"RESULT.json",report)
 outfiles=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in sorted(args.out.iterdir()) if p.is_file()]
 write_json(args.out/"MANIFEST.json",dict(files=outfiles))
 print(json.dumps(report,ensure_ascii=False,sort_keys=True))
if __name__=="__main__":main()
