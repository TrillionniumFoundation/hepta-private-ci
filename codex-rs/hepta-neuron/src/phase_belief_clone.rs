//! Same-model two-child shadow clone, prepared only by a live witnessed owner.
//! Full posterior bits and observation time are retained; no parent cutover.

use super::*;
use crate::CellFamilyV1;
use crate::CellJournalPartitionV1;
use crate::CellRoleKernelV1;
use crate::CellWitnessedCheckpointV1;
use crate::JournalAnchor;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::StableId;

pub(crate) type Kernel = CellRoleKernelV1<PhaseBeliefConfigV1>;
type Spec = CellJournalPartitionV1<Kernel>;
const DOMAIN: &[u8] = b"\x06HPTAPC01";

/// Source-owned material with no public constructor or deserializer. Hosts
/// retain the original definitions and exact identity for cold reopening.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPhaseCloneGenesisV1 {
    pub(crate) source: Spec,
    pub(crate) targets: Vec<Spec>,
    pub(crate) payload: Vec<u8>,
}

/// Lineage observation, not an inference/effect receipt or a parent fence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPhaseCloneReceiptV1 {
    pub genesis_digest: Digest32,
    pub operation_id: StableId,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub source_journal_header_digest: Digest32,
    pub source_frame_anchor: JournalAnchor,
    pub source_checkpoint_digest: Digest32,
    pub genesis_frame_anchor: JournalAnchor,
    pub child_checkpoint_digests: Vec<Digest32>,
}

pub(crate) struct DecodedPhaseClone {
    pub(crate) operation_id: StableId,
    pub(crate) source_operation_id: StableId,
    pub(crate) source_request_digest: Digest32,
    pub(crate) source_header_digest: Digest32,
    pub(crate) source_anchor: JournalAnchor,
    pub(crate) source_checkpoint: Digest32,
    pub(crate) checkpoints: Vec<PhaseBeliefCheckpointV1>,
}

impl PhaseBeliefCheckpointV1 {
    fn check_clone_source(&self, spec: &Spec) -> Result<(), CellExecutionError> {
        let kernel = &spec.definition.native;
        if self.sequence == 0
            || kernel.family() != CellFamilyV1::Prediction
            || kernel.role().role != CellRoleV1::Predictor
            || kernel.role().capability_profile.update_mode != CellUpdateModeV1::InferenceOnly
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        kernel.validate_frontier(
            &CellKernelFrontierV1 {
                scope: spec.scope.digest(),
                objective: kernel.role().objective_digest,
                body: spec.definition.bundle_digest,
                sequence: self
                    .sequence
                    .checked_add(1)
                    .ok_or(CellExecutionError::CapacityExceeded)?,
                monotonic_micros: self
                    .monotonic_micros
                    .checked_add(1)
                    .ok_or(CellExecutionError::CapacityExceeded)?,
            },
            Some(self),
        )
    }
}

impl CellPhaseCloneGenesisV1 {
    pub fn identity(&self) -> Digest32 {
        Digest32::of_bytes(&self.payload)
    }

    pub(crate) fn prepare(
        source: Spec,
        observed: CellWitnessedCheckpointV1<Kernel>,
        operation_id: StableId,
        targets: Vec<Spec>,
    ) -> Result<Self, CellExecutionError> {
        if targets.len() != 2 || operation_id.as_str().len() > 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let snapshot = &observed.partition_snapshot;
        let parent = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        parent.check_clone_source(&source)?;
        let size = DOMAIN.len()
            + 16
            + operation_id.as_str().len()
            + observed.receipt.operation_id.as_str().len()
            + 7 * 32
            + 4 * 8
            + parent.bounded_encoded_bytes()
            + 8
            + targets.len() * 104;
        if size > MAX_FRAME_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut payload = Vec::with_capacity(size);
        payload.extend_from_slice(DOMAIN);
        put_id(&mut payload, &operation_id);
        put_id(&mut payload, &observed.receipt.operation_id);
        put_digest(&mut payload, observed.receipt.semantic_request_digest);
        put_digest(&mut payload, observed.journal_header_digest);
        put_u64(&mut payload, observed.shared_frame_anchor.sequence);
        put_digest(&mut payload, observed.shared_frame_anchor.checkpoint_digest);
        for digest in [
            snapshot.scope.digest(),
            snapshot.definition_digest,
            source.source_frontier,
        ] {
            put_digest(&mut payload, digest);
        }
        put_u64(&mut payload, source.writer_epoch);
        put_digest(&mut payload, snapshot.source_frontier);
        put_u64(&mut payload, snapshot.writer_epoch);
        put_u64(&mut payload, snapshot.revision);
        for digest in [
            parent.config,
            parent.scope,
            parent.objective,
            parent.body,
            parent.predecessor,
            parent.input,
        ] {
            put_digest(&mut payload, digest);
        }
        for value in [parent.sequence, parent.monotonic_micros]
            .into_iter()
            .chain(parent.probability_bits)
        {
            put_u64(&mut payload, value);
        }
        put_digest(&mut payload, parent.digest);
        put_u64(&mut payload, targets.len() as u64);
        for target in &targets {
            for digest in [
                target.scope.digest(),
                target.definition.semantic_digest()?,
                target.source_frontier,
            ] {
                put_digest(&mut payload, digest);
            }
            put_u64(&mut payload, target.writer_epoch);
        }
        let genesis = Self {
            source,
            targets,
            payload,
        };
        genesis.validate()?;
        Ok(genesis)
    }

