use super::*;
use crate::HcsnQviAllBoundaryRouteV2;
use crate::HcsnQviBoundaryOutputModelV2;
use crate::HcsnQviRoot15TreeErrorV1;
use crate::HcsnQviRoot15TreeNodeV1::Leaf;
use crate::HcsnQviRoot15TreeNodeV1::Test;
use crate::hcsn_qvi_execution_spy as spy;
use crate::hcsn_qvi_tree400_test_support::*;
use pretty_assertions::assert_eq;

fn predicate_calls() -> usize {
    PREDICATE_CALLS.with(|calls| calls.replace(0))
}

#[test]
fn tree400_all_routes_have_same_full_carry_and_actual_predicate_cost() -> TestResult {
    use HcsnQviAllBoundaryRouteV2::A;
    use HcsnQviAllBoundaryRouteV2::AA;
    use HcsnQviAllBoundaryRouteV2::AB;
    use HcsnQviAllBoundaryRouteV2::B;
    use HcsnQviAllBoundaryRouteV2::BA;
    use HcsnQviAllBoundaryRouteV2::BB;
    use HcsnQviAllBoundaryRouteV2::Emit;
    let model = control(output_model()?)?;
    let unchanged = (model.encode(), model.output_model().encode());
    for (route_index, route) in [Emit, A, B, AA, AB, BA, BB].iter().enumerate() {
        let depth = route_index % 5;
        let tree = HcsnQviRoot15TreeV1::from_parameters(parameters(
            &model,
            chain(depth, route_index as u8),
        ))?;
        let reference = model.infer_static(&observed(), *route, 0.6)?;
        let initial = model.output_model().infer_at_exit(&observed(), 0)?;
        spy::take();
        predicate_calls();
        let owner = model.prepare_tree400(&observed(), &tree)?;
        assert_eq!(spy::take(), [1, 0, 0, 0]);
        assert_eq!(predicate_calls(), 0);
        let actual = owner.finish(0.6)?;
        assert_eq!(spy::take(), [0, reference.output.executed_ticks, 1, 0]);
        assert_eq!(predicate_calls(), depth);
        assert_eq!(actual.path.len(), depth);
        assert_eq!(actual.calls.predicates().attempted, depth);
        assert_eq!(actual.calls.predicates().completed, depth);
        assert_eq!(actual.calls.initialization().completed, 1);
        assert_eq!(
            actual.calls.ticks().completed,
            reference.output.executed_ticks
        );
        assert_eq!(actual.calls.paired_head().completed, 1);
        assert_eq!(
            actual.calls.attempted_units(),
            actual.calls.completed_units()
        );
        assert_eq!(
            (actual.charged_units, actual.remaining_units),
            (
                reference.charged_units + depth,
                39 - reference.charged_units - depth
            )
        );
        assert_eq!(
            flat_words(&actual.initial_state),
            flat_words(&initial.state)
        );
        assert_eq!(
            flat_words(&actual.output.state),
            flat_words(&reference.output.state)
        );
        assert_eq!(
            (
                actual.output.logits,
                actual.output.token_probabilities,
                actual.output.image,
                actual.output.image_u8,
                actual.output.event_count,
                actual.output.maximum_mass_error,
                actual.token,
                actual.route
            ),
            (
                reference.output.logits,
                reference.output.token_probabilities,
                reference.output.image,
                reference.output.image_u8,
                reference.output.event_count,
                reference.output.maximum_mass_error,
                reference.token,
                reference.route
            )
        );
        assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);
    }
    assert_eq!((model.encode(), model.output_model().encode()), unchanged);
    Ok(())
}

