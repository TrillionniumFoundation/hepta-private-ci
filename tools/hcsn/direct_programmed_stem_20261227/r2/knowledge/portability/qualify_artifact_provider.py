"""Two-machine qualification of persisted parameter deployment and live state."""

import argparse
import copy
from fractions import Fraction
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tarfile

import numpy as np

MODULE="tools.hcsn.direct_programmed_stem_20261227.r2.knowledge.portability.artifact_provider"
PREFIX_EVENTS=[(0,1),(1,0),(0,1)]
CONTINUATION_EVENTS=[(0,0),(1,1)]
PRICES=[0.,.125,.03125,.0625]


def require(condition,message):
    if not condition:
        raise AssertionError(message)


def write_json(path,value):
    path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def revision(value):
    return value["provider_revision"] if "provider_revision" in value else value["revision"]


def inspect_state(db,scope,a):
    c=sqlite3.connect(Path(db).absolute().as_uri()+"?mode=ro",uri=True)
    c.row_factory=sqlite3.Row
    try:
        row=c.execute("SELECT * FROM sessions WHERE scope=?",(a.journal.scope_key(scope),)).fetchone()
        if row is None:
            return None
        count=c.execute("SELECT COUNT(*) FROM events WHERE scope=?",(a.journal.scope_key(scope),)).fetchone()[0]
        return dict(revision=row["revision"],generation=row["generation"],head_digest=row["head_digest"],
                    event_rows=count,state=json.loads(row["state_json"]))
    finally:
        c.close()


def physical(state):
    result={k:state[k] for k in ("spent_utility_exact","last_cost","episode_budget","profile_mismatches")}
    result["session"]={k:state["session"][k] for k in ("posterior","internal_time","revision","log_evidence","scope")}
    return result


def qwire(a,cursor,action,observation,request_id,budget=8,extra_resource=0):
    profile=a.base.CONTRACT["action_profiles"][action]
    values=[action*a.Q,observation*a.Q]+[round(profile[k]*a.Q) for k in ("duration","power","resource")]+[budget*a.Q]
    values[4]+=extra_resource*a.Q
    return dict(schema=a.BRIDGE,request_id=request_id,generation=cursor["generation"],
                encoder_digest=cursor["model_identity"],input_digest=a.base.input_digest(values),
                input_features_q24=values,expected_revision=revision(cursor))


def mutation(cursor,op,request_id,payload):
    return dict(op=op,request_id=request_id,expected_revision=revision(cursor),
                expected_generation=cursor["generation"],payload=payload)


