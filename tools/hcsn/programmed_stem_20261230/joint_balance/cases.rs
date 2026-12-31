use crate::bank::Q;
use crate::protocol::Fault;
use crate::reference::*;
use crate::split::{Method, Run, mul};
use serde_json::{Value, json};
use std::collections::BTreeSet;

fn fixed(cross: bool) -> Config {
    let mut c = config(cross);
    c.temporal_decay_q24 = 0;
    c.threshold_rate_q24 = 0;
    c
}
fn levels(entries: &[(usize, i64)]) -> Input {
    let mut v = [0; 32];
    for &(i, x) in entries {
        assert!((-H..=H).contains(&x));
        v[i] = 2 * x.clamp(-H / 2, H / 2);
        v[i + 16] = 2 * x - v[i];
    }
    v
}
fn start(c: &Config) -> Run {
    Run::start(c, Default::default(), 0, 1).unwrap()
}
fn witnesses() -> Value {
    let c = fixed(false);
    let mut checked = 0;
    let mut clipped = 0;
    let mut ties = 0;
    for neg in [false, true] {
        let mut cfg = c.clone();
        if neg {
            cfg.threshold_min_q24 = -H;
            cfg.threshold_max_q24 = -H;
        }
        let vals = [0, 1, 2, 3, 15, Q - 1, Q, Q + 1, 2 * Q, H - 2, H - 1, H];
        for a in vals {
            for b in vals {
                let input = levels(&[(0, H), (1, a), (8, H), (9, b)]);
                let cp = native(&cfg, None, &input, 0);
                let answer = parts(&cp);
                for arm in [
                    Method::Boundary,
                    Method::Sparse,
                    Method::Checked,
                    Method::Clipped,
                ] {
                    let mut r = start(&cfg);
                    let cold = r.key();
                    r.step(&cfg, &input, cold, 100, arm, Fault::None).unwrap();
                    if arm == Method::Clipped {
                        clipped += usize::from(r.blocks != answer);
                    } else {
                        assert_eq!(r.blocks, answer);
                    }
                }
                if a == b && (neg || a > 0) {
                    assert!(answer[0].fire[1] > 0 && answer[1].fire[1] == 0);
                    ties += 1;
                }
                checked += 1;
            }
        }
    }
    assert!(clipped > 0);
    // Opposite peer first scores with the same second. At K=2 the second alone no longer suffices.
    let mut two = c.clone();
    two.global_top_k = 2;
    let mut outcomes = vec![];
    for z in [Q - 1, 3 * Q] {
        let v = levels(&[(0, 2 * Q), (1, Q), (8, z), (9, Q - 2)]);
        let gold = parts(&native(&two, None, &v, 0));
        let mut run = start(&two);
        let key = run.key();
        assert!(
            run.step(&two, &v, key, 100, Method::Boundary, Fault::None)
                .is_err()
        );
        run.step(&two, &v, key, 100, Method::Sparse, Fault::Reverse)
            .unwrap();
        assert_eq!(run.blocks, gold);
        outcomes.push(gold[0].fire[1]);
    }
    assert_eq!(outcomes, vec![Q, 0]);
    // Sender identity changes the receiver at the next tick even for an equal aggregate signal.
    let cross = fixed(true);
    let mut patterns = BTreeSet::new();
    for slot in 0..8 {
        let x = levels(&[(8 + slot, Q)]);
        let prior = native(&cross, None, &x, 0);
        let mut pattern = 0;
        for j in 0..8 {
            let y = levels(&[(j, Q)]);
            let next = native(&cross, Some(&prior), &y, 1);
            if next.activation_q24()[j] == 0 {
                pattern |= 1 << j;
            }
            for method in [
                Method::Boundary,
                Method::Checked,
                Method::Confirmed,
                Method::Sparse,
            ] {
                let mut r = Run::start(&cross, parts(&prior), 1, 1).unwrap();
                r.step(&cross, &y, r.key(), 200, method, Fault::None)
                    .unwrap();
                assert_eq!(r.blocks, parts(&next));
            }
        }
        assert_eq!(pattern, 1 << slot);
        patterns.insert(pattern);
    }
    // No second place in either lane. The far lane still changes a local normalized entry.
    let mut outcomes_l1 = vec![];
    for val in [0, Q / 4, Q / 2] {
        let v = levels(&[(0, 2 * Q), (8, val)]);
        let cp = native(&c, None, &v, 0);
        let expected = (B as i128 * B as i128 / (B + mul(val, val)) as i128) as i64;
        assert_eq!(cp.eligibility_q24()[0], expected);
        outcomes_l1.push(expected);
    }
    let lower = B - outcomes_l1[2] + 1;
    assert!(lower > 1 << 21 && lower <= 1 << 22);
    let mut last = 0;
    for p in 0..=Q / 2 {
        let m = mul(p, p);
        assert!((0..=1).contains(&(m - last)));
        last = m;
    }
    assert_eq!(last, Q / 4);
    json!({"native_boundary_pairs":checked,"equal_positive_seconds":ties,
  "preclipping_failures":clipped,"k2_local_second":outcomes,"distinct_cross_signatures":patterns.len(),
  "local_eligibility":outcomes_l1,"mass_outcomes_lower_bound":lower,
  "remote_first_step_totals_reached":last+1})
}

