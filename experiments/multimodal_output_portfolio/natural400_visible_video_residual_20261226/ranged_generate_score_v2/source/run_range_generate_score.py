"""One new 48-bundle actual generation/scoring role; original numerical bodies are unchanged; F32 import uses the explicit recovered profile."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fresh_io import canonical,parse,stable,write,Output
from range_stage_common import need,identity,Reader,COMMIT
from range_stage_archive import source_originals,inventory

def main():
    parser=argparse.ArgumentParser()
    for n in ("source-manifest","commit","authorization","inputs","inputs-sha256"):
        parser.add_argument("--"+n,required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent
    originals=source_originals(source,args.source_manifest)
    plan=parse(originals["PLAN_FIXED.json"])
    need(plan["schema"]=="natural400.ranged-generate-score.plan.v2"
         and str(source)==plan["source_root"] and sys.flags.isolated and sys.dont_write_bytecode,
         "Actual isolated frozen child entry")
    outroot=Path(plan["output"])/"science"
    output=Output(outroot,plan["work_seconds"],plan["output_bytes"])
    job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    primary=None;errors=[];stores={};meters={};generation_proof=None;result=None
    private_gate=None;actual_generation=None;actual_scoring=None
    def failure(stage,exc):
        row={"stage":stage,"type":type(exc).__name__,"message":str(exc)}
        errors.append(row)
        try:sys.stderr.write(canonical(row).decode());sys.stderr.flush()
        except BaseException:pass
    try:
        for name,raw in originals.items():output.put("source/"+name,raw)
        pubraw=stable(args.authorization,262144)
        output.put("ROOT_ACTUAL_PUBLICATION.original.json",pubraw);pub=parse(pubraw)
        need(pub.get("schema")=="natural400.ranged-generate-score.authorization.v2"
             and pub.get("actual_source_commit")==args.commit and COMMIT.fullmatch(args.commit)
             and pub.get("source_manifest_sha256")==args.source_manifest
             and pub.get("host")=="desktop" and pub.get("role")=="generate_all_then_score"
             and pub.get("output")==plan["output"]
             and pub.get("normal_h_idempotency_key")==plan["normal_h_idempotency_key"]
             and pub.get("input_binding_sha256")==args.inputs_sha256
             and pub.get("all_source_bytes_verified") is True and pub.get("execution_authorized") is True
             and pub.get("actual_encoder_and_all_producers_accepted") is True
             and pub.get("original_accepted_owner_export_verified") is True
             and pub.get("source_only_template",False) is False,
             "Actual reviewed publication and complete input authority")
        raw=stable(args.inputs,4*1024**2)
        output.put("INPUT_BINDING.original.json",raw)
        need(identity(raw)["sha256"]==args.inputs_sha256,"Actual root-frozen input binding")
        inputs=parse(raw)
        need(type(inputs) is dict and set(inputs)=={"schema","encoder","owner"}
             and inputs["schema"]=="natural400.ranged-generate-score.inputs.v2",
             "Only actual encoded cohort and accepted owner; no new selection or scalar targets")
        need(type(job) is str and job
             and not [k for k in os.environ if k.startswith("HEPTA_") and k!="HEPTA_RUNTIME_JOB_ID"],
             "Preserved normal runtime identity")
        available=sorted(os.sched_getaffinity(0));need(available,"One available CPU")
        os.sched_setaffinity(0,{available[0]})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
        requested={"CPU":(plan["cpu_seconds"],plan["cpu_seconds"]+10),
            "AS":(plan["child_memory_bytes"],)*2,"FSIZE":(plan["archive_bytes"],)*2,
            "NOFILE":(128,128),"CORE":(0,0)}
        actual={}
        for name,pair in requested.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),pair)
            actual[name]=list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
            need(actual[name]==list(pair),"Actual child resource limit")
        for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
            os.environ[k]="1"
        from range_target_release import PrivateOpenGate,prepare_public,release_targets
        private_gate=PrivateOpenGate()
        sys.addaudithook(private_gate.audit)
        output.json("ADMISSION.json",{"role":"generate_all_then_score","normal_job":job,
            "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "authorization_sha256":identity(pubraw)["sha256"],"input_binding_sha256":args.inputs_sha256,
            "requested_rlimits":{k:list(v) for k,v in requested.items()},"actual_rlimits":actual,
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
            "new_foundation_model_calls":0,"private_targets_open":False})
        from range_stage_inputs import environment,encoder,owner as owner_inputs
        environment(originals,output)
        reader=Reader(output)
        observed,embedding,cohort_sources,encoder_inputs,encoder_proof=encoder(
            inputs["encoder"],originals,reader,output)
        descriptors=prepare_public(cohort_sources,encoder_inputs,observed,originals,reader,output)
        owner_raw=owner_inputs(inputs["owner"],reader,output)
        output.json("ALL_GENERATION_INPUTS_READY.json",{"actual_rows":16,"original_embedding_pairs":64,
            "public_observed_payloads":64,"all_private_descriptors_admitted_without_body_reads":True,
            "private_target_body_reads":private_gate.actual_open_attempts,"new_foundation_forwards":0,
            "encoder_source_manifest":encoder_proof["source_manifest_sha256"]})
        from n4_retention import Store
        from n4_meter import Meter
        import fresh_owner
        import fresh_generate
        import fresh_score
        from range_generation_gate import export_payloads,close_readback,scoring_counts
        from range_stage_common import portable
        stores["generation"]=Store(outroot/"generation_returns",seconds=plan["work_seconds"],
                                   raw_cap=plan["generation_return_bytes"])
        stores["generation"].deadline=min(stores["generation"].deadline,output.deadline)
        owner=fresh_owner.load(outroot/"owner",owner_raw,identity(owner_raw)["sha256"],
                               store=stores["generation"])
        gen=Meter(stores["generation"]);gen.phase="generation";gen.case="fixed_complete_cohort"
        meters["generation"]=gen
        observed_raw=stable(outroot/"inputs/OBSERVED_MANIFEST.json",2*1024**2)
        embedding_raw=stable(outroot/"inputs/EMBEDDING_MANIFEST.json",2*1024**2)
        cohort,gate=fresh_generate.run(owner,outroot/"inputs",observed_raw,identity(observed_raw)["sha256"],
            outroot/"inputs",embedding_raw,identity(embedding_raw)["sha256"],meter=gen)
        capture_name="snapshot_%06d_fresh_all_generation_before_targets"%gen.serial
        payloads=export_payloads(cohort,gate,output)
        actual_generation=gen.record()
        output.json("GENERATION_ACTUAL_COUNTS.json",actual_generation)
        gen.finish()
        stores["generation"].close()
        stores.pop("generation")
        generation_proof=close_readback(cohort,gate,payloads,actual_generation,capture_name,
            outroot/"generation_returns",output,storage_closed=True)
        need(private_gate.actual_open_attempts==0,"No target body was opened during generation/closure")
        # The scoring store is a separate closed phase; the prior immutable log is never appended.
        stores["scoring"]=Store(outroot/"scoring_returns",seconds=plan["work_seconds"],
                                raw_cap=plan["scoring_return_bytes"])
        stores["scoring"].deadline=min(stores["scoring"].deadline,output.deadline)
        score=Meter(stores["scoring"]);score.phase="scoring";score.case="fixed_complete_cohort"
        meters["scoring"]=score
        targets=release_targets(cohort,gate,generation_proof,descriptors,observed,private_gate,output,meter=score)
        scored=fresh_score.score(cohort,targets,meter=score)
        scored_name=score.snapshot("range_complete_scoring_return",scored)
        analytic=fresh_score.analytic_matched_policy(cohort,scored,meter=score)
        analytic_name=score.snapshot("range_complete_analytic_counterfactual_return",analytic)
        actual_scoring=score.record()
        calls=scoring_counts(actual_scoring)
        need(fresh_generate.ready(cohort)==gate and calls==176,"Original complete scoring and unchanged actual generations")
        score.finish()
        stores["scoring"].close();stores.pop("scoring")
        # Whole closed scoring-log integrity and the two complete final returns.
        from n4_return_reader import read_captures,read_events
        names=[scored_name,analytic_name]
        from range_generation_gate import GraphView
        saved_final=[]
        for name,got in read_captures(outroot/"scoring_returns",names):
            original=scored if name==scored_name else analytic
            need(got["manifest"]["name"]==name and got["manifest"]["status"]=="complete",
                 "Complete actual scoring/analytic return identity")
            decoded=GraphView(got["value"]).plain(got["value"])
            need(canonical(portable(decoded))==canonical(portable(original)),
                 "Full saved scalar/Fraction result matches original return words")
            saved_final.append({"name":name,"capture_sequence":got["manifest"]["capture_sequence"],
                                "manifest_sha256":got["manifest"]["frame"]["manifest_sha256"]})
        need(len(saved_final)==2,"Both complete final returns were independently read back")
        output.json("SCORING_SAVED_READBACK.json",{"passed":True,"returns":saved_final,
                    "original_values_recomputed":False,"model_or_codec_replayed":False})
        events=list(read_events(outroot/"scoring_returns"))
        need(events[-2]["tag"]=="final_actual_counts" and events[-2]["data"]==actual_scoring
             and events[-1]["tag"]=="complete_return_index","Complete actual scoring close")
        from range_generation_gate import check_meter
        r=generation_proof["actual_routed_repairs"]
        result={"schema":"natural400.ranged-generate-score.result.v2","status":"PASSED",
            "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "input_binding_sha256":args.inputs_sha256,"normal_job":job,
            "actual_rows":16,"actual_bundles":48,"actual_hard_payloads":192,
            "actual_paid_router_repairs":r,"actual_generation_wrapper_calls":560+18*r,
            "actual_scoring_wrapper_calls":176,"total_actual_wrapper_calls":736+18*r,
            "actual_generation":actual_generation,"actual_scoring":actual_scoring,
            "generation_closed":identity(stable(outroot/"GENERATION_CLOSED.json",4*1024**2)),
            "private_descriptor_reads":16,"private_target_payload_reads":64,
            "private_original_open_attempts":private_gate.actual_open_attempts,
            "owner_identity":owner.identity,"parameter_updates":0,"new_foundation_forwards":0,
            "actual_root_initializations":16,"actual_full_head_examples":64,
            "actual_physical_ticks":0,"actual_actor_calls":0,"actual_innovation_calls":0,"actual_c0_calls":0,
            "source_inferred_codec_decodes":512,"codec_decode_count_is_source_inferred_not_a_new_instrumented_ledger":True,
            "summaries":scored["summaries"],"exact_rows":portable(scored["rows"]),
            "analytic_matched_policy":portable(analytic),
            "Hepta_compatibility_executed":False,"same_policy_direct_separate_execution":False,
            "fixed_algorithm_and_no_post_target_selection":True,"population_claim":False,
            "original_failed_producers_relabelled":False}
        output.json("RESULT.json",result)
    except BaseException as exc:
        primary={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:output.json("FAILURE.json",primary)
        except BaseException as other:failure("failure_retention",other)
    finally:
        for phase,store in list(stores.items()):
            # Independent attempts preserve every feasible prefix even if a prior step fails.
            if phase in meters:
                try:meters[phase].finish()
                except BaseException as other:failure(phase+"_meter_finish",other)
            try:store.close()
            except BaseException as other:failure(phase+"_store_close",other)
        try:output.json("ACTUAL_PREFIX.json",{
            "generation":None if "generation" not in meters else meters["generation"].record(),
            "scoring":None if "scoring" not in meters else meters["scoring"].record(),
            "generation_closed":generation_proof is not None,
            "private_original_open_attempts":None if private_gate is None else private_gate.actual_open_attempts,
            "result_returned":result is not None,"primary_error":primary,"finalization_errors":list(errors)})
        except BaseException as other:failure("actual_prefix",other)
        try:
            after={name:identity(stable(source/name,1024**2)) for name in originals}
            same=after=={name:identity(raw) for name,raw in originals.items()}
            output.json("SOURCE_AFTER.json",{"same":same,"files":after})
            need(same,"Source changed during actual role")
        except BaseException as other:failure("source_after",other)
        try:need(os.environ.get("HEPTA_RUNTIME_JOB_ID")==job,"Normal inherited job identity changed")
        except BaseException as other:failure("normal_job_after",other)
        try:output.finish("PASSED" if primary is None and not errors else "FAILED",
            None if primary is None and not errors else {"primary":primary,"finalization_errors":list(errors)})
        except BaseException as other:failure("output_finish",other)
        try:
            members=inventory(outroot,plan["prefix_bytes"])
            write(outroot/"SCIENCE_FILE_MANIFEST.json",canonical({
                "schema":"natural400.ranged-generate-score.science-prefix.v2","members":members,
                "primary_error":primary,"finalization_errors":list(errors)}))
        except BaseException as other:failure("science_manifest",other)
    passed=primary is None and not errors and result is not None
    receipt={"schema":"natural400.ranged-generate-score.child-receipt.v2","status":"PASSED" if passed else "FAILED",
        "primary_error":primary,"finalization_errors":errors,"normal_job_before":job,
        "normal_job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
        "input_binding_sha256":args.inputs_sha256,"result_returned":result is not None,
        "original_failures_preserved":True,"actual_normal_exit_required_separately":True}
    try:write(outroot/"CHILD_RECEIPT.json",canonical(receipt))
    except BaseException as other:
        failure("child_receipt",other);passed=False
    return 0 if passed else 1

if __name__=="__main__":raise SystemExit(main())
