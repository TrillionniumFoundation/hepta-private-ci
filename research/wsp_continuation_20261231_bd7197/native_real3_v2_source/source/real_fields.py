"""Three frozen real fields: original TRAIN-domain packets, never model scores.
Construction and all exact arithmetic run only under the separately admitted owner.
The original archive adapter parses existing TRAIN labels, but none are consumed
by this module, no heldout is opened, and no outcome chooses the three fields.
"""
import json
import struct
from fractions import Fraction
from qualification_common import need, wire, sha
from saved_inputs import bounded_io as B
from saved_inputs import input_adapter as A
from saved_inputs import primary12_algebra as D
from packet_original379 import bind_packet
from reference_original379 import complete_reference, INPUT_BYTES, OUTPUT_BYTES

ENTRY = "guard379_field_u2432_v1"
NAMES = ("DIRECT", "BP", "SELECTED")
FIELDS = {
 "DIRECT":"94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf",
 "BP":"45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6",
 "SELECTED":"7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b",
}
FUNCTIONS = (ENTRY,)*3
EXPECTED_COUNTS = {
 "original_stage_archive_adaptations":1, "HCSN_representation_adaptations":1,
 "original379_domain_derivations":1, "packet_binder_calls":3,
 "complete_reference_calls":3, "reference_checkpoints":53250,
 "fresh_qualification_VM_cases":6, "fresh_qualification_native_calls":6,
 "fresh_guard_compiles":2, "staged_guard_native_calls":3,
 "parameter_page_native_calls":6, "parameter_transition_native_calls":9,
 "total_native_calls":24, "new_model_score_calls":0,
 "new_optimization_or_RNE_calls":0, "production_adoptions":0,
}

