// Synthetic pricing stress for the same Proposal and Funds methods. No text source.
fn pair(a: f64) -> Law {
    let mut p = [0.; 256];
    p[0] = a;
    p[1] = 1. - a;
    p
}
fn scenario(name: &str, initial: f64, old: usize, y: usize, n: usize) {
    let p = pair(initial);
    let mut seen = [false; 256];
    seen[old] = true;
    let mut wallet = Funds { nll: 1., brier: 1. };
    let mut sums = [[0.; 2]; 3];
    let mut leaders = [0usize; 3];
    let mut probes = [0.; 3];
    let mut cap_max: f64 = 0.;
    let mut bound_gap: f64 = 0.;
    let mut paused = 0;
    let mut saturated = 0;
    for t in 1..=n {
        let step = Proposal::new(&p, &seen, &wallet);
        if step.delta[2] == 0. {
            paused += 1;
        }
        if step.delta[2] < step.delta[1] {
            saturated += 1;
        }
        let (l, b, _) = route::metric(&p, y);
        for j in 0..3 {
            let q = &step.laws[j];
            let (r, s, _) = route::metric(q, y);
            leaders[j] += (route::top(q) != route::top(&p)) as usize;
            sums[j][0] += r - l;
            sums[j][1] += s - b;
            let delta = step.delta[j];
            probes[j] += delta;
            let c = -(1. - delta).ln();
            let bound = ((1. - (-c).exp() * (1. - step.u)) / step.u).ln();
            let novel = ((q[1 - old]) / (p[1 - old])).ln();
            bound_gap = bound_gap.max((novel - bound).abs());
            if j == 2 {
                wallet.observe((l, b), (r, s));
                let credit = 1. + (t as f64) * CREDIT;
                cap_max = cap_max.max(sums[2][0] - credit).max(sums[2][1] - credit);
            }
        }
    }
    assert_eq!(leaders[1], 0);
    assert_eq!(leaders[2], 0);
    assert!(bound_gap < 1e-11 && cap_max < 1e-9);
    println!(
        "{}|{}|{:?}|{:?}|{:?}|{}|{}|{}|{}",
        name, n, sums, leaders, probes, paused, saturated, bound_gap, cap_max
    );
}

fn main() {
    scenario("known", 0.99, 0, 0, 196608);
    scenario("complement", 0.99, 0, 1, 196608);
    scenario("tie", 0.5, 0, 1, 16);
    scenario("opposite_tie", 0.5, 1, 0, 16);
    scenario("small_gap", 0.501, 0, 1, 16);
}