#[test]
fn tree400_complete_tree_admission_precedes_all_physics() -> TestResult {
    use HcsnQviRoot15TreeErrorV1 as E;
    let model = control(output_model()?)?;
    let mut cases = vec![
        (parameters(&model, vec![]), E::NodeCount),
        (
            parameters(&model, vec![Leaf { route_index: 0 }; 32]),
            E::NodeCount,
        ),
        (parameters(&model, vec![Leaf { route_index: 7 }]), E::Route),
        (parameters(&model, chain(5, 0)), E::Depth),
        (
            parameters(
                &model,
                vec![Leaf { route_index: 0 }, Leaf { route_index: 1 }],
            ),
            E::Shape,
        ),
    ];
    for (feature, threshold, left, right, error) in [
        (15, 0.0, 1, 2, E::Feature),
        (0, f64::NAN, 1, 2, E::Threshold),
        (0, f64::INFINITY, 1, 2, E::Threshold),
        (0, f64::NEG_INFINITY, 1, 2, E::Threshold),
        (0, 0.0, 1, 3, E::Edge),
        (0, 0.0, 1, 1, E::Edge),
        (0, 0.0, 0, 2, E::Shape),
    ] {
        cases.push((
            parameters(
                &model,
                vec![
                    Test {
                        feature,
                        threshold_bits: threshold.to_bits(),
                        left,
                        right,
                    },
                    Leaf { route_index: 0 },
                    Leaf { route_index: 1 },
                ],
            ),
            error,
        ));
    }
    let mut shared = parameters(
        &model,
        vec![
            Test {
                feature: 0,
                threshold_bits: 0,
                left: 1,
                right: 2,
            },
            Test {
                feature: 0,
                threshold_bits: 0,
                left: 2,
                right: 3,
            },
            Leaf { route_index: 0 },
            Leaf { route_index: 1 },
        ],
    );
    cases.push((shared.clone(), E::Shape));
    shared.nodes = chain(0, 0);
    shared.feature_profile = "wrong-root-profile".to_owned();
    cases.push((shared, E::Profile));
    let mut zero = parameters(&model, chain(0, 0));
    zero.control_digest = Digest32::ZERO;
    cases.push((zero, E::Binding));
    spy::take();
    predicate_calls();
    for (candidate, expected) in cases {
        assert_eq!(
            HcsnQviRoot15TreeV1::from_parameters(candidate).err(),
            Some(expected)
        );
        assert_eq!(spy::take(), [0; 4]);
        assert_eq!(predicate_calls(), 0);
    }
    Ok(())
}

#[test]
fn tree400_binding_and_bad_inputs_reject_before_initialization() -> TestResult {
    let model = control(output_model()?)?;
    let wrong = Digest32::of_bytes(b"wrong-tree-binding");
    for field in 0..5 {
        let mut p = parameters(&model, chain(0, 0));
        match field {
            0 => p.control_digest = wrong,
            1 => p.model_binding.checkpoint_digest = wrong,
            2 => p.model_binding.previous_checkpoint_digest = wrong,
            3 => p.model_binding.run_identity_digest = wrong,
            _ => p.model_binding.output_model_digest = wrong,
        }
        let tree = HcsnQviRoot15TreeV1::from_parameters(p)?;
        spy::take();
        let error = model
            .prepare_tree400(&observed(), &tree)
            .err()
            .ok_or("binding was accepted")?;
        assert_eq!(error.reason, HcsnQviTree400ErrorV1::Binding);
        assert_eq!(error.calls.attempted_units(), 0);
        assert_eq!(spy::take(), [0; 4]);
    }
    let tree = HcsnQviRoot15TreeV1::from_parameters(parameters(&model, chain(1, 1)))?;
    for field in 0..5 {
        let mut input = observed();
        match field {
            0 => input.source_digest = Digest32::ZERO,
            1 => input.pixels[0] = f64::NAN,
            2 => input.pixels[0] = -0.1,
            3 => input.pixels[0] = 1.1,
            _ => input.pixels[1] = 0.5,
        }
        spy::take();
        let error = model
            .prepare_tree400(&input, &tree)
            .err()
            .ok_or("input was accepted")?;
        assert_eq!(
            error.reason,
            HcsnQviTree400ErrorV1::Output(HcsnQviBoundaryOutputErrorV2::Input)
        );
        assert_eq!(error.calls.attempted_units(), 0);
        assert_eq!(spy::take(), [0; 4]);
    }
    Ok(())
}

