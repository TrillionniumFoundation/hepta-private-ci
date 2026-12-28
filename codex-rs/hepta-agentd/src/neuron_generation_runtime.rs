//! Explicit typed generation bootstrap. The queue carries bounded owner
//! commands, never provider selection, model downloads or publication grants.

use std::sync::Arc;

#[cfg(unix)]
use codex_hepta_learning_artifacts::LearningIterationObservationV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellCostAccountingV2;
use codex_hepta_neuron::CellCostEntryV2;
use codex_hepta_neuron::CellGenerationControlPortV2;
use codex_hepta_neuron::CellGenerationErrorV2;
use codex_hepta_neuron::CellGenerationJournalV2;
use codex_hepta_neuron::CellGenerationObservationV1;
use codex_hepta_neuron::CellGenerationReceiptV2;
use codex_hepta_neuron::CellGenerationRequestV2;
use codex_hepta_neuron::CellGenerationScopeV2;
use codex_hepta_neuron::CellOutputChunkV2;
use codex_hepta_neuron::CellRuntimeSnapshotV2;
use codex_hepta_neuron::CellTaskCostV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdNeuronGenerationOwnerV2;
use crate::AgentdState;
use crate::neuron_generation_service::BoundGenerationOwner;
use crate::neuron_generation_service::GenerationRuntimeOwner;
use crate::state::neuron_generation::NeuronGenerationProjection;

#[path = "neuron_generation_runtime_custody.rs"]
mod custody;

#[cfg(unix)]
#[path = "neuron_generation_learning_readback.rs"]
mod learning_readback;
#[cfg(unix)]
pub use learning_readback::AgentdGenerationLearningUseReadbackV1;
#[cfg(all(test, unix))]
pub(crate) use learning_readback::test_support::verify_completed_bytes as verify_completed_learning_readback_test_bytes;
#[cfg(all(test, unix))]
pub(crate) use learning_readback::test_support::verify_original_bytes as verify_learning_use_readback_test_bytes;

#[cfg(unix)]
#[path = "neuron_generation_learning_runtime.rs"]
mod learning;
#[cfg(unix)]
pub(crate) use learning::GenerationLearningPublicationV1;
#[cfg(unix)]
pub(crate) use learning::GenerationLearningReadV1;
#[cfg(unix)]
pub use learning::NeuronGenerationLearningReadErrorV1;

pub(crate) type Response<T> = oneshot::Sender<Result<T, CellGenerationErrorV2>>;

pub(crate) struct OutputAcknowledgement {
    pub(crate) chunk: CellOutputChunkV2,
    pub(crate) acknowledgement: [u8; 32],
    pub(crate) cost: CellTaskCostV2,
}

pub(crate) enum GenerationCommand {
    Control {
        request: Box<codex_hepta_agent_protocol::GenerationControlRequestV1>,
        response: Response<codex_hepta_agent_protocol::GenerationControlResponseV1>,
    },
    Step {
        request: Box<CellGenerationRequestV2>,
        response: Response<CellGenerationReceiptV2>,
    },
    StepPlanned {
        expected_owner_checkpoint: Digest32,
        planning_cost: Box<CellCostEntryV2>,
        request: Box<CellGenerationRequestV2>,
        response: Response<CellGenerationReceiptV2>,
    },
    Reconcile {
        expected: [u8; 32],
        response: Response<CellGenerationReceiptV2>,
    },
    Cancel {
        expected: [u8; 32],
        response: Response<()>,
    },
    Snapshot(Response<CellRuntimeSnapshotV2>),
    ObserveGeneration(Response<CellGenerationObservationV1>),
    #[cfg(test)]
    QualificationFileBytes {
        max_bytes: usize,
        response: Response<[Vec<u8>; 2]>,
    },
    #[cfg(unix)]
    LearningRead {
        request: Box<GenerationLearningReadV1>,
        response: Response<Result<LearningIterationObservationV1, AgentdError>>,
    },
    #[cfg(unix)]
    LearningReadback {
        request: Box<GenerationLearningReadV1>,
        response: Response<Result<AgentdGenerationLearningUseReadbackV1, AgentdError>>,
    },
    PendingRequest(Response<Option<CellGenerationRequestV2>>),
    PendingOutput(Response<Option<CellOutputChunkV2>>),
    TaskCost(Response<CellTaskCostV2>),
    RecordCost {
        entry: Box<CellCostEntryV2>,
        response: Response<()>,
    },
    Acknowledge {
        delivery: Box<OutputAcknowledgement>,
        response: Response<()>,
    },
    Drain(Response<bool>),
    Resume(Response<()>),
}

