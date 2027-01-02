"""Independent exact-rational readback of sealed chain records; no candidate imports."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path

FREEZE="62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50"
RESULT_SHA="72c117c800d1f5bd298f0de03f51ca8665eae98c8c44a72bbb0b5e627433d67c"


def fraction(x):
    return F(int(x["numerator"]),int(x["denominator"])) if isinstance(x,dict) else F(x)


def box(x):
    lo,hi=F(x["lower"]),F(x["upper"])
    assert lo<=hi
    return lo,hi


def enc(outer,inner):
    assert outer[0]<=inner[0]<=inner[1]<=outer[1]


def add(a,b):return a[0]+b[0],a[1]+b[1]
def sub(a,b):return a[0]-b[1],a[1]-b[0]
def mul(a,b):
    terms=[x*y for x in a for y in b]
    return min(terms),max(terms)
def scale(a,c):return mul(a,(c,c))
def divide(a,b):
    assert b[0]>0
    terms=[x/y for x in a for y in b]
    return min(terms),max(terms)
def square(a):
    ends=[x*x for x in a]
    return (F(0) if a[0]<=0<=a[1] else min(ends)),max(ends)
def dist(a,x):return max(abs(x-a[0]),abs(x-a[1]))
def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def word(x):return F.from_float(float(x))


def law_check(law):
    p=list(map(fraction,law["probabilities"]));dp=list(map(fraction,law["probability_jvp"]))
    y=list(map(box,law["net_atoms"]));z=list(map(box,law["net_tangents"]))
    fees=list(map(fraction,law["fees"]));df=list(map(fraction,law["fee_direction"]))
    ids=law["destination_ids"];n=len(p)
    assert len(dp)==len(y)==len(z)==len(ids)==len(fees)==len(df)==n
    assert min(p)>=0 and sum(p)==1 and sum(dp)==0 and all(v[1]<=0 for v in y)
    mean=dmean=variance=dvariance=(F(0),F(0))
    for q,dq,v,dv in zip(p,dp,y,z):
        mean=add(mean,scale(v,q));dmean=add(dmean,add(scale(v,dq),scale(dv,q)))
    records=iter(law["pair_records"]);seen=0
    for i in range(n):
        for j in range(i+1,n):
            r=next(records);assert (r["i"],r["j"])==(i,j)
            same=ids[i]==ids[j];assert r["same_child"]==same
            delta=(fees[j]-fees[i],)*2 if same else sub(y[i],y[j])
            tangent=(df[j]-df[i],)*2 if same else sub(z[i],z[j])
            enc(box(r["delta_value"]),delta);enc(box(r["delta_tangent"]),tangent)
            squared=square(delta);enc(box(r["delta_value_squared"]),squared)
            weight=p[i]*p[j];dweight=dp[i]*p[j]+p[i]*dp[j]
            assert fraction(r["weight"])==weight and fraction(r["weight_jvp"])==dweight
            variance=add(variance,scale(squared,weight))
            dvariance=add(dvariance,add(scale(squared,dweight),scale(mul(delta,tangent),2*weight)))
            seen+=1
    assert next(records,None) is None and seen==n*(n-1)//2
    for name,target in (("mean",mean),("mean_jvp",dmean),("variance",variance),("variance_jvp",dvariance)):
        enc(box(law[name]),target)
    assert box(law["variance"])[0]>=0
    return seen


def node_check(node,accepted):
    law_check(node["law"])
    u=box(node["root_interval"]);x=word(node["point_value"]);m=fraction(node["exact_coefficients"]["m"])
    A=fraction(node["exact_coefficients"]["A"]);assert m>=1 and A>=0 and u[1]<=0
    residual=box(node["residual_interval"]);radius=F(node["residual_over_m_upper"])
    assert radius>=max(abs(t) for t in residual)/m
    rhs=box(node["rhs_interval"])
    exact_intersection=(max(x-radius,rhs[0]/m),min(x+radius,rhs[1]/(m+A),F(0)))
    enc(u,exact_intersection)
    eu=dist(u,x);assert F(node["value_error_upper"])>=eu
    exact_utol=F(1,2**45)*(1+abs(x))
    assert F(node["value_tolerance_lower"])<=exact_utol
    assert node["accepted"]==accepted
    if accepted:
        assert F(node["value_error_upper"])<=F(node["value_tolerance_lower"])
        n,d=box(node["numerator_interval"]),box(node["denominator_interval"])
        assert d[0]>=1
        z=box(node["jvp_interval"]);enc(z,divide(n,d))
        ez=dist(z,word(node["point_jvp"]))
        assert F(node["jvp_error_upper"])>=ez
        assert F(node["jvp_error_upper"])<=F(node["jvp_tolerance_lower"])
        assert F(node["jvp_tolerance_lower"])<=F(1,2**42)*(1+abs(word(node["point_jvp"])))
        return {"value_error_upper":float(eu),"jvp_error_upper":float(ez)}
    assert F(node["value_error_upper"])>F(node["value_tolerance_lower"])
    assert "jvp_interval" not in node
    return {"value_error_upper":float(eu),"jvp_guard_called":False}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--candidate-root",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args();root=Path(args.candidate_root);actual=root/"actual_62ddb740"
    if not __debug__:raise ValueError("assertions enabled")
    raw=(actual/"RESULT.json").read_bytes();assert identity(raw)==dict(bytes=129365,sha256=RESULT_SHA)
    result=json.loads(raw);freeze_raw=(root/"SOURCE_FREEZE.json").read_bytes()
    assert identity(freeze_raw)["sha256"]==FREEZE
    freeze=json.loads(freeze_raw)
    sources={k:identity((root/k).read_bytes()) for k in freeze["files"]}
    assert sources==freeze["files"]==result["source_before"]==result["source_after"]
    assert result["source_freeze_sha256"]==FREEZE and result["passed"] is True
    assert result["input_before"]==result["input_after"]
    pins=json.loads((root/"BASIS_PINS.json").read_text())
    assert result["input_before"]=={k:pins[k] for k in ("sealed_candidate","historical_reference")}
    execution=json.loads((actual/"EXECUTION_RECEIPT.json").read_text())
    assert execution["returncode"]==0 and execution["failure"] is None and execution["reaped_child"]
    assert execution["identities_unchanged"] and execution["source_and_inputs_before"]==execution["source_and_inputs_after"]
    rows={r["name"]:r for r in result["enclosure_cases"]}
    fixed=rows["fixed_original_chain"];children=fixed["progress"]["leaves"];nodes=[]
    assert [s["stage"] for s in fixed["progress"]["stages"]]==[2,1,0]
    for stage in fixed["progress"]["stages"]:
        assert stage["children"]==children
        new=[]
        for index,node in enumerate(stage["nodes"]):
            assert node["source_state"]==index and not node["child_midpoints_used_for_moments"]
            law=node["law"]
            for j,fee,df,net,dnet in zip(law["destination_ids"],law["fees"],law["fee_direction"],law["net_atoms"],law["net_tangents"]):
                enc(box(net),sub(box(children[j]["value"]),(fraction(fee),)*2))
                enc(box(dnet),sub(box(children[j]["tangent"]),(fraction(df),)*2))
            nodes.append(dict(stage=stage["stage"],state=index,**node_check(node,True)))
            new.append({"state":index,"value":node["root_interval"],"tangent":node["jvp_interval"]})
        assert len(new)==2;children=new
    terminal=fixed["result"]
    assert terminal["value_interval"]==children[0]["value"] and terminal["jvp_interval"]==children[0]["tangent"]
    assert not terminal["child_midpoints_used_for_propagation"]
    zero=rows["zero_rate_boundary"]["result"];zero_gate=node_check(zero["record"],True)
    enc(box(zero["record"]["root_interval"]),(fraction(zero["exact_value"]),)*2)
    enc(box(zero["record"]["jvp_interval"]),(fraction(zero["exact_jvp"]),)*2)
    enc(box(zero["record"]["law"]["variance_jvp"]),(fraction(zero["exact_variance_jvp"]),)*2)
    assert fraction(zero["exact_variance_jvp"])>0
    wide=rows["wide_input_rejection"];assert wide["result"]["reason"]=="parent_value_error_gate"
    reject=node_check(wide["result"]["record"],False)
    assert wide["work"]["guard_jvp_evaluations"]==0 and box(wide["result"]["record"]["root_interval"])==(F("-.9"),F("-.1"))
    for case in result["algebraic_cases"]:
        law_check(case["law"]);assert case["passed"]
        if case["name"]=="same_child_random_fee":
            for name,field in (("variance","exact_variance"),("variance_jvp","exact_variance_jvp")):
                enc(box(case["law"][name]),(fraction(case[field]),)*2)
    crossing=next(c for c in result["algebraic_cases"] if c["name"]=="crossing_zero_square")
    assert box(crossing["law"]["variance"])==(F(0),F(1,16))
    work_rows=[r["work"] for r in result["enclosure_cases"]+result["algebraic_cases"]]
    totals={k:sum(r[k] for r in work_rows) for k in result["work"]}
    assert totals==result["work"] and all(totals[k]==v for k,v in result["predeclared_work"].items())
    assert all(isinstance(v,(int,float)) and math.isfinite(v) and v>=0 for v in totals.values())
    for k in ("new_point_proposal_inverse_solves","new_reference_inverse_solves","new_model_calls","native_calls","owner_calls","hia_calls"):
        assert result[k]==0
    report=dict(schema="hepta.fixed-policy-chain-interval.independent-readback.v1",passed=True,
        result_identity=identity(raw),source_freeze_sha256=FREEZE,node_gates=nodes,
        zero_rate_gate=zero_gate,wide_rejection=reject,work=totals,
        linked_child_interval_objects_verified=True,exact_pairwise_interval_arithmetic_verified=True,
        final_value_interval=terminal["value_interval"],final_jvp_interval=terminal["jvp_interval"],
        final_value_error_upper=terminal["final_value_error_upper"],
        final_jvp_error_upper=terminal["final_jvp_error_upper"],
        new_inverse_solves=0,new_interval_transcendental_evaluations=0,new_model_calls=0,
        readback_scope="record identities, linkage, exact rational enclosure algebra and gates; reviewed source supplies transcendental containment")
    body=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with Path(args.output).open("xb") as stream:stream.write(body)
    print(json.dumps({"passed":True,"identity":identity(body),"new_inverse_solves":0},sort_keys=True))


if __name__=="__main__":
    main()

