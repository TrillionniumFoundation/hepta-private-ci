"""Read c767 output only. No candidate import, inverse, model or replay."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

RESULT_SHA="b0df885406bcf9cc776b3d53283a1c4e3e42a32061d175833e8cc2d34f0f2bfa"


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def ratio(raw):
    return F(int(raw["numerator"]),int(raw["denominator"]))


def fraction_json(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator)}


def main():
    parser=argparse.ArgumentParser()
    for key in ("candidate-root","historical-reference","rigorous-reference","output"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args();root=Path(args.candidate_root)
    raw=(root/"actual_v2_c7674a2d"/"RESULT.json").read_bytes()
    assert identity(raw)=={"bytes":234308,"sha256":RESULT_SHA}
    report=json.loads(raw)
    assert report["passed"] is True and report["fatal"] is None
    assert report["source_before"]==report["source_after"]
    assert report["reference_before"]==report["reference_after"]
    assert report["unfinished_root_attempts"]==0
    for name,pin in report["source_after"].items():
        assert identity((root/name).read_bytes())=={k:pin[k] for k in ("bytes","sha256")}
    strict_raw=Path(args.rigorous_reference).read_bytes()
    old_raw=Path(args.historical_reference).read_bytes()
    assert identity(strict_raw)==report["reference_before"]["rigorous_reference"]
    assert identity(old_raw)==report["reference_before"]["historical_reference"]
    strict,old=json.loads(strict_raw),json.loads(old_raw)
    work_rows=[r["work"] for r in report["scalar_cases"]+report["interface_rejections"]]
    assert {key:sum(r[key] for r in work_rows) for key in report["work"]}==report["work"]
    assert tuple(report["work"][k] for k in ("root_attempts","accepted_roots","rejected_roots"))==(15,13,2)
    nodes=[];historical=[];counterexamples=[];declines=[]
    old_by_name={r["name"]:r for r in old["scalar_cases"]}
    for row in report["scalar_cases"]:
        assert row["passed"] is True
        if row["kind"]=="expected_numerical_decline":
            assert row["error_type"]=="NumericalBound" and row["numerically_declined"] is True
            assert "actual" not in row and row["work_at_error"]==row["work"]
            assert row["work"]["root_attempts"]==row["work"]["rejected_roots"]==1
            assert row["work"]["accepted_roots"]==0
            assert row["reason"]=="proposal_stalled_without_certificate"
            declines.append({"name":row["name"],"reason":row["reason"],
                "guard_reasons":[g["reason"] for g in row["guard_decisions"]],"work":row["work"]})
            continue
        a=row["actual"]
        if "backward_path" in a:
            nodes.extend(node for step in a["backward_path"] for node in step["nodes"])
            assert a["upstream_rounding_error_propagation_certified"] is False
            assert a["certificate_scope"]=="each_node_for_its_given_F64_inputs_only"
        else:
            nodes.append(a)
        if row["kind"]=="historical":
            reference=old_by_name[row["name"]]
            assert row["fixture"]==reference["fixture"]
            forward=abs(F.from_float(a["value"])-F(reference["reference_value"]))
            errors=[abs(F(c["central_jvp"])-F.from_float(a["jvp"])) for c in reference["central_differences"]]
            assert len(errors)==8 and forward<F("2e-14")
            assert min(errors[-3:])<F("2e-11")*(1+abs(F.from_float(a["jvp"])))
            assert min(errors[-3:])<errors[0]/500
            assert all(errors[i]>10*errors[i+1] for i in range(4))
            historical.append({"name":row["name"],"value":a["value"],"jvp":a["jvp"],
                "forward_error":fraction_json(forward),"last_three_min_error":fraction_json(min(errors[-3:])),
                "central_differences_rechecked":8,"new_reference_inverse_solves":0})
        else:
            assert row["kind"]=="rigorous"
            if row["name"]=="v1_probability_underflow":
                reference=strict["underflow"];derivative="beta_jvp_enclosure"
                assert ratio(a["exact_moments"]["variance"])==ratio(reference["exact_variance"])
                assert a["diagnostic_probability_underflow_indices"]==[1]
            else:
                power=int(row["name"].removeprefix("v1_profile_cancellation_2power"))
                reference=next(x for x in strict["large_profile"] if x["L_power"]==power)
                derivative="rho_jvp_enclosure"
            checks={}
            for field,key,box,factor in (("value","value_enclosure","root_interval",F(1,2**45)),
                ("jvp",derivative,"jvp_interval",F(1,2**42))):
                lo,hi=ratio(reference[key]["lower"]),ratio(reference[key]["upper"])
                x=F.from_float(a[field]);distance=max(abs(x-lo),abs(x-hi))
                assert distance<=factor*(1+abs(x))
                c=a["certificate"][box]
                assert max(lo,F(c["lower"]))<=min(hi,F(c["upper"]))
                checks[field]={"point":a[field],"independent_reference_error_upper":fraction_json(distance),
                    "certificate_error_upper":a["certificate"][field+"_error_upper"],
                    "frozen_tolerance_lower":a["certificate"][field+"_tolerance_lower"]}
            counterexamples.append({"name":row["name"],"checks":checks})
    assert len(nodes)==13 and len(historical)==5 and len(counterexamples)==3 and len(declines)==2
    for a in nodes:
        c=a["certificate"]
        assert c["accepted"] and a["interval_certified"] and a["diagnostics_are_not_computation_inputs"]
        assert F(c["denominator_interval"]["lower"])>0 and F(c["root_interval"]["upper"])<=0
        for field,box,factor in (("value","root_interval",F(1,2**45)),("jvp","jvp_interval",F(1,2**42))):
            lo,hi=F(c[box]["lower"]),F(c[box]["upper"]);point=F.from_float(a[field])
            assert lo<=hi
            assert max(abs(point-lo),abs(point-hi))<=F(c[field+"_error_upper"])<=F(c[field+"_tolerance_lower"])<=factor*(1+abs(point))
    assert len(report["interface_rejections"])==9
    assert all(r["passed"] and r["rejected"] and r["work"]["root_attempts"]==0 for r in report["interface_rejections"])
    result={"schema":"hepta.jvp-v2-independent-actual-readback.v1","passed":True,
        "result_identity":identity(raw),"certificate_nodes_rechecked":len(nodes),
        "historical":historical,"counterexamples":counterexamples,"numerical_declines":declines,
        "work_reconciled":report["work"],"interface_rejections":9,
        "new_inverse_solves":0,"new_model_calls":0,"candidate_modules_imported":False,
        "whole_chain_certificate_claimed":False}
    body=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with Path(args.output).open("xb") as stream:stream.write(body)
    print(json.dumps({"passed":True,"identity":identity(body),"new_inverse_solves":0,
        "certificate_nodes_rechecked":13,"central_differences_rechecked":40},sort_keys=True))


if __name__=="__main__":
    main()

