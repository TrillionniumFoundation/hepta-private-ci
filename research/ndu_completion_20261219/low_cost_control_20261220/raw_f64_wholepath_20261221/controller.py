"""Common decisions, liabilities and fallback for two integer implementations."""
from time import perf_counter_ns

import numpy as np

from numeric import feature_storage, f64_action, numpy_scores, require, strict_action

BASE, TEXT, IMAGE, DOT, UNIT = 5792, 3200, 4928, 288, 18000
CONFIGS = ("static_T", "legacy_F64_softmax", "F64_direct_logits", "guarded_NumPy", "guarded_HIA_fused")


def reserve_for(config):
    require(config in CONFIGS, "Unknown frozen configuration")
    return 0 if config == "static_T" else 576 if config.startswith("guarded_") else DOT


def liability_menu(used, spent, budget, reserve):
    require(len(used) == 2 and all(type(v) is bool for v in used) and not all(used)
            and type(spent) is type(budget) is type(reserve) is int
            and min(spent, budget) >= 0 and reserve in (DOT, 2 * DOT), "Physical pre-decision state")
    require(spent + reserve <= budget, "Entire current decision responsibility must fit")
    return [True,
            not used[0] and spent + reserve + TEXT + (0 if used[1] else reserve) <= budget,
            not used[1] and spent + reserve + IMAGE + (0 if used[0] else reserve) <= budget]


class DecisionFailure(RuntimeError):
    def __init__(self, record):
        super().__init__("Decision failed; no retry or unplanned fallback")
        self.record = record


class Controller:
    def __init__(self, config, profile, native=None):
        require(config in CONFIGS[1:], "Static route does not construct an actor")
        require((native is not None) == (config == "guarded_HIA_fused"), "Exactly one declared native backend")
        self.config, self.profile, self.native = config, profile, native
        self.reserve = reserve_for(config)

    def choose(self, x, used, spent, budget=UNIT):
        feature_storage(x)
        require(list(x[90:92]) == list(used) and x[92] == (budget - spent) / UNIT,
                "Actual spending and fixed-unit feature coordinate must agree")
        legal = liability_menu(used, spent, budget, self.reserve)
        record = dict(used_before=list(used), spent_before=spent, budget=budget,
            legal=legal, decision_reserve=self.reserve, profile_sha256=self.profile.sha256,
            integer_dot_calls=0, f64_dot_calls=0, integer_scores=None,
            strict_action_condition=False, source_status=None,
            f64_logits_f64_le_hex=None, f64_probabilities_f64_le_hex=None,
            implementation=dict(config=self.config, native_calls=0, backend_wall_ns=0, fallback_wall_ns=0))
        try:
            scores, passed, logits, probability = None, False, None, None
            if self.config.startswith("guarded_"):
                begin = perf_counter_ns()
                if self.native is not None:
                    record["implementation"]["native_calls"] = 1
                    status, scores = self.native.scores(x)
                else:
                    status, scores = numpy_scores(x, self.profile)
                record["implementation"]["backend_wall_ns"] = perf_counter_ns() - begin
                record["source_status"] = status
                require(type(status) is int and status in (0, 16),
                        "Only finite remaining-coordinate fast-domain refusal may fall back")
                if status == 0:
                    record["integer_dot_calls"] = 1
                    action, passed = strict_action(scores, legal, self.profile)
                if not passed:
                    begin = perf_counter_ns()
                    action, logits, probability = f64_action(x, self.profile, legal)
                    record["implementation"]["fallback_wall_ns"] = perf_counter_ns() - begin
                    record["f64_dot_calls"] = 1
                mode = "integer_strict" if passed else "f64_remaining" if status == 16 else "f64_margin"
            else:
                direct = self.config == "F64_direct_logits"
                action, logits, probability = f64_action(x, self.profile, legal, direct)
                record["f64_dot_calls"] = 1
                mode = "direct_logits" if direct else "legacy_softmax"
            charged = DOT * (record["integer_dot_calls"] + record["f64_dot_calls"])
            require(charged in (DOT, 2 * DOT) and charged <= self.reserve
                    and spent + charged <= budget and legal[action], "Actual admitted decision fee")
            record.update(action=action, mode=mode, integer_scores=list(scores) if scores is not None else None,
                strict_action_condition=passed, actual_actor_macs=charged, spent_after=spent + charged,
                f64_logits_f64_le_hex=None if logits is None else logits.astype("<f8", copy=False).tobytes().hex(),
                f64_probabilities_f64_le_hex=None if probability is None else probability.astype("<f8", copy=False).tobytes().hex())
            return record
        except BaseException as error:
            record.update(error_type=type(error).__name__, error=str(error), completion_unknown=True)
            if self.native is not None:
                record["native_failure_observation"] = self.native.last_call
            raise DecisionFailure(record) from error
