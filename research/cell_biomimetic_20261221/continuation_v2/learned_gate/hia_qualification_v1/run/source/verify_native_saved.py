"""Independent saved-byte verification. Never imports the native/prepare programs."""
import argparse,io,json,resource,time,traceback
from pathlib import Path
import numpy as np
from common import (STUDY_FREEZE,EVIDENCE_MANIFEST,VERIFICATION,BOUND_HEADS,TOTAL,
    require,read_pin,flat_pins,admit_source,admit_upstream,admit_native,dump,manifest,digest)

def signed_word(n,size):return int(n).to_bytes(size,"little",signed=True)
def unsigned_word(n,size):return int(n).to_bytes(size,"little",signed=False)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run",required=True,type=Path)
    ap.add_argument("--native",required=True,type=Path)
    ap.add_argument("--native-manifest-sha256",required=True)
    ap.add_argument("--input-manifest-sha256",required=True)
    ap.add_argument("--build",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--reviewed-freeze",required=True)
    args=ap.parse_args()
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    source=Path(__file__).resolve().parent
    admit_source(source,args.reviewed_freeze)
    require(not args.out.exists(),"create-only independent verification")
    args.out.mkdir(parents=True)
    checked=0;elapsed_sum=0;error=None
    try:
        evidence,original_pins,shards,policy=admit_upstream(args.run)
        native_pins=flat_pins(json.loads(read_pin(args.native/"MANIFEST.json",args.native_manifest_sha256)))
        families=("hold_suffix_iid","hold_suffix_shared","mixed_iid","mixed_shared","noise_shift_iid","noise_shift_shared")
        names={f"trace_s{s}_{family}.jsonl" for s in range(8) for family in families}
        require(set(native_pins)==names|{"NATIVE_ADMISSION.json","NATIVE_RESULT.json","PREPARED_MANIFEST.json"},"exact complete native artifact set")
        data={name:read_pin(args.native/name,p["sha256"],p["bytes"]) for name,p in native_pins.items()}
        require(digest(data["PREPARED_MANIFEST.json"])==args.input_manifest_sha256,"prepared input manifest identity")
        admission=json.loads(data["NATIVE_ADMISSION.json"])
        result=json.loads(data["NATIVE_RESULT.json"])
        native_origin=admit_native(args.build)
        for key,value in native_origin.items():
            if key!="library_path":require(admission[key]==value,"original native build provenance")
        require(admission["qualification_source_freeze_sha256"]==args.reviewed_freeze and
                admission["input_manifest_sha256"]==args.input_manifest_sha256 and
                admission["planned_calls"]==1536,"native source and input binding")
        require(result["status"]=="PASS_NATIVE_FIXED_OBSERVATIONS_VERIFICATION_PENDING" and
                result["qualification_source_freeze_sha256"]==args.reviewed_freeze and
                result["input_manifest_sha256"]==args.input_manifest_sha256 and
                result["library_sha256"]==native_origin["library_sha256"],"native producer receipt binding")
        bound=json.loads(read_pin(source/"bound_inputs/BOUND_HEADS.json",BOUND_HEADS))
        q=16777216;limit=134217728
        prefix=bytes([167])*16;suffix=bytes([122])*16
        for seed in range(8):
            pin=original_pins[f"train_s{seed}.npz"]
            raw=read_pin(evidence/pin["path"],pin["sha256"],pin["bytes"])
            with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                w=z["weight_q24"];b=z["bias_q24"]
                require(w.dtype==np.dtype("int64") and w.shape==(3,4) and
                        b.dtype==np.dtype("int64") and b.shape==(3,),"independent original head shape")
                weight=[[int(v) for v in row] for row in w];bias=[int(v) for v in b]
            require(all(-limit<=v<=limit for row in weight for v in row) and
                    all(-limit<=v<=limit for v in bias),"independent head range")
            parameter_values=[v for row in weight for v in row]+[0]*8+bias+[0,0]
            source_bytes=b"".join(signed_word(v,4) for v in parameter_values)
            require(len(source_bytes)==100 and source_bytes.hex()==bound["heads"][seed]["native_source_hex"],
                    "original NPZ to five-row native source independently reconstructed")
            for family in families:
                records=[json.loads(line) for line in data[f"trace_s{seed}_{family}.jsonl"].splitlines()]
                require(len(records)==64,"32 complete before/after calls per group")
                offset=0
                for block in range(8):
                    episode=8*block
                    name=f"raw_s{seed}_{family}_b{block}.npz"
                    metadata=shards[name]
                    require(metadata["seed_index"]==seed and metadata["family"]==family and
                            metadata["episode_start"]==episode,"original raw coordinate")
                    raw=read_pin(evidence/name,metadata["sha256"],metadata["bytes"])
                    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                        x=z["obs_q24"];actions=z["actions"];saved_gap=z["head_q24_gap"]
                        require(x.dtype==np.dtype("int32") and x.shape==(8,512,4) and
                                actions.dtype==np.dtype("uint8") and actions.shape==(8,512,7) and
                                saved_gap.dtype==np.dtype("int64") and saved_gap.shape==(8,512),"independent raw schema")
                        for time_index in (0,1,31,511):
                            features=[int(v) for v in x[0,time_index]]
                            require(all(-limit<=v<=limit for v in features),"independent feature domain")
                            scores=[]
                            for k in range(3):
                                total=bias[k]*q
                                require(-2**63<total<2**63,"independent accumulator bias bound")
                                for j in range(4):
                                    product=weight[k][j]*features[j]
                                    require(-2**63<product<2**63,"independent product bound")
                                    total+=product
                                    require(-2**63<total<2**63,"independent prefix bound")
                                answer=total//q if total>=0 else -((-total)//q)
                                require(-limit<=answer<=limit,"independent output profile")
                                scores.append(answer)
                            workspace=(unsigned_word(1,8)+unsigned_word(4,8)+unsigned_word(3,8)+
                                signed_word(0,8)+b"".join(signed_word(v,4) for v in features))
                            output=b"".join(signed_word(v,8) for v in scores+[0,0])+unsigned_word(0,8)
                            before,after=records[offset:offset+2];offset+=2
                            number=checked+1
                            identity=f"s{seed}:{family}:e{episode}:t{time_index}"
                            require(before["event"]=="before" and after["event"]=="after" and
                                    before["call"]==after["call"]==number and
                                    before["id"]==after["id"]==identity,"exact consecutive global call identity")
                            require(before["head_source_sha256"]==digest(source_bytes) and
                                    before["payload_lengths"]==[100,48,48],"head source and ABI frame")
                            expected_before=[prefix+source_bytes+suffix,prefix+bytes([109])*48+suffix,prefix+workspace+suffix]
                            expected_after=[prefix+source_bytes+suffix,prefix+output+suffix,prefix+workspace+suffix]
                            require(before["guarded_buffers_hex"]==[v.hex() for v in expected_before] and
                                    after["guarded_buffers_hex"]==[v.hex() for v in expected_after],
                                    "all native original input/output/guard bytes")
                            require(after["return_u32"]==48 and after["guards_intact"] is True and
                                    type(after["native_ns"]) is int and after["native_ns"]>=0,"native return and elapsed record")
                            # Independent stable winner: retain lower class index at every tie.
                            best=0
                            for k in (1,2):
                                if scores[k]>scores[best]:best=k
                            second=max(scores[k] for k in range(3) if k!=best)
                            gap=scores[best]-second
                            margin=0 if gap<=2097152 else best
                            require(best==int(actions[0,time_index,policy["learned_q24"]]) and
                                    margin==int(actions[0,time_index,policy["learned_margin_hold_q24"]]) and
                                    gap==int(saved_gap[0,time_index]),"original Q24 action, margin action, int64 gap")
                            elapsed_sum+=after["native_ns"];checked+=1
                require(offset==64,"complete group consumed")
        require(checked==1536==TOTAL,"complete fixed observation count")
        for key in ("native_calls_completed","native_call_started_upper_bound","successful_calls","actual_native_calls","planned_calls"):
            require(result[key]==1536,"original actual call count")
        require(result["native_call_count_interval"]==[1536,1536] and
                result["calls_with_unresolved_outcome"]==0 and result["rejection_calls"]==0 and
                result["ffi_native_ns_sum"]==elapsed_sum and result["new_builds"]==result["new_fits"]==result["rng_draws"]==0,
                "no unknown calls, retry, rebuild or fit")
        require(result["successful_calls_dot_term_multiplications"]==61440 and
                result["successful_calls_bias_scale_multiplications"]==15360 and
                result["successful_calls_dot_accumulations"]==61440,"explicit five-row double-pass arithmetic cost")
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    report={"status":"PASS_SAVED_NATIVE_QUALIFICATION" if error is None else "FAILED_NATIVE_VERIFICATION",
        "qualification_source_freeze_sha256":args.reviewed_freeze,
        "native_manifest_sha256":args.native_manifest_sha256,
        "input_manifest_sha256":args.input_manifest_sha256,
        "study_freeze_sha256":STUDY_FREEZE,"study_evidence_manifest_sha256":EVIDENCE_MANIFEST,
        "original_heads_checked":8 if checked==1536 else None,
        "original_observations_checked":checked,"five_row_output_frames_checked":checked,
        "score_rows_checked":checked*5,"abstain_flags_checked":checked,
        "stable_action_checks":checked,"margin_action_checks":checked,
        "before_after_guarded_buffer_byte_comparisons":checked*6,
        "prefix_and_suffix_guard_segments_checked":checked*12,
        "new_fits":0,"rng_draws":0,"actual_native_calls_by_this_verifier":0,
        "scope":"independent saved-byte and original-NPZ verification, not a second native execution or generalization test",
        "wall_ns":time.perf_counter_ns()-start,"process_cpu_ns":time.process_time_ns()-cpu,
        "process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        "error":error}
    dump(args.out/"VERIFICATION.json",report)
    manifest(args.out)
    print(json.dumps(report,sort_keys=True),flush=True)
    if error is not None:raise SystemExit(1)
if __name__=="__main__":main()
