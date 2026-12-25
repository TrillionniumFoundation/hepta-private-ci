"""First-failure parity: no candidate, Fraction operation or quota is removed."""
from dataclasses import replace
from fractions import Fraction as F
from reuse_cases import failure_models
from reuse_dependencies import reference
from reuse_qualification_compare import LOGICAL
from reuse_solver import compile_reused

ref = reference()


def run(root, definitions, execution):
    original = definitions[0][1]
    post_box, overflow = failure_models()
    endpoint = definitions[-1][1]
    p = F(1, 10**400)
    action = replace(endpoint.nodes[0].actions[0], probabilities=(("l0", (p, 1-p)),), children=("m", "p"))
    underflow = replace(endpoint, nodes=(replace(endpoint.nodes[0], actions=(action,)),
        *endpoint.nodes[1:], replace(endpoint.nodes[1], node_id="m")))
    malformed = replace(original, nodes=(original.nodes[0],
        replace(original.nodes[1], active_ids=("l0",)), *original.nodes[2:]))
    tests = (("logical_quota", original, 3, 14, "ResourceFailure"),
             ("fraction_product_bits", overflow, 2, 20000, "ResourceFailure"),
             ("post_fee_box", post_box, 2, 20000, "FloatingPointError"),
             ("whole_model_support", malformed, 3, 20000, "ValueError"),
             ("positive_tail_underflow", underflow, 2, 20000, "FloatingPointError"))
    results = []
    for name, model, cap, limit, error_type in tests:
        here = root / name
        here.mkdir()
        ref.recording.write(here / "MODEL.json", ref.admission.model_payload(model))
        observed = []
        for profile in ("classic", "reuse"):
            trace = ref.recording.Trace(here / (profile + ".jsonl"))
            trace.emit("before_fixed_failure", name=name, cap=cap, record_limit=limit)
            try:
                if profile == "classic":
                    ref.solver.compile_model(model, cap, record_limit=limit, trace=trace)
                else:
                    compile_reused(model, cap, execution=execution, record_limit=limit, trace=trace)
            except (ValueError, ref.contracts.ResourceFailure, FloatingPointError) as error:
                row = {"profile": profile, "error_type": type(error).__name__, "message": str(error),
                       "ledger": dict(error.vector_ledger)}
                ref.recording.write(here / (profile + "_ERROR.json"), row)
                observed.append(row)
            else:
                raise AssertionError("A fixed first failure was suppressed: " + name + "/" + profile)
        a, b = observed
        if (a["error_type"] != error_type or a["error_type"] != b["error_type"]
                or a["message"] != b["message"]
                or any(a["ledger"][x] != b["ledger"][y] for x, y in LOGICAL.items())):
            raise AssertionError("The original failure or its complete logical prefix changed")
        if name == "fraction_product_bits" and (b["ledger"]["actual_kernel_attempts"]
                or b["ledger"]["actual_coefficient_attempts"] or b["ledger"]["record_attempts"] != 2):
            raise AssertionError("The exact multiplication guard must remain before coefficient/kernel work")
        if name == "post_fee_box" and (b["ledger"]["actual_kernel_completed"] != 1
                or b["ledger"]["cache_entries"] != 0 or b["ledger"]["records_completed"] != 1):
            raise AssertionError("The paid failing backup was cached or lost from the failure ledger")
        if name in ("whole_model_support", "positive_tail_underflow") and any(
                b["ledger"][key] for key in ("record_attempts", "actual_coefficient_attempts", "actual_kernel_attempts")):
            raise AssertionError("Whole-model refusal reached record/kernel work")
        results.append({"name": name, "runs": observed})
    ref.recording.write(root / "FAILURES.json", results)
    return results
