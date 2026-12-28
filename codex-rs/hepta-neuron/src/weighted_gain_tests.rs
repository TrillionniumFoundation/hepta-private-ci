use super::MAX_WEIGHTED_GAIN_DIMENSION_V1;
use super::WEIGHTED_GAIN_Q24_V1;
use super::WeightedGainErrorV1 as Error;
use super::WeightedGainProfileV1 as Profile;
use super::WeightedGainReportV1 as Report;
use pretty_assertions::assert_eq;

const Q: u64 = 1 << 24;
const K: u32 = 3 * WEIGHTED_GAIN_Q24_V1 / 4;

#[derive(Default)]
struct Counts {
    entered: u32,
    returned: u32,
    accepted: u32,
    refused: u32,
}

struct Trace {
    control: &'static str,
    sequence: u32,
    profiles: Counts,
    checks: Counts,
}

impl Trace {
    fn new(control: &'static str) -> Self {
        Self {
            control,
            sequence: 0,
            profiles: Counts::default(),
            checks: Counts::default(),
        }
    }

    fn event(&mut self, method: &str, phase: &str, outcome: &str) {
        eprintln!(
            "HEPTA_WEIGHTED_GAIN_CALL_V1 {{\"control\":\"{}\",\"sequence\":{},\"method\":\"{method}\",\"phase\":\"{phase}\",\"outcome\":\"{outcome}\"}}",
            self.control, self.sequence
        );
        self.sequence += 1;
    }

    fn profile(&mut self, weights: &[u64], kappa: u32) -> Result<Profile, Error> {
        self.profiles.entered += 1;
        self.event("profile", "enter", "pending");
        let result = Profile::new(weights, kappa);
        self.profiles.returned += 1;
        if result.is_ok() {
            self.profiles.accepted += 1;
        } else {
            self.profiles.refused += 1;
        }
        self.event(
            "profile",
            "return",
            if result.is_ok() {
                "accepted"
            } else {
                "refused"
            },
        );
        result
    }

    fn check<'a>(&mut self, profile: &'a Profile, gains: &'a [u64]) -> Result<Report<'a>, Error> {
        self.checks.entered += 1;
        self.event("check", "enter", "pending");
        let result = profile.check(gains);
        self.checks.returned += 1;
        if result.is_ok() {
            self.checks.accepted += 1;
        } else {
            self.checks.refused += 1;
        }
        self.event(
            "check",
            "return",
            if result.is_ok() {
                "accepted"
            } else {
                "refused"
            },
        );
        result
    }

    fn finish(self) {
        let p = self.profiles;
        let c = self.checks;
        println!(
            "HEPTA_WEIGHTED_GAIN_CONTROL_V1 {{\"control\":\"{}\",\"call_records\":{},\"profile\":{{\"entered\":{},\"returned\":{},\"accepted\":{},\"refused\":{}}},\"check\":{{\"entered\":{},\"returned\":{},\"accepted\":{},\"refused\":{}}}}}",
            self.control,
            self.sequence,
            p.entered,
            p.returned,
            p.accepted,
            p.refused,
            c.entered,
            c.returned,
            c.accepted,
            c.refused
        );
    }
}

fn rows(report: &Report<'_>) -> Vec<(u128, u128, u128)> {
    report
        .rows()
        .iter()
        .map(|row| {
            (
                row.weighted_sum_q48(),
                row.weighted_limit_q48(),
                row.slack_q48(),
            )
        })
        .collect()
}

#[test]
fn g01_exact_uniform_boundary() {
    let mut trace = Trace::new("G01");
    let profile = trace.profile(&[Q, Q], K).unwrap();
    let matrix = [Q / 2, Q / 4, Q / 4, Q / 2];
    let report = trace.check(&profile, &matrix).unwrap();
    let limit = u128::from(K) * u128::from(Q);
    assert_eq!(rows(&report), vec![(limit, limit, 0); 2]);
    trace.finish();
}

