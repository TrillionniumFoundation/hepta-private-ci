"""Root arithmetic review of stored window edits; no model or oracle imports."""
import argparse
import ast
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import struct
import time
import uuid
import zipfile

NEW_ZIP_SHA = "b9977043ac7f0b3837b2df2e820f7a29494b4258c3b561834fd407d94fa0fc6d"
NEW_RESULT_SHA = "32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5"
OLD_RESULT_SHA = "7a5cfcec4b5c56e244423df2392984fb86806a86dce3df8de33e6a1ebc1e671f"

def f(value):
    return Fraction.from_float(value)

def bits(values):
    return struct.pack("<"+"d"*len(values), *values)

def bounds(point, name):
    value, error = f(point["outputs"][name]), f(point["absolute_error_upper"][name])
    assert 0 <= error <= Fraction("1e-12")
    return value-error, value+error

def loss(forward, target):
    q = forward["contexts"][1]["renewal"]
    assert bits(forward["prediction"]) == bits([q["outputs"]["m"], q["outputs"]["j"]])
    low = high = nominal = Fraction(0)
    for key, goal in zip(("m","j"), target):
        left,right = bounds(q,key)
        left,right = left-f(goal),right-f(goal)
        low += (Fraction(0) if left<=0<=right else min(left**2,right**2))/2
        high += max(left**2,right**2)/2
        nominal += (f(q["outputs"][key])-f(goal))**2/2
    return low,high,nominal

def npy20(raw):
    stream = io.BytesIO(raw)
    assert stream.read(6) == b"\x93NUMPY" and stream.read(2) == b"\x01\x00"
    length = struct.unpack("<H",stream.read(2))[0]
    header = ast.literal_eval(stream.read(length).decode("ascii"))
    assert header == {"descr":"<f8","fortran_order":False,"shape":(2,10)}
    payload = stream.read()
    assert len(payload)==160
    return struct.unpack("<20d",payload),payload