#[derive(Clone)]
pub struct NeuronGenerationRuntimeHandleV2 {
    sender: mpsc::Sender<GenerationCommand>,
    scope: CellGenerationScopeV2,
    manifest_digest: [u8; 32],
    max_input_bytes: usize,
    max_state_bytes: usize,
    max_prefix_bytes: usize,
    max_delta_bytes: usize,
    max_ack_cost_entries: usize,
}

/// Test observation never retains the sender that owns the service lifetime.
#[cfg(test)]
pub(crate) struct GenerationFileObserver {
    sender: mpsc::WeakSender<GenerationCommand>,
}

#[cfg(test)]
impl GenerationFileObserver {
    pub(crate) async fn qualification_file_bytes(
        &self,
        max_bytes: usize,
    ) -> Result<[Vec<u8>; 2], CellGenerationErrorV2> {
        if !(1..=1024 * 1024).contains(&max_bytes) {
            return Err(CellGenerationErrorV2::Capacity);
        }
        let (response, receive) = oneshot::channel();
        let sender = self
            .sender
            .upgrade()
            .ok_or(CellGenerationErrorV2::Unavailable)?;
        sender
            .try_send(GenerationCommand::QualificationFileBytes {
                max_bytes,
                response,
            })
            .map_err(|error| match error {
                mpsc::error::TrySendError::Full(_) => CellGenerationErrorV2::Capacity,
                mpsc::error::TrySendError::Closed(_) => CellGenerationErrorV2::Unavailable,
            })?;
        // Only the already-queued command survives while awaiting its reply.
        drop(sender);
        receive
            .await
            .map_err(|_| CellGenerationErrorV2::CommitUncertain)?
    }
}

impl NeuronGenerationRuntimeHandleV2 {
    #[cfg(test)]
    pub(crate) fn qualification_file_observer(&self) -> GenerationFileObserver {
        GenerationFileObserver {
            sender: self.sender.downgrade(),
        }
    }

    #[cfg(test)]
    pub(crate) async fn qualification_file_bytes(
        &self,
        max_bytes: usize,
    ) -> Result<[Vec<u8>; 2], CellGenerationErrorV2> {
        self.qualification_file_observer()
            .qualification_file_bytes(max_bytes)
            .await
    }

    pub async fn step(
        &self,
        request: CellGenerationRequestV2,
    ) -> Result<CellGenerationReceiptV2, CellGenerationErrorV2> {
        self.validate_request(&request)?;
        self.call(|response| GenerationCommand::Step {
            request: Box::new(request),
            response,
        })
        .await
    }

    /// Check the sampled owner cut, record actual planning cost and admit the
    /// request in one actor command. The journal keeps its ordinary events:
    /// failure after the cost append retains that cost, and never permits a
    /// fresh dispatch from an obsolete cut. Exact existing requests only read
    /// back their original result after proving the charge was retained.
    /// A stale cut or an extra planning attempt on an existing request still
    /// retains its valid cost fact before refusing dispatch or readback.
    pub async fn step_planned(
        &self,
        expected_owner_checkpoint: Digest32,
        planning_cost: CellCostEntryV2,
        request: CellGenerationRequestV2,
    ) -> Result<CellGenerationReceiptV2, CellGenerationErrorV2> {
        self.validate_request(&request)?;
        Self::validate_cost_entry(&planning_cost)?;
        self.call(|response| GenerationCommand::StepPlanned {
            expected_owner_checkpoint,
            planning_cost: Box::new(planning_cost),
            request: Box::new(request),
            response,
        })
        .await
    }

