//! The registered runtime's explicit physical continuation.
//! Weak startup references avoid retaining a second permanent writer owner.

use super::*;
use std::fs::File;
use std::sync::Weak;

pub(super) struct PhysicalRuntimeBindingV1 {
    host: Arc<dyn crate::AgentdIntelligencePhysicalHostV1>,
    state: Weak<AgentdState>,
    writer: Weak<File>,
}

pub(super) struct PhysicalOwnerCustodyV1 {
    pub(super) state: Arc<AgentdState>,
    pub(super) writer: Arc<File>,
}

pub(super) struct CanonicalAdmissionWorkV1 {
    pub(super) record: RunStartRecordV1,
    pub(super) intuition_product: Option<crate::AgentdIntuitionProductInvocationV1>,
    pub(super) intuition_request: codex_hepta_intuition::CalibratedDecisionRequestV1,
    pub(super) episode_id: StableId,
    pub(super) run_snapshot_digest: Digest32,
    pub(super) outcome: crate::AgentdIntelligenceProductOutcomeV1,
}

impl AgentdState {
    pub(crate) fn attach_physical_runtime(
        self: &Arc<Self>,
        writer: &Arc<File>,
        host: Arc<dyn crate::AgentdIntelligencePhysicalHostV1>,
    ) -> Result<(), AgentdError> {
        self.require_physical_owners(&host)?;
        self.physical_runtime
            .set(PhysicalRuntimeBindingV1 {
                host,
                state: Arc::downgrade(self),
                writer: Arc::downgrade(writer),
            })
            .map_err(|_| invalid("physical runtime is already attached"))
    }

    fn require_physical_owners(
        &self,
        host: &Arc<dyn crate::AgentdIntelligencePhysicalHostV1>,
    ) -> Result<(), AgentdError> {
        let runner = self
            .intelligence_product
            .get()
            .ok_or_else(|| invalid("physical canonical runner is absent"))?;
        let policy = self
            .intuition_policy
            .get()
            .ok_or_else(|| invalid("physical policy owner is absent"))?;
        let recording = policy
            .learning_recording_owner()
            .map_err(|e| invalid(&format!("physical policy recording: {e}")))?;
        if self.intelligence_invocation.get().is_none()
            || !Arc::ptr_eq(runner, host.runner())
            || !Arc::ptr_eq(&recording, host.learning())
        {
            return Err(invalid("physical owner identity changed"));
        }
        Ok(())
    }

    pub(super) fn physical_owner_custody(&self) -> Result<PhysicalOwnerCustodyV1, AgentdError> {
        let binding = self
            .physical_runtime
            .get()
            .ok_or_else(|| invalid("physical runtime is absent"))?;
        self.require_physical_owners(&binding.host)?;
        let state = binding
            .state
            .upgrade()
            .ok_or_else(|| invalid("original runtime has stopped"))?;
        let writer = binding
            .writer
            .upgrade()
            .ok_or_else(|| invalid("original registered writer has retired"))?;
        if !std::ptr::eq(self, Arc::as_ptr(&state)) {
            return Err(invalid("physical runtime owner differs"));
        }
        Ok(PhysicalOwnerCustodyV1 { state, writer })
    }

    pub(crate) fn require_physical_run_current(
        &self,
        record: &RunStartRecordV1,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
    ) -> Result<(), AgentdError> {
        self.require_current_policy_run_start(record)?;
        prepared
            .require_run_start(record)
            .map_err(|e| invalid(&format!("original physical RunStart: {e}")))?;
        Ok(())
    }

    pub(crate) fn observe_physical_terminal(
        &self,
        handoff: &RunReceipt,
        phase: crate::RunPhase,
    ) -> Result<RunReceipt, AgentdError> {
        if !matches!(
            phase,
            crate::RunPhase::Succeeded | crate::RunPhase::Failed | crate::RunPhase::Cancelled
        ) {
            return Err(invalid("physical terminal phase is absent"));
        }
        let terminal = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run(&handoff.run_id)
            .ok_or_else(|| invalid("original run is absent"))?;
        if !terminal.terminal_observed
            || terminal.phase != phase
            || terminal.run_id != handoff.run_id
            || terminal.revision <= handoff.revision
            || terminal.authority_epoch != handoff.authority_epoch
            || terminal.generation != handoff.generation
            || terminal.fence_digest != handoff.fence_digest
            || terminal.deadline_ms != handoff.deadline_ms
            || terminal.context_digest != handoff.context_digest
            || terminal.compilation_receipt_digest != handoff.compilation_receipt_digest
        {
            return Err(invalid(
                "physical terminal differs from the original handoff",
            ));
        }
        Ok(terminal)
    }

