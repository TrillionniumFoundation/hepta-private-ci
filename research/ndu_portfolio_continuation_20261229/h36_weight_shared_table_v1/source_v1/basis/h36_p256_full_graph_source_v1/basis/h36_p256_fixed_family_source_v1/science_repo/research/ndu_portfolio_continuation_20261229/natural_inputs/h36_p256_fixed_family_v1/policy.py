"""A complete finite deterministic continuation; all original slot charges remain."""
from dataclasses import dataclass, asdict
from four_modal_joint_v1 import four_contract as old
from .selection import digest, encode, integer, need, MAX_POLICY
from .common import step

POLICY_SCHEMA = "hepta.h36-is-fixed-path.v1"


@dataclass(frozen=True)
class FrozenStep:
    slot: int
    before: tuple
    action: str
    after: tuple
    tail_after: bool
    fee_ticks: int
    quote: tuple


@dataclass(frozen=True)
class FrozenPolicy:
    start_slot: int
    start_progress: tuple
    start_tail: bool
    steps: tuple
    terminal_ticks: int
    objective_digest: str
    quality_digest: str
    snapshot_digest: str
    plan_digest: str


def _progress(value):
    need(type(value) is tuple, "TUPLE_PROGRESS")
    return old.progress(value)


def validate(policy, work, trace):
    step(work, trace, "policy_type", lambda: need(type(policy) is FrozenPolicy,
                                                "FROZEN_POLICY_TYPE"))
    def header():
        integer(policy.start_slot, 0, 35, "START_SLOT")
        _progress(policy.start_progress)
        need(type(policy.start_tail) is bool, "START_TAIL")
        need(type(policy.steps) is tuple
             and len(policy.steps) == 36 - policy.start_slot, "COMPLETE_REMAINING_CLOCK")
        integer(policy.terminal_ticks, 0, 4 * old.SCALE, "TRUE_TERMINAL_TICKS")
        for value in (policy.objective_digest, policy.quality_digest,
                      policy.snapshot_digest, policy.plan_digest):
            digest(value)
    step(work, trace, "policy_header", header, 16)
    progress, tail = policy.start_progress, policy.start_tail
    for offset, row in enumerate(policy.steps):
        def one():
            need(type(row) is FrozenStep, "FROZEN_STEP_TYPE")
            slot = policy.start_slot + offset
            integer(row.slot, 0, 35, "STEP_SLOT")
            need(row.slot == slot and _progress(row.before) == progress,
                 "STEP_SOURCE_CLOCK")
            _progress(row.after)
            need(type(row.action) is str and type(row.tail_after) is bool,
                 "STEP_ACTION_TYPE")
            legal = old.ndu_legal_actions(slot, progress, old.FULL_PHYSICAL_COST, tail)
            need((row.action, row.after) in legal, "REAL_LEGAL_ACTION")
            need(row.tail_after == (row.action == "wait"), "ABSORBING_TAIL")
            integer(row.fee_ticks, 0, 4 * old.SCALE, "TRUE_FEE_TICKS")
            need(row.fee_ticks == old.slot_fee(progress, row.action),
                 "EXACT_ORIGINAL_FEE")
            need(type(row.quote) is tuple and len(row.quote) == 4,
                 "FOUR_AXIS_QUOTE")
            for value, maximum in zip(row.quote, old.FULL_PHYSICAL_COST):
                integer(value, 0, maximum, "QUOTE_INTEGER")
            need(row.quote == old.NEXT_COST[row.action], "ORIGINAL_PHYSICAL_QUOTE")
            return row.after, row.tail_after
        progress, tail = step(work, trace, "policy_step", one, 32)
    need(len(policy.steps) > 0, "NONEMPTY_REMAINING_PATH")
    return progress


def policy_record(policy):
    return encode(dict(schema=POLICY_SCHEMA, purpose="OFFLINE_REPLAY_SUPERVISION_ONLY",
        source_authentication=False, stochastic_failures_modeled=False,
        definition="complete reachable path under the declared frozen successful model",
        policy=asdict(policy)), MAX_POLICY)


def freeze_paths(snapshot, view, graph, ids, plan, quality, work, trace):
    """Use old choice fields only; no old numerical endpoint is consumed."""
    from four_modal_ndu_joint_v1.controller_state import choose
    from h36_is_quality_replay_v1.quality_contract import terminal_debit_ticks
    start, initial, initial_tail = view["slot"], tuple(view["progress"]), view["tail_mode"]
    policies = []
    for legal in view["legal_actions"]:
        p, tail, rows = initial, initial_tail, []
        first = "wait" if legal["action"] == "TAIL" else legal["action"]
        for slot in range(start, 36):
            def append():
                nonlocal p, tail
                if slot == start:
                    options = old.ndu_legal_actions(slot, p, old.FULL_PHYSICAL_COST, tail)
                    matches = [after for label, after in options if label == first]
                    need(len(matches) == 1, "FIRST_ACTION_AVAILABLE")
                    label, after, next_tail = first, matches[0], first == "wait"
                else:
                    label, after, next_tail = choose(graph, ids, plan, slot, p, tail)
                row = FrozenStep(slot, p, label, after, next_tail,
                    old.slot_fee(p, label), old.NEXT_COST[label])
                rows.append(row)
                p, tail = after, next_tail
                return row
            step(work, trace, "freeze_slot", append, 32)
        result = FrozenPolicy(start, initial, initial_tail, tuple(rows),
            terminal_debit_ticks(p, quality), view["run"]["objective"],
            quality.digest, snapshot.digest, view["owner_plan_digest"])
        step(work, trace, "freeze_policy", lambda: policies.append(result), 8)
    need(1 <= len(policies) <= 5, "COMPLETE_FIRST_ACTION_FAMILY")
    return tuple(policies)
