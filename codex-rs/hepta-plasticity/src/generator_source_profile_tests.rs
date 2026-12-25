use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate as current;
use crate::generator_source16d_v3 as source;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid fixture id")
}

#[test]
fn source_exact_policy_set_and_current_explained_extension_remain_distinct() {
    let artifact = Digest32::of_bytes(b"generator-profile-boundary-artifact");
    let frontier = Digest32::of_bytes(b"generator-profile-boundary-frontier");
    let window = current::ProposalWindowV2 {
        window_id: id("window:profile-boundary"),
        window_digest: Digest32::of_bytes(b"generator-profile-boundary-window"),
    };
    let policy = current::build_parameter_mutation_policy_v1(
        id("policy:profile-boundary"),
        Digest32::of_bytes(b"generator-profile-boundary-grammar"),
        artifact,
        window.clone(),
        vec![
            current::ParameterMutationRuleV1 {
                parameter_id: id("parameter:learnable"),
                layer_id: id("layer:1"),
                surface: current::ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: FixedQ32::ZERO,
                maximum_delta: FixedQ32::ZERO,
            },
            current::ParameterMutationRuleV1 {
                parameter_id: id("parameter:protected"),
                layer_id: id("layer:1"),
                surface: current::ParameterMutationSurfaceV1::Authority,
                minimum_delta: FixedQ32::ZERO,
                maximum_delta: FixedQ32::ZERO,
            },
        ],
    )
    .expect("shared complete mutation policy");
    let layers = vec![current::LayerNormDenominatorV2 {
        layer_id: id("layer:1"),
        baseline_squared_l2_raw_q64: 1_u128 << 64,
    }];
    let current_profile = current::ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window: window.clone(),
        norm_layers: layers.clone(),
        mutation_policy: policy.clone(),
        update_scales: Vec::new(),
        signals: Vec::new(),
    };
    let source_profile = source::ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window,
        norm_layers: layers,
        mutation_policy: policy,
        update_scales: Vec::new(),
        signals: Vec::new(),
    };
    let current_generated =
        current::generate_parameter_candidates_v3(current_profile.clone()).expect("current set");
    let source_generated =
        source::generate_parameter_candidates_v3(source_profile.clone()).expect("source set");
    let expected = vec![id("parameter:learnable"), id("parameter:protected")];
    let current_receipt = current::build_generator_coverage_receipt_v1(
        &current_profile,
        &current_generated,
        expected.clone(),
        vec![
            current::GeneratorCoverageGapV1 {
                parameter_id: id("parameter:learnable"),
                reason: current::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                evidence_digest: Digest32::of_bytes(b"missing-owner-evidence"),
            },
            current::GeneratorCoverageGapV1 {
                parameter_id: id("parameter:protected"),
                reason: current::GeneratorCoverageGapReasonV1::ProtectedSurface,
                evidence_digest: Digest32::of_bytes(b"protected-policy-evidence"),
            },
        ],
        frontier,
    )
    .expect("current permits an explained extension of the complete learnable set");
    current::verify_generator_coverage_receipt_v1(
        &current_profile,
        &current_generated,
        &current_receipt,
    )
    .expect("current verifies its own extended receipt");
    assert_eq!(
        source::build_generator_coverage_receipt_v1(
            &source_profile,
            &source_generated,
            expected,
            vec![
                source::GeneratorCoverageGapV1 {
                    parameter_id: id("parameter:learnable"),
                    reason: source::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                    evidence_digest: Digest32::of_bytes(b"missing-owner-evidence"),
                },
                source::GeneratorCoverageGapV1 {
                    parameter_id: id("parameter:protected"),
                    reason: source::GeneratorCoverageGapReasonV1::ProtectedSurface,
                    evidence_digest: Digest32::of_bytes(b"protected-policy-evidence"),
                },
            ],
            frontier,
        ),
        Err(source::ParameterGeneratorErrorV3::ExpectedParameterSetMismatch)
    );
    let source_receipt = source::build_generator_coverage_receipt_v1(
        &source_profile,
        &source_generated,
        vec![id("parameter:learnable")],
        vec![source::GeneratorCoverageGapV1 {
            parameter_id: id("parameter:learnable"),
            reason: source::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            evidence_digest: Digest32::of_bytes(b"missing-owner-evidence"),
        }],
        frontier,
    )
    .expect("source accepts exactly the verified policy's learnable set");
    source::verify_generator_coverage_receipt_v1(
        &source_profile,
        &source_generated,
        &source_receipt,
    )
    .expect("source verifies its own exact-policy receipt");
}