    pub(crate) async fn complete_physical_intelligence(
        &self,
        original: &RunStartRecordV1,
        admission: &crate::CanonicalIntuitionAdmissionV2,
    ) -> Result<Option<crate::AgentdIntelligencePhysicalReceiptV1>, AgentdError> {
        let Some(binding) = self.physical_runtime.get() else {
            return Ok(None);
        };
        if !matches!(
            admission.outcome(),
            crate::AgentdIntelligenceAdmittedOutcomeV1::Ready { .. }
        ) {
            return Ok(None);
        }
        let custody = self.physical_owner_custody()?;
        let host = Arc::clone(&binding.host);
        let run = crate::AgentdIntelligencePhysicalRunV1 {
            admission: admission.clone(),
            original: original.clone(),
            runner: Arc::clone(host.runner()),
            learning: Arc::clone(host.learning()),
            state: custody.state,
            _writer_custody: custody.writer,
        };
        run.require_current()
            .map_err(|e| physical_error(run.fail(e)))?;
        let deadline = run
            .original_deadline()
            .map_err(|e| physical_error(run.fail(e)))?;
        let (mut observation, completed) = crate::AgentdIntelligenceIoObservationV1::channel();
        // This task owns the run and its original File even if the request is
        // cancelled. The native driver uses the retained cutoff and performs its
        // original bounded interrupt/settlement; no timeout starts a new turn.
        let _completion = tokio::spawn(async move {
            let result = host.execute(run).await;
            let _ = completed.send(Ok(result));
        });
        let result = tokio::time::timeout_at(
            tokio::time::Instant::from_std(deadline),
            observation.wait_result(),
        )
        .await;
        let receipt = match result {
            Ok(Ok(Ok(receipt))) => receipt,
            Ok(Ok(Err(error))) => return Err(physical_error(error)),
            Ok(Err(source)) => {
                return Err(physical_error(
                    crate::AgentdIntelligencePhysicalErrorV1::WorkerFailed {
                        admission: Box::new(admission.clone()),
                        source,
                    },
                ));
            }
            Err(_) => {
                return Err(physical_error(
                    crate::AgentdIntelligencePhysicalErrorV1::Pending {
                        admission: Box::new(admission.clone()),
                        observation,
                    },
                ));
            }
        };
        if receipt.terminal().admission() != admission {
            return Err(physical_error(
                crate::AgentdIntelligencePhysicalErrorV1::Native {
                    admission: Box::new(admission.clone()),
                    source: Box::new(invalid("physical host returned another admission")),
                },
            ));
        }
        Ok(Some(receipt))
    }

    /// Preserve the original captured value through authenticated policy commit.
    /// A handoff failure retains that exact receipt and never authorizes replay.
    pub(super) fn finish_canonical_observed_owner_work(
        &self,
        work: CanonicalAdmissionWorkV1,
        original: Option<crate::AgentdObservedInvocationInputV1>,
    ) -> Result<crate::CanonicalIntuitionAdmissionV2, AgentdError> {
        let observation = match (self.cell_learning_observation_owner.get(), original) {
            (Some(owner), Some(input)) => {
                owner.require_identity(&self.identity)?;
                if self
                    .intuition_policy
                    .get()
                    .is_none_or(|host| !host.is_product_ready())
                {
                    return Err(invalid(
                        "cell learning authenticated policy owner is absent",
                    ));
                }
                Some((owner, input))
            }
            (Some(_), None) => {
                return Err(invalid("cell learning original capture is absent"));
            }
            (None, _) => None,
        };
        let run_id = work.record.snapshot.run_id.clone();
        let admission = self.finish_canonical_owner_work(work)?;
        if let Some((owner, input)) = observation {
            let receipt = admission
                .policy_receipt()
                .ok_or_else(|| invalid("cell learning authenticated policy receipt is absent"))?;
            owner
                .observe(&self.identity, &run_id, input, receipt)
                .map_err(|source| {
                    AgentdError::from(
                        crate::AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy {
                            receipt: Box::new(receipt.clone()),
                            source: Box::new(source),
                        },
                    )
                })?;
        }
        Ok(admission)
    }

