//! Blocking host providers use the same supervised owner capacity and original cutoff.
//! This observes time and capacity; State retains all current-owner authentication.

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceProductError;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::intelligence_run_start::RunStartProvenance;
use crate::intelligence_run_start::wall_clock_micros;

pub(super) const MAX_INVOCATION_MICROS: u64 = 30_000_000;

#[derive(Clone)]
struct InvocationWindow {
    original: RunStartProvenance,
    entered_wall_micros: u64,
    deadline: Instant,
}

impl InvocationWindow {
    fn new(record: &RunStartRecordV1) -> Result<Self, AgentdIntelligenceProductError> {
        let started = Instant::now();
        let original = RunStartProvenance::from_record(record)?;
        let entered_wall_micros = wall_clock_micros()?;
        let remaining = original.remaining_budget_at(entered_wall_micros, MAX_INVOCATION_MICROS)?;
        let deadline = started
            .checked_add(Duration::from_micros(remaining))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        Ok(Self {
            original,
            entered_wall_micros,
            deadline,
        })
    }

    fn require_live(&self) -> Result<(), AgentdIntelligenceProductError> {
        let now = wall_clock_micros()?;
        if now < self.entered_wall_micros {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        self.original.require_live_at(now)?;
        if Instant::now() >= self.deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    #[cfg(test)]
    pub(crate) async fn build_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, AgentdError> {
        self.build_host_invocation_with(record, move |record| provider.build(&identity, record))
            .await
    }

    #[cfg(test)]
    async fn build_host_invocation_with<T, F>(
        &self,
        record: RunStartRecordV1,
        build: F,
    ) -> Result<T, AgentdError>
    where
        T: Send + 'static,
        F: FnOnce(&RunStartRecordV1) -> Result<T, AgentdError> + Send + 'static,
    {
        let window = InvocationWindow::new(&record).map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        let worker_window = window.clone();
        let result = self
            .run_owner_work_until(window.deadline, move || {
                worker_window.require_live()?;
                let result = build(&record);
                worker_window.require_live()?;
                // Preserve the provider's typed error while the original window is live.
                Ok(result)
            })
            .await
            .map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        result
    }
}

fn invocation_error(error: AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!("canonical intelligence invocation failed: {error}"))
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_host_published_contextual_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: &crate::AgentdPublishedRunStartV1<'_>,
        writer: Option<Arc<std::fs::File>>,
    ) -> Result<
        (
            crate::AgentdContextualQualifiedInvocationV1,
            crate::AgentdIntelligenceInvocationContextV1,
        ),
        AgentdError,
    > {
        let owned = published.owned_for_worker();
        self.build_host_contextual_invocation_with(
            owned.record().clone(),
            writer,
            move |_, context| {
                provider.build_published_product_qualified_in_context(&owned.as_view(), context)
            },
        )
        .await
    }

    pub(crate) async fn build_host_published_contextual_physical_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: &crate::AgentdPublishedRunStartV1<'_>,
        writer: Arc<std::fs::File>,
    ) -> Result<
        (
            crate::AgentdContextualPhysicalInvocationV1,
            crate::AgentdIntelligenceInvocationContextV1,
        ),
        AgentdError,
    > {
        let owned = published.owned_for_worker();
        self.build_host_contextual_invocation_with(
            owned.record().clone(),
            Some(writer),
            move |_, context| {
                let value = provider.build_published_physical_product_qualified_in_context(
                    &owned.as_view(),
                    context,
                )?;
                value
                    .prompt
                    .require_request(&value.qualified.qualified.invocation.request)
                    .map_err(|error| AgentdError::Invalid(format!("physical prompt: {error}")))?;
                Ok(value)
            },
        )
        .await
    }

    #[cfg(test)]
    pub(crate) async fn build_host_contextual_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
        writer: Option<Arc<std::fs::File>>,
    ) -> Result<
        (
            crate::AgentdContextualQualifiedInvocationV1,
            crate::AgentdIntelligenceInvocationContextV1,
        ),
        AgentdError,
    > {
        self.build_host_contextual_invocation_with(record, writer, move |record, context| {
            provider.build_product_qualified_in_context(&identity, record, context)
        })
        .await
    }

    #[cfg(test)]
    pub(crate) async fn build_host_contextual_physical_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
        writer: Arc<std::fs::File>,
    ) -> Result<
        (
            crate::AgentdContextualPhysicalInvocationV1,
            crate::AgentdIntelligenceInvocationContextV1,
        ),
        AgentdError,
    > {
        self.build_host_contextual_invocation_with(record, Some(writer), move |record, context| {
            let value =
                provider.build_physical_product_qualified_in_context(&identity, record, context)?;
            value
                .prompt
                .require_request(&value.qualified.qualified.invocation.request)
                .map_err(|error| AgentdError::Invalid(format!("physical prompt: {error}")))?;
            Ok(value)
        })
        .await
    }

    async fn build_host_contextual_invocation_with<T, F>(
        &self,
        record: RunStartRecordV1,
        writer: Option<Arc<std::fs::File>>,
        build: F,
    ) -> Result<(T, crate::AgentdIntelligenceInvocationContextV1), AgentdError>
    where
        T: Send + 'static,
        F: FnOnce(
                &RunStartRecordV1,
                &crate::AgentdIntelligenceInvocationContextV1,
            ) -> Result<T, AgentdError>
            + Send
            + 'static,
    {
        // Reuse the very same window creation and worker capacity as the
        // existing interface; no second duration starts when the worker enters.
        let window = InvocationWindow::new(&record).map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        let context = crate::AgentdIntelligenceInvocationContextV1::from_window(
            record.clone(),
            window.original.clone(),
            window.entered_wall_micros,
            window.deadline,
            writer,
        )?;
        let worker_context = context.clone();
        let worker_window = window.clone();
        let result = self
            .run_owner_work_until(window.deadline, move || {
                worker_window.require_live()?;
                // The closure owns the original File through its actual completion,
                // even if the waiting caller has already timed out or cancelled.
                let result = worker_context
                    .require_record(&record)
                    .and_then(|()| build(&record, &worker_context));
                worker_window.require_live()?;
                Ok(result)
            })
            .await
            .map_err(invocation_error)?;
        window.require_live().map_err(invocation_error)?;
        context.require_live()?;
        Ok((result?, context))
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_host_cell_preparation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
        context: crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<Option<super::CellPreparationV1>, AgentdError> {
        context.require_record(&record)?;
        let deadline = context.deadline();
        let worker_context = context.clone();
        let worker_record = record.clone();
        let result = self
            .run_owner_work_until(deadline, move || {
                let build = || {
                    worker_context.require_record(&worker_record)?;
                    let cell = match provider.canonical_neural_profile() {
                        crate::AgentdCanonicalNeuralProfileV1::SuppliedSparse => None,
                        crate::AgentdCanonicalNeuralProfileV1::CommittedCell => {
                            let stage =
                                provider.canonical_cell_stage_v3(&identity, &worker_record)?;
                            let expected_scopes = stage.scopes();
                            let selected_evaluation =
                                provider.selected_evaluation(&identity, &worker_record)?;
                            Some(super::CellPreparationV1 {
                                stage,
                                expected_scopes,
                                selected_evaluation,
                                predecision: None,
                            })
                        }
                    };
                    worker_context.require_record(&worker_record)?;
                    Ok::<_, AgentdError>(cell)
                };
                Ok(build())
            })
            .await
            .map_err(invocation_error)?;
        context.require_record(&record)?;
        result
    }
}
