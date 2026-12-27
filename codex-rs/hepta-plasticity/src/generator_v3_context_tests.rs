use super::*;
use crate::ParameterMutationRuleV1;
use crate::ParameterMutationSurfaceV1;
use crate::build_parameter_mutation_policy_v1;

fn profile(signals: Vec<ParameterPlasticitySignalV3>) -> ParameterGeneratorProfileV3 {
    let artifact = Digest32::of_bytes(b"context-test-artifact");
    let window = ProposalWindowV2 {
        window_id: StableId::new("window:context").expect("id"),
        window_digest: Digest32::of_bytes(b"context-test-window"),
    };
    let layer_id = StableId::new("layer:1").expect("id");
    let mutation_policy = build_parameter_mutation_policy_v1(
        StableId::new("policy:context").expect("id"),
        Digest32::of_bytes(b"context-test-grammar"),
        artifact,
        window.clone(),
        vec![ParameterMutationRuleV1 {
            parameter_id: StableId::new("parameter:1").expect("id"),
            layer_id: layer_id.clone(),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: FixedQ32::from_raw(/*raw*/ -1),
            maximum_delta: FixedQ32::from_raw(/*raw*/ 1),
        }],
    )
    .expect("policy");
    ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window,
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id,
            baseline_squared_l2_raw_q64: 160_000,
        }],
        mutation_policy,
        update_scales: vec![FixedQ32::ONE],
        signals,
    }
}

fn signal(eligibility: FixedQ32) -> ParameterPlasticitySignalV3 {
    ParameterPlasticitySignalV3 {
        layer_id: StableId::new("layer:1").expect("id"),
        parameter_id: StableId::new("parameter:1").expect("id"),
        eligibility,
        modulator: FixedQ32::ONE,
        learning_rate: FixedQ32::ONE,
        lower_bound: FixedQ32::from_raw(/*raw*/ -1),
        upper_bound: FixedQ32::from_raw(/*raw*/ 1),
        evidence_digest: Digest32::of_bytes(b"context-test-evidence"),
    }
}

#[test]
fn empty_signals_reject_another_policy_artifact() {
    let mut input = profile(Vec::new());
    input.selected_artifact_digest = Digest32::of_bytes(b"other-artifact");
    assert_eq!(
        generate_parameter_candidates_v3(input),
        Err(ParameterMutationPolicyErrorV1::ArtifactMismatch.into())
    );
}

#[test]
fn empty_signals_reject_another_policy_window_id() {
    let mut input = profile(Vec::new());
    input.window.window_id = StableId::new("window:other").expect("id");
    assert_eq!(
        generate_parameter_candidates_v3(input),
        Err(ParameterMutationPolicyErrorV1::WindowMismatch.into())
    );
}

#[test]
fn empty_signals_reject_another_policy_window_digest() {
    let mut input = profile(Vec::new());
    input.window.window_digest = Digest32::of_bytes(b"other-window");
    assert_eq!(
        generate_parameter_candidates_v3(input),
        Err(ParameterMutationPolicyErrorV1::WindowMismatch.into())
    );
}

#[test]
fn present_zero_and_nonzero_signals_still_require_the_same_context() {
    for eligibility in [FixedQ32::ZERO, FixedQ32::from_raw(/*raw*/ 1)] {
        let valid = profile(vec![signal(eligibility)]);
        let mut artifact = valid.clone();
        artifact.selected_artifact_digest = Digest32::of_bytes(b"other-artifact");
        assert_eq!(
            generate_parameter_candidates_v3(artifact),
            Err(ParameterMutationPolicyErrorV1::ArtifactMismatch.into())
        );
        let mut window_id = valid.clone();
        window_id.window.window_id = StableId::new("window:other").expect("id");
        assert_eq!(
            generate_parameter_candidates_v3(window_id),
            Err(ParameterMutationPolicyErrorV1::WindowMismatch.into())
        );
        let mut window_digest = valid;
        window_digest.window.window_digest = Digest32::of_bytes(b"other-window");
        assert_eq!(
            generate_parameter_candidates_v3(window_digest),
            Err(ParameterMutationPolicyErrorV1::WindowMismatch.into())
        );
    }
}

#[test]
fn valid_context_preserves_all_four_coverage_terminals() {
    let empty = profile(Vec::new());
    let zero = profile(vec![signal(FixedQ32::ZERO)]);
    let update = profile(vec![signal(FixedQ32::from_raw(/*raw*/ 1))]);
    let mut disabled = update.clone();
    disabled.update_scales.clear();
    for (input, terminal) in [
        (empty, GeneratorCoverageTerminalV1::ZeroEligibleSignals),
        (zero, GeneratorCoverageTerminalV1::NoAdmissibleUpdate),
        (disabled, GeneratorCoverageTerminalV1::PolicyDisabledUpdates),
        (update, GeneratorCoverageTerminalV1::UpdateCandidates),
    ] {
        let generated = generate_parameter_candidates_v3(input.clone()).expect("generate");
        let gaps = if input.signals.is_empty() {
            vec![GeneratorCoverageGapV1 {
                parameter_id: StableId::new("parameter:1").expect("id"),
                reason: GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                evidence_digest: Digest32::of_bytes(b"context-test-gap"),
            }]
        } else {
            Vec::new()
        };
        let receipt = build_generator_coverage_receipt_v1(
            &input,
            &generated,
            vec![StableId::new("parameter:1").expect("id")],
            gaps,
            Digest32::of_bytes(b"context-test-owner-frontier"),
        )
        .expect("coverage");
        assert_eq!(receipt.terminal, terminal);
        assert_eq!(
            verify_generated_parameter_candidates_v3(input.clone(), &generated),
            Ok(())
        );
        assert_eq!(
            verify_generator_coverage_receipt_v1(&input, &generated, &receipt),
            Ok(())
        );
        if terminal != GeneratorCoverageTerminalV1::UpdateCandidates {
            assert_eq!(generated.candidates.len(), 1);
            assert_eq!(
                generated.candidates[0].kind,
                ParameterCandidateKindV2::NoChange
            );
            assert!(generated.candidates[0].parameter_deltas.is_empty());
        }
    }
}

#[test]
fn policy_integrity_is_checked_before_profile_context() {
    let mut input = profile(Vec::new());
    input.selected_artifact_digest = Digest32::of_bytes(b"other-artifact");
    input.mutation_policy.policy_digest = Digest32::ZERO;
    assert_eq!(
        generate_parameter_candidates_v3(input),
        Err(ParameterMutationPolicyErrorV1::DigestMismatch.into())
    );
}
