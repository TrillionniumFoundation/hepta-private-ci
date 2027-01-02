"""Stateless research replay of original owner projections; no writer capabilities."""
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
from contracts import ZERO, digest, identity, integer, projection_digest, require

R2_SHA256 = "fb320fcc3672ca699df67927e7105f63fc58ed70b8981c4daabbafb09498570e"
_REFERENCE = Path(__file__).parent.parent / "rsi_acceptance_anytime_carry_r2" / "reference.py"
require(sha256(_REFERENCE.read_bytes()).hexdigest() == R2_SHA256, "R2_SOURCE_IDENTITY")
_SPEC = importlib.util.spec_from_file_location("hepta_owner_bridge_frozen_r2", _REFERENCE)
R2 = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = R2
_SPEC.loader.exec_module(R2)


def validate_plan(plan):
    ident = plan.identity
    for value in (ident.plan_id, ident.candidate_id, ident.baseline_id,
                  ident.final_holdout_window_id):
        identity(value)
    require(ident.claim_scope in ("Qualification", "SystemLongitudinal"), "CLAIM_SCOPE")
    require(ident.candidate_id != ident.baseline_id, "SAME_CANDIDATE")
    for key, value in asdict(ident).items():
        if key.endswith("_digest"):
            digest(value)
    integer(plan.family_alpha_ppm, 1, 100_000, "FAMILY_ALPHA")
    integer(plan.simultaneous_comparisons, 1, 1024, "MULTIPLICITY")
    integer(plan.fold_count, 2, 32, "FOLD_COUNT")


def original_consumption(owner, pins):
    require(owner.commit_status == "Committed", "ORIGINAL_COMMIT_UNRESOLVED")
    require(owner.anchor == pins.risk_anchor, "ORIGINAL_ANCHOR_MISMATCH")
    anchor = owner.anchor
    identity(owner.owner_id)
    for value in (owner.lease_digest, anchor.policy_binding, anchor.state_digest):
        digest(value)
    integer(anchor.global_alpha_ppm, 1, 100_000, "GLOBAL_ALPHA")
    integer(anchor.fence_generation, 1, (1 << 64) - 1, "FENCE")
    integer(anchor.spent_alpha_ppm, 0, anchor.global_alpha_ppm, "SPENT_ALPHA")
    integer(anchor.remaining_alpha_ppm, 0, anchor.global_alpha_ppm, "REMAINING_ALPHA")
    require(anchor.spent_alpha_ppm + anchor.remaining_alpha_ppm
            == anchor.global_alpha_ppm, "RISK_TOTAL")
    require(type(owner.records) is tuple and 1 <= len(owner.records) <= 8192,
            "RESEARCH_JOURNAL_LIMIT")
    integer(anchor.record_count, 1, 8192, "RECORD_COUNT")
    require(len(owner.records) == anchor.record_count, "TRUNCATED_OWNER_HISTORY")
    head, spent, selected = ZERO, 0, None
    plan_ids, holdouts, windows = set(), set(), set()
    for sequence, entry in enumerate(owner.records, 1):
        validate_plan(entry.plan)
        ident = entry.plan.identity
        require(type(entry.sequence) is int and entry.sequence == sequence
                and entry.predecessor_head_digest == head, "ORIGINAL_JOURNAL_ORDER")
        require(ident.plan_id not in plan_ids and ident.final_holdout_digest not in holdouts
                and ident.final_holdout_window_id not in windows, "REUSED_ORIGINAL_HOLDOUT")
        require(entry.use_identity == ident, "ORIGINAL_USE_BINDING")
        for value in (entry.record_digest, entry.registry_digest, entry.use_digest):
            digest(value)
        plan_ids.add(ident.plan_id)
        holdouts.add(ident.final_holdout_digest)
        windows.add(ident.final_holdout_window_id)
        head, spent = entry.record_digest, spent + entry.plan.family_alpha_ppm
        if ident.plan_id == pins.plan.identity.plan_id:
            require(entry.plan == pins.plan, "ORIGINAL_PLAN_MISMATCH")
            selected = entry
    require(head == owner.journal_head_digest, "ORIGINAL_JOURNAL_HEAD")
    require(spent == anchor.spent_alpha_ppm, "ORIGINAL_RISK_SUM")
    require(selected is not None, "PLAN_NOT_CONSUMED")
    return selected

