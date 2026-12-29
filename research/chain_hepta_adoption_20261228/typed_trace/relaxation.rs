//! Q102 exponential retention, constant drive per interval, no floating-point arithmetic.
use std::num::NonZeroU64;
const S: u128 = 1 << 102;
const B: u128 = 1 << 51;
fn bump(q: u128, r: u128, d: u128) -> u128 {
    q + u128::from(r > d-r || (r==d-r && q%2==1))
}
fn divide(n: u128, d: u128) -> u128 {
    bump(n/d, n%d, d)
}
// Split into radix 2^51. A 204-bit product is never formed in one word.
fn mul_div(x:u128, y:u128, k:u128) -> u128 {
    debug_assert!(x<=S && y<=S && (1..=20).contains(&k));
    let (a,b,c,d)=(x/B,x%B,y/B,y%B);
    let p=b*d;
    let mid=b*c+a*d+p/B;
    let hi=a*c+mid/B;
    let lo=(mid%B)*B+p%B;
    bump(hi/k,(hi%k)*S+lo,k*S)
}
pub fn retention(rate: u128, elapsed:NonZeroU64) -> u128 {
    let t=u128::from(elapsed.get());
    if rate>(64*S)/t { return 0; }
    let x=rate*t;
    let mut j=0;
    while x>((S/4)<<j) { j+=1; }
    let z=divide(x,1<<j);
    let mut a=S;
    for k in (1..=20).rev() { a=S-mul_div(z,a,k); }
    for _ in 0..j { a=mul_div(a,a,1); }
    a
}
pub fn next(old:i128, drive:i64, rate:u128, dt:NonZeroU64) -> Option<i128> {
    let max:i128=1<<75;
    let target=i128::from(drive)<<48;
    if !(-max..=max).contains(&old) || !(-max..=max).contains(&target) { return None; }
    let d=old-target;
    let u=mul_div(d.unsigned_abs(),retention(rate,dt),1);
    Some(target+d.signum()*(u as i128))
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
