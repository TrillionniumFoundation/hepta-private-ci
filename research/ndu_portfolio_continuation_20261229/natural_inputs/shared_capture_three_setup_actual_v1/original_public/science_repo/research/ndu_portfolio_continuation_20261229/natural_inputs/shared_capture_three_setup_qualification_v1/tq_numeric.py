"""Exactly 243 post-seal roots; fixed table reuse is declared and never feeds the policy."""
from decimal import Decimal,localcontext
from fractions import Fraction
from pathlib import Path
import struct,time
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as ref
from .tq_numeric_graph import group_check
from .tq_io import read,write,decoded,identity,preserve_failure
from .tq_contract import MAX_DECIMAL_ROOTS

def word(x):return Decimal.from_float(struct.unpack(">d",bytes.fromhex(x))[0])

def process_check(where,sealed,prefix,group):
    receipt=decoded(read(where/"RECEIPT.json",sealed[prefix+"/RECEIPT.json"]))
    validation=decoded(read(where/"VALIDATION.json",sealed[prefix+"/VALIDATION.json"]))
    if (receipt["started"] is not True or receipt["returncode"]!=0 or receipt["status"]!="RETURNED"
            or receipt["native_completed_work"] is not None or receipt["retention_errors"]
            or receipt["input_sha256"]!=group["input_sha256"]
            or receipt["OUTPUT.tsv"]!=identity(read(where/"OUTPUT.tsv",sealed[prefix+"/OUTPUT.tsv"]))
            or receipt["stderr.log"]!=identity(read(where/"stderr.log",sealed[prefix+"/stderr.log"],empty=True))
            or validation!={"schema":"hepta.conditional-native-validation.v1",
                "input_sha256":group["input_sha256"],"output_sha256":group["output_sha256"],
                "native_completed_work":group["work"],"authority":"DENY_ALL"}):
        raise ValueError("original raw process receipt and subsequent actual W validation")
    return dict(raw_receipt=sealed[prefix+"/RECEIPT.json"],validation=sealed[prefix+"/VALIDATION.json"],
                raw_receipt_keeps_unknown_work=True,validated_work=group["work"])

