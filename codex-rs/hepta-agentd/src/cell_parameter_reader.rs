//! Host-owned original parameter/CAS owners retained across Reader execution.
//! This read-only material does not issue selection, RunStart or FinalUse.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::TryLockError;

use codex_hepta_learning_artifacts::CellBundleError;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::CellParameterBundleReceiptV1;
use codex_hepta_learning_artifacts::CellParameterBundleV1;
use codex_hepta_learning_artifacts::CellParameterClosureErrorV1;
use codex_hepta_learning_artifacts::CellParameterClosureInputsV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LoadedCellParameterClosureV1;
use codex_hepta_learning_artifacts::load_owned_cell_parameter_closure_v1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;

#[path = "cell_parameter_next_use.rs"]
mod next_use;
pub use next_use::AgentdCellParameterNextUseV1;
#[path = "cell_parameter_read_port.rs"]
mod read_port;
pub use read_port::AgentdCellParameterReadPortV1;

/// Existing host-owned instances, not a request to reconstruct their histories.
pub struct AgentdCellParameterOwnersV1 {
    pub parameters: Arc<Mutex<CellParameterBundleOwnerV1>>,
    pub artifacts: Arc<Mutex<LearningArtifactOwnerService>>,
}

/// Coercing the original Arc retains the same allocation and writer updates.
/// The durable read port owns the journal/witness; never clone its inner core.
pub struct AgentdCellParameterReadOwnersV1 {
    pub parameters: Arc<dyn AgentdCellParameterReadPortV1>,
    pub artifacts: Arc<Mutex<LearningArtifactOwnerService>>,
}

/// Immutable host selection. Definition/output schema come from the original
/// accepted scope or joint proposal; this object is not an adoption decision.
pub struct AgentdCellParameterSelectionV1 {
    pub receipt: CellParameterBundleReceiptV1,
    pub scope: CellScopeV1,
    pub definition: CellDefinitionV1,
    pub compatibility: CellCompatibilityBundleV1,
    pub output_schema_digest: Digest32,
}

/// A pure composition description. Consumers reconstruct it from the actual
/// decoded head/source/readout; hashing caller values is never model authority.
pub struct AgentdSequenceParameterLayoutV1 {
    pub weights_digest: Digest32,
    pub input_width: u64,
    pub output_width: u64,
    pub drive_index: u64,
    pub source_encodings: [Digest32; 6],
}

impl AgentdSequenceParameterLayoutV1 {
    /// Source encodings are encoder, tokenizer, normalizer, quantization,
    /// preprocessing, adapter, in that fixed order. Four Q24 projections of
    /// input_width and one scalar bias feed the declared zero-prediction axis.
    pub fn composition_digest(
        &self,
        bundle: &CellParameterBundleV1,
        output_schema: Digest32,
        state_schema: Digest32,
    ) -> Result<Digest32, AgentdCellParameterErrorV1> {
        bundle.validate().map_err(|error| {
            AgentdCellParameterErrorV1::Closure(CellParameterClosureErrorV1::Bundle(error))
        })?;
        if !(1..=512).contains(&self.input_width)
            || !(5..=256).contains(&self.output_width)
            || self.drive_index >= self.output_width
            || self.weights_digest.is_zero()
            || output_schema.is_zero()
            || state_schema.is_zero()
            || self.source_encodings.iter().any(|d| d.is_zero())
        {
            return Err(AgentdCellParameterErrorV1::Binding);
        }
        let mut bytes = b"hepta.cell.sequence-reader.owned-parameters.v1\0".to_vec();
        bytes.extend_from_slice(bundle.bundle_digest.as_array());
        for r in [
            &bundle.shared_base,
            &bundle.adapter.artifact,
            &bundle.head.artifact,
        ] {
            let id = r.artifact_id.as_str().as_bytes();
            if id.len() > 256 {
                return Err(AgentdCellParameterErrorV1::Binding);
            }
            bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(id);
            for digest in [r.content_digest, r.manifest_digest, r.compatibility_digest] {
                bytes.extend_from_slice(digest.as_array());
            }
            bytes.extend_from_slice(&r.encoded_size_bytes.to_be_bytes());
        }
        bytes.extend_from_slice(b"external-base;external-adapter;Q24:query,key,value,local;bias;scalar-axis;zero-prediction\0");
        for size in [self.input_width, self.output_width, self.drive_index, 24] {
            bytes.extend_from_slice(&size.to_be_bytes());
        }
        for digest in [self.weights_digest, output_schema, state_schema]
            .into_iter()
            .chain(self.source_encodings)
        {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Debug)]
pub enum AgentdCellParameterErrorV1 {
    Closure(CellParameterClosureErrorV1),
    Durable(crate::AgentdCellParameterJournalErrorV1),
    Selection(codex_hepta_learning_artifacts::ArtifactSelectionError),
    Cell(CellExecutionError),
    Compatibility(CellBundleError),
    Binding,
    Busy,
    Poisoned,
    Invalidated,
}

impl std::fmt::Display for AgentdCellParameterErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Agentd parameter reader rejected: {self:?}")
    }
}
impl std::error::Error for AgentdCellParameterErrorV1 {}

