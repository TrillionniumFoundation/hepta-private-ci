"""Independent numerical qualification of already sealed native groups and all fifteen plans."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import struct
import time

from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_conditional_selector_v1.conditional_values import parse_group
from .q_io import decoded, read, write, identity, preserve_failure
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as ref

def fword(word):
    return Decimal.from_float(struct.unpack(">d",bytes.fromhex(word))[0])

def group_from_original(raw, keys):
    graph,terminal,layers = ref.parse_input(raw)
    rows=raw.decode("ascii").splitlines()
    return FrozenGroup(raw,tuple(rows[1].split("\t")[1:]),tuple(rows[2].split("\t")[1:]),
        tuple(layers),tuple(tuple((fee,tuple(law)) for fee,law in edges) for edges in graph),
        tuple(int(terminal.get(s,Fraction(0))*ref.SCALE) for s in range(len(graph))),tuple(keys))

def trace_plan(graph,terminal,index):
    node=0; fees=[]; action=index
    while True:
        fee,law=graph[node][action]; fees.append(fee)
        if all(target in terminal for _,target in law):
            if any(count!=1 for count,_ in law): raise ValueError("equal paired capture counts")
            return fees,[terminal[target] for _,target in law]
        if len(law)!=1 or law[0][0]!=1: raise ValueError("deterministic unrevealed internal transition")
        node=law[0][1];action=0

def audit_numeric(output, seal_pin, train_bank_path, bank_pin):
    output=Path(output);seal=decoded(read(output/"SELECTION_SEAL.json",seal_pin))
    if seal["schema"]!="hepta.copy-catalog-selection-seal.v1" or seal["complete"] is not True:
        raise ValueError("all policy choices and actual trajectories must be sealed before oracle")
    bank=decoded(read(train_bank_path,bank_pin)); roots=[]; cases=[]; checks=[]
    result={"schema":"hepta.copy-catalog-numeric-review.v1","passed":False,
        "cases":cases,"checks":checks,"roots":roots,"oracle_policy_feedback":False}
    started=time.perf_counter(); fixture=None
    try:
        with localcontext() as ctx:
            ctx.prec=100
            all_cases = seal["cases"] + ([] if seal["recovery_case"] is None else [seal["recovery_case"]])
            for item in all_cases:
                if item["policy"]!="ndu" or not item["complete"]: continue
                case_root=output/item["directory"]
                actual=decoded(read(case_root/"RESULT.json",item["result"]))
                value=actual["value"];keys=value["feasible_catalog_keys"]
                expected=[mode+"_video"+str(k) for mode in ("absent","learned","copy") for k in range(5)]
                if keys!=expected: raise ValueError("all fifteen fixed full-budget plans including three k=0")
                image,videos,captures=ref.independent_law(bank,actual["request"])
                if captures!=value["law"]["support_captures"]: raise ValueError("independent train-only support")
                estimates={}; group_rows=[]
                for n in range(3):
                    where=case_root/"native"/str(n).zfill(2)
                    ip=seal["files"][str((where/"INPUT.tsv").relative_to(output))]
                    op=seal["files"][str((where/"OUTPUT.tsv").relative_to(output))]
                    raw=read(where/"INPUT.tsv",ip); out=read(where/"OUTPUT.tsv",op,8*1024*1024)
                    group=group_from_original(raw,keys[n*5:n*5+5])
                    parsed=parse_group(out,group)
                    r=ref.graph_reference(raw,out,roots); group_rows.append(r)
                    graph,terminal,_=ref.parse_input(raw)
                    for index,key in enumerate(group.plan_keys):
                        mode=key.split("_video")[0];k=int(key[-1]);present=mode!="absent"
                        rates=ref.independent_rates(mode=="learned",k,decision=True,copy=mode=="copy")
                        point=Fraction(0) if mode=="copy" else image
                        terms=ref.terminal_values(present,k,point,videos,True)
                        actual_rates,actual_terms=trace_plan(graph,terminal,index)
                        check={"plan":key,"rates_equal":actual_rates==rates,
                            "terminal_floor_equal":actual_terms==terms,"k_zero":k==0}
                        checks.append(check)
                        if not check["rates_equal"] or not check["terminal_floor_equal"]:
                            raise ValueError("actual graph differs from independent terminal/rate declaration")
                        v=ref.fixed_value(terms,rates,roots)
                        true=ref.fixed_value(ref.terminal_values(present,k,point,videos,False),rates,roots)
                        native=next(pair for name,pair in parsed.plan_intervals if name==key)
                        lo,hi=map(Decimal.from_float,native)
                        check.update(reference=str(v),unquantized_reference=str(true),
                            inside=lo-ref.ENCLOSURE_SLACK<=v<=hi+ref.ENCLOSURE_SLACK,
                            root_wire_equal=abs(v-Decimal(r["root_action_values"][index]))<=ref.ENCLOSURE_SLACK,
                            floor_error=str(true-v),floor_bound_passed=-ref.ENCLOSURE_SLACK<=true-v<=Decimal("1e-10")+ref.ENCLOSURE_SLACK)
                        if not all(check[x] for x in ("inside","root_wire_equal","floor_bound_passed")):
                            raise ValueError("native interval/floor verification")
                        estimates[key]=true
                    receipt=decoded(read(where/"RECEIPT.json",seal["files"][str((where/"RECEIPT.json").relative_to(output))]))
                    validation=decoded(read(where/"VALIDATION.json",seal["files"][str((where/"VALIDATION.json").relative_to(output))]))
                    if (receipt["started"] is not True or receipt["returncode"]!=0
                            or receipt["native_completed_work"] is not None
                            or validation["native_completed_work"]!=parsed.native_work
                            or validation["input_sha256"]!=ip["sha256"]
                            or validation["output_sha256"]!=op["sha256"]):
                        raise ValueError("raw native receipt and later validation identities")
                    if fixture is None: fixture=(actual,value,group,out,raw)
                regret=max(estimates.values())-estimates[value["selected_key"]]
                bound=fword(value["estimated_catalog_regret_upper_f64_bits"])
                fee_differences={str(k):[a-b for a,b in zip(ref.independent_rates(True,k,True,False),
                    ref.independent_rates(False,k,True,True))] for k in range(5)}
                if any(d!=[3924640,1583680,0,0,0,0,0,0] for d in fee_differences.values()):
                    raise ValueError("same-owner copy/learned differs only at actual slots0/1")
                row=dict(request_id=actual["request"]["request_id"],groups=group_rows,same_owner_fee_differences=fee_differences,
                    estimates={k:str(v) for k,v in estimates.items()},selected=value["selected_key"],
                    observed_unquantized_regret=str(regret),reported_model_bound=str(bound),
                    passed=regret<=bound+ref.ENCLOSURE_SLACK and bound<=Decimal.from_float(1e-8))
                cases.append(row)
                if not row["passed"] or not all(g["all_passed"] for g in group_rows):
                    raise ValueError("complete state/policy or cross-group regret gate")
            if len(roots)!=468*len(cases): raise ValueError("fixed independent root call count")
            result.update(passed=True,cases_checked=len(cases),fifteen_plan_checks=len(checks),
                decimal_root_evaluations=len(roots),expected_roots_per_supported_case=468,
                k_zero_checks=sum(r["k_zero"] for r in checks),decimal_precision=100,
                fixed_iterations_per_root=280,maximum_decimal_residual=max(
                    (Decimal(r["residual"]) for r in roots),default=Decimal(0)).to_eng_string(),
                numerical_oracle_slack="1e-60",formal_float_error_bound_claim=False,
                current_conditional_model_error_bound=None,elapsed_seconds=time.perf_counter()-started)
            write(output/"NUMERIC_REVIEW.json",result)
            return result,fixture
    except BaseException as error:
        preserve_failure(output/"NUMERIC_FAILED.json",error,{"partial":lambda:result})
        raise
