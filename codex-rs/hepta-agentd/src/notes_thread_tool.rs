//! Finite Notes tools for one original App Server thread. The model supplies
//! only text and an observed revision. Root, thread identity, operation owner,
//! target, profile, and provenance come from the retained trusted composition.
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_app_server_protocol::DynamicToolFunctionSpec;
use codex_app_server_protocol::DynamicToolSpec;
use codex_hepta_memory::NotesDocumentState;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdNotesLiteralAdapter;
use crate::AgentdNotesLiteralBindings;
use crate::AgentdNotesPreparedObjective;
use crate::AgentdRootProductionAttachment;
use crate::notes_action_observer::NotesActionDocumentV1;
use crate::notes_action_observer::original_notes_status;
use crate::notes_literal_adapter::NotesAdapterProfile;
use crate::notes_literal_adapter::invalid;
use crate::text_session::AgentdTextSessionConfig;

#[path = "notes_thread_human.rs"]
pub(crate) mod human;
#[path = "notes_thread_items.rs"]
mod items;
#[path = "notes_thread_proof.rs"]
mod proof;
#[path = "notes_thread_runtime.rs"]
mod runtime;
#[path = "notes_thread_status.rs"]
mod status;
#[path = "paired_training_trigger.rs"]
mod training_trigger;
use crate::notes_literal_adapter::recorded::RecordedNotesThreadOperation;
use human::VerifiedHumanTurn;
use proof::OriginalNotesThreadItem;
use proof::VerifiedNotesThreadCall;
use proof::VerifiedNotesThreadOperation;
use status::StatusArguments;

pub(crate) const READ_TOOL: &str = "hepta_notes_state";
pub(crate) const REPLACE_TOOL: &str = "hepta_notes_replace";
pub(crate) const STATUS_TOOL: &str = "hepta_notes_status";

