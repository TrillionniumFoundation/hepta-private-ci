"""Exactly the original 21 synthetic qualification cases; no work on import.
Only build_once materializes packets or invokes the original integer reference.
Six unsupported outputs have no independent full scratch-byte expectation.
"""
import hashlib
import json
import struct
from reference_original379 import complete_reference

FIELD = "guard379_field_u2432_v1"
FUNCTIONS = (FIELD,)*18 + ("mul2432_u64","add2432","shl2432")
FIELD_IDS = ("budget_equal_four","budget_one_ulp_above_four","deep_grid_positive",
 "tiny_strict_rejection","both_min_subnormal","signed_zero_raw_custody",
 "full_finite_weight_and_RMS","maximum_finite_required_margin","negative_original_sign",
 "original_parent_old_cost_not_rebased","changed_frozen_old48","negative_primary_type",
 "nonfinite_F32","nonfinite_original_feature","negative_stored_q","zero_RMS","bad_header",
 "truncated_input")
HELPER_IDS = ("wide_mul_overflow","wide_add_overflow","wide_shift_overflow")
INPUT_BYTES=148864
OUTPUT_BYTES=231296
EXPECTED_COUNTS={"fixed_cases":21,"field_cases":18,"helper_overflow_cases":3,
 "complete_reference_attempts":10,"complete_reference_returns":10,
 "full_independent_output_oracles":15,"unsupported_discard_cases":6,
 "format_unchanged_cases":2,"target_compiles":2,"VM_cases":42,"native_cases":42,
 "VM_batches":2,"native_batches":2,"raw_native_backings":78,
 "raw_native_backing_bytes":13695760,"VM_child_stdout_files":2,
 "native_child_stdout_files":2,"child_stderr_files":4,"status_checks":84,
 "immutable_input_hash_checks":72,"independent_full_output_hash_checks":60,
 "VM_native_buffer_parity_checks":78,"unsupported_output_discard_observations":24,
 "new_leases":0,"warmup_calls":0,"repetitions":1}

def need(ok, code):
    if not ok: raise ValueError(code)

def observed(index,kind,raw):
    return {"argument":index,"kind":kind,"byte_length":len(raw),
            "sha256":hashlib.sha256(raw).hexdigest()}

def _word(text,width):
    need(type(text) is str and len(text)==width//4 and
         all(c in "0123456789abcdef" for c in text),"FIXED_LOWERCASE_WORD")
    return int(text,16)

def _field(spec):
    values=[0]*96;part=spec["field"]
    if part.get("signed_zero_layout",False):
        for r in range(2):
            for j in range(24):values[48*r+j]=0x80000000 if j%2 else 0
    else:
        word=_word(part["primary_half_word"],32)
        coordinates=list(range(12)) if part["coordinates"]=="all12" else part["coordinates"]
        need(type(coordinates) is list and len(set(coordinates))==len(coordinates) and
             all(type(k) is int and 0<=k<12 for k in coordinates),"FIXED_PRIMARY_COORDINATES")
        for k in coordinates:
            j=24+2*k
            values[j]=word^0x80000000;values[j+1]=word
            values[48+j]=word;values[49+j]=word^0x80000000
        if "old_column0_half_word" in part:
            old=_word(part["old_column0_half_word"],32)
            values[0]=old^0x80000000;values[48]=old
    current=struct.pack("<96I",*values);parent_values=[0]*96
    if part.get("signed_zero_layout",False):
        for r in range(2):
            for j in range(24):parent_values[48*r+j]=values[48*r+j]^0x80000000
    return current,current,struct.pack("<96I",*parent_values)

def _packet(spec):
    candidate,current,parent=_field(spec);raw=bytearray(INPUT_BYTES)
    struct.pack_into("<8Q",raw,0,0x31573347,1,48,354,379,1223,INPUT_BYTES,0)
    raw[64:448]=candidate;raw[448:832]=current;raw[832:1216]=parent
    struct.pack_into("<48Q",raw,1216,*([_word(spec["rms"],64)]*48))
    h=[0]*48;hspec=spec["h"]
    if "all_f64_word" in hspec:h=[_word(hspec["all_f64_word"],64)]*48
    else:
        need(type(hspec["column"]) is int and 0<=hspec["column"]<48,"FIXED_FEATURE_COLUMN")
        h[hspec["column"]]=_word(hspec["f64_word"],64)
    need(type(spec["sign"]) is int and spec["sign"] in (-1,1),"FIXED_ORIGINAL_SIGN")
    for i in range(354):
        offset=1600+416*i
        struct.pack_into("<48Q",raw,offset,*h)
        struct.pack_into("<4Q",raw,offset+384,_word(spec["margin"],64),int(spec["sign"]<0),i,0)
    return bytes(raw)