#[test]
fn tree400_uniform_rejection_preserves_the_paid_initialization_prefix() -> TestResult {
    let model = control(output_model()?)?;
    let tree = HcsnQviRoot15TreeV1::from_parameters(parameters(&model, chain(4, 6)))?;
    for uniform in [-0.1, 1.0, f64::NAN, f64::INFINITY] {
        spy::take();
        predicate_calls();
        let owner = model.prepare_tree400(&observed(), &tree)?;
        let error = owner.finish(uniform).err().ok_or("uniform was accepted")?;
        assert_eq!(error.reason, HcsnQviTree400ErrorV1::RandomVariate);
        assert_eq!(
            (
                error.calls.attempted_units(),
                error.calls.completed_units(),
                error.committed_ticks
            ),
            (1, 1, 0)
        );
        assert!(error.path.is_empty());
        assert_eq!(spy::take(), [1, 0, 0, 0]);
        assert_eq!(predicate_calls(), 0);
    }
    Ok(())
}

#[test]
fn tree400_exact_comparison_words_and_root_only_choice_ignore_output_head() -> TestResult {
    let model = control(output_model()?)?;
    for threshold in [0.0_f64, -0.0, f64::from_bits(1), -f64::from_bits(1)] {
        let nodes = vec![
            Test {
                feature: 13,
                threshold_bits: threshold.to_bits(),
                left: 1,
                right: 2,
            },
            Leaf { route_index: 1 },
            Leaf { route_index: 2 },
        ];
        let tree = HcsnQviRoot15TreeV1::from_parameters(parameters(&model, nodes.clone()))?;
        let mut output_parameters = model.output_model().parameters().clone();
        output_parameters.head_bias[0] += 1.0;
        let other_model = control(HcsnQviBoundaryOutputModelV2::from_parameters(
            output_parameters,
        )?)?;
        let other_tree = HcsnQviRoot15TreeV1::from_parameters(parameters(&other_model, nodes))?;
        let actual = model.prepare_tree400(&observed(), &tree)?.finish(0.6)?;
        let other = other_model
            .prepare_tree400(&observed(), &other_tree)?
            .finish(0.6)?;
        assert_eq!(actual.route_index, if threshold < 0.0 { 2 } else { 1 });
        assert_eq!(actual.path[0].threshold_bits, threshold.to_bits());
        assert_eq!(actual.path[0].observed_bits, 0.0_f64.to_bits());
        assert_eq!(
            (actual.root_features, &actual.path, &actual.route),
            (other.root_features, &other.path, &other.route)
        );
        assert_ne!(actual.output.logits, other.output.logits);
        assert_ne!(actual.binding, other.binding);
    }
    Ok(())
}

#[test]
fn tree400_binary_roundtrip_and_noncanonical_envelopes() -> TestResult {
    let model = control(output_model()?)?;
    let tree = HcsnQviRoot15TreeV1::from_parameters(parameters(&model, chain(4, 6)))?;
    let bytes = tree.encode();
    let decoded = HcsnQviRoot15TreeV1::decode(&bytes)?;
    assert_eq!(decoded.encode(), bytes);
    assert_eq!(decoded.digest(), tree.digest());
    assert_eq!(decoded.parameters(), tree.parameters());
    let mut invalid = vec![bytes[..183].to_vec(), bytes[..bytes.len() - 1].to_vec()];
    let mut extra = bytes.clone();
    extra.push(0);
    invalid.push(extra);
    for offset in [0, 11, 15, 180, 186, 196] {
        let mut broken = bytes.clone();
        broken[offset] ^= 4;
        invalid.push(broken);
    }
    for broken in invalid {
        assert!(HcsnQviRoot15TreeV1::decode(&broken).is_err());
    }
    Ok(())
}