/// Install this exact catalog at the original `thread/start`. Resume must use
/// the original owner's retained catalog and cannot silently add tools.
pub fn original_notes_thread_tools() -> Vec<DynamicToolSpec> {
    [
        (READ_TOOL, "Read the attached Notes document identity, current revision and content hash. This does not grant write authority.", json!({
            "type":"object", "properties":{}, "required":[], "additionalProperties":false
        })),
        (REPLACE_TOOL, "Replace the attached Notes document once per original turn with exact text at the revision returned by hepta_notes_state. Root must authorize the original operation. After any attempt, use only hepta_notes_status or hepta_notes_state in this turn. A new call ID cannot repeat an unknown effect.", json!({
            "type":"object", "properties":{
                "text":{"type":"string", "maxLength":4096},
                "expected_revision":{"type":"integer", "minimum":0}
            }, "required":["text","expected_revision"], "additionalProperties":false
        })),
        (STATUS_TOOL, "Read only an original hepta_notes_replace result in this same thread. Supply its original turn_id and call_id, or selector {kind: latest_original_replace} when a lost reply or compacted context hid those IDs. Discovery checks at most 16 original turns and returns the first write of the latest matching turn, never a retry call. Unknown/window_exhausted means do not repeat the effect. The complete protected sender cut can recover lost Core identities; source_domain and selection_scope distinguish that retained result. Original receipt/target and current_document are separate. Legacy missing references remain unknown. This never prepares, signs, sends, or repeats an effect.", json!({
            "type":"object", "properties":{
                "turn_id":{"type":"string","maxLength":128},
                "call_id":{"type":"string","maxLength":128},
                "selector":{"type":"object", "properties":{"kind":{"type":"string","enum":["latest_original_replace"]}},"required":["kind"],"additionalProperties":false}
            }, "oneOf":[
                {"required":["turn_id","call_id"],"not":{"required":["selector"]}},
                {"required":["selector"],"not":{"anyOf":[{"required":["turn_id"]},{"required":["call_id"]}]}}
            ], "additionalProperties":false
        })),
    ].into_iter().map(|(name, description, input_schema)| DynamicToolSpec::Function(DynamicToolFunctionSpec {
        name: name.into(), description: description.into(), input_schema, defer_loading: false,
    })).collect()
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ReplaceArguments {
    text: String,
    expected_revision: u64,
}

/// A required original-Agentd task. It owns one original connection and one
/// non-cloneable adapter; no renderer message can construct a tool proof.
pub struct AgentdNotesThreadToolRuntime {
    adapter: AgentdNotesLiteralAdapter,
    route: AgentdTextSessionConfig,
    session: Option<crate::AgentdNotesSessionLifetime>,
    seed: Option<crate::NotesThreadSeedReceipt>,
    paired_turns:
        Option<tokio::sync::mpsc::Receiver<crate::paired_original_turn::PendingPairedTurn>>,
    paired_preparation: Option<crate::paired_preparation::PreparationLane>,
    paired_training: Option<crate::paired_preparation::training::TrainingLane>,
    paired_training_trigger: Option<training_trigger::OriginalTrainingTrigger>,
}

impl AgentdConfig {
    /// Select the explicit model-tool profile, original protected writer and
    /// fixed existing thread. This is mutually exclusive with the literal UI.
    pub fn with_root_notes_thread_tools(
        self,
        attachment: &AgentdRootProductionAttachment,
        bindings: AgentdNotesLiteralBindings,
        route: AgentdTextSessionConfig,
        deadline: Duration,
    ) -> Result<Self, AgentdError> {
        if route.agent_id != self.identity().agent_id
            || route.spawn_generation != self.identity().spawn_generation
            || route.control_socket != self.identity().control_socket
            || route.codex_home != self.identity().home_root
            || route.thread_id.is_empty()
            || route.thread_id.len() > 128
            || route.app_server_session_id.is_empty()
            || route.app_server_session_id.len() > 256
        {
            return Err(invalid(
                "original Notes thread differs from this retained Agentd",
            ));
        }
        let (configured, adapter) = self.with_root_notes_adapter(
            attachment,
            bindings,
            deadline,
            NotesAdapterProfile::OriginalThread,
        )?;
        configured.install_original_notes_thread_tools(Self::thread_tool_runtime(adapter, route))
    }

    fn thread_tool_runtime(
        adapter: AgentdNotesLiteralAdapter,
        route: AgentdTextSessionConfig,
    ) -> AgentdNotesThreadToolRuntime {
        AgentdNotesThreadToolRuntime {
            adapter,
            route,
            session: None,
            seed: None,
            paired_turns: None,
            paired_preparation: None,
            paired_training: None,
            paired_training_trigger: None,
        }
    }
}

impl AgentdNotesThreadToolRuntime {
    pub(crate) fn install_paired_training_consumer(
        &mut self,
        plan: crate::PairedTrainingPlanV1,
        training: crate::AgentdPairedTraining,
    ) -> Result<
        (
            crate::paired_preparation::training::consumer::OriginalPairedTrainingConsumer,
            tokio::sync::oneshot::Receiver<
                crate::paired_preparation::training::consumer::OriginalPairedTrainingDelivery,
            >,
        ),
        AgentdError,
    > {
        if self.paired_training_trigger.is_some() || self.paired_training.is_none() {
            return Err(invalid(
                "original paired consumer requires one installed training lane",
            ));
        }
        let (trigger, request) =
            training_trigger::OriginalTrainingTrigger::new(plan, self.route.thread_id.clone())?;
        let owner =
            crate::paired_preparation::training::consumer::OriginalPairedTrainingConsumer::new(
                training, request,
            );
        self.paired_training_trigger = Some(trigger);
        Ok(owner)
    }

    pub(crate) fn install_paired_training(
        &mut self,
        client: crate::AgentdPairedMaterialClient,
    ) -> Result<crate::AgentdPairedTraining, AgentdError> {
        if self.paired_training.is_some() {
            return Err(invalid("original paired training owner already installed"));
        }
        self.adapter.check_available()?;
        let preparation = self.paired_preparation.as_ref().ok_or_else(|| {
            invalid("original paired preparation journal must already be installed")
        })?;
        let (handle, lane) = crate::paired_preparation::training::TrainingLane::attach(
            &preparation.journal,
            client,
        )?;
        self.paired_training = Some(lane);
        Ok(handle)
    }

    pub(crate) fn install_paired_preparation(
        &mut self,
        registration: crate::PairedPreparationRegistration,
    ) -> Result<crate::AgentdPairedPreparation, AgentdError> {
        if self.paired_preparation.is_some() {
            return Err(invalid("original paired preparation already installed"));
        }
        self.adapter.check_available()?;
        let (handle, lane) = crate::paired_preparation::channel(
            Arc::clone(&self.adapter.writer),
            registration,
            self.route.clone(),
        )?;
        self.paired_preparation = Some(lane);
        Ok(handle)
    }

    pub(crate) fn install_paired_verifier(
        &mut self,
    ) -> Result<crate::AgentdPairedTurnVerifier, AgentdError> {
        if self.paired_turns.is_some() {
            return Err(invalid("original paired verifier already installed"));
        }
        let (handle, receiver) = crate::paired_original_turn::channel();
        self.paired_turns = Some(receiver);
        Ok(handle)
    }

    pub(crate) async fn latest_recovery_operation(
        &self,
        previous: &codex_hepta_memory::NotesTargetIdentity,
    ) -> Result<String, AgentdError> {
        self.seed
            .as_ref()
            .ok_or_else(|| invalid("original seed absent during recorded recovery"))?
            .verify_persisted()?;
        self.session
            .as_ref()
            .ok_or_else(|| invalid("original Session absent during recorded recovery"))?
            .check_alive()?;
        self.adapter
            .latest_recorded_recovery_operation(&self.route, previous)
            .await
    }
    pub(crate) fn install_seed(
        &mut self,
        seed: crate::NotesThreadSeedReceipt,
    ) -> Result<(), AgentdError> {
        if self.seed.is_some()
            || seed.codex_home != self.route.codex_home
            || seed.thread_id != self.route.thread_id
            || seed.app_server_session_id != self.route.app_server_session_id
            || seed.model_tuple_digest()? != self.adapter.bindings.model_tuple_digest
        {
            return Err(invalid(
                "original Notes seed differs from the retained model route",
            ));
        }
        seed.verify_persisted()?;
        self.seed = Some(seed);
        Ok(())
    }
    pub(crate) fn install_session(
        &mut self,
        session: crate::AgentdNotesSessionLifetime,
    ) -> Result<(), AgentdError> {
        if self.session.is_some() {
            return Err(invalid("original Notes Session is already held"));
        }
        session.check_alive()?;
        self.session = Some(session);
        Ok(())
    }

    pub(crate) fn validate_for(&self, config: &AgentdConfig) -> Result<(), AgentdError> {
        let writer = config
            .production_writer_host()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        if self.adapter.identity != *config.identity()
            || !Arc::ptr_eq(&self.adapter.writer, &writer.writer())
            || config.notes_objective().as_ref().map(|notes| &notes.target)
                != Some(self.adapter.observer.target())
        {
            return Err(invalid(
                "original Notes thread tool differs from its writer/target",
            ));
        }
        self.adapter.check_available()
    }

    async fn observe_document(&self) -> Result<NotesDocumentState, AgentdError> {
        self.adapter.check_available()?;
        let end = Instant::now() + self.adapter.deadline;
        let permit = Arc::clone(&self.adapter.blocking)
            .try_acquire_owned()
            .map_err(|_| invalid("previous original Notes observation is still running"))?;
        let observer = self.adapter.observer.clone();
        let root = self.adapter.retain_root_session();
        let state = tokio::time::timeout(
            end.saturating_duration_since(Instant::now()),
            tokio::task::spawn_blocking(move || {
                let _root_lifetime = root;
                let _permit = permit;
                if Instant::now() >= end {
                    return Err(invalid("original Notes observation expired before start"));
                }
                observer.observe_document()
            }),
        )
        .await
        .map_err(|_| invalid("original Notes observation timed out"))?
        .map_err(|_| invalid("original Notes observation worker failed"))??;
        self.adapter.check_available()?;
        tokio::time::timeout(
            end.saturating_duration_since(Instant::now()),
            self.adapter.writer.validate_notes_document_read(&state),
        )
        .await
        .map_err(|_| invalid("original Notes read floor check timed out"))?
        .map_err(|error| invalid(&error.to_string()))?;
        self.adapter.check_available()?;
        Ok(state)
    }

    fn provenance(&self, call: &OriginalNotesThreadItem) -> Value {
        json!({
            "kind":"original_core_dynamic_tool", "thread_id":self.route.thread_id,
            "app_server_session_id":self.route.app_server_session_id,
            "turn_id":call.turn_id(), "call_id":call.call_id(),
            "callback_sha256":call.callback_digest().to_string(),
            "model_tuple_sha256":self.adapter.bindings.model_tuple_digest.to_string(),
            "runtime_body_sha256":self.adapter.bindings.runtime_body_digest.to_string(),
            "prompt_registry_sha256":self.adapter.bindings.prompt_registry_digest.to_string(),
            "artifact_set_sha256":self.adapter.bindings.artifact_set_digest.to_string(),
        })
    }

    async fn execute(
        &mut self,
        call: &VerifiedNotesThreadCall,
        human: &VerifiedHumanTurn,
    ) -> Result<Value, AgentdError> {
        if call.tool() == READ_TOOL {
            return Ok(
                json!({"provenance":self.provenance(call),"document":NotesActionDocumentV1::from(&self.observe_document().await?)}),
            );
        }
        if call.tool() != REPLACE_TOOL {
            return Err(invalid("operation status cannot enter Notes preparation"));
        }
        let arguments: ReplaceArguments = serde_json::from_value(call.arguments().clone())?;
        if arguments.text.trim().is_empty() || arguments.text.len() > 4096 {
            return Err(invalid("original Notes text exceeds its UTF-8 byte bound"));
        }
        let request_id = call.turn_intent_id(&self.route)?;
        let original_call_id = call.intent_id(&self.route)?;
        let end = Instant::now() + self.adapter.deadline;
        let prepared = self
            .adapter
            .prepare_thread(
                &request_id,
                &original_call_id,
                call.recorded_reference(&self.route),
                &arguments.text,
                arguments.expected_revision,
                human,
            )
            .await?;
        let submission = match prepared {
            AgentdNotesPreparedObjective::Retained(_) => None,
            ready @ AgentdNotesPreparedObjective::Ready { .. } => {
                let remaining = end
                    .checked_duration_since(Instant::now())
                    .filter(|value| !value.is_zero())
                    .ok_or_else(|| invalid("original Notes tool submission deadline elapsed"))?;
                // Consumes the same original sender fence once. No resend on a
                // lost acknowledgement or replayed original callback.
                Some(ready.submit_once(remaining).await?)
            }
        };
        let retained = submission.map(|observed| {
            observed.retention == crate::AgentdNotesObservationRetention::Acknowledged
        });
        self.observe_operation(call, retained).await
    }

    async fn observe_retained(
        &mut self,
        original: &VerifiedNotesThreadOperation,
    ) -> Result<Value, AgentdError> {
        self.observe_operation(original.original_item(), None).await
    }

    async fn observe_operation(
        &self,
        call: &OriginalNotesThreadItem,
        sender_observation_retained: Option<bool>,
    ) -> Result<Value, AgentdError> {
        let request_id = call.turn_intent_id(&self.route)?;
        let original_call_id = call.intent_id(&self.route)?;
        self.observe_original_reference(
            &request_id,
            &original_call_id,
            self.provenance(call),
            sender_observation_retained,
        )
        .await
    }

    fn recorded_provenance(&self, original: &RecordedNotesThreadOperation) -> Value {
        let reference = original.reference();
        json!({"kind":"original_protected_sender_reference", "thread_id":reference.thread_id,
            "app_server_session_id":reference.app_server_session_id,"turn_id":reference.turn_id,
            "call_id":reference.call_id,"callback_sha256":reference.callback_sha256,
            "model_tuple_sha256":self.adapter.bindings.model_tuple_digest.to_string()})
    }

    async fn observe_recorded(
        &self,
        original: &RecordedNotesThreadOperation,
    ) -> Result<Value, AgentdError> {
        let mut value = self
            .observe_original_reference(
                original.turn_intent_id(),
                original.call_intent_id(),
                self.recorded_provenance(original),
                None,
            )
            .await?;
        value["selection_scope"] = json!("retained_original_operation");
        Ok(value)
    }

    async fn observe_original_reference(
        &self,
        request_id: &str,
        original_call_id: &str,
        provenance: Value,
        sender_observation_retained: Option<bool>,
    ) -> Result<Value, AgentdError> {
        let run_id = self.adapter.run_id(request_id)?;
        let original = self
            .adapter
            .writer
            .retained_operation(&run_id)
            .await?
            .ok_or_else(|| invalid("original Notes operation disappeared"))?;
        let receipt = self
            .adapter
            .writer
            .retained_notes_terminal_receipt(&run_id)
            .await?;
        let request_sha256 = self
            .adapter
            .retained_thread_request_sha256(request_id, original_call_id)
            .await?;
        let payload: Value = serde_json::from_str(&original.payload_json)?;
        let original_target: codex_hepta_memory::NotesTargetIdentity =
            serde_json::from_value(payload["target"].clone())?;
        original_target
            .validate()
            .map_err(|error| invalid(&error))?;
        if payload["operation_id"] != run_id
            || original_target.destination_id() != original.operation.destination_id().as_str()
        {
            return Err(invalid(
                "original Notes result target differs from its source",
            ));
        }
        // Losing the application or its readback cannot erase an already
        // verified immutable source receipt. Report freshness separately.
        let document = self.observe_document().await.ok();
        original_notes_status(
            &original,
            receipt.as_deref(),
            document.as_ref(),
            request_sha256.as_deref(),
            provenance,
            sender_observation_retained,
        )
    }
}

#[cfg(test)]
#[path = "notes_thread_tool_tests.rs"]
mod tests;
