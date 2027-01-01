"""Actual four-registry bindings for the fixed deterministic NDU progress graph."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
from itertools import product
from pathlib import Path

from durable_state_v1.budget_types import Binding, action_set_digest
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from four_modal_joint_v1 import four_contract as contract

PROFILE = "hepta.four-modal-ndu-joint.v1"
SOURCE_FILES = ("__init__.py", "portfolio.py", "qualified_tail_codec.py", "native.py",
                "controller_state.py", "controller.py")
MAX_PLAN_BYTES = 2_097_152


def sources():
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in SOURCE_FILES}


def objective(registry, native_identity):
    rules = contract.ndu_draft(contract.FULL_PHYSICAL_COST)
    rules.update(schema=PROFILE, ready_for_native=True,
        native_input_and_output_contract="HEPTA_PROGRESS_TAIL_NDU_V1",
        registry_generation=registry.generation, input_support=registry.support(),
        actual_resource_digest=registry.resource_digest, actual_resources=registry.resources,
        controller_sources=sources(), qualified_native_identity=asdict(native_identity),
        generation_graph_only=True, setup_fee_is_frozen_after_native_returns=True,
        setup_fee_rule="10000000 + completed_operations integer ticks",
        setup_is_one_admitted_attempt=True, no_free_retry_after_admitted_failure=True,
        complete_table_committed_in_controller_state=True, native_authority="DENY_ALL",
        whole_owner_portfolio_members=[*contract.KINDS, "controller"],
        successful_owner_operations_upper_bound=79, no_output_quality_training=True,
        equivalence_scope="same frozen requests, declared completion losses, fixed quotes and no new information")
    return rules


def build(registry, native_identity):
    obj = objective(registry, native_identity)
    progresses = sorted((p for p in product(*(range(m+1) for m in contract.MAX_PROGRESS))
                         if sum(p) <= contract.NDU_HORIZON), key=lambda p: (sum(p), p))
    ids = {p: i for i, p in enumerate(progresses)}
    nodes = []
    for p in progresses:
        layer = sum(p)
        legal = contract.ndu_legal_actions(layer, p, contract.FULL_PHYSICAL_COST)
        actions = [dict(label=label, fee=contract.slot_fee(p, label), next=ids[after])
                   for label, after in legal if label != "wait"]
        nodes.append(dict(id=ids[p], layer=layer, progress=list(p),
            terminal=-contract.terminal_loss(p), wait_fee=contract.slot_fee(p, "wait"),
            actions=actions))
    widths = [sum(n["layer"] == k for n in nodes) for k in range(contract.NDU_HORIZON+1)]
    services = sum(len(n["actions"]) for n in nodes)
    tails = sum(n["layer"] < contract.NDU_HORIZON for n in nodes)
    if (len(nodes), services, tails, max(widths)) != (2478, 7844, 2415, 81):
        raise ValueError("fixed full-capacity four-modal structure changed")
    bound = Fraction.from_float(contract.PROFILE["reward_bound"])
    for n in nodes:
        if any(Fraction(fee, contract.SCALE) > bound
               for fee in [n["wait_fee"], *(a["fee"] for a in n["actions"])]):
            raise ValueError("fixed progress fee exceeds exact binary64 admission domain")
    state_map = dict(schema="hepta.actual-four-request-progress-quotient.v1",
        registry_generation=registry.generation, requests=registry.support(),
        coordinates=list(contract.KINDS), maximum_progress=contract.MAX_PROGRESS,
        states=[dict(id=n["id"], progress=n["progress"], layer=n["layer"],
                     remaining=contract.remaining(n["progress"], contract.FULL_PHYSICAL_COST),
                     owner_operations_used=1+2*n["layer"]) for n in nodes])
    obj_digest = contract.digest(obj)
    context = dict(schema=PROFILE, objective_digest=obj_digest, state_map_digest=contract.digest(state_map),
        registry_generation=registry.generation, resource_digest=registry.resource_digest,
        request_support=registry.support(), controller_sources=sources(),
        control_legal_actions_digest=action_set_digest(CONTROL_ACTIONS),
        profile_words=contract.profile_words(), initial_state=0, layers=37, nodes=nodes)
    graph = dict(name="actual_four_modal_ndu_joint", layers=37, initial=0, nodes=nodes,
        profile=[contract.PROFILE[k] for k in ("delta", "rho", "lambda_", "beta", "bound", "reward_bound")],
        counts=dict(states=len(nodes), services=services, tails=tails, edges=services+tails,
                    layer_widths=widths),
        bindings=[registry.generation, contract.digest(state_map), obj_digest, contract.digest(context)])
    control = Binding(registry.generation, obj_digest, action_set_digest(CONTROL_ACTIONS),
        contract.digest(dict(requests=registry.support(), graph_bindings=graph["bindings"],
                             controller_sources=sources())), registry.resource_digest)
    return obj, graph, ids, control, registry.adapters(obj_digest)
