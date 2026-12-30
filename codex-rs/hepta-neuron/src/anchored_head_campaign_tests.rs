use super::*;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

pub(crate) fn fixture(anchor_bias: i64, generation: u64) -> AnchoredCellHeadCampaignV1 {
    let cell = must(StableId::new("cell:anchored-campaign"));
    let generation = must(Generation::new(generation));
    let encoder = Digest32::of_bytes(b"fixture:encoder");
    let weights = vec![Q / 2, Q / 8, -Q / 4];
    let bias = vec![anchor_bias, Q / 4, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 1,
        /*action_width*/ 1,
        &weights,
        &bias,
        Q / 3,
    );
    let anchor = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        /*input_width*/ 1,
        /*action_width*/ 1,
        weights,
        bias,
        Q / 3,
    ));
    let actions = vec![must(StableId::new("action:one"))];
    let prior = must(AnchoredHeadPriorV1::from_cell_head(
        &anchor,
        actions.clone(),
        Q,
    ));
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: Digest32::of_bytes(b"fixture:semantic-owner"),
        source_head_digest: digest,
        contract: HeadLearningContractV1 {
            encoder_digest: encoder,
            feature_schema_digest: Digest32::of_bytes(b"one-feature"),
            normalization_digest: Digest32::of_bytes(b"identity"),
            target_units_digest: Digest32::of_bytes(b"action:q24"),
            objective_digest: anchored_head_ridge_objective_v1(),
            prior_digest: prior.digest(),
            generation,
            feature_width: 1,
            action_ids: actions,
        },
    };
    must(AnchoredCellHeadCampaignV1::new(
        must(StableId::new("campaign:one")),
        anchor,
        declaration,
        Q,
        AnchoredHeadCampaignLimitsV1 {
            maximum_partitions: 2,
            maximum_anchor_delta_l2_q24: 4 * Q as u64,
            maximum_step_delta_l2_q24: 4 * Q as u64,
        },
    ))
}

pub(crate) fn part(
    campaign: &AnchoredCellHeadCampaignV1,
    id: &str,
    sample: u64,
    target: i64,
) -> HeadStatisticsPartitionV1 {
    let row = HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&sample.to_be_bytes()),
        features_q24: vec![0],
        targets_q24: vec![target],
    };
    must(HeadStatisticsPartitionV1::new(
        must(StableId::new(id)),
        Digest32::of_bytes(id.as_bytes()),
        must(HeadStatisticsV1::from_rows(
            campaign.window().contract().clone(),
            &[row],
        )),
    ))
}

pub(crate) fn removal(partition: &HeadStatisticsPartitionV1) -> HeadStatisticsPartitionRemovalV1 {
    HeadStatisticsPartitionRemovalV1 {
        partition_id: partition.partition_id().clone(),
        expected_partition_digest: partition.digest(),
    }
}

#[test]
fn repeated_union_keeps_original_prior_across_successor_generations() {
    let empty = fixture(/*anchor_bias*/ 0, /*generation*/ 7);
    let a = part(&empty, "a", /*sample*/ 1, Q);
    let mut current = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&a)));
    let original_parameters = (
        current.head().weights_q24().to_vec(),
        current.head().bias_q24().to_vec(),
    );
    assert_eq!(
        original_parameters,
        (vec![Q / 2, Q / 8, -Q / 4], vec![Q / 2, Q / 4, Q / 2])
    );
    for generation in 9..=16 {
        let next = must(current.revise(current.digest(), &[removal(&a)], std::slice::from_ref(&a)));
        assert_eq!(
            (
                next.head().weights_q24().to_vec(),
                next.head().bias_q24().to_vec()
            ),
            original_parameters
        );
        assert_eq!(next.head().generation().get(), generation);
        assert_eq!(next.anchor_declaration(), empty.anchor_declaration());
        assert_eq!(next.window().contract().generation.get(), 7);
        assert_eq!(next.parent_digest(), current.digest());
        assert_eq!(next.step_squared_l2_q48(), 0);
        assert_ne!(next.digest(), current.digest());
        current = next;
    }
    assert_eq!(empty.head().bias_q24()[0], 0);
}

#[test]
fn retention_matches_pooled_fit_and_total_withdrawal_restores_anchor() {
    let empty = fixture(Q / 4, /*generation*/ 7);
    let a = part(&empty, "a", /*sample*/ 1, Q);
    let b = part(&empty, "b", /*sample*/ 2, -Q);
    let first = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&a)));
    let both = must(first.revise(first.digest(), &[], std::slice::from_ref(&b)));
    let pooled = must(empty.revise(empty.digest(), &[], &[b.clone(), a.clone()]));
    assert_eq!(both.solution(), pooled.solution());
    // Independent scalar equations: b_A=(1+1/4)/2, b_AB=(1-1+1/4)/3.
    assert_eq!(
        (first.head().bias_q24()[0], both.head().bias_q24()[0]),
        (5 * Q / 8, 1_398_101)
    );
    let retained = must(both.revise(both.digest(), &[removal(&a)], &[]));
    let only_b = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&b)));
    assert_eq!(retained.solution(), only_b.solution());
    assert_eq!(retained.head().bias_q24()[0], -3 * Q / 8);
    let cleared = must(retained.revise(retained.digest(), &[removal(&b)], &[]));
    assert_eq!(
        (cleared.head().weights_q24(), cleared.head().bias_q24()),
        (empty.head().weights_q24(), empty.head().bias_q24())
    );
    assert_eq!(cleared.head().generation().get(), 11);
    assert_eq!(
        (cleared.solution(), cleared.window().statistics()),
        (None, None)
    );
    assert_eq!(
        cleared.head().abstain_threshold_q24(),
        empty.head().abstain_threshold_q24()
    );
    assert_eq!(cleared.authority(), AuthorityPosture::DENY_ALL);
}

