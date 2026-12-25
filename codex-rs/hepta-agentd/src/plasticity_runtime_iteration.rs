//! Explicitly enabled self-iteration commands on the existing two owner queues.
//!
//! Product and terminal files are separate durability domains. A product error
//! may follow a registry write or an anchor failure. Every error after invoking
//! a product is therefore uncertain; no terminal is reconstructed as an ACK.

use super::*;
use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_intelligence::topology_admission_signing_payload_v1;
use codex_hepta_intelligence::topology_generation_signing_payload_v1;
use codex_hepta_intelligence::validate_authenticated_parameter_plasticity_v1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_plasticity::GeneratorCoverageTerminalV1;
use codex_hepta_types::Digest32;

use crate::DurableIterationJournalErrorV1;
use crate::IterationPlasticityKindV1;
use crate::IterationPlasticityTerminalDispositionV1;
use crate::SelfIterationParameterReceiptV1;
use crate::SelfIterationParameterSubmissionV1;
use crate::SelfIterationPlasticityErrorV1;
use crate::SelfIterationTopologyReceiptV1;
use crate::SelfIterationTopologySubmissionV1;
use crate::authenticate_self_iteration_parameter_v1;
use crate::control_engineering_terminal_journal::IterationTerminalAdmissionV1;
use crate::finalize_self_iteration_parameter_receipt_v1;
use crate::finalize_self_iteration_topology_receipt_v1;
use crate::validate_self_iteration_parameter_bindings_v1;
use crate::validate_self_iteration_topology_bindings_v1;

#[derive(Debug)]
pub enum SelfIterationRuntimeErrorV1 {
    JournalUnavailable,
    SubmissionRejected(SelfIterationPlasticityErrorV1),
    ParameterAuthenticationRejected(ParameterPlasticityProductErrorV1),
    JournalAdmissionRejected(DurableIterationJournalErrorV1),
    ParameterProductOutcomeUnknown(AgentdPlasticityHostErrorV1),
    TopologyProductOutcomeUnknown(AgentdTopologyHostErrorV1),
    FinalizationOutcomeUnknown(SelfIterationPlasticityErrorV1),
    JournalOutcomeUnknown(DurableIterationJournalErrorV1),
    JournalOwnerLostAfterProduct,
    CancelledAfterEnqueue,
    ResponseLostAfterEnqueue,
}

impl SelfIterationRuntimeErrorV1 {
    /// `true` means effects may exist, not that an effect is known to exist.
    /// Retrying is a separate current-authority decision; absence of a terminal
    /// record does not establish absence of a product write.
    #[must_use]
    pub const fn outcome_may_have_been_written(&self) -> bool {
        matches!(
            self,
            Self::ParameterProductOutcomeUnknown(_)
                | Self::TopologyProductOutcomeUnknown(_)
                | Self::FinalizationOutcomeUnknown(_)
                | Self::JournalOutcomeUnknown(_)
                | Self::JournalOwnerLostAfterProduct
                | Self::CancelledAfterEnqueue
                | Self::ResponseLostAfterEnqueue
        )
    }
}

impl fmt::Display for SelfIterationRuntimeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for SelfIterationRuntimeErrorV1 {}

fn iteration_error(error: SelfIterationRuntimeErrorV1) -> PlasticityRuntimeCallErrorV1 {
    PlasticityRuntimeCallErrorV1::SelfIteration(error)
}

/// Typed commands share the original execution guard and blocking lifetime.
/// Ordinary and self-iteration products retain their existing domains and use
/// a final owner-clock/lifecycle admission immediately before durable append.
pub(super) trait RuntimeOperationV1: Send + 'static {
    type Receipt: Send + 'static;

    fn execute(
        self,
        stores: &mut PlasticityRuntimeStoresV1,
        now: u64,
        recheck: RuntimeRecheckV1<'_>,
    ) -> Result<Self::Receipt, PlasticityRuntimeCallErrorV1>;
}

