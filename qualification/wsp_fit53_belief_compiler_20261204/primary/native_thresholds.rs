// Copyright 2026 Trillionnium Foundation
// Qualification-only arithmetic probe. No checkpoint/model execution.
use std::io::{self, BufRead};

fn sigmoid(x: f64) -> f64 {
    1. / (1. + (-x.clamp(-700., 700.)).exp())
}

fn scores(z: f64) -> (f64, f64) {
    let b = sigmoid(z);
    (1. - 2. * b, 2. * b - 1.)
}

fn ordered(z: f64) -> u64 {
    let b = z.to_bits();
    if b >> 63 != 0 { !b } else { b | (1 << 63) }
}

fn value(k: u64) -> f64 {
    f64::from_bits(if k >> 63 != 0 { k & !(1 << 63) } else { !k })
}

fn first_true(mut lo: u64, mut hi: u64, pred: impl Fn(f64) -> bool) -> u64 {
    assert!(!pred(value(lo)));
    assert!(pred(value(hi)));
    while hi - lo > 1 {
        let mid = lo + (hi - lo) / 2;
        if pred(value(mid)) { hi = mid } else { lo = mid }
    }
    assert!(!pred(value(hi - 1)) && pred(value(hi)));
    hi
}

fn main() {
    assert_eq!(scores(-700.), (1., -1.));
    assert_eq!(scores(700.), (-1., 1.));
    assert_eq!(scores(-1000.), scores(-700.));
    assert_eq!(scores(1000.), scores(700.));
    assert_eq!(scores(0.), (0., 0.));
    for line in io::stdin().lock().lines() {
        let text = line.expect("stdin");
        let bits = u64::from_str_radix(text.trim(), 16).expect("F64 bits");
        let m = f64::from_bits(bits);
        assert!(m.is_finite() && (0. ..1.).contains(&m));
        let lo = ordered(-700.);
        let hi = ordered(700.);
        let put_le = first_true(lo, hi, |z| scores(z).0 <= m);
        let call_gt = first_true(lo, hi, |z| scores(z).1 > m);
        assert!(put_le <= call_gt - 1);
        println!(
            "{{\"m_bits\":\"{:016x}\",\"early_lo_bits\":\"{:016x}\",\"early_hi_bits\":\"{:016x}\",\"put_hi_bits\":\"{:016x}\",\"call_lo_bits\":\"{:016x}\",\"adjacent_predicates_verified\":true}}",
            bits, value(put_le).to_bits(), value(call_gt - 1).to_bits(),
            value(put_le - 1).to_bits(), value(call_gt).to_bits()
        );
    }
}
