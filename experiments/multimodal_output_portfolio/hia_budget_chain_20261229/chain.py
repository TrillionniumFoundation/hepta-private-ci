"""Bind two formal HIA measurements through actual returned u32 carry."""
import argparse
import hashlib
import json
from pathlib import Path
import traceback

U32 = 2**32-1
WORKLOAD_SHA = "cb65e264efd4717793acb4ffb0cdc3cc0f7f55d7e7ab10280e0fd951d27938b3"
MAP_SHA = "e53f6e40909f68326c1d9c6926ec0391fa09564c5881ab75030ff3bb6ae754d3"
ELF_SHA = "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, expected=None):
    data=Path(path).read_bytes(); sha=hashlib.sha256(data).hexdigest()
    require(expected is None or sha==expected,"input SHA mismatch: "+str(path))
    return json.loads(data),dict(path=str(path),bytes=len(data),sha256=sha)


def write(path, value):
    with Path(path).open("x") as handle:
        handle.write(json.dumps(value,indent=2,allow_nan=False)+"\n")


def u32(value):
    require(type(value) is int and 0<=value<=U32,"exact u32 required")
    return value


def remaining(arguments):
    require(len(arguments)==5,"remaining requires five arguments")
    budget,*spend=map(u32,arguments)
    require(sum(spend)<=budget,"checked sum or budget overflow")
    return budget-sum(spend)


def workload(cases):
    return dict(schema="hepta.hia.agent.workload.v1",cases=cases,warmup_iterations=0,repetitions=1)


