"""One admitted evaluation of two TRAIN-derived maximum F32 ray endpoints."""
import time as _time
_ENTRY=_time.monotonic()
import resource as _er, signal as _es
def _early_alarm(_s,_f): raise TimeoutError("Absolute endpoint worker deadline")
for _k,_c in ((_er.RLIMIT_CPU,35),(_er.RLIMIT_AS,512<<20),(_er.RLIMIT_FSIZE,8<<20),(_er.RLIMIT_CORE,0)):
    _soft,_hard=_er.getrlimit(_k)
    _lim=min([_c]+[x for x in (_soft,_hard) if x!=_er.RLIM_INFINITY])
    _er.setrlimit(_k,(_lim,_lim))
_es.signal(_es.SIGALRM,_early_alarm);_es.signal(_es.SIGTERM,_early_alarm)
_es.setitimer(_es.ITIMER_REAL,max(.001,_ENTRY+40-_time.monotonic()))
import argparse, hashlib, importlib.metadata, json, math, os
from pathlib import Path
import resource, signal, struct, sys, traceback, types
from fractions import Fraction
ROOT=Path(__file__).resolve().parent
EXPECTED_OUTPUT=ROOT/"actual_once"
EXECUTION_ID="bd719729-high-hazard-ray-max-endpoints-rog-v1-once"
WORK_DEADLINE,HARD_DEADLINE=_ENTRY+30,_ENTRY+40
MAX_OUTPUT_BYTES=16<<20
COUNTS=dict(training_json_rows_decoded=0,npz_containers_opened=0,npz_arrays_decoded=0,
 standalone_npy_arrays_decoded=0,field_f32_fraction_decodes=0,protected_rows_constructed=0,
 training_feature_values_consumed=0,candidate_materialization_attempts=0,
 candidate_materializations_completed=0,changed_original_f32_words=0,
 original_guard_attempts=0,original_guard_returns=0,original_guard_qualified=0,
 guard_row_readout_equivalents_scheduled=0,guard_row_readout_equivalents_returned=0,
 guard_row_dot_equivalents_scheduled=0,guard_row_dot_equivalents_returned=0,
 exposed_1536_rows_decoded=0,candidate_head_attempts=0,candidate_head_returns=0,
 candidate_readout_enclosures_passed=0,candidate_ideal_q_stability_passed=0,
 probe_head_attempts=0,probe_head_returns=0,probe_readout_enclosures_passed=0,
 original_score_function_attempts=0,original_score_function_returns=0,
 head_row_dot_equivalents_attempted=0,head_row_dot_equivalents_returned=0,
 dyadic_readout_attempts=0,dyadic_readout_returns=0,
 target_ELF_load_attempts=0,target_ELF_loads_completed=0,
 numpy_import_attempts=0,numpy_imports_completed=0,source_module_executions=0,
 native_field_attempts=0,native_field_returns=0,native_ndu_attempts=0,native_ndu_returns=0,
 model_calls=0,core_state_calls=0,posterior_reference_calls=0,protected_interval_calls=0,
 training_steps=0,optimizer_calls=0,generator_calls=0,bootstrap_calls=0,
 explicit_scientific_RNG_calls=0,new_samples=0,additional_parameter_trials=0,
 native_compiles=0,production_adoptions=0)
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def parse_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"Duplicate JSON key")
            d[k]=v
        return d
    def bad(s):raise ValueError("Nonfinite JSON "+s)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def deadline(restoration=False):
    if _time.monotonic()>=(HARD_DEADLINE if restoration else WORK_DEADLINE):
        raise TimeoutError("Endpoint work/restore deadline")
def read_bound(d):
    need(set(d)=={"path","bytes","sha256"},"Exact descriptor keys")
    p=Path(d["path"])
    need(p.is_absolute() and p.is_file() and not p.is_symlink() and str(p.resolve())==d["path"],
         "Regular absolute bound file")
    raw=p.read_bytes()
    need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"Frozen bytes "+str(p))
    deadline(restoration=True)
    return raw
