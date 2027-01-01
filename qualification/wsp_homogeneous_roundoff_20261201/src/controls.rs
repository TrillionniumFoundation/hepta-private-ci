//! Exactly three new public controls, NOT RUN at DRAFT publication.
//! Independent expected words/rational counterexamples, not generated expectations.
use crate::Error;
use crate::Result;
use crate::Work;
use crate::circuit::Encoded;
use crate::circuit::Node;
use crate::circuit::Program;
use crate::circuit::{self};
use crate::dag::Action;
use crate::dag::ActionStatus;
use crate::dag::Binding;
use crate::dag::Dag;
use crate::dag::Edge;
use crate::dag::State;
use crate::dag::{self};
use crate::dyadic::Dyadic;
use crate::lowering;
use crate::machine::Format;
use crate::machine::Op;
use crate::machine::Word;
use crate::machine::{self};
use hepta_homogeneous_belief_circuit_public as original;
use std::cmp::Ordering;
const WORK_LIMIT: u64 = 20_000_000;
fn d(n: i128, den: i128) -> Dyadic {
    Dyadic::from_ratio_i128(n, den).unwrap()
}
fn word(f: Format, b: u64) -> Word {
    Word::new(f, b).unwrap()
}
fn encoded(ideal: Dyadic, f: Format, b: u64) -> Encoded {
    Encoded {
        ideal,
        word: word(f, b),
    }
}
fn one_bits(f: Format) -> u64 {
    match f {
        Format::F32 => 0x3f80_0000,
        Format::F64 => 0x3ff0_0000_0000_0000,
    }
}
fn half_bits(f: Format) -> u64 {
    match f {
        Format::F32 => 0x3f00_0000,
        Format::F64 => 0x3fe0_0000_0000_0000,
    }
}
fn two_bits(f: Format) -> u64 {
    match f {
        Format::F32 => 0x4000_0000,
        Format::F64 => 0x4000_0000_0000_0000,
    }
}
fn observed_op(
    op: Op,
    a: Word,
    b: Option<Word>,
    work: &mut Work,
    rows: &mut Vec<machine::Observation>,
) -> Result<Word> {
    let result = machine::operation(op, a, b, work, rows);
    println!(
        "NATIVE_RETURN result={result:?} last={:?} work={work:?}",
        rows.last()
    );
    result
}
fn evaluated(
    role: &str,
    p: &Program,
    inputs: &[Encoded],
    work: &mut Work,
    prefix: &mut circuit::Prefix,
) -> Result<circuit::CertifiedPoint> {
    let result = circuit::evaluate(p, inputs, work, prefix);
    println!(
        "CIRCUIT_RETURN role={role} error={:?} prefix={prefix:?} work={work:?}",
        result.as_ref().err()
    );
    result
}
fn bound(
    role: &str,
    g: &Dag,
    point: &circuit::CertifiedPoint,
    binding: &[Binding],
    work: &mut Work,
    prefix: &mut dag::Prefix,
) -> Result<dag::Certificate> {
    let result = dag::certify(g, point, binding, work, prefix);
    println!("DAG_RETURN role={role} result={result:?} prefix={prefix:?} work={work:?}");
    result
}
fn two_terminal(r0: Dyadic, r5: Dyadic) -> Dag {
    Dag {
        states: vec![State {
            actions: vec![
                Action {
                    id: 0,
                    reward: r0,
                    edges: vec![],
                },
                Action {
                    id: 5,
                    reward: r5,
                    edges: vec![],
                },
            ],
        }],
    }
}

