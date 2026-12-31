"""Synthetic mechanics only: zero Hepta worlds, predictions, or fresh entropy."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations_with_replacement
import hashlib
import json
import math
from pathlib import Path
import time

import whole_world_calibration as module


def main():
    started, counts = time.process_time(), Counter()
    def check(condition, label):
        if not condition:
            raise AssertionError(label)
        counts[label] += 1
    deltas = (F(1, 2), F(1, 3), F(1, 5), F(1, 10), F(1, 1000))
    for size in range(2, 10):
        for population in combinations_with_replacement((F(), F(1, 2), F(1)), size):
            for delta in deltas:
                misses = 0
                for held in range(size):
                    scores = population[:held]+population[held+1:]
                    q = F(module.threshold(scores, delta)["threshold"])
                    misses += population[held] > q
                check(F(misses, size) <= delta, "finite_rank_and_ties")
    expected = {F(1, 20): 488, F(1, 100): 508, F(1, 200): 511,
                F(1, 500): 512, F(1, 1000): 513}
    for delta, rank in expected.items():
        check(module.quantile_rank(512, delta) == rank, "exact_512_rank")
    check(module.threshold([F()] * 512, F(1, 1000))["threshold"] == "1/1",
          "no_clamping_infinite_rank")
    for m in range(1, 35):
        for delta in (F(1, 2), F(1, 5), F(1, 20)):
            for gamma in (F(1, 2), F(1, 10), F(1, 1000)):
                k = module.tolerance_rank(m, delta, gamma)
                brute = [sum((F(math.comb(m, j))*(1-delta)**j*delta**(m-j)
                              for j in range(i, m+1)), F()) for i in range(1, m+2)]
                expected_k = next(i for i, tail in enumerate(brute, 1) if tail <= gamma)
                check(k == expected_k, "binomial_tolerance_rank")
    class Toy:
        root = (0, "root")
        def key(self, state): return repr(state)
        def tick(self, state): return state[0]
        def legal(self, state): return (True, state[0] == 0, state[0] == 0, False, True, True)
        def successors(self, state, action): return [(1, "low" if action == 1 else "unvisited_high")]
        def probabilities(self, state):
            model = module.ProbabilityInterval(F(3, 4), F(3, 4))
            target = F(1, 4) if state[1] == "unvisited_high" else F(3, 4)
            return model, module.ProbabilityInterval(target, target)
    result = module.enumerate_world_score(Toy())
    check(result["score_upper"] == "1/2" and result["completed_states"] == 3,
          "all_actions_includes_unvisited_state")
    check(result["complete_relative_to_frozen_callbacks"], "finite_closure_complete")
    capped = module.enumerate_world_score(Toy(), max_states=2)
    check(capped["score_upper"] == "1/1" and capped["incomplete_world_retained"],
          "incomplete_world_retained_at_global_upper")
    class Unavailable(Toy):
        def probabilities(self, state):
            if state[1] == "unvisited_high":
                raise module.LocalScoreUnavailable("synthetic declared score failure")
            return super().probabilities(state)
    missing = module.enumerate_world_score(Unavailable())
    check(missing["score_upper"] == "1/1" and not missing["complete_relative_to_frozen_callbacks"],
          "local_unavailable_conservative")
    class Bug(Toy):
        def probabilities(self, state): raise KeyError("synthetic programming bug")
    try:
        module.enumerate_world_score(Bug())
    except KeyError:
        check(True, "unknown_error_not_swallowed")
    else:
        raise AssertionError("unknown error swallowed")
    for parent in range(6):
        for p in (F(i, 8) for i in range(9)):
            for q in (F(), F(1, 8), F(1, 2), F(1)):
                interval = module.ProbabilityInterval(p, p)
                decision = module.guarded_submit(parent, interval, q)
                if parent < 4:
                    check(decision["action"] == parent, "stop_continuation_preserved")
                else:
                    for truth in (F(i, 16) for i in range(17)):
                        if abs(p-truth) > q:
                            continue
                        chosen = decision["action"]
                        old_correct = truth if parent == 5 else 1-truth
                        new_correct = truth if chosen == 5 else 1-truth
                        check(new_correct >= old_correct, "covered_side_FOSD")
    uncertain = module.guarded_submit(4, module.ProbabilityInterval(F(3, 4), F(3, 4)), F(1, 4))
    check(uncertain["action"] == 4 and not uncertain["certified_on_world_coverage_event"],
          "half_tie_fallback_uncertified")
    bad = module.conservative_population_loss(F(1, 1000))
    check(F(bad["J_difference_lower"]) == F(-12, 1000), "rare_tail_NDU_bound")
    for value in (float("nan"), float("inf"), -0.1, 1.1):
        try:
            module.ProbabilityInterval.machine_point(value)
        except module.LocalScoreUnavailable:
            check(True, "invalid_probability_rejected")
        else:
            raise AssertionError("invalid probability accepted")
    resolution = []
    for delta in (F(1, 20), F(1, 100), F(1, 1000), F(1, 10000)):
        gamma = F(1, 2000)
        resolution.append({"delta": module.text(delta), "m": 512,
                           "marginal_rank": module.quantile_rank(512, delta),
                           "tolerance_gamma": module.text(gamma),
                           "tolerance_rank": module.tolerance_rank(512, delta, gamma),
                           "minimum_nonvacuous_marginal_m": delta.denominator//delta.numerator-1,
                           "population_downside_if_covered_as_assumed":
                           module.conservative_population_loss(delta)})
    folder = Path(__file__).resolve().parent
    result = {"schema": "whole-world-calibration-synthetic-qualification-v1",
              "checks": dict(counts), "total_checks": sum(counts.values()),
              "new_Hepta_worlds": 0, "new_Actor_calls": 0,
              "new_Hepta_probability_evaluations": 0, "entropy_acquisitions": 0,
              "actual_Hepta_adapter_execution_qualified": False,
              "calibration_or_coverage_certificate_created": False,
              "external_exchangeability_verified": False,
              "CPU_seconds": time.process_time()-started, "resolution": resolution,
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (Path(module.__file__), Path(__file__),
                                          folder/"hepta_whole_world_adapter.py")}}
    output = folder/"SYNTHETIC_QUALIFICATION.public.json"
    if output.exists(): raise FileExistsError(output)
    output.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
