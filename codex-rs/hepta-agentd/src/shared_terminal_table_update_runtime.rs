//! Native owner-derived update of one explicit terminal mean table.
//! Public requests carry existing owner evidence, never a precomputed candidate.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_bellman_operator::TerminalCellFitWorkV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use tokio_util::sync::CancellationToken;

use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;
use super::process_memory::ProcessMemorySampleV2;
use crate::AgentdState;
use crate::ProcessMemoryRefusalV2;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalProcessBudgetV2;
use crate::SharedTerminalProcessTrainingErrorV2;
use crate::SharedTerminalProcessTrainingRequestV2;
use crate::SharedTerminalProcessWorkV2;
use crate::SharedTerminalRuntimeErrorV1 as RuntimeError;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalTrainingAttemptV1;
use crate::SignedDecisionReplayBindingV1;
use crate::TerminalTableUpdateCandidateV2;
use crate::shared_terminal_cell::TerminalTableBaseV2;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// The Evaluator signature binds the real freeze snapshot inside the writer.
/// The base is an actual resident model handle, not an artifact/permission claim.
pub struct TerminalTableUpdateRequestV2 {
    pub base: SharedTerminalRuntimeModelV1,
    pub dataset_plan: DatasetFreezePlanV2,
    pub dataset_evidence: Box<SignedLearningEvidenceV1>,
    pub profile: TerminalCellProfileV1,
    pub source_bindings: Vec<SignedDecisionReplayBindingV1>,
    pub control: WorkControlV1,
    pub process_budget: SharedTerminalProcessBudgetV2,
}

