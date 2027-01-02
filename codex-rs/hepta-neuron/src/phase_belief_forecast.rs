//! Horizon-only shadow differentiation. The unchanged strict clone validator
//! checks a private projection; the outer payload binds the actual children.
//! No projected child is opened or executed.

use super::warm_clone::CellPhaseCloneGenesisV1;
use super::warm_clone::DecodedPhaseClone;
use super::warm_clone::Kernel;
use super::*;
use crate::CellDefinitionV1;
use crate::CellJournalPartitionV1;
use crate::CellPhaseCloneReceiptV1;
use crate::CellWitnessedCheckpointV1;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_u64;
use codex_hepta_types::StableId;

type Spec = CellJournalPartitionV1<Kernel>;
const DOMAIN: &[u8] = b"\x06HPTAPF01";

/// Source-owned state and exact forecast definitions; no snapshot importer.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPhaseForecastGenesisV1 {
    pub(crate) source: Spec,
    pub(crate) targets: Vec<Spec>,
    pub(crate) payload: Vec<u8>,
}

/// Actual readout lineage without adoption, parent cutover or effect rights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPhaseForecastReceiptV1 {
    pub lineage: CellPhaseCloneReceiptV1,
    pub filter_digest: Digest32,
    pub horizons_micros: [u64; 2],
    pub objective_digests: [Digest32; 2],
}

pub(crate) struct DecodedPhaseForecast {
    pub(crate) lineage: DecodedPhaseClone,
    pub(crate) filter_digest: Digest32,
    pub(crate) horizons_micros: [u64; 2],
    pub(crate) objective_digests: [Digest32; 2],
}

impl PhaseBeliefConfigV1 {
    /// Phase 0/1 versus 2/3 at observation time plus the configured microsecond
    /// horizon, in complementary Q24 units. This is not calibration evidence.
    pub fn forecast_objective_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.phase-forecast.sign-at-t-plus-horizon-us.q24.v1".to_vec();
        put_u64(&mut bytes, self.numeric.forecast_horizon_micros);
        Digest32::of_bytes(&bytes)
    }
}

impl CellPhaseForecastGenesisV1 {
    pub fn identity(&self) -> Digest32 {
        Digest32::of_bytes(&self.payload)
    }

    fn filter_digest(&self) -> Digest32 {
        let def = &self.source.definition;
        let native = def.native.kernel();
        let mut bytes = b"hepta.phase-forecast.poisson32-filter.v1".to_vec();
        #[cfg(feature = "hia-native")]
        if let super::NumericalBackend::HiaP32B3 { build_seal } = native.numerical_backend {
            bytes = b"hepta.phase-forecast.hia-poisson32-filter.v1".to_vec();
            put_digest(&mut bytes, build_seal);
        }
        bytes.extend_from_slice(&native.numeric.rate_bits.to_be_bytes());
        for sensor in native.numeric.emission_bits {
            for row in sensor {
                for bits in row {
                    bytes.extend_from_slice(&bits.to_be_bytes());
                }
            }
        }
        put_u64(&mut bytes, native.numeric.max_gap_micros);
        for digest in [
            native.runtime_digest,
            native.clock_epoch,
            native.normalization_digest,
            def.state_schema_digest,
            def.runtime.encoder_digest,
            def.runtime.tokenizer_digest,
            def.runtime.preprocessor_digest,
            def.runtime.quantization_digest,
        ] {
            put_digest(&mut bytes, digest);
        }
        Digest32::of_bytes(&bytes)
    }

    pub(crate) fn prepare(
        source: Spec,
        observed: CellWitnessedCheckpointV1<Kernel>,
        operation_id: StableId,
        targets: Vec<Spec>,
    ) -> Result<Self, CellExecutionError> {
        let mut genesis = Self {
            source,
            targets,
            payload: Vec::new(),
        };
        let projected = genesis.projected_targets()?;
        let inner = CellPhaseCloneGenesisV1::prepare(
            genesis.source.clone(),
            observed,
            operation_id,
            projected,
        )?;
        let mut payload = DOMAIN.to_vec();
        put_digest(&mut payload, genesis.filter_digest());
        put_u64(&mut payload, inner.payload.len() as u64);
        payload.extend_from_slice(&inner.payload);
        for target in &genesis.targets {
            put_digest(&mut payload, target.definition.semantic_digest()?);
            let native = target.definition.native.kernel();
            put_u64(&mut payload, native.numeric.forecast_horizon_micros);
            put_digest(&mut payload, native.forecast_objective_digest());
        }
        genesis.payload = payload;
        genesis.validate()?;
        Ok(genesis)
    }

