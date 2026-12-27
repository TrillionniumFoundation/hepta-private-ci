use super::*;
use codex_hepta_plasticity::LayerNormDenominatorV2;
use codex_hepta_plasticity::ParameterMutationRuleV1;
use codex_hepta_plasticity::ParameterMutationSurfaceV1;
use codex_hepta_plasticity::ParameterPlasticitySignalV3;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::build_parameter_mutation_policy_v1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(super) fn profile() -> ParameterGeneratorProfileV3 {
    let id = |s| StableId::new(s).expect("test identity");
    let artifact = Digest32::of_bytes(b"native-plan-test-artifact");
    let window = ProposalWindowV2 {
        window_id: id("window:native-test"),
        window_digest: Digest32::of_bytes(b"window"),
    };
    let rules = ["parameter:b", "parameter:a"]
        .into_iter()
        .map(|name| ParameterMutationRuleV1 {
            parameter_id: id(name),
            layer_id: id("layer:1"),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: FixedQ32::from_raw(-(1 << 24)),
            maximum_delta: FixedQ32::from_raw(1 << 24),
        })
        .collect();
    let policy = build_parameter_mutation_policy_v1(
        id("policy:native-test"),
        Digest32::of_bytes(b"grammar"),
        artifact,
        window.clone(),
        rules,
    )
    .expect("policy");
    ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window,
        mutation_policy: policy,
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: id("layer:1"),
            baseline_squared_l2_raw_q64: 1_u128 << 64,
        }],
        update_scales: vec![FixedQ32::ONE, FixedQ32::from_raw(1 << 31)],
        signals: ["parameter:b", "parameter:a"]
            .into_iter()
            .map(|name| ParameterPlasticitySignalV3 {
                layer_id: id("layer:1"),
                parameter_id: id(name),
                eligibility: FixedQ32::ONE,
                modulator: FixedQ32::ONE,
                learning_rate: FixedQ32::from_raw(1 << 20),
                lower_bound: FixedQ32::from_raw(-(1 << 24)),
                upper_bound: FixedQ32::from_raw(1 << 24),
                evidence_digest: Digest32::of_bytes(name.as_bytes()),
            })
            .collect(),
    }
}

#[test]
fn native_plan_uses_production_validation_and_canonical_order() {
    let a = profile();
    let mut b = a.clone();
    b.signals.reverse();
    b.update_scales.reverse();
    let binding = Digest32::of_bytes(b"plan");
    let first = NativeGeneratorPlanV1::from_profile(&a, binding).expect("plan");
    let second = NativeGeneratorPlanV1::from_profile(&b, binding).expect("permuted plan");
    assert_eq!(
        (first.calls, first.expected),
        (second.calls, second.expected)
    );
}

#[test]
fn native_plan_rejects_empty_signal_context_substitution_before_execution() {
    let mut value = profile();
    value.signals.clear();
    let binding = Digest32::of_bytes(b"plan");
    assert!(
        NativeGeneratorPlanV1::from_profile(&value, binding)
            .expect("valid empty signals")
            .calls
            .is_empty()
    );
    value.selected_artifact_digest = Digest32::of_bytes(b"other artifact");
    assert!(matches!(
        NativeGeneratorPlanV1::from_profile(&value, binding),
        Err(NativeGeneratorErrorV1::Generator(
            ParameterGeneratorErrorV3::MutationPolicy(_)
        ))
    ));
}

#[test]
fn native_plan_preserves_stepwise_rounding_and_policy_disabled_no_call() {
    let mut value = profile();
    value.signals[0].eligibility = FixedQ32::from_raw(-1);
    value.signals[0].modulator = FixedQ32::from_raw(1);
    let plan =
        NativeGeneratorPlanV1::from_profile(&value, Digest32::of_bytes(b"rounding")).expect("plan");
    assert_eq!(plan.expected, vec![1 << 19, 0, 1 << 20, 0]);
    value.update_scales.clear();
    let plan = NativeGeneratorPlanV1::from_profile(&value, Digest32::of_bytes(b"disabled"))
        .expect("disabled plan");
    assert_eq!((plan.calls, plan.expected), (Vec::new(), Vec::new()));
}
