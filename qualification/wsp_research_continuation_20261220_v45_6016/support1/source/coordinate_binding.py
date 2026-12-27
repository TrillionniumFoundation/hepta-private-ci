"""Bind the completed stored segment baseline and retained arithmetic qualification.
No model/row replay, new labels, solver, scalar interval or candidate computation.
"""
import copy,gzip,json,struct,zipfile
from io import BytesIO
import exact_f32_round as words
import load_shared_problem as common
BASE_MODEL_SHA="563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86"
BASE_KEY="wsp601614-q147-anchor-segment-rn32-original46686-20261220-v1"
QUAL_KEY="wsp601614-rational-rn32-qualification-20261220-v1"
INTERVAL_QUAL_KEY="wsp601614-onecoord-rank-ball-qualification-20261220-v1"
need=common.need

def verified_zip(raw,declaration,label,maximum_members,maximum_expanded):
    need(common.pin(raw)=={k:declaration[k] for k in ("bytes","sha256")},label+" whole archive")
    expected={x["name"]:x for x in declaration["members"]}
    need(len(expected)==len(declaration["members"])<=maximum_members,label+" unique member declarations")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==len(expected) and set(z.namelist())==set(expected)
             and all(not i.is_dir() and "/" not in i.filename and "\\" not in i.filename
                     and not i.flag_bits&1 for i in infos)
             and sum(i.file_size for i in infos)<=maximum_expanded,label+" closed bounded flat archive")
        result={}
        for info in infos:
            b=z.read(info.filename)
            need(common.pin(b)=={k:expected[info.filename][k] for k in ("bytes","sha256")},
                 label+" complete member "+info.filename)
            result[info.filename]=b
    return result

def json_gzip(raw):
    b=gzip.decompress(raw)
    need(len(b)<=8<<20,"bounded known model/receipt expansion")
    return json.loads(b)

def head_words(model):
    n=model["network"]
    need(len(n["w2"])==len(n["b2"])==4 and all(len(x)==48 for x in n["w2"]),"complete4x49 head")
    raw=b"".join(struct.pack("<d",value) for row,bias in zip(n["w2"],n["b2"]) for value in row+[bias])
    for word, in struct.iter_unpack("<Q",raw):words.f64_magnitude(word)
    return raw

def non_q_fields(model):
    value=copy.deepcopy(model)
    for j in range(3):
        value["network"]["w2"][j]=[0]*48
        value["network"]["b2"][j]=0
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def bind_qualification(raw,protocol,count):
    declaration=protocol["arithmetic_qualification"]
    need(declaration["status"]=="ACTUAL_25_PASSED_BOUND","not a source-only qualification placeholder")
    q=verified_zip(raw,declaration,"arithmetic qualification",16,2<<20)
    need(set(q)=={"FUNCTIONAL_PROTOCOL_FROZEN.json","FIXED_25_VECTORS.json","RESULT.json",
                 "TERMINAL.json","CASE_EVENTS.jsonl","stdout.log","stderr.log",
                 "ORIGINAL_EXEC_TOOL_OBSERVATION.json","ROOT_ADMISSION.json"},"all actual qualification originals")
    p,result,terminal=[json.loads(q[n]) for n in ("FUNCTIONAL_PROTOCOL_FROZEN.json","RESULT.json","TERMINAL.json")]
    need(common.pin(q["FUNCTIONAL_PROTOCOL_FROZEN.json"])["sha256"]==declaration["protocol_sha256"]
         and p["key"]==result["key"]==terminal["key"]==QUAL_KEY
         and p["maximum_cases"]==25 and p["automatic_retry"] is False
         and p["no_scientific_input_reads"] is True,"same single new25 contract")
    need(result["passed"] is True and result["exit_code"]==0
         and result["status"]=="RATIONAL_RN32_25_FIXED_CASES_PASSED"
         and result["protocol_sha256"]==declaration["protocol_sha256"]
         and result["input_pins_unchanged"] is True and result["denials"]==[]
         and result["scientific_executions"]==0 and result["counts"]==p["expected_counts"],
         "complete actual qualification, not a retained prefix")
    need(terminal["passed"] is True and terminal["exit_code"]==0 and terminal["case_completed"]==25
         and {k:terminal["RESULT"][k] for k in ("bytes","sha256")}==common.pin(q["RESULT.json"])
         and terminal["stdout.log"]==common.pin(q["stdout.log"])
         and terminal["stderr.log"]==common.pin(q["stderr.log"])
         and result["event_file"]==common.pin(q["CASE_EVENTS.jsonl"]),"original terminal/two streams/events")
    vectors=json.loads(q["FIXED_25_VECTORS.json"])["cases"]
    files={x["role"]:x for x in p["files"]}
    need(set(files)=={"runner","rational_f32","exact_f32_round","vectors"}
         and result["source_files"]==p["files"]
         and {k:files["vectors"][k] for k in ("bytes","sha256")}==common.pin(q["FIXED_25_VECTORS.json"]),
         "same full functional source/vector inputs")
    science={x["name"]:x for x in protocol["source_files"]}
    for role in ("rational_f32","exact_f32_round"):
        need({k:files[role][k] for k in ("bytes","sha256")}==
             {k:science[role+".py"][k] for k in ("bytes","sha256")},"qualified current arithmetic "+role)
    events=[json.loads(line) for line in q["CASE_EVENTS.jsonl"].splitlines()]
    need(len(vectors)==len(result["cases"])==25 and len(events)==50,"all durable case pairs")
    for i,case in enumerate(vectors):
        a,b=events[2*i:2*i+2]
        need(a=={"event":"CASE_STARTED","index":i,"name":case["name"]}
             and b["event"]=="CASE_COMPLETED" and b["index"]==i and b["name"]==case["name"]
             and b["passed"] is True and {k:b[k] for k in result["cases"][i]}==result["cases"][i],
             "same complete case identity/order "+str(i))
    observation=json.loads(q["ORIGINAL_EXEC_TOOL_OBSERVATION.json"])
    need(observation["key"]==QUAL_KEY and observation["automatic_retry"] is False
         and observation["terminal"]["exit_code"]==0
         and observation["request"]["cmd"]==declaration["exact_qualified_cmd"],
         "original external successful qualification")
    need(json.loads(observation["terminal"]["output"])==terminal,"same original external terminal stdout")
    common.add(count,"saved_arithmetic_qualification_bindings")
    return {"key":QUAL_KEY,"result":common.pin(q["RESULT.json"]),
            "protocol_sha256":declaration["protocol_sha256"],
            "new_qualification_function_calls":0,"saved_cases_retained_not_repeated":25}

