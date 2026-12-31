"""Fixed deterministic comparison policies; no value oracle or native call."""
from itertools import permutations
import json

from four_modal_joint_v1 import four_contract as contract

PRIORITY_POLICIES = tuple("priority_"+"_".join(order) for order in permutations(contract.KINDS))
BASELINES = (*PRIORITY_POLICIES, "greedy_completion_per_remaining_mac", "all_wait")


def choose(policy, node):
    if policy not in BASELINES:
        raise ValueError("one of the twenty-six frozen baselines is required")
    if node["layer"] == contract.NDU_HORIZON:
        if node["actions"]:
            raise ValueError("terminal node has no service action")
        return "-"
    actions = node["actions"]
    if policy == "all_wait" or not actions:
        return "TAIL"
    if policy.startswith("priority_"):
        priority = policy[len("priority_"):].split("_")
        if len(priority) != 4 or set(priority) != set(contract.KINDS):
            raise ValueError("four distinct frozen priority kinds")
        return min(range(len(actions)), key=lambda j:priority.index(actions[j]["label"].split(".")[0]))
    best, ratio = None, None
    for index, edge in enumerate(actions):
        kind = edge["label"].split(".")[0]
        coordinate = contract.KINDS.index(kind)
        progress = node["progress"][coordinate]
        remaining = contract.cumulative(kind, contract.MAX_PROGRESS[coordinate])[0]-contract.cumulative(kind, progress)[0]
        numerator, denominator = contract.COMPLETION_LOSS_TICKS[coordinate], max(1, remaining)
        if ratio is None or numerator*ratio[1] > ratio[0]*denominator:
            best, ratio = index, (numerator, denominator)
    return best


def create_table(problem_digest, graph, policy):
    document = dict(schema="hepta.four-modal-fixed-baseline-table.v1",
        problem_digest=problem_digest, policy=policy, state_count=len(graph["nodes"]),
        choices=[choose(policy,node) for node in graph["nodes"]])
    text = contract.canonical(document).decode("ascii")
    if len(text.encode()) > 262144:
        raise ValueError("bounded complete baseline policy table")
    return text


def validate_table(text, problem_digest, graph, policy):
    if type(text) is not str or not 0 < len(text.encode("ascii")) <= 262144:
        raise ValueError("bounded ASCII baseline table")
    value = json.loads(text)
    if (set(value) != {"schema","problem_digest","policy","state_count","choices"}
            or value["schema"] != "hepta.four-modal-fixed-baseline-table.v1"
            or value["problem_digest"] != problem_digest or value["policy"] != policy
            or value["state_count"] != len(graph["nodes"]) or type(value["choices"]) is not list
            or len(value["choices"]) != len(graph["nodes"])
            or contract.canonical(value).decode("ascii") != text):
        raise ValueError("complete canonical policy table with matching task identity")
    for node, action in zip(graph["nodes"],value["choices"]):
        if type(action) not in (int,str) or action != choose(policy,node):
            raise ValueError("stored table differs from its fixed baseline rule")
    return value
