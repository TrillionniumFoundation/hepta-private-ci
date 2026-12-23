"""All 96 predeclared model/storage/batch/time comparisons, without selection."""
import numpy as np
from qualification_candidate import evaluate
from qualification_context import MODEL_KEYS
from qualification_records import compare, exception_record
from qualification_reference import (BODY_NAMES, actual_inputs, body_arrays,
                                     cotangent, scalar_value_and_grad, storage)


def run(context, evidence):
    results = []
    for model in MODEL_KEYS:
        for dtype in ("float64", "float32"):
            for n in (1, 8):
                z, hidden, body = actual_inputs(context, model, n, dtype)
                seed = storage(cotangent(n), dtype)
                for steps in (0, 1, 4, 8):
                    name = "numeric_%d_%s_e4_%s_n%d_t%d" % (
                        model[0], model[1], dtype, n, steps)
                    arrays = dict(x=context.x[:n], original_id=context.ids[:n],
                                  preactivation=z, hidden=hidden, cotangent=seed,
                                  **body_arrays(body))
                    reference, candidate = {}, {}
                    item = dict(case=name, model=list(model), dtype=dtype,
                                batch=n, steps=steps, passed=False)
                    try:
                        _, _, inactive = scalar_value_and_grad(
                            context, hidden, body, steps, seed, dtype, capture=reference)
                        arrays.update({"reference_"+key: value for key, value in inactive.items()})
                        _, candidate_details = evaluate(
                            context, hidden, body, dtype, steps, seed, capture=candidate)
                        comparison = compare(reference, candidate, dtype)
                        zero_body = (all(np.all(candidate[key+"_grad"] == 0)
                                         and np.all(reference[key+"_grad"] == 0)
                                         for key in BODY_NAMES) if steps == 0 else None)
                        item.update(comparison=comparison, candidate=candidate_details,
                                    zero_body_at_time_zero=zero_body,
                                    passed=comparison["passed"] and zero_body is not False)
                    except Exception as error:
                        item["error"] = exception_record(error)
                    arrays.update({"reference_"+key: value for key, value in reference.items()})
                    arrays.update({"candidate_"+key: value for key, value in candidate.items()})
                    evidence.add(name, arrays, item)
                    results.append(item)
    return dict(passed=len(results) == 96 and all(item["passed"] for item in results),
                expected_cases=96, cases=len(results), results=results)
