//! Bind an original source at Core's allocated submission ID, before the
//! existing ordered StartIfIdle route. No caller can supply a turn ID here.

use std::sync::Arc;

use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::ObjectiveMemoryInputReservationV1;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_protocol::error::CodexErr;
use codex_protocol::turn_input::StartIfIdleSubmission;
use codex_protocol::turn_input::TurnInputRequest;
use codex_protocol::turn_input::TurnInputSubmission;

use crate::CodexThread;
use crate::user_message_admission::UserMessageAdmissionError;

use super::ModelProviderPolicyContext;
use super::has_active_model_provider_policy;

/// Runs at the real ordered queue decision, independent of the caller's
/// oneshot receiver lifetime. It does not infer a terminal from cancellation.
pub(crate) fn observe_objective_memory_routing(
    session: &crate::session::session::Session,
    submission_id: &str,
    result: &TurnInputSubmission,
) -> Result<(), CodexErr> {
    if matches!(result, TurnInputSubmission::NotSubmitted { .. }) {
        for host in session
            .services
            .extensions
            .ephemeral_model_input_contributors()
            .iter()
            .filter_map(|source| source.objective_memory_input_host())
        {
            host.on_ordered_turn_input_not_submitted(
                &session.services.thread_extension_data,
                submission_id,
            )
            .map_err(|error| {
                CodexErr::InvalidRequest(format!("{}: {}", error.reason_code(), error.detail(),))
            })?;
        }
    }
    Ok(())
}

pub(crate) fn has_required_objective_memory_input(
    context: &ModelProviderPolicyContext<'_>,
) -> bool {
    context.request_kind == ModelProviderRequestKind::Turn
        && context
            .registry
            .ephemeral_model_input_contributors()
            .iter()
            .filter_map(|input| input.objective_memory_input_host())
            .any(|host| host.is_active(context.thread_store, context.turn_store))
}

pub(crate) struct ObjectiveMemorySubmission<'a> {
    owner: &'a ObjectiveMemoryInputOwnerV1,
    source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
}

impl ObjectiveMemorySubmission<'_> {
    fn require_registry(&self, thread: &CodexThread) -> Result<(), UserMessageAdmissionError> {
        let expected = self.owner.host();
        expected.require_available().map_err(submission_error)?;
        let registry = thread.session.services.extensions.as_ref();
        let hosts: Vec<_> = registry
            .ephemeral_model_input_contributors()
            .iter()
            .filter_map(|input| input.objective_memory_input_host())
            .collect();
        if hosts.len() != 1 || hosts[0] != expected {
            return Err(submission_error(ModelProviderPolicyError::new(
                "objective_memory_registry_owner_mismatch",
                "this Core registry must contain exactly the original Objective Memory host",
            )));
        }
        if !has_active_model_provider_policy(
            registry,
            &thread.session.services.thread_extension_data,
        ) {
            return Err(submission_error(ModelProviderPolicyError::new(
                "objective_memory_provider_policy_unavailable",
                "Objective Memory requires an existing active model-provider policy",
            )));
        }
        Ok(())
    }

    pub(crate) fn stage(
        &self,
        thread: &CodexThread,
        submission_id: &str,
    ) -> Result<ObjectiveMemoryInputReservationV1, UserMessageAdmissionError> {
        self.require_registry(thread)?;
        let thread_id = thread.session.thread_id().to_string();
        let source = self
            .source
            .source_for_turn(&thread_id, submission_id)
            .map_err(submission_error)?;
        self.require_registry(thread)?;
        self.owner
            .reserve_submission(&thread_id, submission_id, source)
            .map_err(submission_error)
    }
}

impl CodexThread {
    /// Starts only an idle turn, binds an already-owned Objective Memory source
    /// to Core's allocated ID before dispatch, and waits for the exact user
    /// message's durable admission. Original capacity, hooks, ordered routing,
    /// provider policy and persistence checks remain in their existing owners.
    ///
    /// This does not steer or recover a turn. Cancellation or an ambiguous
    /// failure withdraws the staged source; a real NotSubmitted reply releases
    /// only an unclaimed reservation. A Started reply proves admission only,
    /// never model delivery, learning or successful Objective orchestration.
    pub async fn start_objective_memory_turn_if_idle(
        &self,
        request: TurnInputRequest,
        owner: &ObjectiveMemoryInputOwnerV1,
        source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
    ) -> Result<StartIfIdleSubmission, UserMessageAdmissionError> {
        let objective_memory = ObjectiveMemorySubmission { owner, source };
        objective_memory.require_registry(self)?;
        self.start_turn_if_idle_and_wait_for_persisted_admission_inner(
            request,
            Some(objective_memory),
        )
        .await
    }
}

pub(crate) fn submission_error(error: ModelProviderPolicyError) -> UserMessageAdmissionError {
    UserMessageAdmissionError::Admission(CodexErr::InvalidRequest(format!(
        "{}: {}",
        error.reason_code(),
        error.detail(),
    )))
}
