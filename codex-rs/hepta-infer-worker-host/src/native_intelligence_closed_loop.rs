//! Physical canonical execution through the existing native App Server driver.
//! Configuration supplies FinalUse and independent Observer evidence separately.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use codex_hepta_agentd::AgentdIntelligenceLearningHostV1;
use codex_hepta_agentd::AgentdIntelligenceOutcomeEvidenceV1;
use codex_hepta_agentd::AgentdIntelligencePhysicalErrorV1;
use codex_hepta_agentd::AgentdIntelligencePhysicalFutureV1;
use codex_hepta_agentd::AgentdIntelligencePhysicalHostV1;
use codex_hepta_agentd::AgentdIntelligencePhysicalRunV1;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
use codex_hepta_agentd::RunPhase;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use tokio_util::sync::CancellationToken;

#[path = "native_intelligence_control_owner.rs"]
mod control_owner;

use control_owner::ControlOwner;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeBoundedIntelligenceRunV1;
use super::NativeIntelligenceRunBinding;
use super::NativeRunOutput;
use super::Result;

/// Explicit trusted composition. It owns the original native journal object;
/// it never reopens it, fabricates a FinalUse grant or derives Observer evidence.
pub struct NativeIntelligenceClosedLoopHostV1 {
    driver: AppServerModelDriver,
    control: ControlOwner,
    runner: Arc<AgentdIntelligenceProductRunnerV1>,
    learning: Arc<AgentdIntelligenceLearningHostV1>,
    evidence: Arc<dyn AgentdIntelligenceOutcomeEvidenceV1>,
    maximum_in_flight: usize,
}

impl NativeIntelligenceClosedLoopHostV1 {
    pub fn new(
        driver: AppServerModelDriver,
        control: DurableInferenceControl,
        runner: Arc<AgentdIntelligenceProductRunnerV1>,
        learning: Arc<AgentdIntelligenceLearningHostV1>,
        evidence: Arc<dyn AgentdIntelligenceOutcomeEvidenceV1>,
        maximum_in_flight: usize,
    ) -> Result<Self> {
        if maximum_in_flight == 0 || driver.turn_start_authorizer.is_none() {
            return Err(
                "canonical physical host requires native capacity and FinalUse authority".into(),
            );
        }
        Ok(Self {
            driver,
            control: ControlOwner::new(control),
            runner,
            learning,
            evidence,
            maximum_in_flight,
        })
    }

