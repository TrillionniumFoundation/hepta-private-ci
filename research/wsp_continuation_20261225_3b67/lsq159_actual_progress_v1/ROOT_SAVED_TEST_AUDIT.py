"""Audit saved LS159 TEST reports without models, PMFs, training or sampling."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

PINS = {
    "RESULT.json": (2574, "70bae9ce6fce5ca75b5edb048b091562aca668e7214cc91ed15047e057301e15"),
    "ENTRY_RECEIPT.json": (1284, "edc6c0646fdedc731ae910bee3fd7702ca1d3201cd47ad631a824936549ef755"),
    "PRIMARY_ENDPOINTS.json": (3309, "a4ddb184d18fa5ed52c46bbb348b84235b1d4052c9913c36e3e894458ab26e35"),
    "EMPIRICAL_MIXTURE_METRICS.json": (10406, "4ade6e527e03e83c0f3a73cab22562f06e9e75b53536214da3893ccdcbe960e4"),
    "PAIRED_STATISTICS.json": (18329, "f8d2e0933b5f7039702b26ae800e6a87f13ba2cb827d567b7bfd2c1425c8b645"),
}
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def wire(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def key(row):
    return tuple(row[x] for x in ("law","cohort","candidate","parent"))
def main():
    a=argparse.ArgumentParser();a.add_argument("--source",required=True);a.add_argument("--output",required=True)
    args=a.parse_args()
    source=Path(args.source);out=Path(args.output)
    if out.exists():raise ValueError("fresh audit output required")
    docs={};raws={}
    for name,(n,h) in PINS.items():
        raw=(source/name).read_bytes()
        assert pin(raw)=={"bytes":n,"sha256":h},name
        raws[name]=raw;docs[name]=json.loads(raw)
    execution=docs["RESULT.json"];entry=docs["ENTRY_RECEIPT.json"]
    paired=docs["PAIRED_STATISTICS.json"];primary=docs["PRIMARY_ENDPOINTS.json"]
    empirical=docs["EMPIRICAL_MIXTURE_METRICS.json"]
    assert execution["completed"] is True and execution["phase"]=="test"
    assert execution["original_inputs_and_outputs_rechecked"] is True
    assert entry["exit_code_before_receipt"]==0 and entry["failure"] is None
    assert entry["source_request_postcheck_completed"] is True
    assert execution["evidence"]["test_pairs"]==1024
    assert execution["evidence"]["test_worlds"]==2048
    assert execution["evidence"]["conditional_PMFs_requested"]==16384
    assert paired["binding_sha256"]==hashlib.sha256(wire(paired["binding"])).hexdigest()
    assert paired["pairs"]==1024 and paired["input_records"]==2048
    assert paired["interval_coordinates"]==paired["binding"]["family_size"]==15150
    assert paired["counts"]=={"iid":1024,"ood":1024,"pooled":1024}
    assert paired["binding"]["actual_pair_square_includes_cross_term"] is True
    assert paired["binding"]["confidence_failure_alpha"]=="1/20"
    assert paired["binding"]["log_upper"]=="14"
    assert len(paired["summaries"])==30 and len({key(x) for x in paired["summaries"]})==30
    expected_groups={(law,cohort,candidate,parent)
        for law in ("learned","independent") for cohort in ("iid","ood","pooled")
        for candidate,parent in (("spectral_lsq159","e6"),("spectral_lsq159","zero159"),
                                 ("adam_lsq159","e6"),("adam_lsq159","zero159"),
                                 ("spectral_lsq159","adam_lsq159"))}
    assert set(map(key,paired["summaries"]))==expected_groups
    for row in paired["summaries"]:
        q={k:Q(v) for k,v in row["lower_bounds"].items()}
        assert set(q)=={"mean","risk","calls","J"}
        passed=all(q[k]>=0 for k in ("mean","risk","calls")) and q["J"]>0
        assert row["finite_sample_inequalities_pass"] is passed
        assert row["independent_observations"]==1024
    summary={key(x):x for x in paired["summaries"]}
    assert len(primary["rows"])==6
    expected_primary={(law,"pooled","spectral_lsq159",parent)
                      for law in ("learned","independent")
                      for parent in ("e6","zero159","adam_lsq159")}
    assert set(map(key,primary["rows"]))==expected_primary
    assert all(summary[key(x)]==x for x in primary["rows"])
    assert primary["all_six_finite_sample_gates_pass"] is all(
        x["finite_sample_inequalities_pass"] for x in primary["rows"])
    assert len(empirical["rows"])==24
    em={(x["law"],x["cohort"],x["policy"]):x for x in empirical["rows"]}
    assert len(em)==24
    assert empirical["not_population_confidence_intervals"] is True
    assert empirical["pooled_confidence_sample_size_remains_number_of_pairs"]==1024
    empirical_rows=[];diffs=[]
    for law in ("learned","independent"):
        for cohort in ("iid","ood","pooled"):
            parent=em[(law,cohort,"e6")]
            zero=em[(law,cohort,"zero159")]
            assert zero["intervals"]==em[(law,cohort,"spectral_lsq159")]["intervals"]
            assert zero["intervals"]==em[(law,cohort,"adam_lsq159")]["intervals"]
            for policy in ("e6","zero159","spectral_lsq159","adam_lsq159"):
                row=em[(law,cohort,policy)]
                iv={k:tuple(map(Q,v)) for k,v in row["intervals"].items()}
                assert all(lo<=hi for lo,hi in iv.values())
                assert row["world_PMF_components"]==(2048 if cohort=="pooled" else 1024)
                empirical_rows.append({"law":law,"cohort":cohort,"policy":policy,
                    "midpoint_display_only":{k:float((lo+hi)/2) for k,(lo,hi) in iv.items()},
                    "exact_intervals":row["intervals"]})
            record={"law":law,"cohort":cohort,"candidate":"zero159 = selected direct = selected Adam"}
            for metric in ("mean","risk","calls","J"):
                old=tuple(map(Q,parent["intervals"][metric]))
                new=tuple(map(Q,zero["intervals"][metric]))
                # Positive means better for all four reported directions.
                lo,hi=(new[0]-old[1],new[1]-old[0]) if metric in ("mean","J") else (
                    old[0]-new[1],old[1]-new[0])
                record[metric]={"benefit_interval":[str(lo),str(hi)],
                    "midpoint_display_only":float((lo+hi)/2),
                    "empirical_direction":"better" if lo>0 else "worse" if hi<0 else "unresolved"}
            diffs.append(record)
    for name,raw in raws.items():assert (source/name).read_bytes()==raw
    result={"schema":"hepta.wsp.root-saved-lsq159-test-audit.v1","passed":True,
        "input_files":{k:pin(v) for k,v in raws.items()},
        "all_inputs_unchanged":True,"all_30_gate_reconstructions_match":True,
        "primary_rows_match_exact_saved_summaries":True,
        "failed_comparisons":sum(not x["finite_sample_inequalities_pass"] for x in paired["summaries"]),
        "failed_primary":sum(not x["finite_sample_inequalities_pass"] for x in primary["rows"]),
        "empirical_rows":empirical_rows,"empirical_candidate_benefits":diffs,
        "new_model_forwards":0,"new_PMFS":0,"new_worlds":0,"new_sampling":0,"new_training":0,
        "confidence_interval_recomputation":False,
        "scope":"Saved pin, inventory, gate arithmetic and descriptive interval audit; not an independent rerun of the 15150-coordinate statistical engine or a new population guarantee.",
        "production_adoption":False}
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with out.open("xb") as f:f.write(raw)
    print(json.dumps({"passed":True,"result":pin(raw),"failed_primary":6,"new_PMFS":0}))
if __name__=="__main__":main()
