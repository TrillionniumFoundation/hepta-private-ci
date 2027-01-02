"""Synthetic fault replays only: no authenticated task, adoption, or provider call."""
from dataclasses import asdict, replace
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from contracts import (ArtifactIdentity, ArtifactPair, CompareIdentity, Comparison,
                       JournalEntry, OriginalPins,
                       OutcomeProjection, OutcomeReadback, OwnerProjection,
                       PairPosition, PlanProjection, ProposedContract, RiskAnchor,
                       ZERO, projection_digest)
from replay import R2, replay

SCALE = 1 << 32


def checksum(label):
    return sha256(("synthetic-fixture:" + label).encode()).hexdigest()


def plan(label, alpha, count):
    ident = CompareIdentity(label, "Qualification", label+"-candidate", label+"-baseline",
                            checksum("objective"), checksum(label+"-dataset"),
                            checksum(label+"-estimand"), checksum(label+"-metric"),
                            label+"-window", checksum(label+"-holdout"), checksum(label))
    return PlanProjection(ident, alpha, count, 2)


def fixtures(alpha=60_000, count=2, positions=24):
    active = plan("active", alpha, count)
    historical = plan("previous", 10_000, 1)
    entries = (JournalEntry(1, ZERO, checksum("record1"), historical, historical.identity,
                            checksum("registry1"), checksum("use1")),
               JournalEntry(2, checksum("record1"), checksum("record2"), active,
                            active.identity, checksum("registry2"), checksum("use2")))
    anchor = RiskAnchor(checksum("policy"), 100_000, alpha+10_000, 90_000-alpha,
                        3, 2, checksum("original-cas"))
    owner = OwnerProjection(anchor, "original-owner", checksum("lease"),
                            checksum("record2"), entries, "Committed")
    pairs = tuple(PairPosition("unit"+str(i), "candidate"+str(i), "baseline"+str(i), 10, 10)
                  for i in range(positions))
    comparisons = tuple(Comparison("comparison"+str(i), "Higher" if i == 0 else "Lower",
                                    0, 1, checksum("net-utility-profile"),
                                    checksum("complete-cost-scope"), pairs)
                        for i in range(count))
    artifacts = ArtifactPair(
        ArtifactIdentity(checksum("candidate-payload"), 123, 2, checksum("runtime"),
                         checksum("adapter")),
        ArtifactIdentity(checksum("baseline-payload"), 111, 1, checksum("runtime"),
                         checksum("adapter")))
    contract = ProposedContract(active, checksum("new-protocol"),
                                "R2PairedNetUtilityResearchV0", artifacts, comparisons)
    pins = OriginalPins(anchor, active, projection_digest(contract), artifacts)
    outcomes = tuple(OutcomeProjection("record-"+episode, "outcome-"+episode, episode,
                                      checksum("net-utility-profile"), "Terminal",
                                      value, None, 5, 10, 11, None)
                     for pair in pairs
                     for episode, value in ((pair.candidate_episode_id, SCALE),
                                             (pair.baseline_episode_id, -SCALE)))
    return owner, pins, contract, readback(outcomes)


def readback(rows):
    heads = {}
    for row in rows:
        heads[row.episode_id] = row.outcome_id
    return OutcomeReadback(tuple(rows), tuple(sorted(heads.items())))


