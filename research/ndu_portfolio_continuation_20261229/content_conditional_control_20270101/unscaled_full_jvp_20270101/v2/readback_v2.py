"""Read saved endpoint arithmetic only; no candidate imports or inverse solves."""
from fractions import Fraction as F
from pathlib import Path
import argparse, hashlib, json

def fetch(path, sha):
    raw=Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sha
    return json.loads(raw),dict(path=str(path),bytes=len(raw),sha256=sha)

def rat(x):
    return F(int(x["numerator"]),int(x["denominator"]))

def main():
    p=argparse.ArgumentParser()
    for k in ("result","strict","static","output"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    r,ri=fetch(a.result,"b0df885406bcf9cc776b3d53283a1c4e3e42a32061d175833e8cc2d34f0f2bfa")
    s,si=fetch(a.strict,"da75da4e5ea98d04b1d780eee71c9caf24c954220eab762e97965ac722f15a6b")
    t,ti=fetch(a.static,"18dd5a47cb026efc9e7d68f3e276bec3af049010918888ff12ef30c0b171f7f7")
    assert r["passed"] and r["fatal"] is None and r["unfinished_root_attempts"]==0
    assert r["source_freeze_sha256"]==t["source_freeze_sha256"]=="c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831"
    assert r["source_before"]==r["source_after"]
    assert r["reference_before"]==r["reference_after"]
    assert all(r["source_before"][n]=={k:v[k] for k in ("bytes","sha256")} for n,v in t["source_files"].items())
    assert all(r[k]==0 for k in ("model_calls","native_calls","torch_calls","owner_calls","hia_calls","new_reference_inverse_solves"))
    assert r["historical_180_roots_not_rerun"] and not r["whole_recursive_chain_certificate_claimed"]
    nodes=[]
    for row in r["scalar_cases"]:
        if "actual" not in row: continue
        x=row["actual"]
        if "backward_path" in x:
            assert x["certificate_scope"]=="each_node_for_its_given_F64_inputs_only"
            assert not x["upstream_rounding_error_propagation_certified"]
            assert x["whole_chain_reference_is_finite_diagnostic_only"]
            nodes.extend(n for stage in x["backward_path"] for n in stage["nodes"])
        else: nodes.append(x)
    assert len(nodes)==13
    for n in nodes:
        c=n["certificate"]
        assert c["accepted"] and n["interval_certified"]
        assert F(c["root_interval"]["upper"])<=0<F(c["denominator_interval"]["lower"])
        for out,box,err,tol,k in (("value","root_interval","value_error_upper","value_tolerance_lower",45),("jvp","jvp_interval","jvp_error_upper","jvp_tolerance_lower",42)):
            x=F.from_float(n[out]);lo,hi=F(c[box]["lower"]),F(c[box]["upper"])
            assert lo<=hi and max(abs(x-lo),abs(x-hi))<=F(c[err])<=F(c[tol])<=F(1,2**k)*(1+abs(x))
    checked=[]
    rows=[v for v in r["scalar_cases"] if v["kind"]=="rigorous"]
    assert len(rows)==3
    for i,row in enumerate(rows):
        ref=s["large_profile"][i] if i<2 else s["underflow"]
        values={}
        for out,key,box,k in (("value","value_enclosure","root_interval",45),("jvp","rho_jvp_enclosure" if i<2 else "beta_jvp_enclosure","jvp_interval",42)):
            x=F.from_float(row["actual"][out]);lo,hi=rat(ref[key]["lower"]),rat(ref[key]["upper"])
            c=row["actual"]["certificate"][box];cl,ch=F(c["lower"]),F(c["upper"])
            distance=max(abs(x-lo),abs(x-hi))
            assert lo<=hi and distance<=F(1,2**k)*(1+abs(x)) and max(lo,cl)<=min(hi,ch)
            values[out]=dict(returned=row["actual"][out],strict_distance_upper=str(distance))
        checked.append(dict(name=row["name"],checks=values))
    assert rat(rows[-1]["actual"]["exact_moments"]["variance"])==rat(s["underflow"]["exact_variance"])
    assert rows[-1]["actual"]["diagnostic_probability_underflow_indices"]==[1]
    declines=[x for x in r["scalar_cases"] if x["kind"]=="expected_numerical_decline"]
    assert len(declines)==2
    for x in declines:
        assert x["passed"] and x["numerically_declined"] and "actual" not in x and x["error_type"]=="NumericalBound"
        assert (x["work"]["root_attempts"],x["work"]["accepted_roots"],x["work"]["rejected_roots"])==(1,0,1)
        assert all(not g["accepted"] for g in x["guard_decisions"])
    assert len(r["interface_rejections"])==9
    assert all(x["passed"] and x["rejected"] and x["work"]["root_attempts"]==0 for x in r["interface_rejections"])
    total={k:sum(x["work"][k] for x in r["scalar_cases"]+r["interface_rejections"]) for k in r["work"]}
    assert total==r["work"] and (total["root_attempts"],total["accepted_roots"],total["rejected_roots"])==(15,13,2)
    report=dict(schema="hepta.jvp-v2-independent-saved-result-readback.v1",passed=True,inputs=[ri,si,ti],source_freeze_sha256=r["source_freeze_sha256"],accepted_node_intervals_checked=13,strict_reference_cases=checked,numerical_declines=[dict(name=x["name"],reason=x["reason"]) for x in declines],interface_zero_root_rejections_checked=9,actual_work_readback=total,actual_elapsed_seconds=r["elapsed_seconds"],historical_finite_difference_calculations_repeated=False,whole_chain_interval_claimed=False,new_inverse_solves=0,candidate_imports=0,model_calls=0,native_calls=0,owner_calls=0,hia_calls=0)
    raw=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
    with Path(a.output).open("xb") as f: f.write(raw)
    print(json.dumps(dict(passed=True,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),nodes=13,strict_cases=3,new_inverse_solves=0)))

if __name__=="__main__":
    main()