def frozen_comparison(contract, pins, comparison_id):
    require(contract.plan == pins.plan, "FROZEN_PLAN_CHANGED")
    require(contract.artifacts == pins.artifacts, "FROZEN_ARTIFACT_CHANGED")
    for artifact in (contract.artifacts.candidate, contract.artifacts.baseline):
        for value in (artifact.payload_digest, artifact.runtime_digest,
                      artifact.adapter_semantics_digest):
            digest(value)
        integer(artifact.encoded_size_bytes, 1, 16 * 1024 * 1024, "ARTIFACT_SIZE")
        integer(artifact.generation, 1, (1 << 64)-1, "ARTIFACT_GENERATION")
    require(projection_digest(contract) == pins.proposed_contract_digest,
            "PROPOSED_CONTRACT_CHANGED")
    require(contract.evidence_kind == "R2PairedNetUtilityResearchV0", "EVIDENCE_KIND")
    digest(contract.evaluation_protocol_digest)
    require(type(contract.comparisons) is tuple
            and len(contract.comparisons) == pins.plan.simultaneous_comparisons,
            "DIRECTIONS_NOT_FROZEN")
    names, selected = set(), None
    for comparison in contract.comparisons:
        identity(comparison.comparison_id)
        require(comparison.comparison_id not in names, "DUPLICATE_COMPARISON")
        names.add(comparison.comparison_id)
        require(comparison.direction in ("Higher", "Lower"), "DIRECTION")
        integer(comparison.threshold_numerator, -(1 << 63), (1 << 63)-1, "THRESHOLD")
        integer(comparison.threshold_denominator, 1, (1 << 63)-1, "THRESHOLD")
        threshold = Fraction(comparison.threshold_numerator, comparison.threshold_denominator)
        require(-1 <= threshold <= 1, "THRESHOLD")
        digest(comparison.unit_profile_digest)
        digest(comparison.complete_cost_scope_digest)
        require(type(comparison.positions) is tuple
                and 1 <= len(comparison.positions) <= 4096, "RESEARCH_POSITION_LIMIT")
        units, episodes = set(), set()
        for position in comparison.positions:
            for value in (position.unit_id, position.candidate_episode_id,
                          position.baseline_episode_id):
                identity(value)
            for deadline in (position.candidate_latest_observable_at,
                             position.baseline_latest_observable_at):
                integer(deadline, 0, (1 << 64)-1, "FROZEN_ENDPOINT")
            pair = (position.candidate_episode_id, position.baseline_episode_id)
            require(position.unit_id not in units and pair[0] != pair[1]
                    and not episodes.intersection(pair), "DUPLICATE_POSITION")
            units.add(position.unit_id)
            episodes.update(pair)
        if comparison.comparison_id == comparison_id:
            selected = comparison
    require(selected is not None, "UNKNOWN_COMPARISON")
    alpha, count = pins.plan.family_alpha_ppm, pins.plan.simultaneous_comparisons
    inverse = (1_000_000 * count + alpha - 1) // alpha
    require(2 <= inverse <= R2.MAX_INVERSE_ALPHA, "R2_ALPHA_PROFILE_UNREPRESENTABLE")
    return selected, inverse


