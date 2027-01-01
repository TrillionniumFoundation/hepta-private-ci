#!/usr/bin/env python3
"""One independent saved-prediction audit. No model, forward, fitting, or child process."""
from __future__ import annotations
import time
STARTED=time.monotonic()
import json, os, resource, signal, sys, zipfile
from pathlib import Path
import audit_common as C
import builder_bridge as B
DEADLINE=STARTED+45.0
HARD_DEADLINE=STARTED+47.0
PHASE="startup"
def due(): C.need(time.monotonic()<DEADLINE,"45-second success deadline")
def timeout(signum,frame): raise TimeoutError("absolute success deadline")
def main():
    global PHASE
    signal.signal(signal.SIGALRM,timeout)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,DEADLINE-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(C.MAX_BYTES,C.MAX_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    sys.dont_write_bytecode=True
    C.need(len(sys.argv)==1,"no runtime parameter search")
    C.need(C.ROOT.resolve()==C.ROOT and Path(__file__).resolve()==C.ROOT/"source/audit_once.py",
           "fixed source and namespace")
    fr=(C.ROOT/"SOURCE_FREEZE.json").read_bytes(); freeze=json.loads(fr)
    br=(C.ROOT/"INPUT_BINDINGS.json").read_bytes(); binding=json.loads(br)
    rr=(C.ROOT/"INDEPENDENT_SOURCE_REVIEW.json").read_bytes(); review=json.loads(rr)
    admission=C.read_json(C.ROOT/"ROOT_ADMISSION.json")
    C.need(freeze["schema"]=="hepta.scan-gold-audit.source-freeze.v1","freeze schema")
    C.need(review["schema"]=="hepta.scan-gold-audit.source-review.v1" and
           review["review_pass"] is True and review["source_freeze_sha256"]==C.sha(fr) and
           review["input_bindings_sha256"]==C.sha(br),"independent source review")
    C.need(admission["schema"]=="hepta.scan-gold-audit.root-admission.v1" and
           admission["execute_data_audit"] is True and admission["key"]==C.KEY and
           admission["source_freeze_sha256"]==C.sha(fr) and
           admission["input_bindings_sha256"]==C.sha(br) and
           admission["independent_review_sha256"]==C.sha(rr) and
           admission["model_forward_or_training_admitted"] is False,"Root one-run admission")
    source_before=[]
    for d in freeze["files"]:
        C.need(not Path(d["path"]).is_absolute() and ".." not in Path(d["path"]).parts,
               "relative source binding")
        source_before.append(C.check({**d,"path":str(C.ROOT/d["path"])}))
    I=binding["inputs"]; D=binding["files"]
    C.need(sys.version==binding["runtime"]["python_version"] and
           Path(sys.executable)==Path(binding["runtime"]["python_executable"]),
           "original Python environment")
    C.need(sys.byteorder=="little" and sys.platform=="linux","fixed Linux little-endian")
    for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        C.need(os.environ.get(k)=="1","one-thread environment")
    due()
    C.OUT.mkdir(mode=0o700,exist_ok=False)
    C.create_json("INTENT.json",{"schema":"hepta.scan-gold-audit.intent.v1","key":C.KEY,
        "pid":os.getpid(),"source_freeze_sha256":C.sha(fr),"input_bindings_sha256":C.sha(br),
        "review_sha256":C.sha(rr),"count_semantics":"completed operations; interruption = lower bounds",
        "no_automatic_retry":True})
    allowed=[d["path"] for d in D]+[str(C.ROOT/d["path"]) for d in freeze["files"]]
    allowed += [str(C.ROOT/n) for n in
                ("SOURCE_FREEZE.json","INPUT_BINDINGS.json","INDEPENDENT_SOURCE_REVIEW.json","ROOT_ADMISSION.json")]
    C.install_guard(allowed)
    before=[C.check(d) for d in D]
    PHASE="numpy_import"; C.COUNTS["numpy_import_attempts"]+=1
    import numpy as np
    C.COUNTS["numpy_import_returns"]+=1
    C.need(np.__version__=="2.3.5" and "torch" not in sys.modules,"fixed NumPy without Torch")
    import numpy.random
    numpy_before=C.verify_loaded_numpy(I["numpy_record"])
    PHASE="official_data_reconstruction"
    private=C.read_json(I["private"]["path"])
    S,new,old,constants,capture,permutations=B.reconstruct(np,I,private,due)
    built=capture.pop("built"); sealed=built.sealed
    C.need(C.canonical(np,sealed)==constants["TEST_SHA256"],"original sealed identity")
    due()
    groups={}; records=[]; masks={}
    for split,arrays,part,n in (("new",new,1,2568),("old",old,2,1000)):
        C.need(set(arrays)=={"x","y","idx","part","n_cmd","n_act"},"official array names")
        C.need(all(a.dtype.str=="<i8" for a in arrays.values()),"original int64 payload")
        C.need(arrays["x"].shape==arrays["y"].shape==(n,59),"array shapes")
        C.need(all(arrays[k].shape==(n,) for k in ("idx","part","n_cmd","n_act")),"metadata shapes")
        C.need(np.all(arrays["part"]==part) and np.all(np.diff(arrays["idx"])>0),
               "fixed partitions and increasing command ids")
        mask=arrays["y"]!=-1
        C.need(np.array_equal(mask,arrays["x"]==S.OUT) and np.all(mask.sum(axis=1)==48),"OUT masks")
        masks[split]=mask
        gs={name:[] for name in S.CONSTRUCTIONS}; gs["none"]=[]
        for i in range(n):
            x=arrays["x"][i].tolist(); y=arrays["y"][i].tolist()
            nc,na=int(arrays["n_cmd"][i]),int(arrays["n_act"][i])
            C.need(1<=nc<=9 and 1<=na<=48 and x[0]==S.BOS and x[nc+1]==S.SEP,"word layout")
            words=[S.TOKENS[t] for t in x[1:nc+1]]
            C.need(all(w in S.WORDS for w in words),"command tokens")
            labelled=[v for v in y if v!=-1]
            C.need(all(0<=v<6 for v in labelled[:na]) and labelled[na:]==[S.END]*(48-na),"END slots")
            found=[name for name,choices in S.CONSTRUCTIONS.items() if any(w in choices for w in words)]
            for name in found or ["none"]: gs[name].append(i)
            records.append({"split":split,"offset":i,"command_id":int(arrays["idx"][i]),
                "command":" ".join(words),"n_cmd":nc,"n_act":na,
                "labelled_positions":[j for j,g in enumerate(y) if g!=-1],
                "gold_row_sha256":C.sha(arrays["y"][i].tobytes(order="C"))})
        groups[split]=gs
    gold={k:np.ascontiguousarray(v) for k,v in sealed.items()}
    gold["supervised_mask"]=np.concatenate([masks["new"],masks["old"]])
    gold_artifact=C.save_arrays(np,"GOLD_MASK_ORDER.npz",gold)
    perm_artifact=C.save_arrays(np,"BUILDER_PERMUTATIONS.npz",permutations)
    order_artifact=C.create_bytes("TEST_ORDER.jsonl",b"".join(
        (json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n").encode() for r in records))
    builder_proof=C.create_json("BUILDER_PROOF.json",{
        "schema":"hepta.scan-gold-audit.builder-proof.v1","official_commit":binding["official_commit"],
        "test_rows_ast_only":True,"examples_module_imported":False,
        "data_module_sha256":I["data_source"]["sha256"],
        "official_test_hash":constants["TEST_SHA256"],"actual_test_hash":C.canonical(np,sealed),
        "private_V_select_hash":C.canonical(np,built.private["V_select"]),
        "private_old_select_hash":C.canonical(np,built.private["old_select"]),
        "original_private_field_checks_completed":True,"builder_record":built.record,
        "rng":{"generator":"NumPy PCG64","seed":[100,1301],"generator_calls":1,
               "permutations":capture["rng"],"raw_random_words":None,
               "runtime_import_initialization_randomness_not_instrumented":True},
        "gold":gold_artifact,"permutations":perm_artifact,"order":order_artifact,
        "token_mask":"all 48 OUT slots including END; -1 elsewhere",
        "canonical_identity_schema":"weightcode.params_sha256.v0"})
    del built,sealed

    PHASE="independent_integer_scoring"
    original=C.read_json(I["producer_result"]["path"])
    C.need(original["status"]=="completed" and original["all_fixed_arms_completed"] is True,
           "completed original report")
    keys={t+"_"+p for t in C.TAGS for p in ("new","old")}
    predpath=Path(I["predictions"]["path"])
    with zipfile.ZipFile(predpath) as z:
        infos=z.infolist()
        C.need(len(infos)==20 and {i.filename for i in infos}=={k+".npy" for k in keys},"20 NPZ members")
        C.need(all(i.file_size<=200000 and not i.flag_bits&1 and
                   i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) for i in infos),
               "bounded prediction members")
        C.need(sum(i.file_size for i in infos)<2200000,"inflated NPZ bound")
    scored={}; predarrays={}; rowcounts={}
    with np.load(predpath,allow_pickle=False) as archive:
        C.COUNTS["prediction_archives_opened"]+=1
        C.need(set(archive.files)==keys,"prediction keys")
        for tag in C.TAGS:
            for part,arrays in (("new",new),("old",old)):
                due(); key=tag+"_"+part; pred=archive[key]
                C.COUNTS["prediction_arrays_decoded"]+=1
                C.need(pred.dtype.str=="|i1" and pred.shape==arrays["y"].shape and
                       pred.flags.c_contiguous,"original prediction layout")
                predarrays[key]=pred
                scored[key]=C.integer_score(arrays["y"],pred)
                rowcounts[key+"_em"]=np.asarray(scored[key][0],dtype=np.uint8)
                rowcounts[key+"_correct_tokens"]=np.asarray(scored[key][1],dtype=np.uint8)
    C.need(C.canonical(np,predarrays)==binding["prediction_canonical_sha256"],"prediction identity")
    prior={"base":original["base"],"published_child":original["published_child"]}
    C.need(len(original["adam"])==8 and {a["tag"] for a in original["adam"]}==set(C.TAGS[2:]),"8 checkpoints")
    prior.update({a["tag"]:a["readout"] for a in original["adam"]})
    results={}
    for tag in C.TAGS:
        displays={}; exacts={}
        for part,n in (("new",2568),("old",1000)):
            displays[part],exacts[part]=C.summary(list(range(n)),scored["base_"+part],scored[tag+"_"+part])
            C.COUNTS["aggregate_summaries_checked"]+=1
        displays["new_by_construction"]={}; exacts["new_by_construction"]={}
        for name,indices in groups["new"].items():
            d,e=C.summary(indices,scored["base_new"],scored[tag+"_new"])
            displays["new_by_construction"][name]=d; exacts["new_by_construction"][name]=e
            C.COUNTS["aggregate_summaries_checked"]+=1
        displays["gain_points"]=100*displays["new"]["delta"]
        displays["clean_points"]=100*displays["old"]["delta"]
        displays["joint_points"]=displays["gain_points"]+displays["clean_points"]
        C.need(displays==prior[tag],"integer-derived readout mismatch: "+tag)
        results[tag]={"all_reported_values_match":True,"integer_counts":exacts,
                      "legacy_display_conversion":displays}
    rows_artifact=C.save_arrays(np,"INTEGER_ROW_COUNTS.npz",rowcounts)
    expected={"test_builder_attempts":1,"test_builder_returns":1,
        "condition_builder_attempts":1,"condition_builder_returns":1,
        "generator_attempts":1,"generator_returns":1,"permutation_attempts":2,"permutation_returns":2,
        "prediction_archives_opened":1,"prediction_arrays_decoded":20,"integer_scored_arrays":20,
        "integer_scored_rows":35680,"integer_scored_labelled_positions":1712640,
        "aggregate_summaries_checked":90}
    C.need(all(C.COUNTS[k]==v for k,v in expected.items()),"complete work counts")
    C.need(C.COUNTS["refused_open_events"]==C.COUNTS["refused_import_events"]==0,"no refused accesses")
    PHASE="final_identity_and_fsync"
    numpy_after=C.verify_loaded_numpy(I["numpy_record"])
    C.need(all(d in numpy_after for d in numpy_before),"NumPy module identities preserved")
    after=[C.check(d) for d in D]; C.need(after==before,"original inputs preserved")
    C.need([C.check({**d,"path":str(C.ROOT/d["path"])}) for d in freeze["files"]]==source_before,
           "source bytes preserved")
    due()
    C.create_json("RESULT.json",{
        "schema":"hepta.scan-gold-audit.result.v1","status":"completed_data_audit","key":C.KEY,
        "source_freeze_sha256":C.sha(fr),"input_bindings_sha256":C.sha(br),"review_sha256":C.sha(rr),
        "all20_prediction_arrays_audited":True,"all_reported_metrics_match":True,
        "builder_proof":builder_proof,"integer_row_counts":rows_artifact,
        "results":results,"counts":dict(C.COUNTS),"input_files_preserved":True,
        "original_input_identities":after,"timing_before_result_fsync_s":time.monotonic()-STARTED,
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope":{"data_only_new_reconstruction":True,"model_or_weight_loading":False,
          "new_training_or_forward":False,"new_hyperparameter_selection":False,
          "previous_public_test_exposure_preserved":True,
          "prospective_generalization_or_financial_NDU_claim":False,
          "independent_integer_scoring_not_self_comparison":True,
          "shared_official_data_semantics_not_independent_dataset":True,
          "whole_runtime_syscall_sandbox_claim":False},
        "runtime":{"python":sys.version,"numpy":np.__version__,"byteorder":sys.byteorder,
          "selected_key_file_scope":binding["runtime"]["scope"],
          "loaded_numpy_record_verified_files":numpy_after,
          "RNG_raw_draws_and_import_entropy_not_fully_instrumented":True}})
    C.create_json("ARTIFACT_MANIFEST.json",{"schema":"hepta.scan-gold-audit.artifacts.v1",
        "files":list(C.WRITTEN),"excludes_self_and_terminal":True})
    size=C.output_limit()
    C.create_json("TERMINAL.json",{"schema":"hepta.scan-gold-audit.terminal.v1",
        "status":"completed_pending_final_stat_and_deadline","key":C.KEY,"counts":dict(C.COUNTS),
        "previous_output_size":size,"elapsed_before_terminal_fsync_s":time.monotonic()-STARTED,
        "requires_external_exit_zero_and_durable_provider_terminal":True})
    C.output_limit(); due()
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0
if __name__=="__main__":
    try:
        raise SystemExit(main())
    except BaseException as error:
        if isinstance(error,SystemExit) and error.code==0: raise
        try:
            signal.setitimer(signal.ITIMER_REAL,max(0.001,HARD_DEADLINE-time.monotonic()))
            if C.OUT.is_dir() and not (C.OUT/"FAILURE.json").exists():
                C.create_json("FAILURE.json",{"schema":"hepta.scan-gold-audit.failure.v1",
                    "status":"failed","key":C.KEY,"phase":PHASE,
                    "error_type":type(error).__name__,"error":str(error),
                    "counts_completed_lower_bounds":dict(C.COUNTS),
                    "elapsed_before_failure_fsync_s":time.monotonic()-STARTED,
                    "no_automatic_retry":True})
        except BaseException: pass
        raise
