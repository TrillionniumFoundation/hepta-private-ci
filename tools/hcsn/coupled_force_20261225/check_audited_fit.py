"""Exercise cost retention with real filter/conditional work followed by declared faults."""
import hashlib
import json
from pathlib import Path
import numpy as np
from audited_fit import Budget, fit as audited_fit
from fit import P, generate, model
from coupled import CoupledWrite


class FaultModel(CoupledWrite):
    """Declared test fault after the second genuine gradient evaluation completes."""
    def objective_gradient(self, weights):
        value = super().objective_gradient(weights)
        self.evaluations = getattr(self,"evaluations",0)+1
        if self.evaluations == 2:
            raise ArithmeticError("injected after real coupled gradient")
        return value


def run():
    here = Path(__file__).resolve().parent
    output = here/"AUDITED_FIT_CHECKS.json"
    if output.exists():
        raise FileExistsError("fresh audit evidence required")
    current = model(generate(2026122598,4))
    initial = np.array(P["initializations"][0]["parameters"])
    current.__class__ = FaultModel
    result = audited_fit(current,"analytic_lbfgsb",initial,P)
    assert result["status"] == "failed" and result["parameters"] is not None
    assert result["full_filter_attempts"] == 2 and result["full_filter_completed"] == 1
    assert len(result["history"]) == 2 and result["history"][-1]["status"] == "failed"
    assert all(row["call_seconds"] > 0 and row["call_cpu_seconds"] > 0 for row in result["history"])
    assert result["objective"] == result["history"][0]["objective"]
    fresh = model(generate(2026122598,4))
    counts = fresh.source_counts(initial)["counts"]
    tracker = Budget(fresh,P)
    tracker.conditional(fresh.surrogate,initial,counts)
    def faulty_surrogate(weights,posterior):
        fresh.surrogate(weights,posterior)
        raise ArithmeticError("injected after real coupled conditional")
    try:
        tracker.conditional(faulty_surrogate,initial,counts)
    except ArithmeticError as error:
        assert str(error) == "injected after real coupled conditional"
    else:
        raise AssertionError("declared conditional failure not observed")
    assert tracker.q_calls == 2 and tracker.q_completed == 1
    assert len(tracker.q_history) == 2 and tracker.q_history[-1]["call_seconds"] > 0
    em = audited_fit(model(generate(2026122598,4)),"source_em",initial,{**P,"max_outer_iterations":2})
    assert em["conditional_q_attempts"] == sum(u["surrogate_calls"] for u in em["updates"])
    assert em["full_filter_attempts"] == sum(1+u["observed_calls"] for u in em["updates"])
    assert em["conditional_q_attempts"] == em["conditional_q_completed"]
    report = dict(status="passed",scope="observability only; this runner did not produce frozen 48-fit panel",
        failed_native_fit=result,conditional_fault_history=tracker.q_history,
        complete_two_em_updates=em,source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["audited_fit.py","check_audited_fit.py"]})
    output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"status":"passed","failed_filter_attempts":2,"failed_filter_completed":1,
                      "conditional_attempts":tracker.q_calls,"em_q_calls":em["conditional_q_attempts"]}))


if __name__ == "__main__":
    run()
