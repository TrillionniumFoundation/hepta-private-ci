"""Execute each declared tiny case once; save exceptions before checking."""
import sys
import traceback
from types import SimpleNamespace

from completion_contract import IncompleteCanvasError, classify_completion, require_complete
from locality_common import require
from locality_spy import Spy, rng_hex, tensor_record


def fixed_case(common, declared):
    case = dict(common, **declared)
    case["case_id"] = int(case["id"][1:])
    case["logits"] = [float(x) for x in case["logits"]]
    for name in ("temperature", "cfg", "repeat_penalty", "max_position_penalty"):
        case[name] = float(case[name])
    return case


def execute_case(torch, namespace, provenance, case, budget, emit):
    torch.manual_seed(case["seed"])
    spy = Spy(torch, case, budget, emit, provenance)
    original_categorical, original_multinomial, original_trace = (
        torch.distributions.Categorical.sample, torch.multinomial, sys.gettrace())
    record = dict(schema="hepta.omni.sampler.locality-case.v1", case=case,
        source_filename=namespace["_sample"].__code__.co_filename, initial_rng=rng_hex(torch),
        output=None, history=None, error=None, fault_injection=False, injected_failures=0,
        real_model_forward=False, cleanup_errors=[], completion=None,
        require_complete_returned=False, require_complete_error=None)
    try:
        spy.attach(namespace)
        with torch.no_grad():
            config = SimpleNamespace(return_dict_in_generate=True, max_length=1 + case["new_tokens"],
                mask_token_id=2, max_new_tokens=case["new_tokens"], steps=case["steps"], eps=case["eps"],
                alg=case["algorithm"], alg_temp=case["alg_temp"], temperature=case["temperature"],
                top_p=case["top_p"], top_k=case["top_k"])
            prompt = torch.zeros((case["batch"], 1), dtype=torch.int64, device="cpu")
            output, history = namespace["_sample"](spy, prompt, None, config,
                spy.tokens_hook, spy.logits_hook, device=spy.device, cfg=case["cfg"],
                block_size=case["block_size"], add_boa_token=case["add_boa"],
                step_ratio=case["step_ratio"], repeat_penalty=case["repeat_penalty"],
                max_position_penalty=case["max_position_penalty"])
            record["output"], record["history"] = tensor_record(output), [tensor_record(x) for x in history]
        rows = record["output"]["values"]
        record["completion"] = classify_completion(rows, 1, 2)
        try:
            require_complete(rows, 1, 2)
            record["require_complete_returned"] = True
        except IncompleteCanvasError:
            record["require_complete_error"] = "IncompleteCanvasError"
    except BaseException as error:
        record["error"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc(),
            frames=[dict(filename=f.filename, lineno=f.lineno, name=f.name, line=f.line)
                    for f in traceback.extract_tb(error.__traceback__)])
    finally:
        try:
            spy.detach()
        except BaseException:
            record["cleanup_errors"].append(traceback.format_exc())
        record.update(events=spy.events, menus=spy.menus, position_draws=spy.position_draws,
            final_rng=rng_hex(torch), spy_forwards=spy.forward_count, helper_counts=spy.helper_counts,
            last_canvas=None if spy.last_canvas is None else tensor_record(spy.last_canvas),
            categorical_sample_restored=torch.distributions.Categorical.sample is original_categorical,
            multinomial_restored=torch.multinomial is original_multinomial, trace_restored=sys.gettrace() is original_trace)
    return record


def run(torch, namespace, provenance, plan, old_cases, record_case, record_check, emit):
    from locality_checks import check_case
    require(len(plan["cases"]) == 16 and sum(c["expected_forwards"] for c in plan["cases"]) == 30,
            "Fixed finite declaration")
    budget, summaries = dict(spy_forwards=0), []
    for declared in plan["cases"]:
        case = fixed_case(plan["common"], declared)
        value = execute_case(torch, namespace, provenance, case, budget, emit)
        record_case(value)  # Preserve the first actual failure; do not retry it.
        summary = check_case(value, old_cases.get(case.get("old_saved_case")))
        record_check(summary)
        summaries.append(summary)
    complete = sum(x["status"] == "COMPLETE" for x in summaries)
    require(budget["spy_forwards"] == 30 and complete == 13 and len(summaries) - complete == 3, "Observed finite budgets")
    return dict(cases=len(summaries), spy_forwards=budget["spy_forwards"], complete_cases=complete,
        incomplete_cases=len(summaries) - complete, completion_classifications=16,
        completion_classification_scope="explicit public calls; require_complete also classifies internally",
        total_classify_function_invocations=32, require_complete_calls=16,
        require_complete_returns=13, require_complete_expected_errors=3,
        proposal_rows=sum(x["proposal_rows"] for x in summaries), selected_proposals=sum(x["selected_proposals"] for x in summaries),
        discarded_proposals=sum(x["discarded_proposals"] for x in summaries),
        position_draws=sum(x["position_draws"] for x in summaries), summaries=summaries,
        real_model_forwards=0, weights_loaded=0, training_updates=0, old_cases_rerun=0)
