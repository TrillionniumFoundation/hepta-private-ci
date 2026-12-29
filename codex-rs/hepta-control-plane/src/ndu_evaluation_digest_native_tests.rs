use pretty_assertions::assert_eq;

use super::super::PlanningEvaluationDispositionV1;
use super::AdmittedReply;
use super::CANONICAL_PREFIX_BYTES;
use super::ExpectedReply;
use super::NduPlanEvaluationV1;
use super::Operation;
use super::REPLY_BYTES;
use super::Request;
use super::WORKSPACE_BYTES;
use super::admit;
use super::begin_request;
use super::digest_ndu_evaluation;
use super::finish_added_bytes;
use super::finish_request;
use super::identifier_request;
use super::next_request;
use super::word;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

mod original {
    use super::NduPlanEvaluationV1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;

    include!(
        "../../../hia/tests/fixtures/control_ndu_evaluation_digest/digest_ndu_evaluation.rs.txt"
    );
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_digest.rs.txt");
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_u64.rs.txt");
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_id.rs.txt");
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_ids.rs.txt");
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_len.rs.txt");
    include!("../../../hia/tests/fixtures/control_ndu_evaluation_digest/push_optional_id.rs.txt");

    pub(super) fn digest(evaluation: &NduPlanEvaluationV1) -> Digest32 {
        digest_ndu_evaluation(evaluation)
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
        Err(error) => panic!("invalid NDU fixture ID: {error:?}"),
    }
}

fn generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid NDU fixture generation: {error:?}"),
    }
}

