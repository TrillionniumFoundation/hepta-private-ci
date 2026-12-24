"""Fixed actual policy tables on the original validated finite entropic graph.
The original evaluate() remains the optimal-menu API. No Native/actual backend claim.
"""
from math import gcd
import interval_math as im
from entropic_solver import backup, usage
from mp1_graph import SCHEMA as GRAPH_SCHEMA, TERMINAL, canonical, digest_bytes, keys, require, stable_id, validate_graph

SCHEMA = "hepta.fixed-policy.v1"
MAX_BOUND_BITS = 512

def work(budget, name, amount=1):
    budget.check()
    require(type(amount) is int and amount >= 0, "POLICY_WORK_AMOUNT")
    cap = budget.limits.get("fixed_policy_steps")
    require(type(cap) is int and 0 < cap <= 2000000, "POLICY_WORK_LIMIT_REQUIRED")
    if not hasattr(budget, "fixed_policy_counts"):
        budget.fixed_policy_counts, budget.fixed_policy_steps = {}, 0
    require(budget.fixed_policy_steps+amount <= cap, "POLICY_WORK_LIMIT")
    budget.fixed_policy_steps += amount
    budget.fixed_policy_counts[name] = budget.fixed_policy_counts.get(name, 0)+amount

def units(value, budget):
    work(budget, "checked_bound_units")
    require(type(value) is int and abs(value).bit_length() <= MAX_BOUND_BITS, "BOUND_INTEGER_LIMIT")
    return value

def interval(value, budget):
    require(type(value) is im.Interval, "FIXED_INTERVAL_REQUIRED")
    units(value.lo, budget); units(value.hi, budget)
    return value

def value_table(values, index, budget):
    require(type(values) is dict and set(values) == set(index["nodes"])|{TERMINAL},
            "COMPLETE_CONTINUATION_TABLE")
    for value in values.values():
        interval(value, budget)
    return digest_bytes(canonical({sid:value.record() for sid,value in values.items()}))

def mixed_joint_action(actions, weights, budget):
    """Mix physical action probabilities before CE; retain full reward/next joint law."""
    chosen = [(a, weights[a["action_id"]]) for a in actions if weights[a["action_id"]] > 0]
    total_weight = sum(weight for _,weight in chosen)
    denominator = 1
    for action,_ in chosen:
        n = action["sample_count"]
        denominator = units(denominator//gcd(denominator,n)*n, budget)
    counts = {}
    for action,weight in chosen:
        multiplier = units(weight*(denominator//action["sample_count"]), budget)
        for atom in action["atoms"]:
            work(budget, "mixture_atom_visits")
            pair = (atom["next_state_id"], atom["reward_raw"])
            counts[pair] = units(counts.get(pair,0)+multiplier*atom["count"], budget)
    sample_count = units(total_weight*denominator, budget)
    require(sample_count > 0 and sum(counts.values()) == sample_count, "MIXTURE_JOINT_MASS")
    return dict(action_id="fixed-policy.mixture", sample_count=sample_count,
        atoms=[dict(next_state_id=nxt, reward_raw=reward, count=count)
               for (nxt,reward),count in sorted(counts.items())])

def admit_fixed_policy(graph, policy, budget):
    work(budget, "graph_admissions")
    require(type(graph) is dict and graph.get("schema") == GRAPH_SCHEMA,
            "FIXED_ENTROPIC_GRAPH_REQUIRED")
    index = validate_graph(graph, budget.limits)
    keys(policy, "schema policy_id graph_sha256 weights", "FIXED_POLICY_FIELDS")
    require(policy["schema"] == SCHEMA, "FIXED_POLICY_SCHEMA")
    stable_id(policy["policy_id"])
    require(policy["graph_sha256"] == index["graph_sha256"]
            and type(policy["weights"]) is dict
            and set(policy["weights"]) == set(index["nodes"]), "POLICY_GRAPH_COVERAGE")
    require(len(canonical(policy)) <= budget.limits["input_bytes"], "POLICY_INPUT_BYTES")
    kernels = {}
    for sid in index["order"]:
        work(budget, "policy_state_admissions")
        actions, weights = index["nodes"][sid]["actions"], policy["weights"][sid]
        require(type(weights) is dict and set(weights) == {a["action_id"] for a in actions},
                "FULL_LEGAL_ACTION_WEIGHT_TABLE")
        for weight in weights.values():
            work(budget, "policy_action_weights")
            require(type(weight) is int and 0 <= weight <= 16384, "POLICY_INTEGER_WEIGHT")
        require(0 < sum(weights.values()) <= 16384, "POLICY_TOTAL_WEIGHT")
        kernels[sid] = mixed_joint_action(actions, weights, budget)
    return dict(index=index, kernels=kernels, graph_sha256=index["graph_sha256"],
                policy_sha256=digest_bytes(canonical(policy)), policy_id=policy["policy_id"])

def _evaluate_admitted(graph, policy, admission, budget, trace, fixed_values=None):
    """Internal continuation evaluation after admit_fixed_policy; no menu maximum."""
    index, kernels = admission["index"], admission["kernels"]
    require(type(trace) is list, "TRACE_LIST_REQUIRED")
    quantity = "fixed_policy_value" if fixed_values is None else "fixed_policy_backup"
    continuation_id = None if fixed_values is None else value_table(fixed_values,index,budget)
    values = {TERMINAL:im.ZERO}
    for sid in index["order"]:
        work(budget, "fixed_policy_state_backups")
        before = budget.snapshot()
        row = dict(state_id=sid, rank=index["nodes"][sid]["rank"], quantity=quantity,
                   status="evaluating", policy_action_counts=dict(policy["weights"][sid]))
        trace.append(row)
        try:
            value = backup(kernels[sid], values if fixed_values is None else fixed_values,
                           graph["eta_bits_hex"], budget)
            interval(value,budget);values[sid] = value
            row.update(status="enclosed", value=value.record(),
                       joint_atoms=len(kernels[sid]["atoms"]),
                       joint_sample_count=str(kernels[sid]["sample_count"]))
        except Exception as error:
            row.update(status="unresolved_error", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            row["usage"] = usage(before,budget.snapshot())
    require(digest_bytes(canonical(graph)) == admission["graph_sha256"]
            and digest_bytes(canonical(policy)) == admission["policy_sha256"],
            "FIXED_GRAPH_POLICY_CHANGED")
    if fixed_values is not None:
        require(value_table(fixed_values,index,budget) == continuation_id, "FROZEN_CONTINUATION_CHANGED")
    budget.check()
    return dict(schema="hepta.fixed-policy.entropic-evaluation.v1", quantity=quantity,
        values=values, graph_sha256=admission["graph_sha256"], policy_sha256=admission["policy_sha256"],
        policy_id=admission["policy_id"], continuation_sha256=continuation_id,
        value_scope="exact_frozen_joint_count_graph_with_containing_arithmetic",
        terminal_value=im.ZERO.record(), registered_graph_budget_validated=True,
        actual_backend_verified=False, shared_parameter_realization_verified=False,
        actual_five_endpoint_gates_verified=False, general_recursive_driver_implemented=False)

def evaluate_fixed_policy(graph, policy, budget, trace, fixed_values=None):
    """Public fixed-policy API. Integer mixtures form joint atoms before entropic backup."""
    admission = admit_fixed_policy(graph,policy,budget)
    return _evaluate_admitted(graph,policy,admission,budget,trace,fixed_values)

def selected_successors(admission, sid):
    return {atom["next_state_id"] for atom in admission["kernels"][sid]["atoms"]}
