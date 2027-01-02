"""Future byte materialization of exactly 48 handwritten guard/budget cases.
No case builder, Fraction reference, SDK or original author runs on import.
"""
import hashlib
import json
import re
import struct
from fractions import Fraction
from packet_transport import row_packet, budget_packet
from independent_reference import (ROW, BUDGET, reference_case, workload_case,
    observed_bytes, need)

CASE_SHA256 = "d2498bf6ebf68ce582a51b72a5b0d77fe4d2fa9c1ef9e8036990e346b1d20447"
EXPECTED_COUNTS = {"fixed_target_cases":48, "row_cases":28, "budget_cases":20,
    "host_packet_rejections":8, "complete_arithmetic_oracles":26,
    "format_unchanged_output_oracles":6, "unsupported_output_null_oracles":16,
    "overflow_return_3_planned":0, "VM_cases":96, "native_calls":96,
    "VM_batches":2, "native_batches":2, "target_compile_calls":2,
    "warmup_calls":0, "repetitions":1, "lease_acquisitions":0,
    "full_independent_output_hash_comparisons":128, "input_hash_comparisons":192,
    "VM_native_two_buffer_parity_comparisons":192}
ALLOWED_IDS = tuple(["R%02d"%i for i in range(1,29)] + ["B%02d"%i for i in range(1,21)])
HOST_IDS = ("row_field_383_bytes","row_features_376_bytes","row_mu_4_bytes",
    "row_sign_boolean","row_sign_zero","budget_parent_383_bytes",
    "budget_RMS_376_bytes","row_bytearray_field")

def exact_word(spec, width):
    """Encode a declared exact dyadic with no RN/cast/search; reject nonrepresentable values."""
    need(type(spec) is dict, "WORD_SPEC_DICT")
    if set(spec) == {"word_hex"}:
        text=spec["word_hex"]
        need(type(text) is str and len(text)==width//4 and re.fullmatch("[0-9a-f]+",text),
             "EXACT_RAW_HEX_WORD")
        return int(text,16)
    need(set(spec)=={"n","k"} and type(spec["n"]) is str and
         re.fullmatch("-?(0|[1-9][0-9]*)",spec["n"]) and
         type(spec["k"]) is int and 0<=spec["k"]<=1074, "EXACT_DYADIC_DECLARATION")
    n=int(spec["n"]);k=spec["k"]
    need(abs(n).bit_length()<=64, "SMALL_HANDWRITTEN_DYADIC_NUMERATOR")
    sign=int(n<0);n=abs(n)
    if n==0:return 0
    F,E,bias=(23,8,127) if width==32 else (52,11,1023)
    power=n.bit_length()-1-k
    need(power<=bias, "FINITE_IEEE_RANGE")
    if power>=1-bias:
        shift=F-(n.bit_length()-1)
        if shift<0:
            need(n% (1<<(-shift))==0, "NO_ROUNDING_NORMAL_WORD")
            significand=n>>(-shift)
        else:significand=n<<shift
        need((1<<F)<=significand<(1<<(F+1)), "NORMAL_SIGNIFICAND")
        value=((power+bias)<<F)|(significand-(1<<F))
    else:
        shift=F+bias-1-k
        if shift<0:
            need(n%(1<<(-shift))==0, "NO_ROUNDING_SUBNORMAL_WORD")
            significand=n>>(-shift)
        else:significand=n<<shift
        need(0<significand<(1<<F), "NONZERO_SUBNORMAL_WITHOUT_UNDERFLOW")
        value=significand
    return (sign<<(width-1))|value

def values48(edits, width, default):
    values=[exact_word(default,width)]*48
    seen=set()
    need(type(edits) is list, "FIXED_VALUE_EDITS")
    for item in edits:
        need(type(item) is dict and set(item)=={"indices","value"}, "VALUE_EDIT_FIELDS")
        for j in item["indices"]:
            need(type(j) is int and 0<=j<48 and j not in seen, "UNIQUE_BOUND_COLUMN")
            seen.add(j);values[j]=exact_word(item["value"],width)
    return values