    fn validate_request(
        &self,
        request: &CellGenerationRequestV2,
    ) -> Result<(), CellGenerationErrorV2> {
        request.digest()?;
        if request.predecessor.scope != self.scope
            || request.predecessor.manifest_digest != self.manifest_digest
        {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        if request.input.len() > self.max_input_bytes
            || request.predecessor.state.len() > self.max_state_bytes
            || request.predecessor.prefix.len() > self.max_prefix_bytes
        {
            return Err(CellGenerationErrorV2::Capacity);
        }
        Ok(())
    }

    /// Inspect only the named durable pending request. A stale queued request
    /// cannot inspect or cancel a successor admitted under another identity.
    pub async fn reconcile(
        &self,
        expected: [u8; 32],
    ) -> Result<CellGenerationReceiptV2, CellGenerationErrorV2> {
        self.call(|response| GenerationCommand::Reconcile { expected, response })
            .await
    }

    pub async fn cancel(&self, expected: [u8; 32]) -> Result<(), CellGenerationErrorV2> {
        self.call(|response| GenerationCommand::Cancel { expected, response })
            .await
    }

    pub async fn snapshot(&self) -> Result<CellRuntimeSnapshotV2, CellGenerationErrorV2> {
        self.call(GenerationCommand::Snapshot).await
    }

    /// Read one owner cut containing state, recorded costs and unresolved work
    /// and delivery. Separate RPC reads cannot provide this atomic observation.
    pub async fn observe_generation(
        &self,
    ) -> Result<CellGenerationObservationV1, CellGenerationErrorV2> {
        self.call(GenerationCommand::ObserveGeneration).await
    }

    pub async fn pending_request(
        &self,
    ) -> Result<Option<CellGenerationRequestV2>, CellGenerationErrorV2> {
        self.call(GenerationCommand::PendingRequest).await
    }

    pub async fn pending_output(&self) -> Result<Option<CellOutputChunkV2>, CellGenerationErrorV2> {
        self.call(GenerationCommand::PendingOutput).await
    }

    /// Recorded cost only; use `observe_generation` for episode completeness.
    pub async fn task_cost(&self) -> Result<CellTaskCostV2, CellGenerationErrorV2> {
        self.call(GenerationCommand::TaskCost).await
    }

    /// Submit one metering observation to the existing owner. The owner checks
    /// task/source identity, capacity and immutable replay before committing it.
    pub async fn record_cost(&self, entry: CellCostEntryV2) -> Result<(), CellGenerationErrorV2> {
        Self::validate_cost_entry(&entry)?;
        self.call(|response| GenerationCommand::RecordCost {
            entry: Box::new(entry),
            response,
        })
        .await
    }

    fn validate_cost_entry(entry: &CellCostEntryV2) -> Result<(), CellGenerationErrorV2> {
        if let CellCostAccountingV2::InclusiveEnvelope {
            exclusive_event_ids,
        } = &entry.accounting
            && exclusive_event_ids.len() > 256
        {
            return Err(CellGenerationErrorV2::Capacity);
        }
        Ok(())
    }

    /// Record the transport's exact acknowledgement for already committed
    /// bytes. Calling this method does not itself deliver or publish output.
    pub async fn acknowledge(
        &self,
        chunk: CellOutputChunkV2,
        acknowledgement: [u8; 32],
        cost: CellTaskCostV2,
    ) -> Result<(), CellGenerationErrorV2> {
        StableId::new(&chunk.operation_id).map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        if chunk.bytes.len() > self.max_delta_bytes
            || cost.entries().len() > self.max_ack_cost_entries
        {
            return Err(CellGenerationErrorV2::Capacity);
        }
        cost.validate()
            .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        self.call(|response| GenerationCommand::Acknowledge {
            delivery: Box::new(OutputAcknowledgement {
                chunk,
                acknowledgement,
                cost,
            }),
            response,
        })
        .await
    }

    /// Close this journal's admission durably. Pending computation and output
    /// remain available through their original readback and acknowledgement.
    pub async fn drain(&self) -> Result<bool, CellGenerationErrorV2> {
        self.call(GenerationCommand::Drain).await
    }

    pub async fn resume(&self) -> Result<(), CellGenerationErrorV2> {
        self.call(GenerationCommand::Resume).await
    }

    async fn call<T>(
        &self,
        command: impl FnOnce(Response<T>) -> GenerationCommand,
    ) -> Result<T, CellGenerationErrorV2> {
        let (response, receive) = oneshot::channel();
        self.sender
            .try_send(command(response))
            .map_err(|error| match error {
                mpsc::error::TrySendError::Full(_) => CellGenerationErrorV2::Capacity,
                mpsc::error::TrySendError::Closed(_) => CellGenerationErrorV2::Unavailable,
            })?;
        receive
            .await
            .map_err(|_| CellGenerationErrorV2::CommitUncertain)?
    }
}

pub struct NeuronGenerationRuntimeBootstrapV2 {
    identity: AgentdIdentity,
    pub(crate) owner: Box<dyn GenerationRuntimeOwner>,
    pub(crate) receiver: mpsc::Receiver<GenerationCommand>,
    pub(crate) projection: Arc<NeuronGenerationProjection>,
    control_endpoint: Option<mpsc::Sender<GenerationCommand>>,
    native_owner_lifetime: Arc<custody::GenerationOwnerLifetime>,
    // Keep the original process owner locked until the actual journal/control
    // owner and its queued work are dropped, including cancellation before join.
    process_writer_lifetime: Option<Arc<std::fs::File>>,
}

/// Consume one exclusive journal and its already admitted control adapter.
///
/// The synchronous adapter must implement bounded control RPC, dispatch and
/// readback, with independently cancellable work behind that boundary. Running
/// an unbounded native model call here cannot provide responsive cancellation.
/// Its own native entry still validates its live deadline and reservation. The
/// clock retains one epoch across reopening; it is not caller-supplied per job.
/// This constructor confers no adoption or external-effect authority.
pub fn neuron_generation_channel_v2<W, P, C>(
    identity: &AgentdIdentity,
    journal: CellGenerationJournalV2<W>,
    inference_control: P,
    clock: C,
    capacity: usize,
) -> Result<
    (
        NeuronGenerationRuntimeHandleV2,
        NeuronGenerationRuntimeBootstrapV2,
    ),
    AgentdError,
>
where
    W: AnchorWitnessStore + Send + 'static,
    P: CellGenerationControlPortV2 + Send + 'static,
    C: FnMut() -> u64 + Send + 'static,
{
    neuron_generation_channel_with_learning_v2(
        identity,
        journal,
        inference_control,
        clock,
        capacity,
        #[cfg(unix)]
        GenerationLearningPublicationV1::Unpublished,
    )
}

pub(crate) fn neuron_generation_channel_with_learning_v2<W, P, C>(
    identity: &AgentdIdentity,
    journal: CellGenerationJournalV2<W>,
    inference_control: P,
    clock: C,
    capacity: usize,
    #[cfg(unix)] learning_publication: GenerationLearningPublicationV1,
) -> Result<
    (
        NeuronGenerationRuntimeHandleV2,
        NeuronGenerationRuntimeBootstrapV2,
    ),
    AgentdError,
>
where
    W: AnchorWitnessStore + Send + 'static,
    P: CellGenerationControlPortV2 + Send + 'static,
    C: FnMut() -> u64 + Send + 'static,
{
    if !(1..=64).contains(&capacity) {
        return Err(AgentdError::Invalid(
            "generation service requires a 1..64 command queue".into(),
        ));
    }
    let generation = Generation::new(identity.spawn_generation)
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
    let snapshot = journal
        .snapshot()
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
    if snapshot.scope.agent_id != identity.agent_id.as_str() {
        return Err(AgentdError::GenerationFenced(
            "generation journal belongs to another agent".into(),
        ));
    }
    let opening_checkpoint = journal
        .continuity_checkpoint()
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
    let manifest = journal.manifest();
    let (sender, receiver) = mpsc::channel(capacity);
    let projection = Arc::new(NeuronGenerationProjection::new(
        generation,
        /*predecessor*/ None,
        opening_checkpoint,
        sender.downgrade(),
    ));
    let handle = NeuronGenerationRuntimeHandleV2 {
        sender,
        scope: snapshot.scope.clone(),
        manifest_digest: snapshot.manifest_digest,
        max_input_bytes: manifest.max_input_bytes as usize,
        max_state_bytes: manifest.max_state_bytes as usize,
        max_prefix_bytes: manifest.max_prefix_bytes as usize,
        max_delta_bytes: manifest.max_delta_bytes as usize,
        max_ack_cost_entries: manifest.max_ack_cost_entries as usize,
    };
    let owner = Box::new(BoundGenerationOwner {
        owner: AgentdNeuronGenerationOwnerV2::new(journal, inference_control),
        clock,
        #[cfg(unix)]
        learning_publication,
    });
    let native_owner_lifetime = Arc::new(custody::GenerationOwnerLifetime::new(owner));
    let owner = Box::new(custody::RetainedGenerationOwner::new(Arc::clone(
        &native_owner_lifetime,
    )));
    Ok((
        handle,
        NeuronGenerationRuntimeBootstrapV2 {
            identity: identity.clone(),
            owner,
            receiver,
            projection,
            control_endpoint: None,
            native_owner_lifetime,
            process_writer_lifetime: None,
        },
    ))
}

impl NeuronGenerationRuntimeBootstrapV2 {
    pub(crate) fn with_process_writer(
        mut self,
        writer: Arc<std::fs::File>,
    ) -> Result<Self, AgentdError> {
        if let Some(previous) = &self.process_writer_lifetime
            && !Arc::ptr_eq(previous, &writer)
        {
            return Err(AgentdError::GenerationFenced(
                "generation bootstrap process writer changed".into(),
            ));
        }
        self.native_owner_lifetime
            .bind_process_writer(Arc::clone(&writer))?;
        self.process_writer_lifetime = Some(writer);
        Ok(self)
    }

