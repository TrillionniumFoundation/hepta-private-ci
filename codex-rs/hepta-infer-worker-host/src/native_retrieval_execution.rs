//! Explicit continuation of a fresh, custodied retrieval into the original
//! physical driver. This profile is not installed by the ordinary CLI.
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use tokio::time::Instant;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeIntelligenceRunBinding;
use super::NativeRetrievalObservationV1;
use super::NativeRunControl;
use super::NativeRunOutput;
use super::NativeRunRequest;
use super::Result;
use super::control::bind_thread_history;
use super::control::native_source_payload_digest;

#[path = "native_retrieval_execution_types.rs"]
mod types;
use types::ExecutionFacts;
pub use types::NativeRetrievalExecutionErrorV1;
pub use types::NativeRetrievalExecutionV1;
#[path = "native_retrieval_execution_profile.rs"]
mod profile;
pub(super) use profile::RunProfile;
pub(super) use profile::SendResult;
use profile::custody_error;
#[path = "native_retrieval_execution_lifecycle.rs"]
mod lifecycle;

impl AppServerModelDriver {
    /// Consume the original fresh observation. No caller-supplied replacement
    /// clock, cancellation token, lease, Context, or dispatch proof is accepted.
    ///
    /// The existing Agentd coordinator's exact ContextAttached record and
    /// current Fleet fence are checked through the original control API. This
    /// does not authenticate a signed ObjectiveStart journal by itself. The
    /// original FinalUse authorizer still governs the single turn/start.
    /// Retrieval episode and run remain distinct; their signed learning
    /// relation and a default ObjectiveStart registry are not installed here.
    ///
    /// The original mutable owner remains borrowed across network awaits, so
    /// this narrow profile serializes independent RPCs on that same owner.
    /// Unknown execution keeps the original reservation; this API never retries
    /// retrieval or physical dispatch and never assigns a replacement budget.
    pub async fn continue_native_retrieval_v1(
        &self,
        control: &mut DurableInferenceControl,
        observation: NativeRetrievalObservationV1,
        prompt: String,
    ) -> std::result::Result<NativeRetrievalExecutionV1, NativeRetrievalExecutionErrorV1> {
        let mut facts = ExecutionFacts::default();
        let prepared =
            self.require_retrieval_continuation(control, &observation, &prompt, &mut facts);
        let (binding, deadline, cancellation) = match prepared {
            Ok(value) => value,
            Err(cause) => {
                return Err(NativeRetrievalExecutionErrorV1 {
                    cause,
                    observation,
                    facts,
                });
            }
        };
        let mut native_control = NativeRunControl::Direct(control);
        let request_id = observation.intent().request().request_id.clone();
        let query = observation.intent().input().query.clone();
        let mut pending_capture = None;
        let mut profile = RunProfile::Retrieval {
            observation: &observation,
            deadline,
            cancellation: &cancellation,
            facts: &mut facts,
        };
        let result: Result<NativeRunOutput> = async {
            let output = self
                .run_once_with_profile(
                    &mut native_control,
                    NativeRunRequest {
                        request_id: &request_id,
                        prompt,
                        context_query: Some(query),
                        intelligence: Some(&binding),
                        cancellation: &cancellation,
                    },
                    &mut pending_capture,
                    &mut profile,
                )
                .await?;
            profile.observe_output(&output);
            if !output.terminal_observed && cancellation.is_cancelled() {
                profile.cancel(&mut native_control, &request_id).await?;
            }
            let settled = profile
                .settle(&mut native_control, &request_id, output)
                .await?;
            let output = settled
                .observation
                .ok_or("retrieval execution settlement omitted its normalized observation")?;
            profile.observe_output(&output);
            if let (Some(owner), Some(pending)) = (&self.observation_owner, pending_capture) {
                owner.publish(&self.config, &request_id, pending, &output)?;
            }
            Ok(output)
        }
        .await;
        drop(profile);
        match result {
            Ok(output) => Ok(NativeRetrievalExecutionV1 {
                observation,
                facts,
                output,
            }),
            Err(cause) => Err(NativeRetrievalExecutionErrorV1 {
                cause,
                observation,
                facts,
            }),
        }
    }

    fn require_retrieval_continuation(
        &self,
        control: &DurableInferenceControl,
        observation: &NativeRetrievalObservationV1,
        prompt: &str,
        facts: &mut ExecutionFacts,
    ) -> Result<(NativeIntelligenceRunBinding, Instant, CancellationToken)> {
        // All original caller material is bounded before cloning or hashing.
        if prompt.is_empty() || prompt.len() > super::MAX_PROMPT_BYTES {
            return Err("prompt must contain 1..32768 bytes".into());
        }
        observation
            .revalidate_fresh_context_custody_v1(control)
            .map_err(custody_error)?;
        let intent = observation.intent();
        let input = intent.input();
        let request = intent.request();
        if request.principal_id != self.config.agent_id.to_string()
            || request.worker_generation != self.config.generation
            || request.model != self.config.model
        {
            return Err("original retrieval native request does not match this driver".into());
        }
        let binding = NativeIntelligenceRunBinding {
            run_id: input.run_id.clone(),
            expected_revision: input.run_revision,
            context_digest: input.run_context_digest.clone(),
            envelope_digest: input.run_envelope_digest.clone(),
        };
        let payload = bind_thread_history(
            native_source_payload_digest(
                prompt,
                &Some(input.query.clone()),
                &self.config.agentd_socket,
                self.config.timeout.as_millis(),
                Some(&binding),
            )?,
            self.persistent_thread_history,
        )?;
        if payload != request.payload_digest {
            return Err("continuation differs from the complete original native request".into());
        }
        if let Some(previous) =
            control.native_retrieval_prepared_dispatch_v1(&request.request_id)?
        {
            facts.native_acknowledged = Some(previous.current().clone());
            facts.prepared = Some(previous.clone());
            return Err(
                "existing retrieval preparation is reconcile-only; never start another turn".into(),
            );
        }
        let native = control
            .native_record(&request.request_id)
            .ok_or("original native reservation is unavailable")?;
        if native.request != *request || native.state != NativeReservationState::Reserved {
            return Err("original native reservation changed before continuation".into());
        }
        let (_, deadline, cancellation) = observation
            .continuation_custody_v1()
            .map_err(custody_error)?;
        observation
            .revalidate_fresh_context_custody_v1(control)
            .map_err(custody_error)?;
        Ok((binding, deadline, cancellation.clone()))
    }
}
