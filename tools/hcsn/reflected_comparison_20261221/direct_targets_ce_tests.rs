//! Exercise the actual private diagnostic helper through its child test module.
use super::ce;

#[test]
fn ordinary_uniform_diagnostic_ce_is_preserved() {
    for label in [0, 3, 9] {
        assert!((ce(&[0.0; 10], label) - 10.0_f64.ln()).abs() <= 1e-12);
    }
}

#[test]
fn diagnostic_ce_is_invariant_to_finite_common_offsets() {
    for shift in [
        2.0_f64.powi(30),
        2.0_f64.powi(54),
        2.0_f64.powi(55),
        -2.0_f64.powi(55),
    ] {
        for label in [0, 3, 9] {
            let actual = ce(&[shift; 10], label);
            assert!(
                actual.is_finite() && (actual - 10.0_f64.ln()).abs() <= 1e-12,
                "CE01 diagnostic common-offset invariance: actual={actual:.17e}"
            );
        }
    }
}
