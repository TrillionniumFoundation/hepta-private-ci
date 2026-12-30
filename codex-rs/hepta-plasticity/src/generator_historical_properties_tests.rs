// Historical Lane-F properties on the current explicit generator_v3 product API.
// Numeric signal facts are authenticated through generator_digest; inventory,
// omissions, grammar and frontier remain bound by the separate coverage receipt.

use crate::GeneratorCoverageGapReasonV1;
use crate::GeneratorCoverageGapV1;
use crate::GeneratorCoverageTerminalV1;
use crate::LayerNormDenominatorV2;
use crate::ParameterCandidateRequestV2;
use crate::ParameterGeneratorProfileV3;
use crate::ParameterMutationPolicyV1;
use crate::ParameterMutationRuleV1;
use crate::ParameterMutationSurfaceV1;
use crate::ParameterPlasticitySignalV3;
use crate::ParameterProposalRequestV2;
use crate::ProposalWindowV2;
use crate::build_parameter_mutation_policy_v1;
use crate::generate_parameter_candidates_v3;
use crate::propose_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

fn window() -> ProposalWindowV2 {
    ProposalWindowV2 {
        window_id: id("window:property"),
        window_digest: digest(b"window:property"),
    }
}

fn rules() -> Vec<ParameterMutationRuleV1> {
    vec![
        ParameterMutationRuleV1 {
            parameter_id: id("parameter:a"),
            layer_id: id("layer:a"),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: FixedQ32::from_raw(/*raw*/ -1_000),
            maximum_delta: FixedQ32::from_raw(/*raw*/ 1_000),
        },
        ParameterMutationRuleV1 {
            parameter_id: id("parameter:b"),
            layer_id: id("layer:b"),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: FixedQ32::from_raw(/*raw*/ -1_000),
            maximum_delta: FixedQ32::from_raw(/*raw*/ 1_000),
        },
    ]
}

fn policy(grammar: &[u8], reverse: bool) -> ParameterMutationPolicyV1 {
    let mut rules = rules();
    if reverse {
        rules.reverse();
    }
    build_parameter_mutation_policy_v1(
        id("policy:property"),
        digest(grammar),
        digest(b"artifact:property"),
        window(),
        rules,
    )
    .expect("policy")
}

fn signals() -> Vec<ParameterPlasticitySignalV3> {
    vec![
        ParameterPlasticitySignalV3 {
            layer_id: id("layer:a"),
            parameter_id: id("parameter:a"),
            eligibility: FixedQ32::from_raw(/*raw*/ 10),
            modulator: FixedQ32::ONE,
            learning_rate: FixedQ32::ONE,
            lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
            upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
            evidence_digest: digest(b"signal:a"),
        },
        ParameterPlasticitySignalV3 {
            layer_id: id("layer:b"),
            parameter_id: id("parameter:b"),
            eligibility: FixedQ32::from_raw(/*raw*/ -8),
            modulator: FixedQ32::ONE,
            learning_rate: FixedQ32::ONE,
            lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
            upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
            evidence_digest: digest(b"signal:b"),
        },
    ]
}

fn profile(reverse: bool) -> ParameterGeneratorProfileV3 {
    let mut norm_layers = vec![
        LayerNormDenominatorV2 {
            layer_id: id("layer:a"),
            baseline_squared_l2_raw_q64: 10_000_000_000,
        },
        LayerNormDenominatorV2 {
            layer_id: id("layer:b"),
            baseline_squared_l2_raw_q64: 20_000_000_000,
        },
    ];
    let mut update_scales = vec![FixedQ32::ONE, FixedQ32::from_raw(FixedQ32::ONE.raw() / 2)];
    let mut signals = signals();
    if reverse {
        norm_layers.reverse();
        update_scales.reverse();
        signals.reverse();
    }
    ParameterGeneratorProfileV3 {
        selected_artifact_digest: digest(b"artifact:property"),
        window: window(),
        norm_layers,
        mutation_policy: policy(b"grammar:property", reverse),
        update_scales,
        signals,
    }
}

