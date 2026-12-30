"""Identity of one whole critic table; digests do not authenticate calibration data."""
import hashlib
import json
from finite_census_interval_v2 import interval_fixed as f
from .types import ratio_record, hex_digest
from .residual_contract import skeleton
from .work import invoke


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def identities(task_sha256, maximum_depth, data, attempt):
    hex_digest(task_sha256, "task")
    rows = []
    for index, node in enumerate(data.nodes):
        attempt.tick("binding_nodes")
        actions = []
        for action in node.actions:
            attempt.tick("binding_actions")
            actions.append({"name": action.name, "children": list(action.children)})
        rows.append({"node": index, "critic": ratio_record(data.critics[index]),
                     "terminal": not bool(node.actions), "actions": actions})
    critic = _digest({"schema": "hepta.complete-frozen-critic.v1",
        "task_sha256": task_sha256, "profile_words": dict(f.PROFILE_WORDS),
        "maximum_depth": maximum_depth, "nodes": rows})
    contexts = []
    for index, node in enumerate(data.nodes):
        row = []
        for ordinal, action in enumerate(node.actions):
            attempt.checkpoint()
            row.append(_digest({"schema": "hepta.frozen-critic-action-target.v1",
                "task_sha256": task_sha256, "critic_sha256": critic,
                "node": index, "action": ordinal, "name": action.name,
                "children": list(action.children)}))
        contexts.append(tuple(row))
    return critic, tuple(contexts)


def bind_critic(task_sha256, maximum_depth, nodes, attempt):
    """Metadata only: action moments/fees are not admitted and no value is returned."""
    def body(active):
        data = skeleton(nodes, maximum_depth, active)
        critic, contexts = identities(task_sha256, maximum_depth, data, active)
        return {"schema": "hepta.complete-critic-target-identities.v1",
            "critic_sha256": critic, "context_sha256": [list(row) for row in contexts],
            "moment_or_fee_validation_performed": False,
            "value": None, "natural_population_coverage": None,
            "actual_host_fee": None, "authority": "DENY_ALL"}
    return invoke("bind_complete_critic", attempt, body)