def bind_interval_qualification(raw, protocol, count):
    declaration = protocol["interval_qualification"]
    need(declaration["status"] == "ACTUAL_18_PASSED_BOUND", "actual interval qualification required")
    q = verified_zip(raw,declaration,"new interval qualification",16,2<<20)
    names = {"FUNCTIONAL_PROTOCOL_FROZEN.json","FIXED_18_NEW_VECTORS.json","RESULT.json","TERMINAL.json",
             "CASE_EVENTS.jsonl","stdout.log","stderr.log","ORIGINAL_EXEC_TOOL_OBSERVATION.json","ROOT_ADMISSION.json"}
    need(set(q)==names,"all18 actual qualification records")
    p,result,terminal = [json.loads(q[n]) for n in ("FUNCTIONAL_PROTOCOL_FROZEN.json","RESULT.json","TERMINAL.json")]
    need(common.pin(q["FUNCTIONAL_PROTOCOL_FROZEN.json"])["sha256"]==declaration["protocol_sha256"]
         and p["key"]==result["key"]==terminal["key"]==INTERVAL_QUAL_KEY
         and p["maximum_cases"]==18 and p["automatic_retry"] is False
         and p["no_scientific_input_reads"] is True,"same18 finite functional contract")
    need(result["passed"] is True and result["exit_code"]==0
         and result["status"]=="ONE_COORDINATE_RANK_BALL_18_FIXED_CASES_PASSED"
         and result["protocol_sha256"]==declaration["protocol_sha256"]
         and result["input_pins_unchanged"] is True and result["denials"]==[]
         and result["scientific_executions"]==0 and result["counts"]==p["expected_counts"],
         "complete actual18 success, not a prefix")
    need(terminal["passed"] is True and terminal["exit_code"]==0 and terminal["case_completed"]==18
         and {k:terminal["RESULT"][k] for k in ("bytes","sha256")}==common.pin(q["RESULT.json"])
         and terminal["stdout.log"]==common.pin(q["stdout.log"])
         and terminal["stderr.log"]==common.pin(q["stderr.log"])
         and result["event_file"]==common.pin(q["CASE_EVENTS.jsonl"]),"actual18 terminal/streams/events")
    cases=json.loads(q["FIXED_18_NEW_VECTORS.json"])["cases"]
    files={x["role"]:x for x in p["files"]}
    need(set(files)=={"runner","rational_f32","f32_coordinate_interval","vectors"}
         and result["source_files"]==p["files"]
         and {k:files["vectors"][k] for k in ("bytes","sha256")}==common.pin(q["FIXED_18_NEW_VECTORS.json"]),
         "same18 full functional source/vector inputs")
    science={x["name"]:x for x in protocol["source_files"]}
    for role in ("rational_f32","f32_coordinate_interval"):
        need({k:files[role][k] for k in ("bytes","sha256")}==
             {k:science[role+".py"][k] for k in ("bytes","sha256")},"qualified current primitive "+role)
    events=[json.loads(line) for line in q["CASE_EVENTS.jsonl"].splitlines()]
    need(len(cases)==len(result["cases"])==18 and len(events)==36,"all18 actual durable case pairs")
    for i,case in enumerate(cases):
        a,b=events[2*i:2*i+2]
        need(a=={"event":"CASE_STARTED","index":i,"name":case["name"]}
             and b["event"]=="CASE_COMPLETED" and b["index"]==i and b["name"]==case["name"]
             and b["passed"] is True and {k:b[k] for k in result["cases"][i]}==result["cases"][i],
             "same complete actual18 case "+str(i))
    observation=json.loads(q["ORIGINAL_EXEC_TOOL_OBSERVATION.json"])
    need(observation["key"]==INTERVAL_QUAL_KEY and observation["automatic_retry"] is False
         and observation["terminal"]["exit_code"]==0
         and observation["request"]["cmd"]==declaration["exact_qualified_cmd"]
         and observation["execution_performer"]=="root","actual successful root qualification")
    need(json.loads(observation["terminal"]["output"])==terminal,"same original terminal stdout")
    common.add(count,"saved_interval_qualification_bindings")
    return {"key":INTERVAL_QUAL_KEY,"result":common.pin(q["RESULT.json"]),
            "protocol_sha256":declaration["protocol_sha256"],
            "saved_cases_retained_not_repeated":18,"new_qualification_calls":0}