#[test]
fn g02_one_word_excess() {
    let mut trace = Trace::new("G02");
    let profile = trace.profile(&[Q, Q], K).unwrap();
    let matrix = [Q / 2, Q / 4 + 1, Q / 4, Q / 2];
    let limit = u128::from(K) * u128::from(Q);
    assert_eq!(
        trace.check(&profile, &matrix).unwrap_err(),
        Error::GainExceeded {
            row: 0,
            weighted_sum_q48: limit + u128::from(Q),
            weighted_limit_q48: limit
        }
    );
    trace.finish();
}

#[test]
fn g03_nonuniform_superunit_edge() {
    let mut trace = Trace::new("G03");
    let kappa = WEIGHTED_GAIN_Q24_V1 / 2;
    let profile = trace.profile(&[4 * Q, Q], kappa).unwrap();
    let matrix = [0, 2 * Q, 0, 0];
    let report = trace.check(&profile, &matrix).unwrap();
    let q2 = u128::from(Q) * u128::from(Q);
    assert_eq!(
        rows(&report),
        vec![(2 * q2, 2 * q2, 0), (0, q2 / 2, q2 / 2)]
    );
    trace.finish();
}

#[test]
fn g04_switch_requires_frozen_profile() {
    let mut trace = Trace::new("G04");
    let kappa = WEIGHTED_GAIN_Q24_V1 / 2;
    let first = trace.profile(&[4 * Q, Q], kappa).unwrap();
    let second = trace.profile(&[Q, 4 * Q], kappa).unwrap();
    let a0 = [0, 2 * Q, 0, 0];
    let a1 = [0, 0, 2 * Q, 0];
    trace.check(&first, &a0).unwrap();
    let q2 = u128::from(Q) * u128::from(Q);
    assert_eq!(
        trace.check(&first, &a1).unwrap_err(),
        Error::GainExceeded {
            row: 1,
            weighted_sum_q48: 8 * q2,
            weighted_limit_q48: q2 / 2
        }
    );
    trace.check(&second, &a1).unwrap();
    trace.finish();
}

#[test]
fn g05_zero_kappa_constant_only() {
    let mut trace = Trace::new("G05");
    let kappa = 0;
    let profile = trace.profile(&[Q], kappa).unwrap();
    let zero = [0];
    assert_eq!(
        rows(&trace.check(&profile, &zero).unwrap()),
        vec![(0, 0, 0)]
    );
    assert_eq!(
        trace.check(&profile, &[1]).unwrap_err(),
        Error::GainExceeded {
            row: 0,
            weighted_sum_q48: u128::from(Q),
            weighted_limit_q48: 0
        }
    );
    trace.finish();
}

#[test]
fn g06_noncontractive_targets() {
    let mut trace = Trace::new("G06");
    for kappa in [WEIGHTED_GAIN_Q24_V1, u32::MAX] {
        assert_eq!(
            trace.profile(&[Q], kappa).unwrap_err(),
            Error::NonContractiveKappa { kappa_q24: kappa }
        );
    }
    trace.finish();
}

#[test]
fn g07_nonpositive_or_bad_dimensions() {
    let mut trace = Trace::new("G07");
    assert_eq!(trace.profile(&[], K).unwrap_err(), Error::EmptyDimension);
    assert_eq!(
        trace.profile(&[Q, 0], K).unwrap_err(),
        Error::ZeroWeight { index: 1 }
    );
    let too_large = vec![Q; MAX_WEIGHTED_GAIN_DIMENSION_V1 + 1];
    assert_eq!(
        trace.profile(&too_large, K).unwrap_err(),
        Error::DimensionTooLarge {
            actual: MAX_WEIGHTED_GAIN_DIMENSION_V1 + 1,
            maximum: MAX_WEIGHTED_GAIN_DIMENSION_V1
        }
    );
    let weights = vec![Q; MAX_WEIGHTED_GAIN_DIMENSION_V1];
    let profile = trace.profile(&weights, K).unwrap();
    let matrix = vec![0; weights.len() * weights.len()];
    let limit = u128::from(K) * u128::from(Q);
    assert_eq!(
        rows(&trace.check(&profile, &matrix).unwrap()),
        vec![(0, limit, limit); weights.len()]
    );
    trace.finish();
}

