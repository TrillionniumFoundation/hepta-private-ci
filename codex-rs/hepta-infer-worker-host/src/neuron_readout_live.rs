//! One selected readout, one dispatched attempt, one original terminal. No setter
//! for a caller-supplied receipt, no signing, and no dispatch on a read.
use crate::final_use_authorizer::NeuronFinalUseEvidenceV1;
use codex_hepta_contracts::FinalUseControlEnvelopeV1;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;

use super::super::CellReconstructionExecutionV1;
use super::super::NeuronHostResourceSampleV1;
use super::super::NeuronMicrobatchExecutionV1;
use super::super::NeuronMicrobatchPlanV1;
use super::super::NeuronMicrobatchWorkerV1;
use super::super::SignedFinalUseGrant;
use super::super::readout_artifact::Result;
use super::Admission;
use super::RegisteredCellReconstructionErrorV1 as Failure;
use super::RegisteredCellReconstructionWorkerV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_neuron::DispatchedNeuronInferenceV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronInferenceDispatchPermitV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronRuntimeConfigV1;

#[path = "neuron_readout_withdrawal.rs"]
mod withdrawal;
pub use withdrawal::RegisteredCellWithdrawalRecorderV1;

type Owner = Arc<Mutex<LearningArtifactOwnerService>>;
struct Completion {
    permit: NeuronInferenceDispatchPermitV1,
    original: CellReconstructionExecutionV1,
    worker: std::sync::Weak<()>,
    basis: withdrawal::Basis,
    retired: Option<codex_hepta_neuron::RecordedNeuronWithdrawalV1>,
    admission: Option<Admission>,
}
type Slot = Arc<OnceLock<Mutex<Completion>>>;

/// The single-use dispatch end; the matching port is installed before starting
/// the Neuron attempt. Dropping either end cannot reopen an issued permit.
pub struct RegisteredCellDispatchV1<O: CellReadoutHostObserverV1> {
    selected: RegisteredCellReconstructionWorkerV1<O>,
    runtime: NeuronRuntimeConfigV1,
    owner: Owner,
    slot: Slot,
    retired_requests: Arc<OnceLock<codex_hepta_neuron::NeuronRetiredRequestViewV1>>,
}

/// Reads the original receipt under the originally captured owner. This is not
/// a cold or distributed recovery mechanism. A bare DTO never selects a slot.
pub struct RegisteredCellReadbackV1 {
    owner: Owner,
    slot: Slot,
    retired_requests: Arc<OnceLock<codex_hepta_neuron::NeuronRetiredRequestViewV1>>,
}

impl<O: CellReadoutHostObserverV1> RegisteredCellDispatchV1<O> {
    #[allow(clippy::too_many_arguments)]
    pub fn load_selected(
        owner: Arc<Mutex<LearningArtifactOwnerService>>,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        ancestors: Vec<ValidatedArtifactManifestV2>,
        selection: SignedArtifactSelectionV1,
        selector: Arc<ArtifactSelectionVerifierV1>,
        definition: &CellDefinitionV1,
        observer: O,
    ) -> Result<(Self, RegisteredCellReadbackV1)> {
        let selected = {
            let live = owner
                .lock()
                .map_err(|_| "original artifact owner unavailable")?;
            RegisteredCellReconstructionWorkerV1::load_selected(
                &live, snapshot, payload, manifest, ancestors, selection, selector, definition,
                observer,
            )?
        };
        let slot = Arc::new(OnceLock::new());
        let retired_requests = Arc::new(OnceLock::new());
        let readback = RegisteredCellReadbackV1 {
            retired_requests: Arc::clone(&retired_requests),
            owner: Arc::clone(&owner),
            slot: Arc::clone(&slot),
        };
        Ok((
            Self {
                selected,
                retired_requests,
                runtime: definition.runtime.clone(),
                owner,
                slot,
            },
            readback,
        ))
    }

    /// The host supplies a real frozen plan and independently signed V1 grant.
    /// Subject, scope, NDU snapshot and epoch are never derived from a feature
    /// digest here. The original worker is the sole claim/intent/terminal owner.
    pub fn execute(
        self,
        permit: NeuronInferenceDispatchPermitV1,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        signed: &SignedFinalUseGrant,
        resources: NeuronHostResourceSampleV1,
    ) -> std::result::Result<NeuronMicrobatchExecutionV1, Failure> {
        self.execute_with_evidence(
            permit,
            worker,
            now_unix_ms,
            plan,
            NeuronFinalUseEvidenceV1::IssuerOnly(signed),
            resources,
        )
    }