#[test]
fn literal_ops_encoding_max_and_failure_prefix() {
    println!("CONTROL_START literal_ops_encoding_max_and_failure_prefix");
    let mut work = Work::new(WORK_LIMIT);
    let mut direct = Vec::new();
    for format in [Format::F32, Format::F64] {
        let mxcsr = machine::admitted_mxcsr().unwrap();
        println!("ENV format={format:?} mxcsr={mxcsr}");
        // Non-FMA: (1+2^-p)(1-2^-p)-1 returns +0 in two literal operations.
        // A fused exact expression would be -2^(-2p); no FMA is executed.
        let (a, b, power) = match format {
            Format::F32 => (0x3f80_0400, 0x3f7f_f800, -26),
            Format::F64 => (0x3ff0_0000_0200_0000, 0x3fef_ffff_fc00_0000, -54),
        };
        let product = observed_op(
            Op::Multiply,
            word(format, a),
            Some(word(format, b)),
            &mut work,
            &mut direct,
        )
        .unwrap();
        assert_eq!(product.bits(), one_bits(format));
        assert_eq!(
            direct.last().unwrap().exact_local_error,
            Some(Dyadic::pow2(power).unwrap())
        );
        let cancellation = observed_op(
            Op::Subtract,
            product,
            Some(word(format, one_bits(format))),
            &mut work,
            &mut direct,
        )
        .unwrap();
        assert_eq!(cancellation.bits(), 0);
        // Half the least subnormal: RN-even ties to signed zero.
        let underflow = observed_op(
            Op::Multiply,
            word(format, 1),
            Some(word(format, half_bits(format))),
            &mut work,
            &mut direct,
        )
        .unwrap();
        assert_eq!(underflow.bits(), 0);
        assert_eq!(
            direct.last().unwrap().exact_local_error,
            Some(format.eta().unwrap())
        );
        let sign = match format {
            Format::F32 => 1u64 << 31,
            Format::F64 => 1u64 << 63,
        };
        let negative = observed_op(
            Op::Multiply,
            word(format, sign | 1),
            Some(word(format, half_bits(format))),
            &mut work,
            &mut direct,
        )
        .unwrap();
        assert_eq!(negative.bits(), sign);
        let relu = observed_op(Op::Relu, negative, None, &mut work, &mut direct).unwrap();
        assert_eq!(relu.bits(), 0);

        // Newly constructed tiny exact IR, no prior Compiler/control is run.
        // ideal w=3/8,x=1; actual w=1/2,x=3/2 -> rho=1/8,e=1/2,
        // ideal product=3/8, actual product=3/4.
        let exact = original::Program {
            nodes: vec![
                original::Node::Input(0),
                original::Node::Linear(vec![(0, original::Rat::new(3, 8).unwrap())]),
            ],
            root: Some(original::Outputs {
                q: [Some(1), None, None, None, None, None],
                value: 1,
            }),
            started: true,
            complete: true,
            ..original::Program::default()
        };
        let mut lp = lowering::Prefix::default();
        let lowered = lowering::lower(
            &exact,
            &[vec![], vec![word(format, half_bits(format))]],
            format,
            &mut work,
            &mut lp,
        );
        println!(
            "LOWERING_RETURN error={:?} prefix={lp:?} work={work:?}",
            lowered.as_ref().err()
        );
        let mut p = lowered.unwrap().program;
        assert_eq!(lp.coefficients_admitted[0].3, d(1, 8));
        p.nodes
            .push(Node::Constant(encoded(Dyadic::zero(), format, 0)));
        let maximum = p.append_max(1, 2).unwrap();
        let input_bits = match format {
            Format::F32 => 0x3fc0_0000,
            Format::F64 => 0x3ff8_0000_0000_0000,
        };
        let mut prefix = circuit::Prefix::default();
        let point = evaluated(
            "nonzero_encoding_errors_and_three_op_max",
            &p,
            &[encoded(Dyadic::one(), format, input_bits)],
            &mut work,
            &mut prefix,
        )
        .unwrap();
        assert_eq!(point.value(1).unwrap().ideal(), &d(3, 8));
        assert_eq!(
            point.value(1).unwrap().word().bits(),
            match format {
                Format::F32 => 0x3f40_0000,
                Format::F64 => 0x3fe8_0000_0000_0000,
            }
        );
        assert_eq!(
            point.value(maximum).unwrap().word().bits(),
            point.value(1).unwrap().word().bits()
        );
        assert_eq!(prefix.observations.len(), 5);
        assert_eq!(
            point
                .value(1)
                .unwrap()
                .error()
                .cmp(&d(3, 8), &mut work)
                .unwrap(),
            Ordering::Greater
        );
        assert_eq!(
            point
                .value(1)
                .unwrap()
                .error()
                .cmp(&d(1, 2), &mut work)
                .unwrap(),
            Ordering::Less
        );
        assert!(prefix.complete);

        // Finite ideal max(-MAX,+MAX), but subtraction overflows. Keep raw infinity.
        let max_bits = match format {
            Format::F32 => 0x7f7f_ffff,
            Format::F64 => 0x7fef_ffff_ffff_ffff,
        };
        let positive = word(format, max_bits);
        let negative = word(format, sign | max_bits);
        let mut overflow = Program {
            format,
            nodes: vec![
                Node::Constant(Encoded {
                    ideal: negative.exact().unwrap(),
                    word: negative,
                }),
                Node::Constant(Encoded {
                    ideal: positive.exact().unwrap(),
                    word: positive,
                }),
            ],
        };
        overflow.append_max(0, 1).unwrap();
        let mut failed = circuit::Prefix::default();
        let error = evaluated(
            "finite_max_but_nonfinite_subtraction",
            &overflow,
            &[],
            &mut work,
            &mut failed,
        );
        assert!(matches!(error, Err(Error::NonFinite)));
        assert!(!failed.complete);
        assert_eq!(failed.node_attempts, vec![0, 1, 2]);
        assert_eq!(failed.values.len(), 2);
        assert_eq!(failed.observations.len(), 1);
        assert!(!failed.observations[0].finite);
        assert_eq!(
            failed.observations[0].returned_bits,
            match format {
                Format::F32 => 0x7f80_0000,
                Format::F64 => 0x7ff0_0000_0000_0000,
            }
        );
    }
    assert_eq!(work.counts.get("native_binary_op_started"), Some(&18));
    assert_eq!(work.counts.get("native_relu_word_select"), Some(&4));
    assert_eq!(work.counts.get("circuit_node_attempt"), Some(&18));
    println!("CONTROL_COMPLETE literal_ops_encoding_max_and_failure_prefix work={work:?}");
}

