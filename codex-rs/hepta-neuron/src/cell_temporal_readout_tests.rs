use super::*;
use pretty_assertions::assert_eq;

fn direct(rows: &[Observation], d: [i64; 2], k: u16) -> u128 {
    let mut total = 0_u128;
    for r in rows {
        let [x, y] = r.features;
        let product = i128::from(x * d[0] + y * d[1]) * i128::from(k);
        let answer = product.signum() * (product.abs() >> 32);
        total += (answer - i128::from(r.residual)).unsigned_abs().pow(2);
    }
    total
}

fn compare_every_step(rows: &[Observation], direction: [i64; 2]) {
    let mut search = Search {
        rows,
        direction,
        port: None,
        tested: 0,
    };
    let actual = search.solve().expect("bounded search");
    let exhaustive = (0..=4096)
        .map(|u| (direct(rows, direction, u), u))
        .min()
        .expect("grid");
    assert_eq!(actual, exhaustive);
    assert!((1..=4097).contains(&search.tested));
}

#[test]
fn line_search_and_leftmost_ties_match_exhaustion_including_wide_accumulators() {
    for residual in [16 * Q, -16 * Q, 3, 0, -1] {
        let rows: Vec<_> = (0..63)
            .map(|_| Observation {
                features: [-Q, Q],
                residual,
            })
            .collect();
        compare_every_step(&rows, [Q, -Q]);
        compare_every_step(&rows, [Q, Q]);
        assert_eq!(
            relaxed_floor(&rows, [Q, -Q], 4096),
            direct(&rows, [Q, -Q], 4096)
        );
    }
    // Two equal optima on opposite sides of a half-integer center.
    let tie = [Observation {
        features: [512, 0],
        residual: 3,
    }];
    assert_eq!(seed(&tie, [Q, 0]), Some(2));
    compare_every_step(&tie, [Q, 0]);
    let flat = [Observation {
        features: [1, 0],
        residual: 1,
    }];
    compare_every_step(&flat, [1, 0]);
    let mut number = 941_u64;
    let mut draw = || {
        number = number.wrapping_mul(6364136223846793005).wrapping_add(1);
        ((number >> 17) % (2 * Q as u64 + 1)) as i64 - Q
    };
    for n in [1, 2, 7, 31, 63] {
        for _ in 0..4 {
            let rows: Vec<_> = (0..n)
                .map(|_| Observation {
                    features: [draw(), draw()],
                    residual: 16 * draw(),
                })
                .collect();
            compare_every_step(&rows, [draw(), draw()]);
        }
    }
}

struct Probe {
    image: Digest32,
    result: Result<u64, CellExecutionError>,
    after: Digest32,
    calls: u64,
}

impl CellTemporalReadoutNativeV1 for Probe {
    fn readout_library_digest(&self) -> Digest32 {
        self.image
    }
    fn readout(&mut self, inputs: [u64; 5]) -> Result<u64, CellExecutionError> {
        assert_eq!(inputs, [0, 33554432, 33554432, 0, 4096]);
        self.calls += 1;
        self.image = self.after;
        self.result.clone()
    }
}

#[test]
fn endpoint_is_zero_and_an_unknown_image_or_any_wrong_word_is_rejected() {
    let image: Digest32 = IMAGE.parse().expect("image");
    let mut probe = Probe {
        image,
        after: image,
        result: Ok(0),
        calls: 0,
    };
    let verify = |port: &mut Probe| compare(port, [-Q, Q], [Q, -Q], LAST, -BIAS);
    assert_eq!(verify(&mut probe), Ok(()));
    for bit in 0..64 {
        probe.result = Ok(1 << bit);
        assert_eq!(verify(&mut probe), Err(WRONG));
    }
    probe.result = Err(CellExecutionError::OwnerUnavailable);
    assert_eq!(
        verify(&mut probe),
        Err(CellExecutionError::OwnerUnavailable)
    );
    probe.result = Ok(0);
    probe.after = Digest32::ZERO;
    assert_eq!(verify(&mut probe), Err(WRONG));
    let calls = probe.calls;
    assert_eq!(verify(&mut probe), Err(WRONG));
    assert_eq!(probe.calls, calls);
    for x in [i64::MIN, -8 * Q - 1, 8 * Q + 1, i64::MAX] {
        assert_eq!(project(x, 0), Err(BAD));
        assert_eq!(project(0, x), Err(BAD));
    }
}