    /// Route the delivered independent approvals through the same original worker claim.
    pub fn execute_controlled(
        self,
        permit: NeuronInferenceDispatchPermitV1,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        envelope: &FinalUseControlEnvelopeV1,
        resources: NeuronHostResourceSampleV1,
    ) -> std::result::Result<NeuronMicrobatchExecutionV1, Failure> {
        self.execute_with_evidence(
            permit,
            worker,
            now_unix_ms,
            plan,
            NeuronFinalUseEvidenceV1::Controlled(envelope),
            resources,
        )
    }

    fn execute_with_evidence(
        mut self,
        permit: NeuronInferenceDispatchPermitV1,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        evidence: NeuronFinalUseEvidenceV1<'_>,
        resources: NeuronHostResourceSampleV1,
    ) -> std::result::Result<NeuronMicrobatchExecutionV1, Failure> {
        if let Some(view) = self.retired_requests.get()
            && !view.belongs_to(&worker.metrics)
        {
            return Err(Failure::Admission(
                "different bound worker retirement index".into(),
            ));
        }
        let request = permit.feature_request();
        let [head] = plan.heads.as_slice() else {
            return Err(Failure::Admission("live readout requires one head".into()));
        };
        let ident = plan.snapshot.identity();
        if permit.owner_scope_digest() != ident.scope_digest
            || permit.original_input().subject_id != ident.subject_id
            || permit.original_input().ndu_snapshot_digest != ident.ndu_snapshot_digest
            || request.request_id != head.request_id
            || request.generation != ident.generation
            || request.model_id != self.runtime.model_id
            || request.encoder_digest != ident.encoder_digest
            || request.head_digest != head.head_digest
            || request.weights_digest != self.runtime.weights_digest
            || request.input_digest != ident.source_digest
            || request.feature_vector_q24.as_slice() != plan.snapshot.features_q24()
            || request.expected_output_width != head.expected_width
        {
            return Err(Failure::Admission(
                "frozen plan differs from reserved neuron request".into(),
            ));
        }
        let owner = &self.owner;
        let basis = withdrawal::Basis::from_admission(
            self.selected
                .admission
                .as_ref()
                .ok_or_else(|| Failure::Admission("selected reader closed".into()))?,
        );
        let executed = self.selected.execute_with_check(
            worker,
            now_unix_ms,
            plan,
            evidence,
            resources,
            |admission| {
                permit.check_dispatchable()?;
                {
                    let guard = owner
                        .try_lock()
                        .map_err(|_| "original artifact owner unavailable")?;
                    admission.check(&guard)?;
                }
                permit.check_dispatchable()?;
                Ok(())
            },
        );
        let (original, post_error) = match executed {
            Ok(original) => (original, None),
            Err(Failure::CompletedUnavailable {
                cause,
                historical_execution,
            }) => (*historical_execution, Some(cause)),
            Err(other) => return Err(other),
        };
        if original.execution.plan_digest != plan.digest()
            || verify_neuron_feature_receipt_v1(&request, &original.feature_receipt).is_err()
        {
            return Err(Failure::CompletedUnavailable {
                cause: "original terminal/receipt mismatch".into(),
                historical_execution: Box::new(original),
            });
        }
        let acknowledgement = original.execution.clone();
        let historical_error = post_error.map(|cause| Failure::CompletedUnavailable {
            cause,
            historical_execution: Box::new(original.clone()),
        });
        let completion = Completion {
            worker: Arc::downgrade(&worker.incarnation),
            basis,
            retired: None,
            permit,
            original,
            admission: self.selected.admission.take(),
        };
        // This writer is consumed and never cloned. Preserve the original if
        // an invariant nonetheless refuses the write; no second invocation.
        if let Err(unwritten) = self.slot.set(Mutex::new(completion)) {
            let retained = unwritten
                .into_inner()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            return Err(Failure::CompletedUnavailable {
                cause: "readout slot already sealed".into(),
                historical_execution: Box::new(retained.original),
            });
        }
        historical_error.map_or(Ok(acknowledgement), Err)
    }
}

