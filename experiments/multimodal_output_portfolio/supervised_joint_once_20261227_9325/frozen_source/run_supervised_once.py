"""One frozen SSE-NDU update of eleven new blocks on the actual saved B2 owner."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import shutil
import sys
import time
import traceback
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from science_common import (OLD_SOURCE_SHA,PUBLIC_BINDING_SHA,raw_pin,stream_pin,
                            canonical,save,check_sources)

def main(args):
    started=time.monotonic()
    output=Path(args.output);output.mkdir(exist_ok=False)
    old=Path(args.parent_source);source=Path(__file__).resolve().parent
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(1150,1200))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(3<<30,3<<30))
    client=store=None;error=result=None;timings={}
    try:
        if shutil.disk_usage(output).free<6<<30:
            raise ValueError("Fixed six GiB free disk admission")
        old_pin=check_sources(old,OLD_SOURCE_SHA)
        source_pin=check_sources(source,args.new_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        prerequisites=json.loads((source/"PREREQUISITES.json").read_bytes())
        prerequisite_returns={}
        for label,item in prerequisites.items():
            raw,pin=raw_pin(item["path"])
            if pin!={k:item[k] for k in ("bytes","sha256")}:
                raise ValueError("Complete successful prerequisite original identity: "+label)
            value=json.loads(raw)
            if value.get("passed") is not True:
                raise ValueError("Failed prerequisite: "+label)
            prerequisite_returns[label]={"pin":pin,"original":value}
        lock=json.loads((old/"bindings/ENVIRONMENT_LOCK.json").read_bytes())
        if raw_pin(lock["python"]["path"])[1]!={k:lock["python"][k] for k in ("bytes","sha256")}:
            raise ValueError("Original Python binary")
        for entry in lock["dependency_files"].values():
            if raw_pin(entry["path"])[1]!={k:entry[k] for k in ("bytes","sha256")}:
                raise ValueError("Original selected numerical dependency")
        for directory in ("vendor","core","research","runner"):
            sys.path.insert(0,str(old/directory))
        sys.path.insert(0,str(source))
        import numpy as np
        from modal_recording import Recorder,cost
        import modal_study as full
        import modal_actuators as act
        import modal_proposals as proposals
        import modal_native_adapter as native
        import qvi_batch as q
        import ndu_weighted_driver as driver
        from native_c0_client import NativeClient
        import mm4_inputs
        import mm4_restore
        import mm4_fees
        import mm4_live_reverse as live
        import saved_checkpoint
        from released_targets import ReleasedDevelopmentTargets
        import supervised_terminal as st
        import frozen_alignment
        import actual_terminal_checks
        import once_support
        from vector_retention import Retention
        if np.__version__!=lock["numpy_version"] or sys.version.split()[0]!=lock["version"]:
            raise ValueError("Original Python and NumPy version")
        input_raw,input_pin=raw_pin(args.input_binding)
        if input_pin["sha256"]!=PUBLIC_BINDING_SHA:
            raise ValueError("Exact old two development rows")
        admitted=mm4_inputs.admit_public_binding(json.loads(input_raw),old)
        native_binding=json.loads((old/"bindings/NATIVE_ORIGIN.json").read_bytes())["binding"]
        native_pin=raw_pin(native_binding["binary_path"])[1]
        if native_pin!={"bytes":593656,"sha256":native_binding["binary_sha256"]}:
            raise ValueError("Exact old native executable")
        cp_metadata=json.loads((source/"CHECKPOINT_METADATA.json").read_bytes())
        target_pins=json.loads((source/"TARGET_INPUT_PINS.json").read_bytes())
        save(output/"PROTOCOL.json",protocol)
        save(output/"PREREQUISITE_ADMISSION.json",prerequisite_returns)
        save(output/"ADMISSION.json",{"old_source":old_pin,"new_source":source_pin,
            "input_binding":input_pin,"native":native_pin,
            "checkpoint_npz":{k:cp_metadata[k] for k in ("path","bytes","sha256")},
            "selected_checkpoint_phase":"shared","already_exposed_development":True,
            "new_unseen_or_prospective":False,"target_payload_reads_before_generation":0,
            "source_and_environment_admitted_before_science":True,
            "limits":{"wall_seconds":1100,"cpu_soft_hard":[1150,1200],"memory_bytes":2<<30,
                "raw_evidence_bytes":8<<30,"compressed_evidence_bytes":2<<30,"free_disk_bytes":6<<30}})
        copied=output/"frozen_source";copied.mkdir()
        source_files=json.loads((source/"SOURCE_MANIFEST.json").read_bytes())["files"]
        for name in ["SOURCE_MANIFEST.json",*sorted(source_files)]:
            raw,_=raw_pin(source/name)
            destination=copied/name;destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open("xb") as f:
                f.write(raw);f.flush();os.fsync(f.fileno())
            if destination.read_bytes()!=raw:raise ValueError("Complete frozen-source copied bytes")
        store=Retention(output/"evidence")
        def event(name):
            timings[name]=time.monotonic()-started
            print(json.dumps({"stage":name,"elapsed":timings[name]}),flush=True)
        load_rec=Recorder(cost(decode=8),store.retain,max_calls=128)
        public=mm4_inputs.load_public(admitted,load_rec)
        base,kernel=mm4_restore.load(admitted,recorder=load_rec)
        store.snapshot("once.complete_original_input_load",
            {"public":public,"base":base,"kernel":kernel,"ledger":load_rec.record()},compare=True)
        cp_rec=Recorder(cost(),store.retain,max_calls=64)
        owner,control=saved_checkpoint.load(base,kernel,cp_metadata,recorder=cp_rec)
        frozen=saved_checkpoint.frozen_words(base,kernel)
        before_npz=once_support.save_new11(output,"NEW11_BEFORE",owner,control)
        store.snapshot("once.saved_shared_checkpoint_words",before_npz)
        source_map=json.loads((source/"SOURCE_MANIFEST.json").read_bytes())["files"]
        target_rec=Recorder(cost(decode=8),store.retain,max_calls=32)
        targets=ReleasedDevelopmentTargets(admitted,public,target_pins,
            source_sha=source_map["released_targets.py"]["sha256"],
            owner_source_sha=owner.source_manifest_sha256,recorder=target_rec)
        fee_source=hashlib.sha256((old/"bindings/ORIGINAL_T_FEE_CONTRACT.txt").read_bytes()).hexdigest()
        price=mm4_fees.policy(fee_source)
        fees=tuple(mm4_fees.per_row(p,price) for p in public["packets"])
        store.snapshot("once.original_fixed_fee_policy",{"price":price,"fees":fees})
        counts=tuple(len(act.selected_positions(p,0,0)) for p in public["packets"])
        if counts!=(4,4):raise ValueError("Fixed original four text slots per row")
        expected=full.expected_work(counts)
        store.snapshot("once.preregistered_protocol",{"protocol":protocol,"expected_endpoint_work":expected,
            "before_owner_identity":owner.identity,"before_critic_identity":control.identity})
        event("admitted_real_saved_shared_checkpoint")
        client=NativeClient(native_binding,retain=store.native,before_compute=store.gate)
        adapter=native.ModalNativeAdapter(q,driver,client)
        baseline_rec=Recorder(expected,store.retain,max_calls=1600)
        baseline=full.run(base,owner,control,public,kernel,adapter,fees,
            targets.binding,targets,recorder=baseline_rec)
        event("baseline_hard_192_closed_and_scored")
        binding_return=frozen_alignment.build_bindings(baseline,retain=store.snapshot)
        bindings=tuple(st.TargetBinding(**v).validate() for v in binding_return["binding_values"])
        if tuple(b.identity for b in bindings)!=binding_return["binding_identities"]:
            raise ValueError("Exact returned actual target binding identities")
        terminal=st.SmoothTerminal(source_map["supervised_terminal.py"]["sha256"],bindings).validate()
        definition=terminal.definition
        save(output/"TERMINAL_DEFINITION.json",definition)
        save(output/"ACTUAL_BINDING_QUALIFICATION.json",binding_return)
        store.snapshot("once.frozen_actual_terminal",{"definition":definition,
            "identity":terminal.identity,"binding_return":binding_return},compare=True)
        actual_checks=actual_terminal_checks.qualify(baseline,terminal,retain=store.snapshot)
        save(output/"ACTUAL_TERMINAL_FD.json",actual_checks)
        event("actual_alignment_and_terminal_qualified")
        terminal_calls={"requested":0,"returned":0}
        def terminal_provider(i,key,frame):
            terminal_calls["requested"]+=1
            value=terminal.provider(i,key,frame)
            terminal_calls["returned"]+=1
            return value
        before_live=live.forward(base,owner,baseline["rows"],fees,adapter,terminal_provider,
            terminal_definition_identity=terminal.identity,retain=store.live)
        bars=live.pullback(before_live,retain=store.live)
        directions,direction_report=once_support.directions_from_bars(bars,owner,control,retain=store.snapshot)
        saved_checkpoint.require_frozen(base,kernel,frozen)
        event("baseline_complete_smooth_NDU_VJP")
        proposal=proposals.propose(base,owner,control,directions,step=1.0/16.0,
            proposal_source="continuous_surrogate_VJP",proposal_source_sha256=args.new_manifest,
            retain=lambda value:store.snapshot("once.actual_joint_block_proposal",value))
        next_owner,next_control=proposal["actuator"],proposal["critic"]
        saved_checkpoint.require_frozen(base,kernel,frozen)
        candidate_rec=Recorder(expected,store.retain,max_calls=1600)
        candidate=full.run(base,next_owner,next_control,public,kernel,adapter,fees,
            targets.binding,targets,recorder=candidate_rec)
        event("candidate_hard_192_closed_and_scored")
        if terminal.definition!=definition:
            raise ValueError("No target relabel or terminal replacement after update")
        after_live=live.forward(base,next_owner,candidate["rows"],fees,adapter,terminal_provider,
            terminal_definition_identity=terminal.identity,retain=store.live)
        if terminal_calls!={"requested":36,"returned":36}:
            raise ValueError("Exact two smooth endpoint terminal matrices")
        saved_checkpoint.require_frozen(base,kernel,frozen)
        payloads=once_support.payload_comparison(baseline,candidate)
        save(output/"ALL_HARD_PAYLOAD_COMPARISONS.json",payloads)
        before_hard=once_support.compact_endpoint(baseline)
        after_hard=once_support.compact_endpoint(candidate)
        save(output/"HARD_BEFORE.json",before_hard)
        save(output/"HARD_AFTER.json",after_hard)
        after_npz=once_support.save_new11(output,"NEW11_AFTER",next_owner,next_control)
        checkpoints={"before":before_npz,"after":after_npz,
            "frozen_base_identity":base.identity,"frozen_kernel_identity":kernel.source_id,
            "original_complete_saved_npz":{k:cp_metadata[k] for k in ("path","bytes","sha256")}}
        save(output/"CHECKPOINTS.json",checkpoints)
        target_record=targets.record()
        store.snapshot("once.complete_target_cache",{"state":target_record,"ledger":target_rec.record()})
        store.snapshot("once.complete_endpoint_pair",{
            "before_generation":baseline["generation_close"],"after_generation":candidate["generation_close"],
            "before_hard_global":baseline["global"],"after_hard_global":candidate["global"],
            "before_smooth_value":before_live.context_value,"after_smooth_value":after_live.context_value,
            "before_owner":owner,"before_control":control,"after_owner":next_owner,"after_control":next_control,
            "proposal":proposal,"terminal_definition_identity":terminal.identity,
            "checkpoint_files":checkpoints,"frozen_original_23_and_kernel":True},compare=True)
        client.close()
        if (client.sequence!=42 or len(client.contexts)!=32
            or store.native_commands!={"LINEARIZE":32,"VJP":8,"HELLO":1,"QUIT":1}
            or store.native_commands!=store.native_returns):
            raise ValueError("Exact 42 complete native request/return pairs and 32 fresh contexts")
        if (target_record["source_counts"]!={"descriptors":2,"payloads":8,"decodes":8}
            or len(target_record["generation_seals"])!=2 or target_record["failed"]):
            raise ValueError("One previously exposed target read and one fixed cache reuse")
        if check_sources(old,OLD_SOURCE_SHA)!=old_pin or check_sources(source,args.new_manifest)!=source_pin:
            raise ValueError("Frozen original and new source changed")
        event("complete_once_endpoints_and_native_close")
        gain=after_live.context_value-before_live.context_value
        hard_ndu_gain=after_hard["recursive_NDU"]-before_hard["recursive_NDU"]
        hard_ce_gain=after_hard["external_CE"]-before_hard["external_CE"]
        result={"schema":"ndu.mm4.actual-supervised-SSE-once.v1","passed":True,
            "execution_and_qualification_passed_not_an_improvement_gate":True,
            "new_source_manifest_sha256":args.new_manifest,
            "terminal_definition_identity":terminal.identity,
            "target_binding_identities":list(binding_return["binding_identities"]),
            "before_smooth_recursive_NDU":before_live.context_value,
            "after_smooth_recursive_NDU":after_live.context_value,"smooth_recursive_NDU_gain":gain,
            "smooth_recursive_NDU_improved":gain>0,
            "before_hard_recursive_NDU":before_hard["recursive_NDU"],
            "after_hard_recursive_NDU":after_hard["recursive_NDU"],"hard_recursive_NDU_gain":hard_ndu_gain,
            "before_hard_external_CE":before_hard["external_CE"],
            "after_hard_external_CE":after_hard["external_CE"],"hard_external_CE_gain":hard_ce_gain,
            "hard_recursive_NDU_improved":hard_ndu_gain>0,"hard_external_CE_improved":hard_ce_gain>0,
            "before_best_static":max(before_hard["constant_static_values"]),
            "after_best_static":max(after_hard["constant_static_values"]),
            "after_CE_minus_best_static":after_hard["CE_minus_best_static"],
            "direction_report":direction_report,"proposal_changes":list(proposal["changes"]),
            "direction_identity":proposal["direction_identity"],"checkpoint_files":checkpoints,
            "payloads_changed":payloads["changed_payloads"],"frozen_static0_payloads_unchanged":True,
            "old_23_and_kernel_all_raw_words_unchanged":True,"target_cache":target_record,
            "actual_terminal_qualification":{"checks":16,"evaluate_calls":34,
                "max_absolute_error":max(c["absolute_error"] for c in actual_checks["checks"])},
            "work":{"physical_graphs":2,"hard_bundles":96,"hard_payloads":384,
                "native_LINEARIZE":32,"native_VJP":8,"native_request_return_pairs":42,
                "native_fresh_contexts":32,"full_endpoint_named_calls_each":1491,
                "full_endpoint_work_each":expected,
                "input_restore_named_calls":len(load_rec.rows),
                "checkpoint_restore_named_calls":len(cp_rec.rows),"target_named_calls":len(target_rec.rows),
                "target_source_descriptor_reads":2,"target_source_payload_reads":8,"target_source_decodes":8,
                "total_original_codec_decodes":load_rec.returned_work["decode"]+target_rec.returned_work["decode"]
                    +baseline_rec.returned_work["decode"]+candidate_rec.returned_work["decode"],
                "terminal_evaluate_calls":actual_checks["evaluate_calls"]+terminal_calls["returned"],
                "alignment_DP_rows":2,
                "alignment_DP_cells":[x["alignment_dp_table_cells"] for x in binding_return["qualifications"]],
                "alignment_distance_rechecks":sum(x["quality_edit_distance_rechecks"] for x in binding_return["qualifications"]),
                "terminal_only_FD_checks":16,"extra_physical_FD_graphs":0,
                "optimizer_steps":1,"step_searches":0,"candidate_attempts":1,
                "foundation_encoder_calls":0,"old_parameter_block_updates":0,"new_parameter_blocks_selected":11,
                "new_parameter_blocks_with_changed_words":sum(int(x["changed_words"]>0) for x in proposal["changes"])},
            "scope":{"actual_saved_B2_shared_checkpoint":True,"old_target_free_probe_reused":False,
                "same_original_prices_and_fee_positions":True,"numeric_SSE_full_length_denominators":True,
                "fixed_text_labels_probability_is_not_edit_distance_gradient":True,
                "normalized_softmin_is_not_hard_min_gradient":True,
                "actual_hard_outputs_evaluated_independently":True,"old_development_targets_already_exposed":True,
                "unseen_or_prospective_generalization_claim":False,"global_optimality_claim":False,
                "IEEE_interval_validation":False,"foundation_encoder_weights_trained":False,
                "fixed_block_normalized_step":1.0/16.0,
                "box_projection":{"modal_drive":16.0,"other_ten_blocks":4.0},
                "automatic_adoption":False,"negative_results_kept":True},
            "stage_elapsed_seconds":timings}
        result["retention"]=store.finish()
        save(output/"RESULT.json",result)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        if client is not None and not client.closed:
            try:client.abort()
            except BaseException as abort_error:error["native_abort_error"]=repr(abort_error)
        if store is not None:
            try:error["retained_prefix"]=store.finish()
            except BaseException as retain_error:error["retention_final_error"]=repr(retain_error)
        save(output/"FAILED.json",error)
    passed=error is None and result is not None and result["passed"]
    status={"passed":passed,"error":error,"wall_seconds":time.monotonic()-started,
        "resource_usage":list(resource.getrusage(resource.RUSAGE_SELF)),
        "resource_usage_native_children":list(resource.getrusage(resource.RUSAGE_CHILDREN)),
        "stage_elapsed_seconds":timings,"no_automatic_retry":True,"old_outputs_untouched":True}
    save(output/"STATUS.json",status)
    archive_path=output.parent/(output.name+".original.zip")
    members=[]
    with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                raw,pin=raw_pin(path,3<<30)
                name=str(path.relative_to(output))
                archive.writestr(name,raw);members.append({"name":name,**pin})
    with zipfile.ZipFile(archive_path) as archive:
        for item in members:
            raw=archive.read(item["name"])
            if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
                raise ValueError("Complete every-member archive readback")
    archive_pin=stream_pin(archive_path,3<<30)
    save(output.parent/(output.name+".ARCHIVE_REPORT.json"),
        {"archive":{"path":str(archive_path),**archive_pin},"members":members,
         "every_member_verified":True,"passed":passed})
    print(json.dumps({"passed":passed,"output":str(output),"archive":archive_pin,
                      "error":None if error is None else error["message"]}),flush=True)
    return 0 if passed else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--parent-source",required=True)
    parser.add_argument("--new-manifest",required=True)
    parser.add_argument("--input-binding",required=True)
    raise SystemExit(main(parser.parse_args()))