#[test]
fn strict_gap_near_tie_and_positive_scale() {
    println!("CONTROL_START strict_gap_near_tie_and_positive_scale");
    let mut work = Work::new(WORK_LIMIT);
    for format in [Format::F32, Format::F64] {
        let (delta_exp, delta_bits, small_scale_exp) = match format {
            Format::F32 => (-25, 0x3300_0000, -20),
            Format::F64 => (-54, 0x3c90_0000_0000_0000, -100),
        };
        let delta = Dyadic::pow2(delta_exp).unwrap();
        let one_plus_delta = Dyadic::one().add(&delta, &mut work).unwrap();
        let near = Program {
            format,
            nodes: vec![
                Node::Constant(encoded(Dyadic::one(), format, one_bits(format))),
                Node::Constant(encoded(delta.clone(), format, delta_bits)),
                Node::Add(0, 1),
            ],
        };
        let mut cp = circuit::Prefix::default();
        let point = evaluated("near_tie_literal_add", &near, &[], &mut work, &mut cp).unwrap();
        assert_eq!(point.value(2).unwrap().word().bits(), one_bits(format));
        let graph = two_terminal(Dyadic::one(), one_plus_delta.clone());
        let binding = vec![Binding {
            scale: Dyadic::one(),
            output_nodes: vec![0, 2],
        }];
        let mut dp = dag::Prefix::default();
        let certificate = bound("near_tie", &graph, &point, &binding, &mut work, &mut dp).unwrap();
        let selected = &certificate.decisions()[0];
        assert_eq!(selected.action_id, 0);
        assert_eq!(selected.status, ActionStatus::NotCertified);
        assert_eq!(selected.exact_local_regret, delta);
        assert!(
            selected
                .local_regret_upper
                .cmp(&selected.exact_local_regret, &mut work)
                .unwrap()
                != Ordering::Less
        );

        // Reuse this observed point, with exact smaller b; no new float operation.
        let b = Dyadic::pow2(small_scale_exp).unwrap();
        let scaled_graph = two_terminal(
            Dyadic::one().scale_pow2(-small_scale_exp).unwrap(),
            one_plus_delta.scale_pow2(-small_scale_exp).unwrap(),
        );
        let mut scaled_prefix = dag::Prefix::default();
        let scaled = bound(
            "same_point_small_positive_b",
            &scaled_graph,
            &point,
            &[Binding {
                scale: b,
                output_nodes: vec![0, 2],
            }],
            &mut work,
            &mut scaled_prefix,
        )
        .unwrap();
        assert_eq!(
            scaled.decisions()[0].local_regret_upper,
            selected
                .local_regret_upper
                .scale_pow2(-small_scale_exp)
                .unwrap()
        );
        let mut invalid_prefix = dag::Prefix::default();
        let invalid = bound(
            "zero_scale_refusal",
            &graph,
            &point,
            &[Binding {
                scale: Dyadic::zero(),
                output_nodes: vec![0, 2],
            }],
            &mut work,
            &mut invalid_prefix,
        );
        assert!(matches!(invalid, Err(Error::Invalid(_))));
        assert!(invalid_prefix.reference_actions.is_empty());

        let far = Program {
            format,
            nodes: vec![
                Node::Constant(encoded(Dyadic::one(), format, one_bits(format))),
                Node::Add(0, 0),
            ],
        };
        let mut far_cp = circuit::Prefix::default();
        let far_point = evaluated("strict_far_gap", &far, &[], &mut work, &mut far_cp).unwrap();
        let mut far_dp = dag::Prefix::default();
        let far_c = bound(
            "strict_far_gap",
            &two_terminal(Dyadic::one(), Dyadic::from_i64(2)),
            &far_point,
            &[Binding {
                scale: Dyadic::one(),
                output_nodes: vec![0, 1],
            }],
            &mut work,
            &mut far_dp,
        )
        .unwrap();
        assert_eq!(far_c.decisions()[0].status, ActionStatus::StrictCertified);
        assert_eq!(far_c.decisions()[0].action_id, 5);
        assert!(far_c.loss_upper()[0].is_zero());

        // Observed gap equals error sum: no strict CERT, but true tie has zero regret.
        let equality = Program {
            format,
            nodes: vec![Node::Input(0), Node::Input(1)],
        };
        let mut eq_cp = circuit::Prefix::default();
        let eq_point = evaluated(
            "strict_boundary_equality",
            &equality,
            &[
                encoded(d(1, 2), format, one_bits(format)),
                encoded(d(1, 2), format, 0),
            ],
            &mut work,
            &mut eq_cp,
        )
        .unwrap();
        let mut eq_dp = dag::Prefix::default();
        let equal_c = bound(
            "strict_boundary_equality",
            &two_terminal(d(1, 2), d(1, 2)),
            &eq_point,
            &[Binding {
                scale: Dyadic::one(),
                output_nodes: vec![0, 1],
            }],
            &mut work,
            &mut eq_dp,
        )
        .unwrap();
        assert_eq!(equal_c.decisions()[0].status, ActionStatus::NotCertified);
        assert!(equal_c.decisions()[0].local_regret_upper.is_zero());
        assert!(equal_c.decisions()[0].exact_local_regret.is_zero());
    }
    // Exact ratio 2/3 is bounded by 1, explicitly not RN floating division.
    assert_eq!(
        Dyadic::one().upper_ratio(&d(3, 2), &mut work).unwrap(),
        Dyadic::one()
    );
    assert_eq!(work.counts.get("native_binary_op_started"), Some(&4));
    assert_eq!(work.counts.get("public_exact_reference_action"), Some(&16));
    assert_eq!(work.counts.get("point_action_decision"), Some(&8));
    println!("CONTROL_COMPLETE strict_gap_near_tie_and_positive_scale work={work:?}");
}

