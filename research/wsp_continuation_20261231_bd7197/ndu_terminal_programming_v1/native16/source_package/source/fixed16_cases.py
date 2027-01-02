"""Frozen 16-case NDU endpoint workload. Import performs no target work.
build_once only decodes/hashes already frozen bytes; no Fraction/oracle/author call.
"""
import hashlib
import json
FIELD="ndu_terminal_gap_q64_v1"
FUNCTIONS=(FIELD,)*16
IDS=["beta_zero_gain","beta_zero_loss","zero_gain_equal","zero_gain_risk_down","zero_gain_risk_up","positive_T_nonpositive","positive_radical_equal","positive_radical_loss","positive_radical_gain","negative_T_nonpositive","negative_radical_equal","negative_radical_gain","negative_radical_loss","packet_length","packet_zero_denominator","packet_negative_zero"]
PLAN_SHA="8db4f55da562d6d6f7c5ab590d64547cdfab0c269f4f4ee7009f972a114aa26d"
EXPECTED_COUNTS={"fixed_cases":16,"valid_comparisons":13,"format_unchanged_cases":3,
 "target_compiles":2,"VM_cases":32,"native_cases":32,"VM_batches":2,"native_batches":2,
 "raw_native_backings":64,"raw_native_backing_bytes":134910,
 "VM_child_stdout_files":2,"native_child_stdout_files":2,"child_stderr_files":4,
 "status_checks":64,"immutable_input_hash_checks":64,"independent_full_output_hash_checks":64,
 "VM_native_buffer_parity_checks":64,"unsupported_output_discard_observations":0,
 "arithmetic_reference_attempts":0,"new_leases":0,"warmup_calls":0,"repetitions":1}
def need(ok,code):
    if not ok: raise ValueError(code)
def observed(index,kind,raw):
    return {"argument":index,"kind":kind,"byte_length":len(raw),
            "sha256":hashlib.sha256(raw).hexdigest()}
