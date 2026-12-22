//! Functional tests of the real QVI CE helper; no model execution or fixture access.
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
#[allow(dead_code)]
mod hcsn_qvi;
#[allow(dead_code)]
mod training_common;

const BODY: usize = 76;
const K: usize = 4;
const EXAMPLES: usize = 1495;
type Basis = [[f64; hcsn_qvi::PARAMETERS]; K];
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn assert_close(actual: f64, expected: f64, label: &str) {
    assert!(
        actual.is_finite() && (actual - expected).abs() <= 1e-12,
        "{label}: actual={actual:.17e}, expected={expected:.17e}"
    );
}

#[test]
fn ordinary_uniform_loss_and_gradient_are_preserved() {
    for label in [0, 3, 9] {
        let (loss, gradient) = training_common::cross_entropy(&[0.0; 10], label);
        assert_close(loss, 10.0_f64.ln(), "ordinary uniform CE");
        for (index, value) in gradient.into_iter().enumerate() {
            let expected = if index == label { -0.9 } else { 0.1 };
            assert_close(value, expected, "ordinary softmax gradient");
        }
    }
}

#[test]
fn uniform_loss_is_invariant_to_finite_common_offsets() {
    let expected = 10.0_f64.ln();
    for shift in [
        2.0_f64.powi(30),
        2.0_f64.powi(54),
        2.0_f64.powi(55),
        -2.0_f64.powi(55),
    ] {
        for label in [0, 3, 9] {
            let (loss, gradient) = training_common::cross_entropy(&[shift; 10], label);
            assert_close(loss, expected, "CE05 common-offset invariance");
            for (index, value) in gradient.into_iter().enumerate() {
                let expected = if index == label { -0.9 } else { 0.1 };
                assert_close(value, expected, "shifted softmax gradient");
            }
        }
    }
}

#[test]
fn equal_distributions_do_not_pass_the_candidate_ce_gate() {
    let baseline = [0.0; 10];
    let candidate = [2.0_f64.powi(55); 10];
    let (before, before_gradient) = training_common::cross_entropy(&baseline, 0);
    let (after, after_gradient) = training_common::cross_entropy(&candidate, 0);
    assert_eq!(before_gradient, after_gradient);
    assert_eq!(
        training_common::argmax(&baseline),
        training_common::argmax(&candidate)
    );
    let would_accept = after < before - 1e-10;
    assert!(
        !would_accept,
        "CE05 equal distributions passed the strict candidate CE gate"
    );
}
