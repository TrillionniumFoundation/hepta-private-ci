"""Grid-exact reset selection for the fixed continuous regeneration model.

D=beta=s=h=1; a=k/2**q in [1/4, 1].
Rewards: low_reward * 1_{activity<1} and constant age_reward in refractory age.
Protection: physical-time age and active-tail occupancy caps.
"""
from dataclasses import dataclass
from fractions import Fraction
import re
from rational_intervals import Arithmetic, Refusal, interval_json, point


@dataclass(frozen=True)
class Request:
    grid_bits: int
    old_index: int
    low_reward: Fraction
    age_reward: Fraction
    age_cap: Fraction
    tail_cap: Fraction
    exp_terms: int

    @classmethod
    def parse(cls, value):
        fields = {"model", "grid_bits", "old_index", "low_reward", "age_reward",
                  "age_cap", "tail_cap", "exp_terms"}
        if not isinstance(value, dict) or set(value) != fields:
            raise Refusal("REQUEST_SCHEMA")
        if value["model"] != {"D": "1", "beta": "1", "s": "1", "h": "1"}:
            raise Refusal("MODEL_SCOPE")
        q = value["grid_bits"]
        if type(q) is not int or not 2 <= q <= 12:
            raise Refusal("GRID_SCOPE")
        scale = 1 << q
        old = value["old_index"]
        if type(old) is not int or not scale // 4 <= old <= scale:
            raise Refusal("OLD_PARAMETER_SCOPE")
        order = value["exp_terms"]
        if type(order) is not int or not 1 <= order <= 64:
            raise Refusal("EXP_ORDER")
        parsed = {}
        for name in ("low_reward", "age_reward", "age_cap", "tail_cap"):
            raw = value[name]
            if not isinstance(raw, str) or len(raw) > 40 or not re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", raw):
                raise Refusal("RATIONAL_ENCODING", name)
            item = Fraction(raw)
            if max(abs(item.numerator).bit_length(), item.denominator.bit_length()) > 32:
                raise Refusal("INPUT_WIDTH", name)
            parsed[name] = item
        if not -1 <= parsed["low_reward"] <= 1 or not -1 <= parsed["age_reward"] <= 1:
            raise Refusal("REWARD_SCOPE")
        if not 0 < parsed["age_cap"] <= 1 or not 0 <= parsed["tail_cap"] <= 1:
            raise Refusal("PROTECTION_SCOPE")
        return cls(q, old, parsed["low_reward"], parsed["age_reward"],
                   parsed["age_cap"], parsed["tail_cap"], order)


