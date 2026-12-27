"""Bind two retained endpoints and the completed new25 arithmetic qualification.
No endpoint replay, row compilation, model forward, repeated qualification, or solver.
"""
import ast
import base64
import copy
import gzip
from io import BytesIO
import json
import struct
import zipfile
import exact_f32_round as words
import load_shared_problem as common
U_SHA="939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff"
V_SHA="a9bdb16c7d7e15624944610127af73b07d996d84c4af97e574c1130b20f089b5"
V_KEY="wsp601614-q147-cumulative8-rn32-original46686-20261220-v1"
QUAL_KEY="wsp601614-rational-rn32-qualification-20261220-v1"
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

def original_head_npy(raw):
    with zipfile.ZipFile(BytesIO(raw)) as z:
        need(z.namelist()==["theta.npy"],"original one-array head")
        b=z.read("theta.npy")
    need(b[:8]==b"\x93NUMPY\x01\x00","original NPY1")
    offset=10+struct.unpack_from("<H",b,8)[0]
    header=ast.literal_eval(b[10:offset].decode("latin1").strip())
    need(header=={"descr":"<f8","fortran_order":False,"shape":(196,)} and len(b)-offset==1568,
         "original full196 layout")
    return b[offset:]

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

def bind(raw,qualification,shared_data,protocol,count,budget):
    need(count.get("segment_endpoint_bindings_started",0)==0,"one endpoint binding")
    common.add(count,"segment_endpoint_bindings_started")
    budget("bind_completed_arithmetic_and_original_endpoints",0)
    qual=bind_qualification(qualification,protocol,count)
    e=verified_zip(raw,protocol["endpoint_evidence"],"same stored endpoints",32,2<<20)
    expected={"U_MODEL.json.gz","U_Q147.f32le","U_HEAD196.f64le","U_HEAD_ORIGINAL.npz",
      "U_ROUNDING_WORDS.json","U_FREEZE.json","U_OLD_ORIGINAL36364.json","U_NEW_ORIGINAL10322.json.gz",
      "U_LINEAGE_RESULT.json","U_LINEAGE_REVIEW_ZH.md","V_MODEL.json.gz","V_Q147.f32le",
      "V_Q147_EXACT_LIFT.f64le","V_RESULT.json","V_ORIGINAL46686_RESULT.json","V_PARAMETER_DOMAIN.json",
      "V_CANDIDATE_BINDING.json","V_PROTOCOL_FROZEN.json","V_PROCESS_RECEIPT.json","V_ENTRY_RESULT.json",
      "V_ORIGINAL_EXEC_TOOL_OBSERVATION.json","V_ROOT_ACTUAL_BYTE_REVIEW.json"}
    need(set(e)==expected,"all original endpoint records; no alternate candidate")
    need(common.pin(e["U_MODEL.json.gz"])=={"bytes":162027,"sha256":U_SHA}
         and common.pin(e["V_MODEL.json.gz"])=={"bytes":162027,"sha256":V_SHA},
         "unique939b anchor and cumulative8 stored endpoint")
    u_model,v_model=json_gzip(e["U_MODEL.json.gz"]),json_gzip(e["V_MODEL.json.gz"])
    base=json_gzip(shared_data["SHARED_R3_MODEL.json.gz"])
    need(non_q_fields(u_model)==non_q_fields(v_model)==non_q_fields(base),
         "all non-Q fields/body/core/law parameters/B unchanged")
    u_head,v_head=head_words(u_model),head_words(v_model)
    common.add(count,"bound_endpoint_finite_F64_head_words",392)
    need(u_head==e["U_HEAD196.f64le"]==original_head_npy(e["U_HEAD_ORIGINAL.npz"]),
         "complete original anchor model and head bytes")
    for arm,head in (("U",u_head),("V",v_head)):
        raw32=e[arm+"_Q147.f32le"]
        need(len(raw32)==588,"complete original stored Q147")
        lifted=b"".join(struct.pack("<Q",words.lift_f32_word_to_f64(w)) for w, in struct.iter_unpack("<I",raw32))
        common.add(count,"bound_endpoint_original_F32_lift_checks",147)
        need(lifted==head[:1176],"every original endpoint Q word is its exact F32 lift")
        if arm=="V":need(lifted==e["V_Q147_EXACT_LIFT.f64le"],"prior actual lifted v words")
    parameters=shared_data["SHARED_PARAMETERS.f64le"]
    need(len(parameters)==5488 and u_head[1176:]==v_head[1176:]==parameters[441*8:490*8],
         "all49 common B words; no F32 assumption for B")
    rounding_rows=json.loads(e["U_ROUNDING_WORDS.json"])["rows"]
    need(len(rounding_rows)==147 and [r["head_index"] for r in rounding_rows]==list(range(147))
         and b"".join(bytes.fromhex(r["F32_hex"])[::-1] for r in rounding_rows)==e["U_Q147.f32le"]
         and b"".join(bytes.fromhex(r["lifted_F64_hex"])[::-1] for r in rounding_rows)==u_head[:1176],
         "anchor is restored original stored words, not new quantization or selection")
    freeze=json.loads(e["U_FREEZE.json"])
    old=json.loads(e["U_OLD_ORIGINAL36364.json"])
    fresh=json_gzip(e["U_NEW_ORIGINAL10322.json.gz"])
    lineage=json.loads(e["U_LINEAGE_RESULT.json"])
    common_protocol=common.checked_json(protocol["admitted_common_protocol"])
    common_result=common.checked_json(protocol["admitted_common_result"])
    need(common_protocol["scientific_key"]==common.COMMON_KEY,"same common scientific identity")
    need(freeze["model"]==common.pin(e["U_MODEL.json.gz"])
         and freeze["all_non_Q_literal_fields_identical_R3"] is True
         and freeze["all_49_Belief_words_identical_R3"] is True
         and freeze["rounded_Q_inside_original_parent_box"] is True,"historical stored-anchor receipt")
    need(old["primal_pass"] is True and old["comparison_count"]==19959
         and old["trust_count"]==16404 and old["constraint_count"]==36364
         and old["negative_constraint_indices"]==[] and old["head_radius_exact"] is True,
         "all old original constraints saved passed")
    need(fresh["passed"] is True and fresh["comparisons"]==10322 and fresh["failed_row_indices"]==[]
         and len(fresh["details"])==10322
         and all(r["row_index"]==i and r["pass"] is True for i,r in enumerate(fresh["details"])),
         "complete original new comparison details")
    need(lineage["candidate"]==common.pin(e["U_MODEL.json.gz"])
         and lineage["common_protocol"]=={k:protocol["admitted_common_protocol"][k] for k in ("bytes","sha256")}
         and lineage["actual_common_result"]=={k:protocol["admitted_common_result"][k] for k in ("bytes","sha256")}
         and lineage["all_non_Q_canonical_bytes_unchanged"] is True
         and lineage["all49_B_words_equal_current_common"] is True,
         "independent original source lineage to the same completed common problem")
    vr,vg,vd,vb,vp,process,entry=[json.loads(e[n]) for n in
      ("V_RESULT.json","V_ORIGINAL46686_RESULT.json","V_PARAMETER_DOMAIN.json","V_CANDIDATE_BINDING.json",
       "V_PROTOCOL_FROZEN.json","V_PROCESS_RECEIPT.json","V_ENTRY_RESULT.json")]
    need(vp["scientific_key"]==vr["scientific_key"]==V_KEY and vr["scientific_completed"] is True
         and vr["exit_code"]==0 and vr["status"]=="NATIVE_FINAL_RN32_ORIGINAL_CONTRACT_REJECTED",
         "completed original rejected cumulative8 diagnostic")
    for name in ("data_inputs","admitted_common_protocol","admitted_common_result","shared_decoder_expected"):
        need(vp[name]==protocol[name],"same upstream original problem "+name)
    need({k:vr["candidate"][k] for k in ("bytes","sha256")}==common.pin(e["V_MODEL.json.gz"])
         and {k:vb["candidate"][k] for k in ("bytes","sha256")}==common.pin(e["V_MODEL.json.gz"])
         and vb["selected_native_call_ordinal"]==215 and vb["all_non_Q_fields_unchanged"] is True,
         "unique stored215 endpoint, never substitute the one-sweep comparison arm")
    need(vg["all_original_constraint_checks_including_radius"]==46686 and vg["passed"] is False
         and vg["original_parent_R4_pass"] is True and vd["rounded_original_outer_box_passed"] is True
         and len(vg["old_failed_indices"])==38 and len(vg["new_failed_indices"])==7,
         "prior all45 original violations preserved")
    need(process["scientific_key"]==V_KEY and process["child_exit_code"]==0
         and process["parent_exit_code"]==0 and process["scientific_child_launches"]==1
         and process["child_timed_out"] is False and process["launch_error"] is None
         and process["input_bytes_unchanged_after"] is True and entry["scientific_key"]==V_KEY
         and entry["exit_code"]==0 and entry["scientific_completed"] is True
         and entry["worker_result"]==common.pin(e["V_RESULT.json"]),"actual prior process and entry terminal")
    observation=json.loads(e["V_ORIGINAL_EXEC_TOOL_OBSERVATION.json"])
    need(observation["terminal"]["exit_code"]==0 and observation["scientific_child_launched_once"] is True
         and observation["automatic_retry"] is False,"actual prior external exit")
    report={"u_model":common.pin(e["U_MODEL.json.gz"]),"u_Q147":common.pin(e["U_Q147.f32le"]),
      "v_model":common.pin(e["V_MODEL.json.gz"]),"v_Q147":common.pin(e["V_Q147.f32le"]),
      "v_scientific_key":V_KEY,"v_original_gate":common.pin(e["V_ORIGINAL46686_RESULT.json"]),
      "old_anchor_reference_objective_cap_passed":old["reference_objective_not_exceeded_exact"],
      "reference_objective_cap_is_not_original46686_acceptance":True,
      "historical_anchor_all_robust_slacks_verified":freeze["continuous_point_all_robust_slacks_exactly_verified"],
      "anchor_tightened_inner_membership":"UNKNOWN; not evaluated by this experiment",
      "strict_Slater_for_tightened_domain_claimed":False,
      "v_prior_original_failure_count":{"old":38,"new":7},
      "v_prior_continuous_native_domain_admitted":vr["upstream_native_continuous_domain_admitted"],
      "historical_native_costs_preserved":vr["upstream_separate_execution_costs"],
      "new_native_or_solver_calls":0,"all_non_Q_original_fields_unchanged":True,
      "common_report":common_result["common_report"],"arithmetic_qualification":qual}
    common.add(count,"segment_endpoint_bindings_completed")
    return e["U_Q147.f32le"],e["V_Q147.f32le"],{
      "old":vg["old_failed_indices"],"new":vg["new_failed_indices"]},report