    // Reset only the allowed readout bindings for the old strict validator.
    // All remaining numeric, role, runtime and ownership fields stay checked.
    fn projected_targets(&self) -> Result<Vec<Spec>, CellExecutionError> {
        if self.targets.len() != 2 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let original = &self.source.definition;
        self.targets
            .iter()
            .map(|target| {
                let next = &target.definition;
                next.semantic_digest()?;
                let native = next.native.kernel();
                let objective = native.forecast_objective_digest();
                let mut metrics = original.native.metric_profile().clone();
                metrics.objective_digest = objective;
                if next.native.metric_profile() != &metrics
                    || next.native.role().objective_digest != objective
                {
                    return Err(CellExecutionError::IncompatibleBundle);
                }
                let mut projected_native = native.clone();
                projected_native.numeric.forecast_horizon_micros =
                    original.native.kernel().numeric.forecast_horizon_micros;
                projected_native.model_digest = original.native.kernel().model_digest;
                let mut runtime = next.runtime.clone();
                runtime.weights_digest = projected_native.model_digest;
                runtime.head_digest = projected_native.model_digest;
                runtime.native_config_digest = projected_native.digest();
                let mut role = next.native.role().clone();
                role.objective_digest = original.native.role().objective_digest;
                role.capability_profile.objective_digest = role.objective_digest;
                role.capability_profile.evaluation_profile_digest = original
                    .native
                    .metric_profile()
                    .content_digest()
                    .map_err(|_| CellExecutionError::InvalidDefinition)?;
                let definition = CellDefinitionV1 {
                    cell_id: next.cell_id.clone(),
                    bundle_digest: next.bundle_digest,
                    state_schema_digest: next.state_schema_digest,
                    runtime,
                    native: projected_native,
                    candidates: next.candidates.clone(),
                    max_input_bytes: next.max_input_bytes,
                    max_queue_age_micros: next.max_queue_age_micros,
                    max_resident_bytes: next.max_resident_bytes,
                }
                .bind_role(
                    next.native.family(),
                    &target.scope,
                    role,
                    original.native.metric_profile().clone(),
                )?;
                Ok(Spec {
                    scope: target.scope.clone(),
                    definition,
                    source_frontier: target.source_frontier,
                    writer_epoch: target.writer_epoch,
                })
            })
            .collect()
    }

    pub(crate) fn validate(&self) -> Result<DecodedPhaseForecast, CellExecutionError> {
        if self.payload.len() > MAX_FRAME_BYTES || !self.payload.starts_with(DOMAIN) {
            return Err(CellExecutionError::InvalidInput);
        }
        let projected = self.projected_targets()?;
        let mut read = Reader(&self.payload[DOMAIN.len()..]);
        let filter_digest = read.digest()?;
        if filter_digest != self.filter_digest() {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let size = read.count(MAX_FRAME_BYTES)?;
        if read.0.len() < size {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let (inner, tail) = read.0.split_at(size);
        read.0 = tail;
        let inner = CellPhaseCloneGenesisV1 {
            source: self.source.clone(),
            targets: projected,
            payload: inner.to_vec(),
        };
        let mut lineage = inner.validate()?;
        let mut horizons_micros = [0; 2];
        let mut objective_digests = [Digest32::ZERO; 2];
        for (index, target) in self.targets.iter().enumerate() {
            let native = target.definition.native.kernel();
            horizons_micros[index] = native.numeric.forecast_horizon_micros;
            objective_digests[index] = native.forecast_objective_digest();
            if read.digest()? != target.definition.semantic_digest()?
                || read.u64()? != horizons_micros[index]
                || read.digest()? != objective_digests[index]
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
            let state = &mut lineage.checkpoints[index];
            state.config = native.digest();
            state.objective = objective_digests[index];
            state.input = self.identity();
            state.digest = state.calculate_digest();
            target.definition.native.validate_frontier(
                &CellKernelFrontierV1 {
                    scope: target.scope.digest(),
                    objective: state.objective,
                    body: target.definition.bundle_digest,
                    sequence: state
                        .sequence
                        .checked_add(1)
                        .ok_or(CellExecutionError::CapacityExceeded)?,
                    monotonic_micros: state
                        .monotonic_micros
                        .checked_add(1)
                        .ok_or(CellExecutionError::CapacityExceeded)?,
                },
                Some(state),
            )?;
        }
        read.finish()?;
        Ok(DecodedPhaseForecast {
            lineage,
            filter_digest,
            horizons_micros,
            objective_digests,
        })
    }
}