    async fn execute_original(
        &self,
        run: AgentdIntelligencePhysicalRunV1,
    ) -> std::result::Result<
        codex_hepta_agentd::AgentdIntelligencePhysicalReceiptV1,
        AgentdIntelligencePhysicalErrorV1,
    > {
        let identity = run.identity();
        if self.driver.config.agent_id != identity.agent_id
            || self.driver.config.generation != identity.spawn_generation
            || self.driver.config.agentd_socket != identity.control_socket
        {
            return Err(run.fail("native driver differs from the original Agentd owner"));
        }
        run.require_current().map_err(|e| run.fail(e))?;
        let deadline = run.original_deadline().map_err(|e| run.fail(e))?;
        let handoff = run.handoff().map_err(|e| run.fail(e))?;
        let binding = NativeIntelligenceRunBinding {
            run_id: handoff.run_id.clone(),
            expected_revision: handoff.revision,
            context_digest: handoff
                .context_digest
                .clone()
                .ok_or_else(|| run.fail("original physical context is absent"))?,
            envelope_digest: handoff
                .compilation_receipt_digest
                .clone()
                .ok_or_else(|| run.fail("original physical envelope is absent"))?,
        };
        let prepared = run.prepared().map_err(|e| run.fail(e))?;
        let prompt = prepared
            .prompt_delivery()
            .ok_or_else(|| run.fail("original physical prompt is absent"))?;
        let prompt = std::str::from_utf8(prompt.payload())
            .map_err(|e| run.fail(e))?
            .to_owned();
        let mut control = self
            .control
            .checkout_until(deadline)
            .await
            .map_err(|error| run.fail(error))?;
        // Revalidate after the actual control-owner wait, before reservation.
        run.require_current().map_err(|e| run.fail(e))?;
        let input = NativeBoundedIntelligenceRunV1 {
            admission: NativeAdmission {
                request_id: binding.run_id.clone(),
                maximum_in_flight: self.maximum_in_flight,
            },
            prompt,
            context_query: None,
            intelligence: binding,
            deadline,
            deadline_ms: run.original_deadline_ms(),
        };
        let cancellation = CancellationToken::new();
        let output = {
            let journal = control.journal_mut().map_err(|error| run.fail(error))?;
            let operation = self
                .driver
                .run_intelligence_until(journal, input, &cancellation);
            tokio::pin!(operation);
            let result = tokio::select! {
                biased;
                _ = tokio::time::sleep_until(tokio::time::Instant::from_std(deadline)) => {
                    cancellation.cancel();
                    // Keep the same task, control journal and original writer
                    // through the driver's bounded interrupt and settlement.
                    operation.await
                }
                result = &mut operation => result,
            };
            result.map_err(|e| run.fail(e))?
        };
        let journal = control.journal_mut().map_err(|error| run.fail(error))?;
        let current = journal
            .native_record(&handoff.run_id)
            .ok_or_else(|| run.fail("original native terminal record is absent"))?;
        // Returning a conservative provider fact does not certify a terminal
        // Agentd outcome. Recheck the exact current outbox ACK before evidence
        // or learning can treat that fact as a committed owner outcome.
        super::terminal_publication::ensure_outcome_qualified(current)
            .map_err(|error| run.fail(error))?;
        drop(control);
        // Reuse the actual driver's normalized authority/correlation check.
        // A late provider Completed cannot erase cancellation or owner loss.
        let phase = match super::validation::intelligence_terminal_phase(&output) {
            Ok(codex_hepta_agentd::AgentRunPhase::Succeeded) => RunPhase::Succeeded,
            Ok(codex_hepta_agentd::AgentRunPhase::Failed) => RunPhase::Failed,
            Ok(codex_hepta_agentd::AgentRunPhase::Cancelled) => RunPhase::Cancelled,
            Ok(_) => {
                return Err(run.fail(NativeIntelligenceObservationErrorV1 {
                    observation: output,
                    cause: "unsupported normalized terminal phase".into(),
                }));
            }
            Err(cause) => {
                return Err(run.fail(NativeIntelligenceObservationErrorV1 {
                    observation: output,
                    cause,
                }));
            }
        };
        let provider_terminal_digest =
            super::validation::native_provider_terminal_digest_v1(&output)
                .map_err(|error| run.fail(error))?;
        run.record_outcome(phase, provider_terminal_digest, Arc::clone(&self.evidence))
            .await
    }
}

impl AgentdIntelligencePhysicalHostV1 for NativeIntelligenceClosedLoopHostV1 {
    fn runner(&self) -> &Arc<AgentdIntelligenceProductRunnerV1> {
        &self.runner
    }
    fn learning(&self) -> &Arc<AgentdIntelligenceLearningHostV1> {
        &self.learning
    }
    fn execute(
        &self,
        run: AgentdIntelligencePhysicalRunV1,
    ) -> AgentdIntelligencePhysicalFutureV1<'_> {
        Box::pin(self.execute_original(run))
    }
}

/// Preserve the actual normalized nonterminal result for recovery. Its display
/// is intentionally stable and does not print provider output or credentials.
#[derive(Debug)]
pub struct NativeIntelligenceObservationErrorV1 {
    pub observation: NativeRunOutput,
    pub cause: Box<dyn StdError + Send + Sync>,
}
impl fmt::Display for NativeIntelligenceObservationErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("native canonical execution did not observe an exact terminal")
    }
}
impl StdError for NativeIntelligenceObservationErrorV1 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        Some(self.cause.as_ref())
    }
}
