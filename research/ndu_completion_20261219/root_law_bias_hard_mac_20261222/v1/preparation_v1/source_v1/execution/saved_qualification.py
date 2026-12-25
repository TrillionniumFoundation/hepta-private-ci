"""Saved finite-fixture verification without rerunning its cost calculation or LP solver."""
from fractions import Fraction as F
import struct
from direction_certificate import certificate,zero_optimum
from exact_cost import need,number,record
from preparation_io import COUNTERS
from qualification_fixtures import vec,npy as fixture_npy
from qualify_preparation import CASES,REJECT
from saved_streams import records,finish,strict_work


def verify(gate,worker,config,result,checkpoint):
    need(config==dict(schema="hepta.hard-mac.synthetic-qualification.v1",cases=list(CASES),
         original_input_reads=0),"fixed_qualification_plan")
    cases=result["cases"]
    need(len(cases)==len(CASES),"all_finite_cases_returned")
    stream=records(worker/"CASE_RESULTS.jsonl.gz",len(CASES),checkpoint)
    for index,name in enumerate(CASES):
        row=cases[index]
        need(next(stream)==row and set(row)=={"index","name","expected","passed","rejection"}
             and row["index"]==index and row["name"]==name and row["passed"] is True
             and row["expected"]==("raises_ValueError_or_UnicodeError" if name in REJECT else "predicate_true"),
             "all_exact_case_dispositions")
        need((row["rejection"] is not None)==(name in REJECT),"synthetic_expected_rejection")
        if row["rejection"] is not None:
            need(row["rejection"]["type"] in ("ValueError","UnicodeError","UnicodeDecodeError")
                 and type(row["rejection"]["message"]) is str,"retained_qualification_negative")
    finish(stream)
    subject=gate.read_json(worker/"SUBJECT_SUMMARY.json")
    need(set(subject)=={"gradient","positive_LP","zero_LP"}
         and subject["gradient"]["value"]==[record(v) for v in vec(200)],"analytical_fixture_derivative")
    expected_gradient=dict(rows=512,edge_contexts=5120,coordinate_terms=327680,positive_prefixes=512,
        saturated_probabilities=0,saturated_pixels=0,probability_anchor_roundings=5120,
        changed_probability_anchors=0,max_probability_anchor_error=record(F(0)),
        model_calls=0,reverse_api_calls=0,exp_calls=0,log_calls=0,
        scope="Exact derivative of the declared anchored smooth reference; not q+ or machine AD.")
    need(subject["gradient"]["work"]==expected_gradient,"complete_synthetic_gradient_work")
    stream=records(worker/"SYNTHETIC_ANCHORS.jsonl.gz",5120,checkpoint)
    for index in range(512):
        for prefix in range(10):
            need(next(stream)==dict(input_index=index,identifier=index,prefix=prefix,
                saved_probability_hex=["0x1.0000000000000p-1","0x1.0000000000000p-1","0x0.0p+0"],
                normalized_pi=record(F(1,2)),anchor_hex="0x1.0000000000000p-1",
                signed_anchor_error=record(F(0))),"every_synthetic_exact_anchor")
    finish(stream)
    totals=dict.fromkeys(COUNTERS,0)
    expected_reservations,events=[],[]
    def reserve(declared):
        row=dict(index=len(expected_reservations),declared=declared,
                 complete=False,observed_before=dict(totals))
        expected_reservations.append(row)
        events.append(dict(event="reservation_before_work",**row))
        return row
    def close(row):
        row.update(complete=True,observed_after=dict(totals))
        events.append(dict(event="reservation_closed",**row))
    outer=reserve(dict(stage="finite_synthetic_qualification",cases=len(CASES),
        synthetic_gradients=1,synthetic_LPs=2,original_inputs=0))
    totals.update(NPZ_open_attempts=7,NPZ_open_returned=1,
        NPY_member_read_attempts=3,NPY_member_read_returned=1,
        NPY_uncompressed_bytes_read=3*len(fixture_npy(struct.pack("<d",0.5)))+1,
        gradient_calls_attempted=1,gradient_calls_returned=1,
        gradient_coordinate_terms_attempted=327680,gradient_coordinate_terms_returned=327680,
        probability_anchor_roundings_attempted=5120,probability_anchor_roundings_returned=5120,
        anchor_records_returned=5120)
    for name,zero in (("positive_LP",False),("zero_LP",True)):
        lp=subject[name]
        point,dual=tuple(map(number,lp["primal"])),tuple(map(number,lp["dual"]))
        proof=certificate(vec(1),vec(),vec(),vec(1 if zero else 0),F(1,16),(F(0),)*3,point,dual)
        polar=zero_optimum(vec(1),vec(),vec(),vec(1),F(1,16),dual) if zero else None
        need(lp["certificate"]==proof and lp["zero_optimum_certificate"]==polar
             and number(proof["optimal_value"])==(F(0) if zero else F(1,16))
             and lp["pivots"]==1 and lp["complete"] is True,"exact_two_synthetic_LP_certificates")
        totals["LP_calls_attempted"]+=1
        initial=reserve(dict(synthetic=zero,phase="LP_initialization_and_certificate",registered_scalar_upper=20000))
        stream=records(worker/("ZERO_PIVOTS.jsonl.gz" if zero else "POSITIVE_PIVOTS.jsonl.gz"),1,checkpoint)
        pivot=next(stream);finish(stream)
        need(pivot==lp["state"]["last_pivot"] and pivot["index"]==0 and pivot["entering"]==0
             and pivot["leaving"]==(130 if zero else 131)
             and number(pivot["step"])==(F(0) if zero else F(1))
             and pivot["objective"]==proof["optimal_value"],"analytical_fixture_pivot")
        slot=reserve(dict(synthetic=zero,phase="LP_pivot",index=0,entering=0,registered_scalar_upper=34316))
        totals["LP_pivots_reserved"]+=1;totals["LP_pivots_completed"]+=1
        close(slot)
        totals["LP_calls_returned"]+=1
        close(initial)
    close(outer)
    need(strict_work(result,totals)==expected_reservations,"complete_synthetic_registry")
    stream=records(worker/"WORK_EVENTS.jsonl.gz",len(events),checkpoint)
    for event in events:
        need(next(stream)==event,"all_synthetic_prework_events")
    finish(stream)
    need(all(result[k]==0 for k in ("original_inputs_read","new_original_cost_vectors",
        "new_original_LPs","new_models","new_endpoints")) and result["synthetic_gradient_calls"]==1
        and result["synthetic_LP_calls"]==2,"qualification_scope")
    expected_files={"START.json","WORK_EVENTS.jsonl.gz","CASE_RESULTS.jsonl.gz",
        "SYNTHETIC_ANCHORS.jsonl.gz","POSITIVE_PIVOTS.jsonl.gz","ZERO_PIVOTS.jsonl.gz",
        "SUBJECT_SUMMARY.json","RESULT.json","DRIVER_RESULT.json","MANIFEST.json"}
    need(set(gate.inventory(worker))==expected_files,"complete_qualification_output_inventory")
    return dict(finite_cases=len(CASES),expected_negative_cases=len(REJECT),checked_anchors=5120,
        checked_exact_synthetic_LP_certificates=2,parent_LP_solves=0,parent_cost_calculations=0,
        original_inputs_read=0,model_calls=0)
