#!/usr/bin/env python3
"""Saved JSON/bytes only: never imports or executes the target or its fixture."""
import collections
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time

START = time.monotonic()
CPU_START = time.process_time()
ROOT = Path(__file__).resolve().parent
CASE = Path("/dev/shm/bd719729_wsp/ndu_planner_finite24_source_v1_3cfe0b98/source_package")
EXT = Path("/dev/shm/bd719729_wsp/ndu_finite24_external_v1")
RUN = "wsp-bd719729-ndu-planner-finite24-v1"
FREEZE_SHA = "3cfe0b98ff87c4d82ea94cef50b45dd1348a98d6cad4ea52f5753356bb489d38"
INPUT_SHA = "fb562c24facd469e4c76372538556862ff86d317dad350968ef7a316a6016552"
EXPECTED_SHA = "b4a4a04d0587f51d879c13f9c34d2c77bd16367a870f33e331279f1a917a6e35"
RESULT_SHA = "e6a20d75d6da6c96eb7745d2d873d1ad53283a829ae2c771d5d69e36833c67d7"
OBS_SHA = "35e2f414cc8533e3ae4ac526771bce20740bd0b795ccad5eb224166d17f0140f"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def expired(*_):
    os._exit(124)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def pairs(items):
    out = {}
    for key,value in items:
        require(key not in out,"DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def reject_constant(text):
    raise ValueError("NONFINITE_JSON_CONSTANT")

def parse(data):
    return json.loads(data.decode("utf-8"),object_pairs_hook=pairs,
                      parse_constant=reject_constant)

def snapshot(path,cap=1048576):
    fd = os.open(str(path),os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        require(stat.S_ISREG(first.st_mode) and 0 <= first.st_size <= cap,
                "BOUNDED_REGULAR_INPUT")
        chunks=[]; total=0
        while True:
            b=os.read(fd,65536)
            if not b: break
            total+=len(b)
            require(total<=cap,"INPUT_GREW")
            chunks.append(b)
        last=os.fstat(fd)
        sig=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        require(sig(first)==sig(last) and total==first.st_size,"INPUT_CHANGED_DURING_READ")
        return b"".join(chunks),list(sig(last))
    finally:
        os.close(fd)

def relative(text):
    p=Path(text)
    require(type(text) is str and text and not p.is_absolute() and
            all(x not in ("",".","..") for x in p.parts),"RELATIVE_MEMBER")
    require(p.as_posix()==text,"CANONICAL_RELATIVE_MEMBER")
    return p

def descriptor(data,path):
    return {"path":path,"bytes":len(data),"sha256":digest(data)}

def write_json(path,value):
    data=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,
                     allow_nan=False)+"\n").encode("utf-8")
    require(len(data)<=1048576,"AUDIT_OUTPUT_BOUND")
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
    try:
        view=memoryview(data)
        while view:
            n=os.write(fd,view); require(n>0,"WRITE_PROGRESS"); view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    dfd=os.open(str(path.parent),os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    try: os.fsync(dfd)
    finally: os.close(dfd)
    return descriptor(data,path.name)

def lookup(value,path):
    for component in path:
        if type(component) is int:
            require(type(value) is list and 0<=component<len(value),"ARRAY_PATH")
        else:
            require(type(component) is str and type(value) is dict and component in value,
                    "OBJECT_PATH")
        value=value[component]
    return value

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if hasattr(os,"sched_setaffinity"):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,expired)
    signal.signal(signal.SIGXCPU,expired)
    signal.alarm(8)
    sf,sfs=snapshot(ROOT/"AUDIT_SOURCE_FREEZE.json")
    locked=parse(sf)
    require(locked["schema"]=="hepta.ndu-finite24.saved-audit-source-freeze.v1",
            "AUDIT_FREEZE_SCHEMA")
    myself,_=snapshot(Path(__file__).resolve())
    require(locked["source"]==descriptor(myself,"audit_saved_only.py"),"AUDIT_SOURCE_BINDING")
    originals={}; original_stats={}; paths={}
    for prefix,base in (("original_case",CASE),("original_external",EXT)):
        require(base.is_dir() and base.resolve()==base,"ORIGINAL_ROOT")
        actual=[]
        for path in sorted(base.rglob("*")):
            require(not path.is_symlink(),"NO_SYMLINK")
            if path.is_dir(): continue
            require(path.is_file(),"REGULAR_ORIGINAL_TREE")
            key=prefix+"/"+path.relative_to(base).as_posix()
            data,sig=snapshot(path)
            originals[key]=data; original_stats[key]=sig; paths[key]=path
            actual.append(key)
        require(len(actual)<=100,"ORIGINAL_FILE_CAP")
    require(sum(map(len,originals.values()))<=2097152,"ORIGINAL_TOTAL_CAP")
    observed=[descriptor(originals[k],k) for k in sorted(originals)]
    require(observed==locked["original_files"],"ALL_FROZEN_ORIGINALS")
    def raw(name,external=False):
        return originals[("original_external/" if external else "original_case/")+name]
    def get(name,external=False): return parse(raw(name,external))
    def check_desc(value,base=CASE):
        p=Path(value["path"])
        full=p if p.is_absolute() else base/relative(value["path"])
        if full.is_relative_to(CASE):
            key="original_case/"+full.relative_to(CASE).as_posix()
        elif full.is_relative_to(EXT):
            key="original_external/"+full.relative_to(EXT).as_posix()
        else:
            raise ValueError("DESCRIPTOR_OUTSIDE_TWO_ORIGINAL_ROOTS")
        b=originals[key]
        require(len(b)==value["bytes"] and digest(b)==value["sha256"],"DESCRIPTOR_BYTES")
        return key
    require(digest(raw("SOURCE_FREEZE.json"))==FREEZE_SHA,"SOURCE_FREEZE")
    source=get("SOURCE_FREEZE.json")
    require(source["file_count"]==25 and len(source["files"])==25,"SOURCE_FILE_COUNT")
    for d in source["files"]: check_desc(d)
    require(sum(d["bytes"] for d in source["files"])==source["total_bytes"]==335810,
            "SOURCE_BYTES")
    manifest=get("MANIFEST.json")
    require(manifest["listed_file_count"]==27 and len(manifest["files"])==27,
            "SOURCE_MANIFEST_COUNT")
    for d in manifest["files"]: check_desc(d)
    require(sum(d["bytes"] for d in manifest["files"])==manifest["listed_bytes"],
            "SOURCE_MANIFEST_BYTES")
    admission=get("ROOT_ADMISSION.json")
    require(admission["component_execution_admitted"] is True and
            admission["production_adoption_admitted"] is False and
            admission["no_replay"] is True and admission["execution_id"]==RUN and
            admission["source_freeze_sha256"]==FREEZE_SHA,"ACTUAL_ADMISSION")
    for key in ("environment","external_limit_binding","independent_review"):
        check_desc(admission[key])
    review=get("INDEPENDENT_SOURCE_REVIEW.json")
    require(review["review_pass"] is True and review["finite_component_source_eligible"] is True
            and review["source_freeze_sha256"]==FREEZE_SHA and
            review["scientific_execution_admitted"] is False,"HISTORICAL_SOURCE_REVIEW")
    limit=get("EXTERNAL_LIMIT_BINDING.json")
    require(limit["independent_wall_limit_seconds"]==10 and limit["automatic_retry"] is False
            and limit["raw_actual_once_collection_required"] is True and
            limit["stdout_stderr_collection_required"] is True,"OUTER_BINDING")
    check_desc(limit["plan_or_outer_contract_evidence"])
    outer=get("OUTER_CONTRACT.json",True)
    require(outer["timeout"]["seconds"]==10 and outer["timeout"]["signal"]=="KILL"
            and outer["automatic_retry"] is False,"OUTER_CONTRACT")
    require(digest(raw("EXTERNAL_OBSERVATION.json",True))==OBS_SHA,"EXTERNAL_IDENTITY")
    observation=get("EXTERNAL_OBSERVATION.json",True)
    require(observation["original_tool_objects_retained"] is True and
            observation["transcribed"] is False and observation["actual_science_replayed"] is False,
            "EXTERNAL_ORIGIN")
    for key,chunk in (("metadata_original_tool_result","2a2d79"),
                      ("science_original_tool_result","3bfcac")):
        r=observation[key]
        require(r["exit_code"]==0 and r["chunk_id"]==chunk and
                0<=r["wall_time_seconds"]<10,"AUTHORITATIVE_OUTER_ZERO")
        require("session_id" not in r,"NO_RUNNING_SESSION_IN_TERMINAL_RETURN")
    for n in ("metadata.stderr.original.log","science.stderr.original.log"):
        require(raw(n,True)==b"","ORIGINAL_EMPTY_STDERR_EXPECTED")
    metadata_stdout=get("metadata.stdout.original.log",True)
    require(metadata_stdout["target_execution"] is False,"METADATA_STDOUT_SCOPE")
    check_desc(metadata_stdout["environment"])
    check_desc(metadata_stdout["metadata_result"])
    science_stdout=get("science.stdout.original.log",True)
    require(science_stdout["worker_exit_intended"]==0 and
            science_stdout["execution_id"]==RUN and
            science_stdout["authoritative_external_exit_still_required"] is True,
            "SCIENCE_STDOUT_SCOPE")
    check_desc(science_stdout["result"],CASE/"actual_once")
    check_desc(science_stdout["terminal"],CASE/"actual_once")
    saved_inventory=science_stdout["inventory"]
    actual_inventory=[{"path":p.name,"bytes":len(raw("actual_once/"+p.name))}
                      for p in sorted((CASE/"actual_once").iterdir())]
    require(saved_inventory["files"]==actual_inventory and
            saved_inventory["total_bytes"]==sum(d["bytes"] for d in actual_inventory),
            "SCIENCE_STDOUT_COMPLETE_INVENTORY")
    md=get("metadata_once/METADATA_RESULT.json")
    require(md["status"]=="METADATA_COMPLETED_PENDING_EXTERNAL_EXIT" and
            md["cases_executed"]==0 and md["planner_API_calls"]==0 and
            md["target_source_imports"]==0 and md["verified_source_files"]==25 and
            md["verified_runtime_key_files"]==20,"METADATA_SAVED_RESULT")
    check_desc(md["source_freeze"]); check_desc(md["environment"])
    env=get("ENVIRONMENT.json")
    require(len(env["runtime_key_files"])==20,"RUNTIME_KEY_COUNT")
    current_runtime=[]
    for d in env["runtime_key_files"]:
        p=Path(d["path"])
        require(p.is_absolute() and p.resolve()==p,"RUNTIME_PATH")
        b,_=snapshot(p,16777216)
        require(len(b)==d["bytes"] and digest(b)==d["sha256"],"CURRENT_RUNTIME_KEY")
        current_runtime.append(d)
    require(digest(raw("FIXED_INPUTS.json"))==INPUT_SHA and
            digest(raw("EXPECTED_OUTCOMES.json"))==EXPECTED_SHA,"FROZEN_ORACLES")
    inputs=get("FIXED_INPUTS.json"); expected=get("EXPECTED_OUTCOMES.json")
    require(len(inputs["cases"])==24 and len(expected["cases"])==24,"CASES24")
    lines=raw("actual_once/RECORDS.jsonl").splitlines(keepends=True)
    require(len(lines)==100 and all(x.endswith(b"\n") and len(x)<=32768 for x in lines),
            "COMPLETE_RECORD_FRAMES")
    rows=[parse(x) for x in lines]
    require([r["sequence"] for r in rows]==list(range(1,101)),"SEQUENCE_1_TO_100")
    cursor=0; counts=collections.Counter(); functions=collections.Counter()
    checked_assertions=[]; checked_relations=[]; checked_authorities=[]; calls=[]
    outputs={}
    def consume(kind,**fields):
        nonlocal cursor
        require(cursor<len(rows),"PREMATURE_EOF")
        r=rows[cursor];cursor+=1
        require(r["kind"]==kind,"RECORD_KIND_ORDER")
        for key,value in fields.items():
            require(key in r and canonical(r[key])==canonical(value),"RECORD_FIELD_"+key)
        counts[kind]+=1
        return r
    consume("SUITE_STARTED",scope="FINITE_CONDITIONAL_COMPONENT_ONLY",
            planned={"authority_checks":61,"calls":25,"cases":24,"explicit_assertions":97,
                     "records":100,"relations":1,"returns":19,"value_errors":6})
    for source_case,wanted_case in zip(inputs["cases"],expected["cases"]):
        case_id=source_case["id"]
        require(wanted_case["id"]==case_id and
                len(source_case["calls"])==len(wanted_case["calls"]),"CASE_ORACLE_PAIRING")
        consume("CASE_STARTED",case_id=case_id)
        for call,wanted in zip(source_case["calls"],wanted_case["calls"]):
            call_id=call["call_id"]; fn=call["function"]
            require(wanted["call_id"]==call_id and call_id not in outputs,"CALL_ORACLE_ID")
            ih=digest(canonical(call["input"]))
            consume("CALL_STARTED",case_id=case_id,call_id=call_id,function=fn,input_sha256=ih)
            functions[fn]+=1
            if wanted["outcome"]=="VALUE_ERROR":
                consume("CALL_VALUE_ERROR",case_id=case_id,call_id=call_id,
                        exception_type="ValueError",message=wanted["message"])
                calls.append({"case_id":case_id,"call_id":call_id,"function":fn,
                              "input_sha256":ih,"outcome":"EXPECTED_VALUE_ERROR",
                              "saved_error_equals_predeclared":True})
                continue
            require(wanted["outcome"]=="RETURN","EXPECTED_OUTCOME_TAG")
            record=consume("CALL_RETURNED",case_id=case_id,call_id=call_id)
            value=record["result"]; outputs[call_id]=value
            for assertion in wanted["assertions"]:
                got=lookup(value,assertion["path"])
                require(canonical(got)==canonical(assertion["equals"]),"SAVED_FIELD_ORACLE")
                checked_assertions.append({"call_id":call_id,"path":assertion["path"],
                                           "exact_json_type_and_value_equal":True})
            authorities=["production_adoption_admitted"]
            if fn=="evaluate_bounds":
                authorities+=["scientific_execution_admitted","real_payoff_error_issued",
                              "AlwaysRestore_changed"]
            for key in authorities:
                require(type(value) is dict and value.get(key) is False,"FALSE_AUTHORITY")
                checked_authorities.append({"call_id":call_id,"field":key,"value":False})
            calls.append({"case_id":case_id,"call_id":call_id,"function":fn,
                          "input_sha256":ih,"outcome":"RETURN_WITH_MATCHED_SAVED_FIELDS",
                          "saved_result_sha256":digest(canonical(value))})
        for relation in wanted_case["relations"]:
            require(relation["kind"]=="EQUAL","RELATION_KIND")
            a,b=relation["left"],relation["right"]
            require(canonical(lookup(outputs[a["call_id"]],a["path"]))==
                    canonical(lookup(outputs[b["call_id"]],b["path"])),"SAVED_RELATION")
            checked_relations.append({"case_id":case_id,"relation":relation,"equal":True})
        consume("CASE_PASSED",case_id=case_id,
                call_ids=[c["call_id"] for c in source_case["calls"]])
    consume("SUITE_COMPLETED",api_calls=25,cases_passed=24,expected_value_errors=6,returns=19)
    require(cursor==100 and len(checked_assertions)==97 and len(checked_relations)==1 and
            len(checked_authorities)==61,"INDEPENDENT_SAVED_TOTALS")
    require(dict(functions)=={"apriori_regret_bound":2,"bellman_policy_loss":4,
                              "evaluate_bounds":17,"ratio":2},"FUNCTION_TOTALS")
    require(digest(raw("actual_once/RESULT.json"))==RESULT_SHA,"ACTUAL_RESULT_IDENTITY")
    result=get("actual_once/RESULT.json")
    require(result["status"]=="COMPONENT_CHECKS_COMPLETED" and
            result["execution_id"]==RUN and result["source_freeze_sha256"]==FREEZE_SHA
            and result["fixed_inputs_sha256"]==INPUT_SHA and
            result["expected_outcomes_sha256"]==EXPECTED_SHA,"RESULT_SCHEMA_SCOPE")
    c=result["checks"]["counts"]
    wanted_counts={"api_call_boundaries_started":25,"api_returns":19,
       "api_unexpected_exceptions":0,"api_value_errors":6,
       "authority_checks_completed":61,"authority_checks_started":61,
       "case_boundaries_started":24,"cases_passed_durable":24,
       "explicit_assertions_completed":97,"explicit_assertions_started":97,
       "records_durable":100,"rejection_records_durable":6,
       "relations_completed":1,"relations_started":1,"return_records_durable":19}
    for k,v in wanted_counts.items():require(c[k]==v,"PRODUCER_COUNT_"+k)
    require(c["function_boundaries_started"]==dict(functions),"PRODUCER_FUNCTION_COUNTS")
    require(result["source_load_counts"]=={"compile_completed":2,"compile_started":2,
             "exec_completed":2,"exec_started":2},"SAVED_DEFINITION_LOAD_COUNTS")
    require(result["source_and_listed_runtime_key_bytes_unchanged"] is True and
            result["actual_model_forward_gradient_rng_H_SDK_VM_HIA_native_calls"]==0 and
            result["actual_financial_payoff_error_or_utility_improvement_established"] is False and
            result["production_adoption_admitted"] is False,"SAVED_SCOPE_BOUNDARY")
    check_desc(result["records"],CASE/"actual_once")
    am=get("actual_once/ARTIFACT_MANIFEST.json")
    require({d["path"] for d in am["members"]}==
            {"INTENT.json","RECORDS.jsonl","RESULT.json"},"OUTPUT_MEMBER_NAMES")
    for d in am["members"]:check_desc(d,CASE/"actual_once")
    terminal=get("actual_once/TERMINAL.json")
    require(terminal["status"]=="WORKER_COMPLETION_RECORDED_PENDING_EXTERNAL_EXIT" and
            terminal["records_durable"]==100 and terminal["fixed_cases_passed"]==24,
            "WORKER_TERMINAL")
    check_desc(terminal["result"],CASE/"actual_once")
    check_desc(terminal["artifact_manifest"],CASE/"actual_once")
    intent=get("actual_once/INTENT.json");check_desc(intent["root_admission"])
    actual_names=sorted(p.name for p in (CASE/"actual_once").iterdir())
    require(actual_names==["ARTIFACT_MANIFEST.json","INTENT.json","RECORDS.jsonl",
                           "RESULT.json","TERMINAL.json"],"COMPLETE_ACTUAL_DIRECTORY")
    for key,path in paths.items():
        data,sig=snapshot(path)
        require(data==originals[key] and sig==original_stats[key],"FINAL_ORIGINAL_BYTES_STAT")
    frozen_again,sig=snapshot(ROOT/"AUDIT_SOURCE_FREEZE.json")
    require(frozen_again==sf and sig==sfs,"AUDIT_FREEZE_UNCHANGED")
    require(time.monotonic()-START<8,"AUDIT_SUCCESS_DEADLINE")
    answer={
      "schema":"hepta.ndu-planner-finite24.saved-independent-audit.v1",
      "review_pass":True,"scope":"READ_SAVED_RECORDS_AND_PREDECLARED_JSON_ORACLES_ONLY",
      "original_execution_id":RUN,
      "bindings":{"original_result":descriptor(raw("actual_once/RESULT.json"),"original_case/actual_once/RESULT.json"),
                  "source_freeze":descriptor(raw("SOURCE_FREEZE.json"),"original_case/SOURCE_FREEZE.json"),
                  "external_observation":descriptor(raw("EXTERNAL_OBSERVATION.json",True),"original_external/EXTERNAL_OBSERVATION.json"),
                  "audit_source_freeze":descriptor(sf,"AUDIT_SOURCE_FREEZE.json")},
      "counts":{"source_freeze_files":25,"source_manifest_files":27,
                "original_files":len(originals),"original_bytes":sum(map(len,originals.values())),
                "complete_saved_rows":100,"cases":24,"api_call_records":25,
                "saved_returns":19,"saved_expected_ValueError":6,
                "oracle_field_comparisons":97,"saved_cross_call_relations":1,
                "false_authority_checks":61,"function_call_records":dict(functions),
                "current_runtime_key_files_hashed":20},
      "record_kind_counts":dict(counts),"call_checks":calls,
      "field_checks":checked_assertions,"relation_checks":checked_relations,
      "authority_checks":checked_authorities,
      "current_runtime_readback":{"all_hashes_match_saved_metadata":True,
          "scope":"CURRENT_LISTED_KEY_BYTES_ONLY; does not independently observe historical pre/post"},
      "saved_internal_claims":{"definition_compile_exec":2,
          "source_runtime_pre_post_unchanged":True,
          "model_forward_gradient_RNG_H_SDK_VM_HIA_native_calls":0,
          "internal_bit_peak":None,
          "claims_are_not_new_auditor_measurements":True},
      "external":{"metadata_exit_code":0,"science_exit_code":0,
          "science_chunk":"3bfcac","science_tool_wall_seconds":observation["science_original_tool_result"]["wall_time_seconds"],
          "root_outer_contract_uses_GNU_timeout_KILL_10s":True,
          "raw_tool_objects_preserved":True,
          "outer_contract_predispatch_false_field_preserved":True},
      "all_original_files_second_read_exact_and_stat_unchanged":True,
      "auditor_target_import_compile_exec_or_math_API_calls":0,
      "auditor_Fraction_or_model_or_RNG_or_H_or_SDK_VM_native_calls":0,
      "oracle_evaluation_scope":"Saved returned fields compared to frozen hand expectations; no target result recomputed.",
      "not_established":["All-input theorem refinement","Actual financial payoff/statistical premises",
                         "New model performance or global NDU optimality","Complete OS/libc closure"],
      "production_adoption_admitted":False,
      "auditor_wall_seconds_prefix":time.monotonic()-START,
      "auditor_cpu_seconds_prefix":time.process_time()-CPU_START}
    d=write_json(ROOT/"AUDIT_RESULT.json",answer)
    require(time.monotonic()-START<8,"AUDIT_POST_FSYNC_DEADLINE")
    print(json.dumps({"status":"SAVED_ONLY_AUDIT_PASS","result":d,
                      "target_recomputations":0},sort_keys=True),flush=True)

if __name__=="__main__":
    main()