def run():
    owner, pins, contract, data = fixtures()
    args = (owner, pins, contract, "comparison0", data)
    snapshots = tuple(projection_digest(x) for x in (owner, pins, contract, data))
    initial = replay(*args)
    assert replay(*args) == initial
    assert tuple(projection_digest(x) for x in (owner, pins, contract, data)) == snapshots
    assert initial["inverse_alpha"] == 34
    assert Fraction(initial["family_error_bound"]) <= Fraction(60_000, 1_000_000)
    assert Fraction(2, 33) > Fraction(60_000, 1_000_000)
    assert initial["numeric"]["numerical_crossing"]
    assert not initial["authorizes_adoption"] and not initial["next_use_verified"]
    assert initial["new_budget_spend_ppm"] == initial["provider_release_calls"] == 0

    pair = contract.comparisons[0].positions[3]
    delayed = {pair.candidate_episode_id, pair.baseline_episode_id}
    pending_rows = tuple(replace(row, terminality="Pending", value_q32=None,
                                 observed_at=None, finalized_at=None)
                         if row.episode_id in delayed else row for row in data.records)
    pending = readback(pending_rows)
    before = replay(owner, pins, contract, "comparison0", pending)
    corrections = tuple(replace(row, record_id=row.record_id+"-revision",
                                outcome_id=row.outcome_id+"-revision",
                                correction_predecessor=row.outcome_id, finalized_at=14)
                        for row in data.records if row.episode_id in delayed)
    restored = readback(pending_rows+corrections)
    after = replay(owner, pins, contract, "comparison0", restored)
    assert before["original_position_ids"] == after["original_position_ids"]
    assert before["numeric"]["observations"] == after["numeric"]["observations"] == 24
    assert before["original_risk_anchor"] == after["original_risk_anchor"] == asdict(owner.anchor)
    assert before["original_use_digest"] == after["original_use_digest"]
    assert after["numeric"] == initial["numeric"] and after["outcome_revision_records"] == 2
    assert all(a >= b for a, b in zip(after["numeric"]["scaled_capitals"],
                                      before["numeric"]["scaled_capitals"], strict=True))
    assert after["numeric"]["scaled_capitals"] != before["numeric"]["scaled_capitals"]

    censored = tuple(replace(row, terminality="Censored", value_q32=None, observed_at=None,
                             finalized_at=12, censoring_reason="delayed-cost-audit",
                             record_id=row.record_id+"-censor", outcome_id=row.outcome_id+"-censor",
                             correction_predecessor=row.outcome_id)
                     for row in data.records if row.episode_id in delayed)
    censor_view = readback(pending_rows+censored)
    assert replay(owner, pins, contract, "comparison0", censor_view)["numeric"] == before["numeric"]
    terminal = tuple(replace(row, correction_predecessor=row.correction_predecessor+"-censor")
                     for row in corrections)
    assert replay(owner, pins, contract, "comparison0",
                  readback(pending_rows+censored+terminal))["numeric"] == initial["numeric"]

    failures = {}
    def rejects(name, expected, changed):
        try:
            replay(*changed)
        except ValueError as error:
            assert str(error) == expected, (name, str(error), expected)
            failures[name] = expected
        else:
            raise AssertionError("fault accepted: " + name)

    def with_owner(changed):
        return changed, pins, contract, "comparison0", data

    def with_data(changed):
        return owner, pins, contract, "comparison0", changed

    for status in ("Indeterminate", "Conflict", "Prepared"):
        rejects("commit_"+status, "ORIGINAL_COMMIT_UNRESOLVED",
                with_owner(replace(owner, commit_status=status)))
    rejects("stale_anchor", "ORIGINAL_ANCHOR_MISMATCH",
            with_owner(replace(owner, anchor=replace(owner.anchor, fence_generation=2))))
    rejects("truncated_history", "TRUNCATED_OWNER_HISTORY",
            with_owner(replace(owner, records=owner.records[1:])))
    rejects("reordered_history", "ORIGINAL_JOURNAL_ORDER",
            with_owner(replace(owner, records=owner.records[::-1])))
    rejects("use_candidate_swapped", "ORIGINAL_USE_BINDING",
            with_owner(replace(owner, records=(owner.records[0], replace(owner.records[1],
                use_identity=replace(pins.plan.identity, candidate_id="foreign-candidate"))))))
    changed_old = replace(owner.records[0], plan=replace(owner.records[0].plan,
                                                        family_alpha_ppm=9000))
    rejects("history_budget_tamper", "ORIGINAL_RISK_SUM",
            with_owner(replace(owner, records=(changed_old, owner.records[1]))))
    rejects("wrong_journal_head", "ORIGINAL_JOURNAL_HEAD",
            with_owner(replace(owner, journal_head_digest=checksum("foreign-head"))))
    duplicate = replace(owner.records[1], plan=owner.records[0].plan,
                        use_identity=owner.records[0].use_identity)
    rejects("holdout_reuse", "REUSED_ORIGINAL_HOLDOUT",
            with_owner(replace(owner, records=(owner.records[0], duplicate))))
    altered = replace(contract, plan=replace(pins.plan,
                      identity=replace(pins.plan.identity, dataset_digest=checksum("different-data"))))
    rejects("frozen_dataset_changed", "FROZEN_PLAN_CHANGED",
            (owner, pins, altered, "comparison0", data))
    for name, comparison in (
            ("pair_order_changed", replace(contract.comparisons[0],
                positions=contract.comparisons[0].positions[::-1])),
            ("direction_changed", replace(contract.comparisons[0], direction="Lower")),
            ("cost_scope_changed", replace(contract.comparisons[0],
                complete_cost_scope_digest=checksum("omit-training-cost")))):
        altered = replace(contract, comparisons=(comparison, contract.comparisons[1]))
        rejects(name, "PROPOSED_CONTRACT_CHANGED", (owner, pins, altered, "comparison0", data))
    altered = replace(contract, artifacts=ArtifactPair(contract.artifacts.baseline,
                                                       contract.artifacts.candidate))
    rejects("payload_pair_swapped", "FROZEN_ARTIFACT_CHANGED",
            (owner, pins, altered, "comparison0", data))
    altered = replace(contract, comparisons=contract.comparisons[:1])
    repinned = replace(pins, proposed_contract_digest=projection_digest(altered))
    rejects("missing_frozen_direction", "DIRECTIONS_NOT_FROZEN",
            (owner, repinned, altered, "comparison0", data))
    duplicate_pair = replace(contract.comparisons[0],
                             positions=(contract.comparisons[0].positions[0],)*2)
    altered = replace(contract, comparisons=(duplicate_pair, contract.comparisons[1]))
    repinned = replace(pins, proposed_contract_digest=projection_digest(altered))
    rejects("duplicate_original_position", "DUPLICATE_POSITION",
            (owner, repinned, altered, "comparison0", data))

    rejects("truncated_outcome_history", "OUTCOME_OWNER_HEAD_MISMATCH",
            with_data(replace(data, records=data.records[:-1])))
    rejects("duplicate_outcome_record", "DUPLICATE_OUTCOME",
            with_data(readback(data.records+(data.records[0],))))
    for name, code, changed in (
            ("foreign_episode", "FOREIGN_EPISODE", replace(data.records[0], episode_id="foreign")),
            ("profile_changed", "UTILITY_PROFILE",
             replace(data.records[0], unit_profile_digest=checksum("gross-not-net"))),
            ("revoked_source", "REVOKED_SOURCE", replace(data.records[0], revoked=True)),
            ("utility_overflow", "UTILITY_OUT_OF_RANGE",
             replace(data.records[0], value_q32=SCALE+1)),
            ("invalid_terminal_time", "OUTCOME_STATE",
             replace(data.records[0], observed_at=12)),
            ("foreign_correction", "ORIGINAL_CORRECTION_HEAD",
             replace(data.records[0], correction_predecessor=data.records[1].outcome_id))):
        rejects(name, code, with_data(readback((changed,)+data.records[1:])))
    extended = replace(corrections[0], observed_at=11, latest_observable_at=11)
    rejects("pending_endpoint_extended", "ORIGINAL_ENDPOINT_CHANGED",
            with_data(readback(pending_rows+(extended, corrections[1]))))
    root_extended = replace(data.records[0], latest_observable_at=11)
    rejects("root_endpoint_extended", "ORIGINAL_ENDPOINT_CHANGED",
            with_data(readback((root_extended,)+data.records[1:])))
    stale = replace(corrections[0], record_id="stale-record", outcome_id="stale-outcome")
    rejects("correction_of_nonhead", "ORIGINAL_CORRECTION_HEAD",
            with_data(readback(restored.records+(stale,))))
    root_again = replace(data.records[0], record_id="second-root-record", outcome_id="second-root")
    rejects("second_root", "ORIGINAL_CORRECTION_HEAD",
            with_data(readback(data.records+(root_again,))))
    revised = replace(data.records[0], record_id="changed-terminal", outcome_id="changed-value",
                      correction_predecessor=data.records[0].outcome_id, value_q32=0)
    rejects("finalized_value_revised", "FINALIZED_VALUE_CORRECTION_REQUIRES_INVALIDATION",
            with_data(readback(data.records+(revised,))))
    same_value = replace(revised, value_q32=data.records[0].value_q32)
    unchanged = replay(*with_data(readback(data.records+(same_value,))))
    assert unchanged["numeric"] == initial["numeric"]
    assert unchanged["outcome_revision_records"] == 1

    over = replace(owner.anchor, global_alpha_ppm=60_000, remaining_alpha_ppm=0)
    rejects("campaign_overspend", "SPENT_ALPHA",
            (replace(owner, anchor=over), replace(pins, risk_anchor=over),
             contract, "comparison0", data))
    owner_small, pins_small, contract_small, data_small = fixtures(alpha=1)
    rejects("unrepresentable_alpha", "R2_ALPHA_PROFILE_UNREPRESENTABLE",
            (owner_small, pins_small, contract_small, "comparison0", data_small))
    owner_edge, pins_edge, contract_edge, data_edge = fixtures(alpha=2)
    edge = replay(owner_edge, pins_edge, contract_edge, "comparison0", data_edge)
    assert edge["inverse_alpha"] == 1_000_000
    negative = replay(owner, pins, contract, "comparison1", data)
    assert not negative["numeric"]["numerical_crossing"]
    unknown = replay(owner, pins, contract, "comparison0", readback(()))
    assert unknown["numeric"]["observations"] == 24 and unknown["resolved_pair_count"] == 0
    assert not unknown["numeric"]["numerical_crossing"]
    direct = R2.evaluate_prefix(34, Fraction(0),
                               [(pair.unit_id, Fraction(1), Fraction(1))
                                for pair in contract.comparisons[0].positions])
    assert initial["numeric"] == direct

    return {
        "schema": "hepta.research.owner-bridge-fault-replay.v0",
        "fixture_kind": "synthetic projections, not authenticated production receipts",
        "fault_rejections": failures, "fault_rejection_count": len(failures),
        "source_sha256": {name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                          for name in ("contracts.py", "replay.py", "test_replay.py")},
        "frozen_r2_sha256": sha256(Path(__file__).parent.parent.joinpath(
            "rsi_acceptance_anytime_carry_r2", "reference.py").read_bytes()).hexdigest(),
        "budget": {"family_alpha_ppm": 60000, "global_alpha_ppm": 100000,
                   "original_spent_ppm": 70000, "original_remaining_ppm": 30000,
                   "comparisons": 2, "inverse_alpha": 34, "family_error_bound": "1/17",
                   "new_budget_spend_ppm": after["new_budget_spend_ppm"]},
        "recovery": {"original_positions": after["original_position_ids"],
                     "observations_before": before["numeric"]["observations"],
                     "observations_after": after["numeric"]["observations"],
                     "revision_records": after["outcome_revision_records"],
                     "scaled_before": before["numeric"]["scaled_capitals"],
                     "scaled_after": after["numeric"]["scaled_capitals"],
                     "numeric_equals_direct_complete_original_prefix": True,
                     "exact_retry_equal": True, "inputs_unchanged": True},
        "numerical_crossing": after["numeric"]["numerical_crossing"],
        "selection_eligible": after["selection_eligible"],
        "next_use_verified": after["next_use_verified"],
        "production_adoptions": 0, "real_agent_episodes": 0,
        "provider_release_calls": after["provider_release_calls"],
        "rust_receipts_authenticated": False, "native_hia_executed": False,
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