class ResetOptimizer:
    def __init__(self, request, meter):
        self.request = request
        self.meter = meter
        self.math = Arithmetic(meter)
        self.scale = 1 << request.grid_bits
        self.cache = {}
        self.events = []
        self.provisional = None
        self.e_minus_one = self.math.div_positive_interval(
            point(1), self.math.exp_positive(Fraction(1), request.exp_terms))

    def metrics(self, index):
        if index in self.cache:
            self.meter.event("candidate_cache_hit")
            return self.cache[index]
        self.meter.event("candidate_evaluation")
        m, r = self.math, self.request
        a = Fraction(index, self.scale)
        total = m.add(Fraction(1), a)
        exp_a = m.exp_positive(a, r.exp_terms)
        cycle_tail = m.mul_interval(self.e_minus_one, m.sub_interval(exp_a, point(1)))
        cycle_low = m.sub_interval(point(a), cycle_tail)
        age = m.div(Fraction(1), total)
        tail = m.div_positive_interval(cycle_tail, point(total))
        low = m.div_positive_interval(cycle_low, point(total))
        reward = m.add_interval(m.mul_interval(point(r.low_reward), low),
                                m.mul_interval(point(r.age_reward), point(age)))
        exp_a_minus_one = m.mul_interval(self.e_minus_one, exp_a)
        h = m.sub_interval(
            m.mul_interval(point(r.low_reward),
                m.sub_interval(m.sub_interval(point(1), self.e_minus_one),
                               m.mul_interval(point(a), exp_a_minus_one))),
            point(r.age_reward))
        result = {"a": a, "age": age, "tail": tail, "low": low, "value": reward, "h": h}
        self.cache[index] = result
        self.events.append({"index": index, "a": str(a), "age": str(age),
                            "tail": interval_json(tail), "low": interval_json(low),
                            "value": interval_json(reward), "h": interval_json(h)})
        return result

    def tail_feasible(self, index):
        value = self.metrics(index)["tail"]
        if self.math.cmp(value[1], self.request.tail_cap) <= 0:
            return True
        if self.math.cmp(value[0], self.request.tail_cap) > 0:
            return False
        raise Refusal("UNCERTAIN_PROTECTION", str(index))

    def derivative_sign(self, index):
        value = self.metrics(index)["h"]
        if self.math.cmp(value[0], Fraction(0)) > 0:
            return 1
        if self.math.cmp(value[1], Fraction(0)) < 0:
            return -1
        if value == point(0):
            return 0
        raise Refusal("UNCERTAIN_DERIVATIVE", str(index))

    def choose(self, indices):
        indices = sorted(set(indices))
        winner = indices[0]
        for candidate in indices[1:]:
            left = self.metrics(candidate)["value"]
            right = self.metrics(winner)["value"]
            if self.math.cmp(left[0], right[1]) > 0:
                winner = candidate
            elif self.math.cmp(right[0], left[1]) > 0:
                pass
            elif left[0] == left[1] == right[0] == right[1]:
                rank = lambda k: (k != self.request.old_index, k)
                winner = min(candidate, winner, key=rank)
            else:
                raise Refusal("UNCERTAIN_OBJECTIVE_COMPARISON")
        return winner

    def solve(self):
        m, r = self.math, self.request
        threshold = m.mul(Fraction(self.scale),
                          m.sub(m.div(Fraction(1), r.age_cap), Fraction(1)))
        self.meter.event("integer_ceiling")
        minimum = -((-threshold.numerator) // threshold.denominator)
        lower, upper = max(self.scale // 4, minimum), self.scale
        if lower > upper:
            raise Refusal("INFEASIBLE_AGE")
        if not self.tail_feasible(lower):
            raise Refusal("INFEASIBLE_TAIL")
        if not self.tail_feasible(upper):
            left, right = lower, upper
            while right - left > 1:
                self.meter.event("tail_bisection")
                middle = (left + right) // 2
                if self.tail_feasible(middle):
                    left = middle
                else:
                    right = middle
            upper = left
        if not lower <= r.old_index <= upper:
            raise Refusal("BASELINE_NOT_FEASIBLE")
        if lower == upper:
            candidates = [lower]
        elif r.low_reward == 0 and r.age_reward == 0:
            candidates = [r.old_index]
        elif r.low_reward < 0:
            candidates = [lower, upper]
        elif r.low_reward == 0:
            candidates = [lower if r.age_reward > 0 else upper]
        else:
            left_sign, right_sign = self.derivative_sign(lower), self.derivative_sign(upper)
            if left_sign <= 0:
                candidates = [lower]
            elif right_sign >= 0:
                candidates = [upper]
            else:
                left, right = lower, upper
                candidates = None
                while right - left > 1:
                    self.meter.event("derivative_bisection")
                    middle = (left + right) // 2
                    sign = self.derivative_sign(middle)
                    if sign == 0:
                        candidates = [middle]
                        break
                    if sign > 0:
                        left = middle
                    else:
                        right = middle
                if candidates is None:
                    candidates = [left, right]
        winner = self.choose(candidates)
        selected, baseline = self.metrics(winner), self.metrics(r.old_index)
        gain = point(0) if winner == r.old_index else m.sub_interval(selected["value"], baseline["value"])
        if m.cmp(gain[0], Fraction(0)) < 0:
            raise Refusal("UNCERTAIN_IMPROVEMENT")
        if not self.tail_feasible(winner) or m.cmp(selected["age"], r.age_cap) > 0:
            raise Refusal("FINAL_PROTECTION")
        continuous_gap = m.div(m.mul(Fraction(16, 25), m.add(abs(r.low_reward), abs(r.age_reward))), Fraction(self.scale))
        self.provisional = {
            "old_index": r.old_index, "new_index": winner, "grid_bits": r.grid_bits,
            "a": str(selected["a"]), "feasible_minimum": lower, "feasible_maximum": upper,
            "compared_maximum_candidates": candidates, "objective": interval_json(selected["value"]),
            "baseline_objective": interval_json(baseline["value"]), "gain": interval_json(gain),
            "age": str(selected["age"]), "tail": interval_json(selected["tail"]),
            "continuous_grid_gap_upper": str(continuous_gap),
            "parameter_written": False, "owner_authority": False,
        }
        self.meter.event("final_gate")
        return dict(self.provisional)