impl NeuronInferenceControlPort for RegisteredCellReadbackV1 {
    fn execute_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> std::result::Result<NeuronFeatureReceiptV1, NeuronModelError> {
        Err(NeuronModelError::Rejected)
    }
}

struct CheckpointFence {
    owner: Owner,
    slot: Slot,
}

impl codex_hepta_neuron::NeuronCheckpointReadbackFenceV1 for CheckpointFence {
    fn check_current(&self) -> std::result::Result<(), NeuronModelError> {
        let slot = self.slot.get().ok_or(NeuronModelError::Unavailable)?;
        let mut original = slot.try_lock().map_err(|_| NeuronModelError::Unavailable)?;
        revalidate(&mut original, &self.owner)
    }
}

impl CellInferenceReadbackPortV1 for RegisteredCellReadbackV1 {
    fn recorded_withdrawal_for_replacement(
        &self,
        dispatched: &DispatchedNeuronInferenceV1,
        next: &Self,
    ) -> std::result::Result<codex_hepta_neuron::RecordedNeuronWithdrawalV1, NeuronModelError> {
        if !Arc::ptr_eq(&self.owner, &next.owner)
            || Arc::ptr_eq(&self.slot, &next.slot)
            || next.slot.get().is_some()
        {
            return Err(NeuronModelError::Rejected);
        }
        let slot = self.slot.get().ok_or(NeuronModelError::Unavailable)?;
        let original = slot.try_lock().map_err(|_| NeuronModelError::Unavailable)?;
        if !original.permit.belongs_to(dispatched) {
            return Err(NeuronModelError::Rejected);
        }
        let record = original.retired.ok_or(NeuronModelError::Rejected)?;
        let view = next
            .retired_requests
            .get()
            .ok_or(NeuronModelError::Rejected)?;
        if !view
            .contains(&record)
            .map_err(|_| NeuronModelError::Unavailable)?
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(record)
    }
    fn check_before_begin(
        &self,
        input: &codex_hepta_neuron::NeuronModelRequestV1,
    ) -> std::result::Result<(), NeuronModelError> {
        if let Some(view) = self.retired_requests.get()
            && view
                .request_retired(&input.request_id, input.input_digest)
                .map_err(|_| NeuronModelError::Unavailable)?
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(())
    }

    fn checkpoint_fence(
        &self,
        dispatched: &DispatchedNeuronInferenceV1,
    ) -> std::result::Result<
        Option<Arc<dyn codex_hepta_neuron::NeuronCheckpointReadbackFenceV1>>,
        NeuronModelError,
    > {
        let slot = self.slot.get().ok_or(NeuronModelError::Unavailable)?;
        let original = slot.try_lock().map_err(|_| NeuronModelError::Unavailable)?;
        if !original.permit.belongs_to(dispatched) || original.admission.is_none() {
            return Err(NeuronModelError::Rejected);
        }
        Ok(Some(Arc::new(CheckpointFence {
            owner: Arc::clone(&self.owner),
            slot: Arc::clone(&self.slot),
        })))
    }

    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> std::result::Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        Err(NeuronModelError::Rejected)
    }

    fn read_dispatched_feature(
        &mut self,
        dispatched: &DispatchedNeuronInferenceV1,
    ) -> std::result::Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let Some(slot) = self.slot.get() else {
            return Ok(None);
        };
        let mut original = slot.try_lock().map_err(|_| NeuronModelError::Unavailable)?;
        if !original.permit.belongs_to(dispatched) {
            return Err(NeuronModelError::Rejected);
        }
        revalidate(&mut original, &self.owner)?;
        Ok(Some(original.original.feature_receipt.clone()))
    }
}

fn revalidate(
    original: &mut Completion,
    owner: &Owner,
) -> std::result::Result<(), NeuronModelError> {
    let guard = owner
        .try_lock()
        .map_err(|_| NeuronModelError::Unavailable)?;
    let mut admission = original
        .admission
        .take()
        .ok_or(NeuronModelError::Rejected)?;
    original
        .permit
        .check_deadline()
        .map_err(|_| NeuronModelError::Rejected)?;
    admission
        .check(&guard)
        .map_err(|_| NeuronModelError::Rejected)?;
    drop(guard);
    original
        .permit
        .check_deadline()
        .map_err(|_| NeuronModelError::Rejected)?;
    original.admission = Some(admission);
    Ok(())
}
