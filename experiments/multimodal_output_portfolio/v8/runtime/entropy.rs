//! -sum p log(max(p, 1e-30)) with one unit equal to 2^-64.
//! The input is an already validated 16-component binary64 posterior.
const UNIT: u128 = 1 << 64;
const LN2: u128 = 0xb17217f7d1cf79ac;

fn product(a: u128, b: u128) -> u128 {
    // One operand <= 1/3 plus one grid unit; the other <= 9/8 plus five.
    (a * b + UNIT / 2) >> 64
}

fn binary(x: f64) -> (u128, u32) {
    let bits = x.to_bits();
    let exp = (bits >> 52) & 2047;
    let frac = bits & ((1 << 52) - 1);
    if exp == 0 {
        (u128::from(frac), 1074)
    } else {
        (u128::from(frac + (1 << 52)), 1075 - exp as u32)
    }
}

fn negative_log(x: f64) -> u128 {
    // x = 2^-k m, 1 <= m < 2. z=(m-1)/(m+1) <= 1/3.
    let (a, s) = binary(x);
    let y = 1 << 52;
    let numerator = (a - y) * UNIT;
    let den = a + y;
    let z = (numerator + den / 2) / den;
    let z2 = product(z, z);
    let mut h = 0;
    for j in (0..23u128).rev() {
        h = (UNIT + j) / (2 * j + 1) + product(h, z2);
    }
    (u128::from(s) - 52) * LN2 - 2 * product(h, z)
}

pub fn entropy(p: &[f64; 16]) -> i128 {
    let mut total = 0u128;
    for &x in p {
        let (m, s) = binary(x);
        if m != 0 && s <= 126 {
            let log = negative_log(x.max(1e-30));
            total += (m * log + (1 << (s - 1))) >> s;
        }
    }
    total as i128
}
