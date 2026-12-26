//! Bounded parameter families for non-BP HCSN research candidates.
//!
//! These are parameter blocks, not complete neuron models. The host pins the
//! frozen feature, dynamics (including reset/clock/boundary) and normalization
//! contracts. A digest match does not establish that those contracts are true.

use codex_hepta_types::Digest32;

const PAYLOAD_MAGIC: &[u8] = b"HCSNPB02";
const CONTRACT_DOMAIN: &[u8] = b"hepta.hcsn.parameter-contract.v2.f64-be.row-major-fma\0";
const CONTRACT_BYTES: usize = 1 + 8 + 3 * 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnParameterFamilyV2 {
    /// Linear drift in independent, fixed-boundary first-passage episodes.
    FixedFirstPassageDrift,
    /// A linear readout. Constraints apply only to the separately bound support.
    ProtectedLinearReadout,
}

impl HcsnParameterFamilyV2 {
    pub(crate) const fn tag(self) -> u8 {
        match self {
            Self::FixedFirstPassageDrift => 0,
            Self::ProtectedLinearReadout => 1,
        }
    }
}

/// Supplied by the admitting host and by the consuming model, not the worker.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnParameterContractV2 {
    pub family: HcsnParameterFamilyV2,
    pub input_width: u32,
    pub output_width: u32,
    pub feature_digest: Digest32,
    pub dynamics_digest: Digest32,
    pub normalization_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnParameterErrorV2 {
    InvalidContract,
    PayloadMismatch,
    InvalidInput,
    NonFiniteOutput,
}

impl std::fmt::Display for HcsnParameterErrorV2 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HcsnParameterErrorV2 {}

impl HcsnParameterContractV2 {
    pub(crate) fn parameter_count(&self) -> Result<usize, HcsnParameterErrorV2> {
        let output_valid = match self.family {
            HcsnParameterFamilyV2::FixedFirstPassageDrift => self.output_width == 1,
            HcsnParameterFamilyV2::ProtectedLinearReadout => (2..=256).contains(&self.output_width),
        };
        if !(1..=4096).contains(&self.input_width)
            || !output_valid
            || [
                self.feature_digest,
                self.dynamics_digest,
                self.normalization_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(HcsnParameterErrorV2::InvalidContract);
        }
        Ok(self.input_width as usize * self.output_width as usize)
    }

    /// Stable wire identity; semantic agreement remains a host obligation.
    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = CONTRACT_DOMAIN.to_vec();
        self.append_to(&mut bytes);
        Digest32::of_bytes(&bytes)
    }

    #[must_use]
    pub fn schema_digest() -> Digest32 {
        Digest32::of_bytes(b"hepta.hcsn.parameter-block.v2")
    }

    pub(crate) fn encoded_size(&self) -> Result<usize, HcsnParameterErrorV2> {
        Ok(PAYLOAD_MAGIC.len() + CONTRACT_BYTES + self.parameter_count()? * 8)
    }

    fn append_to(&self, bytes: &mut Vec<u8>) {
        bytes.push(self.family.tag());
        bytes.extend_from_slice(&self.input_width.to_be_bytes());
        bytes.extend_from_slice(&self.output_width.to_be_bytes());
        for value in [
            self.feature_digest,
            self.dynamics_digest,
            self.normalization_digest,
        ] {
            bytes.extend_from_slice(value.as_array());
        }
    }
}

/// Encode input-major/output-minor finite f64 coefficients, without bias.
/// A bias, if wanted, is an explicitly pinned constant feature.
pub fn encode_hcsn_parameters_v2(
    contract: HcsnParameterContractV2,
    coefficients: &[f64],
) -> Result<Vec<u8>, HcsnParameterErrorV2> {
    if coefficients.len() != contract.parameter_count()?
        || coefficients.iter().any(|value| !value.is_finite())
    {
        return Err(HcsnParameterErrorV2::PayloadMismatch);
    }
    let mut bytes = Vec::with_capacity(contract.encoded_size()?);
    bytes.extend_from_slice(PAYLOAD_MAGIC);
    contract.append_to(&mut bytes);
    for value in coefficients {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(bytes)
}

#[derive(Debug)]
pub(crate) struct HcsnParameterBlockV2 {
    contract: HcsnParameterContractV2,
    coefficients: Vec<f64>,
}

impl HcsnParameterBlockV2 {
    pub(crate) fn decode(
        bytes: &[u8],
        expected: HcsnParameterContractV2,
    ) -> Result<Self, HcsnParameterErrorV2> {
        if bytes.len() != expected.encoded_size()? {
            return Err(HcsnParameterErrorV2::PayloadMismatch);
        }
        let mut header = PAYLOAD_MAGIC.to_vec();
        expected.append_to(&mut header);
        if !bytes.starts_with(&header) {
            return Err(HcsnParameterErrorV2::PayloadMismatch);
        }
        let coefficients = bytes[header.len()..]
            .chunks_exact(8)
            .map(|chunk| {
                let value = f64::from_be_bytes(
                    chunk
                        .try_into()
                        .map_err(|_| HcsnParameterErrorV2::PayloadMismatch)?,
                );
                if !value.is_finite() {
                    return Err(HcsnParameterErrorV2::PayloadMismatch);
                }
                Ok(value)
            })
            .collect::<Result<Vec<_>, _>>()?;
        Ok(Self {
            contract: expected,
            coefficients,
        })
    }

    pub(crate) fn evaluate(&self, features: &[f64]) -> Result<Vec<f64>, HcsnParameterErrorV2> {
        if features.len() != self.contract.input_width as usize
            || features.iter().any(|value| !value.is_finite())
        {
            return Err(HcsnParameterErrorV2::InvalidInput);
        }
        let width = self.contract.output_width as usize;
        let mut output = vec![0.0; width];
        for (feature, row) in features.iter().zip(self.coefficients.chunks_exact(width)) {
            for (sum, coefficient) in output.iter_mut().zip(row) {
                *sum = coefficient.mul_add(*feature, *sum);
            }
        }
        if output.iter().any(|value| !value.is_finite()) {
            return Err(HcsnParameterErrorV2::NonFiniteOutput);
        }
        Ok(output)
    }
}
