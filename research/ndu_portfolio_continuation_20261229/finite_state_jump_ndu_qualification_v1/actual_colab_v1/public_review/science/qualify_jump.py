"""Fixed stdlib qualification entry. This is never imported by deployment code."""
import argparse
import decimal
import json
import sys
import time
import traceback
from pathlib import Path

def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-freeze",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    source_root=Path(__file__).resolve().parent
    sys.path.insert(0,str(source_root))
    from evidence import Evidence,Budget,configure_resources,source_identity,LIMITS
    evidence=Evidence(args.output)
    report={"schema":"hepta.finite-state-jump-decimal-qualification.v1",
        "authority":"DENY_ALL","passed":False,"scientific_runs":1,"model_calls":0,
        "native_calls":0,"training_updates":0,"roundoff_bound":None,
        "cases_attempted_by_this_process_only":True}
    primary=None;primary_tb=None;secondary=[];secondary_objects=[]
    before=None;budget=None;resources=None;qual_pin=None;science_complete=False
    def retain_error(stage,error):
        secondary.append({"stage":stage,"type":type(error).__name__,"message":str(error)[:2048]})
        secondary_objects.append((error,error.__traceback__))
    try:
        resources=configure_resources();report["resources"]=resources
        before=source_identity(source_root,args.source_freeze,args.freeze_sha256)
        evidence.write("SOURCE_BEFORE.json",before)
        context=decimal.getcontext();context.prec=96;context.rounding=decimal.ROUND_HALF_EVEN
        for signal in (decimal.FloatOperation,decimal.InvalidOperation,decimal.DivisionByZero,decimal.Overflow):
            context.traps[signal]=True
        report["decimal_context"]={"precision":context.prec,"rounding":context.rounding,
            "FloatOperation_trapped":context.traps[decimal.FloatOperation]}
        budget=Budget(started+110)
        from cases import MODEL_SPECS,model,PRECISION
        from decimal_backup import Kernel
        from qualification_run import phase_a,phase_b
        if context.prec!=PRECISION:raise AssertionError("frozen96digit arithmetic")
        models=tuple(model(spec) for spec in MODEL_SPECS)
        evidence.write("MODEL_DECLARATIONS.json",{"models":MODEL_SPECS,"count":len(models)})
        kernel=Kernel(budget,evidence);phase_started=time.monotonic()
        grids,counts,seal,sealed_at=phase_a(models,kernel,budget,evidence)
        report.update(case_counts=counts,case_count=sum(counts.values()),discrete_seal=seal,
            discrete_phase_seconds=time.monotonic()-phase_started)
        phase_started=time.monotonic()
        result=phase_b(models,grids,budget,evidence,sealed_at)
        report["reference_and_comparison_seconds"]=time.monotonic()-phase_started
        report["comparison_records"]=len(result["comparisons"])
        report["gates"]={"all_fixed_cases":sum(counts.values())==108,
            "all_numerical_comparisons":all(r["passed"] for r in result["comparisons"]),
            "reference_import_after_discrete_seal":True,"no_model_native_or_training":True}
        if not all(report["gates"].values()):raise AssertionError("fixed final gates")
        budget.check();science_complete=True
    except BaseException as error:
        primary=error;primary_tb=error.__traceback__
        report["primary_error"]={"type":type(error).__name__,"message":str(error)[:2048],
            "traceback":"".join(traceback.format_exception(type(error),error,primary_tb))}
    finally:
        if budget is not None:report["work"]=dict(budget.counts)
        report["work_caps"]=dict(LIMITS)
        try:
            after=source_identity(source_root,args.source_freeze,args.freeze_sha256)
            evidence.write("SOURCE_AFTER.json",after)
            report["source_unchanged"]=before is not None and before==after
            if not report["source_unchanged"]:raise AssertionError("source before/after identity")
        except BaseException as error:retain_error("source_after",error)
        report["entry_through_science_and_source_after_seconds"]=time.monotonic()-started
        report["science_completed"]=science_complete
        report["secondary_errors"]=secondary
        report["passed"]=science_complete and primary is None and not secondary
        try:qual_pin=evidence.write("QUALIFICATION.json",report)
        except BaseException as error:retain_error("qualification_retention",error)
        receipt={"schema":"hepta.finite-jump-decimal-entry-receipt.v1",
            "qualification":qual_pin,"source_freeze":args.freeze_sha256,
            "science_completed":science_complete,"passed":report["passed"] and not secondary,
            "resources":resources,"work":dict(budget.counts) if budget else None,
            "primary_error":report.get("primary_error"),"secondary_errors":secondary,
            "time_scope":"entry start through the start of this receipt; external launcher time separate",
            "entry_through_receipt_start_seconds":time.monotonic()-started,
            "no_subprocesses":True,"roundoff_bound":None,"authority":"DENY_ALL"}
        try:evidence.write("RUN_RECEIPT.json",receipt)
        except BaseException as error:retain_error("receipt_retention",error)
        if primary is not None or secondary:
            try:evidence.write("FAILED.json",{"primary_error":report.get("primary_error"),
                "secondary_errors":secondary,"science_completed":science_complete,
                "work":dict(budget.counts) if budget else None})
            except BaseException as error:retain_error("failure_retention",error)
        try:evidence.write("ARTIFACT_MANIFEST.json",evidence.manifest())
        except BaseException as error:retain_error("manifest_retention",error)
    terminal={"schema":"hepta.finite-jump-decimal-terminal.v1","qualification":qual_pin,
        "passed":science_complete and primary is None and not secondary,
        "secondary_errors":secondary,"entry_to_terminal_stdout_seconds":time.monotonic()-started,
        "authority":"DENY_ALL"}
    print(json.dumps(terminal,sort_keys=True,allow_nan=False),flush=True)
    if primary is not None:raise primary.with_traceback(primary_tb)
    if secondary_objects:
        error,tb=secondary_objects[0];raise error.with_traceback(tb)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
