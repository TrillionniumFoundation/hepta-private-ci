//! Exact trace-only split material. Only a live journal source may prepare it.
//! This freezes a shadow snapshot; it neither drains the parent nor cuts over a route.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellJournalPartitionV1;
use crate::CellKernelV1;
use crate::CellWitnessedCheckpointV1;
use crate::JournalAnchor;
use crate::MAX_CELL_SPLIT_CHILDREN_V1;
use crate::TemporalTraceCheckpointV2;
use crate::TemporalTraceConfigV2;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;

type Spec<K> = CellJournalPartitionV1<K>;
const DOMAIN: &[u8] = b"\x05HPTATG01";

/// Built-in kernels whose exact migration state is a full Temporal V2 checkpoint.
/// The sealed `CellKernelV1` bound excludes arbitrary host implementations.
/// Implementations expose their original immutable configuration and retain
/// their own frontier checks, including any role seal; no state conversion occurs.
pub trait CellTemporalSplitKernelV1: CellKernelV1<Checkpoint = TemporalTraceCheckpointV2> {
    /// Return the audited transition configuration without removing wrapper checks.
    fn temporal_split_config(&self) -> &TemporalTraceConfigV2;
}

impl CellTemporalSplitKernelV1 for TemporalTraceConfigV2 {
    fn temporal_split_config(&self) -> &TemporalTraceConfigV2 {
        self
    }
}

/// The explicit local-coordinate order for one complete target definition.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalSplitChildV1<K: CellTemporalSplitKernelV1 = TemporalTraceConfigV2> {
    pub partition: CellJournalPartitionV1<K>,
    pub indices: Vec<usize>,
}

/// Source-owned, validated material; no public constructor or deserializer.
/// Hosts retain the original source/target definitions and this exact identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalSplitGenesisV1<K: CellTemporalSplitKernelV1 = TemporalTraceConfigV2> {
    pub(crate) source: Spec<K>,
    pub(crate) targets: Vec<Spec<K>>,
    pub(crate) payload: Vec<u8>,
}

/// A migration observation, never a model/decision/effect receipt. Its anchor
/// identifies the original genesis frame even after ordinary steps advance head.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalSplitReceiptV1 {
    pub genesis_digest: Digest32,
    pub operation_id: StableId,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub source_journal_header_digest: Digest32,
    /// Shared head observed during source export; other partitions may have
    /// advanced it beyond the source operation's own commit frame.
    pub source_frame_anchor: JournalAnchor,
    pub source_checkpoint_digest: Digest32,
    pub genesis_frame_anchor: JournalAnchor,
    pub child_checkpoint_digests: Vec<Digest32>,
}

pub(crate) struct DecodedGenesis {
    pub(crate) operation_id: StableId,
    pub(crate) source_operation_id: StableId,
    pub(crate) source_request_digest: Digest32,
    pub(crate) source_header_digest: Digest32,
    pub(crate) source_anchor: JournalAnchor,
    pub(crate) source_checkpoint: Digest32,
    pub(crate) checkpoints: Vec<TemporalTraceCheckpointV2>,
}

impl<K: CellTemporalSplitKernelV1> CellTemporalSplitGenesisV1<K> {
    pub fn identity(&self) -> Digest32 {
        Digest32::of_bytes(&self.payload)
    }

    pub(crate) fn prepare(
        source: Spec<K>,
        observed: CellWitnessedCheckpointV1<K>,
        operation_id: StableId,
        children: Vec<CellTemporalSplitChildV1<K>>,
    ) -> Result<Self, CellExecutionError> {
        if !(2..=MAX_CELL_SPLIT_CHILDREN_V1).contains(&children.len())
            || operation_id.as_str().len() > 1024
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let snapshot = &observed.partition_snapshot;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        checkpoint.check_split_source(&source)?;
        let source_config = source.definition.native.temporal_split_config();
        let count = children.iter().try_fold(0_usize, |sum, child| {
            sum.checked_add(child.indices.len())
                .filter(|&n| n <= source_config.width)
                .ok_or(CellExecutionError::CapacityExceeded)
        })?;
        // Compute the entire bounded record size before allocating its buffer.
        let size = DOMAIN.len()
            + 16
            + operation_id.as_str().len()
            + observed.receipt.operation_id.as_str().len()
            + 7 * 32
            + 4 * 8
            + checkpoint.bounded_encoded_bytes()
            + 8
            + children.len() * 112
            + count * 8;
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
        checkpoint.encode_split_source(&mut payload);
        put_u64(&mut payload, children.len() as u64);
        for child in &children {
            for digest in [
                child.partition.scope.digest(),
                child.partition.definition.semantic_digest()?,
                child.partition.source_frontier,
            ] {
                put_digest(&mut payload, digest);
            }
            put_u64(&mut payload, child.partition.writer_epoch);
            put_u64(&mut payload, child.indices.len() as u64);
            for &index in &child.indices {
                put_u64(&mut payload, index as u64);
            }
        }
        let genesis = Self {
            source,
            targets: children.into_iter().map(|c| c.partition).collect(),
            payload,
        };
        genesis.validate()?;
        Ok(genesis)
    }

