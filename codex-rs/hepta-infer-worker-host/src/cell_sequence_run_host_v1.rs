//! Installed run ownership for the existing Cell/Reader execution path.
//!
//! Installation consumes the original population, feature worker and inference
//! control. It does not select/admit sources, issue grants, reserve quota,
//! activate Agentd or reinterpret a native text turn as a feature operation.
//! The host retains the original table, files and Cell clock epoch on reopen.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::ControlReceipt;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::RequestRecord;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellDeferredPreparationV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellOwnerSnapshotV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::StableId;

use super::CellSequenceBridgeErrorV1;
use super::CellSequenceDispatchV1;
use super::SequenceReaderHostV2;
use crate::CellSequenceReaderV1;
use crate::CellSequenceReadoutV1;
use crate::SequenceReaderPlanContextV1;
use crate::SequenceReaderProviderV1;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;

/// One unadmitted operation belonging to one live installed host. The exact
/// plan is descriptive input to the existing admission owner, not authority.
/// Dropping/reopening the host invalidates outstanding unadmitted tokens.
pub struct CellSequenceRunPreparedV1 {
    incarnation: Arc<()>,
    prepared: CellPreparedDispatchV1,
    context: SequenceReaderPlanContextV1,
    plan: NeuronFeaturePlanV2,
}

impl CellSequenceRunPreparedV1 {
    pub fn plan(&self) -> &NeuronFeaturePlanV2 {
        &self.plan
    }

    pub fn context(&self) -> &SequenceReaderPlanContextV1 {
        &self.context
    }
}

/// Exact completed operations do not become new proposals.
pub enum CellSequenceRunPreparationV1 {
    Ready(Box<CellSequenceRunPreparedV1>),
    Replayed(Box<CellDecisionReceiptV1>),
}

/// A selected Cell in the original complete population, with one fixed Reader,
/// one worker/verifier, one inference writer and its original monotonic clock.
/// Borrowing this owner mutably serializes its operations. No writer or source
/// can be replaced during its lifetime; the full population table is retained.
pub struct CellSequenceRunHostV1<W: AnchorWitnessStore, C> {
    run: CellPopulationRunV1<W>,
    host: SequenceReaderHostV2,
    control: DurableInferenceControl,
    provider: SequenceReaderProviderV1,
    scope: CellScopeV1,
    readout: CellSequenceReadoutV1,
    clock_micros: C,
    incarnation: Arc<()>,
}

