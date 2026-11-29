"""Exact fixed-terminal Bellman envelope; no neural forward or parameter edit."""
from fractions import Fraction
import hashlib
import math
import struct
import time
from exact_dag_certificate import TERMINAL, pair, validate


def envelope(graph, terminal_scores, parent_actions, candidate_actions, work=None):
    """The caller must authenticate actual terminal score/action bytes and head feasibility."""
    start = time.process_time()
    work = {} if work is None else work
    def count(name, amount=1):
        work[name] = work.get(name, 0) + amount
    count("graph_validation_attempts")
    n, order, initial, masks, terminal, edges, probability_error, edge_count = validate(
        graph, parent_actions, candidate_actions)
    count("graph_validations_completed")
    if len(terminal_scores) != n:
        raise ValueError("one complete original terminal-score row per state")
    fixed, score_words, allowed = [], [], []
    for node, row in enumerate(terminal_scores):
        count("terminal_score_rows")
        if len(row) != 3 or any(isinstance(v, bool) or not isinstance(v, (int,float))
                                or not math.isfinite(v) for v in row):
            raise ValueError("finite stored terminal scores in columns0,4,5 required")
        row = [float(v) for v in row]
        if row[0] != 0 or row[1] != -row[2] or abs(row[1]) > 1:
            raise ValueError("original zero/antisymmetric bounded terminal-score profile required")
        legal = [action for action in TERMINAL if masks[node][action]]
        if not legal:
            raise ValueError("at least one legal fixed terminal required")
        scores = dict(zip(TERMINAL,row))
        winner = max(legal,key=lambda action:(scores[action],-action))
        fixed.append(winner)
        allowed.append([action for action in range(6) if masks[node][action]
                        and (action not in TERMINAL or action == winner)])
        score_words.extend(row)
        for actions in (parent_actions,candidate_actions):
            if actions[node] not in allowed[-1]:
                raise ValueError("supplied policy is outside its frozen terminal-ranking family")
    count("terminal_rows_completed",n)

    def q(node, action, values):
        if action in TERMINAL:
            return terminal[node][action]
        value = Fraction(0)
        for probability, after, fee in edges[node][action-1]:
            count("reverse_edge_terms")
            value += probability*(values[after]-fee)
        return value

    def policy_values(actions):
        count("policy_DP_attempts")
        values = [Fraction(0) for _ in range(n)]
        for node in reversed(order):
            count("reverse_nodes")
            values[node] = q(node,actions[node],values)
        count("policy_DPs_completed")
        return values

    def optimum(choices):
        count("optimal_DP_attempts")
        values, actions = [Fraction(0) for _ in range(n)], [0]*n
        for node in reversed(order):
            count("reverse_nodes")
            options = [(q(node,action,values),-action) for action in choices[node]]
            values[node], negative_action = max(options)
            actions[node] = -negative_action
        count("optimal_DPs_completed")
        return values, actions

    parent, candidate = policy_values(parent_actions), policy_values(candidate_actions)
    upper_b, actions_b = optimum(allowed)
    upper_all, actions_all = optimum([[a for a in range(6) if masks[s][a]] for s in range(n)])
    if any(parent[s] > upper_b[s] or candidate[s] > upper_b[s]
           or upper_b[s] > upper_all[s] for s in range(n)):
        raise ArithmeticError("exact all-state Bellman upper bound failed")

    def flow(actions, values):
        count("occupancy_attempts")
        occupancy = [Fraction(0) for _ in range(n)]
        occupancy[initial] = Fraction(1)
        reward = expense = terminal_mass = Fraction(0)
        for node in order:
            count("occupancy_nodes")
            action, mass = actions[node], occupancy[node]
            if action in TERMINAL:
                terminal_mass += mass
                reward += mass*terminal[node][action]
            else:
                for probability, after, fee in edges[node][action-1]:
                    count("occupancy_and_fee_edge_terms")
                    occupancy[after] += mass*probability
                    expense += mass*probability*fee
        if values[initial] != reward-expense:
            raise ArithmeticError("exact flow/payoff identity failed")
        count("occupancies_completed")
        return dict(initial_value=pair(values[initial]), terminal_reward=pair(reward),
            expense=pair(expense), terminal_mass=pair(terminal_mass),
            payoff_residual=pair(values[initial]-reward+expense),
            reached_nodes=sum(value>0 for value in occupancy),
            actions_u8_sha256=hashlib.sha256(bytes(actions)).hexdigest())

    reports = {name:flow(actions,values) for name,actions,values in (
        ("parent",parent_actions,parent),("candidate",candidate_actions,candidate),
        ("fixed_b_envelope",actions_b,upper_b),("all_action_envelope",actions_all,upper_all))}
    frozen_gap, remaining = upper_all[initial]-upper_b[initial], upper_b[initial]-candidate[initial]
    report = dict(schema="hepta-fixed-b-bellman-envelope-v1", status="EXACT_RELAXED_BOUNDS_COMPLETED",
        state_count=n, edge_count=edge_count, initial=initial, policies=reports,
        frozen_terminal_ranking_gap=pair(frozen_gap),
        remaining_relaxed_gap=pair(remaining),
        full_remaining_gap=pair(upper_all[initial]-candidate[initial]),
        gap_decomposition_residual=pair(upper_all[initial]-candidate[initial]-frozen_gap-remaining),
        candidate_gain=pair(candidate[initial]-parent[initial]),
        candidate_all_state_nondecreasing=all(a<=b for a,b in zip(parent,candidate)),
        all_state_upper_bounds_verified=True,
        maximum_exact_outgoing_normalization_error=pair(probability_error),
        terminal_winners_u8_sha256=hashlib.sha256(bytes(fixed)).hexdigest(),
        terminal_scores_f64le_sha256=hashlib.sha256(struct.pack("<"+"d"*len(score_words),*score_words)).hexdigest(),
        stored_law_scope="Exact dyadics of a nonnegative finite DAG; no probability renormalization.",
        optimization_scope="Exact optimum of independent statewise Q scores with frozen terminal ranking.",
        actual_shared_q147_optimum_computed=False, shared_head_reachability_tested=False,
        represented_weight_ball_checked=False, caller_must_bind_actual_scores_and_heads=True,
        model_forwards=0, neural_derivatives=0, new_heads=0, production_promotions=0,
        work=dict(work), cpu_seconds=time.process_time()-start)
    return report, dict(terminal_winners=fixed,fixed_b_actions=actions_b,all_actions=actions_all)
