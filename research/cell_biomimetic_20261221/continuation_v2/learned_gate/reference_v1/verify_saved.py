"""Read-only saved-data verification. No producer imports, random data or fits."""
import argparse,csv,hashlib,json,resource,sys,time
from pathlib import Path
import numpy as np
from verify_math import (Q,POLICIES,FAMILIES,require,sha,close,load_npz,
                         check_head,verify_scores,verify_memory)
from verify_metrics import recompute_row
def readjson(p): return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",required=True,type=Path)
    ap.add_argument("--evidence",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    require(not args.out.exists(),"new verification output required")
    start=time.perf_counter(); cpu=time.process_time()
    evidence=args.evidence; source=args.source
    frozen_hash=sha(source/"FROZEN_SOURCE.json")
    manifest=readjson(evidence/"MANIFEST.json")
    names=[e["path"] for e in manifest["files"]]
    require(len(names)==len(set(names)),"unique artifact manifest paths")
    require(set(names)=={p.name for p in evidence.iterdir() if p.is_file() and p.name!="MANIFEST.json"},"complete artifact manifest")
    for entry in manifest["files"]:
        p=evidence/entry["path"]
        require(Path(entry["path"]).name==entry["path"],"safe artifact path")
        require(p.is_file() and not p.is_symlink(),"regular artifact")
        require(p.stat().st_size==entry["bytes"]<480000 and sha(p)==entry["sha256"],"evidence hash")
    for entry in readjson(source/"FROZEN_SOURCE.json")["files"]:
        relative=Path(entry["path"])
        require(not relative.is_absolute() and ".." not in relative.parts,"safe source path")
        p=source/relative
        require(p.is_file() and not p.is_symlink() and p.stat().st_size==entry["bytes"] and sha(p)==entry["sha256"],"source hash")
    require(readjson(evidence/"RUN_HEADER.json")["source_freeze_sha256"]==frozen_hash,"source admitted before science")
    index=readjson(evidence/"RAW_INDEX.json")
    require(tuple(index["policy_axis"])==POLICIES and len(index["shards"])==384,"raw index")
    raw_names=[entry["path"] for entry in index["shards"]]
    require(len(set(raw_names))==384 and set(raw_names).issubset(set(names)),"unique raw paths bound to manifest")
    manifest_by_name={entry["path"]:entry for entry in manifest["files"]}
    require(index["raw_field_bytes_per_observation"]==63,"raw encoding schema")
    for entry in index["shards"]:
        require(entry["episode_count"]==8 and entry["events"]==512 and
                entry["seed_index"] in range(8) and entry["family"] in FAMILIES,"raw block metadata")
        bound=manifest_by_name[entry["path"]]
        require(entry["sha256"]==bound["sha256"] and entry["bytes"]==bound["bytes"],"raw index bound to validated manifest")
    rows={}
    for seed in range(8):
        with (evidence/f"metrics_s{seed}.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                key=(int(row["seed_index"]),row["family"],int(row["horizon_events"]),row["policy"])
                require(key not in rows,"duplicate metric row"); rows[key]=row
    require(len(rows)==1008,"all metric rows")
    observations=score_checks=memory_slots=metrics_checked=0
    verified_rows=[]; residuals=[]; range_rows=[]
    for seed in range(8):
        head=load_npz(evidence/f"train_s{seed}.npz")
        residuals.append(check_head(head))
        payload_reference=None; mixed_events=None
        for family in FAMILIES:
            entries=sorted([e for e in index["shards"] if e["seed_index"]==seed and e["family"]==family],
                           key=lambda e:e["episode_start"])
            require([e["episode_start"] for e in entries]==list(range(0,64,8)),"complete disjoint episode shards")
            for entry in entries:
                require(entry["bytes"]==(evidence/entry["path"]).stat().st_size and entry["sha256"]==sha(evidence/entry["path"]),"raw index hash")
            pieces=[]
            for entry in entries:
                part=load_npz(evidence/entry["path"])
                expected_fields={"obs_q24","payload_code","event","actions","pred_provenance","head_certified","head_q24_gap"}
                require(set(part)==expected_fields,"raw encoded fields")
                require(part["obs_q24"].shape==(8,512,4) and part["payload_code"].shape==(8,512),"raw shard shape")
                require(part["head_q24_gap"].dtype==np.int64 and part["pred_provenance"].dtype==np.int16,"raw lossless integer types")
                ids=part["pred_provenance"].astype(np.int64)
                require(ids.shape==(8,512,7,2) and np.all((ids>=-1)&(ids<512)),"encoded provenance domain")
                valid=ids>=0
                ep=np.arange(8)[:,None,None,None]
                values=np.where(valid,part["payload_code"][ep,np.maximum(ids,0)],0).astype(np.int16)
                vhash=hashlib.sha256(np.asarray(values,dtype="<i2").tobytes(order="C")).hexdigest()
                phash=hashlib.sha256(valid.astype(np.uint8).tobytes(order="C")).hexdigest()
                require(vhash==entry["pred_value_canonical_i16_sha256"],"lossless actual value-byte reconstruction")
                require(phash==entry["pred_valid_canonical_u8_sha256"],"lossless actual presence-byte reconstruction")
                part["pred_value"]=values;part["pred_valid"]=valid
                pieces.append(part)
            fields=set(pieces[0]); require(all(set(p)==fields for p in pieces),"raw field completeness")
            data={key:np.concatenate([p[key] for p in pieces],axis=0) for key in fields}
            require(data["obs_q24"].shape==(64,512,4) and data["obs_q24"].dtype==np.int32,"visible observation shape")
            require(data["payload_code"].shape==(64,512) and np.all(np.abs(data["payload_code"].astype(np.int64))<=2048),"payload domain")
            require(data["event"].shape==(64,512) and np.isin(data["event"],[0,1,2]).all() and np.all(data["event"][:,0]==1),"latent event domain")
            require(data["actions"].shape==(64,512,7),"action axes")
            require(data["pred_value"].shape==(64,512,7,2),"state trace axes")
            require(data["pred_valid"].shape==data["pred_value"].shape and data["pred_valid"].dtype==np.bool_,"presence trace")
            require(data["pred_provenance"].shape==data["pred_value"].shape,"provenance trace")
            if family.startswith("hold_suffix"): require(np.all(data["event"][:,1:]==0),"true HOLD suffix")
            else:
                if mixed_events is None: mixed_events=data["event"].copy()
                else: require(np.array_equal(mixed_events,data["event"]),"paired mixed/shift events")
            if payload_reference is None: payload_reference=data["payload_code"].copy()
            else: require(np.array_equal(payload_reference,data["payload_code"]),"paired payload streams")
            score=verify_scores(data,head); verify_memory(data)
            for n in (32,128,512):
                for k,name in enumerate(POLICIES):
                    wanted=recompute_row(data,score,seed,2026122151+seed,2026122171+seed,family,n,k)
                    actual=rows[(seed,family,n,name)]
                    require(set(actual)==set(wanted),"every metric field independently covered")
                    for field,value in wanted.items(): close(actual[field],value,"metric "+field)
                    verified_rows.append(wanted); metrics_checked+=len(wanted)
            range_rows.append({"seed_index":seed,"family":family,
              "input_abs_q24_max":int(np.max(np.abs(data["obs_q24"].astype(np.int64)))),
              "weight_abs_q24_max":int(np.max(np.abs(head["weight_q24"]))),
              "bias_abs_q24_max":int(np.max(np.abs(head["bias_q24"]))),
              "output_abs_q24_max":int(np.max(np.abs(score["q_scores"]))),
              "certificate_numeric_assumptions_checked":score["safe"]})
            observations+=64*512; score_checks+=64*512*3; memory_slots+=64*512*7*2
        print(json.dumps({"verification_progress_seed":seed,"observations":observations}),flush=True)
    finish(args,verified_rows,range_rows,observations,score_checks,memory_slots,
           metrics_checked,residuals,index,frozen_hash,start,cpu)

def finish(args,verified_rows,range_rows,observations,score_checks,memory_slots,
           metrics_checked,residuals,index,frozen_hash,start,cpu):
    evidence=args.evidence; primary=readjson(evidence/"PRIMARY_RESULT.json"); diffs=[]
    for seed in range(8):
        values={}
        for policy in ("learned_q24","fixed_centroid"):
            selected=[r for r in verified_rows if r["seed_index"]==seed and r["policy"]==policy
                      and r["horizon_events"]==512 and r["family"].startswith("hold_suffix")]
            require(len(selected)==2,"primary exact comparison")
            values[policy]=sum(r["first_nmse"]+r["latest_nmse"] for r in selected)/4
        d=values["learned_q24"]-values["fixed_centroid"]; diffs.append(d)
        row=primary["paired_seed_rows"][seed]; close(row["seed_index"],seed,"primary seed")
        for key,val in values.items(): close(row[key],val,"primary per-policy")
        close(row["paired_difference"],d,"primary paired effect")
    for key,val in {"paired_difference_mean":np.mean(diffs),
        "paired_difference_sd_ddof1":np.std(diffs,ddof=1),
        "paired_difference_min":min(diffs),"paired_difference_max":max(diffs),
        "seeds_with_negative_difference":sum(d<0 for d in diffs),"independent_units":8}.items():
        close(primary[key],val,"primary "+key)
    saved_ranges={(r["seed_index"],r["family"]):r for r in readjson(evidence/"ABI_RANGE.json")["ranges"]}
    require(len(saved_ranges)==48,"all ABI ranges")
    for row in range_rows:
        saved=saved_ranges[(row["seed_index"],row["family"])]
        for key,value in row.items(): close(saved[key],value,"ABI range "+key)
        eligible=all(row[key]<=8*Q for key in ("input_abs_q24_max","weight_abs_q24_max",
                                              "bias_abs_q24_max","output_abs_q24_max"))
        require(saved["all_reported_q24_values_within_native_limit"]==eligible,"ABI eligibility")
    ledger=readjson(evidence/"COST_LEDGER.json"); e=8*6*64*512
    expected={"fits":8,"fit_gram_dot_products":200,"fit_cross_dot_products":120,"fit_dot_length":1536,
      "fit_linear_solves_5_by_5_three_rhs":8,"confirmation_observation_events":e,
      "score_dot_products":9*e,"score_dot_length":4,"score_scalar_multiplications":36*e+144,
      "score_scalar_additions":36*e,"score_integer_toward_zero_divisions":3*e,
      "fixed_centroid_setup_scalar_multiplications":48*39,"fixed_centroid_setup_scalar_additions":48*21,
      "certificate_magnitude_scalar_multiplications":12*e,"certificate_magnitude_scalar_additions":12*e,
      "certificate_row_bound_scale_multiplications":3*e,"six_pair_traces_per_family":288,
      "actual_batched_update_pair_python_calls":48*6*512,
      "logical_pair_episode_event_updates":6*e,"actual_vectorized_history_trace_calls":48,"native_calls":0}
    require(ledger["actual_shared_execution"]==expected,"shared work ledger")
    require(ledger["replay"]["compressed_raw_bytes"]==sum(x["bytes"] for x in index["shards"]),"raw byte ledger")
    require(ledger["replay"]["uncompressed_encoded_field_bytes"]==63*e,"raw lossless encoding budget")
    result=readjson(evidence/"RESULT.json")
    require(result["status"]=="REFERENCE_EXPERIMENT_COMPLETED_VERIFICATION_PENDING" and result["fits"]==8
            and result["native_calls"]==0 and result["metric_rows"]==1008,"producer completion status")
    args.out.mkdir(parents=True)
    report={"status":"PASS_SAVED_DATA_VERIFICATION","source_freeze_sha256":frozen_hash,
      "evidence_manifest_sha256":sha(evidence/"MANIFEST.json"),
      "observations_checked":observations,"exact_bigint_score_rows_checked":score_checks,
      "memory_slots_checked_each_of_value_validity_provenance":memory_slots,
      "metric_scalar_fields_checked":metrics_checked,
      "training_normal_equation_relative_residual_max":max(residuals),
      "new_fits":0,"new_random_data":False,"native_calls":0,
      "verification_wall_seconds":time.perf_counter()-start,
      "verification_process_cpu_seconds":time.process_time()-cpu,
      "rss_highwater_bytes":int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)),
      "limits":["saved-data functional verification, not population generalization evidence",
                "source-interface audit remains necessary for oracle isolation",
                "clock/provider identity are producer/outer-capsule records, not reconstructed"]}
    (args.out/"VERIFICATION.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report),flush=True)
if __name__=="__main__": main()