def field96(edits):
    values=[0]*96;seen=set()
    need(type(edits) is list, "FIXED_FIELD_EDITS")
    for item in edits:
        need(type(item) is dict and set(item)=={"indices","row0","row1"}, "FIELD_EDIT_FIELDS")
        for j in item["indices"]:
            need(type(j) is int and 0<=j<48 and j not in seen, "UNIQUE_BOUND_COLUMN")
            seen.add(j);values[j]=exact_word(item["row0"],32);values[48+j]=exact_word(item["row1"],32)
    return struct.pack("<96I",*values)

def packet_from_case(item):
    entry=item["entry"]
    field=field96(item["field"])
    if entry=="row":
        h=struct.pack("<48Q",*values48(item["features"],64,{"n":"0","k":0}))
        mu=struct.pack("<Q",exact_word(item["mu"],64))
        packet=row_packet(field,h,mu,item["sign"])
        target=ROW
    else:
        need(entry=="budget","TWO_EXACT_ENTRIES")
        parent=field96(item["parent"])
        rms=struct.pack("<48Q",*values48(item["rms"],64,{"n":"1","k":0}))
        packet=budget_packet(field,parent,rms)
        target=BUDGET
    raw=bytearray(packet)
    for change in item.get("packet_overrides",[]):
        need(set(change)=={"offset","u64"} and type(change["offset"]) is int and
             0<=change["offset"]<=len(raw)-8 and change["offset"]%8==0, "FIXED_HEADER_MUTATION")
        struct.pack_into("<Q",raw,change["offset"],int(change["u64"]))
    length=item.get("input_bytes",len(raw))
    need(type(length) is int and 0<length<=len(raw), "FIXED_TRUNCATION_ONLY")
    output=item.get("output_bytes",1024)
    need(type(output) is int and output in (1016,1024), "EXCLUSIVE_OUTPUT_EXTENT")
    return target,bytes(raw[:length]),output

def as_fraction(value):
    need(set(value)=={"n","k"} and type(value["n"]) is str and
         type(value["k"]) is int and 0<=value["k"]<=1074, "MANUAL_DYADIC_EXPECTATION")
    return Fraction(int(value["n"]),1<<value["k"])

def assert_hand_oracle(manual, reference):
    need(reference["return_code"]==manual["return_code"],"HANDWRITTEN_RETURN_CODE")
    if manual["return_code"]==0:
        need(reference["math_pass"] is manual["math_pass"] and
             reference["max_term_grid"]==manual["max_term_grid"], "HANDWRITTEN_PASS_AND_GRID")
        for name in ("P","Q","V","mu","cost"):
            if name in manual:
                need(as_fraction(reference[name])==as_fraction(manual[name]),"HANDWRITTEN_"+name)
        if "scaled_N_before_TINY" in manual:
            need(reference["scaled_N_before_TINY"]==manual["scaled_N_before_TINY"],"HANDWRITTEN_EXACT_TINY_THRESHOLD")
    elif manual["return_code"]==2:
        need(reference["output"] is None and reference["unsupported_reason"]==manual["reason"],
             "HANDWRITTEN_UNSUPPORTED_DOMAIN")
    else:
        need(manual["return_code"]==1 and reference["format_rejected"] is True,"HANDWRITTEN_FORMAT")