def hex_wire(value):
    if type(value) is Fraction:
        return {"numerator_hex":format(value.numerator,"x"),
                "denominator_hex":format(value.denominator,"x")}
    if type(value) is dict:
        return {k:hex_wire(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [hex_wire(x) for x in value]
    need(value is None or type(value) in (str,int,bool), "EXACT_DOMAIN_WIRE_TYPES")
    return value

def descriptor(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}

def check_observation(row, record):
    need(type(row) is dict and row.get("status")=="returned" and
         type(row.get("values")) is list and len(row["values"])==1 and
         type(row["values"][0]) is int and row["values"][0]==0, "REAL_GUARD_STATUS_ZERO")
    buffers=row.get("buffers")
    need(type(buffers) is list and len(buffers)==2, "BOTH_FULL_BUFFER_OBSERVATIONS")
    by={}
    for item in buffers:
        need(type(item) is dict and type(item.get("argument")) is int and
             item["argument"] not in by and type(item.get("byte_length")) is int and
             type(item.get("sha256")) is str and len(item["sha256"])==64 and
             all(c in "0123456789abcdef" for c in item["sha256"]),
             "CANONICAL_BUFFER_OBSERVATION")
        by[item["argument"]]=item
    for shape, expected in zip(record["buffer_shape"],(record["input"],record["expected_output"])):
        item=by.get(shape["argument"])
        need(item is not None and all(item.get(k)==v for k,v in shape.items()) and
             item["sha256"]==expected["sha256"], "COMPLETE_ORIGINAL_BUFFER_HASH_EQUALITY")
    return {"status":0,"immutable_input_hash_checks":1,
            "independent_full_output_hash_checks":1,
            "expected_math_pass":record["math_pass"]}

def build_once(b):
    counts=b.construction_counts
    need(not counts, "NO_REPEAT_REAL_INPUT_CONSTRUCTION")
    B.COUNTS.clear(); B.WORK_DEADLINE=b.deadline_ns/1e9
    counts["original_stage_archive_adaptations"]=1
    saved=A.archive_inputs(b.input_bytes("stage_a"))
    counts["HCSN_representation_adaptations"]=1
    original=A.representation_inputs(saved,"hcsn")
    current,parent=original["current_raw"],original["parent_raw"]
    need(sha(current)==A.CURRENT["hcsn"] and sha(parent)==A.PARENT["hcsn"],
         "SAME_ORIGINAL_CURRENT_AND_PARENT")
    counts["original379_domain_derivations"]=1
    domain=D.derive_primary12(current,parent,original["rms"],original["protected_rows"])
    # Keep the canonical raw q words from the original NPY; never round a Fraction.
    qraw=B.npy_payload(saved["data"]["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    fit=saved["fit"]["probes"]["hcsn"]
    rmsraw=struct.pack("<48d",*map(float,fit["rms"]))
    margins=saved["old"]["probes"]["hcsn"]["required_margins"]
    chunks=[]
    for ordinal,item in enumerate(original["protected_rows"]):
        b.due()
        index=item["original_index"]
        old=saved["train"][index]["features"]["hcsn"]
        chunks.append(struct.pack("<24d",*map(float,old))+
                      qraw[192*index:192*(index+1)]+
                      struct.pack("<d",float(margins[ordinal])))
    protected_raw=b"".join(chunks)
    need(len(protected_raw)==138768 and len(rmsraw)==384, "EXACT_ORIGINAL_RAW_FIELD_EXTENTS")
    domain_wire=hex_wire(domain);meta=hex_wire(original["protected_rows"])
    shared={
      "current":b.write_bytes("real_inputs/CURRENT.f32le",current),
      "parent":b.write_bytes("real_inputs/ORIGINAL_PARENT.f32le",parent),
      "protected_raw":b.write_bytes("real_inputs/ORIGINAL354_F64.raw",protected_raw),
      "rms_raw":b.write_bytes("real_inputs/ORIGINAL_RMS_F64.raw",rmsraw),
      "domain":b.write_json("real_inputs/ORIGINAL379_DOMAIN.hex.json",domain_wire),
      "protected_metadata":b.write_json("real_inputs/ORIGINAL354_METADATA.hex.json",meta)}
    cases=[];records=[];packets={};outputs={};candidates={}
    counts.update(packet_binder_calls=0,complete_reference_calls=0,reference_checkpoints=0)
    def reference_checkpoint():
        counts["reference_checkpoints"]+=1
        b.due()
    for name in NAMES:
        candidate=b.input_bytes(name)
        need(len(candidate)==384 and sha(candidate)==FIELDS[name], "PREDECLARED_REAL_F32_BYTES")
        b.record({"event":"REAL_PACKET_BIND_INTENT","field":name,
                  "candidate_sha256":FIELDS[name],"new_score_calls":0})
        counts["packet_binder_calls"]+=1
        bound=bind_packet(domain_wire,meta,protected_raw,hex_wire(original["rms"]),rmsraw,
                          candidate,current,parent,b.due)
        packet=bound.pop("packet")
        need(len(packet)==INPUT_BYTES and bound["all379_row_forms_equal"] is True,
             "COMPLETE_ORIGINAL_DOMAIN_RAW_BINDING")
        counts["complete_reference_calls"]+=1
        reference=complete_reference(packet,reference_checkpoint)
        expected=reference.pop("output_bytes")
        need(reference["core_status"]==0 and reference["completed"] is True and
             len(expected)==OUTPUT_BYTES,"FULL_REAL_INDEPENDENT_REFERENCE")
        idir="real_cases/"+name+"/"
        inref=b.write_bytes(idir+"INPUT.raw",packet)
        outref=b.write_bytes(idir+"EXPECTED_OUTPUT.raw",expected)
        bref=b.write_json(idir+"BINDING.json",bound)
        rref=b.write_json(idir+"REFERENCE.json",reference)
        cdesc=b.write_bytes(idir+"CANDIDATE.f32le",candidate)
        shape=[{"argument":0,"kind":"readbuf","byte_length":INPUT_BYTES},
               {"argument":1,"kind":"mutbuf","byte_length":OUTPUT_BYTES}]
        expected_observation={"status":"returned","values":[0],"buffers":[
          {**shape[0],"sha256":sha(packet)},{**shape[1],"sha256":sha(expected)}]}
        cases.append({"function":ENTRY,"arguments":[{"bytes_hex":packet.hex()},
                       {"byte_length":OUTPUT_BYTES,"fill_byte":165}],
                       "expected":expected_observation})
        records.append({"index":len(records),"id":name,"function":ENTRY,
          "input_descriptor":inref,"independent_output":outref,
          "expected_buffers":expected_observation["buffers"],"consume_mathematical_output":True,
          "input":inref,"expected_output":outref,
          "candidate":cdesc,"binding":bref,"reference":rref,"buffer_shape":shape,
          "expected_status":0,"independent_full_output":True,
          "unsupported_output_discard":False,"math_pass":reference["math_pass"]})
        packets[name]=packet;outputs[name]=expected;candidates[name]=candidate
        b.record({"event":"REAL_PACKET_REFERENCE_RETURN","field":name,
                  "input":inref,"expected_output":outref,
                  "math_pass":reference["math_pass"],"new_score_calls":0})
    need(counts["packet_binder_calls"]==counts["complete_reference_calls"]==3 and
         counts["reference_checkpoints"]==53250,"THREE_REAL_REFERENCES_ONLY")
    counts["original_adapter_counts"]=dict(B.COUNTS)
    b.write_json("real_inputs/PROVENANCE_AND_COUNTS.json",{
      "schema":"hepta.original379-real3.input-provenance.v1",
      "source_inputs":b.input_bindings,"shared":shared,"cases":records,
      "construction_counts":counts,"same_stage_a_for_features_margin_RMS_parent_current":True,
      "parent_old48_allowed_to_differ_from_current":True,
      "TRAIN_labels_parsed_by_original_adapter":True,
      "TRAIN_labels_used_by_guard_or_selection":False,"heldout_read":False,
      "original_F64_conversion_path_reused":True,"existing_F32_words_rounded":False,
      "actual_backend_inference_proved":False})
    b.real={"current":current,"parent":parent,"candidates":candidates,
            "packets":packets,"outputs":outputs,"records":records,"shared":shared}
    summary=b.write_json("REAL_CASES.json",records)
    workload={"schema":"hepta.hia.agent.workload.v2",
      "foreign_buffer_exports":[{"function":ENTRY,"max_buffer_bytes":OUTPUT_BYTES}],
      "cases":cases,"warmup_iterations":0,"repetitions":1}
    return workload,records,summary
