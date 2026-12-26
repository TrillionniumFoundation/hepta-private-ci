"""Complete conditional PMFs of actual original Actor actions on fresh worlds.

No surrogate decoder, teacher feature, evaluation-law ID or exact fee is sent
to the policy callback. This source has not been executed on a real world.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
import math
from domain import LABELS, LAWS, MAX_ATOMS, bounded, need, wire


class ReachableOriginalPolicy:
    def __init__(self, public, interfaces, parent, independent, policy, counts, budget):
        need(callable(policy) and callable(budget), 'EXPLICIT_POLICY_AND_BUDGET')
        self.public, self.interfaces = public, interfaces
        self.policy, self.counts, self.budget = policy, counts, budget
        own = interfaces.planning['OwnTableLaw'](parent, interfaces.ctx)
        self.oracles = {'learned': interfaces.ctx.Oracle(public, own, parent.artifact['confusion']),
                        'independent': interfaces.ctx.Oracle(public, independent, parent.artifact['confusion'])}
        self.states, self.augmented = {}, set()
        self.actions, self.posteriors, self.edge_cache = {}, {}, {}
        self.root = self.register(interfaces.ctx.initial(public))
        self.root_public = wire(public)
        self.local = Counter()

    def register(self, state):
        need(type(state) is dict and type(state.get('tick')) is int and 0 <= state['tick'] <= 6,
             'ORIGINAL_FINITE_STATE_TICK')
        key = wire(state)
        if key not in self.states:
            need(len(self.states) < 5461, 'PER_WORLD_PHYSICAL_CAP')
            self.states[key] = state
            self.counts['unique_physical_states'] += 1
            self.budget(self.counts)
        return key

    def augment(self, key, fee):
        need(type(fee) is F and 0 <= fee <= 2 and key in self.states, 'EXACT_FEE_NOT_MODEL_FEATURE')
        if (key, fee) not in self.augmented:
            need(len(self.augmented) < 32768, 'PER_WORLD_AUGMENTED_CAP')
            self.augmented.add((key, fee))
            self.counts['unique_augmented_states'] += 1
            self.budget(self.counts)

    def action(self, label, key, fee):
        need(label in LABELS, 'FIXED_TWO_MODEL_LABELS')
        self.augment(key, fee)
        # Physical state already contains original F64 charges. Exact fee and
        # law are deliberately absent from this policy cache and callback.
        k = label, key
        if k in self.actions:
            self.counts['physical_policy_cache_hits'] += 1
            return self.actions[k]
        state = self.states[key]
        mask = self.interfaces.ctx.legal(self.public, state)
        need(type(mask) is list and len(mask) == 6 and all(type(v) is bool for v in mask)
             and any(mask), 'ORIGINAL_SIX_ACTION_MASK')
        self.counts['policy_callback_attempts'] += 1
        self.budget(self.counts)
        selected = self.policy(label, self.public, state, mask, key)
        self.counts['policy_callback_returns'] += 1
        need(type(selected) is int and 0 <= selected < 6 and mask[selected], 'ACTUAL_LEGAL_ACTION')
        need(wire(state) == key and wire(self.public) == self.root_public, 'POLICY_INPUTS_UNCHANGED')
        self.actions[k] = selected
        self.counts['unique_model_physical_actions'] += 1
        return selected

    def posterior(self, law, key):
        k = law, key
        if k not in self.posteriors:
            self.counts['evaluation_posterior_attempts'] += 1
            value = float(self.oracles[law].posterior(self.states[key]))
            self.counts['evaluation_posterior_returns'] += 1
            need(math.isfinite(value) and 0 <= value <= 1, 'TERMINAL_EVALUATION_PROBABILITY')
            self.posteriors[k] = F(value)
        return self.posteriors[k]

    def edges(self, law, key, action):
        cache_key = law, key, action
        if cache_key in self.edge_cache:
            self.counts['selected_edge_cache_hits'] += 1
            return self.edge_cache[cache_key]
        state = self.states[key]
        self.counts['original_outcomes_attempts'] += 1
        raw = self.interfaces.ctx.outcomes(self.public, state, action, self.oracles[law])
        self.counts['original_outcomes_returns'] += 1
        need(0 < len(raw) <= 3, 'THREE_ORIGINAL_OUTCOME_MAXIMUM')
        converted, total, float_total = [], F(), 0.
        for probability, completion in raw:
            value = float(probability)
            need(math.isfinite(value) and value >= 0, 'FINITE_NONNEGATIVE_F64_EDGE')
            converted.append((F(value), completion))
            total += F(value)
            float_total += probability
            self.counts['raw_selected_outcome_branches'] += 1
        need(total > 0 and abs(float_total - 1) < 2e-11, 'SOURCE_F64_ROW_MASS')
        result = []
        for mass, completion in converted:
            if not mass:
                self.counts['zero_probability_branches_excluded'] += 1
                continue
            self.counts['original_successor_attempts'] += 1
            child = self.interfaces.ctx.successor(self.public, state, action, completion)
            self.counts['original_successor_returns'] += 1
            cost = float(child['charges'] - state['charges'])
            need(child['tick'] == state['tick'] + 1 and math.isfinite(cost) and cost >= 0,
                 'SOURCE_ORIGINAL_CHARGES_DIFFERENCE')
            result.append((bounded(mass / total), self.register(child), F(cost)))
            self.counts['positive_branches_constructed'] += 1
            self.budget(self.counts)
        need(sum((p for p, child, cost in result), F()) == 1, 'EXACT_NORMALIZED_ROW')
        self.edge_cache[cache_key] = result
        return result

    def evaluate(self, law, label):
        need(law in LAWS and label in LABELS, 'DECLARED_LAW_MODEL_PAIR')
        self.counts['conditional_PMF_attempts'] += 1
        levels = [defaultdict(F) for _ in range(7)]
        levels[0][self.root, F()] = F(1)
        joint = defaultdict(F)
        calls = fees = completion = F()
        for tick, entries in enumerate(levels):
            for (key, fee), mass in sorted(entries.items()):
                need(mass > 0 and self.states[key]['tick'] == tick, 'POSITIVE_CAUSAL_FLOW')
                self.counts['positive_decision_visits'] += 1
                self.budget(self.counts)
                selected = self.action(label, key, fee)
                calls = bounded(calls + mass)
                if selected == 0:
                    joint[-fee, tick + 1] = bounded(joint[-fee, tick + 1] + mass)
                elif selected in (4, 5):
                    p = self.posterior(law, key)
                    correct = p if selected == 5 else 1 - p
                    joint[1-fee, tick+1] = bounded(joint[1-fee, tick+1] + mass*correct)
                    joint[-1-fee, tick+1] = bounded(joint[-1-fee, tick+1] + mass*(1-correct))
                    completion = bounded(completion + mass)
                else:
                    need(tick < 6, 'DEADLINE_NO_CONTINUATION')
                    for p, child, cost in self.edges(law, key, selected):
                        next_fee = bounded(fee + cost)
                        self.augment(child, next_fee)
                        k = child, next_fee
                        levels[tick+1][k] = bounded(levels[tick+1][k] + mass*p)
                        fees = bounded(fees + mass*p*cost)
                        self.counts['positive_flow_edge_visits'] += 1
                        self.budget(self.counts)
                need(len(joint) <= MAX_ATOMS, 'JOINT_ATOM_CAP')
        joint = {k: p for k, p in joint.items() if p}
        payoff = defaultdict(F)
        for (x, n), p in joint.items():
            need(-3 <= x <= 1 and 1 <= n <= 7 and p > 0, 'JOINT_TERMINAL_DOMAIN')
            payoff[x] = bounded(payoff[x] + p)
        payoff = dict(payoff)
        need(sum(joint.values(), F()) == sum(payoff.values(), F()) == 1
             and calls == sum((n*p for (x, n), p in joint.items()), F()), 'COMPLETE_PMF_AND_CALL_IDENTITY')
        need(wire(self.public) == self.root_public and all(wire(s) == k for k, s in self.states.items()),
             'WORLD_STATES_UNCHANGED')
        self.counts['complete_conditional_PMFs'] += 1
        self.budget(self.counts)
        return {'payoff': payoff, 'joint': joint,
                'mean': bounded(sum((x*p for x, p in payoff.items()), F())),
                'calls': calls, 'fees': fees, 'completion': completion}
