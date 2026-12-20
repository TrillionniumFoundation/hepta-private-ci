"""Exact finite counterexample: seal observed bytes versus generate terminal bytes.

This is a mathematical reference, not a runtime owner, publication grant, neural
experiment or substitute for the retained v4 results. No data labels are read.
"""
import argparse
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time
from zoneinfo import ZoneInfo


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class Outcome:
    probability: Fraction
    payload: bytes
    quality: Fraction
    utility_charge: Fraction

    @property
    def reward(self):
        return self.quality - self.utility_charge


def certainty_equivalent(law, rho):
    require(sum(item.probability for item in law) == 1, "probability mass differs")
    require(all(item.probability > 0 for item in law), "positive support required")
    if rho == 0:
        value = sum(item.probability * item.reward for item in law)
        return float(value), str(value)
    with localcontext() as context:
        context.prec = 80
        risk = Decimal(rho.numerator) / Decimal(rho.denominator)
        moment = sum((Decimal(item.probability.numerator) / Decimal(item.probability.denominator)) *
                     (-risk * Decimal(item.reward.numerator) / Decimal(item.reward.denominator)).exp()
                     for item in law)
        exact = -moment.ln() / risk
    approximate = -math.log(math.fsum(float(item.probability) * math.exp(-float(rho*item.reward))
                                     for item in law)) / float(rho)
    require(abs(float(exact)-approximate) < 2e-14, "independent scalar arithmetic differs")
    return float(exact), str(exact)


def best(laws, rho):
    values = {action: certainty_equivalent(law, rho)[0] for action, law in laws.items()}
    return max(values, key=values.get), values


def render(law):
    return [{"probability": str(item.probability), "payload": item.payload.decode("ascii"),
             "quality": str(item.quality), "utility_charge": str(item.utility_charge),
             "net_reward": str(item.reward)} for item in law]


