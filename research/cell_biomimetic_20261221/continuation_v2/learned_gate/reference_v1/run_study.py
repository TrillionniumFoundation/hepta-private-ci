"""Reviewed-source admission, one fit/seed, full reference evidence, no native calls."""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
os.environ.setdefault("OMP_NUM_THREADS","1")
import argparse, csv, hashlib, io, json, platform, resource, sys, time
from contextlib import redirect_stdout
from pathlib import Path
import numpy as np
from observations import training_data, confirmation_data, FAMILIES
from gate import fit_affine, predict, head_report
from memory import trace_pair, trace_history2
from metrics import POLICIES, prefix_metrics, primary_summary

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,obj):
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def csv_write(path,rows):
    if not rows: raise ValueError("empty result table")
    with Path(path).open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

def preserve_encoding_failure(out,name,part,reason):
    path=out/("ENCODING_FAILURE_"+name)
    np.savez_compressed(path,**part)
    dump(out/"ENCODING_FAILURE.json",{
        "status":"FAILED_OR_INCOMPLETE","reason":reason,
        "full_original_block":path.name,"bytes":path.stat().st_size,"sha256":sha(path),
        "no_regeneration_or_refit":True})

def timed(fn,*args):
    w=time.perf_counter(); c=time.process_time()
    result=fn(*args)
    return result,{"wall_seconds":time.perf_counter()-w,"process_cpu_seconds":time.process_time()-c}
def rss_bytes():
    value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform=="darwin" else value*1024)
def arrays_snapshot(*objects):
    seen={}
    def visit(x):
        if isinstance(x,np.ndarray):
            owner=x
            while isinstance(owner.base,np.ndarray): owner=owner.base
            seen[id(owner)]=owner.nbytes
        elif isinstance(x,dict):
            for v in x.values(): visit(v)
        elif isinstance(x,(list,tuple)):
            for v in x: visit(v)
    for obj in objects: visit(obj)
    return int(sum(seen.values()))

