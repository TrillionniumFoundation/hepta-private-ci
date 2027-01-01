// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Compile three F32 affine readouts into existing projection/head/center words.
//! This module performs no floating arithmetic, inference, fitting, or IO.
pub const INPUT: usize = 692;
pub const HIDDEN: usize = 64;
pub const VIEWS: usize = 3;
pub const OUTPUT: usize = 16;
pub const TARGET_WORDS: usize = VIEWS * OUTPUT * INPUT;
pub const BIAS_WORDS: usize = VIEWS * OUTPUT;
pub const PROJECTION_WORDS: usize = INPUT * HIDDEN;
pub const HEAD_WORDS: usize = VIEWS * OUTPUT * HIDDEN;
pub const CENTER_WORDS: usize = VIEWS * HIDDEN;
pub const TOTAL_WORDS: usize = PROJECTION_WORDS + HEAD_WORDS + CENTER_WORDS;
const SIGN: u32 = 1 << 31;
const ONE: u32 = 0x3f800000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Shape,
    NonFinite,
}

fn admit(words: &[u32], count: usize) -> Result<(), Error> {
    if words.len() != count {
        return Err(Error::Shape);
    }
    if words.iter().any(|w| w & 0x7f800000 == 0x7f800000) {
        return Err(Error::NonFinite);
    }
    Ok(())
}

/// Arrays are row-major P[692,64], W[3,16,64], c[3,64].
/// These are only the editable buffers, not an authenticated full checkpoint.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Buffers {
    projection: Vec<u32>,
    heads: Vec<u32>,
    centers: Vec<u32>,
}
impl Buffers {
    pub fn projection(&self) -> &[u32] {
        &self.projection
    }
    pub fn heads(&self) -> &[u32] {
        &self.heads
    }
    pub fn centers(&self) -> &[u32] {
        &self.centers
    }
    /// Copy existing buffers exactly, including signed zero; no re-factorization.
    /// A complete checkpoint KEEP requires the external owner to copy every
    /// other tensor and metadata byte as well.
    pub fn keep(p: &[u32], w: &[u32], c: &[u32]) -> Result<Self, Error> {
        admit(p, PROJECTION_WORDS)?;
        admit(w, HEAD_WORDS)?;
        admit(c, CENTER_WORDS)?;
        Ok(Self {
            projection: p.to_vec(),
            heads: w.to_vec(),
            centers: c.to_vec(),
        })
    }
}

/// A[j,k,i] and a[j,k] describe z_j = A_j u + a_j in exact real arithmetic.
/// Every target word must be finite F32. Targets are copied without rounding.
/// Projection lanes for all three views are computed for every input view by
/// the original model. A controller must separately admit all intermediate
/// values and qualify its actual matrix primitives; finite weights alone do
/// not imply finite or bit-identical inference.
pub fn compile_affine(a_matrix: &[u32], a_bias: &[u32]) -> Result<Buffers, Error> {
    admit(a_matrix, TARGET_WORDS)?;
    admit(a_bias, BIAS_WORDS)?;
    let mut projection = vec![0u32; PROJECTION_WORDS];
    let mut heads = vec![0u32; HEAD_WORDS];
    let mut centers = vec![0u32; CENTER_WORDS];
    for j in 0..VIEWS {
        for k in 0..OUTPUT {
            let lane = j * OUTPUT + k;
            for i in 0..INPUT {
                projection[i * HIDDEN + lane] = a_matrix[(j * OUTPUT + k) * INPUT + i];
            }
            heads[(j * OUTPUT + k) * HIDDEN + lane] = ONE;
            centers[j * HIDDEN + lane] = a_bias[j * OUTPUT + k] ^ SIGN;
        }
    }
    Ok(Buffers {
        projection,
        heads,
        centers,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn keep_is_word_copy_and_inputs_are_not_modified() {
        let mut p = vec![0u32; PROJECTION_WORDS];
        let mut w = vec![0u32; HEAD_WORDS];
        let mut c = vec![0u32; CENTER_WORDS];
        p[0] = SIGN;
        p[1] = 1;
        w[1] = 0xff7fffff;
        c[2] = SIGN | 1;
        let before = (p.clone(), w.clone(), c.clone());
        let result = Buffers::keep(&p, &w, &c).unwrap();
        assert_eq!(result.projection(), p);
        assert_eq!(result.heads(), w);
        assert_eq!(result.centers(), c);
        assert_eq!((p, w, c), before);
    }
    #[test]
    fn zero_target_nonzero_bias_has_full_rank_selector() {
        let a = vec![0u32; TARGET_WORDS];
        let mut bias = vec![0u32; BIAS_WORDS];
        bias[0] = ONE;
        bias[16] = SIGN | ONE;
        bias[32] = SIGN;
        let result = compile_affine(&a, &bias).unwrap();
        assert!(result.projection().iter().all(|v| *v == 0));
        assert_eq!(result.centers()[0], SIGN | ONE);
        assert_eq!(result.centers()[64 + 16], ONE);
        assert_eq!(result.centers()[128 + 32], 0);
        for j in 0..VIEWS {
            for k in 0..OUTPUT {
                let row = &result.heads()[(j * OUTPUT + k) * HIDDEN..(j * OUTPUT + k + 1) * HIDDEN];
                assert_eq!(row.iter().filter(|v| **v == ONE).count(), 1);
                assert_eq!(row[j * OUTPUT + k], ONE);
            }
        }
    }
    #[test]
    fn shape_and_nonfinite_refuse_before_materialization() {
        let mut a = vec![0u32; TARGET_WORDS];
        let mut b = vec![0u32; BIAS_WORDS];
        assert_eq!(
            compile_affine(&a[..TARGET_WORDS - 1], &b),
            Err(Error::Shape)
        );
        a[19] = 0x7f800000;
        assert_eq!(compile_affine(&a, &b), Err(Error::NonFinite));
        a[19] = 0;
        b[47] = 0xffc00001;
        assert_eq!(compile_affine(&a, &b), Err(Error::NonFinite));
    }
}
