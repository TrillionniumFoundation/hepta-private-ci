//! Numeric fixtures use real heads; this identity encoder is not a production
//! text or multimodal encoder.
use super::*;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::cell_test_support::checked;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn generation(value: u64) -> Generation {
    checked(Generation::new(value))
}

fn head(name: &str, mean: i64, version: u64, abstain: bool) -> CellHeadV1 {
    let cell_id = id(name);
    let generation = generation(version);
    let encoder = digest("numeric-filter-encoder");
    let input_width = 1;
    let action_width = 2;
    let weights = vec![0; 4];
    let bias = vec![mean, mean, 0, if abstain { SCALE } else { 0 }];
    let threshold = 0;
    let hash = canonical_cell_head_digest_v1(
        &cell_id,
        generation,
        encoder,
        input_width,
        action_width,
        &weights,
        &bias,
        threshold,
    );
    checked(CellHeadV1::new(
        cell_id,
        generation,
        encoder,
        hash,
        input_width,
        action_width,
        weights,
        bias,
        threshold,
    ))
}

fn heads() -> [CellHeadV1; 2] {
    [
        head(
            "cell:positive",
            3 * SCALE / 4,
            /*version*/ 1,
            /*abstain*/ false,
        ),
        head(
            "cell:negative",
            -3 * SCALE / 4,
            /*version*/ 1,
            /*abstain*/ false,
        ),
    ]
}

fn profile(q: u32, sigma: i64, maximum: u64) -> TwoCellFilterProfileV1 {
    TwoCellFilterProfileV1 {
        semantics: HeadLearningContractV1 {
            encoder_digest: digest("numeric-filter-encoder"),
            feature_schema_digest: digest("one-numeric-coordinate"),
            normalization_digest: digest("fixed-normalization"),
            target_units_digest: digest("gaussian-emission-means"),
            objective_digest: digest("squared-error"),
            prior_digest: digest("independent-seed"),
            generation: generation(/*value*/ 1),
            feature_width: 1,
            action_ids: vec![id("action:a"), id("action:b")],
        },
        switch_probability_q24: q,
        observation_sigma_q24: sigma,
        maximum_observations: maximum,
    }
}

