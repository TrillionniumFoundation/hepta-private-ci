"""One saved-only exact affine certificate. No candidate, score, model, or native execution."""
import time
ENTRY=time.monotonic()
import resource,signal
for k,c in ((resource.RLIMIT_CPU,15),(resource.RLIMIT_AS,256<<20),(resource.RLIMIT_FSIZE,12<<20),(resource.RLIMIT_CORE,0)):
    resource.setrlimit(k,(c,c))
def alarm(_s,_f):raise TimeoutError("Whole saved-only analysis deadline")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,20)
import argparse,gzip,hashlib,io,json,math,os,struct,sys,traceback
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RUN_ID="bd719729-ray-whole-interval-saved-certificate-v1-once"
FAMILIES=("static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch")
REPRESENTATIONS=("hcsn","ewma")
GAMMA=Fraction(99,2**53-99)
TINY=Fraction(196,2**1074)
EPSILON=Fraction(5795789545137829,2535301200456458802993406410752)
WORDS={"hcsn":(0x3bfdbf33,0x3c0338af),"ewma":(0x3c2d40cd,0x3c2e248a)}
COUNTS=dict(saved_panel_rows_parsed=0,q_tail_binary64_values_consumed=0,
    saved_head_records_parsed=0,saved_candidate_records_validated=0,saved_probe_records_ignored=0,
    halfword_metadata_decodes=0,endpoint_margin_certificates=0,affine_pair_certificates=0,
    exact_saved_max_readout_enclosures_checked=0,explicit_scientific_RNG_calls=0,
    candidate_materializations=0,score_calls=0,head_calls=0,model_calls=0,native_calls=0,
    original_guard_calls=0,posterior_reference_calls=0,feature_dot_products=0,
    parameter_trials=0,new_samples=0,training_steps=0,optimizer_calls=0,
    labels_accessed_by_analysis=0,full_q_vector_arithmetic=0)
def need(v,m):
    if not v:raise ValueError(m)
def deadline():
    if time.monotonic()-ENTRY>=20:raise TimeoutError("Total 20 second success deadline")
def sha(b):return hashlib.sha256(b).hexdigest()
def strict(raw):
    def pairs(v):
        d={}
        for k,x in v:
            need(k not in d,"Duplicate JSON key");d[k]=x
        return d
    def bad(v):raise ValueError("Nonfinite JSON token")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def fraction(v):
    need(type(v) is str and len(v)<=4096,"Bounded exact rational text")
    f=Fraction(v);need(str(f)==v,"Canonical exact rational")
    return f
def bound(d):
    need(type(d) is dict and set(d)=={"path","bytes","sha256"},"Exact descriptor keys")
    p=Path(d["path"]);need(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink(),"Regular input")
    b=p.read_bytes();need(len(b)==d["bytes"] and sha(b)==d["sha256"],"Input identity "+p.name)
    return b
