use pretty_assertions::assert_eq;

use super::super::PlanningEvaluationDispositionV1;
use super::super::SearchDisclosureV1;
use super::AdmittedReply;
use super::CANONICAL_PREFIX_WITHOUT_ID_BYTES;
use super::ExpectedReply;
use super::FeasiblePlanReceiptV1;
use super::Operation;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::begin_request;
use super::digest_plan_receipt;
use super::finish_added_bytes;
use super::finish_request;
use super::identifier_request;
use super::word;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

mod original {
    use super::FeasiblePlanReceiptV1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/digest_plan_receipt.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_digest.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_u64.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_ids.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_len.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_optional_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_plan_receipt_digest/push_optional_digest.rs.txt");

    pub(super) fn digest(receipt: &FeasiblePlanReceiptV1) -> Digest32 {
        digest_plan_receipt(receipt)
    }
}

#[derive(Clone)]
struct Stage {
    reply: [u8; REPLY_BYTES],
    workspace: [u8; WORKSPACE_BYTES],
    written: u32,
    expected: ExpectedReply,
}

fn id(text: &str) -> StableId {
    match StableId::new(text) {
        Ok(value) => value,
        Err(error) => panic!("invalid plan-receipt fixture ID: {error:?}"),
    }
}

fn generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid plan-receipt fixture generation: {error:?}"),
    }
}

fn receipt(index: u8, ids: Vec<StableId>) -> FeasiblePlanReceiptV1 {
    FeasiblePlanReceiptV1 {
        plan_id: id(&format!("plan:{index}")),
        objective_digest: Digest32::from_array([index; 32]),
        body_generation: generation(u64::from(index) + 1),
        configuration_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        revocation_frontier_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        snapshot_digest: Digest32::from_array([index.wrapping_add(3); 32]),
        source_candidate_set_digest: Digest32::from_array([index.wrapping_add(4); 32]),
        candidate_set_digest: Digest32::from_array([index.wrapping_add(5); 32]),
        prepared_digest: Digest32::from_array([index.wrapping_add(6); 32]),
        resource_profile_digest: Digest32::from_array([index.wrapping_add(7); 32]),
        resource_rejected_candidate_ids: ids,
        evaluation_policy_digest: Digest32::from_array([index.wrapping_add(8); 32]),
        ndu_evaluation_digest: Digest32::from_array([index.wrapping_add(9); 32]),
        ndu_binding_digest: Digest32::from_array([index.wrapping_add(10); 32]),
        evaluation_disposition: PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        chosen_candidate_id: Some(id("chosen:A")),
        chosen_plan_digest: Some(Digest32::from_array([index.wrapping_add(11); 32])),
        uncertainty_digest: Digest32::from_array([index.wrapping_add(12); 32]),
        expires_at_micros: u64::from(index) * 0x0101_0101_0101_0101,
        search_disclosure: SearchDisclosureV1::UniqueParetoOnBoundedSet,
        receipt_digest: Digest32::from_array([index.wrapping_add(13); 32]),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let before = input.bytes;
    let written = match codex_utils_hia_native::control_plan_receipt_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native plan-receipt digest fixture failed: {error:?}"),
    };
    assert_eq!(input.bytes, before);
    assert_eq!(written, REPLY_BYTES as u32);
    assert!(admit(&reply, workspace, written, expected).is_ok());
    Stage {
        reply,
        workspace: *workspace,
        written,
        expected,
    }
}

fn stages(receipt: &FeasiblePlanReceiptV1) -> Vec<Stage> {
    let total = receipt.resource_rejected_candidate_ids.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes =
        CANONICAL_PREFIX_WITHOUT_ID_BYTES + receipt.plan_id.as_str().len() as u64;
    let mut rows = vec![actual(
        &begin_request(total, receipt),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
        },
    )];
    for identifier in &receipt.resource_rejected_candidate_ids {
        let frame = identifier_request(processed, identifier);
        processed += 1;
        canonical_bytes += 4 + identifier.as_str().len() as u64;
        rows.push(actual(
            &frame,
            &mut workspace,
            ExpectedReply {
                operation: Operation::RejectedId,
                total,
                processed,
                canonical_bytes,
            },
        ));
    }
    canonical_bytes += finish_added_bytes(receipt);
    rows.push(actual(
        &finish_request(processed, receipt),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
        },
    ));
    rows
}

fn rejected(row: &Stage) {
    assert!(admit(&row.reply, &row.workspace, row.written, row.expected).is_err());
}