def build_once(raw_plan,plan_sha,counts,write_bytes,write_json,checkpoint,journal):
    need(type(raw_plan) is bytes and plan_sha==PLAN_SHA and
         hashlib.sha256(raw_plan).hexdigest()==PLAN_SHA,"FIXED_PLAN_BYTES")
    need(type(counts) is dict and not counts,"NO_WORKLOAD_REENTRY")
    counts.update({"construction_attempts":1,"input_bytes_decoded":0,"output_bytes_decoded":0,
                   "cases_saved":0,"arithmetic_reference_attempts":0,"author_calls":0})
    plan=json.loads(raw_plan)
    need(plan["schema"]=="hepta.ndu-terminal-gap.fixed-native16.v1" and
         plan["case_count"]==16 and [r["id"] for r in plan["cases"]]==IDS,"FIXED_16_ORDER")
    cases=[];records=[];backing_bytes=0
    for index,row in enumerate(plan["cases"]):
        checkpoint()
        journal({"event":"FIXED_CASE_BYTES_INTENT","index":index,"id":row["id"]})
        need(row["index"]==index and type(row["input_hex"]) is str and
             type(row["expected_output_hex"]) is str,"FIXED_CASE_FORMAT")
        inp=bytes.fromhex(row["input_hex"]);out=bytes.fromhex(row["expected_output_hex"])
        counts["input_bytes_decoded"]+=len(inp);counts["output_bytes_decoded"]+=len(out)
        need(len(inp)==row["input_bytes"] and len(out)==row["expected_output_bytes"]==4096 and
             hashlib.sha256(inp).hexdigest()==row["input_sha256"] and
             hashlib.sha256(out).hexdigest()==row["expected_output_sha256"],"FULL_FIXED_BYTES")
        need(row["expected_status"]==(0 if index<13 else 1) and
             len(inp)==(119 if index==13 else 120),"STATUS_AND_INPUT_EXTENT")
        if index>=13:need(out==bytes([0xa5])*4096,"FORMAT_OUTPUT_UNCHANGED")
        original=write_bytes("case_bytes/%02d.input.bin"%index,inp)
        oracle=write_bytes("case_bytes/%02d.independent_expected.bin"%index,out)
        expected=[observed(0,"readbuf",inp),observed(1,"mutbuf",out)]
        cases.append({"function":FIELD,"arguments":[{"bytes_hex":inp.hex()},
                      {"byte_length":4096,"fill_byte":0xa5}],
                      "expected":{"status":"returned","values":[row["expected_status"]],
                                  "buffers":expected}})
        records.append({"index":index,"id":row["id"],"function":FIELD,
         "expected_status":row["expected_status"],"input_descriptor":original,
         "expected_buffers":expected,"buffer_shape":[
          {"argument":0,"kind":"readbuf","byte_length":len(inp)},
          {"argument":1,"kind":"mutbuf","byte_length":4096}],
         "independent_output":oracle,"unsupported_output_discard":False,
         "consume_mathematical_output":index<13,"reference_summary":None})
        counts["cases_saved"]+=1;backing_bytes+=len(inp)+len(out)
        journal({"event":"FIXED_CASE_BYTES_RETURN","index":index,"id":row["id"],
                 "input":original,"independent_output":oracle,"reference_recomputed":False})
    need(len(cases)==counts["cases_saved"]==16 and backing_bytes==67455 and
         counts["input_bytes_decoded"]==1919 and counts["output_bytes_decoded"]==65536,
         "EXACT_FIXED16_BACKING_COUNTS")
    counts["construction_completed"]=1
    workload={"schema":"hepta.hia.agent.workload.v2",
      "foreign_buffer_exports":[{"function":FIELD,"max_buffer_bytes":4096}],
      "cases":cases,"warmup_iterations":0,"repetitions":1}
    summary={"schema":"hepta.ndu-terminal-gap16.materialization.v1","plan_sha256":PLAN_SHA,
      "counts":dict(counts),"planned_counts":EXPECTED_COUNTS,"case_records":records,
      "raw_native_backing_bytes_planned_both_roles":134910,
      "endpoint_only":True,"financial_kernel_bound":False,
      "production_adoption_admitted":False}
    descriptor=write_json("EXPECTED_CASES.private.json",summary)
    return workload,records,descriptor

def check_observation(value,record):
    need(type(value) is dict and value.get("status")=="returned" and
         type(value.get("values")) is list and len(value["values"])==1 and
         type(value["values"][0]) is int and value["values"]==[record["expected_status"]],
         "EXACT_STATUS_NOT_TRAP")
    rows=value.get("buffers");shapes=record["buffer_shape"]
    need(type(rows) is list and len(rows)==len(shapes) and
         len({r.get("argument") for r in rows})==len(rows),"EXACT_OBSERVED_BUFFER_SET")
    by={r["argument"]:r for r in rows};immutable=0;full=0
    for shape,expected in zip(shapes,record["expected_buffers"]):
        got=by.get(shape["argument"])
        need(type(got) is dict and set(got)=={"argument","kind","byte_length","sha256"} and
             type(got["argument"]) is int and type(got["byte_length"]) is int and
             all(got[k]==shape[k] for k in ("argument","kind","byte_length")) and
             type(got["sha256"]) is str and len(got["sha256"])==64 and
             all(c in "0123456789abcdef" for c in got["sha256"]),"FULL_BUFFER_SHAPE")
        if expected is not None:
            need(got==expected,"INDEPENDENT_BUFFER_BYTES_HASH")
            if shape["kind"]=="readbuf":immutable+=1
            else:full+=1
        else:
            need(record["expected_status"]==2 and record["unsupported_output_discard"] is True and
                 shape["kind"]=="mutbuf","ONLY_UNSUPPORTED_OUTPUT_UNSPECIFIED")
    return {"status":record["expected_status"],"immutable_input_hash_checks":immutable,
      "independent_full_output_hash_checks":full,
      "unsupported_output_discard":record["unsupported_output_discard"],
      "mathematical_output_consumed":record["consume_mathematical_output"]}
