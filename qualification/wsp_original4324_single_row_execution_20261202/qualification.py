"""One conditional full original4324 qualification and canonical inverse."""
from pathlib import Path
from fractions import Fraction as F
import io
import json
import os
import resource
import stat
import struct
import sys
import time
import traceback

CPU0=time.process_time()
CHILD0=resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0=time.monotonic()

import numpy as np
import inputs as inp
import execution_io as runio
import plan_math as pm
import value_audit as audit

IMPORT_CPU=time.process_time()-CPU0
IMPORT_WALL=time.monotonic()-WALL0
PROFILE="hepta.joint-renewal.normalized-policy-delta-guard.v1"
REPLAY_PROFILE="hepta.original4324.full-network.normalized-research.v1"


def exact_parameter_gates(original,candidate,row,beta,protocol):
    before=inp.network_words(original);after=inp.network_words(candidate)
    assert np.all(np.abs(after)<=1e6)
    expected=before.copy()
    expected[row*85:(row+1)*85]=0.0;expected[row*85+83]=2.0;expected[4080+row]=-1.0
    expected[4272:4320]=0.0;expected[4272+row]=2.0;expected[4323]=0.0
    for head in range(3):expected[4320+head]=float(before[4320+head])+beta
    assert expected.tobytes()==after.tobytes()
    assert {k:v for k,v in original.items() if k!="network"}=={k:v for k,v in candidate.items() if k!="network"}
    changed=np.flatnonzero(before.view("<u8")!=after.view("<u8"))
    assert 0<len(changed)<=138
    difference=[F(float(y))-F(float(x)) for x,y in zip(before,after)]
    square=sum((x*x for x in difference),F(0))
    radius=inp.values(protocol["norm_screen"]["joint_radius_le_hex"],1)[0]
    assert square<=F(float(radius))**2
    partitions={"body":list(range(4128)),"Q":list(range(4128,4272))+list(range(4320,4323)),
                "belief":list(range(4272,4320))+[4323]}
    for name,indices in partitions.items():
        numerator=sum((difference[i]**2 for i in indices),F(0))
        denominator=sum((F(float(before[i]))**2 for i in indices),F(0))
        upper=inp.values(protocol["norm_screen"]["per_layer_relative_upper_le_hex"][name],1)[0]
        assert denominator>0 and numerator<=F(float(upper))**2*denominator
    return before,after,changed,{"changed_words":len(changed),"joint_squared_exact":str(square),
        "actual_RN_parameter_bias_matches":True,"fixed_family_support_exact":True,
        "all_layer_norm_gates_passed":True,"full_native_guard_will_recheck":True}


def directory_private(path):
    st=path.lstat()
    assert stat.S_ISDIR(st.st_mode) and not path.is_symlink()
    assert st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700


def no_float_json(value):
    if isinstance(value,float):raise AssertionError("artifact identity unexpectedly includes floats")
    if isinstance(value,list):
        for v in value:no_float_json(v)
    if isinstance(value,dict):
        for v in value.values():no_float_json(v)