#[test]
fn native_receipt_objects_match_frozen_original_and_preserve_input() {
    let mut wide = receipt(255, vec![id(&"A".repeat(128)); 8192]);
    wide.plan_id = id(&"B".repeat(128));
    wide.body_generation = generation(u64::MAX);
    wide.expires_at_micros = u64::MAX;
    wide.chosen_candidate_id = Some(id(&"C".repeat(128)));
    let mut zero = receipt(0, Vec::new());
    zero.objective_digest = Digest32::from_array([0; 32]);
    zero.configuration_digest = Digest32::from_array([0; 32]);
    zero.revocation_frontier_digest = Digest32::from_array([0; 32]);
    zero.snapshot_digest = Digest32::from_array([0; 32]);
    zero.source_candidate_set_digest = Digest32::from_array([0; 32]);
    zero.candidate_set_digest = Digest32::from_array([0; 32]);
    zero.prepared_digest = Digest32::from_array([0; 32]);
    zero.resource_profile_digest = Digest32::from_array([0; 32]);
    zero.evaluation_policy_digest = Digest32::from_array([0; 32]);
    zero.ndu_evaluation_digest = Digest32::from_array([0; 32]);
    zero.ndu_binding_digest = Digest32::from_array([0; 32]);
    zero.uncertainty_digest = Digest32::from_array([0; 32]);
    zero.chosen_candidate_id = None;
    zero.chosen_plan_digest = None;
    let values = [
        zero,
        receipt(1, vec![id("A")]),
        receipt(2, vec![id("B"), id("A"), id("B")]),
        receipt(2, vec![id("A"), id("B"), id("B")]),
        receipt(
            31,
            (0..129).map(|i| id(&format!("candidate:{i}"))).collect(),
        ),
        receipt(7, vec![id("._-:"); 2049]),
        wide,
    ];
    for input in values {
        let before = input.clone();
        assert_eq!(digest_plan_receipt(&input), original::digest(&input));
        assert_eq!(input, before);
    }
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let input = receipt(31, vec![id("A"), id("B"), id("A")]);
    let rows = stages(&input);
    for row in &rows[..rows.len() - 1] {
        assert_eq!(
            admit(&row.reply, &row.workspace, row.written, row.expected),
            Ok(AdmittedReply::Progress)
        );
    }
    let row = &rows[rows.len() - 1];
    assert_eq!(
        admit(&row.reply, &row.workspace, row.written, row.expected),
        Ok(AdmittedReply::Finished(original::digest(&input)))
    );
}

#[test]
fn every_reply_metadata_byte_is_bound_to_local_progress() {
    for row in stages(&receipt(11, vec![id("A")])) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(&receipt(11, vec![id("A"), id("B")])) {
        for (reply_offset, workspace_offset) in [(16, 608), (24, 616), (32, 16), (40, 8)] {
            let mut changed = row.clone();
            let forged = word(&changed.reply, reply_offset) + 1;
            changed.reply[reply_offset..reply_offset + 8].copy_from_slice(&forged.to_le_bytes());
            changed.workspace[workspace_offset..workspace_offset + 8]
                .copy_from_slice(&forged.to_le_bytes());
            rejected(&changed);
        }
    }
}

#[test]
fn private_workspace_header_and_reserved_regions_must_remain_consistent() {
    for row in stages(&receipt(11, vec![id("A")])) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(&receipt(11, vec![id("A")])) {
        for offset in 48..80 {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
        if row.expected.operation == Operation::Finish {
            for offset in 320..352 {
                let mut changed = row.clone();
                changed.workspace[offset] ^= 1;
                rejected(&changed);
            }
        }
    }
}

#[test]
fn malformed_lengths_are_rejected_before_reading_any_fields() {
    for row in stages(&receipt(11, Vec::new())) {
        for written in [0, 87, 89, u32::MAX] {
            assert!(admit(&row.reply, &row.workspace, written, row.expected).is_err());
        }
        for length in 0..REPLY_BYTES {
            assert!(
                admit(
                    &row.reply[..length],
                    &row.workspace,
                    row.written,
                    row.expected
                )
                .is_err()
            );
        }
        let mut extended = row.reply.to_vec();
        extended.push(0);
        assert!(admit(&extended, &row.workspace, row.written, row.expected).is_err());
        for length in [0, 607, 639] {
            assert!(
                admit(
                    &row.reply,
                    &row.workspace[..length],
                    row.written,
                    row.expected
                )
                .is_err()
            );
        }
        let mut extended = row.workspace.to_vec();
        extended.push(0);
        assert!(admit(&row.reply, &extended, row.written, row.expected).is_err());
    }
}

#[test]
fn independent_optional_id_and_digest_and_all_original_enum_tags_match() {
    for disposition in [
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath,
        PlanningEvaluationDispositionV1::ScalarizedRecommendation,
        PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath,
    ] {
        for disclosure in [
            SearchDisclosureV1::BoundedCandidateSetOnly,
            SearchDisclosureV1::UniqueParetoOnBoundedSet,
            SearchDisclosureV1::ScalarizedBoundedSet,
            SearchDisclosureV1::UnresolvedParetoFrontier,
        ] {
            for identifier in [None, Some(id("A")), Some(id(&"B".repeat(128)))] {
                for chosen_digest in [
                    None,
                    Some(Digest32::from_array([0; 32])),
                    Some(Digest32::from_array([255; 32])),
                ] {
                    let mut input = receipt(17, vec![id("B"), id("A"), id("B")]);
                    input.evaluation_disposition = disposition;
                    input.search_disclosure = disclosure;
                    input.chosen_candidate_id = identifier.clone();
                    input.chosen_plan_digest = chosen_digest;
                    let before = input.clone();
                    assert_eq!(digest_plan_receipt(&input), original::digest(&input));
                    assert_eq!(input, before);
                }
            }
        }
    }
    let mut none = receipt(17, Vec::new());
    none.chosen_candidate_id = None;
    none.chosen_plan_digest = None;
    let mut zero = none.clone();
    zero.chosen_plan_digest = Some(Digest32::from_array([0; 32]));
    assert_ne!(original::digest(&none), original::digest(&zero));
    assert_eq!(digest_plan_receipt(&none), original::digest(&none));
    assert_eq!(digest_plan_receipt(&zero), original::digest(&zero));
}

#[test]
fn stored_receipt_digest_remains_outside_its_original_preimage() {
    let input = receipt(11, vec![id("A")]);
    let mut changed = input.clone();
    changed.receipt_digest = Digest32::from_array([255; 32]);
    assert_eq!(original::digest(&input), original::digest(&changed));
    assert_eq!(digest_plan_receipt(&changed), original::digest(&changed));
    assert_eq!(digest_plan_receipt(&input), digest_plan_receipt(&changed));
}