def review(archive, original, output):
    started=time.perf_counter()
    raw=Path(archive).read_bytes()
    oldraw=Path(original).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==NEW_ZIP_SHA
    assert hashlib.sha256(oldraw).hexdigest()==OLD_RESULT_SHA
    old=json.loads(oldraw)
    checks={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        result_raw=z.read("results/RESULTS.json")
        assert hashlib.sha256(result_raw).hexdigest()==NEW_RESULT_SHA
        r=json.loads(result_raw)
        assert r["accepted"] and r["decision"]=="adopt_candidate" and all(r["checks"].values())
        assert len(r["checks"])==13
        checks["frozen_actual_result_identity"]=True
        adopted,adopted_bits=npy20(z.read("results/ADOPTED_PARAMETERS.npy"))
        proposed,proposed_bits=npy20(z.read("results/edit/PROPOSED_PARAMETERS.npy"))
        original_values=[value for row in r["parameters"] for value in row]
        assert proposed_bits==adopted_bits==bits([v for row in r["adopted_parameters"] for v in row])
        assert adopted_bits[:-8]==bits(original_values)[:-8]
        assert adopted[-1]==r["proposal"]["h"]
        checks["actual_f64_fields_and_other_nineteen_parameters"]=True
        for item in r["raw_artifacts"]:
            value=z.read("results/"+item["path"])
            assert len(value)==item["bytes"] and hashlib.sha256(value).hexdigest()==item["sha256"]
        checks["declared_artifact_bytes"]=True
        oracles=[json.loads(line) for line in z.read("results/ORACLE_CALLS.jsonl").splitlines()]
        forwards=[json.loads(line) for line in z.read("results/FORWARD_CALLS.jsonl").splitlines()]
        for records,count in ((oracles,49),(forwards,10)):
            begun=[row["call_id"] for row in records if row["status"]=="started"]
            ended=[row["call_id"] for row in records if row["status"]=="completed"]
            assert begun==ended==list(range(1,count+1))
            assert len(records)==2*count
        assert r["recorded_calls"]["oracle_attempts"]==49
        assert r["recorded_calls"]["forward_attempts"]==10
        assert r["recorded_calls"]["old_gradient_panels"]==0
        assert r["counts"]==dict(forward=10,financial=21,interval_terms=296,edit=29,counterexample=0)
        assert r["elapsed_seconds"]<=90
        checks["call_logs_and_frozen_budget"]=True
        interval_components=0
        for row in oracles:
            if row["status"]!="completed":
                continue
            q=row["result"]
            assert q["status"]=="accepted" and len(q["outputs"])==14
            for name,interval in q["enclosures"].items():
                lo,hi=(Fraction(t.strip()) for t in interval.strip("[]").split(","))
                lower,upper=bounds(q,name)
                assert lower<=lo<=hi<=upper
                interval_components+=1
            assert q["outputs"]["m_T"]==q["outputs"]["j"]
            x0,a,mu,sigma,h,T=map(Fraction,q["parameters"])
            assert min(x0,a,sigma,h)>0
            active=[];k=0
            while k*h<T:
                active.append(k);k+=1
            assert q["active_indices"]==active and q["omitted_tail"]=="0"
        checks["returned_error_bounds_cover_saved_enclosures"]=True
        goal=f(r["explicit_target"])
        terminal=r["baseline_after"]["contexts"][1]["renewal"]
        lo,hi=bounds(terminal,"m")
        residual=max(abs(lo-goal),abs(hi-goal))
        beta=f(r["proposal"]["density_lower_bound"])
        assert beta>0 and residual<=Fraction("1e-10") and residual/beta<=Fraction("1e-8")
        assert residual==Fraction(r["stored_numeric_recheck"]["target_residual_fraction"])
        assert residual/beta==Fraction(r["stored_numeric_recheck"]["root_error_fraction"])
        assert residual<=f(r["stored_numeric_recheck"]["target_residual_upper"])
        assert residual/beta<=f(r["stored_numeric_recheck"]["root_error_upper"])
        checks["stored_target_and_parameter_error_arithmetic"]=True
        controls=[]
        mean_before=mean_after=Fraction(0)
        for i,(before,after,target) in enumerate(zip(r["controls_before"],r["controls_after"],r["control_targets"])):
            bl,bh,bn=loss(before,target);al,ah,an=loss(after,target)
            saved=r["task_guard"]["rows"][i]
            assert [str(bl),str(bh)]==saved["before_loss_interval"]
            assert [str(al),str(ah)]==saved["after_loss_interval"]
            assert ah<bl
            assert bits(before["outputs"][0])==bits(after["outputs"][0])
            keep=(0,1,2,3,5)
            assert bits([before["contexts"][1]["parameters"][k] for k in keep])==bits([after["contexts"][1]["parameters"][k] for k in keep])
            controls.append(dict(index=i,loss_change_upper_exact=str(ah-bl)))
            mean_before+=bn/4;mean_after+=an/4
        assert len(controls)==4 and mean_after<mean_before
        checks["four_known_task_losses_strictly_improved"]=True
        old_changes=[]
        for row in old["four_input_panel"]:
            bl,bh,_=loss(row["before"],row["target"])
            al,ah,_=loss(row["after"],row["target"])
            assert al>bh
            old_changes.append(str(al-bh))
        checks["original_adverse_candidate_strictly_rejected"]=True
    report=dict(schema="hepta.hcsn.window-task-edit.root-arithmetic-review.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        new_archive_sha256=NEW_ZIP_SHA,new_result_sha256=NEW_RESULT_SHA,
        original_result_sha256=OLD_RESULT_SHA,checks=checks,all_checks_pass=all(checks.values()),
        saved_oracle_points_checked=49,saved_interval_components_checked=interval_components,
        oracle_calls=0,financial_calls=0,model_calls=0,optimization_calls=0,new_data=0,
        controls=controls,legacy_loss_increase_lower_exact=old_changes,
        known_control_nominal_mean_before_exact=str(mean_before),
        known_control_nominal_mean_after_exact=str(mean_after),
        nominal_relative_mean_improvement=float((mean_before-mean_after)/mean_before),
        elapsed_seconds=time.perf_counter()-started,
        scope="Arithmetic and byte review of stored observations. Does not rederive interval algorithms, financial forward error bounds, independent source execution, or unseen-task retention.")
    destination=Path(output)
    with destination.open("x") as handle:
        handle.write(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report,separators=(",",":"),allow_nan=False))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--original-result",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    review(args.archive,args.original_result,args.output)