    // The weak owner avoids a runtime/worker cycle. The second value holds only
    // the original process File slot through the control actor's actual join.
    #[cfg(target_os = "linux")]
    pub(crate) fn native_lifetime_resources(
        &self,
    ) -> (std::sync::Weak<dyn Send + Sync>, Arc<dyn Send + Sync>) {
        let owner = Arc::clone(&self.native_owner_lifetime);
        let owner: Arc<dyn Send + Sync> = owner;
        (
            Arc::downgrade(&owner),
            self.native_owner_lifetime.writer_resource(),
        )
    }

    /// Explicitly expose bounded commands through this Agentd's private control
    /// socket. The service retains the sender only for its own lifetime. This
    /// grants no model adoption, remote transport or publication authority.
    pub fn with_control_endpoint(mut self) -> Result<Self, AgentdError> {
        let sender = self.projection.command_sender.upgrade().ok_or_else(|| {
            AgentdError::Protocol("generation command channel is already closed".into())
        })?;
        self.projection.enable_control();
        self.control_endpoint = Some(sender);
        Ok(self)
    }

    /// An explicitly admitted host service replacement, after the same owner
    /// has drained and reopened. These execution generations are independent
    /// of the Cell's model/state generation and are not adoption evidence.
    pub fn with_service_generation(
        mut self,
        generation: Generation,
        expected_predecessor: Option<Generation>,
    ) -> Result<Self, AgentdError> {
        if expected_predecessor.is_some_and(|previous| generation <= previous) {
            return Err(AgentdError::Invalid(
                "generation service replacement must advance".into(),
            ));
        }
        self.projection = Arc::new(NeuronGenerationProjection::new(
            generation,
            expected_predecessor,
            self.projection.opening_checkpoint,
            self.projection.command_sender.clone(),
        ));
        if self.control_endpoint.is_some() {
            self.projection.enable_control();
        }
        Ok(self)
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if &self.identity != identity {
            return Err(AgentdError::GenerationFenced(
                "generation bootstrap differs from Agentd identity".into(),
            ));
        }
        Ok(())
    }

    pub(crate) fn attach(&self, state: &AgentdState) -> Result<(), AgentdError> {
        self.require_identity(state.identity())?;
        if self.owner.continuity_checkpoint()? != self.projection.opening_checkpoint {
            return Err(AgentdError::Protocol(
                "generation bootstrap journal changed before attachment".into(),
            ));
        }
        state.attach_neuron_generation(Arc::clone(&self.projection))
    }
}

#[cfg(test)]
#[path = "neuron_generation_runtime_test_support.rs"]
pub(crate) mod test_support;

#[cfg(test)]
#[path = "neuron_generation_runtime_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "neuron_generation_process_writer_tests.rs"]
mod process_writer_tests;
