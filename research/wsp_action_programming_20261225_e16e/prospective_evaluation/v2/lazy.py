from collections import Counter, defaultdict
from fractions import Fraction
import math
import time
import numpy as np
from common import require, wire
from engine import LABELS, actor_features


class ReachableWorld:
    def __init__(self, public, interfaces, actor, risk, feature_rows, policy, parameters, eta, limits):
        self.public, self.interfaces, self.actor = public, interfaces, actor
        self.risk, self.feature_rows, self.policy, self.parameters, self.eta = risk, feature_rows, policy, parameters, eta
        self.limits, self.counts, self.phases = limits, Counter(), defaultdict(float)
        self.zero_delta = np.zeros((3, 53))
        own = interfaces.planning["OwnTableLaw"](actor, interfaces.ctx)
        self.oracles = {name: interfaces.ctx.Oracle(public, law, actor.artifact["confusion"]) for name, law in (("learned", own), ("independent", interfaces.ctx.law))}
        self.states, self.augmented, self.actor_cache, self.features, self.actions = {}, set(), {}, {}, {}
        self.posteriors, self.edge_cache, self.edge_words, self.visits = {}, {}, {}, []
        self.root = self.register(interfaces.ctx.initial(public))

    def register(self, state):
        key = wire(state)
        if key not in self.states:
            require(len(self.states) < self.limits["maximum_physical_states_per_world"], "PHYSICAL_STATE_CAP")
            self.states[key] = state
            self.counts["unique_physical_states"] += 1
        return key

    def augment_key(self, key, fee):
        require(0 <= fee <= 2, "EXACT_FEE_DOMAIN")
        self.augmented.add((key, fee))
        require(len(self.augmented) <= self.limits["maximum_augmented_states_per_world"], "AUGMENTED_STATE_CAP")

    def posterior(self, law, key):
        cache_key = (law, key)
        if cache_key not in self.posteriors:
            value = float(self.oracles[law].posterior(self.states[key]))
            require(math.isfinite(value) and 0 <= value <= 1, "POSTERIOR_DOMAIN")
            self.posteriors[cache_key] = value
            self.counts[law + "_posterior_calls"] += 1
        return Fraction(self.posteriors[cache_key])

    def action(self, label, key, fee):
        cache_key = (label, key, fee)
        self.augment_key(key, fee)
        if cache_key in self.actions:
            self.counts["action_cache_hits"] += 1
            return self.actions[cache_key]
        checkpoint = time.process_time()
        state = self.states[key]
        mask = self.interfaces.ctx.legal(self.public, state)
        if key not in self.actor_cache:
            world = dict(public=self.public, states=[state], masks=[mask])
            self.actor_cache[key] = actor_features(world, self.actor)
            self.counts["full_original_Actor_predict_calls"] += 1
            self.counts["Actor_head_words_checked"] += 4
        hidden, parent, original_action = self.actor_cache[key]
        self.phases["original_Actor_and_head"] += time.process_time() - checkpoint
        checkpoint = time.process_time()
        if label == "e6":
            selected = int(original_action[0])
        else:
            if (key, fee) not in self.features:
                world = dict(public=self.public, states=[state], masks=[mask])
                physical, features = self.feature_rows(np, hidden, world, [(0, fee)], self.eta)
                self.features[key, fee] = features[0]
                self.counts["exact_feature_rows"] += 1
            delta = self.zero_delta if label == "zero159" else self.parameters[label]
            selected, scores = self.policy.action(np, parent[0, :3], 0.0, self.features[key, fee], self.posterior("learned", key), mask, "direct159", delta)
            self.counts["original_single_state_decoder_calls"] += 1
        require(mask[selected], "POLICY_LEGALITY")
        self.actions[cache_key] = selected
        self.counts["unique_policy_state_fee_actions"] += 1
        self.phases["own_posterior_features_and_actions"] += time.process_time() - checkpoint
        return selected

    def edges(self, law, key, action):
        cache_key = (law, key, action)
        if cache_key in self.edge_cache:
            self.counts["selected_edge_cache_hits"] += 1
            return self.edge_cache[cache_key]
        state = self.states[key]
        raw = self.interfaces.ctx.outcomes(self.public, state, action, self.oracles[law])
        require(0 < len(raw) <= self.limits["maximum_raw_outcomes_per_selected_action"], "OUTCOME_CAP")
        total, float_total, converted = Fraction(), 0.0, []
        for probability, completion in raw:
            value = float(probability)
            require(math.isfinite(value) and value >= 0, "RAW_PROBABILITY")
            converted.append((value, Fraction(value), completion))
            total += Fraction(value)
            float_total += probability
        require(total > 0 and abs(float_total - 1) < 2e-11, "SOURCE_ROW_NORMALIZATION")
        edges, words = [], []
        for raw_probability, probability, completion in converted:
            self.counts["raw_selected_outcome_branches"] += 1
            if probability == 0:
                self.counts["zero_probability_branches_excluded"] += 1
                continue
            after = self.interfaces.ctx.successor(self.public, state, action, completion)
            raw_fee = float(after["charges"] - state["charges"])
            require(after["tick"] == state["tick"] + 1 and raw_fee >= 0 and math.isfinite(raw_fee), "SOURCE_TRANSITION_FEE")
            child, cost = self.register(after), Fraction(raw_fee)
            edges.append((probability / total, child, cost))
            words.append((raw_probability, probability / total, child, raw_fee))
            self.counts["positive_branches_constructed"] += 1
        require(sum((probability for probability, child, cost in edges), Fraction()) == 1, "NORMALIZED_SELECTED_EDGES")
        self.edge_cache[cache_key], self.edge_words[cache_key] = edges, words
        return edges

    def evaluate(self, law, label):
        levels = [defaultdict(Fraction) for tick in range(7)]
        levels[0][self.root, Fraction()] = Fraction(1)
        payoff = defaultdict(Fraction)
        calls = fees = completion = Fraction()
        for tick, entries in enumerate(levels):
            for (key, fee), mass in sorted(entries.items()):
                require(mass > 0 and self.states[key]["tick"] == tick, "POSITIVE_OCCUPANCY_ONLY")
                selected = self.action(label, key, fee)
                self.visits.append((law, label, key, fee, selected))
                checkpoint = time.process_time()
                calls = self.risk.bounded(calls + mass)
                if selected == 0:
                    payoff[-fee] = self.risk.bounded(payoff[-fee] + mass)
                elif selected in (4, 5):
                    posterior = self.posterior(law, key)
                    correct = posterior if selected == 5 else 1 - posterior
                    payoff[1 - fee] = self.risk.bounded(payoff[1 - fee] + mass * correct)
                    payoff[-1 - fee] = self.risk.bounded(payoff[-1 - fee] + mass * (1 - correct))
                    completion += mass
                else:
                    edge_started = time.process_time()
                    edges = self.edges(law, key, selected)
                    self.phases["on_demand_source_transitions"] += time.process_time() - edge_started
                    for probability, child, cost in edges:
                        next_fee = self.risk.bounded(fee + cost)
                        self.augment_key(child, next_fee)
                        levels[tick + 1][child, next_fee] = self.risk.bounded(levels[tick + 1][child, next_fee] + mass * probability)
                        fees = self.risk.bounded(fees + mass * probability * cost)
                        self.counts["positive_flow_edge_visits"] += 1
                self.phases["flow_including_transition_lookup"] += time.process_time() - checkpoint
                self.counts["positive_decision_visits"] += 1
        payoff = {reward: mass for reward, mass in payoff.items() if mass}
        require(sum(payoff.values(), Fraction()) == 1 and 1 <= calls <= 7 and all(-3 <= reward <= 1 for reward in payoff), "EXACT_PMF_MASS_SUPPORT")
        mean = self.risk.bounded(sum((reward * mass for reward, mass in payoff.items()), Fraction()))
        self.counts["exact_PMF_computations"] += 1
        return dict(payoff=payoff, mean=mean, calls=calls, fees=fees, completion=completion)

    def all_policies(self):
        return {law: {label: self.evaluate(law, label) for label in LABELS} for law in ("learned", "independent")}