pub(super) struct RuntimeRecheckV1<'a> {
    pub state: &'a AgentdState,
    pub cancellation: &'a CancellationToken,
    pub clock: &'a RuntimeServiceClockV1,
    pub admitted_at: u64,
    pub deadline_unix_seconds: u64,
    pub deadline: Instant,
    pub response_is_closed: &'a dyn Fn() -> bool,
    pub metrics: &'a PlasticityRuntimeMetricsInnerV1,
}

impl RuntimeRecheckV1<'_> {
    fn before_product(&self, prepared_at: u64) -> Result<u64, PlasticityRuntimeCallErrorV1> {
        if (self.response_is_closed)() || self.cancellation.is_cancelled() {
            self.metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::Closed);
        }
        // Pure authentication and the read-only journal check can take time.
        // Re-read the same live state under the same stores lock, then sample
        // the same owner clock without restarting either original deadline.
        if !self
            .state
            .plasticity_admission_ready()
            .map_err(PlasticityRuntimeCallErrorV1::Lifecycle)?
        {
            self.metrics.unavailable.fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::Unavailable);
        }
        let now = self
            .clock
            .admission_time(
                self.admitted_at.max(prepared_at),
                self.deadline_unix_seconds,
                self.deadline,
            )
            .inspect_err(|error| {
                if matches!(error, PlasticityRuntimeCallErrorV1::DeadlineExceeded) {
                    self.metrics
                        .deadline_rejected
                        .fetch_add(1, Ordering::Relaxed);
                }
            })?;
        if (self.response_is_closed)() || self.cancellation.is_cancelled() {
            self.metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::Closed);
        }
        Ok(now)
    }

    fn final_admission<'a>(
        &'a self,
        prepared_at: u64,
        retained: &mut Option<crate::state::PlasticityFinalAdmissionGuardV1<'a>>,
    ) -> Result<u64, PlasticityRuntimeCallErrorV1> {
        // Keep Current's seconds, both original absolute deadlines and response
        // cancellation checks. Clock callbacks run before the state mutex.
        let now = self.before_product(prepared_at)?;
        let generation = self
            .state
            .identity()
            .spawn_generation
            .checked_add(1)
            .ok_or_else(|| {
                PlasticityRuntimeCallErrorV1::Lifecycle(AgentdError::GenerationFenced(
                    "plasticity owner generation overflow".to_string(),
                ))
            })?;
        let guard = self
            .state
            .plasticity_final_admission_guard(generation)
            .map_err(PlasticityRuntimeCallErrorV1::Lifecycle)?;
        if (self.response_is_closed)() || self.cancellation.is_cancelled() {
            self.metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::Closed);
        }
        // The generation refresh may perform I/O after the wall-clock sample.
        // Retain the original monotonic deadline without calling a clock or
        // another AgentdState method under the runtime mutex.
        if Instant::now() >= self.deadline {
            self.metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded);
        }
        *retained = Some(guard);
        Ok(now)
    }
}

fn parameter_product(
    request: ParameterPlasticityProductRequestV1,
    stores: &mut PlasticityRuntimeStoresV1,
    now: u64,
    recheck: &RuntimeRecheckV1<'_>,
) -> (
    Result<ParameterPlasticityProductReceiptV1, AgentdPlasticityHostErrorV1>,
    Option<PlasticityRuntimeCallErrorV1>,
) {
    let PlasticityRuntimeStoresV1 {
        artifacts,
        ledger,
        owner_evidence_resolver,
        owner_evidence_policy,
        verifier,
        parameter_writer,
        parameter_anchor_store,
        ..
    } = stores;
    let mut retained = None;
    let mut rejected = None;
    let result = {
        let mut final_clock = || match recheck.final_admission(now, &mut retained) {
            Ok(now) => Ok(now),
            Err(error) => {
                rejected = Some(error);
                Err(AgentdError::GenerationFenced(
                    "plasticity runtime rejected final admission".to_string(),
                ))
            }
        };
        propose_agentd_plasticity_with_clock_v1(
            request,
            AgentdPlasticityOwnersV1 {
                artifacts,
                ledger,
                owner_evidence_resolver: owner_evidence_resolver.as_ref(),
                owner_evidence_policy,
            },
            verifier,
            parameter_writer,
            parameter_anchor_store,
            now,
            &mut final_clock,
        )
    };
    // The same guard covered registry append and the external anchor commit.
    // Self-iteration's separate terminal journal retains its existing protocol.
    drop(retained);
    (result, rejected)
}