struct IdentityFixture;
impl SharedEncoderDriver for IdentityFixture {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn batch_for(name: &str, version: u64, cells: &[StableId]) -> SharedFeatureBatchV1 {
    let features = vec![0];
    let encoder = digest("numeric-filter-encoder");
    let generation = generation(version);
    let request = SharedEncoderRequestV1 {
        request_id: id(name),
        generation,
        encoder_digest: encoder,
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    checked(
        checked(SharedEncoderOwnerV1::new(
            encoder,
            generation,
            IdentityFixture,
        ))
        .encode_for_cells(&request, cells),
    )
}

fn batch(name: &str) -> SharedFeatureBatchV1 {
    batch_for(
        name,
        /*version*/ 1,
        &[id("cell:positive"), id("cell:negative")],
    )
}

#[test]
fn prediction_includes_the_unobserved_next_transition() {
    let mut filter = checked(TwoCellContextFilterV1::new(
        heads(),
        profile((SCALE / 4) as u32, SCALE, /*maximum*/ 10),
    ));
    let initial = checked(filter.predict_next(&batch("initial")));
    assert_eq!(initial.mean, vec![0.0, 0.0]);
    checked(filter.observe(/*sequence*/ 1, &batch("observed"), &[3 * SCALE / 4; 2]));
    let posterior = 1.0 / (1.0 + (-2.25_f64).exp());
    let prediction = checked(filter.predict_next(&batch("next")));
    let prior = 0.25 + 0.5 * posterior;
    assert!((prediction.probability_first - prior).abs() < 1e-14);
    assert!((prediction.mean[0] - 0.75 * (2.0 * prior - 1.0)).abs() < 1e-14);
    assert_eq!(prediction.for_sequence, 2);
    assert_eq!(prediction.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(filter.state().observations, 1);
}

#[test]
fn zero_hazard_keeps_log_odds_when_probabilities_saturate() {
    let mut filter = checked(TwoCellContextFilterV1::new(
        heads(),
        profile(/*q*/ 0, SCALE / 4096, /*maximum*/ 2),
    ));
    checked(filter.observe(/*sequence*/ 1, &batch("positive"), &[3 * SCALE / 4; 2]));
    assert_eq!(
        checked(filter.predict_next(&batch("peek"))).probability_first,
        1.0
    );
    checked(filter.observe(
        /*sequence*/ 2,
        &batch("negative"),
        &[-3 * SCALE / 4; 2],
    ));
    assert_eq!(filter.state().posterior_log_odds_first, 0.0);
    assert_eq!(
        checked(filter.predict_next(&batch("peek-again"))).probability_first,
        0.5
    );
}

#[test]
fn retry_order_and_capacity_never_change_the_last_committed_state() {
    let mut filter = checked(TwoCellContextFilterV1::new(
        heads(),
        profile(/*q*/ 0, SCALE, /*maximum*/ 1),
    ));
    let input = batch("event-one");
    let target = [3 * SCALE / 4; 2];
    let state = checked(filter.observe(/*sequence*/ 1, &input, &target));
    assert_eq!(
        checked(filter.observe(/*sequence*/ 1, &input, &target)),
        state
    );
    assert_eq!(
        filter.observe(/*sequence*/ 1, &input, &[0; 2]),
        Err(TwoCellFilterErrorV1::ChangedReplay)
    );
    assert_eq!(
        filter.observe(/*sequence*/ 1, &batch("different-event"), &target),
        Err(TwoCellFilterErrorV1::ChangedReplay)
    );
    assert_eq!(
        filter.observe(/*sequence*/ 3, &input, &target),
        Err(TwoCellFilterErrorV1::Sequence)
    );
    assert_eq!(
        filter.observe(/*sequence*/ 2, &input, &target),
        Err(TwoCellFilterErrorV1::Capacity)
    );
    assert_eq!(filter.state(), state);
}

#[test]
fn invalid_feedback_batch_or_abstention_preserves_state() {
    let mut filter = checked(TwoCellContextFilterV1::new(
        heads(),
        profile(/*q*/ 0, SCALE, /*maximum*/ 3),
    ));
    let before = filter.state();
    assert_eq!(
        filter.observe(/*sequence*/ 1, &batch("input"), &[0]),
        Err(TwoCellFilterErrorV1::InvalidFeedback)
    );
    assert_eq!(
        filter.observe(
            /*sequence*/ 1,
            &batch("input"),
            &[MAX_CELL_HEAD_Q24_V1 + 1; 2]
        ),
        Err(TwoCellFilterErrorV1::InvalidFeedback)
    );
    let cells = [id("cell:positive"), id("cell:negative")];
    let wrong_generation = batch_for("input", /*version*/ 2, &cells);
    assert_eq!(
        filter.observe(/*sequence*/ 1, &wrong_generation, &[0; 2]),
        Err(TwoCellFilterErrorV1::Head(
            CellHeadError::GenerationMismatch
        ))
    );
    let missing_cell = batch_for("input", /*version*/ 1, &cells[..1]);
    assert_eq!(
        filter.observe(/*sequence*/ 1, &missing_cell, &[0; 2]),
        Err(TwoCellFilterErrorV1::Head(CellHeadError::CellNotInBatch))
    );
    assert_eq!(filter.state(), before);
    let mut abstaining = heads();
    abstaining[0] = head(
        "cell:positive",
        3 * SCALE / 4,
        /*version*/ 1,
        /*abstain*/ true,
    );
    let mut filter = checked(TwoCellContextFilterV1::new(
        abstaining,
        profile(/*q*/ 0, SCALE, /*maximum*/ 3),
    ));
    let before = filter.state();
    assert_eq!(
        filter.observe(/*sequence*/ 1, &batch("input"), &[0; 2]),
        Err(TwoCellFilterErrorV1::Abstained)
    );
    assert_eq!(filter.state(), before);
}

#[test]
fn immutable_profile_versions_and_shape_bind_the_state() {
    let baseline = checked(TwoCellContextFilterV1::new(
        heads(),
        profile(/*q*/ 0, SCALE, /*maximum*/ 3),
    ))
    .state();
    for change in 0..5 {
        let mut p = profile(/*q*/ 0, SCALE, /*maximum*/ 3);
        let mut h = heads();
        match change {
            0 => p.switch_probability_q24 = 1,
            1 => p.observation_sigma_q24 += 1,
            2 => p.semantics.normalization_digest = digest("changed-normalization"),
            3 => p.semantics.action_ids.swap(/*a*/ 0, /*b*/ 1),
            _ => {
                h[0] = head(
                    "cell:positive",
                    SCALE / 2,
                    /*version*/ 1,
                    /*abstain*/ false,
                )
            }
        }
        let state = checked(TwoCellContextFilterV1::new(h, p)).state();
        assert_ne!(state.profile_digest, baseline.profile_digest);
        assert_eq!(state.observations, 0);
        assert_eq!(state.posterior_log_odds_first, 0.0);
    }
    for p in [
        profile(SCALE as u32, SCALE, /*maximum*/ 3),
        profile(/*q*/ 0, /*sigma*/ 0, /*maximum*/ 3),
        profile(/*q*/ 0, SCALE, /*maximum*/ 0),
    ] {
        assert!(matches!(
            TwoCellContextFilterV1::new(heads(), p),
            Err(TwoCellFilterErrorV1::InvalidProfile)
        ));
    }
    let mut mismatched = heads();
    mismatched[1] = head(
        "cell:negative",
        -3 * SCALE / 4,
        /*version*/ 2,
        /*abstain*/ false,
    );
    assert!(matches!(
        TwoCellContextFilterV1::new(mismatched, profile(/*q*/ 0, SCALE, /*maximum*/ 3)),
        Err(TwoCellFilterErrorV1::Contract(_))
    ));
}

#[test]
fn streaming_result_matches_independent_enumeration_of_all_context_paths() {
    let targets = [
        3 * SCALE / 4,
        -3 * SCALE / 4,
        SCALE / 4,
        0,
        -SCALE / 2,
        3 * SCALE / 4,
    ];
    for q24 in [0, (SCALE / 8) as u32, (SCALE / 2) as u32] {
        let q = f64::from(q24) / SCALE as f64;
        let mut filter = checked(TwoCellContextFilterV1::new(
            heads(),
            profile(q24, SCALE, /*maximum*/ 6),
        ));
        for length in 1..=targets.len() {
            let sequence = length as u64;
            let input = batch(&format!("observation:{length}"));
            checked(filter.observe(sequence, &input, &[targets[length - 1]; 2]));
            // Independent reference sums every hidden path, without using the
            // filter recurrence, sigmoid helper or transition implementation.
            let mut terminal_mass = [0.0_f64; 2];
            for path in 0..(1_usize << length) {
                let mut mass = 0.5;
                for (i, target) in targets.iter().take(length).enumerate() {
                    let context = (path >> i) & 1;
                    if i > 0 {
                        mass *= if context == ((path >> (i - 1)) & 1) {
                            1.0 - q
                        } else {
                            q
                        };
                    }
                    let mean = if context == 0 { 0.75 } else { -0.75 };
                    let error = *target as f64 / SCALE as f64 - mean;
                    // Two independent coordinates, sigma=1: common density
                    // constants cancel from the normalized path posterior.
                    mass *= (-error * error).exp();
                }
                terminal_mass[(path >> (length - 1)) & 1] += mass;
            }
            let posterior = terminal_mass[0] / (terminal_mass[0] + terminal_mass[1]);
            let expected = q + (1.0 - 2.0 * q) * posterior;
            let prediction = checked(filter.predict_next(&batch("next-target")));
            assert!((prediction.probability_first - expected).abs() < 1e-13);
            assert!((prediction.mean[0] - 0.75 * (2.0 * expected - 1.0)).abs() < 1e-13);
        }
    }
}
