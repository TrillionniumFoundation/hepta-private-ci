"""Actual integer-q+ root-mixture gate; no mean-conditional CE substitution."""
from fractions import Fraction as F
from exact_law import DENOMINATOR, fraction_hex
from forward_ledger import need
from interval_math import Interval as I, ZERO, ceil_div, ce
from hard_mac_actual import live

METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
FLAGS = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases",
         "reward_decreases", "MAC_increases", "correctness_decreases", "pixel_error_increases")


def actual_moment(arrays, metrics, cache):
    numerators = metrics["law"][1]
    rewards = tuple(F.from_float(float(v)) for v in arrays["reward"])
    need(len(numerators) == len(rewards) == 320
         and all(type(n) is int and n >= 0 for n in numerators)
         and sum(numerators) == DENOMINATOR and all(r in cache for r in rewards),
         "full_endpoint_moment_sources")
    low = sum(n * cache[r].lo for n, r in zip(numerators, rewards))
    high = sum(n * cache[r].hi for n, r in zip(numerators, rewards))
    result = I(low // DENOMINATOR, ceil_div(high, DENOMINATOR))
    need(result.lo > 0 and ce(result) == metrics["interval"], "same_actual_leaf_CE")
    return result


class RootAcceptance:
    def __init__(self, seed, work):
        need(seed in (7103, 8207, 9301), "fixed_seed")
        self.seed, self.rows, self.ids, self.finished = seed, 0, [], False
        self.work, self.integer_MAC_sum, self.last_MAC_identity = work, F(0), None
        self.moments = {"baseline": ZERO, "candidate": ZERO}
        self.means = {role: {k: F(0) for k in METRICS} for role in self.moments}
        self.conditional_gain, self.negatives = ZERO, {k: [] for k in FLAGS}

    def add(self, index, identifier, arrays, metrics, cache, pair):
        need(not self.finished and type(index) is int and index == self.rows and index < 512
             and type(identifier) is int and identifier not in self.ids
             and set(arrays) == set(metrics) == {"baseline", "candidate"}, "root_context_order")
        row_moments = {}
        for role in ("baseline", "candidate"):
            moment = actual_moment(arrays[role], metrics[role], cache)
            self.moments[role] = self.moments[role] + moment
            row_moments[role] = moment.record()
            for key in METRICS:
                self.means[role][key] += metrics[role]["means"][key]
        cost_proof, cost_delta = live(index, identifier, arrays, metrics)
        self.integer_MAC_sum += cost_delta
        self.last_MAC_identity = cost_proof
        self.work.proof["mac_integer_identity_rows"] += 1
        self.work.proof["mac_integer_prefix_terms"] += 10
        self.conditional_gain = self.conditional_gain + pair["gain"]
        need(set(pair["record"]["negative_or_unresolved"]) == set(FLAGS), "all_row_negatives")
        for name, flag in pair["record"]["negative_or_unresolved"].items():
            need(type(flag) is bool, "boolean_negative_flag")
            if flag:
                self.negatives[name].append(dict(input_index=index, identifier=identifier))
        self.ids.append(identifier)
        self.rows += 1
        return row_moments

    def finish(self):
        need(not self.finished and self.rows == 512 and len(set(self.ids)) == 512, "all_root_contexts")
        self.finished = True
        moments = {role: value.over(512) for role, value in self.moments.items()}
        roots = {role: ce(value) for role, value in moments.items()}
        means = {role: {key: value / 512 for key, value in table.items()}
                 for role, table in self.means.items()}
        delta = {k: means["candidate"][k] - means["baseline"][k] for k in METRICS}
        need(delta["macs"] == self.integer_MAC_sum / 512, "full_mean_integer_MAC_identity")
        gain = roots["candidate"] - roots["baseline"]
        gates = dict(root_net_CE_strict_increase=gain.lo > 0,
                     mean_quality_nondecrease=delta["quality"] >= 0,
                     mean_pixel_error_nonincrease=delta["pixel_error"] <= 0)
        return dict(schema="hepta.root-law-bias.actual-acceptance.v1", seed=self.seed, rows=512,
            context_law="uniform over all 512 retained training IDs before revelation", input_ids=list(self.ids),
            root_moment={k: v.record() for k, v in moments.items()},
            root_net_CE={k: v.record() for k, v in roots.items()}, root_net_CE_gain=gain.record(),
            mean_conditional_net_CE_gain=self.conditional_gain.over(512).record(),
            mean_before={k: fraction_hex(v) for k, v in means["baseline"].items()},
            mean_after={k: fraction_hex(v) for k, v in means["candidate"].items()},
            mean_delta={k: fraction_hex(v) for k, v in delta.items()},
            integer_MAC_identity_verified=True, mean_integer_MAC_delta=fraction_hex(self.integer_MAC_sum / 512),
            MAC_scope="Actual q+ mean selected-path Linear MAC; evaluator and role-copy work is separate.",
            independent_acceptance_checks=gates, accepted_for_retained_training_domain=all(gates.values()),
            negative_counts={k: len(v) for k, v in self.negatives.items()}, negative_rows=self.negatives,
            pointwise_quality_nondecrease=not self.negatives["quality_decreases"],
            pointwise_pixel_error_nonincrease=not self.negatives["pixel_error_increases"],
            real_holdout_qualified=False, production_adopted=False,
            scope="Direct actual integer-q+ endpoints; fixed preferences, no old proposal or V3 bound.")