fn topology_product(
    request: TopologyPlasticityProductRequestV1,
    stores: &mut PlasticityRuntimeStoresV1,
    now: u64,
    recheck: &RuntimeRecheckV1<'_>,
) -> (
    Result<TopologyPlasticityProductReceiptV1, AgentdTopologyHostErrorV1>,
    Option<PlasticityRuntimeCallErrorV1>,
) {
    let PlasticityRuntimeStoresV1 {
        artifacts,
        ledger,
        verifier,
        topology_writer,
        topology_anchor_store,
        ..
    } = stores;
    let mut retained = None;
    let mut rejected = None;
    let result = {
        let mut final_clock = || match recheck.final_admission(now, &mut retained) {
            Ok(now) => Ok(now),
            Err(error) => {
                rejected = Some(error);
                Err(AgentdError::GenerationFenced(
                    "plasticity runtime rejected final admission".to_string(),
                ))
            }
        };
        propose_agentd_topology_plasticity_with_clock_v1(
            request,
            artifacts,
            ledger,
            verifier,
            topology_writer,
            topology_anchor_store,
            now,
            &mut final_clock,
        )
    };
    // The same guard covered registry append and the external anchor commit.
    // Self-iteration's separate terminal journal retains its existing protocol.
    drop(retained);
    (result, rejected)
}

impl RuntimeOperationV1 for ParameterPlasticityProductRequestV1 {
    type Receipt = ParameterPlasticityProductReceiptV1;

    fn execute(
        self,
        stores: &mut PlasticityRuntimeStoresV1,
        now: u64,
        recheck: RuntimeRecheckV1<'_>,
    ) -> Result<Self::Receipt, PlasticityRuntimeCallErrorV1> {
        let (product, rejected) = parameter_product(self, stores, now, &recheck);
        if let Some(error) = rejected {
            return Err(error);
        }
        product.map_err(PlasticityRuntimeCallErrorV1::Parameter)
    }
}

impl RuntimeOperationV1 for TopologyPlasticityProductRequestV1 {
    type Receipt = TopologyPlasticityProductReceiptV1;

    fn execute(
        self,
        stores: &mut PlasticityRuntimeStoresV1,
        now: u64,
        recheck: RuntimeRecheckV1<'_>,
    ) -> Result<Self::Receipt, PlasticityRuntimeCallErrorV1> {
        let (product, rejected) = topology_product(self, stores, now, &recheck);
        if let Some(error) = rejected {
            return Err(error);
        }
        product.map_err(PlasticityRuntimeCallErrorV1::Topology)
    }
}

impl RuntimeOperationV1 for SelfIterationParameterSubmissionV1 {
    type Receipt = SelfIterationParameterReceiptV1;