#[test]
fn g08_shape_rejection_preserves_profile() {
    let mut trace = Trace::new("G08");
    let profile = trace.profile(&[Q, Q], K).unwrap();
    let original = profile.clone();
    for size in [3, 5] {
        assert_eq!(
            trace.check(&profile, &vec![0; size]).unwrap_err(),
            Error::MatrixLength {
                expected: 4,
                actual: size
            }
        );
    }
    let matrix = [0; 4];
    trace.check(&profile, &matrix).unwrap();
    assert_eq!(profile, original);
    trace.finish();
}

#[test]
fn g09_wide_products_are_exact() {
    let mut trace = Trace::new("G09");
    let kappa = WEIGHTED_GAIN_Q24_V1 - 1;
    let profile = trace.profile(&[u64::MAX], kappa).unwrap();
    let matrix = [u64::from(kappa)];
    let limit = u128::from(kappa) * u128::from(u64::MAX);
    assert_eq!(
        rows(&trace.check(&profile, &matrix).unwrap()),
        vec![(limit, limit, 0)]
    );
    assert_eq!(
        trace.check(&profile, &[u64::MAX]).unwrap_err(),
        Error::GainExceeded {
            row: 0,
            weighted_sum_q48: u128::from(u64::MAX) * u128::from(u64::MAX),
            weighted_limit_q48: limit
        }
    );
    trace.finish();
}

#[test]
fn g10_sum_overflow_is_refused() {
    let mut trace = Trace::new("G10");
    let kappa = 1;
    let profile = trace.profile(&[u64::MAX, u64::MAX], kappa).unwrap();
    let original = profile.clone();
    let matrix = [u64::MAX, u64::MAX, 0, 0];
    assert_eq!(
        trace.check(&profile, &matrix).unwrap_err(),
        Error::SumOverflow { row: 0, column: 1 }
    );
    assert_eq!(profile, original);
    trace.finish();
}

#[test]
fn g11_birth_matrix_ramp() {
    let mut trace = Trace::new("G11");
    let profile = trace.profile(&[Q; 3], K).unwrap();
    let limit = u128::from(K) * u128::from(Q);
    for numerator in 0..=4 {
        let matrix = [
            Q / 4,
            Q / 8,
            numerator * Q / 16,
            Q / 8,
            Q / 4,
            numerator * Q / 32,
            Q / 4,
            Q / 8,
            Q / 4,
        ];
        let sums = [
            3 * Q / 8 + numerator * Q / 16,
            3 * Q / 8 + numerator * Q / 32,
            5 * Q / 8,
        ];
        let expected = sums
            .map(|sum| {
                let exact = u128::from(sum) * u128::from(Q);
                (exact, limit, limit - exact)
            })
            .to_vec();
        assert_eq!(rows(&trace.check(&profile, &matrix).unwrap()), expected);
    }
    let upward_three_fifths = (3 * Q).div_ceil(/*rhs*/ 5);
    let denied = [
        Q / 4,
        Q / 8,
        upward_three_fifths,
        Q / 8,
        Q / 4,
        0,
        Q / 4,
        Q / 8,
        Q / 4,
    ];
    assert_eq!(
        trace.check(&profile, &denied).unwrap_err(),
        Error::GainExceeded {
            row: 0,
            weighted_sum_q48: u128::from(3 * Q / 8 + upward_three_fifths) * u128::from(Q),
            weighted_limit_q48: limit
        }
    );
    trace.finish();
}

#[test]
fn g12_profile_owns_weights_and_report_borrows_inputs() {
    let mut trace = Trace::new("G12");
    let kappa = WEIGHTED_GAIN_Q24_V1 / 2;
    let mut weights = [4 * Q, Q];
    let profile = trace.profile(&weights, kappa).unwrap();
    weights[0] = 1;
    let matrix = [0, 2 * Q, 0, 0];
    let report = trace.check(&profile, &matrix).unwrap();
    assert_eq!(
        (
            profile.weights_q24(),
            profile.kappa_q24(),
            report.gains_q24()
        ),
        (&[4 * Q, Q][..], kappa, &matrix[..])
    );
    assert!(std::ptr::eq(report.profile(), &profile));
    assert!(std::ptr::eq(report.gains_q24().as_ptr(), matrix.as_ptr()));
    assert_eq!(weights, [1, Q]);
    trace.finish();
}