def host_packet_rejects(counts):
    field=bytes(384);h=bytes(384);mu=bytes(8);parent=bytes(384);rms=bytes(384)
    calls=(
      ("row_field_383_bytes",row_packet,(field[:-1],h,mu,1)),
      ("row_features_376_bytes",row_packet,(field,h[:-8],mu,1)),
      ("row_mu_4_bytes",row_packet,(field,h,mu[:4],1)),
      ("row_sign_boolean",row_packet,(field,h,mu,True)),
      ("row_sign_zero",row_packet,(field,h,mu,0)),
      ("budget_parent_383_bytes",budget_packet,(field,parent[:-1],rms)),
      ("budget_RMS_376_bytes",budget_packet,(field,parent,rms[:-8])),
      ("row_bytearray_field",row_packet,(bytearray(field),h,mu,1)))
    results=[]
    for name,fn,args in calls:
        counts["host_packet_attempts"]+=1
        try:fn(*args)
        except ValueError as error:
            counts["host_packet_rejections"]+=1
            results.append({"id":name,"expected_ValueError":True,"message":str(error)})
        else:raise ValueError("MISSING_HOST_REJECTION_"+name)
    return results

def build_finite_workload(raw,counts):
    need(type(raw) is bytes and hashlib.sha256(raw).hexdigest()==CASE_SHA256,"FIXED_MANUAL_CASE_BYTES")
    need(type(counts) is dict and not counts,"NEW_EMPTY_CASE_LEDGER")
    counts.update({"construction_attempts":1,"packet_attempts":0,"packet_returns":0,
      "reference_attempts":0,"reference_returns":0,"hand_oracle_checks_completed":0,
      "host_packet_attempts":0,"host_packet_rejections":0})
    obj=json.loads(raw)
    need(obj["schema"]=="hepta.guard48.finite-handwritten-cases.v1" and obj["fixed_cases"]==48
         and tuple(x["id"] for x in obj["cases"])==ALLOWED_IDS
         and tuple(obj["host_rejections"])==HOST_IDS, "FIXED_CASE_ID_ORDER_AND_COUNT")
    records=[];cases=[]
    for item in obj["cases"]:
        counts["packet_attempts"]+=1
        entry,packet,n=packet_from_case(item)
        counts["packet_returns"]+=1
        counts["reference_attempts"]+=1
        ref=reference_case(entry,packet,n)
        counts["reference_returns"]+=1
        assert_hand_oracle(item["expected"],ref)
        counts["hand_oracle_checks_completed"]+=1
        case=workload_case(entry,packet,n,ref)
        record={k:v for k,v in ref.items() if k!="output"}
        record.update({"id":item["id"],"entry":entry,"input_hex":packet.hex(),
          "output_length":n,"expected_input":observed_bytes(0,"readbuf",packet),
          "expected_output":None if ref["output"] is None else observed_bytes(1,"mutbuf",ref["output"]),
          "expected_output_hex":None if ref["output"] is None else ref["output"].hex(),
          "origin":"INDEPENDENT_EXPECTATION_NOT_ACTUAL_NATIVE_BYTES"})
        records.append(record);cases.append(case)
    rejects=host_packet_rejects(counts)
    statuses={str(i):sum(r["return_code"]==i for r in records) for i in range(4)}
    need(statuses=={"0":26,"1":6,"2":16,"3":0},"MANUAL_STATUS_POPULATION")
    need(counts["packet_attempts"]==counts["packet_returns"]==counts["reference_attempts"]==
         counts["reference_returns"]==counts["hand_oracle_checks_completed"]==48 and
         counts["host_packet_attempts"]==counts["host_packet_rejections"]==8,"EXACT_CASE_CONSTRUCTION_COUNTS")
    counts["construction_completed"]=1
    return {"schema":"hepta.guard48.finite-materialization.v1","planned_counts":EXPECTED_COUNTS,
      "counts":dict(counts),"status_counts":statuses,"source_rejections":rejects,"case_records":records,
      "workload":{"schema":"hepta.hia.agent.workload.v2",
        "foreign_buffer_exports":[{"function":ROW,"max_buffer_bytes":1184},
                                  {"function":BUDGET,"max_buffer_bytes":1184}],
        "cases":cases,"warmup_iterations":0,"repetitions":1},
      "real_708_rows_used":0,"universal_native_refinement_proved":False,
      "production_adoption_admitted":False}