def artifact_audit(out,guard,base,original_words,candidate_words,changed,base_path):
    assert guard["artifacts_published"] is True and guard["restored_original_bytes"] is True
    store=out/"state/weight-artifacts-v1";directory_private(store)
    ids=[guard[name]["artifact_id"] for name in ("candidate","restoration")]
    assert len(set(ids))==2 and sorted(x.name for x in store.iterdir())==sorted(ids)
    header_length=struct.unpack("<Q",base[:8])[0];offset=8+header_length
    expected_candidate=base[:offset]+candidate_words.tobytes()
    assert len(expected_candidate)==len(base)
    expected_changes=[{"index":int(i),"file_offset":offset+8*int(i),
        "expected_hex":original_words[i].tobytes().hex(),"replacement_hex":candidate_words[i].tobytes().hex()} for i in changed]
    records=[]
    for index,name in enumerate(("candidate","restoration")):
        receipt=guard[name];identity=ids[index]
        assert identity.startswith("wa1_") and len(identity)==68
        directory=store/identity;directory_private(directory)
        assert sorted(x.name for x in directory.iterdir())==["manifest.json","model.safetensors"]
        model=directory/"model.safetensors";manifest_path=directory/"manifest.json"
        for path in (model,manifest_path):
            st=path.lstat()
            assert stat.S_ISREG(st.st_mode) and not path.is_symlink()
            assert st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1
        raw=model.read_bytes();manifest=inp.loads(manifest_path.read_bytes())
        expected=expected_candidate if index==0 else base
        assert raw==expected and receipt["sha256"]==inp.sha(expected)
        assert receipt["artifact_path"]==str(model) and receipt["manifest_path"]==str(manifest_path)
        assert receipt["byte_length"]==len(base) and receipt["source_modified"] is False
        assert receipt["production_eligible"] is False and receipt["reused"] is False and receipt["exact_no_op"] is False
        assert manifest["artifact_id"]==identity and manifest["schema"]=="hepta.weight.native-artifact.v1"
        assert manifest["kind"]==receipt["kind"]==("fixed_network_patch" if index==0 else "fixed_network_restore")
        assert manifest["source_path"]==(str(base_path) if index==0 else str(store/ids[0]/"model.safetensors"))
        source=base if index==0 else expected_candidate
        assert manifest["source_sha256"]==receipt["source_sha256"]==inp.sha(source)
        assert manifest["target_sha256"]==inp.sha(expected)
        assert manifest["parent_artifact_id"]==(None if index==0 else ids[0])
        changes=expected_changes if index==0 else [dict(x,expected_hex=x["replacement_hex"],replacement_hex=x["expected_hex"]) for x in expected_changes]
        assert manifest["patch"]=={"tensor_name":"network.f64","dtype":"F64","tensor_file_offset":offset,
            "tensor_byte_length":34592,"source_size_bytes":len(base),"changes":changes}
        byte_changes=sum(a!=b for a,b in zip(source,expected))
        assert manifest["changed_bytes"]==receipt["changed_bytes"]==byte_changes and manifest["no_op"] is False
        canonical=dict(manifest);del canonical["artifact_id"];no_float_json(canonical)
        expected_id="wa1_"+inp.sha(json.dumps(canonical,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
        assert expected_id==identity
        records.append({"kind":name,"id":identity,"model_sha256":inp.sha(raw),
            "manifest_sha256":runio.file_hash(manifest_path),"complete_container_bytes":len(raw),
            "permission0600_nlink1":True,"exact_family_patch_and_inverse":True})
    assert inp.pin(base_path,inp.sha(base),len(base))==base
    report={"complete_original_inverse_verified":True,"source_unmodified":True,"artifacts":records,
            "active_pointer_changed":False,"serving_rollback_claimed":False}
    inp.write_json(out/"ARTIFACT_AUDIT.private.json",report)
    return report


def band(value):
    assert set(value)=={"lo","hi"} and all(np.isfinite(value[k]) for k in value)
    result=F(float(value["lo"])),F(float(value["hi"]))
    assert result[0]<=result[1]
    return result


def mean(bands):
    return sum((b[0] for b in bands),F(0))/len(bands),sum((b[1] for b in bands),F(0))/len(bands)


def metadata(result,params,binary,protocol):
    assert result["schema"]=="hepta.weight.original4324-full-research.v1"
    assert result["mode"]=="audit" and result["profile"]==REPLAY_PROFILE
    assert result["implementation_sha256"]==binary["implementation_sha256"]
    assert result["guard_implementation_sha256"]==protocol["runtime"]["guard_implementation_sha256"]
    assert result["checkpoint_sha256"]==params["expected_checkpoint_sha256"]
    assert result["candidate_checkpoint_sha256"]==params["expected_candidate_checkpoint_sha256"]
    assert result["source_sha256"]==params["expected_sha256"]
    assert result["public_sha256"]==[params["worlds"][0]["expected_public_sha256"]]
    assert result["artifacts_published"] is False and result["source_modified"] is False
    assert result["external_state_graph_accepted"] is False and result["external_hidden_or_scores_accepted"] is False


def main():
    root=Path(sys.argv[1]).resolve();out=root/"qualification_v1"
    out.mkdir(mode=0o700,exist_ok=False);os.umask(0o077)
    protocol=inp.loads((root/"PROTOCOL.json").read_bytes())
    budget=runio.Budget(CPU0,CHILD0,WALL0,protocol["budgets"]["full_qualification_cpu_seconds"],
        protocol["budgets"]["full_qualification_wall_seconds"])
    phase="admit_unique_proposal";status="QUALIFICATION_INCOMPLETE";error=None
    captured={};invoker=None;comparisons=[];quality=None;artifacts=None;inputs_initial={}
    proposal=None;aggregate=None;expected_calls=128;parameter_gates=None;status_before_exception=None
    def remember(path):
        inputs_initial[str(path)]={"sha256":runio.file_hash(path),"bytes":path.stat().st_size}
    try:
        seal,captured=runio.source_capture(root,out);runio.runtime_check(protocol)
        planning=root/"planning_v1"
        assert len(sys.argv)==3 and len(sys.argv[2])==64
        int(sys.argv[2],16);assert sys.argv[2]==sys.argv[2].lower()
        planning_manifest_raw=inp.pin(planning/"MANIFEST.json",sys.argv[2])
        planning_manifest=inp.loads(planning_manifest_raw)
        inputs_initial[str(planning/"MANIFEST.json")]={"sha256":sys.argv[2],"bytes":len(planning_manifest_raw)}
        def planned(name):
            item=planning_manifest[name]
            raw=inp.pin(planning/name,item["sha256"],item["bytes"])
            inputs_initial[str(planning/name)]=item
            return raw
        proposal=inp.loads(planned("RESULT.json"))
        assert proposal["status"]=="ONE_CANDIDATE_READY_FOR_FULL_NATIVE_QUALIFICATION"
        assert proposal["source_seal_sha256"]==runio.file_hash(root/"SOURCE_SEAL.json")
        assert not proposal["source_changes"] and not proposal["runtime_changes"] and not proposal["input_changes"]
        assert proposal["actual_requests"]==3 and not proposal["process_cleanup_unresolved"]
        assert proposal["final_resource_gate"]["passed"] and proposal["error"] is None
        snapshot=inp.loads(inp.pin(protocol["input_snapshot_path"],protocol["input_snapshot_sha256"]))
        inputs_initial[protocol["input_snapshot_path"]]={"sha256":protocol["input_snapshot_sha256"]}
        trace_root=Path(snapshot["trace_root"])
        trace_manifest=inp.loads(inp.pin(trace_root/"execution_v1/MANIFEST.json",snapshot["manifest"]["sha256"],snapshot["manifest"]["bytes"]))
        inputs_initial[str(trace_root/"execution_v1/MANIFEST.json")]=snapshot["manifest"]
        checkpoint=planned("original_checkpoint.json");base=planned("base4324.safetensors")
        candidate=planned("CANDIDATE_CHECKPOINT.private.json")
        assert inp.sha(checkpoint)==snapshot["checkpoint"]["sha256"]
        assert inp.sha(base)==snapshot["base_overlay"]["sha256"]
        assert inp.sha(candidate)==proposal["candidate"]["sha256"]
        selected=inp.loads(planned("ROW_SELECTION.private.json"))["selected_row"]
        bias_plan=inp.loads(planned("BIAS_PLAN.private.json"));beta=bias_plan["candidate_beta"]
        original_words,candidate_words,changed,parameter_gates=exact_parameter_gates(inp.loads(checkpoint),inp.loads(candidate),selected,beta,protocol)
        with np.load(io.BytesIO(planned("PLANNED_NATIVE_WORDS.private.npz")),allow_pickle=False) as z:
            expected={key:z[key].copy() for key in z.files}
        worlds=inp.loads(planned("WORLD_LINEAGE.private.json"));assert len(worlds)==128
        assert len(expected["common_hidden"])==59256
        inputs=out/"inputs";inputs.mkdir(mode=0o700)
        inp.write_bytes(inputs/"original_checkpoint.json",checkpoint)
        inp.write_bytes(inputs/"candidate_checkpoint.json",candidate)
        inp.write_bytes(inputs/"base4324.safetensors",base)
        for name in ("original_checkpoint.json","candidate_checkpoint.json","base4324.safetensors"):remember(inputs/name)
        state=out/"state";assert not state.exists()
        config={"state_dir":str(state),"controller_workspace_roots":[str(inputs)],
            "hosts":{"research_disabled":{"ssh_target":"unused","remote_state_dir":"/tmp/hepta-partial-unused",
                "platform":"linux","allow_execute":False,"allow_pty":False,"allow_write":False}}}
        inp.write_json(inputs/"RUNTIME_CONFIG.json",config)
        remember(inputs/"RUNTIME_CONFIG.json")
        radius=float(inp.values(protocol["norm_screen"]["joint_radius_le_hex"],1)[0])
        common={"operation":"plan","profile":PROFILE,
            "expected_implementation_sha256":protocol["runtime"]["guard_implementation_sha256"],
            "path":str(inputs/"base4324.safetensors"),"expected_sha256":inp.sha(base),
            "checkpoint_json":checkpoint.decode(),"expected_checkpoint_sha256":inp.sha(checkpoint),
            "candidate_checkpoint_json":candidate.decode(),"expected_candidate_checkpoint_sha256":inp.sha(candidate),
            "maximum_update_l2_norm":radius,"declared_edit_cost":0.0,"minimum_net_gain":2**-20}
        public_worlds=[]
        for ordinal,world in enumerate(worlds):
            assert world["ordinal"]==ordinal
            raw=world["public_json"].encode();assert inp.sha(raw)==world["expected_public_sha256"]
            item=snapshot["worlds"][ordinal]["public"]
            assert inp.pin(trace_root/item["path"],item["sha256"],item["bytes"])==raw
            inputs_initial[str(trace_root/item["path"])]=item
            inp.write_bytes(inputs/f"world_{ordinal:03}.public.json",raw)
            remember(inputs/f"world_{ordinal:03}.public.json")
            public_worlds.append({"public_json":world["public_json"],"expected_public_sha256":world["expected_public_sha256"]})
        invoker=runio.Invoker(out,budget,protocol,129)
        binary=protocol["runtime"]["binaries"]["full"]
        compare_out=out/"comparisons";compare_out.mkdir(mode=0o700)
        inp.write_json(out/"INTENT.json",{"source_commit":seal["git_commit"],"candidate_sha256":inp.sha(candidate),
            "planning_manifest_sha256":sys.argv[2],"maximum_audits":128,"maximum_conditional_owner_requests":1,"single_candidate":True,
            "all_audits_continue_after_word_or_value_failure":True,"new_worlds":0,"raw_law_requests":0})
        phase="all128_independent_full_bodies"
        for ordinal,world in enumerate(worlds):
            budget.check()
            params=dict(common,worlds=[public_worlds[ordinal]])
            request={"kind":"audit","params":params,"expected_replay_implementation_sha256":binary["implementation_sha256"]}
            request_path=inputs/f"world_{ordinal:03}.request.json";inp.write_json(request_path,request)
            remember(request_path)
            assert request_path.stat().st_size<=3*1024**2
            label=f"world_{ordinal:03}"
            path=invoker.invoke(label,binary,[inputs/"RUNTIME_CONFIG.json",request_path],
                {"request_sha256":runio.file_hash(request_path),"config_sha256":runio.file_hash(inputs/"RUNTIME_CONFIG.json")},
                {"baseline_full_bodies":world["states"],"candidate_full_bodies":world["states"],
                 "full_head_folds":8*world["states"]},40,64*1024**2)
            try:
                native=inp.loads(path.read_bytes());metadata(native,params,binary,protocol)
                item=snapshot["worlds"][ordinal]["trace"]
                inp.same_pin(item,trace_manifest[f"native/world_{ordinal:03}.json"])
                old=inp.loads(inp.pin(trace_root/item["path"],item["sha256"],item["bytes"]))
                inputs_initial[str(trace_root/item["path"])]=item
                comparison=audit.audit_world(compare_out,ordinal,native,old,world,expected,selected,budget.check)
                comparison["comparison_completed"]=True
            except (TimeoutError,MemoryError):
                raise
            except Exception as exception:
                comparison={"world":ordinal,"comparison_completed":False,"error":repr(exception)}
                inp.write_json(compare_out/f"world_{ordinal:03}.ERROR.json",comparison)
            comparisons.append(comparison)
        complete=len(comparisons)==128 and all(x["comparison_completed"] for x in comparisons)
        word_ok=complete and all(x["strict_all_word_parity"] and x["baseline_action_mismatches"]==0 and x["candidate_action_mismatches"]==0 for x in comparisons)
        graph_ok=complete and all(x["normalized_physical_graph_word_mismatches"]==0 for x in comparisons)
        value_ok=complete and all(x["all_state_gross_noninferiority"] for x in comparisons)
        qcap_ok=complete and all(x["actual_legal_Q_displacement_cap_passed"] for x in comparisons)
        if complete:
            roots=[tuple(F(v) for v in x["root_exact"]["gross_delta"]) for x in comparisons]
            gross=mean(roots)
            visits_old=mean([tuple(F(v) for v in x["root_exact"]["baseline_visits"]) for x in comparisons])
            visits_new=mean([tuple(F(v) for v in x["root_exact"]["candidate_visits"]) for x in comparisons])
            aggregate={"pooled_gross_exact":audit.encoded(gross),"pooled_gross_outward":list(audit.floats(gross)),
                "IID64_gross_outward":list(audit.floats(mean(roots[:64]))),
                "OOD64_gross_outward":list(audit.floats(mean(roots[64:]))),
                "baseline_expected_decisions_exact":audit.encoded(visits_old),
                "candidate_expected_decisions_exact":audit.encoded(visits_new),
                "visit_difference_exact":audit.encoded(inp.sub(visits_new,visits_old)),
                "positive_roots":sum(b[0]>0 for b in roots),"exact_zero_roots":sum(b==(F(0),F(0)) for b in roots),
                "NDU_status":"Unpriced","net_gain_conditional_on_actual_body_and_edit_prices":True}
        qualified=complete and word_ok and graph_ok and value_ok and qcap_ok and gross[0]>F(1,2**20)
        inp.write_json(out/"PRE_OWNER_GATE.json",{"complete":complete,"word_parity":word_ok,"graph_parity":graph_ok,
            "all_state_gross_noninferiority":value_ok,"Qcap":qcap_ok,"strict_pooled_gain":complete and gross[0]>F(1,2**20),
            "owner_permitted":qualified,"aggregate":aggregate})
        if not qualified:
            status="ONE_CANDIDATE_FULL_REPLAY_NOT_QUALIFIED"
        else:
            phase="one_pooled_original4324_roundtrip"
            stability={"source_changes":runio.source_changes(root,out,captured),
                "runtime_changes":runio.runtime_changes(protocol),"input_changes":runio.input_changes(inputs_initial)}
            inp.write_json(out/"PRE_OWNER_IDENTITY_GATE.json",stability)
            assert not any(stability.values()),"identity changed before conditional owner request"
            budget.check()
            expected_calls=129
            params=dict(common,operation="roundtrip",worlds=public_worlds)
            request={"kind":"guard","params":params}
            request_path=inputs/"GUARD.request.json";inp.write_json(request_path,request)
            remember(request_path)
            assert request_path.stat().st_size<=3*1024**2
            path=invoker.invoke("GUARD",binary,[inputs/"RUNTIME_CONFIG.json",request_path],
                {"request_sha256":runio.file_hash(request_path),"config_sha256":runio.file_hash(inputs/"RUNTIME_CONFIG.json")},
                {"baseline_full_bodies":59256,"candidate_full_bodies":59256,"full_head_folds":8*59256},40,1024*1024)
            guard=inp.loads(path.read_bytes())
            # Inspect compensation before interpreting quality, including refused quality.
            artifacts=artifact_audit(out,guard,base,original_words,candidate_words,changed,inputs/"base4324.safetensors")
            assert guard["schema"]=="hepta.weight.policy-semantic-guard.v1" and guard["profile"]==PROFILE
            assert guard["implementation_sha256"]==protocol["runtime"]["guard_implementation_sha256"]
            assert guard["checkpoint_sha256"]==inp.sha(checkpoint) and guard["candidate_checkpoint_sha256"]==inp.sha(candidate)
            assert guard["source_sha256"]==inp.sha(base) and guard["derived_patch"]["changed_words"]==len(changed)
            quality=guard["quality"]
            native_rows=quality.get("worlds",[])
            for ordinal,row in enumerate(native_rows):
                assert row["public_sha256"]==worlds[ordinal]["expected_public_sha256"]
                assert row["states_enumerated"]==row["states_checked"]==worlds[ordinal]["states"]
                gain=band(row["root_gross_gain"])
                assert struct.pack(">d",float(gain[0])).hex()==row["root_gross_gain_lower_f64_bits"]
                audit.intersect(gain,roots[ordinal])
            if guard["accepted"]:
                assert quality["accepted"] and quality["worlds_requested"]==quality["worlds_checked"]==128
                assert quality["states_enumerated"]==59256 and quality["complete_requested_cohort_evaluated"]
                assert quality["all_state_gross_noninferiority"] and quality["full_requested_cohort_qualified"]
                native_gross=band(quality["uniform_cohort_mean_gross_gain"])
                audit.intersect(native_gross,gross)
                assert native_gross[0]>F(1,2**20)
                status="ORIGINAL4324_SINGLE_ROW_NATIVE_QUALIFIED"
            else:
                status="ONE_CANDIDATE_REFUSED_BY_NATIVE_GUARD_AND_RESTORED"
        budget.check()
    except BaseException as exception:
        status_before_exception=status;status="QUALIFICATION_FAILED_OR_INCOMPLETE"
        error=repr(exception)
        inp.write_json(out/"ERROR.json",{"phase":phase,"error":error,"traceback":traceback.format_exc()})
    finally:
        if invoker is not None:invoker.persist()
        status_before_final_checks=status
        changes,runtime_changes,input_changes,resource_gate=runio.final_checks(root,out,captured,protocol,inputs_initial,budget)
        if changes or runtime_changes or input_changes:status="SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resource_gate["passed"]:status="RESOURCE_BUDGET_OR_CLEANUP_FAILURE"
        result={"schema":"hepta.original4324.single-row.full-qualification-result.v1","status":status,"phase":phase,"error":error,
            "status_before_exception":status_before_exception,"status_before_final_checks":status_before_final_checks,
            "actual_requests":0 if invoker is None else len(invoker.attempts),"expected_requests_for_completed_path":expected_calls,
            "world_comparisons":comparisons,"aggregate":aggregate,"native_quality":quality,"artifact_audit":artifacts,
            "parameter_gates":parameter_gates,"source_changes":changes,"runtime_changes":runtime_changes,"input_changes":input_changes,
            "source_seal_sha256":captured.get("SOURCE_SEAL.json",{}).get("sha256"),"process_cleanup_unresolved":budget.cleanup_unresolved,
            "final_resource_gate":resource_gate,"cpu_seconds":resource_gate["cpu_seconds"],"wall_seconds":resource_gate["wall_seconds"],
            "imports_cpu_seconds":IMPORT_CPU,"imports_wall_seconds":IMPORT_WALL,
            "timing_scope":"self+native children from before NumPy/helper imports through final checks; final serialization excluded",
            "new_worlds":0,"raw_law_runs":0,"gradient_calls":0,"fresh512_accessed":False,"final1024_accessed":False,
            "NDU_status":"Unpriced","same_architecture_is_not_a_cost_calibration":True,"production_adoption":False}
        inp.write_json(out/"RESULT.json",result);runio.final_manifest(out)
        print(json.dumps({"status":status,"phase":phase,"requests":result["actual_requests"],
            "cpu_seconds":result["cpu_seconds"],"wall_seconds":result["wall_seconds"]}),flush=True)
    return 0 if error is None and not changes and not runtime_changes and not input_changes and resource_gate["passed"] else 1

if __name__=="__main__":sys.exit(main())

