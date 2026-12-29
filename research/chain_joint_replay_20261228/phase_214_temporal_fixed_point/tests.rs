mod trace;
use trace::{FineTrace, InputError, LIMIT, MAX_TAU, SCALE};

#[test]
fn all_input_failures_leave_state_unchanged() {
    let mut z = FineTrace::first(1, 10, &[1]).unwrap();
    let initial = z.clone();
    for (time, input, err) in [
        (11, vec![0, 0], InputError::Width),
        (11, vec![LIMIT + 1], InputError::Drive),
        (11, vec![-LIMIT - 1], InputError::Drive),
        (9, vec![2], InputError::Clock),
        (10, vec![2], InputError::Clock),
    ] {
        assert_eq!(z.advance(time, &input), Err(err));
        assert_eq!(z, initial);
    }
    assert_eq!(FineTrace::first(0, 0, &[0]), Err(InputError::Tau));
    assert_eq!(FineTrace::first(MAX_TAU + 1, 0, &[0]), Err(InputError::Tau));
    assert_eq!(FineTrace::first(1, 0, &[]), Err(InputError::Width));
    assert_eq!(FineTrace::first(1, 0, &[0; 257]), Err(InputError::Width));
    assert_eq!(
        FineTrace::resume(1, 0, vec![i128::MIN]),
        Err(InputError::State)
    );
}

#[test]
fn restart_preserves_all_fractional_state() {
    let mut z = FineTrace::first(MAX_TAU, 0, &[0; 256]).unwrap();
    let d = (0..256)
        .map(|i| if i % 2 == 0 { 1 << 24 } else { -(1 << 24) })
        .collect::<Vec<_>>();
    for t in 1..=3000 {
        z.advance(t, &d).unwrap();
    }
    assert_eq!(z.projected(), vec![0; 256]);
    let (tau, time, v) = z.snapshot();
    let mut restored = FineTrace::resume(tau, time, v.to_vec()).unwrap();
    for t in 3001..=6000 {
        z.advance(t, &d).unwrap();
        restored.advance(t, &d).unwrap();
    }
    assert_eq!(z, restored);
    assert_eq!(&z.projected()[..2], &[1, -1]);
    assert_eq!(i128::from(1 << 24) / (i128::from(MAX_TAU) + 1), 0);
}

#[test]
fn opposite_sign_extremes_saturate_without_overflow() {
    let mut z = FineTrace::first(MAX_TAU, 0, &[-LIMIT, LIMIT]).unwrap();
    z.advance(u64::MAX, &[LIMIT, -LIMIT]).unwrap();
    let v = z.snapshot().2;
    assert_eq!(v[0], -v[1]);
    assert!(v[0] > 0 && v[0] < i128::from(LIMIT) * SCALE);
    // Projection to Q24 equals direct truncation of the exact rational here.
    // This numerator fits after removing the internal SCALE factor.
    let time = i128::from(u64::MAX);
    let tau = i128::from(MAX_TAU);
    let exact = (i128::from(LIMIT) * (time - tau) / (time + tau)) as i64;
    assert_eq!(exact, 134217726);
    assert_eq!(z.projected(), [exact, -exact]);
}

#[test]
fn one_unit_fixed_points_remain_distinct() {
    let mut z = FineTrace::resume(MAX_TAU, 0, vec![SCALE, SCALE - i128::from(MAX_TAU)]).unwrap();
    let p = z.snapshot().2.to_vec();
    z.advance(1, &[1, 1]).unwrap();
    assert_eq!(z.snapshot().2, p);
}

#[test]
fn truncation_across_zero_uses_remainder() {
    for x in -20..=20 {
        for d in -2..=2 {
            for tau in [1, 2, 3, MAX_TAU] {
                for dt in [1, 3, 7, 1234] {
                    let mut z = FineTrace::resume(tau, 0, vec![x]).unwrap();
                    z.advance(dt, &[d]).unwrap();
                    let num = i128::from(tau) * x + i128::from(dt) * i128::from(d) * SCALE;
                    assert_eq!(z.snapshot().2, [num / (i128::from(tau) + i128::from(dt))]);
                }
            }
        }
    }
}