def run_cli(repo,db,scope,a,request=None,flags=(),expected_success=True):
    command=[sys.executable,"-m",MODULE,"--db",str(db),"--scope",scope["run"],*flags]
    r=subprocess.run(command,input=None if request is None else a.journal.canonical(request)+"\n",
        text=True,capture_output=True,cwd=repo,timeout=30,
        env=dict(os.environ,OPENBLAS_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1"))
    try:
        result=a.base.strict_json(r.stdout)
    except Exception as error:
        raise AssertionError("provider did not emit one JSON result: "+r.stderr+str(error)) from error
    require((r.returncode==0)==expected_success,"unexpected provider result: "+r.stdout+r.stderr)
    if expected_success:
        require(result.get("ok",True),"successful provider returned failure")
    return result


def runtime(a):
    return dict(python=platform.python_version(),numpy=np.__version__,
                source_sha256=file_hash(a.__file__),qualifier_sha256=file_hash(__file__),
                base_provider_sha256=file_hash(a.base.__file__),code_contract=a.source_contract())


def author(args,a,out):
    scope=dict(principal="local-provider",run="artifact-cross-machine-v1",cell="shared")
    artifact=a.author_artifact()
    artifact_path=out/"artifact.json"
    artifact_path.write_text(a.journal.canonical(artifact)+"\n")
    db=out/"author.sqlite"
    cursor=run_cli(args.repo,db,scope,a,flags=("--init","--artifact",str(artifact_path),
            "--expected-artifact-identity",artifact["artifact_identity"],"--budget-q24",str(8*a.Q)))
    prefix_wires=[];prefix_responses=[]
    for index,(action,observation) in enumerate(PREFIX_EVENTS):
        wire=qwire(a,cursor,action,observation,"prefix-"+str(index))
        cursor=run_cli(args.repo,db,scope,a,wire,("--bridge",))
        prefix_wires.append(wire);prefix_responses.append(cursor)
    prefix_state=inspect_state(db,scope,a)
    require(prefix_state["state"]["artifact"]==artifact,"author state did not retain authored artifact")
    checkpoint=out/"checkpoint.sqlite"
    source=sqlite3.connect(db.absolute().as_uri()+"?mode=ro",uri=True)
    target=sqlite3.connect(checkpoint)
    try:
        require(source.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]==1,"fixture checkpoint must contain exactly one scope")
        source.backup(target)
    finally:
        target.close();source.close()
    baseline=out/"baseline.sqlite"
    shutil.copyfile(checkpoint,baseline)
    continuation_wires=[];continuation_responses=[]
    for index,(action,observation) in enumerate(CONTINUATION_EVENTS):
        wire=qwire(a,cursor,action,observation,"continuation-"+str(index))
        cursor=run_cli(args.repo,baseline,scope,a,wire,("--bridge",))
        continuation_wires.append(wire);continuation_responses.append(cursor)
    final=run_cli(args.repo,baseline,scope,a,{"op":"read"})
    report=dict(schema="hepta.hcsn.artifact-provider-author.v1",passed=True,runtime=runtime(a),scope=scope,
        artifact_identity=artifact["artifact_identity"],parameter_identity=artifact["parameter_identity"],
        deployment_identity=prefix_state["state"]["model_identity"],
        artifact_file_sha256=file_hash(artifact_path),checkpoint_sha256=file_hash(checkpoint),
        prefix_wires=prefix_wires,prefix_responses=prefix_responses,prefix_state=physical(prefix_state["state"]),
        continuation_wires=continuation_wires,continuation_responses=continuation_responses,baseline_final=final,
        optimizer_steps=0,gpu_weight_updates=0)
    write_json(out/"AUTHOR_REPORT.json",report)
    archive=out/"authored_transfer.tar.gz"
    with tarfile.open(archive,"x:gz") as bundle:
        for name in ("artifact.json","checkpoint.sqlite","AUTHOR_REPORT.json"):
            bundle.add(out/name,arcname=name,recursive=False)
    print(json.dumps(dict(passed=True,mode="author",artifact_identity=artifact["artifact_identity"],
                          parameter_identity=artifact["parameter_identity"],checkpoint_bytes=checkpoint.stat().st_size,
                          transfer_bytes=archive.stat().st_size,transfer_sha256=file_hash(archive))))


def consume(args,a,out):
    incoming=Path(args.inputs).resolve()
    author_report=json.loads((incoming/"AUTHOR_REPORT.json").read_text())
    artifact=a.base.strict_json((incoming/"artifact.json").read_text())
    require(args.expected_artifact_identity==author_report["artifact_identity"],"explicit pin differs from author report")
    require(file_hash(incoming/"artifact.json")==author_report["artifact_file_sha256"],"artifact transfer bytes changed")
    require(file_hash(incoming/"checkpoint.sqlite")==author_report["checkpoint_sha256"],"checkpoint transfer bytes changed")
    require(a.source_contract()==author_report["runtime"]["code_contract"],"deployment code contract differs between machines")
    loaded=a.load_artifact(artifact,expected_artifact_identity=args.expected_artifact_identity)
    strict_restore={}
    for label,call in [("skill",lambda:a.base.restore_skill(artifact["skill"])),
                        ("budget",lambda:a.bp.restore_budget_policies(artifact["budget_policies"],loaded.skill.generation))]:
        try:
            call();strict_restore[label]=dict(accepted=True)
        except ValueError as error:
            strict_restore[label]=dict(accepted=False,error=str(error))
    scope=author_report["scope"]
    fresh=out/"fresh_deployment.sqlite"
    cursor=run_cli(args.repo,fresh,scope,a,flags=("--init","--artifact",str(incoming/"artifact.json"),
            "--expected-artifact-identity",args.expected_artifact_identity,"--budget-q24",str(8*a.Q)))
    require(cursor["model_identity"]==author_report["deployment_identity"],"deployment identity changed on receiving machine")
    for wire,expected in zip(author_report["prefix_wires"],author_report["prefix_responses"]):
        cursor=run_cli(args.repo,fresh,scope,a,wire,("--bridge",))
        require(cursor==expected,"fresh receiving deployment differs from author Q24 response")
    fresh_state=inspect_state(fresh,scope,a)
    require(fresh_state["state"]["artifact"]==artifact,"receiving initializer replaced published parameter tables")

    db=out/"continued.sqlite"
    shutil.copyfile(incoming/"checkpoint.sqlite",db)
    cursor=run_cli(args.repo,db,scope,a,{"op":"read"})
    for wire,expected in zip(author_report["continuation_wires"],author_report["continuation_responses"]):
        cursor=run_cli(args.repo,db,scope,a,wire,("--bridge",))
        require(cursor==expected,"receiving checkpoint continuation differs from author Q24 response")
    continued=run_cli(args.repo,db,scope,a,{"op":"read"})
    reference=author_report["baseline_final"]
    require(continued["spent_utility_exact"]==reference["spent_utility_exact"],"exact historical ledger changed across machines")
    require(continued["parameter_identity"]==reference["parameter_identity"],"parameter identity changed across machines")
    require(np.max(np.abs(np.array(continued["posterior"])-np.array(reference["posterior"])))<=2e-12,
            "cross-machine posterior continuation differs")
    before=inspect_state(db,scope,a)
    proposal_request=mutation(cursor,"propose_cost","objective-proposal",dict(coefficients=PRICES))
    proposal=run_cli(args.repo,db,scope,a,proposal_request)
    proposed=inspect_state(db,scope,a)
    require(physical(proposed["state"])==physical(before["state"]),"objective proposal changed physical state or spending")
    require(proposed["state"]["artifact"]==artifact,"proposal changed the active parameter artifact")
    checks=[]

    def rejected(name,request):
        previous=inspect_state(db,scope,a)
        result=run_cli(args.repo,db,scope,a,request,expected_success=False)
        require(inspect_state(db,scope,a)==previous,"rejected operation changed a durable row: "+name)
        checks.append(dict(name=name,result=result,unchanged=True))

    bad=mutation(proposal,"adopt","wrong-adoption-pin",dict(candidate_id=proposal["candidate_id"],expected_artifact_identity="0"*64))
    rejected("wrong_adoption_pin",bad)
    adoption_request=mutation(proposal,"adopt","objective-adoption",{k:proposal[k] for k in ("candidate_id","expected_artifact_identity")})
    adopted=run_cli(args.repo,db,scope,a,adoption_request)
    after_adoption=inspect_state(db,scope,a)
    require(adopted["generation"]==2 and after_adoption["state"]["artifact"]["bank"]["generation"]==artifact["bank"]["generation"]+1,
            "objective adoption did not advance both generation fences")
    require(physical(after_adoption["state"])==physical(before["state"]),"objective adoption changed physical state or spending")
    require(adopted["parameter_identity"]!=artifact["parameter_identity"],"objective edit did not change actual parameter content")
    require(adopted["budget_decision"]["value"]<=continued["budget_decision"]["value"]+2e-12,
            "higher declared action costs increased value at unchanged state/budget")
    stale=qwire(a,adopted,0,1,"stale-encoder")
    stale["encoder_digest"]=author_report["deployment_identity"]
    rejected("stale_encoder",a._wire_request(stale))

    original_wire=author_report["prefix_wires"][1]
    original_response=author_report["prefix_responses"][1]
    original_checks=[]
    def original_result(label,wire,expected_success=True):
        previous=inspect_state(db,scope,a);digest=file_hash(db)
        result=run_cli(args.repo,db,scope,a,wire,("--recover",),expected_success)
        require(file_hash(db)==digest and inspect_state(db,scope,a)==previous,"original-result lookup wrote database state")
        original_checks.append(dict(label=label,result=result,unchanged=True))
        return result
    recovered=original_result("after_adoption",original_wire)
    require(recovered["found"] and not recovered["executed"] and recovered["original_response"]==original_response,
            "read-only recovery did not return the actual old publication result")
    unknown=copy.deepcopy(original_wire);unknown["request_id"]="never-committed"
    absent=original_result("unknown",unknown)
    require(absent==dict(found=False,executed=False),"unknown recovery executed or invented a result")
    mismatch=copy.deepcopy(original_wire);mismatch["input_digest"]="0"*64
    original_result("mismatched_fingerprint",mismatch,False)
    missing=out/"must_not_be_created.sqlite"
    nofile=run_cli(args.repo,missing,scope,a,unknown,("--recover",))
    require(nofile==dict(found=False,executed=False) and not missing.exists(),"read-only recovery constructed a provider database")

    observation=qwire(a,adopted,1,1,"observed-profile-mismatch",extra_resource=1)
    cursor=run_cli(args.repo,db,scope,a,observation,("--bridge",))
    observed=run_cli(args.repo,db,scope,a,{"op":"read"})
    require(observed["profile_mismatches"]==1,"actual resource-profile mismatch was not recorded")
    require(a.bp.exact(observed["spent_utility_exact"])-a.bp.exact(adopted["spent_utility_exact"])==Fraction.from_float(observed["observed_cost"]),
            "realized cost was not debited exactly")
    before_rollback=inspect_state(db,scope,a)
    rejected("wrong_rollback_pin",mutation(cursor,"rollback","wrong-rollback-pin",dict(target_revision=0,expected_target_artifact_identity="0"*64)))
    rollback_request=mutation(cursor,"rollback","objective-rollback",dict(target_revision=0,
                                 expected_target_artifact_identity=args.expected_artifact_identity))
    rolled=run_cli(args.repo,db,scope,a,rollback_request)
    final_state=inspect_state(db,scope,a)
    require(rolled["generation"]==3 and final_state["state"]["artifact"]["bank"]["generation"]==artifact["bank"]["generation"]+2,
            "rollback generation fence did not advance monotonically")
    require(physical(final_state["state"])==physical(before_rollback["state"]),"rollback erased live physical state or historical spending")
    require(rolled["parameter_identity"]==artifact["parameter_identity"],"rollback did not restore exact historical coefficient content")
    require(final_state["state"]["artifact"]["skill"]["tables"]==artifact["skill"]["tables"],"rollback recompiled historical skill arrays")
    require(final_state["state"]["artifact"]["budget_policies"]["levels"]==artifact["budget_policies"]["levels"],
            "rollback recompiled historical budget arrays")
    require(final_state["state"]["session"]["generation"]=="publication-3","rollback did not advance publication metadata")
    recovered=original_result("after_rollback",original_wire)
    require(recovered["original_response"]==original_response and not recovered["executed"],"recovery changed after rollback")
    before_retry=inspect_state(db,scope,a)
    retried=run_cli(args.repo,db,scope,a,adoption_request)
    require(retried==adopted and inspect_state(db,scope,a)==before_retry,"old adoption retry republished after rollback")

    # Recompute a valid whole-artifact pin for mismatched price/model components.
    wrong_bank=a.knowledge.KnowledgeBank.restore(artifact["bank"])
    c=wrong_bank.propose_edit({"execution_cost":PRICES});wrong_bank.adopt(c,wrong_bank.generation)
    inconsistent=a._pack(wrong_bank,loaded.skill,loaded.policies)
    bad_artifact=out/"inconsistent_artifact.json"
    bad_artifact.write_text(a.journal.canonical(inconsistent)+"\n")
    invalid_db=out/"rejected_deployment.sqlite"
    refusal=run_cli(args.repo,invalid_db,scope,a,flags=("--init","--artifact",str(bad_artifact),
        "--expected-artifact-identity",inconsistent["artifact_identity"]),expected_success=False)
    require(inspect_state(invalid_db,scope,a) is None,"invalid declared-law artifact created a session")
    audit=run_cli(args.repo,db,scope,a,{"op":"audit"})
    require(audit["complete"] and audit["generation"]==3 and audit["committed_events"]==10,"lifecycle journal has unexpected events")
    report=dict(schema="hepta.hcsn.artifact-provider-consumer.v1",passed=True,runtime=runtime(a),
        published_artifact_identity=args.expected_artifact_identity,parameter_identity=artifact["parameter_identity"],
        deployment_identity=author_report["deployment_identity"],strict_local_recompilation=strict_restore,
        imported_validation_report=loaded.validation_report,fresh_deployment_matches_author=True,
        actual_sqlite_checkpoint_continued=True,exact_ledger_matches_author=True,
        declared_price_edit=PRICES,proposal=proposal,adopted=adopted,after_realized_mismatch=observed,rolled_back=rolled,
        physical_state_retained_on_adoption_and_rollback=True,historical_parameter_bytes_restored=True,
        invalid_operations=checks,original_result_checks=original_checks,
        missing_recovery_created_no_database=True,old_adoption_retry_returned_original_without_publication=True,
        inconsistent_price_model_rejected=refusal,audit=audit,
        final_state=final_state["state"],optimizer_steps=0,gpu_weight_updates=0,
        scope="local advisory provider; exact declared future-cost profiles; no production admission or caller authentication")
    write_json(out/"CONSUMER_REPORT.json",report)
    print(json.dumps(dict(passed=True,mode="consume",artifact_identity=args.expected_artifact_identity,
        strict_local_recompilation=strict_restore,publication_generation=rolled["generation"],
        event_count=rolled["event_count"],journal_events=audit["committed_events"],
        exact_parameters_restored=True,read_only_original_result_checks=len(original_checks))))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",required=True)
    parser.add_argument("--out",required=True)
    parser.add_argument("--mode",choices=("author","consume"),required=True)
    parser.add_argument("--inputs")
    parser.add_argument("--expected-artifact-identity")
    args=parser.parse_args()
    args.repo=str(Path(args.repo).resolve())
    sys.path.insert(0,args.repo)
    a=importlib.import_module(MODULE)
    output=Path(args.out).resolve();output.mkdir(parents=True,exist_ok=False)
    try:
        if args.mode=="author":
            author(args,a,output)
        else:
            require(args.inputs and args.expected_artifact_identity,"consumer requires actual transferred files and an explicit publication pin")
            consume(args,a,output)
    except Exception as error:
        write_json(output/"FAILED.json",dict(error=type(error).__name__,message=str(error),runtime=runtime(a)))
        raise