def durable_bytes(out,name,raw,written):
    need(Path(name).name==name and len(raw)<=8<<20,"Flat bounded output")
    need(name not in written and sum(written.values())+len(raw)<=MAX_OUTPUT_BYTES,"Once-only total artifacts")
    with (out/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    written[name]=len(raw)
    return dict(bytes=len(raw),sha256=sha(raw))
def write_once(out,name,value,written):
    return durable_bytes(out,name,(json.dumps(value,indent=2,allow_nan=False)+"\n").encode(),written)
class Log:
    def __init__(self,out,name,written):
        self.path=out/name;self.name=name;self.written=written
        need(name not in written,"Unique log")
        self.stream=self.path.open("xb");written[name]=0
    def append(self,value):
        raw=(json.dumps(value,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(self.written[self.name]+len(raw)<=8<<20 and
             sum(self.written.values())+len(raw)<=MAX_OUTPUT_BYTES,"Bounded streaming artifacts")
        self.stream.write(raw);self.written[self.name]+=len(raw)
    def sync(self):
        self.stream.flush();os.fsync(self.stream.fileno())
    def close(self):
        self.sync();self.stream.close()
def source_module(name,path,expected,paths):
    p=ROOT/path
    need(str(p.resolve()) in paths,"Frozen imported module")
    raw=p.read_bytes();need(sha(raw)==expected,"Pinned source module")
    m=types.ModuleType(name);m.__file__=str(p);sys.modules[name]=m
    COUNTS["source_module_executions"]+=1
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m
def freeze_check(raw):
    f=parse_json(raw)
    need(f["schema"]=="hepta.posterior-ray-endpoint-evaluation.freeze.v1" and
         f["scientific_dispatch_authorized"] is False,"Explicit new freeze")
    paths=set()
    for e in f["files"]:
        d=e["descriptor"];need(d["path"] not in paths,"Unique frozen path")
        paths.add(d["path"]);read_bound(d)
    for n in ("evaluate_endpoints_once.py","supervise_endpoints_once.py","legacy_functions.py",
              "training_inputs.py","posterior_guard_original.py","shadow_native_original.py",
              "dyadic_readout.py","INPUT_BINDINGS.json","ENVIRONMENT_BINDING.json","PROTOCOL_ZH.md"):
        need(str((ROOT/n).resolve()) in paths,"Complete source closure "+n)
    return f,paths
def env_check(environment):
    need(sys.version == environment["python_version"], "Python version")
    need(list(sys.version_info[:3]) == environment["python_version_info"], "Python tuple")
    need(sys.byteorder == environment["sys_byteorder"] == "little", "Little endian")
    got = dict(zip(("sysname", "nodename", "release", "version", "machine"), os.uname()))
    need(got == environment["uname"] and got["machine"] == "x86_64", "Frozen Linux host identity")
    need(str(Path(sys.executable).resolve()) == environment["python_executable"]["path"], "Python executable")
    for key in ("python_executable", "numpy_init", "numpy_core", "supervisor_source"):
        read_bound(environment[key])
    need(importlib.metadata.version("numpy") == environment["numpy_distribution_version"],
         "NumPy distribution identity")
    cpu = environment["selected_cpu"]
    need(type(cpu) is int and cpu in os.sched_getaffinity(0), "Frozen CPU available")
    os.sched_setaffinity(0, {cpu})
    ppid = os.getppid()
    parent_exe = str(Path("/proc/" + str(ppid) + "/exe").resolve())
    parent_cmd = Path("/proc/" + str(ppid) + "/cmdline").read_bytes().split(b"\0")
    parent_cmd = [x.decode() for x in parent_cmd if x]
    expected = [environment["python_executable"]["path"], "-I", "-B",
                environment["supervisor_source"]["path"]] + sys.argv[1:]
    need(parent_exe == environment["python_executable"]["path"] and parent_cmd == expected,
         "Hash-bound Python process-group owner and complete argv")
    need(os.getsid(0) == os.getpid() == os.getpgrp(),
         "Worker is the unique new-session process-group leader")
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))) * 1024
    need(available >= 1 << 30, "One GiB available before array decode")
    fs = os.statvfs(ROOT)
    need(fs.f_bavail * fs.f_frsize >= 64 << 20, "64 MiB free for bounded artifacts")
    return dict(python=sys.version, numpy_distribution=environment["numpy_distribution_version"],
                selected_cpu=cpu, parent_pid=ppid, parent_executable=parent_exe,
                parent_argv=parent_cmd, mem_available_bytes=available,
                free_disk_bytes=fs.f_bavail * fs.f_frsize)

def native_field_only(N,library,event):
    class FieldOnly(N.OfflineNative):
        def __init__(self):
            COUNTS["target_ELF_load_attempts"]+=1
            self.field_dll=N.ctypes.CDLL(str(library),mode=N.ctypes.RTLD_LOCAL)
            COUNTS["target_ELF_loads_completed"]+=1
            self.field=self.field_dll.field96_replace
            self.field.argtypes=[N.ctypes.c_void_p,N.ctypes.c_uint64]*3
            self.field.restype=N.ctypes.c_uint64
            self.event=event
            self.counts=dict(field_attempts=0,field_returns=0,ndu_attempts=0,ndu_returns=0)
    return FieldOnly()
