//! Scalar host for the two fixed HIA numeric kernels. No retained native state.
//! Build as an isolated laboratory cdylib. Input and output are fixed-size spans.
const N: usize = 462;
const K: usize = 6;
const M: usize = 21;
const BASE: usize = 286;
const PARENT: usize = 461;
const S2: u64 = 1 << 20;
const LEN: usize = 5 * N + 4;
type Grid = [[u64; K]; N];
type Loss = extern "C" fn(u64, u64, u64) -> u64;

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

fn score(t: &[u64; M], w: &[u64; K], loss: Loss) -> Option<u64> {
    let (mut a, mut b, mut k) = (0, 0, K);
    for i in 0..K {
        a += 6 * w[i] * t[i];
        for j in i + 1..K {
            b += w[i] * w[j] * t[k];
            k += 1;
        }
    }
    let v = loss(a, b, 0);
    (v <= 36 * 504 * S2).then_some(v)
}

fn norm(w: &[u64; K]) -> i64 {
    w.iter().map(|a| (a * a) as i64).sum()
}

// Largest possible d(anchor,v) - d(candidate,v) over the integer simplex.
// The maximum of the linear term is attained at a vertex of mass six.
fn refund(anchor: &[u64; K], candidate: &[u64; K]) -> u64 {
    let mut best = 0;
    for i in 0..K {
        best = best.max(candidate[i] as i64 - anchor[i] as i64);
    }
    (norm(anchor) - norm(candidate) + 12 * best) as u64 * S2
}

fn dist(i: usize, j: usize) -> u64 {
    let mut total = 0;
    for k in 0..K {
        let v = W[i][k].abs_diff(W[j][k]);
        total += v * v;
    }
    total
}

fn choices(t: &[u64; N], loss: Loss, reset: bool) -> Option<([usize; N], usize, usize)> {
    let anchor = (0..N).min_by_key(|&i| t[i])?;
    let mut shortlist = [0; N];
    let mut n = 0;
    for i in 0..N {
        let delta = t[i] - t[anchor];
        let bound = refund(&W[anchor], &W[i]);
        if delta < bound || (delta == bound && i <= anchor) {
            shortlist[n] = i;
            n += 1;
        }
    }
    let mut result = [PARENT; N];
    for (v, answer) in result.iter_mut().enumerate() {
        if reset && v != BASE {
            continue;
        }
        let mut best = u64::MAX;
        for &i in &shortlist[..n] {
            let val = loss(t[i], 0, dist(v, i));
            if val == u64::MAX {
                return None;
            }
            if val < best {
                best = val;
                *answer = i;
            }
        }
    }
    Some((result, n, anchor))
}

fn run(raw: &[[u64; M]; 10], loss: Loss, reset: bool) -> Option<[u64; LEN]> {
    let mut groups = [[0; M]; 4];
    for (i, block) in raw.iter().enumerate() {
        let g = (i / 2).min(3);
        let days = 21 * (i + 1) / 10 - 21 * i / 10;
        for (k, &v) in block.iter().enumerate() {
            if v > days as u64 * 24 * S2 {
                return None;
            }
            groups[g][k] += v;
        }
    }
    let mut raw_scores = [[0; N]; 4];
    for (r, t) in raw_scores.iter_mut().zip(groups.iter()) {
        for (v, w) in r.iter_mut().zip(W.iter()) {
            *v = score(t, w, loss)?;
        }
    }
    let [a, b, c, valid] = &raw_scores;
    let ab = std::array::from_fn(|j| a[j] + b[j]);
    let train = std::array::from_fn(|j| ab[j] + c[j]);
    let (finals, nt, pure) = choices(&train, loss, reset)?;
    let gate = |j: usize| if valid[j] < valid[PARENT] { j } else { PARENT };
    let mut out = [0; LEN];
    out[5 * N] = gate(pure) as u64;
    out[5 * N + 3] = nt as u64;
    if reset {
        out[BASE] = gate(finals[BASE]) as u64;
        return Some(out);
    }
    let (early, na, _) = choices(a, loss, false)?;
    let (mid, nb, _) = choices(&ab, loss, false)?;
    for j in 0..N {
        out[j] = gate(finals[j]) as u64;
        out[N + j] = b[early[j]] + c[mid[j]];
        out[2 * N + j] = train[j];
        out[3 * N + j] = b[early[j]];
        out[4 * N + j] = c[mid[j]];
    }
    out[5 * N + 1] = na as u64;
    out[5 * N + 2] = nb as u64;
    Some(out)
}

/// # Safety
/// Use fresh aligned input and output arrays of the declared lengths. The arrays
/// must be disjoint. Only pass the pinned SysV linloss function for this call.
#[no_mangle]
pub unsafe extern "C" fn nyc_grid(
    raw: *const [[u64; M]; 10],
    input_len: usize,
    output: *mut [u64; LEN],
    output_len: usize,
    loss: Option<Loss>,
    reset: u64,
) -> u64 {
    if raw.is_null() || output.is_null() || input_len != 10 * M || output_len != LEN || reset > 1 {
        return 0;
    }
    let Some(kernel) = loss else {
        return 0;
    };
    let Some(result) = run(unsafe { &*raw }, kernel, reset == 1) else {
        return 0;
    };
    unsafe { output.write(result) };
    1
}
