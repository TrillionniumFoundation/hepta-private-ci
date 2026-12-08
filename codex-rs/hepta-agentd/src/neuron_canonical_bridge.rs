//! Canonical access to an enrolled neuron owner; no alternate state store.

use std::error::Error;
use std::fmt;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::PreparedNeuronTickV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdNeuronOwner;

#[derive(Debug)]
pub enum AgentdNeuronBridgeErrorV1 {
    Binding,
    AlreadyConsumed,
    ReadyExpired,
    Unavailable,
    Authority(CanonicalIntelligenceError),
    RunStart(Box<AgentdError>),
    Runtime(NeuronRuntimeError),
    PendingWitness {
        error: NeuronRuntimeError,
        recovery: Box<crate::AgentdPendingNeuronTickV1>,
    },
    CommittedAbstention(Box<NeuronRuntimeOutputV1>),
    AdmissionAfterCommit {
        receipt: Box<NeuronRuntimeOutputV1>,
        source: Box<AgentdError>,
    },
}

impl fmt::Display for AgentdNeuronBridgeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let code = match self {
            Self::Binding => "agentd.neuron.binding",
            Self::AlreadyConsumed => "agentd.neuron.preparation_consumed",
            Self::ReadyExpired => "agentd.neuron.ready_expired",
            Self::Unavailable => "agentd.neuron.owner_unavailable",
            Self::Authority(_) => "agentd.neuron.authority_changed",
            Self::RunStart(_) => "agentd.neuron.run_start_changed",
            Self::Runtime(NeuronRuntimeError::WitnessAfterCommit { .. }) => {
                "agentd.neuron.witness_after_commit"
            }
            Self::PendingWitness { .. } => "agentd.neuron.witness_after_commit",
            Self::Runtime(_) => "agentd.neuron.runtime",
            Self::CommittedAbstention(_) => "agentd.neuron.committed_abstention",
            Self::AdmissionAfterCommit { .. } => "agentd.neuron.admission_failed_after_commit",
        };
        f.write_str(code)
    }
}

impl Error for AgentdNeuronBridgeErrorV1 {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Authority(error) => Some(error),
            Self::RunStart(error) | Self::AdmissionAfterCommit { source: error, .. } => Some(error),
            Self::Runtime(error) | Self::PendingWitness { error, .. } => Some(error),
            Self::Binding
            | Self::AlreadyConsumed
            | Self::ReadyExpired
            | Self::Unavailable
            | Self::CommittedAbstention(_) => None,
        }
    }
}

