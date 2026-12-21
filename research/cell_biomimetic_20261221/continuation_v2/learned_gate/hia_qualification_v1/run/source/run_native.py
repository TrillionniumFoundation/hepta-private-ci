"""Single actual f0 pass on fixed prepared observations; existing build, no fit."""
import argparse,ctypes,json,os,platform,resource,struct,time,traceback
from pathlib import Path
from common import (Q,LIMIT,TOTAL,FAMILIES,EPISODES,EVENTS,STUDY_FREEZE,EVIDENCE_MANIFEST,
    VERIFICATION,BOUND_HEADS,require,read_pin,flat_pins,admit_source,admit_native,heads,
    workspace,output_empty,dump,manifest,digest)
PREFIX=b"\xa7"*16
SUFFIX=b"\x7a"*16

def input_groups(directory,pin,source,source_pin):
    raw=read_pin(directory/"MANIFEST.json",pin)
    pins=flat_pins(json.loads(raw))
    item=pins["PREPARATION_RESULT.json"]
    report=json.loads(read_pin(directory/item["path"],item["sha256"],item["bytes"]))
    require(report["status"]=="PASS_PINNED_INPUTS_AND_REFERENCE_ONLY" and
            report["qualification_source_freeze_sha256"]==source_pin and
            report["study_source_freeze_sha256"]==STUDY_FREEZE and
            report["evidence_manifest_sha256"]==EVIDENCE_MANIFEST and
            report["verification_sha256"]==VERIFICATION and
            report["bound_heads_sha256"]==BOUND_HEADS and report["rows_written"]==TOTAL,"prepared input identity")
    expected=[f"cases_s{s}_{family}.jsonl" for s in range(8) for family in FAMILIES]
    require(set(pins)==set(expected)|{"PREPARATION_RESULT.json"},"exact complete prepared members")
    result=[]
    for seed in range(8):
        for family in FAMILIES:
            name=f"cases_s{seed}_{family}.jsonl";entry=pins[name]
            rows=[json.loads(line) for line in read_pin(directory/name,entry["sha256"],entry["bytes"]).splitlines()]
            expected_ids=[f"s{seed}:{family}:e{episode}:t{event}" for episode in EPISODES for event in EVENTS]
            require(len(rows)==32 and [r["id"] for r in rows]==expected_ids,"predeclared ordered sample selection")
            result.append((seed,family,rows))
    return raw,result