def outcome_heads(readback, comparison):
    episodes = {episode: deadline for pair in comparison.positions
                for episode, deadline in (
                    (pair.candidate_episode_id, pair.candidate_latest_observable_at),
                    (pair.baseline_episode_id, pair.baseline_latest_observable_at))}
    require(type(readback.records) is tuple and len(readback.records) <= 32768,
            "RESEARCH_OUTCOME_LIMIT")
    heads, record_ids, outcome_ids = {}, set(), set()
    for row in readback.records:
        for value in (row.record_id, row.outcome_id, row.episode_id):
            identity(value)
        require(row.episode_id in episodes, "FOREIGN_EPISODE")
        require(row.record_id not in record_ids and row.outcome_id not in outcome_ids,
                "DUPLICATE_OUTCOME")
        require(type(row.revoked) is bool and not row.revoked, "REVOKED_SOURCE")
        require(row.unit_profile_digest == comparison.unit_profile_digest, "UTILITY_PROFILE")
        integer(row.latest_observable_at, 0, (1 << 64)-1, "OUTCOME_TIME")
        require(row.latest_observable_at == episodes[row.episode_id], "ORIGINAL_ENDPOINT_CHANGED")
        for moment in (row.observed_at, row.finalized_at):
            if moment is not None:
                integer(moment, 0, (1 << 64)-1, "OUTCOME_TIME")
        previous = heads.get(row.episode_id)
        require(row.correction_predecessor == (previous.outcome_id if previous else None),
                "ORIGINAL_CORRECTION_HEAD")
        if row.terminality == "Pending":
            require(all(value is None for value in
                        (row.value_q32, row.observed_at, row.finalized_at,
                         row.censoring_reason, row.correction_predecessor)), "OUTCOME_STATE")
        elif row.terminality == "Censored":
            require(row.value_q32 is None and row.observed_at is None
                    and row.finalized_at is not None
                    and row.finalized_at >= row.latest_observable_at
                    and row.censoring_reason is not None, "OUTCOME_STATE")
            identity(row.censoring_reason)
        elif row.terminality == "Terminal":
            integer(row.value_q32, -(1 << 32), 1 << 32, "UTILITY_OUT_OF_RANGE")
            require(row.observed_at is not None and row.finalized_at is not None
                    and row.observed_at <= row.latest_observable_at
                    and row.finalized_at >= row.observed_at
                    and row.censoring_reason is None, "OUTCOME_STATE")
        else:
            raise ValueError("OUTCOME_STATE")
        if previous is not None and previous.terminality == "Terminal":
            require(row.terminality == "Terminal" and row.value_q32 == previous.value_q32,
                    "FINALIZED_VALUE_CORRECTION_REQUIRES_INVALIDATION")
        heads[row.episode_id] = row
        record_ids.add(row.record_id)
        outcome_ids.add(row.outcome_id)
    require(type(readback.expected_episode_heads) is tuple
            and tuple(sorted(readback.expected_episode_heads))
            == tuple(sorted((episode, row.outcome_id) for episode, row in heads.items())),
            "OUTCOME_OWNER_HEAD_MISMATCH")
    return heads

def replay(owner, pins, contract, comparison_id, readback):
    """Recompute the original fixed positions; never consume/release/reset."""
    selected = original_consumption(owner, pins)
    comparison, inverse = frozen_comparison(contract, pins, comparison_id)
    heads = outcome_heads(readback, comparison)
    intervals, resolved = [], 0
    for position in comparison.positions:
        bounds = []
        for episode in (position.candidate_episode_id, position.baseline_episode_id):
            row = heads.get(episode)
            if row is not None and row.terminality == "Terminal":
                point = Fraction(row.value_q32, 1 << 32)
                bounds.append((point, point))
            else:
                bounds.append((Fraction(-1), Fraction(1)))
        (candidate_low, candidate_high), (baseline_low, baseline_high) = bounds
        resolved += int(candidate_low == candidate_high and baseline_low == baseline_high)
        lower, upper = ((candidate_low-baseline_high)/2,
                        (candidate_high-baseline_low)/2) if comparison.direction == "Higher" else (
            (baseline_low-candidate_high)/2, (baseline_high-candidate_low)/2)
        intervals.append((position.unit_id, lower, upper))
    threshold = Fraction(comparison.threshold_numerator, comparison.threshold_denominator)
    numeric = R2.evaluate_prefix(inverse, threshold, intervals)
    return {
        "schema": "hepta.research.original-owner-replay.v0",
        "plan_identity": asdict(pins.plan.identity),
        "original_artifact_pair": asdict(pins.artifacts),
        "original_risk_anchor": asdict(owner.anchor),
        "consumption_sequence": selected.sequence,
        "original_use_digest": selected.use_digest,
        "comparison_id": comparison_id,
        "inverse_alpha": inverse,
        "family_error_bound": str(Fraction(pins.plan.simultaneous_comparisons, inverse)),
        "original_position_ids": tuple(row[0] for row in intervals),
        "resolved_pair_count": resolved,
        "outcome_revision_records": len(readback.records)-len(heads),
        "original_episode_heads": tuple(sorted(readback.expected_episode_heads)),
        "numeric": numeric,
        "input_authentication_verified": False,
        "production_profile_available": False,
        "new_budget_spend_ppm": 0,
        "provider_release_calls": 0,
        "authorizes_adoption": False,
        "selection_eligible": False,
        "next_use_verified": False,
    }
