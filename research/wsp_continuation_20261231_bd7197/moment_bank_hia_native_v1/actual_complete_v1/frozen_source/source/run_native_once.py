"""One independently admitted raw-F32 native run; external timeout 35s + 2s required."""
import argparse, hashlib, json, os, platform, resource, signal, struct, sys, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXECUTION_ID="bd719729-moment-bank-q29-native-v1-once"
Q=1<<29
COUNT=1446
MAGIC=0x314B4E41424D4D48
BANK_SHA="c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8"
LIBRARY_SHA="54cd889b766c76ffc805cd70355ee73adc568010ab7128c0d835e04822e06f6e"
FEATURE_SHA="c1bfc5fbf6af37884bc163b6562be3eca3fd51dc05f6912ca4ee2bb791c938cc"
OUTPUT_BYTES=64+COUNT*48
def need(value,message):
    if not value:raise ValueError(message)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def durable(path,raw):
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(str(path.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def write_json(path,value):durable(path,(json.dumps(value,indent=2,sort_keys=True)+"\n").encode())
def checked_file(desc):
    rel=Path(desc["path"])
    need(not rel.is_absolute() and ".." not in rel.parts,"Relative frozen path")
    p=ROOT/rel
    need(p.is_file() and not p.is_symlink(),"Regular frozen file")
    raw=p.read_bytes()
    need(len(raw)==desc["bytes"] and digest(raw)==desc["sha256"],"Frozen identity: "+str(rel))
    return raw
def finite_f64_ratio(word):
    s=-1 if word>>63 else 1;e=(word>>52)&2047;f=word&((1<<52)-1)
    need(e!=2047,"Nonfinite stored word")
    if e==0:n,p=f,-1074
    else:n,p=(1<<52)|f,e-1075
    n*=s
    return (n<<p,1) if p>=0 else (n,1<<(-p))

def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--admission",type=Path,required=True)
    parser.add_argument("--admission-sha256",required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(25,25))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    def alarm(sig,frame):raise TimeoutError("30s worker deadline")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGTERM,alarm)
    signal.setitimer(signal.ITIMER_REAL,30)
    need(platform.system()=="Linux" and platform.machine().lower() in ("x86_64","amd64") and sys.byteorder=="little","Host domain")
    admission_raw=args.admission.read_bytes()
    need(digest(admission_raw)==args.admission_sha256,"Admission identity")
    a=json.loads(admission_raw)
    need(a["schema"]=="hepta.moment-bank-q29.execution-admission.v1" and a["admitted"] is True,"New admission required")
    need(a["execution_id"]==EXECUTION_ID and a["production_adoption_count"]==0,"Execution scope")
    need(a["external_wall_seconds"]==35 and a["external_kill_grace_seconds"]==2,"Outer deadline")
    freeze_raw=(ROOT/"SOURCE_FREEZE.json").read_bytes()
    need(digest(freeze_raw)==a["source_freeze_sha256"],"Source freeze identity")
    freeze=json.loads(freeze_raw)
    need(freeze["schema"]=="hepta.moment-bank-q29.source-input-freeze.v1","Freeze schema")
    bypath={x["path"]:x for x in freeze["files"]};consumed={}
    need(len(bypath)==len(freeze["files"]),"Duplicate paths")
    for desc in freeze["files"]:checked_file(desc)
    def get(path):
        raw=checked_file(bypath[path]);consumed[path]=bypath[path];return raw
    review_raw=checked_file(a["independent_source_review"]);review=json.loads(review_raw)
    need(review["schema"]=="hepta.moment-bank-q29.independent-source-review.v1" and review["review_pass"] is True and review["source_freeze_sha256"]==digest(freeze_raw),"Independent source review")
    need(a["bank_sha256"]==BANK_SHA and a["library_sha256"]==LIBRARY_SHA,"Input/library scope")
    bank=get("inputs/MOMENT_HEADS_F32LE.bin");features=get("inputs/FEATURES_I64_DIV4.bin")
    need(len(bank)==69408 and digest(bank)==BANK_SHA,"Original raw F32 bank")
    need(len(features)==192 and digest(features)==FEATURE_SHA,"Four original feature laws")
    old=json.loads(get("inputs/V8_RESULT.json"))
    prior_review=json.loads(get("inputs/V8_FULL_INDEPENDENT_REVIEW.json"))
    get("inputs/V8_ACTUAL_RETURN_RECEIPT.json")
    need(old["completed"] is True and old["scientific_qualification_pass"] is True,"Original result")
    need(prior_review["review_pass"] is True and prior_review["scientific_result_evidence_pass"] is True and prior_review["all_5784_saved_law_cases_verified"] is True and prior_review["actual_memory_raw_sha256"]==BANK_SHA,"Original evidence qualification")
    cases=[]
    for li in range(4):
        rows=[]
        for chunk in range(3):rows.extend(json.loads(line) for line in get(f"inputs/laws/LAW_{li}_CASES_{chunk}.jsonl").decode().splitlines())
        need(len(rows)==COUNT and all(x["law_index"]==li and x["tree_index"]==j for j,x in enumerate(rows)),"Saved complete row order")
        cases.append(rows)
    library_path=ROOT/"build_prepare_r5/moment_bank_q29.so"
    need(digest(get("build_prepare_r5/moment_bank_q29.so"))==LIBRARY_SHA,"Library identity")
    build=json.loads(get("build_prepare_r5/BUILD_PREPARATION.json"))
    need(build["status"]=="built_not_executed" and build["target_elf_load_attempts"]==0,"Build metadata")
    out=ROOT/"actual_once";out.mkdir(exist_ok=False)
    write_json(out/"INTENT.json",dict(schema="hepta.moment-bank-q29.native-intent.v1",execution_id=EXECUTION_ID,
        admission_sha256=args.admission_sha256,source_freeze_sha256=digest(freeze_raw),bank_sha256=BANK_SHA,
        library_sha256=LIBRARY_SHA,planned_native_calls=4,native_heads=5784,production_adoption_count=0,
        pid=os.getpid(),pgid=os.getpgrp(),worker_seconds=30,outer_seconds=35,kill_grace_seconds=2,
        host=dict(system=platform.system(),machine=platform.machine(),python=sys.version,byteorder=sys.byteorder)))
    durable(out/"ADMISSION_CONSUMED.json",admission_raw)
    durable(out/"INDEPENDENT_REVIEW_CONSUMED.json",review_raw)
    durable(out/"FREEZE_CONSUMED.json",freeze_raw)
    report=dict(schema="hepta.moment-bank-q29.native-result.v1",execution_id=EXECUTION_ID,status="running",
        scientific_qualification_pass=False,production_adoption_count=0,native_call_attempts=0,
        native_call_returns=0,qualified_laws=[],saved_row_bit_comparisons=0,
        integer_interval_certificates_checked=0,new_environment_reference_calls=0,new_samples=0,
        training_steps=0,hardware_floating_opcode_claim=False,math_sqrt_reference_calls=0)
    try:
        import ctypes
        class Guarded:
            def __init__(self,raw,canary):
                self.raw=raw;self.guard=bytes([canary])*16
                self.initial=self.guard+raw+self.guard
                self.memory=ctypes.create_string_buffer(self.initial,len(self.initial))
                self.allocation=ctypes.addressof(self.memory);self.address=self.allocation+16
            def image(self):return ctypes.string_at(self.allocation,len(self.initial))
            def data(self):return ctypes.string_at(self.address,len(self.raw))
            def intact(self):
                x=self.image();return x[:16]==self.guard and x[-16:]==self.guard
        weights=Guarded(bank,0x91)
        dll=ctypes.CDLL(str(library_path),mode=ctypes.RTLD_LOCAL)
        kernel=dll.moment_bank_q29
        kernel.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;kernel.restype=ctypes.c_uint64
        for li in range(4):
            inputs=Guarded(features[li*48:(li+1)*48],0x73)
            outputs=Guarded(bytes(OUTPUT_BYTES),0xB7)
            ranges=sorted((x.allocation,x.allocation+len(x.initial)) for x in (weights,inputs,outputs))
            need(all(left[1]<=right[0] for left,right in zip(ranges,ranges[1:])),"Disjoint allocations")
            report["native_call_attempts"]+=1
            write_json(out/f"CALL_{li}_INTENT.json",dict(law=li,attempt=report["native_call_attempts"],
                bank_sha256=digest(weights.data()),bank_address=str(weights.address),
                feature_sha256=digest(inputs.raw),output_bytes=OUTPUT_BYTES))
            returned=int(kernel(weights.address,len(bank),inputs.address,48,outputs.address,OUTPUT_BYTES))
            report["native_call_returns"]+=1
            raw=outputs.data();durable(out/f"LAW_{li}_NATIVE_OUTPUT.bin",raw)
            write_json(out/f"CALL_{li}_RETURN.json",dict(law=li,return_u64=str(returned),abi_status=returned>>32,
                core_status=returned&0xffffffff,output_sha256=digest(raw),weights_unchanged=weights.image()==weights.initial,
                features_unchanged=inputs.image()==inputs.initial,output_canaries_intact=outputs.intact(),
                bank_same_allocation=ctypes.addressof(weights.memory)==weights.allocation))
            need(weights.image()==weights.initial and inputs.image()==inputs.initial and outputs.intact(),"Read-only and canary invariants")
            need(returned==0,"Native invalid domain/ABI or ambiguous optimum")
            magic,version,count,best,bestlo,besthi,gap,status=struct.unpack_from("<8Q",raw)
            need((magic,version,count,status)==(MAGIC,1,COUNT,0) and best<COUNT and gap>0,"Native success header")
            lows=[];highs=[]
            for ti,oldcase in enumerate(cases[li]):
                mb,qb,M,S,lo,hi=struct.unpack_from("<6Q",raw,64+ti*48)
                need([f"{mb:016x}",f"{qb:016x}"]==oldcase["actual_binary64_bits_hex"][:2],"Saved F64 dot bit mismatch")
                report["saved_row_bit_comparisons"]+=2
                mn,md=finite_f64_ratio(mb);sn,sd=finite_f64_ratio(qb)
                need(mn*Q==-M*md and sn*Q==S*sd,"Signed mean/scaled-loss and second-moment binding")
                need(M<=33*(1<<26) and S<=17*Q and S*Q>=M*M,"Moment domain; no variance clamp")
                rad=Q*Q+S*Q-M*M;t=lo-10*M
                need(0<=rad<1<<63 and t>=0 and t*t<=rad<(t+1)*(t+1),"Integer sqrt certificate")
                need(hi==lo+(0 if t*t==rad else 1),"Interval width")
                # Stored actual V8 objective only; no new sqrt/dot reference.
                fn,fd=finite_f64_ratio(int(oldcase["actual_binary64_bits_hex"][3],16))
                low_n,high_n,den=Q-hi,Q-lo,10*Q
                need((low_n*fd-fn*den)*10**12<=den*fd and (fn*den-high_n*fd)*10**12<=den*fd,"Saved objective outside fixed 1e-12-expanded interval")
                report["integer_interval_certificates_checked"]+=1
                lows.append(lo);highs.append(hi)
            need(bestlo==lows[best] and besthi==highs[best],"Selected record identity")
            actual_gap=min(lows[i]-besthi for i in range(COUNT) if i!=best)
            need(actual_gap==gap and actual_gap>0,"All 1445 alternative intervals must strictly lose")
            prior=old["law_summaries"][li]
            need(best==prior["selected_actual_f32_tree_index"] and best in prior["exact_global_best_tree_indices"],"Native decision not in saved true-law optimum")
            report["qualified_laws"].append(dict(law_index=li,selected_tree=int(best),gap_cost_integer=str(gap),
                objective_gap_lower_numerator=str(gap),objective_gap_denominator=str(10*Q),
                all_original_mean_second_bits_match=True,strict_native_F_interval_winner=True,
                member_of_original_true_law_optimum=True))
            write_json(out/f"LAW_{li}_QUALIFICATION.json",report["qualified_laws"][-1])
        for desc in freeze["files"]:checked_file(desc)
        need(digest(args.admission.read_bytes())==args.admission_sha256,"Admission changed")
        checked_file(a["independent_source_review"])
        need(report["native_call_attempts"]==report["native_call_returns"]==4 and report["saved_row_bit_comparisons"]==11568 and report["integer_interval_certificates_checked"]==5784,"Final physical and verification counts")
        report["control_flow_derived_success_counts"]=dict(native_dual_output_heads=5784,
            native_F32_word_decodes=69408,native_F32_byte_loads=277632,native_feature_byte_loads=555264,
            i64_multiplications_for_dots=69408,i64_additions_for_dots=69408,native_integer_sqrt_calls=5784,
            native_sqrt_bisection_iterations=185088,native_output_bytes=277888,
            hardware_float_instructions_required=0,counts_are_hardware_instrumented=False)
        need(time.monotonic()-started<30,"Worker deadline exhausted before qualification")
        report["status"]="completed";report["scientific_qualification_pass"]=True
    except BaseException as exc:
        report.update(status="failed",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds_from_body_entry"]=time.monotonic()-started
        report["consumed_frozen_files"]=[consumed[k] for k in sorted(consumed)]
        usage=resource.getrusage(resource.RUSAGE_SELF)
        report["resource_usage"]=dict(cpu_user=usage.ru_utime,cpu_system=usage.ru_stime,maxrss_kib=usage.ru_maxrss)
        write_json(out/"RESULT.json",report)
        signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(dict(status=report["status"],native_call_returns=4,qualified_laws=4,production_adoption_count=0)))

if __name__=="__main__":main()
