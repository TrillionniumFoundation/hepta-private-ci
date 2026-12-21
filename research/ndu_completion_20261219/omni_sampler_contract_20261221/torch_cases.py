"""Execute the nine frozen tiny cases only after the driver identity gate."""
import traceback
from types import SimpleNamespace

from common import PLAN, require
from spy import Spy, rng_hex, tensor_record
from torch_checks import check_case


def cases():
    rows = [
        (1, "entropy", 1, 2, 2, False, None, 2, "complete"),
        (2, "maskgit_plus", 1, 2, 2, False, None, 2, "complete"),
        (3, "origin", 1, 2, 1, False, None, 1, "global_fill"),
        (4, "entropy", 1, 2, 1, False, None, 2, "complete"),
        (5, "entropy", 1, 2, 2, False, None, 2, "mask_remains"),
        (6, "entropy", 2, 2, 2, False, None, 1, "broadcast_error"),
        (7, "entropy", 1, 5, 2, True, None, 4, "empty_block_escape"),
        (8, "sample_tokens", 1, 2, 2, False, None, 0, "injected_fallback"),
        (9, "entropy", 1, 2, 2, False, 0, 0, "zero_steps"),
    ]
    return [dict(case_id=i, algorithm=alg, batch=bsz, new_tokens=n, steps=n,
        block_size=block, add_boa=boa, step_ratio=ratio, expected_forwards=fw,
        expectation=expected, logits=[-6.0, -3.0, 4.0] if i == 5 else [-2.0, 3.0, -7.0])
        for i, alg, bsz, n, block, boa, ratio, fw, expected in rows]


class InjectedCategoricalFailure(RuntimeError):
    pass


def execute_case(torch, namespace, provenance, case, budget, emit):
    torch.manual_seed(PLAN["seed_base"] + case["case_id"])
    spy = Spy(torch, case, budget, emit)
    record = dict(schema="hepta.omni.sampler.torch-case.v1", case=case,
        source_filename=namespace["_sample"].__code__.co_filename,
        initial_rng=rng_hex(torch), output=None, history=None, error=None,
        fault_injection=False, categorical_sample_restored=True,
        injected_failures=0, real_model_forward=False)
    spy.attach(namespace)
    try:
        with torch.no_grad():
            if case["case_id"] == 8:
                record["fault_injection"] = True
                original = torch.distributions.Categorical.sample

                def injected(distribution, sample_shape=torch.Size()):
                    record["injected_failures"] += 1
                    spy.event("fault_injected", exception="InjectedCategoricalFailure",
                        distribution_probabilities=tensor_record(distribution.probs))
                    raise InjectedCategoricalFailure("predeclared sample() fault; not a natural failure")

                torch.distributions.Categorical.sample = injected
                record["categorical_sample_restored"] = False
                try:
                    logits = torch.tensor([[0.0, 2.0, -1.0], [1.0, 0.0, -1.0]], dtype=torch.float64)
                    confidence, tokens = namespace["sample_tokens"](logits, temperature=1.0, top_p=0.8, top_k=2)
                    record["output"] = dict(confidence=tensor_record(confidence), tokens=tensor_record(tokens))
                finally:
                    torch.distributions.Categorical.sample = original
                    record["categorical_sample_restored"] = torch.distributions.Categorical.sample is original
            else:
                config = SimpleNamespace(return_dict_in_generate=True, max_length=1 + case["new_tokens"],
                    mask_token_id=2, max_new_tokens=case["new_tokens"], steps=case["steps"], eps=1e-3,
                    alg=case["algorithm"], alg_temp=None, temperature=0.0, top_p=None, top_k=None)
                prompt = torch.zeros((case["batch"], 1), dtype=torch.int64, device="cpu")
                output, history = namespace["_sample"](spy, prompt, None, config,
                    spy.tokens_hook, spy.logits_hook, device=spy.device, cfg=0.0,
                    block_size=case["block_size"], add_boa_token=case["add_boa"],
                    step_ratio=case["step_ratio"], repeat_penalty=1.0, max_position_penalty=1.0)
                record["output"] = tensor_record(output)
                record["history"] = [tensor_record(item) for item in history]
    except BaseException as error:
        record["error"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc(),
            frames=[dict(filename=f.filename, lineno=f.lineno, name=f.name, line=f.line)
                    for f in traceback.extract_tb(error.__traceback__)])
    finally:
        spy.detach()
        record.update(events=spy.events, final_rng=rng_hex(torch), spy_forwards=spy.forward_count,
                      helper_counts=spy.helper_counts, last_canvas=None if spy.last_canvas is None
                      else tensor_record(spy.last_canvas))
    return record


def run(torch, namespace, provenance, record_case, record_check, emit):
    budget, summaries = dict(spy_forwards=0), []
    fixed = cases()
    require(len(fixed) == PLAN["torch_cases"] and sum(c["expected_forwards"] for c in fixed)
            == PLAN["expected_spy_forwards"], "Fixed finite source plan")
    for case in fixed:
        value = execute_case(torch, namespace, provenance, case, budget, emit)
        record_case(value)  # Even an unexpected exception is saved before checking or stopping.
        summary = check_case(value, provenance)
        record_check(summary)
        summaries.append(summary)
    require(budget["spy_forwards"] == PLAN["expected_spy_forwards"], "Exact complete forward count")
    return dict(cases=len(summaries), spy_forwards=budget["spy_forwards"], real_model_forwards=0,
        sample_method_calls=8, standalone_sample_tokens_calls=1, expected_broadcast_failures=1,
        injected_categorical_failures=1, summaries=summaries)