def _mutation(name,base):
    raw=bytearray(base)
    if name=="changed_frozen_old48":
        struct.pack_into("<I",raw,64,0xbf800000)
        struct.pack_into("<I",raw,64+48*4,0x3f800000)
    elif name=="negative_primary_type":
        for start in (64,448):
            for index,value in ((24,0x3f800000),(25,0xbf800000),(72,0xbf800000),(73,0x3f800000)):
                struct.pack_into("<I",raw,start+4*index,value)
    elif name=="nonfinite_F32":struct.pack_into("<I",raw,64,0x7fc00000)
    elif name=="nonfinite_original_feature":struct.pack_into("<Q",raw,1600,0x7ff0000000000000)
    elif name=="negative_stored_q":struct.pack_into("<Q",raw,1600+24*8,0xbff0000000000000)
    elif name=="zero_RMS":struct.pack_into("<Q",raw,1216,0)
    elif name=="bad_header":raw[0]^=1
    elif name=="truncated_input":del raw[-8:]
    else:raise ValueError("UNPLANNED_MUTATION")
    return bytes(raw)

def _helper(index):
    if index==0:
        return ((1<<2432)-1).to_bytes(304,"little"),((1<<2432)-2).to_bytes(304,"little"),[0,2]
    if index==1:
        return (((1<<2432)-1).to_bytes(304,"little")+(1).to_bytes(304,"little"),
                bytes(304)+(1).to_bytes(304,"little"),[0,304])
    need(index==2,"THREE_HELPERS")
    data=bytearray(4096);data[1344:1648]=(1<<2431).to_bytes(304,"little")
    return bytes(data),bytes(data),[1344,1]