def consume_probe(C,np,owner,design,expected_raw,phase,log):
    deadline(restoration=(phase=="restored"))
    need(owner.target.data()==expected_raw and owner.target.intact(),"Exact probe target")
    field=owner.target.field_view(np)
    COUNTS["probe_head_attempts"]+=1;COUNTS["original_score_function_attempts"]+=1
    COUNTS["head_row_dot_equivalents_attempted"]+=2
    value=C.score(field,design)
    COUNTS["original_score_function_returns"]+=1;COUNTS["probe_head_returns"]+=1
    COUNTS["head_row_dot_equivalents_returned"]+=2
    need(math.isfinite(value),"Finite probe score")
    exact,bound=C.exact_readout(field,design)
    need(abs(Fraction.from_float(value)-exact)<=bound,"Original probe arithmetic enclosure")
    COUNTS["probe_readout_enclosures_passed"]+=1
    b=struct.pack("<d",value)
    log.append(dict(kind="restore_probe",owner_id=owner.owner_id,phase=phase,
        target_address=str(owner.target.address),generation=owner.generation,
        field_sha256=sha(expected_raw),score_f64le_hex=b.hex(),
        exact_score=str(exact),bound_exact=str(bound)))
    return b
def consume_candidate(C,D,np,owner,rows,epsilon,headlog):
    field=owner.target.field_view(np)
    expected=owner.candidate
    prepared=D.make_stored_readout({"live_target":field})
    qweights=[Fraction.from_float(float(field[1,j]))-Fraction.from_float(float(field[0,j]))
              for j in range(24,48)]
    transfer=epsilon*sum(map(abs,qweights),Fraction())
    scores=[];correct=[];ambiguous=0;maximum=Fraction()
    for index,row in enumerate(rows):
        deadline()
        need(owner.target.data()==expected and owner.target.intact()
             and field.__array_interface__["data"][0]==owner.target.address,"Stable actual target")
        design=np.asarray(row["features"][owner.binding["representation"]]+row["joint"],dtype="<f8")
        COUNTS["candidate_head_attempts"]+=1;COUNTS["original_score_function_attempts"]+=1
        COUNTS["head_row_dot_equivalents_attempted"]+=2
        value=C.score(field,design)
        COUNTS["original_score_function_returns"]+=1;COUNTS["candidate_head_returns"]+=1
        COUNTS["head_row_dot_equivalents_returned"]+=2
        need(math.isfinite(value),"Finite actual stored-feature head")
        COUNTS["dyadic_readout_attempts"]+=1
        exact,weights,bound=prepared(field,design,value)
        COUNTS["dyadic_readout_returns"]+=1
        COUNTS["candidate_readout_enclosures_passed"]+=1
        stable=(exact-transfer>0) if value>0 else (exact+transfer<=0)
        ambiguous+=int(not stable)
        COUNTS["candidate_ideal_q_stability_passed"]+=int(stable)
        c=int((1 if value>0 else -1)==row["label"])
        scores.append(value);correct.append(c);maximum=max(maximum,bound)
        headlog.append(dict(kind="candidate_head",representation=owner.binding["representation"],
            index=index,row_id=row["row_id"],scenario=row["scenario"],pair=row["pair"],
            mirror=row["mirror"],label=row["label"],candidate_sha256=sha(expected),
            target_address=str(owner.target.address),generation=owner.generation,
            design_f64le_sha256=sha(design.tobytes()),score_f64le_hex=struct.pack("<d",value).hex(),
            exact_stored_score=str(exact),readout_bound_exact=str(bound),
            ideal_q_transfer_bound_exact=str(transfer),ideal_q_sign_stable=stable,correct=c))
        if (index+1)%256==0:headlog.sync()
    return scores,correct,dict(ambiguous_rows=ambiguous,ideal_q_transfer_pass=ambiguous==0,
        reference_recomputations=0,epsilon_exact=str(epsilon),q_weight_l1_exact=str(sum(map(abs,qweights),Fraction())),
        ideal_q_transfer_bound_exact=str(transfer),maximum_readout_bound_exact=str(maximum),
        criterion="sufficient global uniform-q error transfer; ambiguity is not a proved decision change",
        scope="Only the declared original twelve-hypothesis q model on the frozen 1536 rows")
