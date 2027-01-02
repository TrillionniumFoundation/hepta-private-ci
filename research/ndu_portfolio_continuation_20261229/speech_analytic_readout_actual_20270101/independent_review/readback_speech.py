"""Read sealed speech RESULT/SELECTION/EVENTS without importing scientific modules."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import math
import os
from pathlib import Path

PINS={
 "RESULT.json":(96803,"4eb63840a948599b3a21c4b7487c323cb40a97ca54d00763c74a62cfc9b5fd58"),
 "SELECTION.json":(31035,"5e1270e4395a43c32a22e755e32a2e1a10b8300963852341c75ddaadb4df477a"),
 "EVENTS.jsonl":(91061,"675902f63125b1de36583b8ace317b43e168bf3a3ebf19eb1cda1042cfa19119")}
ATOL,RTOL=2e-12,2e-10


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args();root=Path(args.results);raw={};pins={}
    if not __debug__:raise ValueError("assertions must be enabled")
    for name,(size,digest) in PINS.items():
        path=root/name
        if path.is_symlink() or not path.is_file():raise ValueError("regular original required")
        raw[name]=path.read_bytes();pins[name]=identity(raw[name])
        assert pins[name]==dict(bytes=size,sha256=digest)
    result=json.loads(raw["RESULT.json"]);selection=json.loads(raw["SELECTION.json"])
    events=[json.loads(line) for line in raw["EVENTS.jsonl"].splitlines()]
    assert [x["sequence"] for x in events]==list(range(518))
    times=[x["elapsed_seconds"] for x in events]
    assert all(math.isfinite(t) and t>=0 for t in times) and times==sorted(times)
    assert result["source_freeze_sha256"]=="9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"
    assert result["selection_identity"]==pins["SELECTION.json"]
    assert result["candidates"]==selection["candidates"] and result["selected"]==selection["selected"]=="silence"
    assert selection["selected_before_any_test_forward"] and not selection["test_used_for_selection"]
    assert selection["validation_used_for_selection"]
    committed=[x for x in events if x["kind"]=="selection.committed"]
    assert len(committed)==1 and committed[0]["detail"]["identity"]==pins["SELECTION.json"]
    tests=[x["sequence"] for x in events if x["kind"]=="model.begin" and x["detail"]["split"]=="test"]
    assert committed[0]["sequence"]==436 and min(tests)==437
    counts=Counter(x["kind"] for x in events)
    assert counts==Counter({"model.begin":72,"model.end":72,"ridge.solve.begin":180,
        "ridge.solve.end":180,"ridge.fold.begin":4,"head.begin":8,
        "selection.committed":1,"run.completed":1})
    begins=[x["detail"] for x in events if x["kind"]=="model.begin"]
    ends=[x["detail"] for x in events if x["kind"]=="model.end"]
    assert begins==ends
    groups=defaultdict(list)
    for detail in begins:
        groups[(detail["phase"],detail["kind"],detail["split"])].append(detail)
    assert len(groups)==9
    assert all([x["first_row"] for x in rows]==list(range(0,64,8))
        and all(x["rows"]==8 for x in rows) for rows in groups.values())
    solves=[x["detail"] for x in events if x["kind"]=="ridge.solve.begin"]
    solved=[x["detail"] for x in events if x["kind"]=="ridge.solve.end"]
    assert [(x["ridge"],x["group"]) for x in solves]==[(x["ridge"],x["group"]) for x in solved]
    assert all(x["dimension"]==65 and x["rows"]==64 for x in solves)
    assert all(sum(x["columns"] for x in solves if x["ridge"]==r)==4096 for r in (1e-6,.001,1.,1000.))
    assert all(x["residual"]<=1e-10 for x in solved)
    work=dict(model_batches_attempted=len(begins),model_batches_completed=len(ends),
        model_forward_dense_macs_attempted=sum(x["rows"]*x["macs_per_row"] for x in begins),
        head_rows_attempted=sum(x["detail"]["rows"] for x in events if x["kind"]=="head.begin"),
        ridge_solves_attempted=len(solves),ridge_solves_completed=len(solved),
        ridge_dense_products_macs_attempted=sum(x["rows"]*x["dimension"]**2+
            x["rows"]*x["dimension"]*x["columns"]+x["dimension"]**2*x["columns"] for x in solves),
        folded_bias_dense_macs_attempted=sum(x["detail"]["rows"]*x["detail"]["columns"]
            for x in events if x["kind"]=="ridge.fold.begin"),backward_calls=0)
    work["head_dense_macs_attempted"]=work["head_rows_attempted"]*64*4096
    assert work==result["work"] and result["backward_calls"]==0
    candidates=[]
    for row in selection["candidates"]:
        item={"name":row["name"]}
        for split in ("train","validation"):
            summary=row[split];ceiling=row[split+"_ceiling"]
            assert len(summary["per_example_mse"])==64
            assert row[split+"_retained"]==(summary["speech_mean_mse"]<=ceiling+ATOL+RTOL*abs(ceiling))
            item[split]={"speech_mse":summary["speech_mean_mse"],"common_u":summary["common_ndu"]["value"],
                "ceiling":ceiling,"tolerance":ATOL+RTOL*abs(ceiling),
                "mse_minus_ceiling":summary["speech_mean_mse"]-ceiling,"retained":row[split+"_retained"]}
        assert "test" not in row
        candidates.append(item)
    assert [x["name"] for x in candidates if all(x[k]["retained"] for k in ("train","validation"))]==["silence"]
    splits={}
    for split in ("train","validation","test"):
        baseline=result["baselines"][split];original=baseline["original_summary"];silence=baseline["silence_summary"]
        final=result["final"][split]
        assert final==silence and len(final["per_example_mse"])==64
        splits[split]={"original_speech_mse":original["speech_mean_mse"],"final_speech_mse":final["speech_mean_mse"],
            "original_common_u":original["common_ndu"]["value"],"final_common_u":final["common_ndu"]["value"],
            "speech_mse_reduction":original["speech_mean_mse"]-final["speech_mean_mse"],
            "common_u_increase":final["common_ndu"]["value"]-original["common_ndu"]["value"],
            "final_full_summary_equals_silence":True}
    before=result["before_parameter_identities"];after=result["after_parameter_identities"]
    assert set(before)==set(after) and len(before)==44
    changed=sorted(k for k in before if before[k]!=after[k])
    assert changed==result["changed_parameter_names"]==["speech.decoder.2.bias","speech.decoder.2.weight"]
    assert result["final_in_memory_parameter_identities"]==after
    assert result["actual_candidate_accepted"] and not result["candidate_rejected_and_rolled_back"]
    assert not result["speech_development_mse_below_silence"] and not result["production_adoption_authorized"]
    assert not result["speech_perceptual_or_semantic_quality_tested"]
    assert all(v==0 for v in result["folded_head_forward_max_errors"].values())
    assert {name:identity((root/name).read_bytes()) for name in PINS}==pins
    report={"schema":"hepta.speech-readout-independent-readback.v1","passed":True,
        "originals":pins,"source_freeze_sha256":result["source_freeze_sha256"],
        "selected":"silence","actual_accepted":True,"rollback":False,"non_silent_quality_gain_demonstrated":False,
        "selection_sequence":436,"first_test_sequence":437,"event_count":518,"event_counts":dict(counts),
        "work_recomputed_from_events":work,"cost_scope":result["cost_scope"],
        "candidates":candidates,"splits":splits,"changed_parameter_names":changed,
        "model_batch_groups":[dict(phase=k[0],kind=k[1],split=k[2],batches=len(v)) for k,v in groups.items()],
        "new_model_calls":0,"new_fit_calls":0,"new_inverse_solves":0,"private_checkpoint_not_read":True}
    body=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with open(args.output,"xb") as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"report":identity(body),"passed":True,"new_model_calls":0,"new_inverse_solves":0}))


if __name__=="__main__":
    main()

