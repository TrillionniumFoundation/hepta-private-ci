//! Fixed 504-row calendar and integer host bindings. The original grid is unchanged.
#[path = "nyc_grid.rs"]
mod grid;
const N: usize = 462;
const K: usize = 6;
const P: usize = 192;
const ROWS: usize = 504;
const WIDTH: usize = K * P + ROWS;
const END: usize = 60 + N + P;
const D: u64 = 6144;
const MAX: u64 = 192 * D * D;
type Mass = extern "C" fn(u64) -> u64;
type Quant = extern "C" fn(u64, u64) -> u64;
type Loss = extern "C" fn(u64, u64, u64) -> u64;
type Grid = [[u64; K]; N];

const fn make_grid() -> Grid {
    let mut grid = [[0; K]; N];
    let mut j = 0;
    let mut a = 0;
    while a <= 6 {
        let mut b = 0;
        while a + b <= 6 {
            let mut c = 0;
            while a + b + c <= 6 {
                let mut d = 0;
                while a + b + c + d <= 6 {
                    let mut e = 0;
                    while a + b + c + d + e <= 6 {
                        grid[j] = [a, b, c, d, e, 6 - a - b - c - d - e];
                        j += 1;
                        e += 1;
                    }
                    d += 1;
                }
                c += 1;
            }
            b += 1;
        }
        a += 1;
    }
    assert!(j == N);
    grid
}

static W: Grid = make_grid();

fn points(raw: &[u16; WIDTH], i: usize) -> Option<&[u16]> {
    if i >= 10 {
        return None;
    }
    let offset = P * K;
    let start = offset + i * 48;
    Some(&raw[start..if i == 9 { WIDTH } else { start + 48 }])
}

fn view(raw: &[u16; WIDTH], id: u16) -> Option<(&[u16], u64)> {
    let at = usize::from(id & 255);
    if at >= P || id >= 512 {
        return None;
    }
    let ps = &raw[at * K..(at + 1) * K];
    Some((ps, u64::from(id >> 8) * 1024))
}

fn external(raw: &[u16; WIDTH], i: usize, j: usize) -> Option<u64> {
    if j >= K {
        return None;
    }
    let mut score = 0;
    for &key in points(raw, i)? {
        let (p, y) = view(raw, key)?;
        let value = u64::from(p[j]);
        if value > 1024 {
            return None;
        }
        score += value.abs_diff(y).pow(2);
    }
    Some(score)
}

fn calculate(
    raw: &[u16; WIDTH],
    prior: &[u64; N],
    loss: Loss,
    mass: Mass,
    quant: Quant,
) -> Option<[u64; END]> {
    if raw[..P * K].iter().any(|p| *p > 1024) || prior.iter().any(|v| *v > 3 * MAX) {
        return None;
    }
    let mut terms = [[0_u64; 21]; 10];
    let mut answer = [0; END];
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
    let low = *prior.iter().min()?;
    let mut coeff = [0; K];
    let mut total = 0;
    for j in 0..N {
        let old = prior[j];
        let m = mass(old - low);
        if !(1..=1 << 20).contains(&m) || decisions[N + j] > MAX {
            return None;
        }
        let w = W.get(decisions[j] as usize)?;
        total += m;
        for i in 0..K {
            coeff[i] += m * w[i];
        }
        answer[60 + j] = old + decisions[N + j];
    }
    for (i, head) in raw[..P * K].chunks_exact(K).enumerate() {
        let z = head.iter().zip(coeff).map(|(x, v)| u64::from(*x) * v).sum();
        let y = quant(z, total);
        if y > D {
            return None;
        }
        answer[60 + N + i] = y;
    }
    Some(answer)
}

/// # Safety
/// Pass a live aligned array of WIDTH u16 values, immutable during this call.
#[no_mangle]
pub unsafe extern "C" fn reg49_meter(
    raw: *const [u16; WIDTH],
    len: usize,
    i: usize,
    j: usize,
) -> u64 {
    if len != WIDTH || raw.is_null() {
        return u64::MAX;
    }
    external(unsafe { &*raw }, i, j).unwrap_or(u64::MAX)
}

/// # Safety
/// Pass disjoint aligned arrays of the declared lengths. The three function
/// pointers must be the pinned SysV kernels, kept live until return.
#[no_mangle]
pub unsafe extern "C" fn reg49_batch(
    raw: *const [u16; WIDTH],
    len: usize,
    prior: *const [u64; N],
    state_len: usize,
    out: *mut [u64; END],
    out_len: usize,
    loss: Option<Loss>,
    mass: Option<Mass>,
    quant: Option<Quant>,
) -> u64 {
    if raw.is_null()
        || prior.is_null()
        || out.is_null()
        || len != WIDTH
        || state_len != N
        || out_len != END
    {
        return 0;
    }
    let (Some(loss), Some(mass), Some(quant)) = (loss, mass, quant) else {
        return 0;
    };
    let Some(result) = calculate(unsafe { &*raw }, unsafe { &*prior }, loss, mass, quant) else {
        return 0;
    };
    unsafe { out.write(result) };
    1
}