def summarize(C,rows,scores,correct,rep):
    result={}
    strong=("hcsn_fast","hcsn_slow","hcsn_equal","clock_gate","unknown_bayes",
            "ewma_fast","ewma_slow","last","majority","uniform")
    for g,family in enumerate(C.FAMILIES):
        group=rows[g*256:(g+1)*256];new=correct[g*256:(g+1)*256]
        old={role:[int((1 if row["scores"][role]>0 else -1)==row["label"]) for row in group]
             for role in sorted(group[0]["scores"])}
        summaries={role:dict(correct=sum(v),total=256,accuracy=sum(v)/256,
                   zero_scores=sum(row["scores"][role]==0 for row in group)) for role,v in old.items()}
        comparisons={}
        for role in (rep+"_parent",rep+"_nonnegative_residual",rep+"_mixed_sign_control",*strong,"known_process_bayes"):
            repairs=sum(a==1 and b==0 for a,b in zip(new,old[role]))
            regressions=sum(a==0 and b==1 for a,b in zip(new,old[role]))
            comparisons[role]=dict(repairs=repairs,regressions=regressions,
                net_change=repairs-regressions,mean_accuracy_change=(repairs-regressions)/256)
        gate=C.gate_pass(family,comparisons[rep+"_parent"])
        best=max(summaries[n]["correct"] for n in strong)
        result[family]=dict(candidate=dict(correct=sum(new),total=256,accuracy=sum(new)/256,
              zero_scores=sum(v==0 for v in scores[g*256:(g+1)*256])),
            original_saved_methods=summaries,comparisons=comparisons,
            strongest_available_nonprivileged_saved_baseline=dict(correct=best,total=256,
                names=[n for n in strong if summaries[n]["correct"]==best]),
            privileged_known_process_bayes=summaries["known_process_bayes"],
            original_parent_gate_pass=gate,
            original_required_net=13 if family in ("static_iid","static_long_shift") else -5)
    return result