fn evaluation(
    index: u8,
    vectors: [Vec<StableId>; 3],
    advisory: Option<StableId>,
    disposition: PlanningEvaluationDispositionV1,
) -> NduPlanEvaluationV1 {
    let [
        evaluated_candidate_ids,
        rejected_candidate_ids,
        pareto_candidate_ids,
    ] = vectors;
    NduPlanEvaluationV1 {
        objective_digest: Digest32::from_array([index; 32]),
        body_generation: generation(u64::from(index) + 1),
        evaluation_policy_digest: Digest32::from_array([index.wrapping_add(1); 32]),
        evaluation_digest: Digest32::from_array([index.wrapping_add(2); 32]),
        evaluated_candidate_ids,
        rejected_candidate_ids,
        pareto_candidate_ids,
        advisory_candidate_id: advisory,
        uncertainty_digest: Digest32::from_array([index.wrapping_add(3); 32]),
        disposition,
        binding_digest: Digest32::from_array([index.wrapping_add(4); 32]),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn sample() -> NduPlanEvaluationV1 {
    evaluation(
        11,
        [
            vec![id("A"), id("B"), id("A")],
            vec![id("C")],
            vec![id("B"), id("A")],
        ],
        Some(id("B")),
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
    )
}

fn actual(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> Stage {
    let mut reply = [0; REPLY_BYTES];
    let before = input.bytes;
    let written = match codex_utils_hia_native::control_ndu_evaluation_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("native NDU digest fixture failed: {error:?}"),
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

fn stages(evaluation: &NduPlanEvaluationV1) -> Vec<Stage> {
    let vectors = [
        &evaluation.evaluated_candidate_ids,
        &evaluation.rejected_candidate_ids,
        &evaluation.pareto_candidate_ids,
    ];
    let mut total = vectors[0].len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0;
    let mut canonical_bytes = CANONICAL_PREFIX_BYTES;
    let mut rows = vec![actual(
        &begin_request(total, evaluation),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
            vector_index: 0,
        },
    )];
    for (index, identifiers) in vectors.into_iter().enumerate() {
        let vector_index = index as u64;
        if index != 0 {
            total = identifiers.len() as u64;
            processed = 0;
            canonical_bytes += 4;
            rows.push(actual(
                &next_request(total, vector_index),
                &mut workspace,
                ExpectedReply {
                    operation: Operation::NextVector,
                    total,
                    processed,
                    canonical_bytes,
                    vector_index,
                },
            ));
        }
        for identifier in identifiers {
            let frame = identifier_request(processed, identifier);
            processed += 1;
            canonical_bytes += 4 + identifier.as_str().len() as u64;
            rows.push(actual(
                &frame,
                &mut workspace,
                ExpectedReply {
                    operation: Operation::Identifier,
                    total,
                    processed,
                    canonical_bytes,
                    vector_index,
                },
            ));
        }
    }
    canonical_bytes += finish_added_bytes(evaluation);
    rows.push(actual(
        &finish_request(processed, evaluation),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
            vector_index: 2,
        },
    ));
    rows
}

fn rejected(row: &Stage) {
    assert!(admit(&row.reply, &row.workspace, row.written, row.expected).is_err());
}

#[test]
fn native_evaluations_match_frozen_original_and_preserve_complete_input() {
    let dispositions = [
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath,
        PlanningEvaluationDispositionV1::ScalarizedRecommendation,
        PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath,
    ];
    let mut values = Vec::new();
    for (index, disposition) in dispositions.into_iter().enumerate() {
        for advisory in [None, Some(id("._-:"))] {
            values.push(evaluation(
                index as u8,
                [Vec::new(), Vec::new(), Vec::new()],
                advisory,
                disposition,
            ));
            values.push(evaluation(
                index as u8,
                [
                    vec![id("B"), id("A"), id("B")],
                    vec![id("C"), id("C")],
                    vec![id("B"), id("A")],
                ],
                Some(id("B")),
                disposition,
            ));
        }
    }
    for target in 0..3 {
        let mut vectors = [Vec::new(), Vec::new(), Vec::new()];
        vectors[target] = vec![id(&"A".repeat(128)); 8192];
        let mut wide = evaluation(
            255,
            vectors,
            Some(id(&"B".repeat(128))),
            PlanningEvaluationDispositionV1::ScalarizedRecommendation,
        );
        wide.body_generation = generation(u64::MAX);
        values.push(wide);
    }
    let mut reversed = sample();
    reversed.evaluated_candidate_ids.rotate_left(1);
    reversed.pareto_candidate_ids.reverse();
    values.push(reversed);
    let mut zero = sample();
    zero.objective_digest = Digest32::from_array([0; 32]);
    zero.evaluation_policy_digest = Digest32::from_array([0; 32]);
    zero.evaluation_digest = Digest32::from_array([0; 32]);
    zero.uncertainty_digest = Digest32::from_array([0; 32]);
    values.push(zero);
    values.push(sample());
    for input in values {
        let before = input.clone();
        assert_eq!(digest_ndu_evaluation(&input), original::digest(&input));
        assert_eq!(input, before);
    }
}

#[test]
fn binding_digest_remains_outside_the_original_binding_preimage() {
    let input = sample();
    let mut changed = input.clone();
    changed.binding_digest = Digest32::from_array([255; 32]);
    assert_eq!(original::digest(&input), original::digest(&changed));
    assert_eq!(digest_ndu_evaluation(&changed), original::digest(&changed));
    assert_eq!(
        digest_ndu_evaluation(&input),
        digest_ndu_evaluation(&changed)
    );
}

#[test]
fn actual_progress_and_finish_admit_complete_expected_replies() {
    let input = sample();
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
    for row in stages(&sample()) {
        for offset in (0..48).chain(80..88) {
            let mut changed = row.clone();
            changed.reply[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn coordinated_reply_and_workspace_progress_changes_are_rejected() {
    for row in stages(&sample()) {
        for (reply_offset, workspace_offset) in [(16, 608), (24, 616), (32, 16), (40, 8), (80, 632)]
        {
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
    for row in stages(&sample()) {
        for offset in (0..64).chain(128..320).chain(608..640) {
            let mut changed = row.clone();
            changed.workspace[offset] ^= 1;
            rejected(&changed);
        }
    }
}

#[test]
fn open_digest_is_zero_and_finish_digest_matches_same_native_workspace() {
    for row in stages(&sample()) {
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
    for row in stages(&evaluation(
        11,
        [Vec::new(), Vec::new(), Vec::new()],
        None,
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain,
    )) {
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
