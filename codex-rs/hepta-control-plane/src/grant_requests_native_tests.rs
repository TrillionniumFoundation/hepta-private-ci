use std::fmt::Debug;

use super::super::*;
use super::admission;
use super::codec;
use pretty_assertions::assert_eq;

mod original {
    use super::super::super::*;
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/control_grant_requests/original_grant_function.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/control_grant_requests/original_snapshot_validation.rs.txt"
    ));
}

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected grant fixture error: {error:?}"),
    }
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn fixture(
    count: usize,
    payloads: usize,
) -> (
    GlobalStateSnapshotV1,
    PreparedPlanInputV1,
    FeasiblePlanReceiptV1,
) {
    assert!((2..=128).contains(&count));
    assert!(payloads <= 64);
    let generation = must(Generation::new(7));
    let snapshot = must(collect_snapshot(
        SnapshotRequestV1 {
            objective_digest: digest("grant-objective"),
            body_generation: generation,
            configuration_digest: digest("grant-configuration"),
            revocation_frontier_digest: digest("grant-revocations"),
            snapshot_policy_digest: digest("grant-snapshot-policy"),
            collected_at_micros: 1_000,
            maximum_owner_age_micros: 100,
            expires_at_micros: 2_000,
            required_owner_ids: vec![id("grant-owner")],
        },
        vec![OwnerSummaryV1 {
            owner_id: id("grant-owner"),
            revision: must(Revision::new(1)),
            objective_digest: digest("grant-objective"),
            body_generation: generation,
            configuration_digest: digest("grant-configuration"),
            observed_at_micros: 950,
            expires_at_micros: 1_800,
            readiness: OwnerReadinessV1::Ready,
            source_frontier_digest: digest("grant-frontier"),
            support_digest: digest("grant-support"),
        }],
    ));
    let candidates = (0..count)
        .map(|index| {
            let name = if index == 0 {
                "abstain".to_owned()
            } else {
                format!("grant-{index:03}")
            };
            PlanCandidateV1 {
                candidate_id: id(&name),
                operation_id: id(&format!("operation-{name}")),
                plan_digest: digest(&format!("plan-{name}")),
                required_owner_ids: vec![id("grant-owner")],
                final_payload_digests: (0..if index == 0 { 0 } else { payloads })
                    .map(|payload| digest(&format!("payload-{name}-{payload}")))
                    .collect(),
                resource_costs: vec![PlannerAxisValueV1 {
                    axis: id("grant-compute"),
                    value: FixedQ32::from_raw(if index == 0 { 0 } else { 1_i64 << 32 }),
                }],
            }
        })
        .collect();
    let prepared = must(prepare_plan(
        &snapshot,
        PlanningRequestV1 {
            plan_id: id("grant-plan"),
            now_micros: 1_000,
            deadline_micros: 1_700,
            evaluation_policy_digest: digest("grant-policy"),
            resource_profile_digest: digest("grant-resources"),
            candidates,
            resource_reservations: vec![ResourceReservationV1 {
                axis: id("grant-compute"),
                endowment: FixedQ32::from_raw(10_i64 << 32),
                essential_floor: FixedQ32::ZERO,
            }],
        },
    ));
    let chosen = id(&format!("grant-{:03}", count - 1));
    let evaluation = must(bind_ndu_plan_evaluation_v1(NduPlanEvaluationInputV1 {
        objective_digest: prepared.objective_digest,
        body_generation: generation,
        evaluation_policy_digest: prepared.evaluation_policy_digest,
        evaluation_digest: digest("grant-ndu-evaluation"),
        evaluated_candidate_ids: prepared
            .feasible_candidates
            .iter()
            .map(|value| value.candidate_id.clone())
            .collect(),
        rejected_candidate_ids: vec![],
        pareto_candidate_ids: vec![chosen.clone()],
        advisory_candidate_id: Some(chosen),
        uncertainty_digest: digest("grant-uncertainty"),
        disposition: PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
    }));
    let receipt = must(finalize_plan(&snapshot, &prepared, &evaluation, 1_100));
    (snapshot, prepared, receipt)
}
fn invoke(source: &[u8]) -> Vec<u8> {
    let mut reply = vec![0x91; codec::REPLY];
    let mut work = vec![0x57; codec::WORK];
    let before = source.to_vec();
    assert_eq!(
        must(codex_utils_hia_native::control_grant_requests(
            source, &mut reply, &mut work
        )) as usize,
        codec::REPLY
    );
    assert_eq!(source, before);
    assert_eq!(work, vec![0x57; codec::WORK]);
    reply
}
fn forged_error(reply: &mut [u8], status: u64, stage: u64) {
    reply[8..64].fill(0);
    reply[codec::REQUESTS..].fill(0);
    codec::put(reply, 8, status);
    codec::put(reply, 16, stage);
}

#[test]
fn full_original_objects_match_at_candidate_and_payload_bounds() {
    for (count, payloads) in [(2, 0), (2, 1), (128, 64)] {
        let (snapshot, prepared, receipt) = fixture(count, payloads);
        let expected = original::request_execution_grants(&snapshot, &prepared, &receipt, 1_200);
        let actual = super::request(&snapshot, &prepared, &receipt, 1_200);
        assert_eq!(actual, expected);
        assert!(!must(actual).authority.grants_any());
    }
}

#[test]
fn all_fabricated_error_statuses_on_success_are_rejected() {
    let (snapshot, prepared, receipt) = fixture(2, 2);
    let source = must(codec::encode(&snapshot, &prepared, &receipt, 1_200));
    let reply = invoke(&source);
    assert!(must(admission::decode(&source, &reply)).is_ok());
    for stage in 1..=25 {
        let mut changed = reply.clone();
        let status = match stage {
            2 => 2,
            3 | 22 => 3,
            4..=6 => 4,
            23 => 5,
            _ => 1,
        };
        forged_error(&mut changed, status, stage);
        assert!(
            admission::decode(&source, &changed).is_err(),
            "stage {stage}"
        );
    }
}