def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("freeze","freeze-sha256","admission","admission-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    out,written=EXPECTED_OUTPUT,{}
    owned=False;native=None;owners=[];events=None;heads=None;result={}
    try:
        need(Path(args.freeze).resolve()==ROOT/"SOURCE_FREEZE.json","Fixed freeze path")
        out.mkdir(exist_ok=False);owned=True
        write_once(out,"INTENT.json",dict(execution_id=EXECUTION_ID,pid=os.getpid(),ppid=os.getppid(),
            argv=sys.argv,freeze_sha256=args.freeze_sha256,admission_sha256=args.admission_sha256,
            entry_monotonic=_ENTRY,stop_new_work_deadline=WORK_DEADLINE,absolute_worker_deadline=HARD_DEADLINE,
            exposed_rows_decoded=0,candidates_materialized=0),written)
        freeze_raw=Path(args.freeze).read_bytes()
        need(sha(freeze_raw)==args.freeze_sha256,"Exact new freeze")
        frozen,paths=freeze_check(freeze_raw)
        admission_raw=Path(args.admission).read_bytes()
        need(sha(admission_raw)==args.admission_sha256,"Exact root admission")
        a=parse_json(admission_raw)
        need(a["schema"]=="hepta.posterior-ray-endpoint-evaluation.admission.v1" and
             a["scientific_execution_admitted"] is True and a["execution_id"]==EXECUTION_ID and
             a["freeze_sha256"]==args.freeze_sha256 and a["output_directory"]==str(out),
             "This once-only endpoint execution")
        need(a["scope"]==dict(candidates=2,changed_words_per_candidate=4,original_guard_calls=2,
             protected_row_readouts=708,candidate_head_calls=3072,restore_probe_head_calls=4,
             target_ELF_loads=1,native_field_calls=4,native_ndu_calls=0,new_references=0,
             new_seeds=0,new_samples=0,parameter_search_trials=0,production_adoptions=0),
             "Exact newly admitted scientific scope")
        need(a["limits"]==dict(stop_new_work_seconds=30,internal_wall_seconds=40,cpu_seconds=35,
             address_space_bytes=512<<20,outer_wall_seconds=45,outer_kill_grace_seconds=2,
             max_output_bytes=16<<20),"New bounded scope; no inherited old budget")
        review_raw=read_bound(a["source_review"]);review=parse_json(review_raw)
        mat_raw=read_bound(a["materialization_receipt"]);mat=parse_json(mat_raw)
        need(review["schema"]=="hepta.posterior-ray-endpoint-evaluation.source-review.v1" and
             review["review_pass"] is True and review["scientific_execution_admitted"] is True and
             review["freeze_sha256"]==args.freeze_sha256 and
             review["materialization_receipt_sha256"]==a["materialization_receipt"]["sha256"],
             "Final independent exact-input/environment source review")
        need(mat["schema"]=="hepta.posterior-ray-endpoint-evaluation.materialization.v1" and
             mat["freeze_sha256"]==args.freeze_sha256 and mat["all_frozen_files_verified"] is True and
             mat["target_analysis_calls"]==0,"Actual metadata-only materialization")
        expected={e["descriptor"]["path"]:e["descriptor"] for e in frozen["files"]}
        actual={e["descriptor"]["path"]:e["descriptor"] for e in mat["files"] if e["readback_exact"] is True}
        need(len(mat["files"])==len(expected) and actual==expected,"Complete actual readback")
        env_raw=(ROOT/"ENVIRONMENT_BINDING.json").read_bytes();environment=parse_json(env_raw)
        need(a["environment_binding_sha256"]==sha(env_raw),"Actual measured environment binding")
        actual_env=env_check(environment)
        write_once(out,"ENVIRONMENT.json",actual_env,written)
        binding=parse_json((ROOT/"INPUT_BINDINGS.json").read_bytes())
        for section in ("training","saved_evidence","modules"):
            for d in binding[section].values():
                need(d["path"] in paths,"Complete consumer closure "+d["path"])
                read_bound(d)
        need(binding["panel"]["path"] in paths and binding["native_library"]["path"] in paths,
             "Panel/native original bytes frozen")
        for key in ("python_executable","numpy_init","numpy_core","supervisor_source"):
            need(environment[key]["path"] in paths,"Runtime identity closure")
        saved={k:read_bound(d) for k,d in binding["saved_evidence"].items()}
        ray=parse_json(saved["ray_result"]);ray_outer=parse_json(saved["ray_outer"])
        need(sha(saved["ray_result"])=="fe5070f1cb23077faf49285458a99192ce73226eb62356e2c535e52235943bdb"
             and sha(saved["ray_outer"])=="33cdd9939e042e7b42e2b845c2405a4b0ffecb66094e6b3cd18b834e3272ca3e",
             "Original actually completed ray")
        need(ray["status"]=="completed_parameter_analysis" and
             ray["source_and_input_identity_pass"] is True and
             ray["original_exact_numeric_conditions_all_pass"] is True and
             all(p["original_a_pass"] is True for p in ray["probes"].values()) and
             ray_outer["status"]=="completed" and ray_outer["analysis_accepted"] is True and
             ray_outer["returncode"]==0 and ray_outer["child_reaped"] is True and
             ray_outer["worker_result_sha256"]==sha(saved["ray_result"]),"Completed original interval evidence")
        need(a["ray_actual_review"]==binding["saved_evidence"]["ray_actual_review"],"Exact frozen actual-ray review")
        ray_review_raw=read_bound(a["ray_actual_review"])
        ray_review=parse_json(ray_review_raw)
        need(ray_review["schema"]=="hepta.posterior-ray.actual-independent-review.v2" and
             ray_review["review_pass"] is True and
             ray_review["bindings"]["original_result"]["sha256"]==sha(saved["ray_result"]) and
             a["ray_review_result_sha256"]==sha(saved["ray_result"]) and
             review["ray_actual_review_sha256"]==a["ray_actual_review"]["sha256"],
             "Final source reviewer bound the actual ray audit")
        v=parse_json(saved["numeric_report"]);ar=parse_json(saved["archive_review"])
        nr=parse_json(saved["numeric_review"]);origin=parse_json(saved["origin_admission"])
        need(v["status"]=="completed" and v["mechanical_checks_pass"] is True and
             v["q_reference_tolerance_pass"] is True and
             v["result_sha256"]=="85124da93e9c8bfd39df765a8d5e6a2bc37c8f5afc273e5a060f5aa38b576b70",
             "Completed original numerical rules")
        need(ar["review_pass"] is True and ar["numerical_result_evidence_pass"] is True and
             ar["full_archive_membership_verified"] is True and
             ar["pair_and_family_original_bytes_independently_read"] is True and
             ar["global_exact_q_maximum_equals_preserved_complete_original_report"] is True and
             ar["strict_v5_protocol_status"]=="FAILED" and ar["original_360_second_contract_status"]=="CLOSED_FAILED",
             "Historical strict failures retained with independently verified full numerical archive")
        need(nr["review_pass"] is True and nr["numerical_result_evidence_pass"] is True and
             origin["numeric_admitted"] is True and origin["full_original_v5_archive_membership_verified"] is True and
             origin["original_v5_physical_status"]=="failed" and origin["original_v5_strict_guard_pass"] is False and
             origin["numeric_scope"]["original_reference_verifier_report_sha256"]==sha(saved["numeric_report"]),
             "Prior data-origin evidence only; it does not authorize this new execution")
        qhex=v["maximum_q_error_exact_hex"]
        exact_q=Fraction(int(qhex["numerator"],16),int(qhex["denominator"],16))
        epsilon=Fraction.from_float(float(v["maximum_q_error_upper"]))
        need(0<=exact_q<=epsilon<=Fraction.from_float(1e-12) and
             nr["exact_q_arithmetic_check"]["reported_upper_encloses_exact_q"] is True,
             "Exact uniform q bound and its conservative F64 upper")
        manifest=parse_json(saved["panel_manifest"])
        pm={e["path"]:e for e in manifest["files"]}
        need(pm["unique_panel/EPISODES.jsonl.gz"]["sha256"]==binding["panel"]["sha256"]==
             "0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44"
             and pm["unique_panel/RESULTS.json"]["sha256"]==v["result_sha256"],"Same frozen unique panel")
        COUNTS["numpy_import_attempts"]+=1
        import numpy as np
        COUNTS["numpy_imports_completed"]+=1
        need(np.__version__==environment["numpy_distribution_version"] and
             str(Path(np.__file__).resolve())==environment["numpy_init"]["path"],"Actual NumPy identity")
        need(str(Path(sys.modules["numpy._core._multiarray_umath"].__file__).resolve())==
             environment["numpy_core"]["path"],"Actual fixed numerical storage core")
        need("scipy" not in sys.modules and "torch" not in sys.modules,"No optimizer/model imports")
        modules={}
        for key,name in (("legacy","legacy_functions.py"),("training","training_inputs.py"),
                         ("guard","posterior_guard_original.py"),("dyadic","dyadic_readout.py"),
                         ("native","shadow_native_original.py")):
            d=binding["modules"][key]
            need(d["path"]==str(ROOT/name),"Explicit new source module path")
            modules[key]=source_module("_endpoint_"+key,name,d["sha256"],paths)
        C,L,G,D,N=[modules[k] for k in ("legacy","training","guard","dyadic","native")]
        need(binding["modules"]["guard"]["sha256"]=="4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f"
             and binding["modules"]["dyadic"]["sha256"]=="a1bbb53311da250d1554293d4d3f6fea7bba21460a0d0923441551b994559720"
             and binding["modules"]["native"]["sha256"]=="2febb4142efe50c12514da5c30f02fe0ac3ce46d3d7a1350e2263cdd677de0d9",
             "Original guard/dyadic/native implementation bytes")
        need(set(binding["training"])==set(L.PINS),"All nine original TRAIN/field files")
        train_raw={name:read_bound(d) for name,d in binding["training"].items()}
        need(all(sha(b)==L.PINS[name] for name,b in train_raw.items()),"Exact original TRAIN identities")
        L.configure(COUNTS,lambda:deadline())
        items=L.load_training(train_raw,ray,parse_json)
        selections={}
        for rep in ("hcsn","ewma"):
            selections[rep]=L.materialize_endpoint(rep,items[rep],ray)
            need(COUNTS["exposed_1536_rows_decoded"]==0,"No exposed label before proposal")
            durable_bytes(out,rep.upper()+"_ENDPOINT_F32LE.bin",items[rep]["candidate_bytes"],written)
        write_once(out,"CANDIDATE_BINDINGS_BEFORE_PANEL.json",dict(candidates=selections,
            selection_did_not_consume_exposed_panel=True,counts=dict(COUNTS)),written)
        guards={}
        for rep in ("hcsn","ewma"):
            deadline();item=items[rep]
            COUNTS["original_guard_attempts"]+=1
            COUNTS["guard_row_readout_equivalents_scheduled"]+=354
            COUNTS["guard_row_dot_equivalents_scheduled"]+=708
            gr=G.certify(item["candidate"],item["parent"],item["design"],item["signs"],
                         item["required"],item["rms"],4.0)
            COUNTS["original_guard_returns"]+=1
            COUNTS["guard_row_readout_equivalents_returned"]+=354
            COUNTS["guard_row_dot_equivalents_returned"]+=708
            guards[rep]=gr
            write_once(out,rep.upper()+"_ORIGINAL_GUARD.json",dict(
                original_guard_source_sha256=binding["modules"]["guard"]["sha256"],
                representation=rep,protected_row_ids=item["protected_ids"],
                original_roles=item["protected_roles"],candidate=selections[rep],guard=gr),written)
            need(gr["accepted"] is True and gr["protected_rows"]==354 and
                 gr["observed_readout_values_inside_error_bounds"] is True,"Original guard accepted this endpoint")
            COUNTS["original_guard_qualified"]+=1
        # This is the first semantic decode of any exposed development row.
        deadline();panel_raw=read_bound(binding["panel"])
        rows=C.saved_rows(panel_raw);COUNTS["exposed_1536_rows_decoded"]=len(rows)
        native_qualification=parse_json(saved["native_qualification"])
        need(native_qualification["status"]=="passed" and
             native_qualification["artifact_sha256"]==binding["native_library"]["sha256"] and
             native_qualification["original_byte_restore_all_cycles"] is True and
             native_qualification["c_computation_fallback"] is False and
             native_qualification["llvm_computation_fallback"] is False and
             native_qualification["toolchain_commit"]=="f33d8da316de8fdf27b504371f1a5310997ff548",
             "Original isolated HIA field ABI qualification, not installed-v9 qualification")
        library_raw=read_bound(binding["native_library"])
        need(len(library_raw)==19240 and sha(library_raw)==
             "1cc734a850c3158747474e78d324dab0c30b560183fce7e339951fbaafccc24d","Qualified original field-only ELF")
        events=Log(out,"NATIVE_RECEIPTS.jsonl",written)
        heads=Log(out,"HEAD_READOUTS.jsonl",written)
        def event(v):
            events.append(dict(monotonic_seconds=_time.monotonic(),**v));events.sync()
        native=native_field_only(N,binding["native_library"]["path"],event)
        summaries={};numeric={};restoration={}
        for rep in ("hcsn","ewma"):
            deadline();item=items[rep]
            owner=N.IsolatedOwner(rep+"-ray-endpoint-once",item["parent_bytes"],item["candidate_bytes"],native,
                dict(execution_id=EXECUTION_ID,representation=rep,scope="isolated-only-always-restore",
                     freeze_sha256=args.freeze_sha256,candidate_sha256=selections[rep]["candidate_sha256"]))
            owners.append(owner)
            probe_before=consume_probe(C,np,owner,item["design"][0],owner.parent,"parent",heads)
            candidate_complete=False
            try:
                deadline();owner.stage()
                scores,correct,qualification=consume_candidate(C,D,np,owner,rows,epsilon,heads)
                numeric[rep]=qualification
                summaries[rep]=summarize(C,rows,scores,correct,rep)
                candidate_complete=True
            finally:
                # An unconfirmed native call never proves generation-zero bytes unchanged.
                if owner.generation=="1":
                    deadline(restoration=True);owner.restore()
                if owner.restore_confirmed:
                    probe_after=consume_probe(C,np,owner,item["design"][0],owner.parent,"restored",heads)
                    need(probe_after==probe_before,"Actual F64 probe output restored bit for bit")
                if candidate_complete:
                    need(owner.restore_confirmed and owner.generation=="2","Successful qualification restores parent")
                restoration[rep]=dict(generation=owner.generation,restore_confirmed=owner.restore_confirmed,
                    target_sha256=sha(owner.target.data()),parent_sha256=sha(owner.parent),
                    target_equals_parent=owner.target.data()==owner.parent,canary_intact=owner.target.intact(),
                    target_address=str(owner.target.address),pending_phase=owner.pending_phase,
                    exact_parent_probe_restored=owner.restore_confirmed)
                write_once(out,rep.upper()+"_RESTORATION.json",restoration[rep],written)
            need(restoration[rep]["restore_confirmed"] and restoration[rep]["target_equals_parent"],
                 "Mandatory isolated exact rollback")
        heads.close();heads=None;events.close();events=None
        for key in ("field_attempts","field_returns","ndu_attempts","ndu_returns"):
            COUNTS["native_"+key]=native.counts[key]
        expected_counts=dict(candidate_materializations_completed=2,changed_original_f32_words=8,
            original_guard_attempts=2,original_guard_returns=2,original_guard_qualified=2,
            guard_row_readout_equivalents_scheduled=708,guard_row_readout_equivalents_returned=708,
            guard_row_dot_equivalents_scheduled=1416,guard_row_dot_equivalents_returned=1416,
            exposed_1536_rows_decoded=1536,candidate_head_attempts=3072,candidate_head_returns=3072,
            candidate_readout_enclosures_passed=3072,probe_head_attempts=4,probe_head_returns=4,
            probe_readout_enclosures_passed=4,original_score_function_attempts=3076,
            original_score_function_returns=3076,head_row_dot_equivalents_attempted=6152,
            head_row_dot_equivalents_returned=6152,dyadic_readout_attempts=3072,dyadic_readout_returns=3072,
            target_ELF_load_attempts=1,target_ELF_loads_completed=1,native_field_attempts=4,native_field_returns=4,
            native_ndu_attempts=0,native_ndu_returns=0)
        need(all(COUNTS[k]==v for k,v in expected_counts.items()),"Exact completed new-work counters")
        gates={rep:{fam:v["original_parent_gate_pass"] for fam,v in summaries[rep].items()} for rep in summaries}
        qualification={rep:dict(original_guard_pass=guards[rep]["accepted"],
            original_six_quality_gates_pass=all(gates[rep].values()),
            new_field_ideal_q_transfer_pass=numeric[rep]["ideal_q_transfer_pass"],
            isolated_stage_readout_restore_pass=restoration[rep]["restore_confirmed"],
            quality_adoption_eligible=bool(guards[rep]["accepted"] and all(gates[rep].values()) and
                numeric[rep]["ideal_q_transfer_pass"] and restoration[rep]["restore_confirmed"]),
            production_adopted=False) for rep in ("hcsn","ewma")}
        need(read_bound(a["source_review"])==review_raw and
             read_bound(a["materialization_receipt"])==mat_raw and
             read_bound(a["ray_actual_review"])==ray_review_raw and
             Path(args.freeze).read_bytes()==freeze_raw and Path(args.admission).read_bytes()==admission_raw,
             "Exact qualification and admission files unchanged")
        freeze_check(freeze_raw)
        result=dict(schema="hepta.posterior-ray-endpoint-evaluation.result.v1",status="completed_endpoint_evaluation",
            execution_id=EXECUTION_ID,source_and_input_identity_pass=True,counts=COUNTS,
            candidate_bindings=selections,original_guards=guards,summaries=summaries,
            original_twelve_gates=gates,passed_quality_gate_count=sum(sum(v.values()) for v in gates.values()),
            total_quality_gates=12,numeric_qualification=numeric,qualification=qualification,
            restoration=restoration,always_restore_pass=all(x["restore_confirmed"] and x["target_equals_parent"]
                for x in restoration.values()),production_adoptions=0,
            historical_strict_v5_status="FAILED",historical_360_seconds_status="CLOSED_FAILED",
            baseline_scope="Original saved scores; no new full-panel parent replay or new baseline model calls",
            new_ablation_scope="None; original saved terminal ablations are reported as historical baselines only",
            numeric_scope="New field sufficient q-error transfer; no population/true-environment posterior guarantee",
            ndu_scope="No NDU objective evaluation or native NDU call in this task",
            runtime_import_internal_RNG_activity="NOT_INSTRUMENTED",
            total_new_head_readout_equivalents=3784,total_new_row_dot_equivalents=7568,
            measured_environment=actual_env,elapsed_before_result_fsync_seconds=_time.monotonic()-_ENTRY,
            rusage=dict(user_cpu=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                        system_cpu=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        deadline(restoration=True)
        result_id=write_once(out,"RESULT.json",result,written)
        inventory=[]
        for name in sorted(written):
            b=(out/name).read_bytes()
            need(len(b)==written[name],"Actual serialized output size")
            inventory.append(dict(path=name,bytes=len(b),sha256=sha(b)))
        write_once(out,"ARTIFACT_MANIFEST.json",dict(files=inventory,excludes_itself=True),written)
        deadline(restoration=True)
        print(json.dumps(dict(status=result["status"],result_sha256=result_id["sha256"],
            passed_quality_gates=result["passed_quality_gate_count"],always_restore_pass=True,
            elapsed_including_fsync_seconds=_time.monotonic()-_ENTRY,counts=COUNTS),sort_keys=True))
        return 0
    except BaseException as exc:
        if native is not None:
            for key in ("field_attempts","field_returns","ndu_attempts","ndu_returns"):
                COUNTS["native_"+key]=native.counts[key]
        if owned:
            failure=dict(schema="hepta.posterior-ray-endpoint-evaluation.failure.v1",status="failed",
                execution_id=EXECUTION_ID,error_type=type(exc).__name__,error=str(exc),
                traceback=traceback.format_exc(),counts=dict(COUNTS),
                owners=[dict(owner_id=o.owner_id,generation=o.generation,pending_phase=o.pending_phase,
                    restore_confirmed=o.restore_confirmed,target_sha256=sha(o.target.data()),
                    parent_sha256=sha(o.parent),target_equals_parent=o.target.data()==o.parent) for o in owners],
                counter_semantics="Explicit calls count attempts/returns; batch input-decode counts are completed-batch lower bounds",
                crash_safe_or_durable_live_model_rollback_claimed=False,production_adoptions=0)
            try:
                for log in (heads,events):
                    if log is not None:log.close()
                write_once(out,"FAILURE.json",failure,written)
            except BaseException:pass
        print(json.dumps(dict(status="failed",execution_id=EXECUTION_ID,error_type=type(exc).__name__,
             error=str(exc),counts=COUNTS,production_adoptions=0)),file=sys.stderr)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
if __name__=="__main__":sys.exit(main())
