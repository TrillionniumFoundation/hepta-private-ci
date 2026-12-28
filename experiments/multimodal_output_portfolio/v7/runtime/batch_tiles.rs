//! Exact multiple-choice knapsack over decoder refresh masks, at most 16 rows.
//! One tile accounts for 16 outputs by 32 hidden features, or 512 affine MACs.
#![forbid(unsafe_code)]

use std::io;
use std::io::BufRead;
use std::io::Read;
use std::io::Write;
use std::str::FromStr;

const ROWS: usize = 16;
const MASKS: usize = 16;
const FULL: usize = 305;

/// Bit order is text, audio, image, video. Zero keeps all previous outputs.
pub const fn cost(mask: u8) -> usize {
    let m = mask as usize;
    (m & 1) + ((m >> 1) & 1) * 64 + ((m >> 2) & 1) * 48 + ((m >> 3) & 1) * 192
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Plan<T, const N: usize> {
    pub masks: [u8; N],
    pub value: T,
    pub tiles: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    BadShape,
    InvalidMask,
    InvalidBudget,
    NonFinite,
    Infeasible,
    BrokenTrace,
}

fn solve<T, const N: usize>(
    scores: &[[T; MASKS]; N],
    budget: usize,
    required_mask: u8,
    add: impl Fn(T, T) -> Result<T, Error>,
) -> Result<Plan<T, N>, Error>
where
    T: Copy + PartialOrd + Default,
{
    if !(1..=ROWS).contains(&N) {
        return Err(Error::BadShape);
    }
    if required_mask >= MASKS as u8 {
        return Err(Error::InvalidMask);
    }
    if budget > N * FULL {
        return Err(Error::InvalidBudget);
    }
    // Reserve mandatory heads for every row first. Every residual capacity
    // has a valid choice, so no finite negative penalty or -inf is needed.
    let base = cost(required_mask);
    let cap = budget.checked_sub(N * base).ok_or(Error::Infeasible)?;
    let mut prev = vec![T::default(); cap + 1];
    let mut next = prev.clone();
    let mut trace = vec![required_mask; N * (cap + 1)];
    for (i, scores) in scores.iter().enumerate() {
        for b in 0..=cap {
            next[b] = add(prev[b], scores[usize::from(required_mask)])?;
        }
        for mask in required_mask + 1..MASKS as u8 {
            if mask & required_mask != required_mask {
                continue;
            }
            let extra = cost(mask) - base;
            for b in extra..=cap {
                let v = add(prev[b - extra], scores[usize::from(mask)])?;
                // Strict > and ascending masks match tiles.py. On exact ties
                // minimize the last row's mask, then the preceding row's, etc.
                if v > next[b] {
                    next[b] = v;
                    trace[i * (cap + 1) + b] = mask;
                }
            }
        }
        std::mem::swap(&mut prev, &mut next);
    }
    let mut masks = [0; N];
    let mut remaining = cap;
    for i in (0..N).rev() {
        let mask = trace[i * (cap + 1) + remaining];
        if mask & required_mask != required_mask {
            return Err(Error::BrokenTrace);
        }
        remaining = remaining
            .checked_sub(cost(mask) - base)
            .ok_or(Error::BrokenTrace)?;
        masks[i] = mask;
    }
    let mut restored = T::default();
    let mut tiles = 0;
    for (row, &mask) in scores.iter().zip(&masks) {
        tiles += cost(mask);
        restored = add(restored, row[usize::from(mask)])?;
    }
    if tiles + remaining != budget || restored != prev[cap] {
        return Err(Error::BrokenTrace);
    }
    Ok(Plan {
        masks,
        value: restored,
        tiles,
    })
}

/// Optimize finite gain scores, rejecting any non-finite intermediate.
pub fn allocate_f64<const N: usize>(
    scores: &[[f64; MASKS]; N],
    budget: usize,
    required_mask: u8,
) -> Result<Plan<f64, N>, Error> {
    if !scores.iter().flatten().all(|x| x.is_finite()) {
        return Err(Error::NonFinite);
    }
    solve(scores, budget, required_mask, |a, b| {
        let c = a + b;
        if c.is_finite() {
            Ok(c)
        } else {
            Err(Error::NonFinite)
        }
    })
}

/// Optimize represented raw signed Q24 scores without a float round trip.
/// A sum of at most 16 i64 inputs fits i128. Result retains the same scale.
pub fn allocate_q24<const N: usize>(
    scores: &[[i64; MASKS]; N],
    budget: usize,
    required_mask: u8,
) -> Result<Plan<i128, N>, Error> {
    if !(1..=ROWS).contains(&N) {
        return Err(Error::BadShape);
    }
    let wide = std::array::from_fn::<_, N, _>(|i| scores[i].map(i128::from));
    solve(&wide, budget, required_mask, |a, b| Ok(a + b))
}

fn parse<T: FromStr>(value: Option<&str>) -> Result<T, Error> {
    value.and_then(|s| s.parse().ok()).ok_or(Error::BadShape)
}

fn table<T: Copy + Default + FromStr>(
    mut row: std::str::SplitWhitespace<'_>,
) -> Result<[[T; MASKS]; ROWS], Error> {
    let mut array = [[T::default(); MASKS]; ROWS];
    for x in array.iter_mut().flatten() {
        *x = parse(row.next())?;
    }
    if row.next().is_some() {
        return Err(Error::BadShape);
    }
    Ok(array)
}

fn request(text: &str) -> Result<String, Error> {
    let mut row = text.split_whitespace();
    let kind = row.next().ok_or(Error::BadShape)?;
    let budget = parse(row.next())?;
    let required_mask = parse(row.next())?;
    let (value, tiles, masks) = match kind {
        "F" => {
            let p = allocate_f64(&table(row)?, budget, required_mask)?;
            (format!("{:.17e}", p.value), p.tiles, p.masks)
        }
        "Q" => {
            let p = allocate_q24(&table(row)?, budget, required_mask)?;
            (p.value.to_string(), p.tiles, p.masks)
        }
        _ => return Err(Error::BadShape),
    };
    let ids = masks.map(|x| x.to_string()).join(" ");
    Ok(format!("{kind} {value} {tiles} {ids}"))
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::BufWriter::new(io::stdout().lock());
    loop {
        let mut line = String::new();
        let n = input.by_ref().take(32769).read_line(&mut line)?;
        if n == 0 {
            break;
        }
        if n > 32768 {
            return Err(io::Error::other("oversized input"));
        }
        match request(&line) {
            Ok(result) => writeln!(output, "{result}")?,
            Err(error) => writeln!(output, "ERR {error:?}")?,
        }
        output.flush()?;
    }
    Ok(())
}

#[cfg(test)]
#[path = "batch_tiles_tests.rs"]
mod tests;
