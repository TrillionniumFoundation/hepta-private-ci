"""Explicit new forward occupancy evaluation, with exact return identity."""
from fractions import Fraction as F
from export_inputs import canonical, need


class RationalWork:
    def __init__(self, budget):
        self.operations, self.maximum_bits = 0, 0
        self.budget = budget

    def check(self, value):
        self.operations += 1
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.maximum_bits = max(bits, self.maximum_bits)
        need(bits <= 32768 and self.operations <= 4_000_000, 'policy evaluation exact arithmetic cap')
        if self.operations % 256 == 0:
            self.budget()
        return value

    def parse(self, value):
        return self.check(canonical(value))

    def add(self, left, right):
        need(max(abs(left.numerator).bit_length()+right.denominator.bit_length(),
                 abs(right.numerator).bit_length()+left.denominator.bit_length())+1 <= 65538,
             'policy evaluation preaddition cap')
        return self.check(left+right)

    def mul(self, left, right):
        need(max(abs(left.numerator).bit_length()+abs(right.numerator).bit_length(),
                 left.denominator.bit_length()+right.denominator.bit_length()) <= 65536,
             'policy evaluation premultiplication cap')
        return self.check(left*right)


def evaluate_selected_own(inputs, action_rows, writer, budget):
    need(len(action_rows) == 177, 'complete chosen action axis')
    arithmetic = RationalWork(budget)
    records, positive_worlds, zero_worlds, edge_uses, visited_states = [], 0, 0, 0, 0
    for ordinal, actions in enumerate(action_rows):
        case, _, _, _ = inputs.case(ordinal)
        n = case['states']
        need(len(actions) == n, 'whole chosen policy')
        occupancy = [F(0)]*n
        occupancy[0] = F(1)
        gain, direct_reward, terminal_mass, visits = F(0), F(0), F(0), F(0)
        positive_visited, world_edges = 0, 0
        for state, weight in enumerate(occupancy):
            if not weight:
                continue
            need(0 < weight <= 1, 'valid acyclic state visitation probability')
            visited_states += 1
            visits = arithmetic.add(visits, weight)
            action = actions[state]
            need(action < 6 and case['masks'][state][action], 'chosen legal action')
            advantage = arithmetic.parse(case['canonical_advantage'][state][action])
            need(advantage >= 0, 'chosen own-policy improvement premise')
            positive_visited += advantage > 0
            gain = arithmetic.add(gain, arithmetic.mul(weight, advantage))
            if action in (0, 4, 5):
                terminal_mass = arithmetic.add(terminal_mass, weight)
                terminal = arithmetic.parse(case['canonical_parent_Q'][state][action])
                direct_reward = arithmetic.add(direct_reward, arithmetic.mul(weight, terminal))
            else:
                row = case['normalized_own_edges'][state][action]
                need(type(row) is list and 0 < len(row) <= 64, 'chosen bounded continuation row')
                row_mass = F(0)
                for mass_text, child, fee_text in row:
                    mass, fee = arithmetic.parse(mass_text), arithmetic.parse(fee_text)
                    need(mass >= 0 and fee >= 0 and type(child) is int and state < child < n,
                         'canonical forward edge')
                    row_mass = arithmetic.add(row_mass, mass)
                    flow = arithmetic.mul(weight, mass)
                    occupancy[child] = arithmetic.add(occupancy[child], flow)
                    direct_reward = arithmetic.add(direct_reward, -arithmetic.mul(flow, fee))
                    world_edges += 1
                need(row_mass == 1, 'exact continuation unit mass')
        parent = arithmetic.parse(case['canonical_parent_values'][0])
        candidate = arithmetic.add(parent, gain)
        need(terminal_mass == 1 and visits <= 7 and gain >= 0 and candidate == direct_reward,
             'terminal mass and exact occupancy/return identity')
        positive_worlds += gain > 0
        zero_worlds += gain == 0
        edge_uses += world_edges
        record = dict(case_id=case['case_id'], ordinal=ordinal, split=case['split'],
                      parent_value=str(parent), candidate_value=str(candidate), exact_gain=str(gain),
                      direct_expected_reward=str(direct_reward), terminal_mass=str(terminal_mass),
                      expected_state_visits=str(visits), positive_advantage_visited_states=positive_visited,
                      edges_used=world_edges)
        records.append(record)
        writer.json(f'own_evaluation/development_{ordinal:03d}.json.gz',
                    dict(summary=record, occupancy=list(map(str, occupancy))))
    return dict(complete=True, worlds=177, positive_worlds=positive_worlds, zero_worlds=zero_worlds,
                negative_worlds=0, visited_states=visited_states, normalized_edges_used=edge_uses,
                records=records, source_exact_operations=arithmetic.operations,
                maximum_fraction_bits=arithmetic.maximum_bits,
                new_forward_occupancy_policy_evaluations=177, new_optimal_value_solutions=0,
                independent_evaluation=False, CVaR_evaluation=False, production_NDU=False)