/// Private type erasure of an enrolled owner. Implementations must retain the
/// original runtime/model port and invoke the runner's currentness fence while
/// holding that owner's lock, immediately before preparation or publication.
/// Lock contention must fail promptly; a timed-out model worker may still run.
pub(super) trait CanonicalNeuronOwnerPort: Send + Sync {
    fn prepare(
        &self,
        input: NeuronTickInputV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<PreparedNeuronTickV1, AgentdNeuronBridgeErrorV1>;
    fn commit(
        &self,
        prepared: PreparedNeuronTickV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1>;
    fn current_anchor(&self) -> Result<Option<JournalAnchor>, AgentdNeuronBridgeErrorV1>;
    fn reconcile(
        &self,
        input: &NeuronTickInputV1,
        anchor: JournalAnchor,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1>;
    fn rollover(
        &self,
        file: File,
        max_records: usize,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<(), AgentdNeuronBridgeErrorV1>;
    fn recover_next_segment(
        &self,
        file: File,
        max_records: usize,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<(), AgentdNeuronBridgeErrorV1>;
}

struct EnrolledOwner<W: AnchorWitnessStore, P: NeuronInferenceControlPort>(
    Mutex<AgentdNeuronOwner<W, P>>,
);

impl<W: AnchorWitnessStore + Send, P: NeuronInferenceControlPort + Send> CanonicalNeuronOwnerPort
    for EnrolledOwner<W, P>
{
    fn prepare(
        &self,
        input: NeuronTickInputV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<PreparedNeuronTickV1, AgentdNeuronBridgeErrorV1> {
        let mut owner = self
            .0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?;
        current()?;
        owner
            .prepare(input)
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }

    fn commit(
        &self,
        prepared: PreparedNeuronTickV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1> {
        let mut owner = self
            .0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?;
        current()?;
        owner
            .commit_prepared(prepared)
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }

    fn current_anchor(&self) -> Result<Option<JournalAnchor>, AgentdNeuronBridgeErrorV1> {
        self.0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?
            .runtime()
            .current_anchor()
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }

    fn reconcile(
        &self,
        input: &NeuronTickInputV1,
        anchor: JournalAnchor,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1> {
        let mut owner = self
            .0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?;
        current()?;
        owner
            .reconcile_pending_tick(input, anchor)
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }

    fn rollover(
        &self,
        file: File,
        max_records: usize,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<(), AgentdNeuronBridgeErrorV1> {
        let mut owner = self
            .0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?;
        current()?;
        owner
            .rollover(file, max_records)
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }

    fn recover_next_segment(
        &self,
        file: File,
        max_records: usize,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<(), AgentdNeuronBridgeErrorV1> {
        let mut owner = self
            .0
            .try_lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?;
        current()?;
        owner
            .recover_next_segment(file, max_records)
            .map_err(AgentdNeuronBridgeErrorV1::Runtime)
    }
}

/// A host-enrolled owner tied to one complete frozen canonical snapshot.
/// Enrollment must authenticate selected artifacts and the current owner; this
/// constructor does not infer that authority from matching digest strings.
#[derive(Clone)]
pub struct AgentdCanonicalNeuronOwnerV1 {
    pub(super) owner: Arc<dyn CanonicalNeuronOwnerPort>,
    pub(super) snapshot: CanonicalIntelligenceSnapshotV1,
    native_config_digest: Digest32,
}

impl<W, P> AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore + Send + 'static,
    P: NeuronInferenceControlPort + Send + 'static,
{
    /// Retain this existing owner and its persisted V2 binding for canonical
    /// requests. A legacy journal cannot be relabelled as a bound model runtime.
    pub fn into_canonical(
        self,
        snapshot: CanonicalIntelligenceSnapshotV1,
    ) -> Result<AgentdCanonicalNeuronOwnerV1, AgentdNeuronBridgeErrorV1> {
        let binding = self
            .runtime()
            .runtime_binding_v2()
            .ok_or(AgentdNeuronBridgeErrorV1::Binding)?;
        let native_config_digest = binding.native_config_digest();
        Ok(AgentdCanonicalNeuronOwnerV1 {
            owner: Arc::new(EnrolledOwner(Mutex::new(self))),
            snapshot,
            native_config_digest,
        })
    }
}

impl AgentdCanonicalNeuronOwnerV1 {
    pub fn native_config_digest(&self) -> Digest32 {
        self.native_config_digest
    }

    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, AgentdNeuronBridgeErrorV1> {
        self.owner.current_anchor()
    }

    /// Submit input features to the configured model port. This performs no
    /// inference or publication; the canonical worker checks actual context.
    pub fn request(&self, input: NeuronTickInputV1) -> AgentdCanonicalNeuronRequestV1 {
        AgentdCanonicalNeuronRequestV1 {
            owner: self.clone(),
            input,
        }
    }
}

/// An owned model-input request; no caller-supplied drive or checkpoint output.
pub struct AgentdCanonicalNeuronRequestV1 {
    owner: AgentdCanonicalNeuronOwnerV1,
    input: NeuronTickInputV1,
}

impl AgentdCanonicalNeuronRequestV1 {
    pub(crate) fn prepare(
        self,
        port: &CanonicalPortInputV1,
        snapshot: &CanonicalIntelligenceSnapshotV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<PreparedCanonicalNeuronV1, AgentdNeuronBridgeErrorV1> {
        if self.owner.snapshot != *snapshot
            || port.stage != CanonicalStageV1::NeuralSignalCollected
            || port.snapshot_digest != snapshot.digest()
            || port.objective_digest != snapshot.objective_digest()
            || self.input.tick_id != port.run_id
            || self.input.objective_digest != port.objective_digest
            || self.input.ndu_snapshot_digest != port.predecessor_digest
            || self.input.body_generation != Some(snapshot.body_generation().get())
        {
            return Err(AgentdNeuronBridgeErrorV1::Binding);
        }
        let prepared = self.owner.owner.prepare(self.input, current)?;
        Ok(PreparedCanonicalNeuronV1 {
            port: port.clone(),
            owner: self.owner,
            prepared,
        })
    }
}

pub(crate) struct PreparedCanonicalNeuronV1 {
    pub(super) port: CanonicalPortInputV1,
    pub(super) owner: AgentdCanonicalNeuronOwnerV1,
    pub(super) prepared: PreparedNeuronTickV1,
}

impl PreparedCanonicalNeuronV1 {
    pub(crate) fn preview(&self) -> &NeuronRuntimeOutputV1 {
        self.prepared.preview()
    }
}
