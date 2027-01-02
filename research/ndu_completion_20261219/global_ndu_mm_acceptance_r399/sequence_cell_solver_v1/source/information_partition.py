"""Bounded declared information partitions on the unchanged finite history tree."""
from dataclasses import dataclass
from finite_terminal_control import Problem, Terminal, Branch, admit

MAX_POLICIES = 256
MAX_INFORMATION_ID_CHARS = 64


@dataclass(frozen=True)
class InformationProblem:
    tree: Problem
    node_information: tuple


@dataclass(frozen=True)
class AdmittedPartition:
    tree: Problem
    groups: tuple
    node_action_indices: tuple
    policy_count: int


def admit_information(problem, arithmetic, trace, *, max_policies):
    """Validate declarations, not a producer's physical observation permissions."""
    if type(problem) is not InformationProblem:
        raise TypeError("InformationProblem required")
    trace["input"] = {"tree": problem.tree,
                      "node_information": problem.node_information}
    if type(max_policies) is not int or not 1 <= max_policies <= MAX_POLICIES:
        raise ValueError("bounded policy count required")
    trace["tree_admission"] = {}
    previous = arithmetic.journal
    arithmetic.journal = trace["tree_admission"]
    try:
        trace["original_support_width"] = admit(problem.tree, arithmetic)
    finally:
        arithmetic.journal = previous
    nodes, information = problem.tree.nodes, problem.node_information
    if type(information) is not tuple or len(information) != len(nodes):
        raise ValueError("one information entry per original node required")
    trace.update({"histories": [None] * len(nodes), "groups": [],
                  "current_node": None, "current_edge": None,
                  "policy_product_prefix": []})
    histories = trace["histories"]
    histories[0] = ()
    groups, by_id = [], {}
    node_indices = [None] * len(nodes)
    for index, node in enumerate(nodes):
        trace["current_node"] = index
        history, identity = histories[index], information[index]
        if history is None:
            raise ValueError("original tree history unavailable")
        if type(node) is Terminal:
            if identity is not None:
                raise ValueError("terminal information entry must be None")
            continue
        if type(node) is not Branch:
            raise TypeError("original admitted Branch required")
        if (type(identity) is not str or not identity
                or len(identity) > MAX_INFORMATION_ID_CHARS):
            raise ValueError("bounded nonempty information identity required")
        if any(prior_identity == identity for prior_identity, _ in history):
            raise ValueError("information set revisited on one history")
        labels = tuple(sorted(action.name for action in node.actions))
        local_indices = {action.name: ai for ai, action in enumerate(node.actions)}
        node_indices[index] = tuple((label, local_indices[label]) for label in labels)
        if identity in by_id:
            group = groups[by_id[identity]]
            if labels != group["action_labels"]:
                raise ValueError("information set action labels mismatch")
            if history != group["past_information_actions"]:
                raise ValueError("information partition violates perfect recall")
            group["members"].append(index)
        else:
            by_id[identity] = len(groups)
            group = {"identity": identity, "action_labels": labels,
                     "members": [index], "past_information_actions": history}
            groups.append(group)
            trace["groups"].append(group)
        for ai, action in enumerate(node.actions):
            for ei, (_probability, child) in enumerate(action.transitions):
                trace["current_edge"] = (index, ai, ei, child)
                if histories[child] is not None:
                    raise ValueError("original tree has duplicate history assignment")
                histories[child] = history + ((identity, action.name),)
        trace["current_edge"] = None
    count = 1
    for group in groups:
        count *= len(group["action_labels"])
        trace["policy_product_prefix"].append(
            (group["identity"], len(group["action_labels"]), count))
        if count > max_policies:
            raise ValueError("complete information policy count exceeds cap")
    frozen_groups = tuple((g["identity"], tuple(g["members"]), g["action_labels"])
                          for g in groups)
    result = AdmittedPartition(problem.tree, frozen_groups,
                               tuple(node_indices), count)
    trace.update({"policy_count": count, "current_node": None,
                  "status": "ADMITTED_DECLARED_PARTITION",
                  "physical_information_admitted": False,
                  "physical_law_admitted": False,
                  "action_completeness_admitted": False})
    return result