    fn execute(
        self,
        stores: &mut PlasticityRuntimeStoresV1,
        now: u64,
        recheck: RuntimeRecheckV1<'_>,
    ) -> Result<Self::Receipt, PlasticityRuntimeCallErrorV1> {
        let journal = stores
            .iteration_journal
            .as_ref()
            .ok_or_else(|| iteration_error(SelfIterationRuntimeErrorV1::JournalUnavailable))?;
        let envelope_digest =
            authenticate_self_iteration_parameter_v1(&self, &stores.verifier, now).map_err(
                |error| iteration_error(SelfIterationRuntimeErrorV1::SubmissionRejected(error)),
            )?;
        // The Observer-only helper above is not sufficient. Use the exact
        // product validator, including every complete Evaluator attestation,
        // before any product call. No evaluator digest algorithm is duplicated.
        let binding = validate_authenticated_parameter_plasticity_v1(
            self.request.clone(),
            &stores.verifier,
            now,
        )
        .map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::ParameterAuthenticationRejected(error))
        })?;
        let admission =
            parameter_admission(&self, envelope_digest, binding.proposal().proposal_digest);
        journal.check_admission(&admission).map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::JournalAdmissionRejected(error))
        })?;
        let now = recheck.before_product(now)?;
        validate_self_iteration_parameter_bindings_v1(&self, now).map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::SubmissionRejected(error))
        })?;

        // From this call onward an Err can follow a physical registry write.
        let product = parameter_product(self.request.clone(), stores, now, &recheck)
            .0
            .map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::ParameterProductOutcomeUnknown(
                    error,
                ))
            })?;
        let terminal =
            finalize_self_iteration_parameter_receipt_v1(&self, &product, &stores.verifier, now)
                .map_err(|error| {
                    iteration_error(SelfIterationRuntimeErrorV1::FinalizationOutcomeUnknown(
                        error,
                    ))
                })?;
        let journal = stores.iteration_journal.as_mut().ok_or_else(|| {
            iteration_error(SelfIterationRuntimeErrorV1::JournalOwnerLostAfterProduct)
        })?;
        journal
            .append(admission.into_receipt(terminal.receipt_digest, now))
            .map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::JournalOutcomeUnknown(error))
            })?;
        Ok(terminal)
    }
}

impl RuntimeOperationV1 for SelfIterationTopologySubmissionV1 {
    type Receipt = SelfIterationTopologyReceiptV1;

    fn execute(
        self,
        stores: &mut PlasticityRuntimeStoresV1,
        now: u64,
        recheck: RuntimeRecheckV1<'_>,
    ) -> Result<Self::Receipt, PlasticityRuntimeCallErrorV1> {
        let journal = stores
            .iteration_journal
            .as_ref()
            .ok_or_else(|| iteration_error(SelfIterationRuntimeErrorV1::JournalUnavailable))?;
        let envelope_digest =
            validate_self_iteration_topology_bindings_v1(&self, now).map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::SubmissionRejected(error))
            })?;
        let admission = topology_admission(&self, envelope_digest).map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::SubmissionRejected(error))
        })?;
        journal.check_admission(&admission).map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::JournalAdmissionRejected(error))
        })?;
        let now = recheck.before_product(now)?;
        validate_self_iteration_topology_bindings_v1(&self, now).map_err(|error| {
            iteration_error(SelfIterationRuntimeErrorV1::SubmissionRejected(error))
        })?;

        // The original product validates all three signed roles before append.
        // All additional envelope, identity and budget fields were checked above.
        let product = topology_product(self.request.clone(), stores, now, &recheck)
            .0
            .map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::TopologyProductOutcomeUnknown(
                    error,
                ))
            })?;
        let terminal =
            finalize_self_iteration_topology_receipt_v1(&self, &product).map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::FinalizationOutcomeUnknown(
                    error,
                ))
            })?;
        let journal = stores.iteration_journal.as_mut().ok_or_else(|| {
            iteration_error(SelfIterationRuntimeErrorV1::JournalOwnerLostAfterProduct)
        })?;
        journal
            .append(admission.into_receipt(terminal.receipt_digest, now))
            .map_err(|error| {
                iteration_error(SelfIterationRuntimeErrorV1::JournalOutcomeUnknown(error))
            })?;
        Ok(terminal)
    }
}