impl<W: AnchorWitnessStore, C: FnMut() -> u64> CellSequenceRunHostV1<W, C> {
    /// The caller supplies already selected real owners and material. This
    /// installation does not establish source provenance or current leases.
    /// Expired material may still be installed for original-history recovery.
    /// Every new computation retains the original worker/FinalUse checks.
    pub fn install(
        run: CellPopulationRunV1<W>,
        host: SequenceReaderHostV2,
        control: DurableInferenceControl,
        provider: SequenceReaderProviderV1,
        scope: CellScopeV1,
        readout: CellSequenceReadoutV1,
        clock_micros: C,
    ) -> Result<Self, CellSequenceBridgeErrorV1> {
        let snapshot = run
            .snapshot(&scope)
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        if host.worker.scope_digest != scope.digest() {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        CellSequenceReaderV1::bind(&provider, readout.clone(), snapshot.source_frontier)
            .map_err(CellSequenceBridgeErrorV1::Provider)?;
        Ok(Self {
            run,
            host,
            control,
            provider,
            scope,
            readout,
            clock_micros,
            incarnation: Arc::new(()),
        })
    }

    /// Forward an authenticated host's actual admission to the same writer.
    /// No reservation, assignment or authority is derived from the Cell token.
    pub fn submit_inference(
        &mut self,
        now_ms: u64,
        request: InferenceRequest,
    ) -> Result<ControlReceipt, Error> {
        self.control.submit(now_ms, request)
    }

    pub fn reserve_inference(
        &mut self,
        now_ms: u64,
        request_id: &str,
        expected_revision: u64,
        reservation: Reservation,
    ) -> Result<ControlReceipt, Error> {
        self.control
            .reserve(now_ms, request_id, expected_revision, reservation)
    }

    pub fn assign_inference(
        &mut self,
        request_id: &str,
        expected_revision: u64,
        assignment: Assignment,
    ) -> Result<ControlReceipt, Error> {
        self.control
            .assign(request_id, expected_revision, assignment)
    }

    pub fn cancel_inference(
        &mut self,
        request_id: &str,
        expected_revision: u64,
    ) -> Result<ControlReceipt, Error> {
        self.control.cancel(request_id, expected_revision)
    }

    pub fn inference_record(&self, request_id: &str) -> Option<&RequestRecord> {
        self.control.get(request_id)
    }

    pub fn snapshot(&self) -> Result<CellOwnerSnapshotV1, CellSequenceBridgeErrorV1> {
        self.run
            .snapshot(&self.scope)
            .map_err(CellSequenceBridgeErrorV1::Cell)
    }

    /// Encode from the current witnessed state and fixed source. The caller
    /// supplies a real reservation selection and deadline; scope, NDU, worker
    /// and request identities come from the held owner and actual preparation.
    /// Preparation samples this owner's clock. For clock-free exact historical
    /// readback use recover_existing with the original operation/context.
    pub fn prepare(
        &mut self,
        input: CellStepInputV1,
        reservation_id: StableId,
        deadline_unix_ms: u64,
    ) -> Result<CellSequenceRunPreparationV1, CellSequenceBridgeErrorV1> {
        if input.scope != self.scope {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        let snapshot = self.snapshot()?;
        let reader = CellSequenceReaderV1::bind(
            &self.provider,
            self.readout.clone(),
            snapshot.source_frontier,
        )
        .map_err(CellSequenceBridgeErrorV1::Provider)?;
        let prepared = match self
            .run
            .prepare_deferred_step(&reader, input, (self.clock_micros)())
            .map_err(CellSequenceBridgeErrorV1::Cell)?
        {
            CellDeferredPreparationV1::Replayed(receipt) => {
                return Ok(CellSequenceRunPreparationV1::Replayed(receipt));
            }
            CellDeferredPreparationV1::Ready(prepared) => *prepared,
        };
        reader
            .validate_prepared(&prepared)
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        let context = SequenceReaderPlanContextV1 {
            request_id: prepared.feature_request().request_id,
            worker_id: self.host.worker.worker_id.clone(),
            reservation_id,
            deadline_unix_ms,
            scope_digest: self.scope.digest(),
            ndu_snapshot_digest: prepared.input().ndu_snapshot_digest,
        };
        let plan = reader
            .freeze_cell_plan(&prepared.feature_request(), &context)
            .map_err(CellSequenceBridgeErrorV1::Provider)?;
        Ok(CellSequenceRunPreparationV1::Ready(Box::new(
            CellSequenceRunPreparedV1 {
                incarnation: Arc::clone(&self.incarnation),
                prepared,
                context,
                plan,
            },
        )))
    }

    /// Consume only this live owner's unadmitted token. The original bridge
    /// requires the exact Assigned control state, checks the current Cell
    /// frontier, records pending, obtains FinalUse, computes and commits.
    /// The supplied independently opened attempt file is retained by the host
    /// at its original path across cancellation/restart; it is never recreated
    /// here. Cancellation after pending requires recover_existing, not reissue.
    pub async fn execute(
        &mut self,
        prepared: CellSequenceRunPreparedV1,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        self.execute_guarded(prepared, attempt_file, resources, || Ok(()))
            .await
    }

    /// Enforce an already-existing caller cutoff before admission and again at
    /// the native callback after issuer await. The original Cell clock is never
    /// rewritten to express this independent orchestration deadline.
    pub async fn execute_before(
        &mut self,
        prepared: CellSequenceRunPreparedV1,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
        deadline: std::time::Instant,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        self.execute_guarded(prepared, attempt_file, resources, || {
            if std::time::Instant::now() >= deadline {
                Err(CellExecutionError::DeadlineExceeded)
            } else {
                Ok(())
            }
        })
        .await
    }

    async fn execute_guarded(
        &mut self,
        prepared: CellSequenceRunPreparedV1,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
        require_live: impl FnMut() -> Result<(), CellExecutionError>,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        if !Arc::ptr_eq(&self.incarnation, &prepared.incarnation) {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::CommitConflict,
            ));
        }
        let snapshot = self.snapshot()?;
        let reader = CellSequenceReaderV1::bind(
            &self.provider,
            self.readout.clone(),
            snapshot.source_frontier,
        )
        .map_err(CellSequenceBridgeErrorV1::Provider)?;
        self.host
            .dispatch_prepared_cell_guarded(
                &mut self.run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &prepared.context,
                    control: &mut self.control,
                    attempt_file,
                    resources,
                    prepared: prepared.prepared,
                },
                &mut self.clock_micros,
                require_live,
            )
            .await
    }

    /// Read the original Cell/control/worker facts. A completed operation
    /// returns its exact receipt without sampling the clock or contacting the
    /// issuer. Missing facts remain pending; recovery cannot dispatch a model.
    pub fn recover_existing(
        &mut self,
        input: CellStepInputV1,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1> {
        if input.scope != self.scope {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        let snapshot = self.snapshot()?;
        let reader = CellSequenceReaderV1::bind(
            &self.provider,
            self.readout.clone(),
            snapshot.source_frontier,
        )
        .map_err(CellSequenceBridgeErrorV1::Provider)?;
        self.host.recover_cell_step(
            &mut self.run,
            &reader,
            context,
            &self.control,
            input,
            &mut self.clock_micros,
        )
    }
}

#[path = "cell_sequence_canonical_owner_v1.rs"]
mod canonical_owner;
pub use canonical_owner::CellSequenceCanonicalOwnerV1;