def build_once(raw_plan,plan_sha,counts,write_bytes,write_json,checkpoint,journal):
    need(type(raw_plan) is bytes and hashlib.sha256(raw_plan).hexdigest()==plan_sha,"ORIGINAL_CASE_PLAN_BYTES")
    need(type(counts) is dict and not counts,"NO_CASE_REENTRY")
    counts.update({"construction_attempts":1,"complete_packets_built":0,"mutated_packets_built":0,
      "reference_attempts":0,"reference_returns":0,"manual_complete_checks":0,
      "field_cases_materialized":0,"helper_cases_materialized":0,
      "independent_full_outputs_saved":0,"reference_checkpoints":0})
    plan=json.loads(raw_plan)
    need(plan["schema"]=="hepta.original379.constructive-fixed-case-plan.v1" and
         plan["case_count"]==21 and tuple(x["id"] for x in plan["specs"])==FIELD_IDS and
         tuple(x["id"] for x in plan["helper_overflow_cases"])==HELPER_IDS,"ORIGINAL_21_CASE_ORDER")
    def due():
        counts["reference_checkpoints"]+=1
        checkpoint()
    cases=[];records=[];base=None;backing_bytes=0
    for index,spec in enumerate(plan["specs"]):
        checkpoint()
        journal({"event":"FIXED_CASE_MATERIALIZATION_INTENT","index":index,"id":spec["id"]})
        if index<10:
            packet=_packet(spec);counts["complete_packets_built"]+=1
            if index==0:base=packet
        else:
            need(spec["base"]==FIELD_IDS[0] and base is not None,"FIXED_FIRST_PACKET_BASE")
            packet=_mutation(spec["id"],base);counts["mutated_packets_built"]+=1
        input_desc=write_bytes("case_bytes/%02d.input.bin"%index,packet)
        expected_status=spec["expected"]["status"];expected_output=None;ref_summary=None
        if index<10:
            counts["reference_attempts"]+=1
            ref=complete_reference(packet,due)
            counts["reference_returns"]+=1
            need(ref["core_status"]==0 and ref["completed"] is True and
                 ref["math_pass"] is spec["expected"]["all379"] and
                 ref["original_parent_budget_pass"] is spec["expected"]["budget_pass"] and
                 ref["protected_pass_count"]==spec["expected"]["protected_passes"],
                 "HANDWRITTEN_COMPLETE_EXPECTATION")
            expected_output=ref["output_bytes"]
            ref_summary={k:v for k,v in ref.items() if k!="output_bytes"}
            counts["manual_complete_checks"]+=1
        elif index>=16:
            need(expected_status==1,"FIXED_FORMAT_STATUS")
            expected_output=bytes([0xa5])*OUTPUT_BYTES
        else:need(expected_status==2 and spec["expected"]["output"]=="discard","FIXED_UNSUPPORTED_DISCARD")
        output_desc=None
        if expected_output is not None:
            output_desc=write_bytes("case_bytes/%02d.independent_expected.bin"%index,expected_output)
            counts["independent_full_outputs_saved"]+=1
        buffers=[observed(0,"readbuf",packet)]
        output_expectation=None if expected_output is None else observed(1,"mutbuf",expected_output)
        case={"function":FIELD,"arguments":[{"bytes_hex":packet.hex()},
                      {"byte_length":OUTPUT_BYTES,"fill_byte":0xa5}]}
        if output_expectation is not None:
            case["expected"]={"status":"returned","values":[expected_status],"buffers":buffers+[output_expectation]}
        records.append({"index":index,"id":spec["id"],"function":FIELD,"expected_status":expected_status,
          "input_descriptor":input_desc,"expected_buffers":buffers+[output_expectation],
          "buffer_shape":[{"argument":0,"kind":"readbuf","byte_length":len(packet)},
                          {"argument":1,"kind":"mutbuf","byte_length":OUTPUT_BYTES}],
          "independent_output":output_desc,"unsupported_output_discard":expected_status==2,
          "consume_mathematical_output":expected_status==0,"reference_summary":ref_summary})
        cases.append(case);counts["field_cases_materialized"]+=1
        backing_bytes+=len(packet)+OUTPUT_BYTES
        journal({"event":"FIXED_CASE_MATERIALIZATION_RETURN","index":index,"id":spec["id"],
                 "input":input_desc,"independent_output":output_desc,"reference_completed":index<10})
    for i,item in enumerate(plan["helper_overflow_cases"]):
        checkpoint();index=18+i
        journal({"event":"FIXED_CASE_MATERIALIZATION_INTENT","index":index,"id":item["id"]})
        initial,final,scalars=_helper(i)
        need(item["entry"]==FUNCTIONS[index] and item["buffer_bytes"]==len(initial) and
             item["arguments"]==scalars and item["expected"]["status"]==3,"ORIGINAL_HELPER_BOUNDARY")
        original=write_bytes("case_bytes/%02d.input.bin"%index,initial)
        expected=write_bytes("case_bytes/%02d.independent_expected.bin"%index,final)
        counts["independent_full_outputs_saved"]+=1
        buf=observed(0,"mutbuf",final)
        cases.append({"function":FUNCTIONS[index],"arguments":[{"bytes_hex":initial.hex()}]+scalars,
            "expected":{"status":"returned","values":[3],"buffers":[buf]}})
        records.append({"index":index,"id":item["id"],"function":FUNCTIONS[index],"expected_status":3,
          "input_descriptor":original,"expected_buffers":[buf],
          "buffer_shape":[{"argument":0,"kind":"mutbuf","byte_length":len(initial)}],
          "independent_output":expected,"unsupported_output_discard":False,
          "consume_mathematical_output":False,"reference_summary":None})
        counts["helper_cases_materialized"]+=1;backing_bytes+=len(initial)
        journal({"event":"FIXED_CASE_MATERIALIZATION_RETURN","index":index,"id":item["id"],
                 "input":original,"independent_output":expected,"reference_completed":False})
    need(counts["complete_packets_built"]==counts["reference_attempts"]==counts["reference_returns"]==
         counts["manual_complete_checks"]==10 and counts["mutated_packets_built"]==8 and
         counts["field_cases_materialized"]==18 and counts["helper_cases_materialized"]==3 and
         counts["independent_full_outputs_saved"]==15 and counts["reference_checkpoints"]==177500 and
         backing_bytes==6847880 and len(cases)==21,"EXACT_CONSTRUCTION_AND_BACKING_COUNTS")
    counts["construction_completed"]=1
    workload={"schema":"hepta.hia.agent.workload.v2",
      "foreign_buffer_exports":[{"function":FIELD,"max_buffer_bytes":231296},
          {"function":"mul2432_u64","max_buffer_bytes":304},
          {"function":"add2432","max_buffer_bytes":608},
          {"function":"shl2432","max_buffer_bytes":4096}],
      "cases":cases,"warmup_iterations":0,"repetitions":1}
    summary={"schema":"hepta.original379.fixed21-materialization.v1","plan_sha256":plan_sha,
      "counts":dict(counts),"planned_counts":EXPECTED_COUNTS,"case_records":records,
      "raw_native_backing_bytes_planned_both_roles":2*backing_bytes,
      "full_independent_oracle_cases":15,"unsupported_without_full_oracle":6,
      "original_case_plan_unchanged":True,"synthetic_not_actual_original354":True,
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
