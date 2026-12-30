"""One cold invocation per input, sealed before references or prior value parsing."""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import time
import traceback

from case_graphs import finish,reduce_holding,small_cases
from portfolio_declarations import full_capacity_graph
from prior_checks import compare_prior,load_priors,malformed
from qualify_tail import invoke
from tail_codec import decode as decode_original
from tail_codec import encode
from cold_codec import decode
from cold_cases import actual_a_case,check_cold_fixture,cold_cases
from cold_compare import compare_full_setup,compare_holding_setup
from cold_io import append_json,identity,pinned_inputs,source_identity,write_json

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("binary","binary-sha256","freeze-sha256","prior-root","actual-a-root",
                 "baseline-root","holding-seal-root","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=Path(args.output).resolve()
    out.mkdir(parents=True,exist_ok=False);binary=Path(args.binary).resolve()
    roots=dict(holding=Path(args.prior_root).resolve(),actual_a=Path(args.actual_a_root).resolve(),
               baseline=Path(args.baseline_root).resolve(),holding_seal=Path(args.holding_seal_root).resolve())
    began=time.perf_counter()
    report=dict(schema="hepta.progress-tail-cold-table.qualification.v1",passed=False,
       execution_complete=False,records=[],rejections=[],model_runs=0,training_steps=0,
       old_native_reruns=0,native_launches_attempted=0,host_phases={},
       positive_profit_is_not_acceptance_gate=True)
    try:
        cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
        report["actual_limits"]=dict(affinity=sorted(os.sched_getaffinity(0)),
                                   rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))
        if len(report["actual_limits"]["affinity"])!=1 or report["actual_limits"]["rlimit_as"]!=[536870912]*2:
            raise ValueError("qualification resource gate")
        phase=time.perf_counter();before=source_identity(source,args.freeze_sha256)
        binary_id=identity(binary.read_bytes())
        if binary_id["sha256"]!=args.binary_sha256:raise ValueError("frozen built executable")
        manifest=json.loads((source/"PRIOR_INPUTS_V1.json").read_text())
        inputs_before=pinned_inputs(roots,manifest)
        report["host_phases"]["initial_source_input_hash_seconds"]=time.perf_counter()-phase
        phase=time.perf_counter()
        _,priors=load_priors(roots["holding"],source/"PRIOR_HOLDING_IDENTITIES.json")
        originals=small_cases()+[reduce_holding(g,b,h) for b,(g,h) in priors.items()]+[full_capacity_graph()]
        originals=[finish(c) for c in originals]
        by_name={c["name"]:c for c in originals}
        bad=malformed(by_name["branches_0_lambda0"],by_name["exact_boundary_lambda0"])
        generated={c["name"]:identity(encode(c)) for c in originals}
        generated.update({n:identity(r) for n,r in bad})
        if generated!=json.loads((source/"STRUCTURAL_PREFLIGHT.json").read_text())["input_identities"]:
            raise ValueError("all 63 original input byte identities")
        a_raw=(roots["actual_a"]/"results/native_normal/input.tsv").read_bytes()
        cases=originals+cold_cases()+[actual_a_case(a_raw)]
        if len(cases)!=48 or len({c["name"] for c in cases})!=48 or len(bad)!=24:
            raise ValueError("fixed 48 valid + 24 malformed cases")
        report["host_phases"]["graph_and_original_input_check_seconds"]=time.perf_counter()-phase
        phase=time.perf_counter();write_json(out/"CASE_DECLARATIONS.json",cases)
        runs={};sealed={}
        encoded=[(c["name"],encode(c),True) for c in cases]+[(n,r,False) for n,r in bad]
        if len({raw for _,raw,_ in encoded})!=72:raise ValueError("duplicate native input")
        report["host_phases"]["host_serialization_seconds"]=time.perf_counter()-phase
        for name,raw,valid in encoded:
            report["native_launches_attempted"]+=1
            receipt=invoke(binary,out/name,raw);runs[name]=receipt
            append_json(out/"EXECUTIONS.partial.jsonl",dict(name=name,valid=valid,receipt=receipt))
            for p in (out/name).iterdir():sealed[str(p.relative_to(out))]=identity(p.read_bytes())
        phase=time.perf_counter()
        if identity(binary.read_bytes())!=binary_id or source_identity(source,args.freeze_sha256)!=before:
            raise ValueError("source/binary changed before seal")
        write_json(out/"NATIVE_OUTPUT_SEAL.json",dict(binary=binary_id,sources=before,
          prior_inputs=inputs_before,valid_cases=48,malformed_cases=24,raw_artifacts=sealed,
          independent_reference_imported=False,old_numeric_output_parsed=False))
        report["host_phases"]["post_native_identity_and_seal_seconds"]=time.perf_counter()-phase
        from tail_reference import reference
        reference_began=time.perf_counter()
        for case in cases:
            name=case["name"];path=out/name;record=dict(name=name,passed=False,counts=case["counts"])
            report["records"].append(record)
            try:
                receipt=runs[name]
                if receipt["returncode"]!=0 or receipt["timed_out"] or receipt["failure"]:
                    raise ValueError("valid native case failed frozen gate")
                parse_began=time.perf_counter()
                result=decode((path/"stdout.tsv").read_bytes(),case,(path/"input.tsv").read_bytes(),
                              (path/"stderr.log").read_bytes())
                record["host_decode_seconds"]=time.perf_counter()-parse_began
                write_json(path/"NATIVE_PARSED.json",result)
                record.update(precision=result["precision"],root_optimal=result["optimal"],
                  root_policy=result["policy"],root_gap=result["gap"],work=result["work"],
                  numeric_stats=result["stats"],table=result["table"],wall_seconds=receipt["wall_seconds"])
                with (path/"REFERENCE_ROOTS.jsonl").open("x",buffering=1) as ledger, (path/"ENUMERATED_POLICIES.jsonl").open("x",buffering=1) as policies:
                    ref=reference(case,result,ledger,policies)
                    ledger.flush();os.fsync(ledger.fileno());policies.flush();os.fsync(policies.fileno())
                write_json(path/"REFERENCE.json",ref)
                record.update(exact=ref["exact"],enumerated_policies=ref["policy_enumeration_count"],
                    containment_checks=ref["containment_checks"],scalar_reference_calls=ref["scalar_roots"],
                    max_newton_residual=ref["max_newton_residual"])
                if case["kind"]=="cold_fixture":record["fixture"]=check_cold_fixture(case,result)
                if case["prior_budget"] is not None:
                    prior=compare_prior(roots["holding"],case,result,receipt)
                    record["prior_comparison"]=prior
                    record["full_setup_comparison"]=compare_holding_setup(
                        roots["holding_seal"]/"SEALED_INPUTS.json",case,result,prior)
                if case["kind"]=="actual_a":
                    original=decode_original((roots["actual_a"]/"results/native_normal/stdout.tsv").read_bytes(),case,a_raw)
                    comparison=compare_full_setup(roots["baseline"],case,result,original,receipt)
                    write_json(out/"FULL_SETUP_COMPARISON.json",comparison)
                    record["full_setup_comparison"]=comparison
                record["passed"]=result["precision"]
            except Exception as error:
                record.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
            append_json(out/"COMPARISONS.partial.jsonl",record)
        report["host_phases"]["independent_reference_and_comparison_seconds"]=time.perf_counter()-reference_began
        for name,_ in bad:
            receipt=runs[name];text=(out/name/"stderr.log").read_text()
            ticks=re.search(r"completed_operations: ([0-9]+)",text)
            passed=(receipt["returncode"] not in (None,0) and not receipt["timed_out"]
                and receipt["stdout.tsv"]["bytes"]==0 and ticks is not None)
            record=dict(name=name,passed=passed,
              attempted_ticks_including_final_rejected_tick=int(ticks.group(1)) if ticks else None)
            report["rejections"].append(record);append_json(out/"REJECTIONS.partial.jsonl",record)
        exact=sum(x.get("enumerated_policies") or 0 for x in report["records"] if x.get("exact"))
        decimal=sum(x.get("enumerated_policies") or 0 for x in report["records"] if x.get("exact") is False)
        phase=time.perf_counter()
        stable=(source_identity(source,args.freeze_sha256)==before and identity(binary.read_bytes())==binary_id
                and pinned_inputs(roots,manifest)==inputs_before)
        raw_stable=all(identity((out/name).read_bytes())==expected for name,expected in sealed.items())
        report["host_phases"]["final_hash_seconds"]=time.perf_counter()-phase
        report.update(source_and_binary_unchanged=stable,prior_inputs_unchanged=stable,
          sealed_raw_unchanged=raw_stable,exact_policies=exact,decimal_policies=decimal,
          valid_cases=len(report["records"]),malformed_cases=len(report["rejections"]),
          native_wall_seconds=sum(x["wall_seconds"] for x in runs.values()),execution_complete=True)
        report["passed"]=(stable and raw_stable and exact==85 and decimal==106
          and report["native_launches_attempted"]==72 and all(x["passed"] for x in report["records"])
          and all(x["passed"] for x in report["rejections"]))
    except Exception as error:
        report.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    finally:
        report["wall_seconds"]=time.perf_counter()-began
        report["peak_self_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        write_json(out/"QUALIFICATION.json",report)
    print(json.dumps({k:report.get(k) for k in ("passed","valid_cases","malformed_cases","exact_policies","decimal_policies","wall_seconds","error")}))
    raise SystemExit(0 if report["passed"] else 1)

if __name__=="__main__":
    main()