fn proposal_request(
    mut norm_layers: Vec<LayerNormDenominatorV2>,
    mut candidates: Vec<ParameterCandidateRequestV2>,
    reverse: bool,
) -> ParameterProposalRequestV2 {
    if reverse {
        norm_layers.reverse();
        candidates.reverse();
        for candidate in &mut candidates {
            candidate.parameter_deltas.reverse();
        }
    }
    ParameterProposalRequestV2 {
        proposal_id: id("proposal:property"),
        proposer_id: id("generator:property"),
        evaluator_id: id("evaluator:property"),
        selected_artifact_digest: digest(b"artifact:property"),
        window: window(),
        baseline_generation: generation(/*value*/ 1),
        candidate_generation: generation(/*value*/ 2),
        dataset_digest: digest(b"dataset:property"),
        update_rule_digest: digest(b"update-rule:property"),
        modulator_digest: digest(b"modulator:property"),
        modulator_broadcast_digest: digest(b"broadcast:property"),
        eligibility_digest: digest(b"eligibility:property"),
        evaluation_digest: digest(b"evaluation:property"),
        rollback_predecessor_digest: digest(b"artifact:property"),
        norm_layers,
        candidates,
    }
}

// The current product API requires the fixture's explicit two-parameter inventory
// and owner evidence for missing signals. It does not infer omissions as success.
fn build_generator_coverage_receipt_v1(
    profile: &ParameterGeneratorProfileV3,
    owner_frontier_digest: Digest32,
) -> Result<crate::GeneratorCoverageReceiptV1, crate::ParameterGeneratorErrorV3> {
    let expected = vec![id("parameter:a"), id("parameter:b")];
    let gaps = expected
        .iter()
        .filter(|parameter| {
            !profile
                .signals
                .iter()
                .any(|signal| &signal.parameter_id == *parameter)
        })
        .map(|parameter| GeneratorCoverageGapV1 {
            parameter_id: parameter.clone(),
            reason: GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            evidence_digest: digest(parameter.as_str().as_bytes()),
        })
        .collect();
    let generated = generate_parameter_candidates_v3(profile.clone())?;
    crate::build_generator_coverage_receipt_v1(
        profile,
        &generated,
        expected,
        gaps,
        owner_frontier_digest,
    )
}

#[test]
fn generator_coverage_and_proposal_are_canonical_under_input_permutations() {
    let forward_profile = profile(/*reverse*/ false);
    let reverse_profile = profile(/*reverse*/ true);
    let forward = generate_parameter_candidates_v3(forward_profile.clone()).expect("forward");
    let reverse = generate_parameter_candidates_v3(reverse_profile.clone()).expect("reverse");
    assert_eq!(forward, reverse);

    let forward_coverage =
        build_generator_coverage_receipt_v1(&forward_profile, digest(b"owner-frontier"))
            .expect("coverage");
    let reverse_coverage =
        build_generator_coverage_receipt_v1(&reverse_profile, digest(b"owner-frontier"))
            .expect("coverage reverse");
    assert_eq!(forward_coverage, reverse_coverage);
    assert_eq!(
        forward_coverage.terminal,
        GeneratorCoverageTerminalV1::UpdateCandidates
    );
    assert!(forward_coverage.gaps.is_empty());

    let canonical = propose_v2(proposal_request(
        forward.norm_layers.clone(),
        forward.candidates.clone(),
        /*reverse*/ false,
    ))
    .expect("canonical proposal");
    let permuted = propose_v2(proposal_request(
        forward.norm_layers,
        forward.candidates,
        /*reverse*/ true,
    ))
    .expect("permuted proposal");
    assert_eq!(canonical, permuted);
}

