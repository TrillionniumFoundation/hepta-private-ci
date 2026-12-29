"""Planned 50-case host qualification. No native, SMT, model or bank entry."""
from fractions import Fraction as Q
import sys
from bridge_exact_records import clone, decode, canonical_bytes
from fee_budget_bridge import prepare, quantize_fee, BridgeInputError
from gate_reference import GENERAL_PROFILE, exact_reference
from bridge_compare import compare_saved_return
from bridge_cases import positives, input_refusals, fee_literals, wire_refusals

def run(*, check, retain):
    """Future caller owns a frozen environment, durable I/O and outer finalization.

    Retainer fault groups inject Python OSError after saving the attempted
    payload separately. They test exception/return control, not a physical
    filesystem short-write/fsync or an authenticated native transport.
    """
    counts = {"case_invocations":0, "case_completed":0, "bridge_attempted":0,
              "bridge_returned":0, "exp_completed_prefixes":0,
              "exp_divisions_returned":0, "exp_series_steps":0,
              "quantization_rows_observed":0, "reference_pairs":0,
              "host_return_reference":0, "comparison_quantization_divisions":0,
              "expected_input_refusals":0, "expected_fee_refusals":0,
              "expected_wire_refusals":0, "injected_retainer_errors":0,
              "native_calls":0, "smt_calls":0, "model_calls":0, "retention_errors":0}
    rows = []
    def save(value):
        try:
            # Capture a returned value before any next deadline check.
            detached = clone(value)
            if canonical_bytes(detached) != canonical_bytes(value):
                raise ValueError("Exact record clone differs")
            retain(detached)
        except BaseException:
            counts["retention_errors"] += 1
            raise
    def observed(value):
        if value.get("stage") == "exp_prefix":
            prefix = value["prefix"]
            if prefix["answer"] is not None:
                counts["exp_completed_prefixes"] += 1
                counts["exp_divisions_returned"] += prefix["divisions_returned"]
                counts["exp_series_steps"] += len(prefix["stages"])
        if value.get("stage") == "bridge_return":
            counts["quantization_rows_observed"] += len(value["answer"]["quantization"])
        save(value)
    def start(name, value):
        check(); counts["case_invocations"] += 1
        save({"stage":"case_intent", "name":name, "input":value})
    def done(name, value, passed):
        row={"name":name, "returned_before_assert":value, "passed":passed}
        save({"stage":"case_returned_before_assert", "row":row})
        rows.append(row); counts["case_completed"] += 1
        if not passed:
            raise ValueError("Fixed bridge case failed: "+name)
    def work():
        for name, request in positives():
            start(name, request); counts["bridge_attempted"] += 1
            answer=prepare(request, check=check, retain=observed)
            counts["bridge_returned"] += 1
            raw=exact_reference(answer["arguments"], profile=GENERAL_PROFILE)
            counts["host_return_reference"] += 1
            # This is explicitly a HOST return; no native execution is asserted.
            comparison=compare_saved_return(answer,raw["return_word"],retain=save)
            counts["reference_pairs"] += 1
            counts["comparison_quantization_divisions"] += comparison["quantization_reconstruction_divisions"]
            done(name,{"bridge":answer,"host_comparison":comparison},True)
        for name, request in input_refusals():
            start(name,request); counts["bridge_attempted"] += 1
            try:
                value=prepare(request,check=check,retain=observed)
            except BridgeInputError as error:
                if counts["retention_errors"]:
                    raise RuntimeError("Input refusal had a separate retention failure") from error
                counts["expected_input_refusals"] += 1
                done(name,{"type":type(error).__name__,"message":str(error)},True)
            else:
                done(name,value,False)
        for name, upper, expected in fee_literals():
            start(name,{"upper":upper,"expected":expected})
            try:
                value=quantize_fee(upper)
            except ValueError as error:
                counts["expected_fee_refusals"] += 1
                done(name,{"type":type(error).__name__,"message":str(error)},expected is None)
            else:
                counts["quantization_rows_observed"] += 1
                done(name,value,value["value"]==expected)
        for name, value in wire_refusals():
            start(name,value)
            try:
                answer=decode(value)
            except ValueError as error:
                counts["expected_wire_refusals"] += 1
                done(name,{"type":type(error).__name__,"message":str(error)},True)
            else:
                done(name,answer,False)
        for name, fail_stage in (("F_before_exp","bridge_intent"),
                                 ("F_after_full_return","bridge_return")):
            request={"cost":Q(1),"n":1,"d":2,"child0":Q(1),"child1":Q(2),"parent":Q(128)}
            start(name,request); counts["bridge_attempted"] += 1
            hit=[False]
            def injected(value):
                observed(value)
                if value.get("stage")==fail_stage and not hit[0]:
                    hit[0]=True; counts["injected_retainer_errors"] += 1
                    raise OSError("Fixed injected callback refusal: "+fail_stage)
            try:
                answer=prepare(request,check=check,retain=injected)
            except OSError as error:
                done(name,{"type":type(error).__name__,"message":str(error),"injected":hit[0]},
                     hit[0] is True)
            else:
                done(name,answer,False)
        expected={"case_invocations":50,"case_completed":50,"bridge_attempted":42,
                  "bridge_returned":28,"exp_completed_prefixes":29,
                  "exp_divisions_returned":1972,"exp_series_steps":928,
                  "quantization_rows_observed":119,"reference_pairs":28,
                  "host_return_reference":28,"comparison_quantization_divisions":112,
                  "expected_input_refusals":12,"expected_fee_refusals":1,
                  "expected_wire_refusals":4,"injected_retainer_errors":2,
                  "native_calls":0,"smt_calls":0,"model_calls":0,"retention_errors":0}
        result={"schema":"hia.exp-fee-bridge.host-qualification.v1",
                "actual_counts":counts,"expected_counts":expected,
                "count_scope":"named wrappers, not all Fraction operations",
                "passed":counts==expected and all(row["passed"] for row in rows),
                "rows":tuple(rows),"native_execution_qualified":False}
        save({"stage":"host_result_before_assert","result":result})
        if not result["passed"]:
            raise ValueError("Bridge qualification counts differ")
        return result

    primary = None
    try:
        return work()
    except BaseException as error:
        primary = {"type":type(error).__name__,"message":str(error)}
        raise
    finally:
        # Final preservation does not start another scientific operation.
        try:
            retain(clone({"stage":"host_final","actual_counts":counts,
                          "completed_rows":tuple(rows),"primary_error":primary}))
        except BaseException as error:
            if primary is None:
                raise
            try:
                print("Host qualification final retention also failed: "+repr(error),
                      file=sys.stderr,flush=True)
            except BaseException:
                pass
