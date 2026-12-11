use super::*;

use super::coverage_tests::digest;
use super::coverage_tests::gap;
use super::coverage_tests::id;
use super::coverage_tests::profile_with;
use super::coverage_tests::signal;
use crate::ParameterMutationSurfaceV1;
use crate::build_parameter_mutation_policy_v1;

#[test]
fn claimed_expected_set_cannot_omit_a_policy_learnable_parameter() {
    let profile = profile_with(vec![signal("parameter:a")], vec![FixedQ32::ONE]);
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
    assert_eq!(
        build_generator_coverage_receipt_v1(
            &profile,
            &generated,
            vec![id("parameter:a")],
            Vec::new(),
            digest(b"frontier"),
        ),
        Err(ParameterGeneratorErrorV3::MissingCoverageGap(
            "parameter:b".to_string()
        ))
    );
}

#[test]
fn self_consistent_receipt_cannot_hide_a_policy_learnable_parameter() {
    let profile = profile_with(vec![signal("parameter:a")], vec![FixedQ32::ONE]);
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
    let mut receipt = build_generator_coverage_receipt_v1(
        &profile,
        &generated,
        vec![id("parameter:a"), id("parameter:b")],
        vec![gap(
            "parameter:b",
            GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
        )],
        digest(b"frontier"),
    )
    .expect("complete coverage");

    // Keep every public digest self-consistent after removing the missing
    // parameter. Only the owner's complete policy can expose this omission.
    receipt.gaps.clear();
    receipt.expected_parameter_set_digest = digest_parameter_ids(
        b"hepta.plasticity.expected-parameter-set.v1\0",
        &[id("parameter:a")],
    )
    .expect("forged subset digest");
    receipt.coverage_digest =
        digest_generator_coverage_receipt_v1(&receipt).expect("forged receipt digest");

    assert_eq!(
        verify_generator_coverage_receipt_v1(&profile, &generated, &receipt),
        Err(ParameterGeneratorErrorV3::MissingCoverageGap(
            "parameter:b".to_string()
        ))
    );
}

#[test]
fn protected_rules_do_not_become_required_learnable_parameters() {
    let mut profile = profile_with(vec![signal("parameter:a")], vec![FixedQ32::ONE]);
    let mut rules = profile.mutation_policy.rules.clone();
    rules
        .iter_mut()
        .find(|rule| rule.parameter_id == id("parameter:b"))
        .expect("second policy rule")
        .surface = ParameterMutationSurfaceV1::Authority;
    profile.mutation_policy = build_parameter_mutation_policy_v1(
        profile.mutation_policy.policy_id.clone(),
        profile.mutation_policy.mutation_grammar_digest,
        profile.selected_artifact_digest,
        profile.window.clone(),
        rules,
    )
    .expect("policy with a protected rule");
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("generated");
    let receipt = build_generator_coverage_receipt_v1(
        &profile,
        &generated,
        vec![id("parameter:a")],
        Vec::new(),
        digest(b"frontier"),
    )
    .expect("all learnable parameters are covered");
    assert_eq!(
        verify_generator_coverage_receipt_v1(&profile, &generated, &receipt),
        Ok(())
    );
}
