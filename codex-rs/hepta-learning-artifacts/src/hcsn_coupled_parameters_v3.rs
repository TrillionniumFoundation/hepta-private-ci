//! Fixed persistent Call/Put drift coefficients; separate RN64, never V2 FMA.
use codex_hepta_types::Digest32;

use crate::hcsn_rn64_v3;
use crate::hcsn_rn64_v3::Rn64Error;

const MAGIC: &[u8] = b"HCSNCP03";
const DOMAIN: &[u8] = b"hepta.hcsn.persistent-call-put-drift5.v3.rn64-ordered-dot53\0";
const MAGNITUDE: u64 = !(1 << 63);
pub(crate) const PAYLOAD_BYTES: usize = 8 + 3 * 32 + 5 * 8;

/// The feature order is [1, u1, u2, -Call(x), -Put(x)]. Reset, persistent
/// windows, fields, grid and coefficient bounds belong to the pinned dynamics.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnCoupledContractV3 {
    pub feature_digest: Digest32,
    pub dynamics_digest: Digest32,
    pub normalization_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnCoupledParameterErrorV3 {
    InvalidContract,
    PayloadMismatch,
    InvalidInput,
    NumericOverflow,
    DriftOutOfRange,
}

impl std::fmt::Display for HcsnCoupledParameterErrorV3 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HcsnCoupledParameterErrorV3 {}

impl HcsnCoupledContractV3 {
    pub(crate) fn validate(self) -> Result<(), HcsnCoupledParameterErrorV3> {
        if [
            self.feature_digest,
            self.dynamics_digest,
            self.normalization_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
        {
            return Err(HcsnCoupledParameterErrorV3::InvalidContract);
        }
        Ok(())
    }

    fn append(self, bytes: &mut Vec<u8>) {
        for digest in [
            self.feature_digest,
            self.dynamics_digest,
            self.normalization_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
    }

    #[must_use]
    pub fn digest(self) -> Digest32 {
        let mut bytes = DOMAIN.to_vec();
        self.append(&mut bytes);
        Digest32::of_bytes(&bytes)
    }

    #[must_use]
    pub fn schema_digest() -> Digest32 {
        Digest32::of_bytes(b"hepta.hcsn.persistent-call-put-parameter-block.v3")
    }
}

fn coefficients_valid(words: &[u64; 5]) -> bool {
    if words.iter().any(|&word| !hcsn_rn64_v3::finite(word)) {
        return false;
    }
    let nonnegative = |word: u64| word >> 63 == 0 || word & MAGNITUDE == 0;
    nonnegative(words[0])
        && words[0] & MAGNITUDE <= 0.8_f64.to_bits()
        && words[1] & MAGNITUDE <= 0.5_f64.to_bits()
        && words[2] & MAGNITUDE <= 0.5_f64.to_bits()
        && words[3..]
            .iter()
            .all(|&word| nonnegative(word) && word & MAGNITUDE <= 1.0_f64.to_bits())
}

/// Encode the bounded five coefficients in big-endian binary64 words.
pub fn encode_hcsn_coupled_parameters_v3(
    contract: HcsnCoupledContractV3,
    coefficients: [f64; 5],
) -> Result<Vec<u8>, HcsnCoupledParameterErrorV3> {
    contract.validate()?;
    let words = coefficients.map(f64::to_bits);
    if !coefficients_valid(&words) {
        return Err(HcsnCoupledParameterErrorV3::PayloadMismatch);
    }
    let mut bytes = MAGIC.to_vec();
    contract.append(&mut bytes);
    for word in words {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    Ok(bytes)
}

#[derive(Debug)]
pub(crate) struct HcsnCoupledBlockV3 {
    coefficients: [u64; 5],
}

impl HcsnCoupledBlockV3 {
    pub(crate) fn decode(
        bytes: &[u8],
        expected: HcsnCoupledContractV3,
    ) -> Result<Self, HcsnCoupledParameterErrorV3> {
        expected.validate()?;
        let mut header = MAGIC.to_vec();
        expected.append(&mut header);
        if bytes.len() != PAYLOAD_BYTES || !bytes.starts_with(&header) {
            return Err(HcsnCoupledParameterErrorV3::PayloadMismatch);
        }
        let mut coefficients = [0; 5];
        for (destination, chunk) in coefficients
            .iter_mut()
            .zip(bytes[header.len()..].chunks_exact(8))
        {
            *destination = u64::from_be_bytes(
                chunk
                    .try_into()
                    .map_err(|_| HcsnCoupledParameterErrorV3::PayloadMismatch)?,
            );
        }
        if !coefficients_valid(&coefficients) {
            return Err(HcsnCoupledParameterErrorV3::PayloadMismatch);
        }
        Ok(Self { coefficients })
    }

    pub(crate) fn evaluate(&self, features: &[f64]) -> Result<f64, HcsnCoupledParameterErrorV3> {
        if features.len() != 5 {
            return Err(HcsnCoupledParameterErrorV3::InvalidInput);
        }
        let mut fields = [0; 53];
        for (destination, &feature) in fields.iter_mut().zip(features) {
            *destination = feature.to_bits();
        }
        if fields[..5].iter().any(|&word| !hcsn_rn64_v3::finite(word))
            || fields[0] != 1.0_f64.to_bits()
            || fields[1] & MAGNITUDE > 0.35_f64.to_bits()
            || fields[2] & MAGNITUDE > 0.35_f64.to_bits()
            || fields[3..5]
                .iter()
                .any(|&word| word >> 63 == 0 && word & MAGNITUDE != 0)
        {
            return Err(HcsnCoupledParameterErrorV3::InvalidInput);
        }
        let mut coefficients = [0; 53];
        coefficients[..5].copy_from_slice(&self.coefficients);
        let word = hcsn_rn64_v3::dot53(&fields, &coefficients).map_err(|error| match error {
            Rn64Error::InvalidInput => HcsnCoupledParameterErrorV3::InvalidInput,
            Rn64Error::Overflow => HcsnCoupledParameterErrorV3::NumericOverflow,
        })?;
        if word & MAGNITUDE > 2.0_f64.to_bits() {
            return Err(HcsnCoupledParameterErrorV3::DriftOutOfRange);
        }
        Ok(f64::from_bits(word))
    }
}