#[test]
fn true_later_error_cannot_replace_the_original_first_error() {
    let (mut snapshot, prepared, receipt) = fixture(2, 1);
    snapshot.snapshot_digest = digest("incorrect-snapshot-binding");
    let source = must(codec::encode(&snapshot, &prepared, &receipt, 900));
    let reply = invoke(&source);
    assert_eq!(codec::word(&reply, 16), 1);
    assert_eq!(
        super::request(&snapshot, &prepared, &receipt, 900),
        original::request_execution_grants(&snapshot, &prepared, &receipt, 900)
    );
    let mut changed = reply;
    forged_error(&mut changed, 2, 2);
    assert!(admission::decode(&source, &changed).is_err());
}

#[test]
fn complete_request_rows_counts_echo_and_authority_are_checked() {
    let (snapshot, prepared, receipt) = fixture(2, 2);
    let source = must(codec::encode(&snapshot, &prepared, &receipt, 1_200));
    let reply = invoke(&source);
    for offset in [
        0,
        8,
        16,
        24,
        32,
        40,
        48,
        56,
        64,
        64 + 640,
        codec::REQUESTS,
        codec::REQUESTS + 136,
        codec::REQUESTS + 272,
        codec::REQUESTS + 304,
        codec::REQUESTS + 336,
        codec::REQUESTS + 368,
        codec::REQUESTS + 400,
        codec::REQUESTS + 432,
        codec::REPLY - 1,
    ] {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            admission::decode(&source, &changed).is_err(),
            "byte {offset}"
        );
    }
    let mut truncated = reply;
    codec::put(&mut truncated, 32, 1);
    truncated[codec::REQUESTS + codec::REQUEST_STRIDE..].fill(0);
    assert!(admission::decode(&source, &truncated).is_err());
}

#[test]
fn coordinated_later_duplicate_match_cannot_replace_the_first_original_row() {
    let (snapshot, mut prepared, mut receipt) = fixture(3, 2);
    let later = prepared.feasible_candidates[2].clone();
    prepared.feasible_candidates[1] = PlanCandidateV1 {
        operation_id: id("first-original-operation"),
        final_payload_digests: vec![digest("first-original-payload")],
        ..later
    };
    prepared.candidate_set_digest = digest_candidates(&prepared.feasible_candidates);
    prepared.prepared_digest = digest_prepared_plan(&prepared);
    receipt.candidate_set_digest = prepared.candidate_set_digest;
    receipt.prepared_digest = prepared.prepared_digest;
    receipt.receipt_digest = digest_plan_receipt(&receipt);
    assert_eq!(
        super::request(&snapshot, &prepared, &receipt, 1_200),
        original::request_execution_grants(&snapshot, &prepared, &receipt, 1_200)
    );
    let source = must(codec::encode(&snapshot, &prepared, &receipt, 1_200));
    let mut reply = invoke(&source);
    assert_eq!(codec::word(&reply, 24), 2);
    let at = codec::CANDIDATES + 2 * codec::CANDIDATE_STRIDE;
    let count = codec::word(&source, at + 304);
    codec::put(&mut reply, 24, 3);
    codec::put(&mut reply, 32, count);
    reply[codec::REQUESTS..].fill(0);
    for index in 0..count as usize {
        let row = codec::REQUESTS + index * codec::REQUEST_STRIDE;
        for (from, to, length) in [
            (at + 136, row, 136),
            (at, row + 136, 136),
            (at + 272, row + 272, 32),
            (at + 312 + index * 32, row + 304, 32),
            (640, row + 336, 32),
            (384, row + 368, 32),
            (768, row + 400, 32),
            (40, row + 432, 8),
        ] {
            reply[to..to + length].copy_from_slice(&source[from..from + length]);
        }
    }
    assert!(admission::decode(&source, &reply).is_err());
}

#[test]
fn original_optional_choice_errors_and_unchecked_fields_are_preserved() {
    let (snapshot, prepared, receipt) = fixture(2, 2);
    for (chosen_id, chosen_plan) in [(false, false), (false, true), (true, false)] {
        let mut changed = receipt.clone();
        if !chosen_id {
            changed.chosen_candidate_id = None;
        }
        if !chosen_plan {
            changed.chosen_plan_digest = None;
        }
        changed.receipt_digest = digest_plan_receipt(&changed);
        assert_eq!(
            super::request(&snapshot, &prepared, &changed, 1_200),
            original::request_execution_grants(&snapshot, &prepared, &changed, 1_200)
        );
    }
    let mut changed_prepared = prepared;
    let mut changed_receipt = receipt;
    changed_prepared.expires_at_micros = 1_100;
    changed_prepared.feasible_candidates[1]
        .final_payload_digests
        .reverse();
    changed_prepared.candidate_set_digest =
        digest_candidates(&changed_prepared.feasible_candidates);
    changed_prepared.prepared_digest = digest_prepared_plan(&changed_prepared);
    changed_receipt.plan_id = id("different-receipt-plan-id");
    changed_receipt.candidate_set_digest = changed_prepared.candidate_set_digest;
    changed_receipt.prepared_digest = changed_prepared.prepared_digest;
    changed_receipt.receipt_digest = digest_plan_receipt(&changed_receipt);
    let expected = must(original::request_execution_grants(
        &snapshot,
        &changed_prepared,
        &changed_receipt,
        1_200,
    ));
    let actual = must(super::request(
        &snapshot,
        &changed_prepared,
        &changed_receipt,
        1_200,
    ));
    assert_eq!(actual, expected);
}
