"""New holding objective over the unchanged historical completion-service graph."""
import json
from pathlib import Path

import frozen_contract as parent
from frozen_contract import (AXES, CLEANUP_TICKS, COMPLETION_LOSS_TICKS, DISPATCH_TICKS,
    HORIZON, INPUT_MANIFEST_SHA256, KINDS, MAC_BUDGETS, MAXIMUM_OWNER_OPERATIONS,
    MAX_PROGRESS, MODEL_GENERATION, NATIVE_MAX_MILLISECONDS, NATIVE_MAX_OPERATIONS,
    NATIVE_OPERATION_TICKS, NEXT_COST, POLICY_GAP_CU, PROFILE, RESOURCE_PRICE_TICKS,
    SETUP_TICKS, TICKS_PER_CU, canonical, cleanup_operations, cumulative_cost, digest,
    integer, legal_actions, limits, next_action, owner_remaining, phase, profile_words,
    remaining, spent, terminal_loss_ticks, validate_progress)
from holding_profile import compile_profile, fee_ticks, holding_ticks

HOLDING_SOURCE_FREEZE_SHA256 = "1900c12bb6b4a0bac626fd3af6afafae91e7563814e1a08ca31d01873219f54b"
HOLDING_ACTUAL_QUALIFICATION_SHA256 = "d2090a6e0484af682b679c8755e0a386875b7fd25bbbeb05a6f9b891ee8a5bfe"
_metadata = json.loads((Path(__file__).with_name("FROZEN_CONTRACT_METADATA.json")).read_text())
HOLDING_PROFILE = compile_profile(_metadata)


def slot_fee_ticks(action, progress):
    """Charge potential at the start of this slot, including an idle slot."""
    validate_progress(progress)
    return fee_ticks(HOLDING_PROFILE, progress, action)


def cost_schema():
    result = parent.cost_schema()
    result.update(schema="hepta.holding-completion-service-costs.v1",
        parent_cost_schema_digest=digest(parent.cost_schema()),
        holding=dict(schema="hepta.residual-aware-holding.v2",
            source_freeze_sha256=HOLDING_SOURCE_FREEZE_SHA256,
            qualification_sha256=HOLDING_ACTUAL_QUALIFICATION_SHA256,
            weight="ceil(exact_binary64(delta)*exact_binary64(rho)*action_ticks)+256",
            per_phase_weights=HOLDING_PROFILE["weights"],
            margin_ticks=HOLDING_PROFILE["margin_ticks"],
            initial_holding_ticks=HOLDING_PROFILE["initial_holding_ticks"],
            maximum_slot_fee_ticks=HOLDING_PROFILE["maximum_fee_ticks"],
            charged_at="start of every generation slot before the selected action",
            potential="sum of every declared remaining phase weight",
            unaffordable_remaining_phases_included=True,
            setup_and_terminal_cleanup_potential_charges=False,
            holding_is_declared_preference_not_measured_latency=True))
    return result


def objective(mac_budget):
    result = parent.objective(mac_budget)
    result.update(schema="hepta.holding-completion-service-objective.v1",
        parent_objective_digest=digest(parent.objective(mac_budget)),
        cost_schema=cost_schema(),
        source_goal="remove profitable WAIT-action inversions within the fixed control-loss gate",
        holding_model_is_new_objective=True,
        actual_comparison_requires_complete_setup_fee=True,
        preference_improvement_is_not_natural_output_quality=True)
    return result