/// No public constructor from bytes, unchecked deserialization or mutable
/// selected fields. Failure invalidates new use but never discards a Cell ACK.
pub struct AgentdCellParameterReaderV1 {
    owners: AgentdCellParameterReadOwnersV1,
    selected: AgentdCellParameterSelectionV1,
    loaded: LoadedCellParameterClosureV1,
    clock: Box<dyn FnMut() -> u64 + Send>,
    invalidated: bool,
}

impl AgentdCellParameterReaderV1 {
    /// The retained sampler is the original Artifact Owner clock, with the same
    /// unit/epoch. It is sampled internally after waits/I/O, never replaced by a
    /// caller's cached `now` at dispatch. Test clocks must be labelled fixtures.
    pub fn load(
        owners: AgentdCellParameterOwnersV1,
        selected: AgentdCellParameterSelectionV1,
        input: CellParameterClosureInputsV1,
        clock: Box<dyn FnMut() -> u64 + Send>,
    ) -> Result<Self, AgentdCellParameterErrorV1> {
        Self::load_with_read_owners(
            AgentdCellParameterReadOwnersV1 {
                parameters: owners.parameters,
                artifacts: owners.artifacts,
            },
            selected,
            input,
            clock,
        )
    }

    /// The host passes the same actual owner Arc, including a durable owner
    /// where applicable. Every later currentness check retains this exact port.
    pub fn load_with_read_owners(
        owners: AgentdCellParameterReadOwnersV1,
        selected: AgentdCellParameterSelectionV1,
        input: CellParameterClosureInputsV1,
        mut clock: Box<dyn FnMut() -> u64 + Send>,
    ) -> Result<Self, AgentdCellParameterErrorV1> {
        let parameters = Arc::clone(&owners.parameters);
        let artifacts_owner = Arc::clone(&owners.artifacts);
        // Acquire after the parameter lock and retain across its durable
        // post-check, so CURRENT cannot advance after closure validation.
        let mut artifacts_guard = None;
        let mut input = Some(input);
        let mut loaded = None;
        parameters.with_current(&mut |owner| {
            let bundle = owner.current().ok_or(AgentdCellParameterErrorV1::Binding)?;
            check_selection(bundle, &selected)?;
            let artifacts = artifacts_guard.insert(artifacts_owner.try_lock().map_err(lock_error)?);
            loaded = Some(
                load_owned_cell_parameter_closure_v1(
                    owner,
                    artifacts,
                    &selected.receipt,
                    input.take().ok_or(AgentdCellParameterErrorV1::Binding)?,
                    &mut clock,
                )
                .map_err(AgentdCellParameterErrorV1::Closure)?,
            );
            Ok(())
        })?;
        let loaded = loaded.ok_or(AgentdCellParameterErrorV1::Binding)?;
        drop(artifacts_guard);
        Ok(Self {
            owners,
            selected,
            loaded,
            clock,
            invalidated: false,
        })
    }