def run(output,seal_pin,inputs):
    output=Path(output);seal=decoded(read(output/"SELECTION_SEAL.json",seal_pin))
    if seal["schema"]!="hepta.copy-three-selection-seal.v1" or not seal["complete"]:
        raise ValueError("all actual calls and failures sealed before the independent oracle")
    roots=[];checks=[];groups=[];cases=[];start=time.perf_counter()
    report=dict(schema="hepta.copy-three-postseal-numeric.v1",passed=False,roots=roots,
        checks=checks,groups=groups,cases=cases,oracle_policy_feedback=False,
        complete_measured_host_cost_ticks=None,net_value_in_measured_cost_units=None,
        current_conditional_model_error_bound=None,formal_arithmetic_roundoff_bound_claim=False)
    try:
        records=[decoded(read(output/r["directory"]/"RESULT.json",r["result"])) for r in seal["cases"]]
        if len(records)!=3:raise ValueError("two ordinary paths plus one full recovered trajectory")
        base=records[0]
        for actual in records:
            if actual["request"]!=base["request"] or actual["common_problem"]!=base["common_problem"]:
                raise ValueError("same fixed capture and fixed task")
        bank=decoded(inputs.load("train_bank.json"));image,videos,captures=ref.independent_law(bank,base["request"])
        quantized={};unquantized={};stages={};rates={};terminals={}
        with localcontext() as ctx:
            ctx.prec=100
            for mode in ("absent","learned","copy"):
                for k in range(5):
                    key=mode+"_video"+str(k);point=Fraction(0) if mode=="copy" else image
                    rates[key]=ref.independent_rates(mode=="learned",k,decision=False,copy=mode=="copy")
                    terminals[key]=ref.terminal_values(mode!="absent",k,point,videos,True)
                    beginning=len(roots)
                    quantized[key]=ref.fixed_value(terminals[key],rates[key],roots)
                    stages[key]=[Decimal(x["value"]) for x in reversed(roots[beginning:])]
                    unquantized[key]=ref.fixed_value(ref.terminal_values(mode!="absent",k,point,videos,False),rates[key],roots)
                    err=unquantized[key]-quantized[key]
                    row=dict(plan=key,k_zero=k==0,quantized=str(quantized[key]),unquantized=str(unquantized[key]),
                        floor_error=str(err),passed=-ref.ENCLOSURE_SLACK<=err<=Decimal("1e-10")+ref.ENCLOSURE_SLACK)
                    checks.append(row)
                    if not row["passed"]:raise ValueError("independent terminal floor margin")
            for item,actual in zip(seal["cases"],records):
                v=actual["value"];key=v["selected_key"];directory=output/item["directory"]
                if v["law"] is not None and list(captures)!=v["law"]["capture_ids"]:
                    raise ValueError("independent train-only leave-one-capture-out support")
                if v["query"]["features"]!=actual["request"]["features"]:
                    raise ValueError("observed paid query and declared past-only request")
                if rates[key]!=actual["stage_fee_ticks"]:raise ValueError("independent actual three-member fees")
                if v["native_successful_calls"]:
                    where=directory/"native"/"00";rel=str(where.relative_to(output))
                    raw=read(where/"INPUT.tsv",seal["files"][rel+"/INPUT.tsv"])
                    out=read(where/"OUTPUT.tsv",seal["files"][rel+"/OUTPUT.tsv"])
                    g=group_check(raw,out,v["retained_keys"],quantized,stages,rates,terminals)
                    g["directory"]=item["directory"];groups.append(g)
                    if not g["passed"]:raise ValueError("every actual native state/action/policy interval")
                    g["process_validation_crosslink"]=process_check(where,seal["files"],rel,g)
                    if (g["work"]!=v["native_completed_work"] or
                        v["native_evidence"]!=[dict(input_sha256=g["input_sha256"],output_sha256=g["output_sha256"],work=g["work"])]):
                        raise ValueError("actual native file/value/work crosslink")
                    lo,hi=map(word,v["selected_generation_interval_f64_bits"])
                    if not lo-ref.ENCLOSURE_SLACK<=unquantized[key]<=hi+ref.ENCLOSURE_SLACK:
                        raise ValueError("selected generation interval includes the quantization margin")
                regret=max(unquantized.values())-unquantized[key]
                bound=None if v["estimated_full_catalog_regret_upper_f64_bits"] is None else word(v["estimated_full_catalog_regret_upper_f64_bits"])
                if bound is not None and (regret>bound+ref.ENCLOSURE_SLACK or bound>Decimal.from_float(1e-8)):
                    raise ValueError("all-fifteen-plan empirical-model regret")
                full=ref.inverse(unquantized[key]-ref.dec(Fraction(actual["setup_fee_ticks"],ref.SCALE)),roots)
                cases.append(dict(directory=item["directory"],selected_key=key,route=v["route"],
                    generation=str(unquantized[key]),model_regret=str(regret),
                    reported_model_regret_bound=None if bound is None else str(bound),
                    declared_setup_fee_ticks=actual["setup_fee_ticks"],native_work=actual["native_work"],
                    declared_full_setup_model_ndu=str(full),full_actual_host_price_unknown=True,
                    complete_measured_net_value=None))
            fault=next(r for r in seal["faults"] if r["kind"]=="post_w_persistence")
            where=output/fault["directory"]/"native"/"00";rel=str(where.relative_to(output))
            query=decoded(read(output/fault["directory"]/"FAULT_QUERY.json"))
            raw=read(where/"INPUT.tsv",seal["files"][rel+"/INPUT.tsv"])
            out=read(where/"OUTPUT.tsv",seal["files"][rel+"/OUTPUT.tsv"])
            g=group_check(raw,out,query["keys"],quantized,stages,rates,terminals)
            g.update(directory=fault["directory"],injected_fault_not_algorithm_branch=True);groups.append(g)
            if not g["passed"]:raise ValueError("known-W injected-fault native intervals")
            g["process_validation_crosslink"]=process_check(where,seal["files"],rel,g)
            observed=decoded(read(output/fault["directory"]/"FAULT_GATE.json",fault["result"]))
            if g["work"]!=observed["native_completed_work"]:raise ValueError("post-W failure retains actual work")
            if len(roots)!=MAX_DECIMAL_ROOTS:raise ValueError("240 generation plus three setup roots")
            report.update(passed=True,roots_count=len(roots),decimal_precision=100,iterations_per_root=280,
                numerical_oracle_slack="1e-60",estimates={k:str(v) for k,v in unquantized.items()},
                same_bank_fixed_preference_model_only=True,unknown_independent_conditional_error=None,
                proof_minus_fixed_declared_model_value=str(Decimal(cases[1]["declared_full_setup_model_ndu"])
                    -Decimal(cases[0]["declared_full_setup_model_ndu"])),
                negative_advantage_is_not_a_failure=True,elapsed_seconds=time.perf_counter()-start,
                max_residual=str(max(Decimal(r["residual"]) for r in roots)))
            write(output/"NUMERIC_REVIEW.json",report);return report
    except BaseException as error:
        preserve_failure(output/"NUMERIC_FAILED.json",error,{"partial":lambda:report});raise
