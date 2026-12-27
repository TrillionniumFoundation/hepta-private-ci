"""One independent fixed-static15 SSE step from the same saved B2 owner."""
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
    store=None;error=result=None;timings={}
    try:
        if shutil.disk_usage(output).free<6<<30:
            raise ValueError("Fixed six GiB free disk admission")
        old_pin=check_sources(old,OLD_SOURCE_SHA)
        source_pin=check_sources(source,args.new_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        dependencies=json.loads((source/"DEPENDENCIES.json").read_bytes())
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
        from natural400_common import owned
        from modal_recording import Recorder,cost
        import mm4_direct as direct
        import direct_live
        import direct_support
        import direct_target_cache
        import modal_actuators as act
        import modal_proposals as proposals
        import mm4_inputs
        import mm4_restore
        import mm4_fees
        import saved_checkpoint
        import supervised_terminal as st
        import once_support
        from vector_retention import Retention
        if np.__version__!=lock["numpy_version"] or sys.version.split()[0]!=lock["version"]:
            raise ValueError("Original Python and NumPy version")
        input_raw,input_pin=raw_pin(args.input_binding)
        if input_pin["sha256"]!=PUBLIC_BINDING_SHA:
            raise ValueError("Exact old two development rows")
        admitted=mm4_inputs.admit_public_binding(json.loads(input_raw),old)
        cp_metadata=json.loads((source/"CHECKPOINT_METADATA.json").read_bytes())
        save(output/"PROTOCOL.json",protocol)
        save(output/"ADMISSION.json",{"old_source":old_pin,"new_source":source_pin,
            "input_binding":input_pin,"native_worker_started":False,
            "checkpoint_npz":{k:cp_metadata[k] for k in ("path","bytes","sha256")},
            "selected_checkpoint_phase":"shared","already_exposed_development":True,
            "new_unseen_or_prospective":False,"original_target_source_file_reads_expected":0,"released_target_artifact_reads_expected":1,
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
        exports=direct_target_cache.load_exports(dependencies,public,owner.source_manifest_sha256,
            retain=store.snapshot)
        cache=exports["cache"]
        bindings=tuple(st.TargetBinding(**v).validate() for v in exports["binding_values"])
        terminal=st.SmoothTerminal(source_map["supervised_terminal.py"]["sha256"],bindings).validate()
        if terminal.identity!=exports["expected_terminal_identity"]:
            raise ValueError("Same complete fixed supervision as the joint study")
        store.snapshot("Direct.admitted_fixed_supervision",
            {k:v for k,v in exports.items() if k!="cache"},compare=True)
        save(output/"TERMINAL_DEFINITION.json",terminal.definition)
        save(output/"DEPENDENCY_EVIDENCE.json",exports["evidence"])
        fixed_definition=terminal.definition
        control_words=direct_support.frozen_controls(owner,control)
        for value,bound in ((owner.drive_raw,16.0),(control.weight,4.0),(control.bias,4.0)):
            if np.any((value==0)&np.signbit(value)) or np.any(np.abs(value)>bound):
                raise ValueError("Pinned inactive words must survive exact original zero-direction projection")
        fee_source=hashlib.sha256((old/"bindings/ORIGINAL_T_FEE_CONTRACT.txt").read_bytes()).hexdigest()
        price=mm4_fees.policy(fee_source)
        fees=tuple(mm4_fees.per_row(p,price) for p in public["packets"])
        store.snapshot("once.original_fixed_fee_policy",{"price":price,"fees":fees})
        counts=tuple(len(act.selected_positions(p,0,0)) for p in public["packets"])
        if counts!=(4,4):raise ValueError("Fixed original four text slots per row")
        expected=direct.expected_work(counts)
        store.snapshot("once.preregistered_protocol",{"protocol":protocol,"expected_endpoint_work":expected,
            "before_owner_identity":owner.identity,"before_critic_identity":control.identity})
        event("admitted_real_saved_shared_checkpoint")
        baseline_rec=Recorder(expected,store.retain,max_calls=800)
        baseline=direct.run(base,owner,public,fees,cache,recorder=baseline_rec)
        for i,row in enumerate(baseline["rows"]):
            if (row["packet"].identity!=bindings[i].packet_identity
                or row["frames"][("static",15)].output.identity!=bindings[i].baseline_output_identity):
                raise ValueError("Exactly the original shared baseline outputs and frozen target alignment")
        event("Direct_baseline_128_hard_payloads_closed_and_scored")
        before=direct_live.forward(base,owner,baseline["rows"],fees,terminal,
                                  retain=store.snapshot,label="Direct_before")
        bars=direct_live.pullback(before,control,retain=store.snapshot)
        fd=direct_support.qualify(base,owner,control,public,fees,terminal,bars,store=store,output=output)
        saved_checkpoint.require_frozen(base,kernel,frozen)
        direct_support.require_frozen_controls(owner,control,control_words)
        event("Direct_independent_static_reverse_and_four_parameter_points_qualified")
        gradients=direct_support.gradient_map(bars)
        arrays=proposals.arrays(owner,control)
        directions={};summary=[]
        for name in proposals.NAMES:
            active=name in direct_live.ACTIVE
            g=gradients[name] if active else np.zeros_like(arrays[name])
            if g.shape!=arrays[name].shape or not np.isfinite(g).all():
                raise ValueError("Complete eight active block gradients and three structural zero blocks")
            maximum=float(np.max(np.abs(g)))
            d=owned(g/maximum if maximum else np.zeros_like(g))
            directions[name]=d
            summary.append({"name":name,"functionally_active":active,"words":int(g.size),
                "gradient_linf":maximum,"gradient_l2":float(np.linalg.norm(g)),
                "unprojected_directional_derivative":float(np.sum(g*d))})
        store.snapshot("Direct.complete_eight_block_normalized_direction",
            {"gradients":gradients,"directions":directions,"summary":summary,"step":1.0/16.0},compare=True)
        if sum(x["unprojected_directional_derivative"] for x in summary)<=0:
            raise ValueError("Nonzero fixed Direct ascent direction")
        proposal=proposals.propose(base,owner,control,directions,step=1.0/16.0,
            proposal_source="continuous_surrogate_VJP",proposal_source_sha256=args.new_manifest,
            retain=lambda value:store.snapshot("Direct.actual_fixed_proposal",value))
        next_owner,next_control=proposal["actuator"],proposal["critic"]
        saved_checkpoint.require_frozen(base,kernel,frozen)
        direct_support.require_frozen_controls(next_owner,next_control,control_words)
        candidate_rec=Recorder(expected,store.retain,max_calls=800)
        candidate=direct.run(base,next_owner,public,fees,cache,recorder=candidate_rec)
        event("Direct_candidate_128_hard_payloads_closed_and_scored")
        if terminal.definition!=fixed_definition:raise ValueError("No new alignment or target law")
        after=direct_live.forward(base,next_owner,candidate["rows"],fees,terminal,
                                 retain=store.snapshot,label="Direct_after")
        saved_checkpoint.require_frozen(base,kernel,frozen)
        direct_support.require_frozen_controls(next_owner,next_control,control_words)
        before_hard=direct_support.compact_hard(baseline)
        after_hard=direct_support.compact_hard(candidate)
        save(output/"HARD_BEFORE.json",before_hard);save(output/"HARD_AFTER.json",after_hard)
        payloads=direct_support.payload_comparison(baseline,candidate)
        save(output/"ALL_HARD_PAYLOAD_COMPARISONS.json",payloads)
        after_npz=once_support.save_new11(output,"NEW11_AFTER",next_owner,next_control)
        checkpoints={"before":before_npz,"after":after_npz,
            "frozen_base_identity":base.identity,"frozen_kernel_identity":kernel.source_id,
            "original_complete_saved_npz":{k:cp_metadata[k] for k in ("path","bytes","sha256")}}
        save(output/"CHECKPOINTS.json",checkpoints)
        cache_record=cache.record()
        store.snapshot("Direct.complete_final_cache_record",cache_record)
        store.snapshot("Direct.complete_endpoint_pair",{
            "before_generation":baseline["generation_close"],"after_generation":candidate["generation_close"],
            "before_static_table":baseline["static_comparators"],"after_static_table":candidate["static_comparators"],
            "before_smooth_return":before["returned"],"after_smooth_return":after["returned"],
            "before_owner":owner,"before_control":control,"after_owner":next_owner,"after_control":next_control,
            "proposal":proposal,"terminal_definition_identity":terminal.identity,
            "checkpoint_files":checkpoints,"old23_kernel_drive_critic_words_frozen":True},compare=True)
        if (any(store.native_commands.values()) or any(store.native_returns.values())
            or store.native_terminal is not None):
            raise ValueError("No native worker or hidden native call in Direct")
        if check_sources(old,OLD_SOURCE_SHA)!=old_pin or check_sources(source,args.new_manifest)!=source_pin:
            raise ValueError("Original or new frozen source changed")
        if cache_record["cache_reuses"]!=2 or cache_record["failed"]:
            raise ValueError("Exactly two closed Direct cache returns")
        event("Direct_complete_fixed_once_endpoints")
        gain=after["returned"]["value"]-before["returned"]["value"]
        hard15_gain=after_hard["fixed_static15_value"]-before_hard["fixed_static15_value"]
        result={"schema":"ndu.mm4.independent-Direct-static15-SSE-once.v1","passed":True,
            "execution_and_qualification_passed_not_an_improvement_gate":True,
            "new_source_manifest_sha256":args.new_manifest,
            "terminal_definition_identity":terminal.identity,
            "target_binding_identities":[b.identity for b in bindings],
            "fixed_training_static_mask":15,"before_smooth_static15_CE":before["returned"]["value"],
            "after_smooth_static15_CE":after["returned"]["value"],"smooth_static15_CE_gain":gain,
            "smooth_training_objective_improved":gain>0,
            "before_hard_static15_CE":before_hard["fixed_static15_value"],
            "after_hard_static15_CE":after_hard["fixed_static15_value"],"hard_static15_CE_gain":hard15_gain,
            "hard_static15_improved":hard15_gain>0,
            "before_hard_best_static":before_hard["best_static_value"],
            "after_hard_best_static":after_hard["best_static_value"],
            "before_best_static_mask_diagnostic":before_hard["best_static_development_diagnostic"],
            "after_best_static_mask_diagnostic":after_hard["best_static_development_diagnostic"],
            "gradient_summary":summary,"proposal_changes":list(proposal["changes"]),
            "direction_identity":proposal["direction_identity"],"checkpoint_files":checkpoints,
            "payloads_changed":payloads["changed_payloads"],"frozen_static0_payloads_unchanged":True,
            "old23_kernel_drive_critic_raw_words_unchanged":True,"target_cache":cache_record,
            "actual_parameter_qualification":{"checks":2,"perturbed_points":4,
                "max_absolute_error":max(c["absolute_error"] for c in fd["checks"])},
            "work":{"hard_static_tables":2,"hard_bundles":64,"hard_payloads":256,
                "native_calls":0,"full_static_endpoint_named_calls_each":749,
                "full_static_endpoint_work_each":expected,
                "input_restore_named_calls":len(load_rec.rows),"checkpoint_restore_named_calls":len(cp_rec.rows),
                "new_original_target_source_reads":0,"released_target_artifact_reads":1,
                "fixed_terminal_artifact_reads":1,"joint_independent_readback_artifact_reads":1,
                "target_cache_return_events":2,
                "original_codec_decodes":load_rec.returned_work["decode"]+baseline_rec.returned_work["decode"]
                    +candidate_rec.returned_work["decode"],
                "new_continuous_static_FD_graphs":4,"continuous_FD_named_calls_each":28,
                "continuous_FD_work_each":fd["points"][0]["actual_work"],
                "terminal_evaluate_calls":12,"actuator_reverse_calls":8,
                "optimizer_steps":1,"step_searches":0,"candidate_attempts":1,"foundation_encoder_calls":0,
                "new_functionally_active_blocks":8,"new_trainable_output_words":16120,
                "new_blocks_with_changed_words":sum(int(x["changed_words"]>0) for x in proposal["changes"]),
                "old_parameter_block_updates":0,"inactive_drive_critic_block_updates":0},
            "scope":{"actual_same_saved_B2_shared_start":True,"independent_static_gradient":True,
                "joint_dynamic_bars_used":False,"same_frozen_joint_supervision":True,
                "no_realign_or_best_static_training_max":True,"fixed_block_normalized_step":1.0/16.0,
                "same_original_prices_with_static_only_costs":True,"critic_paid_fees_charged":False,
                "same_upper_allowance_not_equal_actual_compute_claim":True,
                "new_original_target_source_access":False,"previously_exposed_development":True,
                "N7_targets_accessed":False,"unseen_generalization_claim":False,"global_optimality_claim":False,
                "hard_quality_gradient":False,"IEEE_interval_validation":False,
                "foundation_encoder_weights_trained":False,"automatic_adoption":False,"negative_results_kept":True},
            "stage_elapsed_seconds":timings}
        result["retention"]=store.finish()
        save(output/"RESULT.json",result)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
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