def verify():
    original = b'{"answer":"retained candidate"}'
    bad_candidate = b'{"answer":"weaker candidate"}'
    seal_good = [Outcome(Fraction(1), original, Fraction(9, 10), Fraction(1, 100))]
    seal_bad = [Outcome(Fraction(1), bad_candidate, Fraction(1, 10), Fraction(1, 100))]
    generate = [Outcome(Fraction(1, 2), b'{"answer":"new good"}', Fraction(1), Fraction(1, 20)),
                Outcome(Fraction(1, 2), b'{"answer":"new bad"}', Fraction(0), Fraction(1, 20))]
    refine_seal = [Outcome(Fraction(1), b'{"answer":"refined candidate"}', Fraction(7, 10), Fraction(1, 10))]
    mask = lambda payload: tuple(sorted(json.loads(payload)))
    require(len({mask(item.payload) for law in (seal_good, seal_bad, generate, refine_seal) for item in law}) == 1,
            "counterexample must keep the same structural fields")
    results = []
    for rho in (Fraction(0), Fraction(1), Fraction(2), Fraction(5)):
        wrong, declared = best({"generate_terminal": seal_good, "refine_then_seal": refine_seal}, rho)
        correct, actual = best({"generate_terminal": generate, "refine_then_seal": refine_seal}, rho)
        observed, with_seal = best({"seal_observed": seal_good, "generate_terminal": generate,
                                   "refine_then_seal": refine_seal}, rho)
        weak, weak_values = best({"seal_observed": seal_bad, "refine_then_seal": refine_seal}, rho)
        require(wrong == "generate_terminal" and correct == "refine_then_seal"
                and observed == "seal_observed" and weak == "refine_then_seal", "counterexample did not separate actions")
        realized = certainty_equivalent(generate, rho)
        require(actual[correct] > realized[0] and with_seal[observed] > realized[0], "missing decision regret")
        require(seal_good[0].payload is original and all(item.payload != original for item in generate),
                "reference seal mutated or regenerated its observed candidate")
        results.append({"rho": str(rho), "incorrect_declared_values": declared, "incorrect_choice": wrong,
                        "actual_values_for_regeneration_contract": actual, "correct_regeneration_choice": correct,
                        "actual_wrong_choice_ce": realized[0], "actual_wrong_choice_decimal80_or_exact": realized[1],
                        "regret_within_regeneration_contract": actual[correct]-realized[0],
                        "values_with_explicit_observed_seal": with_seal, "observed_seal_choice": observed,
                        "loss_relative_to_available_observed_seal": with_seal[observed]-realized[0],
                        "same_field_mask_weak_candidate_values": weak_values, "weak_candidate_choice": weak})
    # A terminal random generation can be collapsed to a scalar only after its
    # own conditional exponential moment is computed for the same rho.
    collapsed = []
    for rho in (Fraction(1), Fraction(2), Fraction(5)):
        value, precise = certainty_equivalent(generate, rho)
        with localcontext() as context:
            context.prec = 80
            risk = Decimal(rho.numerator) / Decimal(rho.denominator)
            moment = sum((Decimal(x.probability.numerator) / Decimal(x.probability.denominator)) *
                         (-risk * Decimal(x.reward.numerator) / Decimal(x.reward.denominator)).exp() for x in generate)
            recovered = (-risk * Decimal(precise)).exp()
            require(abs(moment-recovered) < Decimal("1e-75"), "terminal CE collapse does not preserve its moment")
        collapsed.append({"rho": str(rho), "conditional_terminal_ce": value,
                          "exponential_moment_preserved": True,
                          "same_as_retained_candidate_value": False})
    # A small two-stage tree checks dynamic nesting and terminal conditional laws.
    rho = Fraction(2)
    continuations = {"high": {"seal": seal_good, "regenerate": generate},
                     "low": {"seal": seal_bad, "regenerate": generate}}
    prefix_cost = Fraction(1, 50)
    policies = []
    for high in ("seal", "regenerate"):
        for low in ("seal", "regenerate"):
            law = [Outcome(item.probability/2, item.payload, item.quality, item.utility_charge+prefix_cost)
                   for state, action in (("high", high), ("low", low)) for item in continuations[state][action]]
            policies.append({"high_action": high, "low_action": low, "path_ce": certainty_equivalent(law, rho)[0]})
    exact = max(policies, key=lambda item: item["path_ce"])
    values = [best(continuations[state], rho) for state in ("high", "low")]
    nested = -math.log(sum(math.exp(-2*(max(v.values())-float(prefix_cost))) / 2 for _, v in values)) / 2
    require(abs(nested-exact["path_ce"]) < 2e-14 and (exact["high_action"], exact["low_action"]) == ("seal", "regenerate"),
            "dynamic conditional terminal law differs from full path enumeration")
    return {"schema": "hepta.ndu.terminal-action-semantics-check.v1", "passed": True,
            "no_model_calls": True, "no_natural_targets": True, "no_runtime_or_publication_authority": True,
            "laws": {"seal_observed_high": render(seal_good), "seal_observed_low": render(seal_bad),
                     "generate_terminal": render(generate), "refine_then_seal": render(refine_seal)},
            "all_outputs_have_the_same_field_mask": True, "comparisons": results,
            "conditional_terminal_collapses": collapsed,
            "dynamic_policy_enumeration": policies, "dynamic_best": exact, "dynamic_nested_value": nested,
            "seal_reference": {"payload_sha256": hashlib.sha256(original).hexdigest(), "new_generation_calls": 0,
                               "same_original_byte_object": True, "actual_publication_performed": False}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "preserve prior executions; select a new output")
    started, wall, cpu = datetime.now(ZoneInfo("America/New_York")).isoformat(), time.perf_counter(), time.process_time()
    result = verify()
    result.update(started_at=started, completed_at=datetime.now(ZoneInfo("America/New_York")).isoformat(),
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps({"passed": True, "rho2": result["comparisons"][2], "dynamic_best": result["dynamic_best"]}))