fn parameter_admission(
    submission: &SelfIterationParameterSubmissionV1,
    envelope_digest: Digest32,
    authenticated_proposal_digest: Digest32,
) -> IterationTerminalAdmissionV1 {
    let mut bytes = b"hepta.control-engineering.parameter-runtime-request.v1\0".to_vec();
    // The canonical authenticated proposal includes the product's complete
    // evaluation binding. The append predecessor and caller deadline are also
    // immutable parts of this runtime attempt.
    bytes.extend_from_slice(authenticated_proposal_digest.as_array());
    bytes.extend_from_slice(submission.request.expected_registry_predecessor.as_array());
    bytes.extend_from_slice(&submission.deadline_unix_seconds.to_be_bytes());
    IterationTerminalAdmissionV1 {
        envelope_id: submission.envelope.envelope_id.clone(),
        envelope_digest,
        // This runtime freezes exactly the validated envelope; no external
        // freeze certificate or authority is inferred from this field.
        freeze_digest: envelope_digest,
        proposal_id: submission.request.proposal_id.clone(),
        candidate_generation: submission.request.admission.candidate_generation.get(),
        kind: IterationPlasticityKindV1::Parameter,
        disposition: match submission.coverage.terminal {
            GeneratorCoverageTerminalV1::UpdateCandidates
            | GeneratorCoverageTerminalV1::NoAdmissibleUpdate => {
                IterationPlasticityTerminalDispositionV1::ParameterCommitted
            }
            GeneratorCoverageTerminalV1::ZeroEligibleSignals => {
                IterationPlasticityTerminalDispositionV1::ZeroEligibleSignals
            }
            GeneratorCoverageTerminalV1::PolicyDisabledUpdates => {
                IterationPlasticityTerminalDispositionV1::PolicyDisabledUpdates
            }
        },
        request_digest: Digest32::of_bytes(&bytes),
        coverage_digest: submission.coverage.coverage_digest,
    }
}

fn topology_admission(
    submission: &SelfIterationTopologySubmissionV1,
    envelope_digest: Digest32,
) -> Result<IterationTerminalAdmissionV1, SelfIterationPlasticityErrorV1> {
    let request = &submission.request;
    let generation = topology_generation_signing_payload_v1(request)
        .map_err(|_| SelfIterationPlasticityErrorV1::TopologyGeneration)?;
    let mut bytes = b"hepta.control-engineering.topology-runtime-request.v1\0".to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&generation).as_array());
    bytes.extend_from_slice(
        Digest32::of_bytes(&topology_admission_signing_payload_v1(&request.admission)).as_array(),
    );
    for evidence in [
        &request.generator_attestation,
        &request.observer_attestation,
        &request.evaluator_attestation,
    ] {
        bytes.extend_from_slice(evidence_digest(evidence).as_array());
    }
    bytes.extend_from_slice(request.expected_registry_predecessor.as_array());
    bytes.extend_from_slice(&submission.deadline_unix_seconds.to_be_bytes());
    Ok(IterationTerminalAdmissionV1 {
        envelope_id: submission.envelope.envelope_id.clone(),
        envelope_digest,
        freeze_digest: envelope_digest,
        proposal_id: request.proposal_id.clone(),
        candidate_generation: request.candidate_generation.get(),
        kind: IterationPlasticityKindV1::Topology,
        disposition: IterationPlasticityTerminalDispositionV1::TopologyCommitted,
        request_digest: Digest32::of_bytes(&bytes),
        // Topology has no parameter-coverage receipt. Its exact typed generation
        // payload is already required and verified by the topology product.
        coverage_digest: Digest32::of_bytes(&generation),
    })
}

fn evidence_digest(evidence: &SignedLearningEvidenceV1) -> Digest32 {
    let mut bytes = evidence.signing_bytes();
    bytes.extend_from_slice(&evidence.signature);
    Digest32::of_bytes(&bytes)
}

fn estimate_parameter_submission(
    submission: &SelfIterationParameterSubmissionV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let (bytes, work) = estimate_parameter_request(&submission.request)?;
    // Reserve for the request, pure prevalidation and post-product validation.
    // The independent outer coverage vector is additional owned input.
    let bytes = add_charge(/*total*/ 8_192, bytes, /*bytes_per_item*/ 3)?;
    let bytes = add_charge(
        bytes,
        submission.coverage.gaps.len(),
        /*bytes_per_item*/ 256,
    )?;
    let work = work
        .checked_mul(3)
        .and_then(|value| value.checked_add(submission.coverage.gaps.len()))
        .and_then(|value| value.checked_add(1))
        .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
    Ok((bytes, work))
}

