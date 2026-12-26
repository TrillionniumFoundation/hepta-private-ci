"""Read-only verification of saved failed-run bytes. No numeric library/author import."""
from pathlib import Path
import ast, csv, hashlib, io, json, struct, zipfile, time, resource

A = Path(__file__).resolve().parent
B = A.parent
O = A/"original"
S = O/"work/scientific"
D = A/"closeout_v1"
D.mkdir(exist_ok=False)
start_cpu = time.process_time()
start_wall = time.monotonic()
def read(p): return p.read_bytes()
def sha(b): return hashlib.sha256(b).hexdigest()
def pin(p):
    b=read(p);return {"bytes":len(b),"sha256":sha(b)}
def js(p):return json.loads(read(p))
def save(name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with open(D/name,"xb") as f:f.write(raw)
    return {"bytes":len(raw),"sha256":sha(raw)}
def finite64(raw):
    assert len(raw)%8==0
    words=struct.unpack("<"+"Q"*(len(raw)//8),raw)
    assert all((u>>52)&2047!=2047 for u in words)
    return len(words)
def npy(raw):
    assert raw[:6]==b"\x93NUMPY"
    version=tuple(raw[6:8])
    assert version in ((1,0),(2,0),(3,0))
    off=10 if version==(1,0) else 12
    n=int.from_bytes(raw[8:off],"little")
    hdr=ast.literal_eval(raw[off:off+n].decode("utf8" if version==(3,0) else "latin1"))
    assert set(hdr)=={"descr","fortran_order","shape"}
    assert hdr["fortran_order"] is False
    return hdr,raw[off+n:]

archive=A/"Hepta_PostCutoff_River_Three_Arm_Actual_Failed_20261220.private.zip"
assert pin(archive)=={"bytes":1485041,"sha256":"60d23afa50c28e1ba4832dd78697fcac198c7bf0426df3f90e472c5539e95fed"}
ret=js(O/"RETAINED_OUTPUTS.json")
assert ret["complete_scientific_run"] is False and ret["partial_prefixes_included"] is True
filepins={}
with zipfile.ZipFile(archive) as z:
    names=z.namelist()
    assert len(names)==len(set(names))==62
    assert set(names)==set(ret["files"])|{"RETAINED_OUTPUTS.json"}
    for name in names:
        raw=z.read(name)
        assert raw==read(O/name)
        if name!="RETAINED_OUTPUTS.json":
            expected=ret["files"][name]
            assert len(raw)==expected["bytes"] and sha(raw)==expected["sha256"]
        filepins[name]={"bytes":len(raw),"sha256":sha(raw)}
assert len(ret["files"])==61 and sum(p["bytes"] for p in ret["files"].values())==ret["total_bytes"]==5339727
proc=js(O/"control/PROCESS_RECEIPT.json")
entry=js(O/"control/ENTRY.json")
result=js(S/"RESULT.json")
collection=js(A/"diagnostic_sources/COLLECTION_RESULT.json")
proto=js(O/"frozen/PROTOCOL_FROZEN.json")
assert proc["child_launch_attempts"]==1 and proc["child_returncode"]==2
assert proc["overall_passed"] is False and proc["timed_out"] is False
assert proc["unknown_launch_outcome"] is False and proc["automatic_retry"] is False
assert result["status"]=="REPLAY_FAILED_OR_INCOMPLETE" and result["error"]=="audit_denials"
assert len(result["audit_denials"])==3
assert all(x=={"event":"open","details":"read_outside_bound_roots:/usr/lib/python312.zip"} for x in result["audit_denials"])
assert entry["error"]["message"]=="unindexed_output" and entry["ending_input_guard"] is True
assert entry["input_before"]==entry["input_after"]
assert len(entry["input_before"])==14
for k,v in entry["input_before"].items():
    assert v=={x:proto["input_files"][k][x] for x in ("bytes","sha256")}
assert collection["archive"]["sha256"]==pin(archive)["sha256"]
assert collection["retained_files"]==61 and collection["retained_bytes"]==5339727
assert collection["process_receipt"]["sha256"]==pin(O/"control/PROCESS_RECEIPT.json")["sha256"]
for k in ("combined_path_sha_digest","file_reads","member_bytes_hashed"):
    assert proc["runtime_before"][k]==proc["runtime_after"][k]
assert proc["runtime_before"]["file_reads"]==22590

counts=js(S/"OPERATION_CALL_COUNTS.json")
assert counts["counts"]==proto["expected_operation_counts"]
events=[json.loads(line) for line in read(S/"EVENTS.jsonl").decode().splitlines()]
assert len(events)==56 and [x["seq"] for x in events]==list(range(56))
assert all(events[i]["wall_seconds"]<=events[i+1]["wall_seconds"] for i in range(55))
histories={}; brackets={}; per_arm={}
for arm in ("wsp_finetune","same_arch_random_adam"):
    h=js(S/arm/"HISTORY.json")
    assert len(h)==24 and [r["epoch"] for r in h]==[0,1,2,5]+list(range(10,201,10))
    ev=[e for e in events if e["stage"]=="AUTHOR_CURVE_RECORD" and e["arm"]==arm]
    assert [e["record"] for e in ev]==h
    begin=[e for e in events if e["stage"]=="ADAM_ARM_ENTER" and e["arm"]==arm]
    end=[e for e in events if e["stage"]=="ADAM_ARM_RETURN" and e["arm"]==arm]
    assert len(begin)==len(end)==1 and begin[0]["seq"]<ev[0]["seq"]<ev[-1]["seq"]<end[0]["seq"]
    for k,v in proto["per_trained_arm_counts"].items():assert end[0]["counts"][k]==v
    assert counts["optimizer_metadata"][arm]["parameter_count"]==368
    hist=counts["optimizer_metadata"][arm]["optimizer_defaults"]
    assert hist["lr"]==0.003 and hist["betas"]==[0.9,0.999] and hist["eps"]==1e-8 and hist["weight_decay"]==0
    histories[arm]=h
    brackets[arm]={"begin_seq":begin[0]["seq"],"end_seq":end[0]["seq"],
                  "begin_wall":begin[0]["wall_seconds"],"end_wall":end[0]["wall_seconds"],
                  "after_only_subtracted_elapsed_wall":end[0]["wall_seconds"]-begin[0]["wall_seconds"],
                  "scope":"event bracket includes optimizer setup, training, final serialization and test scoring; not isolated training CPU",
                  "arm_cpu_durable":None}
    per_arm[arm]=end[0]["counts"]

shapes={"W0.npy":(18,10),"b0.npy":(18,),"W1.npy":(8,18),"b1.npy":(8,),"W2.npy":(2,8),"b2.npy":(2,)}
models={}
for arm,mp,rp in [
    ("saved_WSP","build/weights.npz","WSP_PARAMETERS.f64le"),
    ("wsp_finetune","wsp_finetune/weights.npz","wsp_finetune/PARAMETERS.f64le"),
    ("same_arch_random_adam","same_arch_random_adam/weights.npz","same_arch_random_adam/PARAMETERS.f64le")]:
    pieces=[];memberpins={}
    with zipfile.ZipFile(S/mp) as z:
        assert len(z.namelist())==7 and set(z.namelist())==set(shapes)|{"meta.npy"}
        for name,shape in shapes.items():
            raw=z.read(name);hd,data=npy(raw)
            assert hd["descr"]=="<f8" and hd["shape"]==shape
            n=1
            for q in shape:n*=q
            assert len(data)==8*n
            assert finite64(data)==n
            pieces.append(data);memberpins[name]={"bytes":len(raw),"sha256":sha(raw),"shape":list(shape)}
        hd,data=npy(z.read("meta.npy"))
        assert hd["shape"]==() and hd["descr"].startswith("<U")
        assert len(data)==int(hd["descr"][2:])*4
        metadata=json.loads(data.decode("utf-32-le"))
        assert metadata["act"]=="relu"
    raw=read(S/rp)
    assert len(raw)==2944 and b"".join(pieces)==raw
    models[arm]={"npz":pin(S/mp),"flat_f64":pin(S/rp),"members":memberpins,
                 "raw_concatenation_identical":True,"parameter_count":368}
assert finite64(read(S/"RANDOM_INITIAL_PARAMETERS.f64le"))==368

layout={"TRAIN_Z.f64le":(32,10),"TEST_Z.f64le":(2172,10),
        "WSP_TEST_LOGITS.f64le":(2172,2),"WSP_TEST_PROBA.f64le":(2172,2),
        "wsp_finetune/TEST_LOGITS.f64le":(2172,2),"same_arch_random_adam/TEST_LOGITS.f64le":(2172,2)}
arraypins={}
for rel,shape in layout.items():
    assert finite64(read(S/rel))==shape[0]*shape[1]
    arraypins[rel]={**pin(S/rel),"shape":list(shape),"saved_words_finite":True}
labels={}
for rel,n in [("TRAIN_LABELS.i64le",32),("TEST_LABELS.i64le",2172),
              ("WSP_TEST_PREDICTED_LABELS.i64le",2172),
              ("wsp_finetune/TEST_PREDICTIONS.i64le",2172),
              ("same_arch_random_adam/TEST_PREDICTIONS.i64le",2172)]:
    raw=read(S/rel); assert len(raw)==n*8
    values=list(struct.unpack("<"+"q"*n,raw));assert all(v in (0,1) for v in values)
    labels[rel]=values;arraypins[rel]={**pin(S/rel),"shape":[n],"encoding":"little-endian signed int64; labels 0/1"}
split=js(S/"SPLIT_ROW_IDENTITIES.json")
tr,te=split["train_row_ids"],split["test_row_ids"]
assert len(tr)==len(set(tr))==32 and len(te)==len(set(te))==2172
assert set(tr).isdisjoint(te) and sorted(tr+te)==list(range(2204))
csvpath=O/"frozen/dataset__dataset__river_tomorrow.csv"
rows=list(csv.DictReader(io.StringIO(read(csvpath).decode())))
assert len(rows)==2204
mapping={"not_rising":0,"rising":1}
assert [mapping[rows[i]["river_rising_tomorrow"]] for i in tr]==labels["TRAIN_LABELS.i64le"]
assert [mapping[rows[i]["river_rising_tomorrow"]] for i in te]==labels["TEST_LABELS.i64le"]
train_csv=read(S/"RECONSTRUCTED_AUTHOR_TRAIN.csv")
assert train_csv==read(O/"frozen/author_train__author_train__AUTHOR_TRAIN_CSV_EXACT_FROM_TRANSCRIPT.csv")
assert js(S/"AUTHOR_TRAIN_BYTE_ALIGNMENT.json")["identical"] is True

scores={"saved_WSP":js(S/"WSP_SCORE.json"),
        "wsp_finetune":js(S/"wsp_finetune/SCORE.json"),
        "same_arch_random_adam":js(S/"same_arch_random_adam/SCORE.json")}
after_only_confusions={}
for arm,rel in [
    ("saved_WSP","WSP_TEST_PREDICTED_LABELS.i64le"),
    ("wsp_finetune","wsp_finetune/TEST_PREDICTIONS.i64le"),
    ("same_arch_random_adam","same_arch_random_adam/TEST_PREDICTIONS.i64le")]:
    conf=[[0,0],[0,0]]
    for y,pred in zip(labels["TEST_LABELS.i64le"],labels[rel]):conf[y][pred]+=1
    correct=conf[0][0]+conf[1][1]
    assert correct/2172==scores[arm]["accuracy"]
    if arm!="saved_WSP":
        assert conf==scores[arm]["author_evaluate"]["confusion"]
        assert scores[arm]["selected_epoch"]==200 and scores[arm]["test_used_for_parameter_selection"] is False
    after_only_confusions[arm]={"confusion":conf,"correct":correct,"n":2172,
        "derivation":"after-only integer tally of saved prediction labels; no logits/forward recomputed"}

# Compare only the exact already-selected official historical task, split, arms.
historical_curves=B/"official/bench/results/curves/fresh-river_tomorrow-s0.json"
historical_results=B/"official/bench/results/results.jsonl"
ledger=js(B/"SOURCE_BYTE_LEDGER.json")["files"]
for p in (historical_curves,historical_results):
    rel=str(p.relative_to(B/"official"))
    bound=[x for x in ledger if x["path"]==rel];assert len(bound)==1
    assert pin(p)=={k:bound[0][k] for k in ("bytes","sha256")}
oldcurves=js(historical_curves)
history_comparison={}
for arm,key in (("wsp_finetune","wsp+finetune"),("same_arch_random_adam","same_arch_random+adam")):
    old=oldcurves[key];new=histories[arm]
    assert len(old)==len(new)==24 and [x["epoch"] for x in old]==[x["epoch"] for x in new]
    mismatches=[]
    for a,b in zip(old,new):
        assert set(a)==set(b)
        for k in a:
            if a[k]!=b[k]:
                mismatches.append({"epoch":a["epoch"],"field":k,"published":a[k],"actual":b[k]})
    history_comparison[arm]={"epoch_identities_equal":True,"full_record_equality":old==new,
                            "matching_fields":120-len(mismatches),"total_fields":120,
                            "all_mismatches":mismatches,
                            "final_record_published":old[-1],"final_record_actual":new[-1]}
alias={"wsp":"saved_WSP","wsp+finetune":"wsp_finetune","same_arch_random+adam":"same_arch_random_adam"}
selected=[]
for l in read(historical_results).decode().splitlines():
    row=json.loads(l)
    if row.get("dataset")=="river_tomorrow" and row.get("split")==0 and row.get("n_test")==2172 and row.get("method") in alias:
        arm=alias[row["method"]]
        same={k:row[k]==scores[arm][k] for k in ("accuracy","balanced_accuracy") if k in row and k in scores[arm]}
        if arm=="saved_WSP":same["roc_auc"]=row["roc_auc"]==scores[arm]["roc_auc"]
        selected.append({"arm":arm,"published":row,"saved_metric_equality":same})
assert len(selected)==3
assert all(all(r["saved_metric_equality"].values()) for r in selected)

# Source only diagnostic files must be exact installed/platform bytes.
installed=js(O/"frozen/INSTALLED_FILE_PINS.json")
platform=js(O/"frozen/PLATFORM_RUNTIME_PINS.json")["files"]
source_binds={}
for local,tail,pins in [
    ("instantiator.py","lib/python3.12/site-packages/torch/distributed/nn/jit/instantiator.py",installed),
    ("remote_module.py","lib/python3.12/site-packages/torch/distributed/nn/api/remote_module.py",installed),
    ("zipimport.py","/usr/lib/python3.12/zipimport.py",platform)]:
    x=[q for q in pins if q["path"]==tail];assert len(x)==1
    assert pin(A/"diagnostic_sources"/local)=={k:x[0][k] for k in ("bytes","sha256")}
    source_binds[local]=pin(A/"diagnostic_sources"/local)

actual_scientific=sorted(str(p.relative_to(S)) for p in S.rglob("*") if p.is_file())
assert len(actual_scientific)==35 and "OUTPUT_INDEX.json" not in actual_scientific
assert not any(p.startswith("tmp/") for p in actual_scientific)
expected_scientific=set(layout)|set(labels)|{
    "AUTHOR_TRAIN_BYTE_ALIGNMENT.json","EVENTS.jsonl","OPERATION_CALL_COUNTS.json","PREPROCESSOR.json",
    "PROFILE_AFTER.json","PROFILE_BEFORE.json","RANDOM_INITIAL_PARAMETERS.f64le","RECONSTRUCTED_AUTHOR_TRAIN.csv",
    "RESULT.json","SPLIT_ROW_IDENTITIES.json","WSP_PARAMETERS.f64le","WSP_SCORE.json",
    "build/build.py","build/lib.py","build/spec.json","build/weights.npz",
    "wsp_finetune/PARAMETERS.f64le","wsp_finetune/HISTORY.json","wsp_finetune/SCORE.json","wsp_finetune/weights.npz",
    "same_arch_random_adam/PARAMETERS.f64le","same_arch_random_adam/HISTORY.json",
    "same_arch_random_adam/SCORE.json","same_arch_random_adam/weights.npz"}
assert set(actual_scientific)==expected_scientific

handoff={"schema":"failed_run_saved_input_handoff_v1","qualification":"original_run_failed_not_retroactively_accepted",
 "source_archive":pin(archive),"model_A":models["saved_WSP"],
 "existing_inputs":{n:pin(S/n) for n in ("TRAIN_Z.f64le","TRAIN_LABELS.i64le","SPLIT_ROW_IDENTITIES.json",
 "PREPROCESSOR.json","WSP_PARAMETERS.f64le","build/weights.npz","TEST_Z.f64le","TEST_LABELS.i64le")},
 "train_H1_saved":False,"train_logits_saved":False,
 "missing_followup_work":"Any H1 or train-logit forward must be a newly declared counted operation in a separate contract.",
 "no_followup_numeric_work_done":True}

cost={"child_wait4_original":proc["wait4"],"child_wait4_user_plus_system_after_only":proc["wait4"]["user_seconds"]+proc["wait4"]["system_seconds"],
 "child_wall_seconds":proc["child_wall_seconds"],
 "parent_cpu_increment_after_archive":collection["parent_cpu_increment_after_archive"],
 "parent_wall_seconds":collection["wall_seconds"],
 "parent_rusage_after_archive_original":collection["parent_rusage_after_archive"],
 "worker_rusage_snapshot_original":result["worker_rusage_snapshot"],
 "arm_event_brackets_after_only":brackets,
 "cost_caveat":"worker snapshot overlaps wait4; arm CPU was not saved because run returned no result; event brackets are not isolated training costs"}
summary={"schema":"postcutoff_three_arm_saved_bytes_review_v1","after_only_passed":True,
 "original_qualification_passed":False,"original_status":result["status"],
 "new_build_or_training_or_forward_calls":0,"new_library_numeric_imports":0,
 "archive":pin(archive),"retained_files":61,"retained_bytes":5339727,"zip_members":62,
 "scientific_files":35,"scientific_output_index_present":False,
 "scientific_files_after_child_exit":actual_scientific,
 "failure_time_unindexed_file_names_available":False,
 "count_contract_equal":True,"counts":counts["counts"],"profile_events":counts["profile_events"],
 "per_trained_arm_counts":per_arm,"events":56,"durable_history_records":48,
 "model_word_reviews":models,"array_identity_review":arraypins,
 "split_partition_and_label_identity":True,"author_train_exact_original_bytes":pin(S/"RECONSTRUCTED_AUTHOR_TRAIN.csv"),
 "saved_scores":scores,"after_only_saved_prediction_tallies":after_only_confusions,
 "historical_metric_comparison":selected,
 "historical_curve_comparison_ref":"HISTORICAL_CURVE_COMPARISON.json",
 "input_before_after_match":True,"runtime_before_after_identity_digest":proc["runtime_before"]["combined_path_sha_digest"],
 "runtime_pinned_file_reads_each":22590,"runtime_member_bytes_hashed_each":proc["runtime_before"]["member_bytes_hashed"],
 "audit_denials_original":result["audit_denials"],"entry_error_original":entry["error"]["message"],
 "diagnostic_source_pins":source_binds,"costs":cost,
 "original_archive_library_file_id":"libfile_fde3_f-199b6f95d4948191a07fcfead38b57b1_8da960a3c0b48191a74898256d846263",
 "after_only_verifier_cost":{"process_cpu_increment":time.process_time()-start_cpu,
 "wall_seconds":time.monotonic()-start_wall,"rusage_snapshot_user":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
 "rusage_snapshot_system":resource.getrusage(resource.RUSAGE_SELF).ru_stime}}
save("ALL_RETAINED_FILE_PINS.json",filepins)
save("HISTORICAL_CURVE_COMPARISON.json",history_comparison)
save("SAVED_INPUT_HANDOFF.private.json",handoff)
save("ACTUAL_SAVED_BYTES_REVIEW.json",summary)
print(json.dumps({"after_only_passed":True,"original_qualification_passed":False,
 "models":{k:{"npz":v["npz"],"flat_f64":v["flat_f64"]} for k,v in models.items()},
 "history_mismatch_fields":{k:len(v["all_mismatches"]) for k,v in history_comparison.items()},
 "historical_final_metrics_equal":True,"child_wait4_cpu":cost["child_wait4_user_plus_system_after_only"],
 "after_only_output":str(D)},sort_keys=True))