#[test]
fn stale_and_overlapping_changes_leave_exact_parent_unchanged() {
    let empty = fixture(/*anchor_bias*/ 0, /*generation*/ 7);
    let a = part(&empty, "a", /*sample*/ 1, Q);
    let full = must(empty.revise(empty.digest(), &[], std::slice::from_ref(&a)));
    let before = full.clone();
    assert_eq!(
        full.revise(empty.digest(), &[removal(&a)], &[]),
        Err(AnchoredHeadCampaignErrorV1::StaleCampaign)
    );
    let duplicate = part(&empty, "renamed", /*sample*/ 1, -Q);
    assert_eq!(
        full.revise(full.digest(), &[], &[duplicate]),
        Err(AnchoredHeadCampaignErrorV1::Window(
            HeadStatisticsWindowErrorV1::Statistics(HeadLearningErrorV1::DuplicateSample)
        ))
    );
    assert_eq!(full, before);
}

#[test]
fn anchor_and_step_budgets_are_distinct_and_apply_to_withdrawal() {
    let template = fixture(/*anchor_bias*/ 0, /*generation*/ 7);
    let construct = |anchor_limit, step_limit| {
        must(AnchoredCellHeadCampaignV1::new(
            must(StableId::new("campaign:bounded")),
            template.head().clone(),
            template.anchor_declaration().clone(),
            Q,
            AnchoredHeadCampaignLimitsV1 {
                maximum_partitions: 2,
                maximum_anchor_delta_l2_q24: anchor_limit,
                maximum_step_delta_l2_q24: step_limit,
            },
        ))
    };
    let a = part(&template, "a", /*sample*/ 1, Q);
    let b = part(&template, "b", /*sample*/ 2, Q);
    let narrow_anchor = construct(Q as u64 / 4, Q as u64);
    assert_eq!(
        narrow_anchor.revise(narrow_anchor.digest(), &[], std::slice::from_ref(&a)),
        Err(AnchoredHeadCampaignErrorV1::Ridge(
            AnchoredHeadRidgeErrorV1::TrustRegion
        ))
    );
    let narrow_step = construct(Q as u64, Q as u64 / 4);
    assert_eq!(
        narrow_step.revise(narrow_step.digest(), &[], std::slice::from_ref(&a)),
        Err(AnchoredHeadCampaignErrorV1::StepBudget)
    );
    let gradual = construct(Q as u64, Q as u64 / 2);
    let first = must(gradual.revise(gradual.digest(), &[], std::slice::from_ref(&a)));
    let second = must(first.revise(first.digest(), &[], std::slice::from_ref(&b)));
    let before = second.clone();
    assert_eq!(
        second.revise(second.digest(), &[removal(&a), removal(&b)], &[]),
        Err(AnchoredHeadCampaignErrorV1::StepBudget)
    );
    assert_eq!(second, before);
}

#[test]
fn anchor_identity_objective_and_generation_are_checked_before_progress() {
    let template = fixture(/*anchor_bias*/ 0, /*generation*/ 7);
    let mut changed = template.anchor_declaration().clone();
    changed.contract.prior_digest = Digest32::of_bytes(b"other-prior");
    assert_eq!(
        AnchoredCellHeadCampaignV1::new(
            must(StableId::new("bad:prior")),
            template.head().clone(),
            changed,
            Q,
            template.limits
        ),
        Err(AnchoredHeadCampaignErrorV1::ContractMismatch)
    );
    let mut changed = template.anchor_declaration().clone();
    changed.semantic_owner_record_digest = Digest32::ZERO;
    assert_eq!(
        AnchoredCellHeadCampaignV1::new(
            must(StableId::new("bad:owner")),
            template.head().clone(),
            changed,
            Q,
            template.limits
        ),
        Err(AnchoredHeadCampaignErrorV1::InvalidDeclaration)
    );
    let terminal = fixture(/*anchor_bias*/ 0, u64::MAX);
    let a = part(&terminal, "a", /*sample*/ 1, Q);
    assert_eq!(
        terminal.revise(terminal.digest(), &[], &[a]),
        Err(AnchoredHeadCampaignErrorV1::GenerationOverflow)
    );
    assert_eq!(terminal.window().revision(), 0);
}

#[path = "anchored_head_campaign_quantization_tests.rs"]
mod quantization;