def bind(raw, qualification, shared_data, protocol, count, budget):
    need(count.get("one_coordinate_baseline_bindings_started",0)==0,"one immutable baseline binding")
    common.add(count,"one_coordinate_baseline_bindings_started")
    budget("bind_completed_baseline_and_interval_qualification",0)
    qual=bind_interval_qualification(qualification,protocol,count)
    e=verified_zip(raw,protocol["baseline_evidence"],"completed rejected segment baseline",24,2<<20)
    expected={"BASE_MODEL.json.gz","BASE_Q147.f32le","BASE_Q147_EXACT_LIFT.f64le","BASE_RESULT.json",
        "BASE_ORIGINAL46686_RESULT.json","BASE_PARAMETER_DOMAIN.json","BASE_CANDIDATE_BINDING.json",
        "BASE_PROTOCOL_FROZEN.json","BASE_PROCESS_RECEIPT.json","BASE_ENTRY_RESULT.json",
        "BASE_ORIGINAL_EXEC_TOOL_OBSERVATION.json","BASE_ROOT_EXECUTION_ADMISSION.json",
        "BASE_ROOT_COMPLETE_BYTE_PREFLIGHT.json","BASE_RATIONAL_RN32_COORDINATE_DETAILS.json.gz",
        "RATIONAL_RN32_QUALIFICATION.zip"}
    need(set(e)==expected,"closed baseline evidence; no alternative point")
    need(common.pin(e["BASE_MODEL.json.gz"])=={"bytes":162016,"sha256":BASE_MODEL_SHA},
         "unique rejected single-segment stored candidate")
    model=json_gzip(e["BASE_MODEL.json.gz"]);r3=json_gzip(shared_data["SHARED_R3_MODEL.json.gz"])
    need(non_q_fields(model)==non_q_fields(r3),"all original non-Q canonical fields retained")
    head=head_words(model)
    common.add(count,"bound_baseline_finite_F64_head_words",196)
    raw32=e["BASE_Q147.f32le"]
    need(len(raw32)==588,"complete actual stored147 F32 words")
    storage=[row[0] for row in struct.iter_unpack("<I",raw32)]
    lifted=b"".join(struct.pack("<Q",words.lift_f32_word_to_f64(w)) for w in storage)
    common.add(count,"bound_baseline_original_F32_lift_checks",147)
    need(head[:1176]==lifted==e["BASE_Q147_EXACT_LIFT.f64le"],"all actual baseline Q words and exact lifts")
    parameters=shared_data["SHARED_PARAMETERS.f64le"]
    need(len(parameters)==5488 and head[1176:]==parameters[441*8:490*8],
         "unchanged full49 common B words, without F32 assumption")
    p,r,g,d,b,process,entry=[json.loads(e[n]) for n in
        ("BASE_PROTOCOL_FROZEN.json","BASE_RESULT.json","BASE_ORIGINAL46686_RESULT.json",
         "BASE_PARAMETER_DOMAIN.json","BASE_CANDIDATE_BINDING.json","BASE_PROCESS_RECEIPT.json","BASE_ENTRY_RESULT.json")]
    need(p["scientific_key"]==r["scientific_key"]==BASE_KEY
         and r["scientific_completed"] is True and r["exit_code"]==0
         and r["status"]=="ANCHOR_SEGMENT_RATIONAL_RN32_ORIGINAL_CONTRACT_REJECTED",
         "completed actual rejected segment, never retroactively qualified")
    for field in ("data_inputs","admitted_common_protocol","admitted_common_result","shared_decoder_expected"):
        need(p[field]==protocol[field],"exact same original common problem "+field)
    need(p["arithmetic_qualification"]==protocol["prior_arithmetic_qualification"],
         "same actual old25 arithmetic evidence")
    qual25=bind_qualification(e["RATIONAL_RN32_QUALIFICATION.zip"],
        {"arithmetic_qualification":protocol["prior_arithmetic_qualification"],
         "source_files":protocol["source_files"]},count)
    need({k:r["candidate"][k] for k in ("bytes","sha256")}==common.pin(e["BASE_MODEL.json.gz"])
         and {k:b["candidate"][k] for k in ("bytes","sha256")}==common.pin(e["BASE_MODEL.json.gz"])
         and b["stored_Q147_words"]==common.pin(raw32) and b["all_non_Q_fields_unchanged"] is True,
         "actual unique baseline checkpoint/words binding")
    need(g["all_original_constraint_checks_including_radius"]==46686 and g["passed"] is False
         and g["old_failed_indices"]==[] and g["new_failed_indices"]==[585]
         and g["original_parent_R4_pass"] is True and d["rounded_original_outer_box_passed"] is True
         and r["original_contract_and_parameter_domain_passed"] is False,
         "exact prior one failed row and original radius/box retained")
    need(process["scientific_key"]==BASE_KEY and process["scientific_child_launches"]==1
         and process["child_exit_code"]==process["parent_exit_code"]==0
         and process["child_timed_out"] is False and process["launch_error"] is None
         and process["input_bytes_unchanged_after"] is True
         and entry["scientific_key"]==BASE_KEY and entry["scientific_completed"] is True
         and entry["exit_code"]==0 and entry["worker_result"]==common.pin(e["BASE_RESULT.json"]),
         "actual completed baseline child/entry, not presence only")
    observation=json.loads(e["BASE_ORIGINAL_EXEC_TOOL_OBSERVATION.json"])
    need(observation["scientific_key"]==BASE_KEY and observation["terminal"]["exit_code"]==0
         and observation["scientific_child_launched_once"] is True and observation["automatic_retry"] is False,
         "actual original external baseline termination")
    terminal=json.loads(observation["terminal"]["output"])
    need(terminal["child_exit_code"]==terminal["exit_code"]==0 and terminal["scientific_child_launches"]==1
         and {k:terminal["receipt"][k] for k in ("bytes","sha256")}==common.pin(e["BASE_PROCESS_RECEIPT.json"]),
         "external terminal binds exact process receipt")
    details=json_gzip(e["BASE_RATIONAL_RN32_COORDINATE_DETAILS.json.gz"])
    need(details["complete"] is True and details["completed_coordinates"]==147 and details["failure"] is None
         and [x["coordinate"] for x in details["rows"]]==list(range(147))
         and b"".join(bytes.fromhex(x["storage32_hex"])[::-1] for x in details["rows"])==raw32,
         "all147 original stored details, no fresh baseline rounding")
    need(r["old_anchor_reference_objective_cap_passed"] is False
         and protocol["reference_objective_cap_is_acceptance_condition"] is False,
         "old reference target cap remains false and separate from original46686")
    common_result=common.checked_json(protocol["admitted_common_result"])
    report={"baseline_model":common.pin(e["BASE_MODEL.json.gz"]),"baseline_Q147":common.pin(raw32),
        "baseline_original_gate":common.pin(e["BASE_ORIGINAL46686_RESULT.json"]),
        "baseline_scientific_key":BASE_KEY,"baseline_original_failure_count":{"old":0,"new":1},
        "baseline_original_failed_indices":{"old":[],"new":[585]},
        "baseline_rejection_and_no_further_segment_rule_preserved":True,
        "baseline_segment_t_preserved_not_reselected":b["selected_t_exact"],
        "baseline_process_receipt":common.pin(e["BASE_PROCESS_RECEIPT.json"]),
        "historical_native_costs_preserved":r["historical_native_costs_preserved"],
        "reference_objective_cap_passed":False,"reference_cap_not_current_acceptance_condition":True,
        "original_B49_and_all_non_Q_canonical_bytes_unchanged":True,
        "common_report":common_result["common_report"],
        "prior_arithmetic_qualification":qual25,"interval_qualification":qual,
        "new_native_training_Actor_DP_or_solver_calls":0}
    common.add(count,"one_coordinate_baseline_bindings_completed")
    return storage,model,raw32,{"old":[],"new":[585]},report