    pub(crate) fn validate(&self) -> Result<DecodedPhaseClone, CellExecutionError> {
        let source = &self.source;
        let def = &source.definition;
        let definition_digest = def.semantic_digest()?;
        if source.scope.cell_id != def.cell_id
            || source.scope.principal_digest.is_zero()
            || source.writer_epoch == 0
            || source.source_frontier.is_zero()
            || self.targets.len() != 2
            || self.payload.len() > MAX_FRAME_BYTES
            || !self.payload.starts_with(DOMAIN)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut read = Reader(&self.payload[DOMAIN.len()..]);
        let operation_id = read.id()?;
        let source_operation_id = read.id()?;
        let source_request_digest = read.digest()?;
        let source_header_digest = read.digest()?;
        let source_anchor = JournalAnchor {
            sequence: read.u64()?,
            checkpoint_digest: read.digest()?,
        };
        if read.digest()? != source.scope.digest()
            || read.digest()? != definition_digest
            || read.digest()? != source.source_frontier
            || read.u64()? != source.writer_epoch
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let frontier = read.digest()?;
        let epoch = read.u64()?;
        let revision = read.u64()?;
        if source_request_digest.is_zero()
            || source_header_digest.is_zero()
            || source_anchor.checkpoint_digest.is_zero()
            || source_anchor.sequence < revision
            || frontier.is_zero()
            || epoch < source.writer_epoch
            || revision == 0
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let parent = PhaseBeliefCheckpointV1 {
            config: read.digest()?,
            scope: read.digest()?,
            objective: read.digest()?,
            body: read.digest()?,
            predecessor: read.digest()?,
            input: read.digest()?,
            sequence: read.u64()?,
            monotonic_micros: read.u64()?,
            probability_bits: [read.u64()?, read.u64()?, read.u64()?, read.u64()?],
            digest: read.digest()?,
        };
        parent.check_clone_source(source)?;
        let original = def.native.kernel();
        let generation = original
            .generation
            .get()
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        if read.count(2)? != self.targets.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut checkpoints = Vec::with_capacity(2);
        for (index, child) in self.targets.iter().enumerate() {
            let next = &child.definition;
            if read.digest()? != child.scope.digest()
                || read.digest()? != next.semantic_digest()?
                || read.digest()? != child.source_frontier
                || read.u64()? != child.writer_epoch
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
            let numeric = next.native.kernel();
            let mut expected_runtime = def.runtime.clone();
            expected_runtime.config_id = next.runtime.config_id.clone();
            expected_runtime.generation = numeric.generation;
            expected_runtime.calibration.generation = numeric.generation;
            expected_runtime.native_config_digest = numeric.digest();
            let mut expected_role = def.native.role().clone();
            expected_role.cell_id = child.scope.cell_id.clone();
            expected_role.scope_digest = child.scope.digest();
            expected_role.generation = numeric.generation;
            expected_role.parameter_bundle_digest = next.bundle_digest;
            expected_role.lineage_digest = parent.digest;
            if child.scope.agent_id != source.scope.agent_id
                || child.scope.run_id != source.scope.run_id
                || child.scope.principal_digest != source.scope.principal_digest
                || child.scope.cell_id == source.scope.cell_id
                || child.scope.cell_id != next.cell_id
                || child.source_frontier != frontier
                || child.writer_epoch != epoch
                || next.bundle_digest == def.bundle_digest
                || next.runtime.config_id == def.runtime.config_id
                || self.targets[..index].iter().any(|prior| {
                    prior.scope.cell_id == child.scope.cell_id
                        || prior.definition.bundle_digest == next.bundle_digest
                        || prior.definition.runtime.config_id == next.runtime.config_id
                })
                || numeric.generation.get() != generation
                || numeric.numeric != original.numeric
                || numeric.numerical_backend != original.numerical_backend
                || numeric.model_digest != original.model_digest
                || numeric.runtime_digest != original.runtime_digest
                || numeric.clock_epoch != original.clock_epoch
                || numeric.normalization_digest != original.normalization_digest
                || next.runtime != expected_runtime
                || next.state_schema_digest != def.state_schema_digest
                || next.candidates != def.candidates
                || next.max_input_bytes != def.max_input_bytes
                || next.max_queue_age_micros != def.max_queue_age_micros
                || next.max_resident_bytes != def.max_resident_bytes
                || next.native.family() != def.native.family()
                || next.native.role() != &expected_role
                || next.native.metric_profile() != def.native.metric_profile()
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
            let sequence = parent.sequence + 1;
            if sequence < next.runtime.calibration.valid_from_sequence
                || sequence > next.runtime.calibration.expires_after_sequence
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            let mut state = parent.clone();
            state.config = numeric.digest();
            state.scope = child.scope.digest();
            state.body = next.bundle_digest;
            state.predecessor = parent.digest;
            state.input = self.identity();
            state.digest = state.calculate_digest();
            state.check_clone_source(child)?;
            checkpoints.push(state);
        }
        read.finish()?;
        Ok(DecodedPhaseClone {
            operation_id,
            source_operation_id,
            source_request_digest,
            source_header_digest,
            source_anchor,
            source_checkpoint: parent.digest,
            checkpoints,
        })
    }
}
