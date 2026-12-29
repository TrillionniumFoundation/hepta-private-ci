"""Actual calls=4 request bindings; disconnected format records have no owner state."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
from pathlib import Path

from durable_state_v1.budget_types import Binding, action_set_digest
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from four_modal_joint_v1 import four_contract as contract
from .limited_contract import HARD_LIMITS, PROFILE, MAXIMUM_OWNER_OPERATIONS_USED
from .limited_graph import build_structure

SOURCE_FILES = ("__init__.py", "limited_contract.py", "limited_graph.py", "portfolio.py",
                "qualified_tail_codec.py", "native.py", "controller_state.py", "controller.py")
MAX_PLAN_BYTES = 2_097_152


def sources():
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in SOURCE_FILES}


def objective(registry, native_identity):
    # The design's source_only/execution_observed fields are not runtime identity.
    rules = contract.ndu_draft(HARD_LIMITS)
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
        successful_owner_operations_upper_bound=MAXIMUM_OWNER_OPERATIONS_USED,
        physical_progress_states=93, unreachable_format_padding=28,
        padding_has_no_owner_or_model_state=True, padding_work_is_charged=True,
        native_root_policy_not_injected=True, no_output_quality_training=True,
        equivalence_scope="same frozen requests, calls=4, declared losses, fixed quotes and no new information")
    return rules


def build(registry, native_identity):
    obj = objective(registry, native_identity)
    structure = build_structure()
    nodes, counts = structure["nodes"], structure["counts"]
    physical = [n for n in nodes if n["padding"] is False]
    ids = {tuple(n["progress"]): n["id"] for n in physical}
    if (len(nodes), len(physical), len(ids), counts["services"], counts["tails"],
            counts["edges"], max(counts["layer_widths"])) != (121, 93, 93, 200, 120, 320, 27):
        raise ValueError("fixed calls4 physical and format structure changed")
    for index, n in enumerate(nodes):
        if n["id"] != index:
            raise ValueError("canonical numerical record order")
        if n["padding"] is True:
            if n["id"] < 93 or n["progress"] is not None or n["actions"]:
                raise ValueError("format padding must be disconnected and nonphysical")
        else:
            if n["id"] >= 93 or n["layer"] != sum(n["progress"]):
                raise ValueError("physical prefix mapping")
            contract.remaining(n["progress"], HARD_LIMITS)
            if any(a["next"] >= 93 or nodes[a["next"]]["padding"] is not False for a in n["actions"]):
                raise ValueError("a service cannot enter format padding")
    bound = Fraction.from_float(contract.PROFILE["reward_bound"])
    for n in nodes:
        if any(Fraction(fee, contract.SCALE) > bound
               for fee in [n["wait_fee"], *(a["fee"] for a in n["actions"])]):
            raise ValueError("fixed progress fee exceeds exact binary64 admission domain")
    state_map = dict(schema="hepta.actual-four-calls4-progress-quotient.v1",
        registry_generation=registry.generation, requests=registry.support(),
        hard_limits=list(HARD_LIMITS), coordinates=list(contract.KINDS),
        maximum_progress=contract.MAX_PROGRESS, states=structure["state_map"],
        unreachable_format_records=[dict(id=n["id"], layer=n["layer"],
            progress=None, physical_state=False) for n in nodes if n["padding"]],
        physical_mapping_excludes_all_padding=True)
    obj_digest = contract.digest(obj)
    context = dict(schema=PROFILE, objective_digest=obj_digest, state_map_digest=contract.digest(state_map),
        registry_generation=registry.generation, resource_digest=registry.resource_digest,
        request_support=registry.support(), controller_sources=sources(),
        control_legal_actions_digest=action_set_digest(CONTROL_ACTIONS),
        profile_words=contract.profile_words(), hard_limits=list(HARD_LIMITS),
        initial_state=0, layers=37, counts=counts, nodes=nodes)
    graph = dict(name="actual_four_modal_ndu_tail_calls4", layers=37, initial=0, nodes=nodes,
        profile=[contract.PROFILE[k] for k in ("delta", "rho", "lambda_", "beta", "bound", "reward_bound")],
        counts=counts,
        bindings=[registry.generation, contract.digest(state_map), obj_digest, contract.digest(context)])
    control = Binding(registry.generation, obj_digest, action_set_digest(CONTROL_ACTIONS),
        contract.digest(dict(requests=registry.support(), graph_bindings=graph["bindings"],
                             controller_sources=sources())), registry.resource_digest)
    return obj, graph, ids, control, registry.adapters(obj_digest)
