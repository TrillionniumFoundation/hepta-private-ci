//! Complete structural validation for the unchanged scalar eight-slot state.
//! A well-formed state alone does not establish its history or sensitivity.
use super::CELL_VERSION_TRACE_STATE_BYTES_V1;
use super::CellVersionTraceErrorV1;
use super::Q;
use super::STATE_DOMAIN;
use super::digest;
use super::put;
use super::word;
use codex_hepta_types::Digest32;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellVersionTraceStateV1 {
    pub(super) bytes: [u8; CELL_VERSION_TRACE_STATE_BYTES_V1],
}
impl CellVersionTraceStateV1 {
    pub fn genesis() -> Self {
        let mut bytes = [0; CELL_VERSION_TRACE_STATE_BYTES_V1];
        bytes[..8].copy_from_slice(b"HPLVTS01");
        put(&mut bytes, 1, 1);
        put(&mut bytes, 2, 1);
        Self { bytes }
    }

    /// Reopens bounded numerical state, not provenance or dispatch permission.
    pub fn decode(raw: &[u8]) -> Result<Self, CellVersionTraceErrorV1> {
        if raw.len() != CELL_VERSION_TRACE_STATE_BYTES_V1 {
            return Err(CellVersionTraceErrorV1::InvalidState);
        }
        let mut bytes = [0; CELL_VERSION_TRACE_STATE_BYTES_V1];
        bytes.copy_from_slice(raw);
        let state = Self { bytes };
        state.validate()?;
        Ok(state)
    }

    pub fn as_bytes(&self) -> &[u8; CELL_VERSION_TRACE_STATE_BYTES_V1] {
        &self.bytes
    }
    pub fn state_digest(&self) -> Digest32 {
        digest(STATE_DOMAIN, &self.bytes)
    }
    pub fn tick(&self) -> u64 {
        word(&self.bytes, 3)
    }
    pub fn revision(&self) -> u64 {
        word(&self.bytes, 4)
    }
    pub fn current_version(&self) -> u64 {
        word(&self.bytes, 5)
    }
    pub fn eligibility_q24(&self) -> [i64; 8] {
        std::array::from_fn(|j| word(&self.bytes, 13 + 8 * j) as i64)
    }

    pub(super) fn words(&self) -> [u64; 72] {
        std::array::from_fn(|i| word(&self.bytes, i))
    }
    fn validate(&self) -> Result<(), CellVersionTraceErrorV1> {
        let s = self.words();
        if &self.bytes[..8] != b"HPLVTS01" || s[1] != 1 || s[2] != 1 {
            return Err(CellVersionTraceErrorV1::InvalidState);
        }
        let (t, revision, v, kept, total) = (s[3], s[4], s[5], s[6], s[7]);
        if t > 128 || revision > 136 || v > 8 || kept > 7 || total > 7 {
            return Err(CellVersionTraceErrorV1::InvalidState);
        }
        // Admit scalar ranges before any dependent subtraction or cast.
        for row in s[8..].chunks_exact(8) {
            if row[0] > 8
                || row[1] > 128
                || row[3] > 128
                || row[4] > 16
                || row[6] > 2
                || row[7] != 0
                || (row[2] > 128 && row[2] != u64::MAX)
                || !(-Q - 2..=Q + 2).contains(&(row[5] as i64))
            {
                return Err(CellVersionTraceErrorV1::InvalidState);
            }
        }
        if v == 0 {
            return if s[3..].iter().all(|x| *x == 0) {
                Ok(())
            } else {
                Err(CellVersionTraceErrorV1::InvalidState)
            };
        }
        if kept != v - 1
            || total != v - 1
            || revision != v + t
            || s[8..].chunks_exact(8).map(|r| r[4]).sum::<u64>() != t
        {
            return Err(CellVersionTraceErrorV1::InvalidState);
        }
        for j in 0..8 {
            let row = &s[8 + 8 * j..16 + 8 * j];
            if j >= v as usize {
                if row.iter().any(|x| *x != 0) {
                    return Err(CellVersionTraceErrorV1::InvalidState);
                }
                continue;
            }
            let (version, birth, retire, age, count, e, kind) =
                (row[0], row[1], row[2], row[3], row[4], row[5], row[6]);
            if version != v - j as u64 || (version == 1 && birth != 0) {
                return Err(CellVersionTraceErrorV1::InvalidState);
            }
            if j == 0 {
                if kind != 1
                    || retire != u64::MAX
                    || age != 0
                    || birth > t
                    || count != t - birth
                    || (count == 0 && e != 0)
                {
                    return Err(CellVersionTraceErrorV1::InvalidState);
                }
            } else if kind != 2
                || birth > retire
                || retire > t
                || count == 0
                || count != retire - birth
                || age != t - retire
                || s[9 + 8 * (j - 1)] != retire
            {
                return Err(CellVersionTraceErrorV1::InvalidState);
            }
        }
        Ok(())
    }
}
