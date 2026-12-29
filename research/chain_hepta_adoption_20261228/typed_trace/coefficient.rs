//! Fixed-rate, constant-input exponential relaxation for independent tests.
//! The caller supplies a nonnegative encoded rate in inverse microseconds.
//! A Q102 value is the exact rate in this function, not a fitted parameter.
use std::num::NonZeroU64;
const F: u128 = 1 << 102;
const S: u128 = 1 << 62;

fn even(a: u128, b: u128) -> u128 {
    let (q, r) = (a / b, a % b);
    q + u128::from(r > b - r || (r == b - r && q % 2 == 1))
}
pub fn retention(rate: u128, elapsed: NonZeroU64) -> u128 {
    let dt = u128::from(elapsed.get());
    if rate > (64 * F) / dt { return 0; }
    let z = even(rate * dt, 1 << 48);
    let mut a = S;
    for k in (1..=14).rev() {
        a = S - even(a*z, k*S);
    }
    for _ in 0..8 { a = even(a*a, S); }
    a
}
// Keep a Q48 hidden fractional part on a signed, bounded Q24 signal.
// Split the magnitude so the product never needs a 139-bit accumulator.
pub fn next(old:i128, drive:i64, rate:u128, dt:NonZeroU64) -> Option<i128> {
    let max:i128 = 1 << 75;
    let target = i128::from(drive) << 48;
    if !(-max..=max).contains(&old) || !(-max..=max).contains(&target) {return None;}
    let d = old - target;
    let m = d.unsigned_abs();
    let a = retention(rate,dt);
    let low = (m % S) * a;
    let q = (m / S) * a + low / S;
    let rem = low % S;
    let bumped = q + u128::from(2*rem > S || (2*rem == S && q%2 == 1));
    Some(target + d.signum() * (bumped as i128))
}
fn main() {
    use std::io::BufRead;
    for line in std::io::stdin().lock().lines() {
        let s = line.unwrap();
        let mut x = s.split_ascii_whitespace();
        let r = x.next().unwrap().parse().unwrap();
        let t = NonZeroU64::new(x.next().unwrap().parse().unwrap()).unwrap();
        let old = x.next().unwrap().parse().unwrap();
        let drive = x.next().unwrap().parse().unwrap();
        assert!(x.next().is_none());
        println!("{} {}",retention(r,t),next(old,drive,r,t).unwrap());
    }
}