def sources(args):
    original,wi=read(args.workload,WORKLOAD_SHA); mapping,mi=read(args.case_map,MAP_SHA)
    require(original["schema"]=="hepta.hia.agent.workload.v1" and len(original["cases"])==100,
            "original workload shape")
    require(original["warmup_iterations"]==original["repetitions"]==1,"original execution metadata")
    require(len(mapping)==20,"twenty fixed plans required")
    for i,row in enumerate(mapping):
        require(row["case_start"]==5*i and row["case_count"]==5,"case ordering")
        require(row["policy_index"]==[0,4,32,55,59][i//4] and row["units"]==[1,12,24,U32][i%4],
                "predeclared plan selection")
        group=original["cases"][5*i:5*i+5]
        for case in group:
            require(case["function"]=="remaining" and
                    case["expected"]==dict(status="returned",values=[remaining(case["arguments"])]),
                    "source function/expected result")
        require(group[0]["arguments"][0]==row["units"] and
                remaining(group[0]["arguments"])==u32(row["early_returned_carry"]),"early map mismatch")
        require(all(case["arguments"][0]==row["early_returned_carry"] for case in group[1:]),
                "original planned carry mismatch")
        require([remaining(case["arguments"]) for case in group[1:]]==row["late_returned"],"late map mismatch")
    early=workload([original["cases"][row["case_start"]] for row in mapping])
    return original,mapping,early,dict(original_workload=wi,case_map=mi)


def measured(path, reference_path, context_path, count):
    reference,ri=read(reference_path)
    require(reference["id"].startswith("a-") and reference["uri"].startswith("hia://artifacts/"),
            "formal artifact identity required")
    sha=reference["sha256"]
    require(isinstance(sha,str) and len(sha)==64 and set(sha)<=set("0123456789abcdef"),"artifact SHA")
    body,bi=read(path,sha); context,ci=read(context_path); values={}
    require(context["status"]=="completed" and context["result"]["context"]==body["context"],
            "formal context and measurement binding mismatch")
    require(all(body[lane+"_artifact"]["sha256"]==ELF_SHA for lane in ("baseline","candidate")),
            "measurement native artifact mismatch")
    for lane in ("baseline","candidate"):
        run=body["native_runs"][lane]["normal"]; report=run["report"]
        require(run["returncode"]==0 and run["started"] is True and run["status"]=="returned"
                and run["termination_confirmed"] is True,"normal execution incomplete: "+lane)
        require(report["schema"]=="hepta.hia.agent.native-observation.v1" and report["artifact_sha256"]==ELF_SHA
                and report["complete"] is True,"native identity/completion mismatch")
        require(all(type(report[k]) is int and report[k]==count for k in
                    ("completed_cases","planned_cases","measured_calls")),"native case count")
        require(report["repetitions"]==1 and report["warmup"]==0,"unexpected repeated/warmup native calls")
        require(len(report["observations"])==count,"observation count")
        result=[]
        for item in report["observations"]:
            require(item["status"]=="returned" and item["mismatch"] is False and len(item["values"])==1,
                    "nonreturning/mismatched observation")
            result.append(u32(item["values"][0]))
        values[lane]=result
    return values,dict(measurement=bi,official_artifact=reference,artifact_reference_file=ri,
                       context=body["context"],context_response_file=ci)


def derive(original, mapping, actual):
    cases=[]; records=[]
    for i,(plan,carry) in enumerate(zip(mapping,actual)):
        # The observation supplies carry. Expected values are independent checks only.
        u32(carry)
        require(carry==plan["early_returned_carry"],"observed early carry disagrees with independent map")
        for target in range(4):
            source_index=plan["case_start"]+1+target
            spend=original["cases"][source_index]["arguments"][1:]
            arguments=[carry]+spend
            expected=remaining(arguments)
            require(expected==plan["late_returned"][target],"derived late result disagrees with map")
            cases.append(dict(function="remaining",arguments=arguments,
                              expected=dict(status="returned",values=[expected])))
            records.append(dict(plan_index=i,policy_index=plan["policy_index"],units=plan["units"],
                target=target,original_case_index=source_index,actual_early_observation_index=i,
                actual_early_returned=carry,late_budget_input=arguments[0],late_spend=spend,
                independently_expected_return=expected))
    require(len(cases)==80,"eighty derived late cases required")
    return workload(cases),records


def execute(args):
    original,mapping,early,identities=sources(args)
    if args.phase=="prepare":
        args.output.mkdir(parents=True,exist_ok=False)
        write(args.output/"EARLY_WORKLOAD.json",early)
        write(args.output/"EARLY_PLAN.json",dict(schema="hepta.hia-budget-chain.plan.v1",
              sources=identities,baseline_carry_lane_preselected=True,plans=mapping,
              early_cases=20,late_cases=80,logical_calls=100,expected_native_calls=200,
              original_warmup=1,derived_warmup=0,repetitions=1))
        return dict(phase="prepare",native_executed=False,early_cases=20)
    require(args.output.is_dir(),"prepared output directory required")
    saved_early,ei=read(args.output/"EARLY_WORKLOAD.json")
    require(saved_early==early,"prepared early workload changed")
    early_values,em=measured(args.early_measurement,args.early_reference,args.early_context,20)
    expected_early=[case["expected"]["values"][0] for case in early["cases"]]
    require(all(v==expected_early for v in early_values.values()),"early native return mismatch")
    late,records=derive(original,mapping,early_values["baseline"])
    derivation=dict(schema="hepta.hia-budget-chain.derivation.v1",sources=identities,
        early_workload=ei,early_measurement=em,carry_lane="baseline",records=records,
        actual_returned_values_used=True,candidate_early_returns=early_values["candidate"])
    if args.phase=="derive":
        write(args.output/"LATE_WORKLOAD.json",late)
        write(args.output/"DERIVATION.json",derivation)
        return dict(phase="derive",actual_early_cases=20,late_cases_prepared=80)
    saved_late,li=read(args.output/"LATE_WORKLOAD.json"); saved_derivation,di=read(args.output/"DERIVATION.json")
    require(saved_late==late and saved_derivation==derivation,"actual-carry derivation changed")
    late_values,lm=measured(args.late_measurement,args.late_reference,args.late_context,80)
    expected_late=[case["expected"]["values"][0] for case in late["cases"]]
    require(all(v==expected_late for v in late_values.values()),"late native return mismatch")
    result=dict(schema="hepta.hia-budget-chain.host-verification.v1",all_passed=True,
        scope="actual native return to host integer to next native input; provider proof gates recorded separately",
        sources=identities,early_workload=ei,late_workload=li,derivation=di,
        early_measurement=em,late_measurement=lm,elf_sha256=ELF_SHA,carry_lane="baseline",
        logical_calls=100,observed_native_calls=200,plans=20,contingent_late_cases=80,
        early_values=early_values,late_values=late_values,training_steps=0,
        natural_output_controller=False,full_machine_refinement_proved=False)
    write(args.output/"CHAIN_RESULT.json",result)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("prepare","derive","verify"))
    for name in ("workload","case-map","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("early-measurement","early-reference","early-context","late-measurement","late-reference","late-context"):
        parser.add_argument("--"+name,type=Path)
    args=parser.parse_args()
    try:
        result=execute(args)
    except Exception as error:
        result=dict(phase=args.phase,all_passed=False,error_type=type(error).__name__,
                    error=str(error),traceback=traceback.format_exc())
        if args.output.is_dir() and not (args.output/(args.phase+"_FAILED.json")).exists():
            write(args.output/(args.phase+"_FAILED.json"),result)
        print(json.dumps(result),flush=True)
        raise SystemExit(1)
    print(json.dumps(result),flush=True)
