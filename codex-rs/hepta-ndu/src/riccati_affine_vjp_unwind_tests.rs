use super::ContinuousAffineDyadicQ56V1;
use super::ContinuousAffineSeedV1;
use super::ContinuousAffineVjpErrorV1 as Error;
use super::ContinuousAffineVjpProgressV1 as Progress;
use super::RiccatiCotangentQ32V1;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkFailureV1;
use codex_hepta_neuron::ModalityProjectorV1;
use codex_hepta_neuron::canonical_modality_projector_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[path = "riccati_credit_unwind_fixture.rs"]
mod fixture;
const Q24: i64 = 1_i64 << 24;
const Q56: i128 = 1_i128 << 56;
pub(super) fn after_checkpoint() {
    fixture::after_checkpoint();
}

fn projector() -> ModalityProjectorV1 {
    let id = fixture::id("unwind-present-modality");
    let generation = fixture::must(Generation::new(1));
    let weights = vec![Q24, 2 * Q24];
    let biases = vec![0, 0];
    let digest = canonical_modality_projector_digest_v1(&id, generation, 1, 2, &weights, &biases);
    fixture::must(ModalityProjectorV1::new(
        id, generation, digest, 1, 2, weights, biases,
    ))
}
fn seed(projector: &ModalityProjectorV1, input: &[i64]) -> ContinuousAffineSeedV1 {
    ContinuousAffineSeedV1 {
        parameter_digest: projector.projector_digest(),
        input_feature_digest: canonical_shared_encoder_feature_digest_v1(input),
        cotangents: vec![
            RiccatiCotangentQ32V1 {
                lower_raw: fixture::Q,
                upper_raw: fixture::Q
            };
            2
        ],
    }
}

#[test]
fn caught_affine_checkpoint_unwinds_keep_actual_arrays_and_fence_account() {
    let projector = projector();
    let original = projector.clone();
    let input = [Q24 / 4];
    let seed = seed(&projector, &input);
    let (_, mut baseline) = fixture::complete();
    let mut expected = Progress::default();
    fixture::must(baseline.continuous_present_projector_pullback(
        &projector,
        &input,
        &seed,
        &mut expected,
    ));
    assert!(expected.completed());
    assert_eq!(expected.first_error(), None);
    assert_eq!(
        expected
            .rows()
            .iter()
            .map(|row| row.native_q24)
            .collect::<Vec<_>>(),
        [Q24 / 4, Q24 / 2]
    );
    // Checkpoints before each row and the final checkpoint after both rows.
    for (panic_at, rows, input_sum) in [(1, 0, 0), (2, 1, Q56), (3, 2, 3 * Q56)] {
        let (account, mut owner) = fixture::complete();
        let primal = owner.solution().cloned();
        let before = account.snapshot().spent_units;
        let mut output = Progress::default();
        let armed = fixture::arm(panic_at);
        let caught = catch_unwind(AssertUnwindSafe(|| {
            owner.continuous_present_projector_pullback(&projector, &input, &seed, &mut output)
        }));
        let payload = match caught {
            Err(payload) => payload,
            Ok(value) => panic!("checkpoint did not unwind: {value:?}"),
        };
        assert_eq!(
            payload.downcast_ref::<&str>(),
            Some(&fixture::PANIC_MESSAGE)
        );
        assert_eq!(fixture::calls(), panic_at);
        drop(armed);
        assert!(output.started && output.in_flight && !output.completed());
        assert_eq!(output.first_error(), Some(&Error::Unwound));
        assert_eq!(output.charged_work_units(), 1 + 1024 + 64 * (2 + 1 + 2));
        assert_eq!(
            account.snapshot().spent_units - before,
            output.charged_work_units()
        );
        assert_eq!(output.binding(), expected.binding());
        assert_eq!(output.rows(), &expected.rows()[..rows]);
        assert_eq!(
            output.weight_cotangents(),
            &expected.weight_cotangents()[..rows]
        );
        assert_eq!(
            output.bias_cotangents(),
            &expected.bias_cotangents()[..rows]
        );
        assert_eq!(
            output.input_cotangents(),
            &[ContinuousAffineDyadicQ56V1 {
                lower_numerator: input_sum,
                upper_numerator: input_sum,
            }]
        );
        assert_eq!(output.native_abstain(), None);
        assert_eq!(projector, original);
        assert_eq!(owner.solution().cloned(), primal);
        assert_eq!(
            account.snapshot().first_failure,
            Some(EpisodeWorkFailureV1::Consumer("unwound affine VJP"))
        );
        let spent = account.snapshot().spent_units;
        assert_eq!(
            owner.continuous_present_projector_pullback(&projector, &input, &seed, &mut output),
            Err(Error::ReusedAttempt),
        );
        assert_eq!(output.first_error(), Some(&Error::Unwound));
        assert_eq!(account.snapshot().spent_units, spent);
        let mut another = Progress::default();
        assert_eq!(
            owner.continuous_present_projector_pullback(&projector, &input, &seed, &mut another),
            Err(Error::Work(EpisodeWorkFailureV1::Consumer(
                "unwound affine VJP"
            ))),
        );
        assert_eq!(another.charged_work_units(), 0);
        assert!(!another.in_flight && !another.completed());
        assert!(EpisodeRiccatiGraphV1::new(&account).is_err());
        assert_eq!(account.snapshot().spent_units, spent);
    }
}

#[test]
fn affine_normal_error_is_recorded_without_an_unwind_marker() {
    let projector = projector();
    let input = [Q24 / 4];
    let seed = seed(&projector, &input);
    let (account, mut owner) = fixture::fresh();
    let before = account.snapshot().spent_units;
    let mut output = Progress::default();
    assert_eq!(output.first_error(), None);
    assert_eq!(
        owner.continuous_present_projector_pullback(&projector, &input, &seed, &mut output),
        Err(Error::IncompleteGraph),
    );
    assert_eq!(output.first_error(), Some(&Error::IncompleteGraph));
    assert!(output.started && !output.in_flight && !output.completed());
    assert_eq!(output.charged_work_units(), 1);
    assert_eq!(account.snapshot().spent_units - before, 1);
    assert!(output.binding().is_none() && output.rows().is_empty());
    assert!(output.weight_cotangents().is_empty() && output.input_cotangents().is_empty());
    assert_eq!(
        owner.continuous_present_projector_pullback(&projector, &input, &seed, &mut output),
        Err(Error::ReusedAttempt),
    );
    assert_eq!(output.first_error(), Some(&Error::IncompleteGraph));
    assert_eq!(account.snapshot().spent_units - before, 1);
}