fn faults() -> Value {
    use Fault::*;
    let c = fixed(false);
    let mut out = json!({});
    let mut resumed = 0;
    let mut unobserved = 0;
    let prior = levels(&[(0, Q), (10, Q)]);
    let before = native(&c, Option::None, &prior, 0);
    let input = levels(&[(0, 3 * Q), (1, 2 * Q), (8, 4 * Q), (9, 3 * Q)]);
    let oracle = native(&c, Some(&before), &input, 1);
    let gold = parts(&oracle);
    for method in [
        Method::Boundary,
        Method::Checked,
        Method::Confirmed,
        Method::Sparse,
    ] {
        let mut modes = vec![
            Drop,
            Duplicate,
            WrongLane,
            Phase,
            Stale,
            Future,
            WrongJob,
            WrongRequest,
            WrongModel,
            OldEpoch,
            Late,
            Damage,
        ];
        if method != Method::Sparse {
            modes.extend([SecondDrop, SecondLate, Range]);
        }
        if method == Method::Checked {
            modes.push(CommonError);
        }
        if method == Method::Confirmed {
            modes.extend([CommonError, WrongMass, LastLoss]);
        }
        let mut record = json!({});
        for defect in modes {
            let mut r = Run::start(&c, parts(&before), 1, 7).unwrap();
            let initial = r.clone();
            let key = r.key();
            let error = r.step(&c, &input, key, 201, method, defect).unwrap_err();
            assert_eq!(r, initial);
            record[format!("{defect:?}")] = json!(error);
            r.step(&c, &input, key, 202, method, Reverse).unwrap();
            assert_eq!(r.blocks, gold);
            let accepted = r.clone();
            assert!(r.step(&c, &input, key, 203, method, None).is_err());
            assert_eq!(r, accepted);
            resumed += 1;
        }
        out[format!("{method:?}")] = record;
    }
    let mut r = Run::start(&c, parts(&before), 1, 7).unwrap();
    let key = r.key();
    let saved = r.clone();
    for clock in [199, 251] {
        assert!(
            r.step(&c, &input, key, clock, Method::Boundary, None)
                .is_err()
        );
        assert_eq!(r, saved);
        unobserved += 1;
    }
    let mut wrong = c.clone();
    wrong.threshold_rate_q24 += 1;
    assert!(
        r.step(&wrong, &input, key, 201, Method::Boundary, None)
            .is_err()
    );
    assert_eq!(r, saved);
    let mut invalid = input;
    invalid[1] = H + 1;
    assert!(
        r.step(&c, &invalid, key, 201, Method::Boundary, None)
            .is_err()
    );
    assert_eq!(r, saved);
    // An in-range but semantically wrong origin report still has coherent transport fields.
    r.step(&c, &input, key, 202, Method::Boundary, CommonError)
        .unwrap();
    let incorrect = changes(&r.blocks, &gold);
    assert_ne!(incorrect, [0; 5]);
    let mut mass = saved.clone();
    mass.step(&c, &input, key, 203, Method::Checked, WrongMass)
        .unwrap();
    let altered = changes(&mass.blocks, &gold);
    assert_eq!(altered[..4], [0; 4]);
    assert!(altered[4] > 0);
    let mut common = saved.clone();
    common
        .step(&c, &input, key, 203, Method::Confirmed, SameOffset)
        .unwrap();
    let shared = changes(&common.blocks, &gold);
    assert_eq!(shared[..4], [0; 4]);
    assert!(shared[4] > 0);
    let mut off = Run::start(&c, Default::default(), 0, 9).unwrap();
    let off_key = off.key();
    off.step(&c, &[0; 32], off_key, 100, Method::Checked, Fault::Reverse)
        .unwrap();
    assert_eq!(off.blocks, parts(&native(&c, Option::None, &[0; 32], 0)));
    json!({"refusals":out,"lossless_retry_and_late_replay_rejected":resumed,"window":unobserved,
        "changed_config_rejected":true,"out_of_range_drive_rejected":true,
        "coherent_wrong_second_score_accepted":incorrect,"checked_wrong_mass_accepted":altered,"matched_wrong_total_accepted":shared})
}

// Same dimensions and global budget, but one contender per block and no shared scaling.
fn matched_control() -> Value {
    let c = config(false);
    let child = restricted(&c);
    let mut full = None;
    let mut lanes = [None, None];
    let mut peak = 0;
    for age in 0..32 {
        let drive = levels(&[(0, Q / 3), (8, Q / 4)]);
        let cp = native(&c, full.as_ref(), &drive, age);
        let gold = parts(&cp);
        for i in 0..2 {
            let next = native(&child, lanes[i].as_ref(), &cut(&drive, i), age);
            assert_eq!(local(&next), gold[i]);
            lanes[i] = Some(next);
        }
        peak = peak.max(cp.eligibility_q24().iter().map(|x| x.abs()).sum::<i64>());
        full = Some(cp);
    }
    assert!(peak > 0 && peak < B);
    json!({"independent_equal_steps":32,"coordinates":3072,"peak":peak})
}
pub fn run() -> Value {
    json!({"bounds":witnesses(),"faults":faults(),"matched_control":matched_control()})
}