#[test]
fn nonstochastic_global_loss_and_refusals() {
    println!("CONTROL_START nonstochastic_global_loss_and_refusals");
    let mut work = Work::new(WORK_LIMIT);
    for format in [Format::F32, Format::F64] {
        let program = Program {
            format,
            nodes: vec![
                Node::Constant(encoded(Dyadic::from_i64(2), format, two_bits(format))),
                Node::Constant(encoded(Dyadic::zero(), format, 0)),
                Node::Input(0),
            ],
        };
        // Declared input error one, NOT a claim RN(1)=0.
        let inputs = [encoded(Dyadic::one(), format, 0)];
        let mut cp = circuit::Prefix::default();
        let point = evaluated(
            "declared_input_error_one",
            &program,
            &inputs,
            &mut work,
            &mut cp,
        )
        .unwrap();
        let graph = Dag {
            states: vec![
                State {
                    actions: vec![Action {
                        id: 2,
                        reward: Dyadic::zero(),
                        edges: vec![Edge {
                            next: 1,
                            weight: Dyadic::from_i64(2),
                        }],
                    }],
                },
                State {
                    actions: vec![
                        Action {
                            id: 0,
                            reward: Dyadic::zero(),
                            edges: vec![],
                        },
                        Action {
                            id: 5,
                            reward: Dyadic::one(),
                            edges: vec![],
                        },
                    ],
                },
            ],
        };
        let binding = vec![
            Binding {
                scale: Dyadic::one(),
                output_nodes: vec![0],
            },
            Binding {
                scale: Dyadic::one(),
                output_nodes: vec![1, 2],
            },
        ];
        let mut dp = dag::Prefix::default();
        let certificate = bound(
            "edge_weight_two",
            &graph,
            &point,
            &binding,
            &mut work,
            &mut dp,
        )
        .unwrap();
        assert_eq!(certificate.decisions()[0].status, ActionStatus::SingleLegal);
        assert_eq!(certificate.decisions()[1].action_id, 0);
        assert_eq!(
            certificate.decisions()[1].status,
            ActionStatus::NotCertified
        );
        assert_eq!(
            certificate
                .decisions()
                .iter()
                .map(|x| x.local_regret_upper.clone())
                .collect::<Vec<_>>(),
            vec![Dyadic::zero(), Dyadic::one()]
        );
        assert_eq!(
            certificate.loss_upper(),
            &[Dyadic::from_i64(2), Dyadic::one()]
        );
        assert_eq!(
            certificate.exact_optimal_values(),
            &[Dyadic::from_i64(2), Dyadic::one()]
        );
        assert!(!certificate.has_external_model_authority());

        let mut wrong = binding.clone();
        wrong[0].output_nodes[0] = 1;
        let mut wrong_prefix = dag::Prefix::default();
        let wrong_result = bound(
            "unrelated_scores_refused",
            &graph,
            &point,
            &wrong,
            &mut work,
            &mut wrong_prefix,
        );
        assert!(matches!(wrong_result, Err(Error::Invalid(_))));
        assert_eq!(wrong_prefix.reference_actions.len(), 3);
        assert!(wrong_prefix.decisions.is_empty());

        let mut negative = graph.clone();
        negative.states[0].actions[0].edges[0].weight = Dyadic::from_i64(-1);
        let mut negative_prefix = dag::Prefix::default();
        let bad = bound(
            "negative_edge_refused",
            &negative,
            &point,
            &binding,
            &mut work,
            &mut negative_prefix,
        );
        assert!(matches!(bad, Err(Error::Invalid(_))));
        assert!(negative_prefix.reference_actions.is_empty());

        let mut tiny_work = Work::new(0);
        let mut tiny_prefix = circuit::Prefix::default();
        let budget = evaluated(
            "first_node_budget_refusal",
            &program,
            &inputs,
            &mut tiny_work,
            &mut tiny_prefix,
        );
        assert_eq!(budget.unwrap_err(), Error::Budget);
        assert_eq!(tiny_work.attempted_units, 1);
        assert_eq!(tiny_prefix.node_attempts, vec![0]);
        assert!(tiny_prefix.observations.is_empty());
        assert!(!tiny_prefix.complete);
    }
    let non_dyadic = Dyadic::from_ratio_i128(1, 3);
    println!("ARITHMETIC_REFUSAL non_dyadic={non_dyadic:?}");
    assert!(matches!(non_dyadic, Err(Error::Invalid(_))));
    let max_odd = Dyadic::pow2(16_383)
        .unwrap()
        .add(&Dyadic::one(), &mut work)
        .unwrap();
    let bit_overflow = max_odd.mul(&Dyadic::from_i64(3), &mut work);
    let exponent_overflow = Dyadic::pow2(32_769);
    println!(
        "ARITHMETIC_REFUSAL magnitude={bit_overflow:?} exponent={exponent_overflow:?} work={work:?}"
    );
    assert_eq!(bit_overflow, Err(Error::Capacity));
    assert_eq!(exponent_overflow, Err(Error::Capacity));
    assert_eq!(work.counts.get("public_exact_reference_action"), Some(&12));
    assert_eq!(work.counts.get("point_action_decision"), Some(&4));
    assert!(!work.counts.contains_key("native_binary_op_started"));
    println!("CONTROL_COMPLETE nonstochastic_global_loss_and_refusals work={work:?}");
}
