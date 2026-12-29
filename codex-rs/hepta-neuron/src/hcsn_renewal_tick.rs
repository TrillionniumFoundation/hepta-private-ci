//! Explicit coefficient transport inside the unchanged Cell journal envelope.
//! This proves replay of supplied coefficients, not their derivation from an
//! observation. That derivation remains the authenticated encoder's contract.

use codex_hepta_types::Digest32;

use crate::CellExecutionError;
use crate::CellRepresentationV1;

pub const HCSN_RENEWAL_WIRE_WIDTH_V1: usize = 74;
pub(crate) const Q: i64 = 1 << 24;
const MAGIC: i64 = 0x484353;
pub(crate) const MAX_INTERVAL_MICROS: u64 = 3_600_000_000;

/// V1 uses integer microseconds, nonnegative Q24 coefficients, and state order
/// b[4], ready[4], memory[4][3]. Renewal rows are db,g,rb,da,ra. The transport
/// begins with an explicit magic/version, then config/observation digests and
/// the interval, all as canonical big-endian u16 limbs. Prediction's unused
/// lanes must be zero. No untagged Sparse drive is accepted by this decoder.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnRenewalTickV1 {
    pub config_digest: Digest32,
    pub observation_digest: Digest32,
    pub interval_micros: u64,
    pub renewal_q24: [[i64; 5]; 4],
    pub decay_q24: [i64; 12],
    pub source_q24: [i64; 4],
    pub prediction_q24: [i64; 20],
}

impl HcsnRenewalTickV1 {
    fn validate(&self) -> Result<(), CellExecutionError> {
        if self.config_digest.is_zero()
            || self.observation_digest.is_zero()
            || self.interval_micros > MAX_INTERVAL_MICROS
            || self
                .renewal_q24
                .iter()
                .flatten()
                .chain(&self.decay_q24)
                .chain(&self.source_q24)
                .chain(&self.prediction_q24)
                .any(|value| !(0..=Q).contains(value))
            || self
                .renewal_q24
                .iter()
                .any(|row| row[..3].iter().sum::<i64>() > Q || row[3] + row[4] > Q)
            || (self.interval_micros == 0
                && (self.renewal_q24 != [[Q, 0, 0, Q, 0]; 4] || self.decay_q24 != [Q; 12]))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    pub fn encode(&self) -> Result<CellRepresentationV1, CellExecutionError> {
        self.validate()?;
        let mut drive_q24 = vec![MAGIC, 1];
        let interval = self.interval_micros.to_be_bytes();
        for bytes in [
            self.config_digest.as_array().as_slice(),
            self.observation_digest.as_array().as_slice(),
            &interval,
        ] {
            drive_q24.extend(
                bytes
                    .chunks_exact(2)
                    .map(|pair| i64::from(u16::from_be_bytes([pair[0], pair[1]]))),
            );
        }
        drive_q24.extend(self.renewal_q24.iter().flatten().copied());
        drive_q24.extend(self.decay_q24);
        drive_q24.extend(self.source_q24);
        let mut prediction_q24 = self.prediction_q24.to_vec();
        prediction_q24.resize(HCSN_RENEWAL_WIRE_WIDTH_V1, 0);
        Ok(CellRepresentationV1 {
            drive_q24,
            prediction_q24,
        })
    }

    pub fn decode(encoded: &CellRepresentationV1) -> Result<Self, CellExecutionError> {
        Self::decode_parts(&encoded.drive_q24, &encoded.prediction_q24)
    }

    pub(crate) fn decode_parts(
        drive: &[i64],
        prediction: &[i64],
    ) -> Result<Self, CellExecutionError> {
        if drive.len() != HCSN_RENEWAL_WIRE_WIDTH_V1
            || prediction.len() != HCSN_RENEWAL_WIRE_WIDTH_V1
            || drive[..2] != [MAGIC, 1]
            || prediction[20..].iter().any(|value| *value != 0)
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let mut renewal_q24 = [[0; 5]; 4];
        for (row, values) in renewal_q24.iter_mut().zip(drive[38..58].chunks_exact(5)) {
            row.copy_from_slice(values);
        }
        let mut decay_q24 = [0; 12];
        decay_q24.copy_from_slice(&drive[58..70]);
        let mut source_q24 = [0; 4];
        source_q24.copy_from_slice(&drive[70..]);
        let mut prediction_q24 = [0; 20];
        prediction_q24.copy_from_slice(&prediction[..20]);
        let tick = Self {
            config_digest: Digest32::from_array(decode_limbs(&drive[2..18])?),
            observation_digest: Digest32::from_array(decode_limbs(&drive[18..34])?),
            interval_micros: u64::from_be_bytes(decode_limbs(&drive[34..38])?),
            renewal_q24,
            decay_q24,
            source_q24,
            prediction_q24,
        };
        tick.validate()?;
        Ok(tick)
    }
}

fn decode_limbs<const N: usize>(values: &[i64]) -> Result<[u8; N], CellExecutionError> {
    let mut bytes = [0; N];
    if values.len() * 2 != N {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    for (value, pair) in values.iter().zip(bytes.chunks_exact_mut(2)) {
        let limb =
            u16::try_from(*value).map_err(|_| CellExecutionError::StateTransitionRejected)?;
        pair.copy_from_slice(&limb.to_be_bytes());
    }
    Ok(bytes)
}
