//! Registered numeric input data, not source admission or an inference grant.

use std::sync::Arc;

use codex_hepta_types::ContractRegistryV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::NumericConversionReceiptV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::NumericSignalSchemaV1;
use codex_hepta_types::NumericSignalV1;
use codex_hepta_types::RegistryDefinitionV1;
use codex_hepta_types::RegistryKindV1;
use codex_hepta_types::SignalUnitV1;
use codex_hepta_types::StableId;
use codex_hepta_types::rescale_signal_registered;

use super::HcsnNumericIngressErrorV1;
use crate::CellStepInputV1;

const TAG: &[u8; 8] = b"HNR32001";
pub const HCSN_NUMERIC32_EVENT_BYTES_V1: usize = 8 + 32 + 32 + 1 + 32 * 8 + 32;

/// One exact registry generation and the registered normalized input schema.
/// Registry authentication, freshness, source provenance and leases remain
/// obligations of the existing product owners. This type grants none of them.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnNumeric32ProfileV1 {
    registry: Arc<ContractRegistryV1>,
    target: NumericSignalSchemaV1,
    identity: Digest32,
    encoder: Digest32,
}

impl HcsnNumeric32ProfileV1 {
    /// Data proposed for a registry entry. Calling this does not register or
    /// authenticate it in any global/authoritative production schema registry.
    pub fn schema_definition(
        normalization: Digest32,
    ) -> Result<RegistryDefinitionV1, HcsnNumericIngressErrorV1> {
        if normalization.is_zero() {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        let id = StableId::new("schema:hcsn-leased-registered-numeric32-v1")
            .map_err(|_| HcsnNumericIngressErrorV1::ProfileMismatch)?;
        RegistryDefinitionV1::new(
            RegistryKindV1::Schema,
            id,
            /*version*/ 1,
            &format!(
                "profile=signed-q24-nearest-ties-even-v1;unit=dimensionless;shape=[32];range=[-16777216,16777216];normalization={normalization};overflow=reject;codec=HNR32001"
            ),
        )
        .map_err(|_| HcsnNumericIngressErrorV1::ProfileMismatch)
    }

    pub fn bind(
        registry: Arc<ContractRegistryV1>,
        normalization: Digest32,
    ) -> Result<Self, HcsnNumericIngressErrorV1> {
        let schema = Self::schema_definition(normalization)?;
        if registry.resolve(RegistryKindV1::Schema, schema.id(), schema.version()) != Some(&schema)
        {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        let target = signal_schema(NumericProfileV1::SignedQ24NearestTiesEven, normalization);
        target.validate_with_registry(&registry)?;
        let registry_digest = registry
            .registry_digest()
            .map_err(|_| HcsnNumericIngressErrorV1::ProfileMismatch)?;
        let identity = Digest32::of_parts(&[
            b"hepta.hcsn.registered-numeric32.profile.v1\0",
            registry_digest.as_array(),
            schema.digest().as_array(),
        ]);
        let encoder = Digest32::of_parts(&[
            b"hepta.hcsn.registered-numeric32.encoder.v1\0",
            identity.as_array(),
            b"HNR32001;profile32;source-fact32;source-profile-u8;32xi64be;conversion32;no-truncation;registered-rescale-nearest-even",
        ]);
        Ok(Self {
            registry,
            target,
            identity,
            encoder,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.identity
    }
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder
    }
    pub fn target_schema(&self) -> &NumericSignalSchemaV1 {
        &self.target
    }

    /// Preserve the original operation, scope, source frontier and clocks.
    /// An empty observation is required so no supplied bytes are silently lost.
    /// The source fact digest is a bound reference, not proof of authenticity.
    pub fn bind_input(
        &self,
        mut input: CellStepInputV1,
        source: &NumericSignalV1,
        source_fact: Digest32,
    ) -> Result<HcsnNumeric32BoundInputV1, HcsnNumericIngressErrorV1> {
        if !input.observation.is_empty()
            || source_fact.is_zero()
            || input.scope.principal_digest.is_zero()
            || input.source_frontier.is_zero()
            || input.objective_digest.is_zero()
            || input.ndu_snapshot_digest.is_zero()
            || input.monotonic_micros == 0
            || input.deadline_micros <= input.monotonic_micros
            || input.candidates.is_empty()
            || input.candidates.len() > 256
        {
            return Err(HcsnNumericIngressErrorV1::InvalidEvent);
        }
        let (_, conversion) = self.convert(source)?;
        let mut bytes = Vec::with_capacity(HCSN_NUMERIC32_EVENT_BYTES_V1);
        bytes.extend_from_slice(TAG);
        bytes.extend_from_slice(self.identity.as_array());
        bytes.extend_from_slice(source_fact.as_array());
        bytes.push(profile_tag(source.schema.profile));
        for value in &source.values {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(conversion.evidence_digest.as_array());
        input.observation = bytes;
        Ok(HcsnNumeric32BoundInputV1 {
            input,
            profile: self.identity,
            source_fact,
            conversion,
        })
    }

    fn convert(
        &self,
        source: &NumericSignalV1,
    ) -> Result<(NumericSignalV1, NumericConversionReceiptV1), HcsnNumericIngressErrorV1> {
        // Check bounds before the existing converter allocates its output.
        if source.values.len() != 32
            || source.schema
                != signal_schema(source.schema.profile, self.target.normalization_digest)
        {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        Ok(rescale_signal_registered(
            source,
            &self.target,
            &self.registry,
        )?)
    }

    pub(super) fn decode(
        &self,
        bytes: &[u8],
    ) -> Result<DecodedNumeric32, HcsnNumericIngressErrorV1> {
        // Reject size/profile before any value-vector allocation.
        if bytes.len() != HCSN_NUMERIC32_EVENT_BYTES_V1
            || &bytes[..8] != TAG
            || &bytes[8..40] != self.identity.as_array()
            || bytes[40..72].iter().all(|byte| *byte == 0)
        {
            return Err(HcsnNumericIngressErrorV1::InvalidEvent);
        }
        let profile = match bytes[72] {
            0 => NumericProfileV1::HnmfPpmTowardZero,
            1 => NumericProfileV1::SignedQ24NearestTiesEven,
            2 => NumericProfileV1::SignedQ32NearestTiesEven,
            _ => return Err(HcsnNumericIngressErrorV1::ProfileMismatch),
        };
        let mut source_fact = [0; 32];
        source_fact.copy_from_slice(&bytes[40..72]);
        let values = bytes[73..329]
            .chunks_exact(8)
            .map(|chunk| {
                let mut word = [0; 8];
                word.copy_from_slice(chunk);
                i64::from_be_bytes(word)
            })
            .collect();
        let (signal, conversion) = self.convert(&NumericSignalV1 {
            schema: signal_schema(profile, self.target.normalization_digest),
            values,
        })?;
        if &bytes[329..361] != conversion.evidence_digest.as_array() {
            return Err(HcsnNumericIngressErrorV1::InvalidEvent);
        }
        Ok(DecodedNumeric32 {
            signal,
            conversion,
            source_fact: Digest32::from_array(source_fact),
        })
    }
}

/// Immutable event data retained by its source owner for exact recovery.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnNumeric32BoundInputV1 {
    pub(super) input: CellStepInputV1,
    pub(super) profile: Digest32,
    pub(super) source_fact: Digest32,
    pub(super) conversion: NumericConversionReceiptV1,
}

impl HcsnNumeric32BoundInputV1 {
    pub fn input(&self) -> &CellStepInputV1 {
        &self.input
    }
    pub fn conversion(&self) -> &NumericConversionReceiptV1 {
        &self.conversion
    }
    pub fn source_fact(&self) -> Digest32 {
        self.source_fact
    }
}

pub(super) struct DecodedNumeric32 {
    pub(super) signal: NumericSignalV1,
    pub(super) conversion: NumericConversionReceiptV1,
    pub(super) source_fact: Digest32,
}

fn signal_schema(profile: NumericProfileV1, normalization: Digest32) -> NumericSignalSchemaV1 {
    let bound = profile.scale() as i64;
    NumericSignalSchemaV1 {
        profile,
        unit: SignalUnitV1::Dimensionless,
        shape: vec![32],
        minimum_raw: -bound,
        maximum_raw: bound,
        normalization_digest: normalization,
    }
}

fn profile_tag(profile: NumericProfileV1) -> u8 {
    match profile {
        NumericProfileV1::HnmfPpmTowardZero => 0,
        NumericProfileV1::SignedQ24NearestTiesEven => 1,
        NumericProfileV1::SignedQ32NearestTiesEven => 2,
    }
}
