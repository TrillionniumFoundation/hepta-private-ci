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

const STEP: [usize; K] = [1, 7, 49, 343, 2401, 0];
const VOLUME: [usize; 7] = [1, 6, 21, 56, 126, 252, 462];

const fn code(w: &[u64; K]) -> usize {
    let mut i = 0;
    let mut key = 0;
    while i < K - 1 {
        key += w[i] as usize * STEP[i];
        i += 1;
    }
    key
}

struct Lookup {
    index: [u16; 16807],
    rest: [[u16; N]; 7],
}

const fn build() -> Lookup {
    let mut index = [u16::MAX; 16807];
    let mut rest = [[0; N]; 7];
    let mut size = [0; 7];
    let mut j = 0;
    while j < N {
        let key = code(&W[j]);
        assert!(index[key] == u16::MAX);
        index[key] = j as u16;
        let mut r = 6 - W[j][K - 1] as usize;
        while r <= 6 {
            rest[r][size[r]] = key as u16;
            size[r] += 1;
            r += 1;
        }
        j += 1;
    }
    let mut r = 0;
    while r <= 6 {
        assert!(size[r] == VOLUME[r]);
        r += 1;
    }
    Lookup { index, rest }
}

static TABLE: Lookup = build();

// A global minimizer must beat each one-unit transfer. For every donor,
// find the minimum coordinate forced by the individual and summed bounds.
fn region(q: &[i64; N], j: usize) -> Option<(usize, usize)> {
    let mut remaining = K;
    let mut offset = 0;
    let key = code(&W[j]);
    let den = 2 * S2 as i64;
    for donor in 0..K {
        if W[j][donor] == 0 {
            continue;
        }
        let mut sum = 6;
        let mut low = 0;
        for receiver in 0..K {
            if donor == receiver {
                continue;
            }
            let other = TABLE.index[key - STEP[donor] + STEP[receiver]] as usize;
            let strict = i64::from(other < j);
            let c = (q[j] - q[other] + strict + den - 1).div_euclid(den);
            low = low.max(c);
            sum += c;
        }
        low = low.max((sum + 5).div_euclid(6));
        remaining = remaining.checked_sub(low as usize)?;
        offset += low as usize * STEP[donor];
    }
    Some((offset, remaining))
}

fn choices(t: &[u64; N], loss: Loss, reset: bool) -> Option<([usize; N], usize, usize)> {
    let anchor = (0..N).min_by_key(|&i| t[i])?;
    let q = std::array::from_fn(|j| t[j] as i64 + norm(&W[j]) * S2 as i64);
    let mut best = [u64::MAX; N];
    let mut result = [PARENT; N];
    let mut visits = 0;
    for j in 0..N {
        let delta = t[j] - t[anchor];
        let limit = refund(&W[anchor], &W[j]);
        if delta > limit || (delta == limit && j > anchor) {
            continue;
        }
        let mut price = |v: usize| -> Option<()> {
            let value = loss(t[j], 0, dist(v, j));
            if value == u64::MAX {
                return None;
            }
            visits += 1;
            if value < best[v] {
                best[v] = value;
                result[v] = j;
            }
            Some(())
        };
        if reset {
            price(BASE)?;
        } else if let Some((offset, r)) = region(&q, j) {
            for &extra in &TABLE.rest[r][..VOLUME[r]] {
                let v = TABLE.index[offset + extra as usize] as usize;
                price(v)?;
            }
        }
    }
    if best[BASE] == u64::MAX || (!reset && best.contains(&u64::MAX)) {
        return None;
    }
    Some((result, visits, anchor))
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

#[cfg(test)]
mod tests {
    use super::*;

    extern "C" fn penalty(a: u64, b: u64, d: u64) -> u64 {
        a - b + S2 * d
    }

    fn exact(t: &[u64; N]) -> [usize; N] {
        std::array::from_fn(|v| (0..N).min_by_key(|&j| t[j] + dist(v, j) * S2).unwrap())
    }

    #[test]
    fn strict_tie_on_the_refund_boundary() {
        for (a, b) in [(0, PARENT), (PARENT, 0)] {
            for offset in [0, 1, 2] {
                let mut t = [100 * S2; N];
                t[a] = 0;
                t[b] = 72 * S2 + offset - 1;
                let (chosen, _, _) = choices(&t, penalty, false).unwrap();
                assert_eq!(chosen, exact(&t));
                assert_eq!(chosen[b], [b, a.min(b), a][offset as usize]);
            }
        }
    }

    #[test]
    fn arbitrary_integer_scores() {
        let mut seed = 71_u64;
        for k in 0..128 {
            let scores = std::array::from_fn(|_| {
                seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
                let v = seed >> 16;
                match k % 4 {
                    0 => v % (90 * S2),
                    1 => (v % 19) * 2 * S2,
                    2 => v % 2,
                    _ => v % (36 * 288 * S2),
                }
            });
            let (chosen, _, _) = choices(&scores, penalty, false).unwrap();
            assert_eq!(chosen, exact(&scores));
        }
    }

    #[test]
    fn flat_scores_visit_only_the_diagonal() {
        let (chosen, visits, _) = choices(&[0; N], penalty, false).unwrap();
        assert_eq!(chosen, std::array::from_fn(|i| i));
        assert_eq!(visits, N);
    }
}