#[test]
fn every_coverage_fact_changes_the_bound_digest() {
    let base_profile = profile(/*reverse*/ false);
    let base_generated =
        generate_parameter_candidates_v3(base_profile.clone()).expect("base generator");
    let base = build_generator_coverage_receipt_v1(&base_profile, digest(b"owner-frontier"))
        .expect("base");

    let changed_frontier =
        build_generator_coverage_receipt_v1(&base_profile, digest(b"owner-frontier:new"))
            .expect("frontier");
    assert_ne!(base.coverage_digest, changed_frontier.coverage_digest);

    let mut changed_scale = base_profile.clone();
    changed_scale.update_scales[0] = FixedQ32::from_raw(FixedQ32::ONE.raw() / 4);
    let changed_scale =
        build_generator_coverage_receipt_v1(&changed_scale, digest(b"owner-frontier"))
            .expect("scale");
    assert_ne!(base.coverage_digest, changed_scale.coverage_digest);

    let mut changed_signal = base_profile.clone();
    changed_signal.signals[0].evidence_digest = digest(b"signal:a:new");
    // Full signal facts bind through the generated set in the current product;
    // the coverage receipt independently binds the inventory and owner frontier.
    let changed_signal_generated =
        generate_parameter_candidates_v3(changed_signal.clone()).expect("signal generator");
    assert!(
        crate::verify_generated_parameter_candidates_v3(changed_signal.clone(), &base_generated,)
            .is_err()
    );
    let changed_signal_coverage =
        build_generator_coverage_receipt_v1(&changed_signal, digest(b"owner-frontier"))
            .expect("signal");
    assert_ne!(
        base_generated.generator_digest,
        changed_signal_generated.generator_digest
    );
    crate::verify_generator_coverage_receipt_v1(
        &changed_signal,
        &changed_signal_generated,
        &changed_signal_coverage,
    )
    .expect("signal coverage");

    let mut changed_eligibility = base_profile.clone();
    changed_eligibility.signals[0].eligibility = FixedQ32::from_raw(/*raw*/ 11);
    let changed_eligibility_generated =
        generate_parameter_candidates_v3(changed_eligibility.clone())
            .expect("eligibility generator");
    assert!(
        crate::verify_generated_parameter_candidates_v3(
            changed_eligibility.clone(),
            &base_generated,
        )
        .is_err()
    );
    let changed_eligibility_coverage =
        build_generator_coverage_receipt_v1(&changed_eligibility, digest(b"owner-frontier"))
            .expect("eligibility");
    assert_ne!(
        base_generated.generator_digest,
        changed_eligibility_generated.generator_digest
    );
    crate::verify_generator_coverage_receipt_v1(
        &changed_eligibility,
        &changed_eligibility_generated,
        &changed_eligibility_coverage,
    )
    .expect("eligibility coverage");

    let mut changed_bounds = base_profile.clone();
    changed_bounds.signals[0].lower_bound = FixedQ32::from_raw(/*raw*/ -999);
    let changed_bounds_generated =
        generate_parameter_candidates_v3(changed_bounds.clone()).expect("bounds generator");
    assert!(
        crate::verify_generated_parameter_candidates_v3(changed_bounds.clone(), &base_generated,)
            .is_err()
    );
    let changed_bounds_coverage =
        build_generator_coverage_receipt_v1(&changed_bounds, digest(b"owner-frontier"))
            .expect("bounds");
    assert_ne!(
        base_generated.generator_digest,
        changed_bounds_generated.generator_digest
    );
    crate::verify_generator_coverage_receipt_v1(
        &changed_bounds,
        &changed_bounds_generated,
        &changed_bounds_coverage,
    )
    .expect("bounds coverage");

    let mut changed_grammar = base_profile;
    changed_grammar.mutation_policy = policy(b"grammar:property:new", /*reverse*/ false);
    let changed_grammar =
        build_generator_coverage_receipt_v1(&changed_grammar, digest(b"owner-frontier"))
            .expect("grammar");
    assert_ne!(base.coverage_digest, changed_grammar.coverage_digest);
}

#[test]
fn zero_signal_and_disabled_scale_are_distinct_from_no_admissible_update() {
    let mut zero_signal = profile(/*reverse*/ false);
    zero_signal.signals.clear();
    let zero = build_generator_coverage_receipt_v1(&zero_signal, digest(b"owner-frontier"))
        .expect("zero signals");
    assert_eq!(
        zero.terminal,
        GeneratorCoverageTerminalV1::ZeroEligibleSignals
    );

    let mut disabled = profile(/*reverse*/ false);
    disabled.update_scales.clear();
    let disabled = build_generator_coverage_receipt_v1(&disabled, digest(b"owner-frontier"))
        .expect("disabled");
    assert_eq!(
        disabled.terminal,
        GeneratorCoverageTerminalV1::PolicyDisabledUpdates
    );
    assert_ne!(zero.coverage_digest, disabled.coverage_digest);
}

#[test]
fn partial_signal_set_records_exact_missing_parameter() {
    let mut profile = profile(/*reverse*/ false);
    profile.signals.pop();
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("partial generator");
    let receipt = build_generator_coverage_receipt_v1(&profile, digest(b"owner-frontier"))
        .expect("explicit partial coverage");
    // The current API represents an explained gap separately from the terminal;
    // it never silently invents missing owner evidence from a shorter signal set.
    assert_eq!(
        receipt.terminal,
        GeneratorCoverageTerminalV1::UpdateCandidates
    );
    assert_eq!(receipt.gaps.len(), 1);
    assert_eq!(receipt.gaps[0].parameter_id, id("parameter:b"));
    assert_eq!(
        receipt.gaps[0].reason,
        GeneratorCoverageGapReasonV1::MissingOwnerEvidence
    );
    crate::verify_generator_coverage_receipt_v1(&profile, &generated, &receipt)
        .expect("verify explicit gap");
}
