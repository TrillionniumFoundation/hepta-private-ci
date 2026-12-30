"""One-sided residual propagation around one complete, fixed rational critic."""
from finite_census_interval_v2 import interval_fixed as f
from .types import ResidualProblem, TargetMoments, UnknownInput, hex_digest
from .moments import prepare_moments, prepare_fee, enclose_prepared
from .residual_contract import skeleton, policy_input
from .bindings import identities
from .work import invoke
from .finite_child_support import require_child_moment_compatibility


def _prepare(problem, policy, attempt):
    if type(problem) is not ResidualProblem:
        raise TypeError("nominal ResidualProblem required")
    hex_digest(problem.critic_sha256, "whole critic")
    data = skeleton(problem.nodes, problem.maximum_depth, attempt)
    policy = policy_input(policy, data, attempt)
    critic, contexts = identities(problem.task_sha256, problem.maximum_depth, data, attempt)
    if critic != problem.critic_sha256:
        raise ValueError("complete critic identity differs; nodewise replacement is forbidden")
    prepared = []
    for index, node in enumerate(data.nodes):
        row = []
        for ordinal, action in enumerate(node.actions):
            attempt.tick("target_bindings")
            target = action.moments
            if target is None:
                raise UnknownInput("unknown frozen-critic continuation moments")
            if type(target) is not TargetMoments:
                raise TypeError("nominal TargetMoments required")
            hex_digest(target.critic_sha256, "target critic")
            hex_digest(target.context_sha256, "target context")
            if target.critic_sha256 != critic or target.context_sha256 != contexts[index][ordinal]:
                raise ValueError("moments refer to another critic, node, or action")
            domain = prepare_moments(target.box, attempt)
            fee = prepare_fee(action.fee, attempt)
            require_child_moment_compatibility(
                domain, tuple(data.critics[child] for child in action.children), attempt)
            row.append((domain, fee))
        prepared.append(tuple(row))
    return data, tuple(prepared), policy, critic


def _fixed(value):
    return f.rational(value.numerator, value.denominator)


def _weighted_error(contraction, units):
    return f.mul(contraction, f.point(units)).hi


def residual_bounds(problem, attempt, policy=None):
    def body(active):
        data, prepared, chosen, critic = _prepare(problem, policy, active)
        active.checkpoint("residual_recursion")
        cap = 4 * f.SCALE
        contraction = f.div(f.ONE, f.add(f.ONE, f.sub(f.RHO, f.LAMBDA)))
        if not 0 < contraction.lo <= contraction.hi <= f.SCALE:
            raise ArithmeticError("fixed contraction enclosure is not in (0,1]")
        n = len(data.nodes)
        plus, minus, table, complete_policy = [None] * n, [None] * n, [None] * n, [None] * n
        for index in data.postorder:
            active.tick("residual_nodes")
            node, v = data.nodes[index], _fixed(data.critics[index])
            action_records = []
            if not node.actions:
                lo, hi = data.terminals[index]
                plus[index] = min(cap, max(0, _fixed(hi).hi - v.lo))
                minus[index] = min(cap, max(0, v.hi - _fixed(lo).lo))
                terminal_record = {"payoff": f.Interval(_fixed(lo).lo, _fixed(hi).hi).record()}
            else:
                values = [enclose_prepared(domain, fee, active) for domain, fee in prepared[index]]
                selected = (max(range(len(values)), key=lambda a: values[a].value.lo)
                            if chosen is None else chosen[index])
                complete_policy[index] = selected
                upper_errors = []
                for ordinal, action in enumerate(node.actions):
                    child_errors = []
                    for child in action.children:
                        active.tick("residual_edges")
                        child_errors.append(plus[child])
                    upper_errors.append(values[ordinal].value.hi - v.lo
                        + _weighted_error(contraction, max(child_errors)))
                    action_records.append({"action": ordinal, "name": action.name,
                        "children": list(action.children), "backup": values[ordinal].record()})
                plus[index] = min(cap, max(0, max(upper_errors)))
                lower_errors = []
                for child in node.actions[selected].children:
                    active.tick("residual_edges")
                    lower_errors.append(minus[child])
                minus[index] = min(cap, max(0, v.hi - values[selected].value.lo
                    + _weighted_error(contraction, max(lower_errors))))
                terminal_record = None
            upper = min(0, v.hi + plus[index])
            lower = max(-cap, v.lo - minus[index])
            table[index] = {"node": index, "level": data.levels[index], "critic": v.record(),
                "selected_action": complete_policy[index], "actions": action_records,
                "terminal": terminal_record,
                "E_plus": f.Interval(0, plus[index]).record(),
                "E_minus": f.Interval(0, minus[index]).record(),
                "policy_lower_units": str(lower), "optimal_upper_units": str(upper),
                "root_or_subtree_regret_upper_units": str(min(cap, plus[index] + minus[index]))}
            active.tick("completed_nodes")
        active.checkpoint("complete_policy_gate")
        if any(row is None for row in table) or active.counts["completed_actions"] != data.action_count:
            raise ArithmeticError("complete table was not constructed")
        result = {"schema": "hepta.complete-critic-residual-bounds.v1",
            "task_sha256": problem.task_sha256, "critic_sha256": critic,
            "profile_words": dict(f.PROFILE_WORDS), "contraction": contraction.record(),
            "policy_rule": "first_maximum_one_step_lower" if chosen is None else "supplied_complete_policy",
            "maximum_depth": problem.maximum_depth, "node_count": n,
            "action_count": data.action_count, "policy": complete_policy, "nodes": table,
            "root": table[0], "regret_upper_units": table[0]["root_or_subtree_regret_upper_units"],
            "denominator_bits": f.BITS, "conditional_on_all_supplied_bounds": True,
            "natural_population_coverage": None, "actual_host_fee": None, "authority": "DENY_ALL"}
        return result
    return invoke("complete_critic_residual_bounds", attempt, body)