#[derive(Debug, thiserror::Error)]
pub enum TerminalTableUpdateErrorV2 {
    #[error("terminal update binding or owner source: {0}")]
    Binding(#[from] SharedTerminalCellError),
    #[error("original native runtime failure: {0}")]
    Runtime(Box<RuntimeError>),
    #[error("original process-observed fit failure: {0}")]
    Process(#[from] SharedTerminalProcessTrainingErrorV2),
    #[error("reported process memory refused: {0:?}")]
    Memory(ProcessMemoryRefusalV2),
    #[error("native admission changed after table update")]
    AdmissionChanged,
}
impl From<RuntimeError> for TerminalTableUpdateErrorV2 {
    fn from(value: RuntimeError) -> Self { Self::Runtime(Box::new(value)) }
}

/// Ordinary failures preserve any completed fit and both observation windows.
/// Metadata and a successful proposal grant no selection/effect authority.
#[derive(Debug)]
pub struct TerminalTableUpdateAttemptV2 {
    outcome: Result<TerminalTableUpdateCandidateV2, TerminalTableUpdateErrorV2>,
    fit_work: Option<TerminalCellFitWorkV1>,
    fit_process_work: Option<SharedTerminalProcessWorkV2>,
    update_process_work: SharedTerminalProcessWorkV2,
}
impl TerminalTableUpdateAttemptV2 {
    pub fn outcome(&self) -> Result<&TerminalTableUpdateCandidateV2, &TerminalTableUpdateErrorV2> {
        self.outcome.as_ref()
    }
    pub fn fit_work(&self) -> Option<&TerminalCellFitWorkV1> { self.fit_work.as_ref() }
    pub fn fit_process_work(&self) -> Option<&SharedTerminalProcessWorkV2> { self.fit_process_work.as_ref() }
    pub fn update_process_work(&self) -> &SharedTerminalProcessWorkV2 { &self.update_process_work }
    pub fn into_parts(self) -> (
        Result<TerminalTableUpdateCandidateV2, TerminalTableUpdateErrorV2>,
        Option<TerminalCellFitWorkV1>, Option<SharedTerminalProcessWorkV2>, SharedTerminalProcessWorkV2,
    ) { (self.outcome, self.fit_work, self.fit_process_work, self.update_process_work) }
    pub(super) fn reject_for_settlement(&mut self) {
        if self.outcome.is_ok() {
            self.outcome = Err(SharedTerminalCellError::Binding("durable training settlement unavailable").into());
        }
    }
    pub(super) fn reject_after_admission_change(&mut self) {
        if self.outcome.is_ok() { self.outcome = Err(TerminalTableUpdateErrorV2::AdmissionChanged); }
    }
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn train_terminal_table_update_v2(
        &mut self, request: TerminalTableUpdateRequestV2,
        state: &AgentdState, cancellation: &CancellationToken,
    ) -> Reply {
        let started = Instant::now();
        let before = ProcessMemorySampleV2::observe();
        let budget = request.process_budget;
        let control = request.control.clone();
        let handle = request.base.clone();
        let freeze_plan = request.dataset_plan.clone();
        let freeze_evidence = (*request.dataset_evidence).clone();
        let mut fit_work = None;
        let mut fit_process = None;
        let mut outcome = match budget.admit(&before, &before) {
            Err(error) => Err(TerminalTableUpdateErrorV2::Memory(error)),
            Ok(()) => self.prepare_terminal_table_update_v2(
                request, state, cancellation, &mut fit_work, &mut fit_process,
            ).await,
        };
        let after = ProcessMemorySampleV2::observe();
        if outcome.is_ok() {
            let check = fit_work.as_ref().and_then(TerminalCellFitWorkV1::required_units)
                .ok_or(SharedTerminalCellError::Binding("missing update work"))
                .and_then(|units| control.checkpoint(units).map_err(SharedTerminalTrainingAttemptV1::control_error));
            if let Err(error) = check { outcome = Err(error.into()); }
        }
        let update_process_work = SharedTerminalProcessWorkV2::finish(budget, before, after, started);
        if outcome.is_ok() && let Err(error) = update_process_work.memory_admission() {
            outcome = Err(TerminalTableUpdateErrorV2::Memory(error));
        }
        let mut outcome = outcome.and_then(|(base, candidate)| {
            let work = fit_work.as_ref().ok_or(SharedTerminalCellError::Binding("missing update fit work"))?;
            let process = fit_process.as_ref().ok_or(SharedTerminalCellError::Binding("missing update fit process"))?;
            Ok(TerminalTableUpdateCandidateV2::from_owner_fit(
                base, handle, candidate, work, process, &update_process_work, (freeze_plan, freeze_evidence),
            )?)
        });
        if outcome.is_ok() && let Err(error) = control.checkpoint(
            fit_work.as_ref().and_then(TerminalCellFitWorkV1::required_units).unwrap_or(u64::MAX),
        ) { outcome = Err(SharedTerminalTrainingAttemptV1::control_error(error).into()); }
        Reply::TerminalTableUpdateV2(Box::new(TerminalTableUpdateAttemptV2 {
            outcome, fit_work, fit_process_work: fit_process, update_process_work,
        }))
    }

    async fn prepare_terminal_table_update_v2(
        &mut self, request: TerminalTableUpdateRequestV2,
        state: &AgentdState, cancellation: &CancellationToken,
        fit_work: &mut Option<TerminalCellFitWorkV1>,
        fit_process: &mut Option<SharedTerminalProcessWorkV2>,
    ) -> Result<(TerminalTableBaseV2, SharedTerminalCandidateV1), TerminalTableUpdateErrorV2> {
        let TerminalTableUpdateRequestV2 {
            base: handle, dataset_plan, dataset_evidence, profile,
            source_bindings, control, process_budget,
        } = request;
        control.checkpoint(0).map_err(SharedTerminalTrainingAttemptV1::control_error)?;
        let mut resident = self.take_model(&handle)?;
        let ResidentValue::Terminal(terminal) = &mut resident.model else {
            return Err(RuntimeError::Binding("update model family").into());
        };
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let learning = Arc::clone(&self.learning);
        let mut check_ledger = |candidate: &SharedTerminalCandidateV1, _| {
            learning.with_writer(|writer| {
                Self::require_admission(state, cancellation)
                    .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                candidate.revalidate_ledger(writer, clock.now()?)
            }).map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
        };
        let base = self.replay.current_terminal_update_base(
            terminal, &self.artifacts, clock, &mut check_ledger,
        ).await?;
        base.require_profile(&profile)?;
        let dataset = learning.with_writer(|writer| -> Result<_, RuntimeError> {
            Self::require_admission(state, cancellation)?;
            control.checkpoint(0).map_err(SharedTerminalTrainingAttemptV1::control_error)?;
            Ok(writer.freeze_dataset(dataset_plan.clone(), &dataset_evidence, clock.now()?)?)
        }).map_err(RuntimeError::from)??;
        let reply = self.train_bound_process_observed_v2(SharedTerminalProcessTrainingRequestV2 {
            policy_id: base.policy_id().clone(), dataset: Box::new(dataset), profile, source_bindings,
            control: control.clone(), process_budget,
        }, state, cancellation).await;
        let Reply::ProcessTrainingAttemptV2(attempt) = reply else {
            return Err(RuntimeError::Binding("update fit reply family").into());
        };
        let (outcome, work, process) = attempt.into_parts();
        *fit_work = work;
        *fit_process = Some(process);
        let candidate = outcome?;
        learning.with_writer(|writer| -> Result<(), RuntimeError> {
            Self::require_admission(state, cancellation)?;
            if writer.freeze_dataset(dataset_plan, &dataset_evidence, clock.now()?)?
                != *candidate.dataset_receipt()
            { return Err(SharedTerminalCellError::Binding("post-fit signed freeze changed").into()); }
            Ok(())
        }).map_err(RuntimeError::from)??;
        let current = self.replay.current_terminal_update_base(
            terminal, &self.artifacts, clock, &mut check_ledger,
        ).await?;
        if !base.same_current_base(&current) {
            return Err(SharedTerminalCellError::Binding("update base changed").into());
        }
        self.replay.revalidate_with_ledger_check(&candidate, clock, &mut check_ledger).await?;
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok((base, candidate))
    }

    pub(super) async fn publish_terminal_table_update_v2(
        &mut self, candidate: TerminalTableUpdateCandidateV2,
        request: LearningArtifactPublishRequestV1,
        state: &AgentdState, cancellation: &CancellationToken,
    ) -> Result<Reply, RuntimeError> {
        let bound = candidate.clone().into_bound_publication(&request)?;
        let prepared = crate::shared_terminal_publication::PreparedTerminalPublicationV1::prepare(
            bound.artifact(), bound.source_use_digest(), request.clone(),
        ).map_err(SharedTerminalCellError::from)?;
        let result = async {
            let binding = candidate.binding().clone();
            let mut resident = self.take_model(candidate.base_handle())?;
            let ResidentValue::Terminal(terminal) = &mut resident.model else {
                return Err(RuntimeError::Binding("update publication model family"));
            };
            let clock = SharedTerminalClockV1::NativeMilliseconds;
            let learning = Arc::clone(&self.learning);
            let mut check_ledger = |candidate: &SharedTerminalCandidateV1, _| {
                learning.with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    let now = clock.now()?;
                    binding.revalidate_freeze(writer, now)?;
                    candidate.revalidate_ledger(writer, now)
                }).map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
            };
            let base = self.replay.current_terminal_update_base(
                terminal, &self.artifacts, clock, &mut check_ledger,
            ).await?;
            if !candidate.matches_base(&base) {
                return Err(SharedTerminalCellError::Binding("update publication base changed").into());
            }
            let candidate = candidate.into_bound_publication(&request)?;
            let publication = self.replay.publish_with_ledger_check(
                candidate, &mut self.artifacts, request, clock, &mut check_ledger,
            ).await?;
            // A post-ACK failure is a durable publication fact, not a fresh approval.
            let recheck = self.replay.current_terminal_update_base(
                terminal, &self.artifacts, clock, &mut check_ledger,
            ).await.and_then(|current| {
                if base.same_current_base(&current) { Ok(()) }
                else { Err(SharedTerminalCellError::Binding("published update base changed")) }
            });
            if let Err(source) = recheck {
                return Err(SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
                    receipt: Box::new(publication.receipt().clone()), source: Box::new(source),
                }.into());
            }
            self.models.push(resident);
            Ok(Reply::Publication(Box::new(publication)))
        }.await;
        match result {
            Err(source) if source.recovery().is_none() =>
                match prepared.acknowledged_receipt(&self.artifacts).map_err(SharedTerminalCellError::from)? {
                    Some(receipt) => Err(RuntimeError::TerminalTablePublicationAcknowledgedV2 {
                        receipt: Box::new(receipt), source: Box::new(source),
                    }),
                    None => Err(source),
                },
            result => result,
        }
    }
}
