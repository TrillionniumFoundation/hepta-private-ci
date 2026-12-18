"""Interpret the frozen three-node critic as immediate actions, not head-column IDs."""
from dataclasses import dataclass
import hashlib
import json
import math

POLICY_SHA256 = "fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
POLICY_COMMIT = "95a5dde9715957e275ef58dea984a33b2132ec99"
CORE_COMMIT = "c55224abd408692ab7335276710738d0c22290a4"
NATIVE_SHA256 = "784f46fa14700d775369fe57cde39b8413f1007bcfc8cfe706ffe5046c0fc2a4"
FLOOR = -(1 << 31)
POSITION = {0: 0, 1: 1, 7: 2}
KAPPA = math.log(2.0) / 32


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def token_key(token):
    return token.path_id, token.revision, token.binding_sha256, token.state_sha256


def profile(context, node, token, receipt, observed_state_sha256):
    """Validate a read-only receipt; only restore_checkpoint/begin grant live authority."""
    if type(node) is not int or node not in POSITION:
        raise ValueError("Only fixed nodes 0, 1 and 7 are represented by these heads")
    cap, eta0, position = context["cap"], context["eta0"], POSITION[node]
    if (type(cap) is not int or cap not in (2, 4, 16)
            or type(eta0) is not float or eta0 not in (0.0, 0.125, 1.0, 2.0)
            or context["policy_sha256"] != POLICY_SHA256
            or token_key(token) != (context["path_id"], 2*position,
                                    context["binding_sha256"], observed_state_sha256)):
        raise ValueError("The path, risk, frozen policy or current token differs")
    expected = {"path_id": context["path_id"], "binding_sha256": context["binding_sha256"],
                "cap": cap, "terminal_reserve": 2, "inherited_calls": 0,
                "entered": 2*node, "completed": 2*node, "new_entered_calls": 2*node,
                "new_completed_calls": 2*node, "remaining_unentered_calls": cap-2*node,
                "revision": 2*position, "status": "open", "state_sha256": observed_state_sha256}
    if any(receipt.get(k) != v for k, v in expected.items()) or cap-2*node < 2:
        raise ValueError("The exact live physical profile and FINISH reserve are required")
    if node == 0 and observed_state_sha256 != context["initial_state_sha256"]:
        raise ValueError("A root plan must retain its registered original state")
    operations = receipt["operations"]
    allowances = (2, 12)[:position]
    if len(operations) != position:
        raise ValueError("The remaining decision count follows successful owner actions")
    eta = eta0
    for i, (row, allowance) in enumerate(zip(operations, allowances, strict=True)):
        expected_operation = {"kind": "continue", "allowance": allowance, "entered": allowance,
                              "completed": allowance, "complete": True, "failure": None,
                              "revision_started": 2*i+1, "revision_closed": 2*i+2}
        if any(row.get(k) != v for k, v in expected_operation.items()):
            raise ValueError("No skipped node, inherited work, failure, or replayed action is admitted")
        eta *= math.exp(-KAPPA*allowance)
    return cap-2*node, 3-position, eta


@dataclass(frozen=True)
class NativePlan:
    context_sha256: str
    checkpoint: tuple
    owner_receipt_sha256: str
    node: int
    remaining: int
    horizon: int
    eta: float
    value_column: object
    real_projected_scores: tuple
    native_arguments: tuple
    native_id: int
    kind: str
    target_step: object
    allowance: int
    terminal_reserve_after: int
    continuation_contract: str


def compile_plan(context, node, token, receipt, observed_state_sha256, decision):
    remaining, horizon, eta = profile(context, node, token, receipt, observed_state_sha256)
    if (decision["node"], decision["remaining"], decision["eta"]) != (node, remaining, eta):
        raise ValueError("Critic inputs must use the live physical budget and cumulative risk clock")
    scores, column, values, candidate = [FLOOR]*4, None, (), None
    scores[0], winner = 0, 0
    if node == 7:
        if decision["scores"] is not None:
            raise ValueError("The last node is a forced real FINISH, with no learned head")
    else:
        saved = decision["scores"]
        column = (2 if remaining >= 16 else 1) if node == 0 else 1
        feasible = remaining >= (4 if node == 0 else 14)
        values = tuple(saved["projected"])
        if (len(values) != (3 if node == 0 else 2)
                or any(type(x) not in (float, int) or not math.isfinite(x) for x in values)
                or saved["continue_column"] != column
                or saved["continue_feasible"] is not feasible):
            raise ValueError("One budget-selected finite continue value is required")
        if feasible:
            candidate = 1 if node == 0 else 2
            # Ordinal scores preserve the exact binary64 comparison and FINISH ties.
            scores[0] = int(values[0] > values[column])
            scores[candidate] = int(values[column] > values[0])
            winner = candidate if values[column] > values[0] else 0
    kind = "terminal" if winner == 0 else "continue"
    target = None if winner == 0 else (1 if node == 0 else 7)
    allowance = 2 if winner == 0 else 2*(target-node)
    expected_action = "finish" if winner == 0 else "continue"
    if (decision["action"] != expected_action or decision["new_batch_nfe"] != allowance
            or (winner != 0 and decision["next_node"] != target)):
        raise ValueError("The source decision and immediate action semantics differ")
    mode = "finish_now"
    if winner != 0:
        mode = ("step1_then_frozen_pi1" if remaining == 16 else "step1_then_finish") if node == 0 else "step7_then_finish"
    return NativePlan(digest(context), token_key(token), digest(receipt), node, remaining,
                      horizon, eta, column, values, (node, remaining, horizon, *scores),
                      winner, kind, target, allowance, 0 if winner == 0 else 2, mode)


def interpret_native(plan, returned_id):
    """A valid selection is still not permission to spend a restored budget."""
    if type(returned_id) is not int or returned_id != plan.native_id:
        raise ValueError("Native selection changed the frozen policy's permitted immediate action")
    if plan.allowance + plan.terminal_reserve_after > plan.remaining:
        raise ValueError("The selected immediate action and reserve exceed the live budget")
    return {"kind": plan.kind, "target_step": plan.target_step, "allowance": plan.allowance,
            "continuation_contract": plan.continuation_contract}