    pub fn head_bytes(&self) -> &[u8] {
        self.loaded.payloads()[2]
    }
    pub fn bundle(&self) -> &CellParameterBundleV1 {
        self.loaded.bundle()
    }
    /// The original accepted receipt, retained independently of later CURRENT.
    /// Borrowing it does not revalidate the owner or grant execution authority.
    pub fn selection_receipt(&self) -> &CellParameterBundleReceiptV1 {
        &self.selected.receipt
    }
    pub fn scope(&self) -> &CellScopeV1 {
        &self.selected.scope
    }
    pub fn definition(&self) -> &CellDefinitionV1 {
        &self.selected.definition
    }
    pub fn compatibility(&self) -> &CellCompatibilityBundleV1 {
        &self.selected.compatibility
    }

    /// Conservatively retain the same accepted frontier. Busy/poison/refresh
    /// failures do not spin, reload latest, renew a lease or resurrect this data.
    pub fn require_current(&mut self) -> Result<(), AgentdCellParameterErrorV1> {
        if self.invalidated {
            return Err(AgentdCellParameterErrorV1::Invalidated);
        }
        self.invalidated = true;
        let parameters = Arc::clone(&self.owners.parameters);
        let artifacts_owner = Arc::clone(&self.owners.artifacts);
        let mut artifacts_guard = None;
        parameters.with_current(&mut |owner| {
            let artifacts = artifacts_guard.insert(artifacts_owner.try_lock().map_err(lock_error)?);
            self.loaded
                .revalidate(owner, artifacts, (self.clock)())
                .map_err(AgentdCellParameterErrorV1::Closure)
        })?;
        self.invalidated = false;
        drop(artifacts_guard);
        Ok(())
    }
}

fn lock_error<T>(error: TryLockError<T>) -> AgentdCellParameterErrorV1 {
    match error {
        TryLockError::WouldBlock => AgentdCellParameterErrorV1::Busy,
        TryLockError::Poisoned(_) => AgentdCellParameterErrorV1::Poisoned,
    }
}

fn check_selection(
    bundle: &CellParameterBundleV1,
    selected: &AgentdCellParameterSelectionV1,
) -> Result<(), AgentdCellParameterErrorV1> {
    let d = &selected.definition;
    let c = &selected.compatibility;
    d.semantic_digest()
        .map_err(AgentdCellParameterErrorV1::Cell)?;
    let digest = c
        .digest()
        .map_err(AgentdCellParameterErrorV1::Compatibility)?;
    if selected.scope.cell_id != d.cell_id
        || bundle.identity.cell_id != d.cell_id
        || bundle.identity.scope_digest != selected.scope.digest()
        || bundle.identity.generation != d.runtime.generation
        || bundle.state_schema_digest != d.state_schema_digest
        || c.artifact_id != bundle.bundle_id
        || c.generation != d.runtime.generation
        || digest != d.bundle_digest
        || c.components.base != bundle.shared_base.content_digest
        || c.components.organ_adapter.is_some()
        || c.components.cell_adapter != Some(bundle.adapter.artifact.content_digest)
        || c.components.heads != d.runtime.head_digest
        || c.components.tokenizer != d.runtime.tokenizer_digest
        || c.components.numeric_profile != d.runtime.quantization_digest
        || c.components.state_schema != d.state_schema_digest
        || selected.output_schema_digest.is_zero()
        || c.components.output_schema != selected.output_schema_digest
    {
        return Err(AgentdCellParameterErrorV1::Binding);
    }
    Ok(())
}