    pub(super) fn finish_canonical_owner_work(
        &self,
        work: CanonicalAdmissionWorkV1,
    ) -> Result<crate::CanonicalIntuitionAdmissionV2, AgentdError> {
        let CanonicalAdmissionWorkV1 {
            record,
            intuition_product,
            intuition_request,
            episode_id,
            run_snapshot_digest,
            outcome,
        } = work;
        let record = &record;
        let authenticated_intuition =
            crate::intuition_policy_serving::authenticate_canonical_intuition(
                self,
                intuition_product,
                intuition_request,
                episode_id,
                run_snapshot_digest,
                &outcome,
                || {
                    let now = self.require_current_policy_run_start(record)?;
                    if let crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &outcome {
                        prepared.require_run_start_budget().map_err(|error| {
                            AgentdError::Protocol(format!("canonical remaining budget: {error}"))
                        })?;
                    }
                    Ok(now)
                },
            )?;

        // All fallible operations after policy commit stay inside this result.
        // The final conversion retains the receipt on every failure, including
        // either freshness check, run-lock acquisition and context attachment.
        let admission = (|| match outcome {
            crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                // Authentication may have consumed the narrower canonical budget.
                prepared.require_run_start_budget().map_err(|error| {
                    AgentdError::Protocol(format!("canonical remaining budget: {error}"))
                })?;
                let first_now = self.require_current_policy_run_start(record)?;
                let second_now = self.require_current_policy_run_start(record)?;
                let now_ms = first_now.max(second_now);
                let mut runs = self.runs.lock().map_err(poisoned_state)?;
                // Do not acquire State/Fleet/AuthBus locks while holding runs.
                // Recheck both retained time boundaries after this final lock wait.
                let run_receipt = prepared
                    .admit_revalidated_run_start(&mut runs, record, now_ms)
                    .map_err(|error| match error {
                        crate::AgentdIntelligenceProductError::TimedOut => {
                            run_error(AgentRunError::InvalidDeadline)
                        }
                        crate::AgentdIntelligenceProductError::Run(source) => run_error(source),
                        source => {
                            AgentdError::Protocol(format!("original RunStart admission: {source}"))
                        }
                    })?;
                self.track_intelligence_receipt(&run_receipt);
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
                    prepared,
                    run_receipt,
                })
            }
            crate::AgentdIntelligenceProductOutcomeV1::Abstained => {
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Abstained)
            }
            crate::AgentdIntelligenceProductOutcomeV1::SlowPath => {
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::SlowPath)
            }
        })();
        crate::intuition_policy_service::finish_canonical_admission(
            admission,
            authenticated_intuition,
        )
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Protocol(format!("agentd.intelligence.physical: {message}"))
}

fn physical_error(error: crate::AgentdIntelligencePhysicalErrorV1) -> AgentdError {
    crate::AgentdIntuitionServiceErrorV1::Physical(Box::new(error)).into()
}

/// The registered runtime's original weak custody, including nonphysical hosts.
pub(super) struct InvocationRuntimeBindingV1 {
    state: Weak<AgentdState>,
    writer: Weak<File>,
}

impl AgentdState {
    pub(crate) fn attach_invocation_runtime(
        self: &Arc<Self>,
        writer: &Arc<File>,
    ) -> Result<(), AgentdError> {
        self.invocation_runtime
            .set(InvocationRuntimeBindingV1 {
                state: Arc::downgrade(self),
                writer: Arc::downgrade(writer),
            })
            .map_err(|_| invalid("invocation runtime is already attached"))
    }

    pub(super) fn invocation_owner_custody(
        &self,
    ) -> Result<Option<PhysicalOwnerCustodyV1>, AgentdError> {
        let Some(binding) = self.invocation_runtime.get() else {
            return Ok(None);
        };
        let state = binding
            .state
            .upgrade()
            .ok_or_else(|| invalid("original invocation runtime has stopped"))?;
        let writer = binding
            .writer
            .upgrade()
            .ok_or_else(|| invalid("original invocation writer has retired"))?;
        if !std::ptr::eq(self, Arc::as_ptr(&state)) {
            return Err(invalid("invocation runtime owner differs"));
        }
        Ok(Some(PhysicalOwnerCustodyV1 { state, writer }))
    }

    pub(super) fn finish_canonical_semantic_owner_work(
        &self,
        work: CanonicalAdmissionWorkV1,
        original: Option<crate::AgentdObservedInvocationInputV1>,
        semantic: crate::cell_semantic_binding::ObservedSemanticSourceV1,
        context: crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<crate::CanonicalIntuitionAdmissionV2, AgentdError> {
        context.require_record(&work.record)?;
        context.require_writer()?;
        let owner = self
            .cell_learning_observation_owner
            .get()
            .ok_or_else(|| invalid("semantic learning observation owner is absent"))?;
        let input =
            original.ok_or_else(|| invalid("semantic learning original capture is absent"))?;
        owner.require_identity(&self.identity)?;
        if self
            .intuition_policy
            .get()
            .is_none_or(|host| !host.is_product_ready())
        {
            return Err(invalid(
                "semantic learning authenticated policy owner is absent",
            ));
        }
        let run_id = work.record.snapshot.run_id.clone();
        let admission = self.finish_canonical_owner_work(work)?;
        let receipt = admission
            .policy_receipt()
            .ok_or_else(|| invalid("semantic learning authenticated policy receipt is absent"))?;
        // A late observation preserves the actual committed receipt. It never
        // retries the policy append or turns the prediction into an outcome.
        context
            .require_live()
            .and_then(|()| {
                owner.observe_with_semantics(
                    &self.identity,
                    &run_id,
                    input,
                    receipt,
                    Some(semantic),
                )
            })
            .map_err(|source| {
                AgentdError::from(
                    crate::AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy {
                        receipt: Box::new(receipt.clone()),
                        source: Box::new(source),
                    },
                )
            })?;
        Ok(admission)
    }
}