def emit(stream,row):
    stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
    stream.flush();os.fsync(stream.fileno())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs",required=True,type=Path)
    ap.add_argument("--input-manifest-sha256",required=True)
    ap.add_argument("--build",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--reviewed-freeze",required=True)
    args=ap.parse_args()
    all_started=time.perf_counter_ns();all_cpu=time.process_time_ns()
    source=Path(__file__).resolve().parent
    admit_source(source,args.reviewed_freeze)
    require(platform.system()=="Linux" and platform.machine()=="x86_64" and
            ctypes.sizeof(ctypes.c_void_p)==8,"fixed Linux x86_64 process")
    bound=heads(source)
    input_manifest,groups=input_groups(args.inputs,args.input_manifest_sha256,source,args.reviewed_freeze)
    provenance=admit_native(args.build)
    # Admission of EVERY prepared case precedes dlopen and every native call.
    for seed,family,rows in groups:
        for row in rows:
            x=row["features_q24"];scores=row["expected_scores_q24"]
            require(row["seed_index"]==seed and row["family"]==family and
                    row["head_source_sha256"]==bound[seed]["native_source_sha256"],"case head identity")
            require(len(x)==4 and all(type(v) is int and -LIMIT<=v<=LIMIT for v in x),"four bounded Q24 observations")
            require(len(scores)==5 and all(type(v) is int and -LIMIT<=v<=LIMIT for v in scores) and scores[3:]==[0,0],"five bounded score rows")
            require(row["expected_return"]==48 and
                    row["expected_output_hex"]==struct.pack("<5qQ",*scores,0).hex(),"complete expected output framing")
    require(not args.out.exists(),"create-only native qualification output; no resume/retry")
    admission_wall=time.perf_counter_ns()-all_started
    admission_cpu=time.process_time_ns()-all_cpu
    args.out.mkdir(parents=True)
    started=time.perf_counter_ns();cpu=time.process_time_ns()
    begun=returned=successful=rejected=0;native_ns=0;error=None
    dump(args.out/"NATIVE_ADMISSION.json",dict(provenance,
        qualification_source_freeze_sha256=args.reviewed_freeze,
        input_manifest_sha256=args.input_manifest_sha256,planned_calls=TOTAL,
        source_bytes_per_head=100,workspace_bytes=48,output_bytes=48,
        simultaneous_payload_bytes=196,guarded_payload_bytes=292,
        no_training=True,no_new_build=True,no_mem_commands=True))
    with (args.out/"PREPARED_MANIFEST.json").open("xb") as f:f.write(input_manifest)
    try:
        handle=ctypes.CDLL(provenance["library_path"])
        function=handle.f0
        function.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3
        function.restype=ctypes.c_uint32
        for seed,family,rows in groups:
            head_source=bytes.fromhex(bound[seed]["native_source_hex"])
            trace_path=args.out/f"trace_s{seed}_{family}.jsonl"
            with trace_path.open("x",encoding="utf-8") as trace:
                for row in rows:
                    buffers=(head_source,output_empty(),workspace(row["features_q24"]))
                    allocated=[ctypes.create_string_buffer(PREFIX+b+SUFFIX,len(b)+32) for b in buffers]
                    addresses=[ctypes.addressof(item) for item in allocated]
                    require(all(addresses[i]+len(allocated[i])<=addresses[j] or
                                addresses[j]+len(allocated[j])<=addresses[i]
                                for i in range(3) for j in range(i)),"owned disjoint buffers")
                    before=[bytes(item).hex() for item in allocated]
                    call=begun+1
                    emit(trace,{"event":"before","call":call,"id":row["id"],
                        "head_source_sha256":row["head_source_sha256"],"payload_lengths":[100,48,48],
                        "guarded_buffers_hex":before})
                    begun+=1
                    arguments=[value for address,raw in zip(addresses,buffers)
                               for value in (address+16,len(raw))]
                    t=time.perf_counter_ns()
                    status=int(function(*arguments))
                    elapsed=time.perf_counter_ns()-t
                    returned+=1;native_ns+=elapsed
                    after=[bytes(item) for item in allocated]
                    payload=[value[16:-16] for value in after]
                    guards=all(value[:16]==PREFIX and value[-16:]==SUFFIX for value in after)
                    emit(trace,{"event":"after","call":call,"id":row["id"],"return_u32":status,
                        "native_ns":elapsed,"guarded_buffers_hex":[value.hex() for value in after],
                        "guards_intact":guards})
                    rejected+=int(status in (0xffffffff,0xfffffffe))
                    require(guards and payload[0]==buffers[0] and payload[2]==buffers[2],"source/workspace/guards unchanged")
                    require(status==48 and payload[1].hex()==row["expected_output_hex"],"exact five-row output")
                    scores=list(struct.unpack("<5qQ",payload[1]))
                    winner=max(range(3),key=lambda k:scores[k])
                    ordered=sorted(scores[:3]);gap=ordered[-1]-ordered[-2]
                    conservative=0 if gap<=Q//8 else winner
                    require(winner==row["saved_q24_action"] and
                            conservative==row["saved_margin_action"] and
                            gap==row["saved_q24_gap"] and scores[3:]==[0,0,0],"original actions and zero auxiliary semantics")
                    successful+=1
            require(trace_path.stat().st_size<480000,"trace blob budget")
        require(begun==returned==successful==TOTAL and rejected==0,"complete frozen native qualification")
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    report={"status":"PASS_NATIVE_FIXED_OBSERVATIONS_VERIFICATION_PENDING" if error is None else "FAILED_OR_INCOMPLETE",
        "qualification_source_freeze_sha256":args.reviewed_freeze,
        "input_manifest_sha256":args.input_manifest_sha256,
        "library_sha256":provenance["library_sha256"],"new_builds":0,"new_fits":0,"rng_draws":0,
        "native_calls_completed":returned,"native_call_started_upper_bound":begun,
        "calls_with_unresolved_outcome":begun-returned,"successful_calls":successful,"rejection_calls":rejected,
        "actual_native_calls":returned if begun==returned else None,
        "native_call_count_interval":[returned,begun],"planned_calls":TOTAL,
        "ffi_native_ns_sum":native_ns,"wall_ns":time.perf_counter_ns()-started,
        "process_cpu_ns":time.process_time_ns()-cpu,
        "admission_wall_ns":admission_wall,"admission_process_cpu_ns":admission_cpu,
        "total_wall_ns_after_cli_through_native_report":time.perf_counter_ns()-all_started,
        "total_process_cpu_ns_same_scope":time.process_time_ns()-all_cpu,
        "process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        "successful_calls_dot_term_multiplications":successful*40,
        "successful_calls_bias_scale_multiplications":successful*10,
        "successful_calls_dot_accumulations":successful*40,
        "scope":"fixed original 1536 observations and eight heads; numeric qualification only",
        "cost_limits":"source-level dot/bias counts, not full hardware FLOPs; process clocks include trace fsync and exclude source/input admission",
        "RSS_scope":"this process highwater including imports/admission; not simultaneous whole-system RSS",
        "realized_new_mem_commands":0,"production_adoptions":0,"RSI_evidence":False,"error":error}
    dump(args.out/"NATIVE_RESULT.json",report)
    manifest(args.out)
    print(json.dumps(report,sort_keys=True),flush=True)
    if error is not None:raise SystemExit(1)
if __name__=="__main__":main()
