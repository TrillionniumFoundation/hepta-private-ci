// This extension is compiled in the same crate as reg49_batch.rs.
// One u64 history count followed by at most three 21-element moment arrays.
const WINDOW: usize = 216;
const STATE: usize = 64;
const OUT50: usize = 60 + 21 + 3 + P;
const LIMIT: i128 = 10442184603992064;
const GRID50: i128 = N as i128;
const SCALE: i128 = 1024;
type Coeff = [i128; 6];

fn pairwise(t: &[i128; 21], w: Coeff) -> i128 {
    let mut v = 0;
    let mut i = 6;
    for a in 0..6 {
        for b in a + 1..6 {
            v += w[a] * w[b] * t[i];
            i += 1;
        }
    }
    v
}

fn price(t: &[i128; 21], w: Coeff) -> Option<i128> {
    let a: i128 = w.iter().zip(t).map(|(x, y)| x * y).sum();
    let p = 6 * GRID50 * a - pairwise(t, w);
    (0..=LIMIT).contains(&p).then_some(p)
}

fn line(t: &[i128; 21], idx: &[u64], step: Quant) -> Option<(usize, u64, Coeff, usize)> {
    let mut base = [0_i128; K];
    let mut active = [false; N];
    for &j in idx {
        let v = W.get(j as usize)?;
        active[j as usize] = true;
        for k in 0..K {
            base[k] += i128::from(v[k]);
        }
    }
    let start = price(t, base)?;
    let mut best = None;
    let mut end = None;
    for j in 0..N {
        if !active[j] {
            continue;
        }
        let goal = W[j].map(|x| GRID50 * i128::from(x));
        let z = price(t, goal)?;
        let a = -pairwise(t, std::array::from_fn(|i| goal[i] - base[i]));
        let b2 = start + a - z;
        if !(0..=LIMIT).contains(&a) || b2 % 2 != 0 || b2.abs() > 2 * LIMIT || (a == 0 && b2 != 0) {
            return None;
        }
        let x = i128::from(step(a as u64, (b2 / 2).max(0) as u64));
        if x > SCALE {
            return None;
        }
        let cost = SCALE * SCALE * start - SCALE * x * b2 + x * x * a;
        if !(0..=SCALE * SCALE * start.min(z)).contains(&cost) {
            return None;
        }
        best = Some((cost, j, x).min(best.unwrap_or((cost, j, x))));
        end = Some((z, j).min(end.unwrap_or((z, j))));
    }
    let (_, j, x) = best?;
    let coeff = std::array::from_fn(|i| (SCALE - x) * base[i] + x * GRID50 * i128::from(W[j][i]));
    Some((j, x as u64, coeff, end?.1))
}

fn apply50(
    raw: &[u16; WIDTH],
    history: &[u64; STATE],
    loss: Loss,
    step: Quant,
    quant: Quant,
) -> Option<[u64; OUT50]> {
    if raw[..P * K].iter().any(|p| *p > 1024) || history[0] > 3 {
        return None;
    }
    let k = history[0] as usize;
    if history[1 + 21 * k..].iter().any(|x| *x != 0)
        || history[1..]
            .iter()
            .any(|x| *x > WINDOW as u64 * 1024 * 1024)
    {
        return None;
    }
    let mut terms = [[0_u64; 21]; 10];
    let mut answer = [0; OUT50];
    for (i, block) in terms.iter_mut().enumerate() {
        for &key in points(raw, i)? {
            let (ps, y) = view(raw, key)?;
            let mut next = K;
            for j in 0..K {
                let value = u64::from(ps[j]);
                block[j] += value.abs_diff(y).pow(2);
                for &p in &ps[j + 1..] {
                    block[next] += value.abs_diff(u64::from(p)).pow(2);
                    next += 1;
                }
            }
        }
        answer[i * K..i * K + K].copy_from_slice(&block[..K]);
    }
    let mut decisions = [0_u64; 5 * N + 4];
    // SAFETY: Local disjoint arrays, fixed sizes, kernel pinned by caller.
    let ok = unsafe { grid::nyc_grid(&terms, 210, &mut decisions, 5 * N + 4, Some(loss), 0) };
    if ok != 1 {
        return None;
    }

    let mut t = [0_i128; 21];
    for i in 0..21 {
        let last: u64 = terms[6..].iter().map(|r| r[i]).sum();
        answer[60 + i] = last;
        t[i] = i128::from(last) * k.max(1) as i128;
        for j in 0..k {
            t[i] += i128::from(history[1 + 21 * j + i]);
        }
    }
    let (j, x, coeff, endpoint) = line(&t, &decisions[..N], step)?;
    answer[81] = j as u64;
    answer[82] = x;
    answer[83] = endpoint as u64;
    for (i, p) in raw[..K * P].chunks_exact(K).enumerate() {
        let u: i128 = coeff.iter().zip(p).map(|(a, b)| *a * i128::from(*b)).sum();
        let y = quant(u as u64, (SCALE * GRID50) as u64);
        if y > D {
            return None;
        }
        answer[84 + i] = y;
    }
    Some(answer)
}

/// # Safety
/// Three non-overlapping aligned arrays with the lengths specified. The
/// loss, step and quant callbacks are pinned, live SysV HIA functions.
#[no_mangle]
pub unsafe extern "C" fn reg50_batch(
    raw: *const [u16; WIDTH],
    len: usize,
    history: *const [u64; STATE],
    size: usize,
    out: *mut [u64; OUT50],
    size_out: usize,
    loss: Option<Loss>,
    step: Option<Quant>,
    quant: Option<Quant>,
) -> u64 {
    if raw.is_null()
        || history.is_null()
        || out.is_null()
        || len != WIDTH
        || size != STATE
        || size_out != OUT50
    {
        return 0;
    }
    let (Some(loss), Some(step), Some(quant)) = (loss, step, quant) else {
        return 0;
    };
    let Some(result) = apply50(unsafe { &*raw }, unsafe { &*history }, loss, step, quant) else {
        return 0;
    };
    unsafe { out.write(result) };
    1
}
