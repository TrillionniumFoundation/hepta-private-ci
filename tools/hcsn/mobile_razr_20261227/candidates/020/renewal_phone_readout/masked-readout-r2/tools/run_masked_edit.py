#!/usr/bin/env python3
"""Recompute a complete real episode on the frozen F64 stem and directly edit a separate masked action readout."""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,subprocess,sys,traceback
p=argparse.ArgumentParser()
p.add_argument("--root",required=True);p.add_argument("--candidate",required=True);p.add_argument("--out",required=True)
a=p.parse_args();R=Path(a.root).resolve();D=Path(a.candidate).resolve();O=Path(a.out);O.mkdir(mode=0o700)
A=R/"hcsn-renewal-phone-adapter-candidate-r1";P=R/"hcsn-renewal-phone-port-r1"
sys.path[:0]=[str(D/"source"),str(A/"source")]
def pin(p):
    b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def emit(path,value):
    with path.open("x") as f:f.write(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
def run(name,argv):
    argv=[str(x) for x in argv];emit(O/(name+".ARGV.json"),argv)
    r=subprocess.run(argv,capture_output=True,text=True)
    (O/(name+".stdout.txt")).write_text(r.stdout);(O/(name+".stderr.txt")).write_text(r.stderr)
    emit(O/(name+".RUN.json"),{"returncode":r.returncode,"stdout":pin(O/(name+".stdout.txt")),"stderr":pin(O/(name+".stderr.txt"))})
    if r.returncode:raise RuntimeError(name+" failed: "+str(r.returncode))
    return r.stdout
try:
    expected={
      A/"FREEZE-TYPED-ADAPTER.json":"aaddb69ced1b53aa4da8a502f9b7a01be72c3513676c37e22bb620285c09620e",
      A/"source/phone_stem_contracts.py":"aa37a0d5ae9ae8ea923c3e83fc44432645fc0a1d8a542c7c02dfaa5c48f4f5eb",
      A/"source/historical_sources.py":"080950a3b2babbb19a9e6ce04a2ae61fe8a8ed81e30eb8c6e8f494bd07a23da6",
      A/"corpus-pins.private.json":"045c1028e4dff94f762d82b02c69b8fe932f75876777f07181f6c1236c0ef0a8",
      D/"source/PhoneStemHistoricalReplay.java":"874f637c5209a013e1be210a110e51650ed6422c96799c399f7ff6e7898e2ce7",
      D/"source/masked_readout.py":"b5d39e3aaeebc5773789fd036afefdd6e73903ffd1d5b5806a233b0fe7575792",
      D/"source/historical_plan.py":"e3a390eaf414e8905fbd5a12ead7357b8c0d9119e6b1ada23a47c6fcfddbe251",
      P/"reference-r1/leased-stem-java-f64.bin":"101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6",
      P/"build-r1/leased-stem-f64.jar":"93e79c22db9be01ec600ff11e269f6691b931f37510246b5edd69db4f7ebd564"}
    for path,sha in expected.items():
        if pin(path)["sha256"]!=sha:raise ValueError("pinned input changed: "+str(path))
    emit(O/"INPUTS.json",[pin(path) for path in expected])
    snap=O/"source-snapshot";snap.mkdir()
    for path in (D/"source").glob("*"):
        if path.is_file():shutil.copyfile(path,snap/path.name)
    shutil.copyfile(Path(__file__),snap/Path(__file__).name)
    from historical_sources import load_corpus
    from historical_plan import prepare,masked_targets
    from masked_readout import masked_edit,PHONE_HEAD_ABI,F32_FIT_ATOL,PROTECTION_ATOL
    corpus=load_corpus(R,A/"corpus-pins.private.json")
    raw,plan=prepare(corpus);(O/"events.private.bin").write_bytes(raw);emit(O/"PLAN.private.json",plan)
    emit(O/"ORIGINAL-SOURCE-PINS.private.json",corpus.source_pins)
    classes=O/"classes";classes.mkdir();empty=O/"empty";empty.mkdir()
    jdk=R/"app-candidate013/toolchain/jdk/bin";jar=P/"build-r1/leased-stem-f64.jar"
    emit(O/"RUNTIME.json",{"python":sys.version,"python_executable":sys.executable,"java":pin(jdk/"java"),"javac":pin(jdk/"javac"),"reference_jar":pin(jar)})
    run("javac",[jdk/"javac","--release","8","-encoding","UTF-8","-proc:none","-implicit:none","-sourcepath",empty,
        "-cp",jar,"-d",classes,D/"source/PhoneStemHistoricalReplay.java"])
    before=[[0.0]*71 for unused in range(28)]
    initial=struct.pack("<1988f",*([0.0]*1988));(O/"phone-readout-before.f32le").write_bytes(initial)
    def replay(name,weight):
        text=run(name,[jdk/"java","-Xverify:all","-cp",str(classes)+":"+str(jar),
          "org.trillionnium.hepta.hcsn.renewal.PhoneStemHistoricalReplay",
          P/"reference-r1/leased-stem-java-f64.bin",expected[P/"reference-r1/leased-stem-java-f64.bin"],
          O/"events.private.bin",pin(O/"events.private.bin")["sha256"],weight,pin(weight)["sha256"],jar])
        result=json.loads(text);emit(O/(name+".json"),result);return result
    pre=replay("before",O/"phone-readout-before.f32le")
    features,targets,mask,protection,keys=masked_targets(pre,plan,corpus)
    emit(O/"MASKED-DATASET.private.json",{"schema":"hepta.phone-stem.partial-targets.v1",
      "row_keys":keys,"features71":features,"targets28":targets,"target_masks28":mask,"protection_masks28":protection,
      "unsupervised_targets_are_null":True,"protection_reference":"before readout outputs; not environment failure labels",
      "original_episode_partition":plan["episodes"],"phone_head_abi":PHONE_HEAD_ABI})
    coordinates=[]
    for i,row in enumerate(pre["rows"]):
        key=keys[i];original=plan["source_events"][row["event_id"]]
        source=plan["candidates"].get(key)
        if row["kind"]=="receipt":reason="explicit receipt-only feature protection; phone head must not decode receipt as an action"
        elif source["partition"]=="protect":reason="explicit whole JD protection episode; baseline output retention is not a failure label"
        elif source["supervision"]:reason="one actual effect target; other action coordinates explicitly retain baseline"
        else:reason="unexecuted Notes candidate; action coordinates UNKNOWN and unconstrained; globally untrained rows fixed"
        coordinates.append({"row_key":key,"episode_id":row["episode_id"],"targets":[{"head":h,"value":targets[i][h]} for h in range(28) if mask[i][h]],
          "protected_heads":[h for h in range(28) if protection[i][h]],
          "unknown_heads":[h for h in range(28) if not mask[i][h] and not protection[i][h]],
          "reason":reason,"source_refs":original["source_evidence_sha256"],
          "verified_effect_label":source["supervision"] if source else None})
    emit(O/"CONSTRAINTS-BEFORE-SOLVE.private.json",{"schema":"hepta.phone-stem.frozen-three-state-coordinate-contract.v1",
      "coordinates":coordinates,"original_byte_closure":pin(O/"ORIGINAL-SOURCE-PINS.private.json"),
      "plan":pin(O/"PLAN.private.json"),"actual_f64_replay":pin(O/"before.json"),
      "dataset":pin(O/"MASKED-DATASET.private.json"),"baseline_weights":pin(O/"phone-readout-before.f32le"),
      "target_coordinates":5,"explicit_protection_coordinates":618,"unknown_coordinates":21,
      "target_source":"real accepted effect or independently verified terminal only",
      "F32_fit_atol":F32_FIT_ATOL,"protection_atol":PROTECTION_ATOL,
      "business_adoption_allowed":False,"frozen_before_solve":True})
    constraint_pin=pin(O/"CONSTRAINTS-BEFORE-SOLVE.private.json")
    after,raw,fit=masked_edit(before,features,targets,mask,protection)
    if pin(O/"CONSTRAINTS-BEFORE-SOLVE.private.json")!=constraint_pin:raise AssertionError("constraint freeze changed")
    fit["constraints_before_solve"]=constraint_pin
    (O/"phone-readout-edited.f32le").write_bytes(raw);emit(O/"FIT.json",fit)
    post=replay("after",O/"phone-readout-edited.f32le")
    if len(pre["rows"])!=len(post["rows"]):raise AssertionError("replay count changed")
    same=[]
    for old,new in zip(pre["rows"],post["rows"]):
        x=dict(old);y=dict(new);x.pop("phone_output28");y.pop("phone_output28")
        if x!=y:raise AssertionError("non-readout numerical replay changed")
        same.append(old["event_id"]+":"+str(old["row_index"]))
    if pre["transitions"]!=post["transitions"] or pre["finals"]!=post["finals"]:raise AssertionError("state/clock adoption changed")
    target_errors=[];protect_errors=[];unknown_changes=[]
    for i,(old,new) in enumerate(zip(pre["rows"],post["rows"])):
        for h in range(28):
            if mask[i][h]:target_errors.append(abs(new["phone_output28"][h]-targets[i][h]))
            elif protection[i][h]:protect_errors.append(abs(new["phone_output28"][h]-old["phone_output28"][h]))
            else:unknown_changes.append(abs(new["phone_output28"][h]-old["phone_output28"][h]))
    java_fit=max(target_errors);java_protect=max(protect_errors)
    for path,sha in expected.items():
        if pin(path)["sha256"]!=sha:raise AssertionError("original source changed during run")
    fixed=[h for h in range(28) if h not in (21,22,23)]
    head={"schema":"hepta.phone-stem.separate-phone-action-head.v1","abi":PHONE_HEAD_ABI,
      "input_features":71,"outputs":28,"baseline":"new zero-initialized readout; no pre-existing phone competence",
      "trainable_coordinates":{"21":"verified CLICK effect support","22":"verified SET_TEXT effect support","23":"verified FINISH/goal support"},
      "protected_untrained_coordinates":fixed,"fixed_zero_feature_columns":[68,69],
      "scores_are_not_calibrated_probabilities":True,"original_stem_ACT_receipt_rules_retained":True,
      "original_model_sha256":expected[P/"reference-r1/leased-stem-java-f64.bin"],
      "actual_reference_core_id":pre["kernel_core_id"],"weights":pin(O/"phone-readout-edited.f32le"),
      "phone_head_id":hashlib.sha256((PHONE_HEAD_ABI+"\n"+pre["kernel_core_id"]+"\n"+pin(O/"phone-readout-edited.f32le")["sha256"]).encode()).hexdigest(),
      "business_adoption_allowed":False}
    emit(O/"PHONE-HEAD.json",head)
    result={"schema":"hepta.phone-stem.real-episode-three-state-edit-result.v2",
      "pass":bool(fit["f32_local_fit_pass"] and java_fit<=F32_FIT_ATOL and java_protect<=PROTECTION_ATOL),
      "scope":"HOST offline separate phone readout editing and teacher-forced real episode replay only",
      "original_source_files_revalidated":len(corpus.source_pins),"whole_episodes_replayed":2,
      "complete_successful_training_episodes":1,"protection_only_partial_episode":1,
      "independent_complete_success_heldout":0,"actual_positive_training_coordinates":len(target_errors),
      "actual_negative_training_coordinates":0,"unexecuted_candidates_labeled_negative":False,
      "kernel_forward_calls_per_pass":pre["kernel_forward_calls"],"numeric_rows_per_pass":len(pre["rows"]),
      "actual_java_f32_max_target_residual":java_fit,"actual_java_f32_max_protection_delta":java_protect,
      "protected_output_coordinates":len(protect_errors),"unknown_unconstrained_coordinates":len(unknown_changes),"max_unknown_output_change":max(unknown_changes or [0.0]),
      "constraints_before_solve":constraint_pin,"r1_failure_preserved":pin(R/"hcsn-renewal-masked-readout-candidate-r1/experiment-r1/RESULT.json"),"original_model_bytes_unchanged":True,
      "new_head_only_changed":True,"feature_state_clock_and_original_readout_exactly_preserved":True,
      "f32_fit":fit,"phone_head":pin(O/"PHONE-HEAD.json"),
      "before_replay":pin(O/"before.json"),"after_replay":pin(O/"after.json"),
      "private_dataset":pin(O/"MASKED-DATASET.private.json"),
      "source_files":[pin(x) for x in sorted((D/"source").glob("*")) if x.is_file()],
      "runner":pin(Path(__file__)),"python_gradient_calls":0,"optimizer_steps":0,
      "phone_calls":0,"app_modified":False,"generalization_claimed":False,"language_foundation_claimed":False,
      "business_adoption_allowed":False,"business_adoption_blockers":["NO_INDEPENDENT_COMPLETE_SUCCESS_HELDOUT","NO_CONFIRMED_NEGATIVE_ACTION_EFFECTS","NO_APP_OR_HIA_INTEGRATION","PHONE_OUTPUTS_NOT_CALIBRATED"]}
    emit(O/"RESULT.json",result)
    print(json.dumps({"pass":result["pass"],"result":pin(O/"RESULT.json"),"f32_target_residual":java_fit,"protection_delta":java_protect,
      "targets":len(target_errors),"protected":len(protect_errors),"unknown":len(unknown_changes),"business_adoption_allowed":False}))
except Exception as error:
    emit(O/"FAILURE.json",{"pass":False,"error":str(error),"traceback":traceback.format_exc(),"phone_calls":0})
    raise
