//! Two decision-preserving, experimental combinations of ten calibrated scores.
//! Both inputs must refer to the same authorized feature row and label order.
pub type Scores = [f64; 10];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ScoreError {
    NonFinite,
    Range,
    Resolution,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Adjusted {
    pub scores: Scores,
    pub winner: usize,
}

pub const MARGIN: f64 = 1.0 / 4096.0;

fn winner(scores: &Scores) -> Result<usize, ScoreError> {
    let mut best = 0;
    for (i, &x) in scores.iter().enumerate() {
        if !x.is_finite() {
            return Err(ScoreError::NonFinite);
        }
        if x.abs() > f64::from(f32::MAX) {
            return Err(ScoreError::Range);
        }
        if x > scores[best] {
            best = i;
        }
    }
    Ok(best)
}

/// Return the candidate when the winning index agrees. Otherwise retain the parent.
pub fn agreement(parent: Scores, candidate: Scores) -> Result<Adjusted, ScoreError> {
    let p = winner(&parent)?;
    let scores = if winner(&candidate)? == p {
        candidate
    } else {
        parent
    };
    Ok(Adjusted { scores, winner: p })
}

/// Approximate the Euclidean projection in binary64. Require a strict rounded winner.
/// A caller needing an exact real margin must check the numerical representation separately.
pub fn project(parent: Scores, candidate: Scores) -> Result<Adjusted, ScoreError> {
    let p = winner(&parent)?;
    winner(&candidate)?;
    let mut competitors = [0.0; 9];
    competitors[..p].copy_from_slice(&candidate[..p]);
    competitors[p..].copy_from_slice(&candidate[p + 1..]);
    competitors.sort_unstable_by(|a, b| b.total_cmp(a));
    let mut sum = candidate[p] - MARGIN;
    let mut count = 1_u32;
    for x in competitors {
        if x * f64::from(count) <= sum {
            break;
        }
        sum += x;
        count += 1;
    }
    let mut scores = candidate;
    if count > 1 {
        let level = sum / f64::from(count);
        for (j, score) in scores.iter_mut().enumerate() {
            if j == p {
                *score = level + MARGIN;
            } else if *score > level {
                *score = level;
            }
        }
    }
    if scores
        .iter()
        .enumerate()
        .any(|(j, &z)| j != p && z >= scores[p])
    {
        return Err(ScoreError::Resolution);
    }
    Ok(Adjusted { scores, winner: p })
}

#[cfg(test)]
#[path = "decision_tests.rs"]
mod tests;