def durable(path,raw):
    deadline();need(len(raw)<=12<<20,"Per artifact bound")
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    deadline()
def write_json(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    durable(path,raw);return dict(path=path.name,bytes=len(raw),sha256=sha(raw))
def half_value(word):
    need(type(word) is int and 0<word<0x7f800000,"Positive finite canonical F32 word")
    value=struct.unpack("<f",struct.pack("<I",word))[0]
    need(math.isfinite(value) and value>0,"Positive binary32")
    COUNTS["halfword_metadata_decodes"]+=1
    return Fraction.from_float(value)
def forbid(event,args):
    if event in ("subprocess.Popen","os.system","os.posix_spawn","os.fork","os.forkpty","os.exec") or event.startswith("socket."):
        raise RuntimeError("No process or network in saved certificate")
    if event=="import" and args and str(args[0]).split(".")[0] in ("numpy","scipy","torch","ctypes","random","secrets"):
        raise RuntimeError("No numerical runtime, native loading, or RNG module")
def read_panel(raw):
    rows=[]
    total=0
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as f:
        while True:
            line=f.readline(131073)
            if not line:break
            total+=len(line);need(len(line)<=131072 and total<=32<<20 and len(rows)<1536,"Fixed saved stream bound")
            r=strict(line);k=len(rows);g=k//256;pair=k%256//2;mirror=1 if k%2==0 else -1
            seed=2026123100+100000*g+pair;rid=2*seed+int(mirror==-1)
            need((r["scenario"],r["scenario_index"],r["pair"],r["seed"],r["mirror"],r["row_id"])==
                 (FAMILIES[g],g,pair,seed,mirror,rid),"Original row identity and order")
            q=r["joint"];need(type(q) is list and len(q)==24,"Original 24-state q record")
            vals=[]
            for x in q[22:24]:
                need(type(x) in (int,float) and math.isfinite(float(x)) and float(x)>=0,"Finite nonnegative q tail")
                vals.append(Fraction.from_float(float(x)))
                COUNTS["q_tail_binary64_values_consumed"]+=1
            rows.append(dict(index=k,row_id=rid,scenario=FAMILIES[g],pair=pair,mirror=mirror,qplus=vals[0],qminus=vals[1]))
            COUNTS["saved_panel_rows_parsed"]+=1
            if k%128==0:deadline()
    need(len(rows)==1536,"Exactly the original saved panel")
    return rows
def environment(expected):
    need(sys.version==expected["python_version"] and list(sys.version_info[:3])==expected["python_version_info"],"Fixed Python")
    need(sys.byteorder=="little" and dict(zip(("sysname","nodename","release","version","machine"),os.uname()))==expected["uname"],"Fixed host ABI")
    need(str(Path(sys.executable).resolve())==expected["python_executable"]["path"],"Fixed interpreter")
    bound(expected["python_executable"])
    os.sched_setaffinity(0,{0});need(os.sched_getaffinity(0)=={0},"One fixed CPU")
    return dict(python_version=sys.version,uname=list(os.uname()),cpu_affinity=[0],stdlib_only=True)
def main():
    out=None;consumed=[];artifact=None;code=1;logfile=None
    try:
        os.umask(0o077)
        ap=argparse.ArgumentParser()
        for key in ("freeze","freeze-sha256","admission","admission-sha256"):ap.add_argument("--"+key,required=True)
        args=ap.parse_args()
        need(Path(args.freeze).resolve()==ROOT/"SOURCE_FREEZE.json","Local immutable freeze")
        freeze_raw=Path(args.freeze).read_bytes();need(sha(freeze_raw)==args.freeze_sha256,"Freeze hash")
        freeze=strict(freeze_raw)
        need(freeze["schema"]=="hepta.posterior-ray-whole-interval.source-freeze.v1" and freeze["execution_id"]==RUN_ID,"New analysis identity")
        expected_files={}
        for entry in freeze["files"]:
            d=entry["descriptor"];need(d["path"] not in expected_files,"Unique frozen input")
            raw=bound(d);consumed.append((d,raw));expected_files[d["path"]]=d
        need(str(Path(__file__).resolve()) in expected_files,"Actual executable included in freeze")
        admission_raw=Path(args.admission).read_bytes();need(sha(admission_raw)==args.admission_sha256,"Root admission hash")
        a=strict(admission_raw)
        need(a["schema"]=="hepta.posterior-ray-whole-interval.admission.v1" and a["execution_id"]==RUN_ID and
             a["scientific_execution_authorized"] is True and a["freeze_sha256"]==args.freeze_sha256,"Separate root-only analysis lease")
        need(a["budget"]==dict(success_wall_seconds=20,external_wall_seconds=25,cpu_seconds=15,address_space_bytes=256<<20,
             external_memory_bytes=384<<20,external_cpu_quota_percent=100,maximum_output_bytes=12<<20),"New bounded saved-only budget")
        need(a["root_assertions"]==dict(actual_endpoint_evidence_accepted=True,original_science_unchanged=True,
             no_scientific_replay=True,no_parameter_selection=True,no_production_adoption=True),"Scope acceptance")
        for role in ("source_review","endpoint_actual_review","metadata_receipt"):
            d=a[role];raw=bound(d);consumed.append((d,raw))
            if role.endswith("_review"):
                need(strict(raw).get("review_pass") is True,"Independent review passed")
        review=strict(bound(a["source_review"]))
        need(review["source_freeze_sha256"]==args.freeze_sha256 and review["scientific_execution_admitted"] is True,"This source qualified")
        metadata=strict(bound(a["metadata_receipt"]))
        need(metadata["schema"]=="hepta.posterior-ray-whole-interval.materialization.v1" and
             metadata["status"]=="completed_metadata_only" and metadata["source_freeze_sha256"]==args.freeze_sha256 and
             metadata["bound_file_count"]==len(expected_files) and metadata["worker_imports"]==0 and
             metadata["saved_row_decodes"]==0 and metadata["scientific_calls"]==0,"Actual metadata qualification")
        need(a["output_directory"]==str(ROOT/"actual_once") and not (ROOT/"actual_once").exists(),"Single unused output identity")
        raw=bound(expected_files[str(ROOT/"INPUT_BINDINGS.json")]);bindings=strict(raw)
        need(bindings["schema"]=="hepta.posterior-ray-whole-interval.inputs.v1","Bound saved inputs")
        actual_review=strict(bound(a["endpoint_actual_review"]))
        need(actual_review["bindings"]["original_result"]["sha256"]==bindings["saved"]["endpoint_result"]["sha256"],"Actual review covers these original endpoint results")
        for d in bindings["saved"].values():need(expected_files.get(d["path"])==d,"Complete consumer closure")
        eraw=bound(expected_files[str(ROOT/"ENVIRONMENT_BINDING.json")]);env=strict(eraw)
        observed_env=environment(env)
        need(not any(x in sys.modules for x in ("numpy","scipy","torch","ctypes","random","secrets")),"No numerical module imported")
        sys.addaudithook(forbid)
        out=ROOT/"actual_once";out.mkdir(mode=0o700,exist_ok=False)
        write_json(out/"INTENT.json",dict(execution_id=RUN_ID,source_freeze_sha256=args.freeze_sha256,
            admission_sha256=args.admission_sha256,pid=os.getpid(),ppid=os.getppid(),
            process_start_monotonic=ENTRY,success_deadline=ENTRY+20,scientific_calls=0,
            scope="Saved affine scalar certificates, not head/model/reference replay"))
        saved={k:bound(d) for k,d in bindings["saved"].items()}
        result=strict(saved["endpoint_result"]);outer=strict(saved["endpoint_outer"]);ray=strict(saved["ray_result"])
        need(result["status"]=="completed_endpoint_evaluation" and result["always_restore_pass"] is True and result["production_adoptions"]==0,"Original completed always-restore result")
        need(outer["status"]=="completed" and outer["evaluation_accepted"] is True and
             outer["returncode"]==0 and outer["child_reaped"] is True and not outer["timeout"],"Original completed physical owner")
        need(result["historical_strict_v5_status"]=="FAILED" and result["historical_360_seconds_status"]=="CLOSED_FAILED","Historical failure identities retained")
        need(result["counts"]["candidate_head_returns"]==3072 and result["counts"]["native_field_returns"]==4,"Original execution counts")
        params={}
        for rep in REPRESENTATIONS:
            rp=ray["probes"][rep];cb=result["candidate_bindings"][rep];nq=result["numeric_qualification"][rep]
            w0,w1=WORDS[rep];a0=2*half_value(w0);a1=2*half_value(w1);delta=a1-a0
            need(a0>0 and delta>=0 and rp["original_a_pass"] is True and
                 rp["numerical_centering_pass"] is True and rp["all_12_q_pairs_nonnegative_antisymmetric_pass"] is True,"Original structural qualification")
            need(rp["first"]["half_word"]==hex(w0) and rp["last"]["half_word"]==hex(w1) and
                 fraction(rp["original_a_exact"])==a0 and fraction(rp["last"]["effective_a_exact"])==a1,"Same two train-only endpoints")
            need(cb["endpoint_half_word"]==hex(w1) and fraction(cb["effective_a_exact"])==a1 and
                 cb["old_sha256"]==rp["original_candidate_sha256"] and cb["parent_sha256"]==rp["original_parent_sha256"] and
                 cb["changed_word_indices"]==[46,47,94,95] and cb["unchanged_other_words"]==92,"Exactly the four-word ray")
            need(result["original_guards"][rep]["accepted"] is True and result["original_guards"][rep]["protected_rows"]==354,"Original guard passed")
            eps=fraction(nq["epsilon_exact"]);l1=fraction(nq["q_weight_l1_exact"])
            need(eps==EPSILON and eps<=Fraction(1,10**12) and l1>=2*a1 and
                 fraction(nq["ideal_q_transfer_bound_exact"])==eps*l1 and nq["ideal_q_transfer_pass"] is True,"Original uniform-q bound")
            params[rep]=dict(a0=a0,a1=a1,delta=delta,l1=l1,l0=l1-2*delta,
                t1=eps*l1,t0=eps*(l1-2*delta),candidate_sha256=cb["candidate_sha256"],
                word0=w0,word1=w1,canonical_word_count=w1-w0+1)
        rows=read_panel(saved["panel"])
        summaries={rep:dict(rows=0,proved_rows=0,unproved_rows=0,unproved_row_ids=[],minimum_combined_margin=None,
            minimum_combined_margin_row=None,minimum_combined_margin_endpoint=None) for rep in REPRESENTATIONS}
        seen=set();probe_seen=[];logfile=(out/"ROW_CERTIFICATES.jsonl").open("xb");logsha=hashlib.sha256();logbytes=0
        lines=saved["head_log"].splitlines();need(len(lines)==3076,"Original 3072 candidate plus four probe records")
        for line in lines:
            need(len(line)<=16384,"Bounded original head record")
            r=strict(line);COUNTS["saved_head_records_parsed"]+=1
            if r["kind"]=="restore_probe":
                probe_seen.append((r["owner_id"],r["phase"]));COUNTS["saved_probe_records_ignored"]+=1;continue
            need(r["kind"]=="candidate_head","Only original head kinds")
            rep=r["representation"];idx=r["index"]
            need(rep in REPRESENTATIONS and type(idx) is int and 0<=idx<1536 and (rep,idx) not in seen,"Unique candidate row")
            seen.add((rep,idx));row=rows[idx];p=params[rep]
            need((r["row_id"],r["scenario"],r["pair"],r["mirror"])==(row["row_id"],row["scenario"],row["pair"],row["mirror"]),"Head/panel row identity")
            need(r["candidate_sha256"]==p["candidate_sha256"] and r["generation"]=="1","Original candidate identity")
            S1=fraction(r["exact_stored_score"]);B1=fraction(r["readout_bound_exact"]);T1=fraction(r["ideal_q_transfer_bound_exact"])
            need(B1>=TINY and T1==p["t1"],"Original exact bounds")
            rawscore=bytes.fromhex(r["score_f64le_hex"]);need(len(rawscore)==8,"Saved binary64 score bytes")
            score=struct.unpack("<d",rawscore)[0];need(math.isfinite(score),"Saved score finite")
            need(abs(Fraction.from_float(score)-S1)<=B1,"Saved observed readout lies in its original exact enclosure")
            COUNTS["exact_saved_max_readout_enclosures_checked"]+=1
            sigma=1 if score>0 else (-1 if score<0 else 0)
            z=row["qplus"]-row["qminus"];qsum=row["qplus"]+row["qminus"]
            S0=S1-p["delta"]*z;B0=B1-GAMMA*p["delta"]*qsum;T0=p["t0"]
            need(B0>=TINY and B0<=B1 and 0<=T0<=T1 and p["l0"]>=0,"Affine endpoint bounds remain valid")
            C0=sigma*S0-B0-T0;C1=sigma*S1-B1-T1
            proved=bool(sigma and C0>0 and C1>0)
            COUNTS["endpoint_margin_certificates"]+=2;COUNTS["affine_pair_certificates"]+=1
            record=dict(representation=rep,index=idx,row_id=row["row_id"],scenario=row["scenario"],
                saved_max_strict_sign=sigma,q_tail_difference_exact=str(z),q_tail_sum_exact=str(qsum),
                a0_exact=str(p["a0"]),amax_exact=str(p["a1"]),combined_margin_a0_exact=str(C0),
                combined_margin_amax_exact=str(C1),minimum_over_entire_interval_endpoint=("a0" if C0<=C1 else "amax"),
                all_canonical_halfwords_proved=proved,unproved_means_counterexample=False,
                score_value_constancy_claimed=False,ideal_q_scope="Exact real linear readout under the original uniform-error q model")
            b=(json.dumps(record,separators=(",",":"),allow_nan=False)+"\n").encode()
            logbytes+=len(b);need(logbytes<=10<<20,"Saved certificate output budget")
            logfile.write(b);logsha.update(b)
            st=summaries[rep];st["rows"]+=1;st["proved_rows"]+=int(proved);st["unproved_rows"]+=int(not proved)
            if not proved:st["unproved_row_ids"].append(row["row_id"])
            for endpoint,m in (("a0",C0),("amax",C1)):
                if st["minimum_combined_margin"] is None or m<st["minimum_combined_margin"]:
                    st["minimum_combined_margin"]=m;st["minimum_combined_margin_row"]=row["row_id"];st["minimum_combined_margin_endpoint"]=endpoint
            COUNTS["saved_candidate_records_validated"]+=1
            if idx%128==0:deadline()
        logfile.flush();os.fsync(logfile.fileno());logfile.close();logfile=None
        need(seen=={(r,i) for r in REPRESENTATIONS for i in range(1536)},"Complete two-representation certificate")
        need(sorted(probe_seen)==sorted((rep+"-ray-endpoint-once",phase) for rep in REPRESENTATIONS for phase in ("parent","restored")),"Four saved probes explicitly ignored")
        for rep in REPRESENTATIONS:
            st=summaries[rep];st["minimum_combined_margin_exact"]=str(st.pop("minimum_combined_margin"))
            st["all_1536_binary_decisions_invariant"]=st["proved_rows"]==1536
            st["admissible_canonical_halfwords"]=params[rep]["canonical_word_count"]
            st["first_half_word"]=hex(params[rep]["word0"]);st["last_half_word"]=hex(params[rep]["word1"])
        expected=dict(saved_panel_rows_parsed=1536,q_tail_binary64_values_consumed=3072,saved_head_records_parsed=3076,
            saved_candidate_records_validated=3072,saved_probe_records_ignored=4,halfword_metadata_decodes=4,
            endpoint_margin_certificates=6144,affine_pair_certificates=3072,exact_saved_max_readout_enclosures_checked=3072)
        need(all(COUNTS[k]==v for k,v in expected.items()),"Exact new analysis work count")
        for d,raw in consumed:need(bound(d)==raw,"Frozen metadata unchanged")
        for key,d in bindings["saved"].items():need(bound(d)==saved[key],"Original saved science unchanged")
        need(Path(args.freeze).read_bytes()==freeze_raw and Path(args.admission).read_bytes()==admission_raw,"Admission/freeze unchanged")
        need(not any(n in sys.modules for n in ("numpy","scipy","torch","ctypes","random","secrets")),"No scientific or stochastic runtime")
        result_out=dict(schema="hepta.posterior-ray-whole-interval.result.v1",status="completed_saved_only_analysis",
            execution_id=RUN_ID,source_freeze_sha256=args.freeze_sha256,mechanical_input_identity_pass=True,
            certificate_all_rows_pass=all(v["all_1536_binary_decisions_invariant"] for v in summaries.values()),
            summaries=summaries,counts=COUNTS,row_certificates=dict(path="ROW_CERTIFICATES.jsonl",bytes=logbytes,sha256=logsha.hexdigest()),
            score_values_claimed_constant=False,calibration_or_Brier_improvement_excluded=False,
            ideal_scope="Exact real readout for the original declared twelve-hypothesis q model; not true-law Bayes",
            unseen_histories_or_dynamic_FPT_Reset_guaranteed=False,production_adoptions=0,
            previous_quality_gates_passed=result["passed_quality_gate_count"],previous_total_quality_gates=12,
            old_strict_v5_status="FAILED",old_360_status="CLOSED_FAILED",environment=observed_env,
            elapsed_before_result_fsync_seconds=time.monotonic()-ENTRY,
            counter_semantics="Completed scalar operations; partial failed counters are lower bounds")
        artifact=write_json(out/"RESULT.json",result_out)
        write_json(out/"ARTIFACT_MANIFEST.json",dict(files=[artifact,dict(path="ROW_CERTIFICATES.jsonl",bytes=logbytes,sha256=logsha.hexdigest())],
            intent_separately_preserved=True,excludes_itself=True))
        need(sum(p.stat().st_size for p in out.iterdir() if p.is_file())<=12<<20,"Aggregate output budget")
        fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        deadline();code=0
    except BaseException as exc:
        if logfile is not None:
            try:logfile.flush();os.fsync(logfile.fileno());logfile.close()
            except BaseException:pass
        if out is not None:
            try:write_json(out/"FAILED.json",dict(status="failed",error_type=type(exc).__name__,error=str(exc),
                traceback=traceback.format_exc(),counts_lower_bounds=COUNTS,scientific_replay_attempted=False))
            except BaseException:pass
        print(json.dumps(dict(execution_id=RUN_ID,status="failed",error_type=type(exc).__name__,error=str(exc))),file=sys.stderr,flush=True)
    elapsed=time.monotonic()-ENTRY
    if elapsed>=20:code=1
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(dict(execution_id=RUN_ID,exit_code=code,elapsed_including_final_fsync_seconds=elapsed,
        result=artifact,scientific_head_or_model_calls=0,production_adoptions=0)),flush=True)
    return code
if __name__=="__main__":sys.exit(main())