fn estimate_topology_submission(
    submission: &SelfIterationTopologySubmissionV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let (bytes, work) = estimate_topology_request(&submission.request)?;
    let bytes = add_charge(/*total*/ 8_192, bytes, /*bytes_per_item*/ 3)?;
    let work = work
        .checked_mul(3)
        .and_then(|value| value.checked_add(1))
        .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
    Ok((bytes, work))
}

impl PlasticityRuntimeHandleV1 {
    /// Submit through the existing parameter queue. Dropping this future after
    /// enqueue, or losing its response, does not prove that no product was written.
    pub async fn propose_self_iteration_parameter(
        &self,
        submission: SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: CancellationToken,
    ) -> Result<SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = deadline_instant(now, submission.deadline_unix_seconds)?;
        let (bytes, work) = estimate_parameter_submission(&submission)?;
        let permits = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(PlasticityRuntimeCallErrorV1::Closed),
            permits = self.acquire_budgets(bytes, work, deadline) => permits?,
        };
        let (response, receive) = oneshot::channel();
        let command = ParameterCommandV1 {
            deadline_unix_seconds: submission.deadline_unix_seconds,
            request: Box::new(submission),
            now,
            deadline,
            enqueued_at: Instant::now(),
            _permits: permits,
            response,
        };
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(PlasticityRuntimeCallErrorV1::Closed),
            sent = timeout_at(deadline, self.parameter_sender.send(ParameterQueueCommandV1::SelfIteration(command))) => {
                sent.map_err(|_| {
                    self.metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                    PlasticityRuntimeCallErrorV1::DeadlineExceeded
                })?.map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
            }
        }
        self.metrics
            .parameter_enqueued
            .fetch_add(1, Ordering::Relaxed);
        receive_iteration_result(receive, cancellation).await
    }

    /// Submit through the existing topology queue with the same shared budgets,
    /// fair dequeue, sole owner, live generation, clock and blocking lifetime.
    pub async fn propose_self_iteration_topology(
        &self,
        submission: SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: CancellationToken,
    ) -> Result<SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = deadline_instant(now, submission.deadline_unix_seconds)?;
        let (bytes, work) = estimate_topology_submission(&submission)?;
        let permits = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(PlasticityRuntimeCallErrorV1::Closed),
            permits = self.acquire_budgets(bytes, work, deadline) => permits?,
        };
        let (response, receive) = oneshot::channel();
        let command = TopologyCommandV1 {
            deadline_unix_seconds: submission.deadline_unix_seconds,
            request: Box::new(submission),
            now,
            deadline,
            enqueued_at: Instant::now(),
            _permits: permits,
            response,
        };
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(PlasticityRuntimeCallErrorV1::Closed),
            sent = timeout_at(deadline, self.topology_sender.send(TopologyQueueCommandV1::SelfIteration(command))) => {
                sent.map_err(|_| {
                    self.metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                    PlasticityRuntimeCallErrorV1::DeadlineExceeded
                })?.map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
            }
        }
        self.metrics
            .topology_enqueued
            .fetch_add(1, Ordering::Relaxed);
        receive_iteration_result(receive, cancellation).await
    }
}

async fn receive_iteration_result<T>(
    receive: oneshot::Receiver<Result<T, PlasticityRuntimeCallErrorV1>>,
    cancellation: CancellationToken,
) -> Result<T, PlasticityRuntimeCallErrorV1> {
    tokio::select! {
        biased;
        _ = cancellation.cancelled() => Err(iteration_error(SelfIterationRuntimeErrorV1::CancelledAfterEnqueue)),
        result = receive => result.map_err(|_| iteration_error(SelfIterationRuntimeErrorV1::ResponseLostAfterEnqueue))?,
    }
}