def admit(source,expected):
    frozen=source/"FROZEN_SOURCE.json"
    if not frozen.is_file() or sha(frozen)!=expected:
        raise ValueError("reviewed source freeze hash required before any data/output")
    manifest=json.loads(frozen.read_text())
    for record in manifest["files"]:
        relative=Path(record["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe source manifest path")
        p=source/relative
        if not p.is_file() or p.is_symlink() or p.stat().st_size!=record["bytes"] or sha(p)!=record["sha256"]:
            raise ValueError("source freeze mismatch: "+str(relative))
    cfg=json.loads((source/"PROTOCOL.json").read_text())
    ids=[x["id"] for x in cfg["candidates"]]
    if tuple(ids)!=POLICIES or cfg["primary_candidate_id"]!="learned_q24":
        raise ValueError("candidate IDs/order must match exact frozen interface")
    if cfg["primary_comparison"]["baseline_id"]!="fixed_centroid":
        raise ValueError("primary comparator")
    ts=cfg["training_seeds"]; cs=cfg["confirmation_seeds"]
    if ts!=list(range(2026122151,2026122159)) or cs!=list(range(2026122171,2026122179)):
        raise ValueError("frozen new seed lists")
    if len(set(ts+cs))!=16 or cfg["confirmation"]["event_horizons"]!=[32,128,512]:
        raise ValueError("seed split/horizon")
    if cfg["confirmation"]["families"]!=list(FAMILIES):
        raise ValueError("frozen complete family list")
    return cfg

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--reviewed-freeze",required=True)
    args=ap.parse_args()
    source=Path(__file__).resolve().parent
    cfg=admit(source,args.reviewed_freeze)  # precedes mkdir/RNG/fitting
    if args.out.exists(): raise FileExistsError("one-shot output must be new")
    args.out.mkdir(parents=True)
    out=args.out
    start_wall=time.perf_counter(); start_cpu=time.process_time(); start_rss=rss_bytes()
    dump(out/"RUN_HEADER.json",{"source_freeze_sha256":args.reviewed_freeze,
        "python":sys.version,"numpy":np.__version__,"platform":platform.platform(),
        "execution":"NumPy/Python reference on actual provider recorded by outer capsule",
        "native_calls":0,"seed_pairing":"index aligned, eight independent paired seed sets",
        "thread_environment":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS")},
        "admission_completed_before_random_data":True})
    text=io.StringIO()
    with redirect_stdout(text): np.show_config()
    (out/"NUMPY_CONFIG.txt").write_text(text.getvalue(),encoding="utf-8")
    all_rows=[]; shard_index=[]; phase_records=[]; ranges=[]; snapshot_max=0
    observed_events=0; raw_bytes=0
    for seed_index,(train_seed,confirmation_seed) in enumerate(zip(cfg["training_seeds"],cfg["confirmation_seeds"])):
        train,tgen=timed(training_data,train_seed)
        head,tfit=timed(fit_affine,train["obs_q24"],train["label"])
        train_path=out/f"train_s{seed_index}.npz"
        np.savez_compressed(train_path,**train,**head)
        if train_path.stat().st_size>=480000: raise ValueError("training shard exceeds blob budget")
        dump(out/f"head_s{seed_index}.json",head_report(head))
        seed_rows=[]
        phase_records.append({"seed_index":seed_index,"phase":"training_generation",**tgen})
        phase_records.append({"seed_index":seed_index,"phase":"sole_supervised_fit",**tfit})
        for family in FAMILIES:
            data,tgen=timed(confirmation_data,confirmation_seed,family)
            # Only four measured channels and the frozen head cross this boundary.
            decisions,tgate=timed(predict,data["obs_q24"],head)
            events=data["event"]; payload=data["payload_code"]
            target,toracle=timed(trace_pair,events,payload)  # evaluator/privileged upper bound only
            traces={}; action_arrays={}; memory_timing={}
            for policy in POLICIES:
                if policy=="oracle_gate":
                    traces[policy]=target; action_arrays[policy]=events
                    memory_timing[policy]={**toracle,"trace_shared_with_evaluation_target":True}
                elif policy=="history2_no_gate":
                    traces[policy],memory_timing[policy]=timed(trace_history2,payload)
                    action_arrays[policy]=np.full(events.shape,255,dtype=np.uint8)
                else:
                    selected=decisions["actions"][policy]
                    action_arrays[policy]=selected
                    traces[policy],memory_timing[policy]=timed(trace_pair,selected,payload)
            evaluation_wall=time.perf_counter(); evaluation_cpu=time.process_time()
            for n in (32,128,512):
                for policy in POLICIES:
                    seed_rows.append(prefix_metrics(seed_index,train_seed,confirmation_seed,
                       family,n,policy,action_arrays[policy],traces[policy],target,events,decisions))
            phase_records.append({"seed_index":seed_index,"family":family,"phase":"metrics",
                "wall_seconds":time.perf_counter()-evaluation_wall,
                "process_cpu_seconds":time.process_time()-evaluation_cpu})
            arrays={"obs_q24":data["obs_q24"],"payload_code":payload,"event":events,
                "actions":np.stack([action_arrays[p] for p in POLICIES],axis=2),
                "pred_value":np.stack([traces[p]["value"] for p in POLICIES],axis=2),
                "pred_valid":np.stack([traces[p]["valid"] for p in POLICIES],axis=2),
                "pred_provenance":np.stack([traces[p]["provenance"] for p in POLICIES],axis=2),
                "head_certified":decisions["certified"],
                "head_q24_gap":decisions["q24_gap"].astype(np.int64)}
            snapshot_max=max(snapshot_max,arrays_snapshot(train,head,data,decisions,traces,arrays))
            serialization_wall=time.perf_counter(); serialization_cpu=time.process_time()
            for block,start in enumerate(range(0,64,8)):
                name=f"raw_s{seed_index}_{family}_b{block}.npz"
                path=out/name
                part={k:v[start:start+8] for k,v in arrays.items()}
                ids=part["pred_provenance"].astype(np.int64)
                if np.any(ids < -1) or np.any(ids >= 512):
                    preserve_encoding_failure(out,name,part,"provenance domain")
                    raise ValueError("provenance encoding domain")
                decoded_valid=ids>=0
                ep=np.arange(8)[:,None,None,None]
                decoded_value=np.where(decoded_valid,part["payload_code"][ep,np.maximum(ids,0)],0).astype(np.int16)
                if not np.array_equal(decoded_value,part["pred_value"]) or not np.array_equal(decoded_valid,part["pred_valid"]):
                    preserve_encoding_failure(out,name,part,"lossless trace encoding invariant")
                    raise ValueError("lossless trace encoding invariant failed; original full block preserved")
                value_hash=hashlib.sha256(np.asarray(part["pred_value"],dtype="<i2").tobytes(order="C")).hexdigest()
                valid_hash=hashlib.sha256(part["pred_valid"].astype(np.uint8).tobytes(order="C")).hexdigest()
                encoded={k:v for k,v in part.items() if k not in ("pred_value","pred_valid")}
                if sum(v.nbytes for v in encoded.values())!=63*8*512:
                    raise ValueError("frozen exact raw byte budget")
                np.savez_compressed(path,**encoded)
                size=path.stat().st_size
                if size>=480000: raise ValueError("raw shard exceeds predeclared blob limit")
                raw_bytes+=size
                shard_index.append({"path":name,"bytes":size,"sha256":sha(path),
                    "seed_index":seed_index,"family":family,"episode_start":start,
                    "episode_count":8,"events":512,
                    "pred_value_canonical_i16_sha256":value_hash,
                    "pred_valid_canonical_u8_sha256":valid_hash})
            phase_records.extend([
                {"seed_index":seed_index,"family":family,"phase":"confirmation_generation",**tgen},
                {"seed_index":seed_index,"family":family,"phase":"shared_three_head_scores_and_certificate",**tgate},
                {"seed_index":seed_index,"family":family,"phase":"raw_serialization",
                 "wall_seconds":time.perf_counter()-serialization_wall,
                 "process_cpu_seconds":time.process_time()-serialization_cpu}])
            for policy,timing in memory_timing.items():
                phase_records.append({"seed_index":seed_index,"family":family,
                     "phase":"memory_or_history_trace","policy":policy,**timing})
            eligibility=decisions["abi_range"].copy()
            eligibility["all_reported_q24_values_within_native_limit"]=all(
                eligibility[k]<=eligibility["limit_q24"] for k in
                ("input_abs_q24_max","weight_abs_q24_max","bias_abs_q24_max","output_abs_q24_max"))
            ranges.append({"seed_index":seed_index,"family":family,
                           "certificate_numeric_assumptions_checked":decisions["certificate_numeric_assumptions_checked"],
                           **eligibility})
            observed_events+=events.size
        csv_write(out/f"metrics_s{seed_index}.csv",seed_rows)
        all_rows.extend(seed_rows)
        print(json.dumps({"progress":"seed_complete","seed_index":seed_index,
              "train_seed":train_seed,"confirmation_seed":confirmation_seed,
              "fits_cumulative":seed_index+1,"raw_shards_cumulative":len(shard_index)}),flush=True)
    primary=primary_summary(all_rows)
    dump(out/"PRIMARY_RESULT.json",primary)
    dump(out/"RAW_INDEX.json",{"policy_axis":list(POLICIES),
        "encoding":"value/valid losslessly derived from preserved payload and provenance; producer byte hashes independently verified",
        "raw_field_bytes_per_observation":63,"shards":shard_index})
    dump(out/"TIMING.json",{"scope":"actual reference stages; shared scores are not independent policy runtimes",
                          "stages":phase_records})
    dump(out/"ABI_RANGE.json",{"native_calls_actual":0,"ranges":ranges,
         "future_adapter":"3 learned action rows require two explicit zero auxiliary rows for current 5-row ABI; no native qualification in this study"})
    event_total=observed_events
    ledger={"unit":"source-level operation counts; not measured hardware FLOPs",
      "score_scalar_multiplications_scope":"36 per observation plus 3 Q-bias scale per family; centroid constant setup separately counted",
      "actual_shared_execution":{
         "fits":8,"fit_gram_dot_products":8*25,"fit_cross_dot_products":8*15,
         "fit_dot_length":1536,"fit_linear_solves_5_by_5_three_rhs":8,
         "confirmation_observation_events":event_total,
         "score_dot_products":event_total*9,"score_dot_length":4,
         "score_scalar_multiplications":event_total*36+48*3,
         "score_scalar_additions":event_total*36,
         "score_integer_toward_zero_divisions":event_total*3,
         "fixed_centroid_setup_scalar_multiplications":48*39,
         "fixed_centroid_setup_scalar_additions":48*21,
         "certificate_magnitude_scalar_multiplications":event_total*12,
         "certificate_magnitude_scalar_additions":event_total*12,
         "certificate_row_bound_scale_multiplications":event_total*3,
         "six_pair_traces_per_family":48*6,
         "actual_batched_update_pair_python_calls":48*6*512,
         "logical_pair_episode_event_updates":event_total*6,
         "actual_vectorized_history_trace_calls":48,
         "native_calls":0},
      "counts_not_fully_resolved_as_scalar_ops":[
         "RNG/generator, standardization/reductions, fit solver internals",
         "argmax/sort library internals, boolean masks and array copies",

         "outward nextafter, exact norm-report rational arithmetic",
         "validation, oracle/provenance/metrics, lossless trace encoding and roundtrip, compression/hash/serialization"],
      "independent_deployment_costs":"metrics_s*.csv logical_* fields; do not sum overlapping horizons or count shared-fit costs three times",
      "memory":{
         "protected_pair_online_array_bytes_per_episode":10,
         "raw_history_online_projected_array_bytes_per_episode":10,
         "history_actual_online_state_arrays_allocated":False,
         "audit_provenance_state_bytes_per_episode_pair_only":8,
         "largest_explicit_live_array_snapshot_bytes":snapshot_max,
         "snapshot_excludes_unobserved_temporaries_and_Python_allocator_overhead":True,
         "rss_highwater_at_start_bytes":start_rss,
         "rss_highwater_after_science_bytes":rss_bytes()},
      "replay":{"raw_shards":len(shard_index),"compressed_raw_bytes":raw_bytes,
                "confirmation_rows_retained":event_total,
                "uncompressed_encoded_field_bytes":63*event_total,
                "lossless_output_encoding":"all value/valid outputs recover exactly using payload+event-ID; canonical byte hashes in RAW_INDEX",
                "training_observations_retained":8*1536},
      "future_hia_projection":{"actual_native_calls":0,
        "two_width1_checkpoint_bytes":136,"two_register_header_bytes":128,
        "workspace_per_call_bytes":68,"output_per_call_bytes":88,
        "serial_checkpoint_plus_workspace_plus_output_bytes":292,
        "guard_owner_transport_work_not_claimed_measured":True,
        "pair_owner_macro":"WRITE expands to optional first WRITE + latest RESET+WRITE; RESET to two RESET; READ two READ",
        "initialization":"zero checkpoints constructed directly, 0 native RESET by default; optional two RESET microcommands reported separately",
        "owner_work_projection":"one settlement per input event plus one query/episode; total_work=macro_settlements+2*native_microcommands; assumes the stated future wrapper"},
      "clock_scope":{"wall_seconds_through_science_and_main_outputs":time.perf_counter()-start_wall,
                     "process_cpu_seconds_same_scope":time.process_time()-start_cpu}}
    dump(out/"COST_LEDGER.json",ledger)
    dump(out/"RESULT.json",{"status":"REFERENCE_EXPERIMENT_COMPLETED_VERIFICATION_PENDING",
        "fits":8,"native_calls":0,"scientific_execution_provider":"outer capsule authoritative",
        "seed_pairs":8,"condition_count":6,"policy_count":7,"metric_rows":len(all_rows),
        "raw_shards":len(shard_index),"primary":primary,
        "negative_results_retained":True,"source_freeze_sha256":args.reviewed_freeze,
        "generalization_guarantee":False,"RSI_evidence":False})
    files=[]
    for path in sorted(out.iterdir()):
        if path.is_file():
            size=path.stat().st_size
            if size>=480000: raise ValueError("output blob size gate: "+path.name)
            files.append({"path":path.name,"bytes":size,"sha256":sha(path)})
    dump(out/"MANIFEST.json",{"schema":"hepta.learned_gate.evidence.v1","files":files})
    print(json.dumps({"status":"REFERENCE_EXPERIMENT_COMPLETED","out":str(out),
          "fits":8,"native_calls":0,"files":len(files)+1}),flush=True)
if __name__=="__main__":
    main()