    /// Shared by fresh preparation and cold decoding of the retained first frame.
    /// A digest checks binding; source authentication came from the live owner,
    /// and the host remains responsible for authentic original artifact material.
    pub(crate) fn validate(&self) -> Result<DecodedGenesis, CellExecutionError> {
        let source = &self.source;
        let definition_digest = source.definition.semantic_digest()?;
        if source.scope.cell_id != source.definition.cell_id
            || source.scope.principal_digest.is_zero()
            || source.writer_epoch == 0
            || source.source_frontier.is_zero()
            || !(2..=MAX_CELL_SPLIT_CHILDREN_V1).contains(&self.targets.len())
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
        if read.digest()? != source.scope.digest() || read.digest()? != definition_digest {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if read.digest()? != source.source_frontier || read.u64()? != source.writer_epoch {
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
        let parent = TemporalTraceCheckpointV2::decode_split_source(&mut read, source)?;
        let source_config = source.definition.native.temporal_split_config();
        let generation = source_config
            .generation
            .get()
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        if read.count(MAX_CELL_SPLIT_CHILDREN_V1)? != self.targets.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut cells = BTreeSet::new();
        let mut seen = vec![false; source_config.width];
        let mut checkpoints = Vec::with_capacity(self.targets.len());
        let binding = self.identity();
        for child in &self.targets {
            let def = &child.definition;
            let child_config = def.native.temporal_split_config();
            if read.digest()? != child.scope.digest()
                || read.digest()? != def.semantic_digest()?
                || read.digest()? != child.source_frontier
                || read.u64()? != child.writer_epoch
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
            // Exact state migration preserves the role's contract. A different
            // role, capability, port ABI or evaluator requires another protocol.
            let same_role_contract =
                match (source.definition.native.role_seal(), def.native.role_seal()) {
                    (None, None) => true,
                    (Some(parent), Some(target)) => {
                        parent.classification() == target.classification()
                            && parent.role.capability_profile == target.role.capability_profile
                            && parent.role.port_abi_digest == target.role.port_abi_digest
                            && parent.role.evidence_owner == target.role.evidence_owner
                    }
                    (None, Some(_)) | (Some(_), None) => false,
                };
            if !same_role_contract
                || child.scope.agent_id != source.scope.agent_id
                || child.scope.run_id != source.scope.run_id
                || child.scope.principal_digest != source.scope.principal_digest
                || child.scope.cell_id == source.scope.cell_id
                || child.scope.cell_id != def.cell_id
                || !cells.insert(child.scope.cell_id.clone())
                || child.source_frontier != frontier
                || child.writer_epoch != epoch
                || child_config.generation.get() != generation
                || def.state_schema_digest != source.definition.state_schema_digest
                || child_config.time_constant_micros != source_config.time_constant_micros
                || child_config.normalization_digest != source_config.normalization_digest
                || child_config.model_digest != source_config.model_digest
                || def.runtime.encoder_digest != source.definition.runtime.encoder_digest
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
            let next_sequence = parent.sequence() + 1;
            if next_sequence < def.runtime.calibration.valid_from_sequence
                || next_sequence > def.runtime.calibration.expires_after_sequence
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            let count = read.count(source_config.width)?;
            if count == 0 || count != child_config.width {
                return Err(CellExecutionError::InvalidInput);
            }
            let mut indices = Vec::with_capacity(count);
            for _ in 0..count {
                let index = read.usize()?;
                let used = seen
                    .get_mut(index)
                    .ok_or(CellExecutionError::InvalidInput)?;
                if *used {
                    return Err(CellExecutionError::InvalidInput);
                }
                *used = true;
                indices.push(index);
            }
            checkpoints.push(parent.split_exact(child, &indices, binding)?);
        }
        read.finish()?;
        if seen.iter().any(|used| !used) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(DecodedGenesis {
            operation_id,
            source_operation_id,
            source_request_digest,
            source_header_digest,
            source_anchor,
            source_checkpoint: parent.digest(),
            checkpoints,
        })
    }
}
