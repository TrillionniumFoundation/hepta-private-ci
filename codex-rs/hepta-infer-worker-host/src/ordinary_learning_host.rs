//! Explicit in-process host for an intelligence-bound ordinary request.
//! This borrows the one real driver. The caller holds the sole native control
//! and supplies its pre-admitted Agentd endpoint and protected Observer client.
//! Nothing here creates a model dispatch grant, trust root, or learning signer.
use codex_hepta_agentd::NativeTerminalDecisionV1;
use codex_hepta_agentd::OrdinaryDecisionJournalV1;
use codex_hepta_agentd::OrdinaryReservedDecisionV1;
use codex_hepta_agentd::SharedTerminalRuntimeErrorV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use std::fs::File;
use std::time::Duration;

use codex_hepta_agentd::OrdinaryDecisionFileV1;
use codex_hepta_agentd::OrdinaryDecisionInspectionV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_types::Digest32;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeDurableCaptureV1;
use super::NativeDurableLearningRunOutputV1;
use super::NativeDurableTerminalLearningV1;
use super::NativeIntelligenceLearningRunV1;
use super::NativeObserverPayloadV1;
use super::Result;
use super::UnixNativeTerminalObserverV1;

/// Inspect the exact file and live history for any ambiguous delivery.
/// No variant confers authority for dispatch or proves independent consumption.
#[must_use]
#[derive(Debug)]
pub enum OrdinaryDecisionSubmissionV1 {
    CancelledBeforeQueue,
    RequestMismatch,
    AwaitingHistory,
    OwnerError(Box<SharedTerminalRuntimeErrorV1>),
    Acknowledged(Box<SharedTerminalRuntimeRecoveryV1>),
}

pub struct OrdinaryLearningHostV1<'a> {
    driver: &'a AppServerModelDriver,
    workspace: Digest32,
    runtime: SharedTerminalRuntimeHandleV1,
    policy: Sha256Digest,
    observer: UnixNativeTerminalObserverV1,
    wait: Duration,
}

impl<'a> OrdinaryLearningHostV1<'a> {
    pub fn new(
        driver: &'a AppServerModelDriver,
        workspace: Digest32,
        runtime: SharedTerminalRuntimeHandleV1,
        policy: Sha256Digest,
        observer: UnixNativeTerminalObserverV1,
        wait: Duration,
    ) -> Result<Self> {
        if workspace.is_zero() || wait.is_zero() || wait > Duration::from_secs(30) {
            return Err("invalid ordinary host workspace or decision timeout".into());
        }
        Ok(Self {
            driver,
            workspace,
            runtime,
            policy,
            observer,
            wait,
        })
    }

    /// Use this digest when reserving a private Decision journal. The caller
    /// retains the operation and returned intent digest independently. The
    /// serialized identity contains only digests for prompt and context text.
    pub fn operation(&self, request: &NativeIntelligenceLearningRunV1) -> Result<Digest32> {
        let config = &self.driver.config;
        let binding = &request.intelligence;
        let text = |s: &str| Digest32::of_bytes(s.as_bytes()).into_array();
        let raw = serde_json::to_vec(&(
            "hepta.worker.ordinary-decision-operation.v1",
            self.workspace.into_array(),
            (config.agent_id.as_str(), config.generation, &config.model),
            (
                self.policy.as_str(),
                self.observer.endpoint_digest().to_string(),
            ),
            (
                &request.admission.request_id,
                request.admission.maximum_in_flight,
            ),
            (
                &binding.run_id,
                binding.expected_revision,
                &binding.context_digest,
                &binding.envelope_digest,
            ),
            text(&request.prompt),
            request.context_query.as_deref().map(text),
        ))?;
        Ok(Digest32::of_bytes(&raw))
    }

    /// Sync the exact generator intent before the owner admits a Decision.
    /// The caller retains the returned pin and operation in its private
    /// request record before committing. Call on a blocking thread. No
    /// ledger mutation, physical dispatch or new signature occurs here.
    pub fn reserve_decision(
        &self,
        request: &NativeIntelligenceLearningRunV1,
        journal: &OrdinaryDecisionJournalV1,
        file: File,
        directory: &File,
        original: &NativeTerminalDecisionV1,
    ) -> Result<Digest32> {
        if original.decision.episode_id.as_str() != request.intelligence.run_id {
            return Err("ordinary reservation does not identify this run".into());
        }
        Ok(journal.reserve(file, directory, self.operation(request)?, original)?)
    }

    /// A privately synced, request-bound, one-use alternative to the lower
    /// level reservation API. The ticket cannot be issued by deserialization.
    pub fn reserve_once(
        &self,
        request: &NativeIntelligenceLearningRunV1,
        journal: &OrdinaryDecisionJournalV1,
        file: File,
        directory: &File,
        original: &NativeTerminalDecisionV1,
    ) -> Result<OrdinaryReservedDecisionV1> {
        if original.decision.episode_id.as_str() != request.intelligence.run_id {
            return Err("ordinary reservation does not identify this run".into());
        }
        Ok(journal.reserve_once(file, directory, self.operation(request)?, original)?)
    }

    fn lookup(&self, request_id: &str) -> Result<Digest32> {
        let config = &self.driver.config;
        Self::lookup_key(
            self.workspace,
            config.agent_id.as_str(),
            config.generation,
            &config.model,
            self.policy.as_str(),
            &self.observer.endpoint_digest().to_string(),
            request_id,
        )
    }

    fn lookup_key(
        workspace: Digest32,
        agent: &str,
        generation: u64,
        model: &str,
        policy: &str,
        endpoint: &str,
        request_id: &str,
    ) -> Result<Digest32> {
        if request_id.is_empty() {
            return Err("missing ordinary lookup request ID".into());
        }
        let body = serde_json::to_vec(&(
            "hepta.worker.ordinary-lookup.v1",
            workspace.into_array(),
            agent,
            generation,
            model,
            policy,
            endpoint,
            request_id,
        ))?;
        Ok(Digest32::of_bytes(&body))
    }

    /// Read the original identities from the host's durable physical and
    /// capture journals. This requires no live driver, endpoint, signer, or
    /// previous-generation process. The caller supplies the configured ledger
    /// and private files. Only exact offline Decision inspection is exposed.
    pub fn inspect_saved_decision(
        control: &DurableInferenceControl,
        request_id: &str,
        ledger: Digest32,
        file: File,
        index: File,
    ) -> Result<OrdinaryDecisionInspectionV1> {
        let saved = control
            .native_capture_record(request_id)?
            .ok_or("missing saved capture")?;
        let physical = control
            .native_record(request_id)
            .ok_or("missing original native record")?;
        let request = &saved.request;
        let payload: NativeObserverPayloadV1 = serde_json::from_str(&request.request_json)?;
        let binding = payload.binding()?;
        let observed = &binding.observation;
        if request.native_request_id != request_id
            || request.ledger_binding_digest != ledger.to_string()
            || request.ledger_binding_digest != payload.ledger_binding_digest
            || request.expected_predecessor != payload.expected_predecessor
            || request.native_record_digest != payload.native_record_digest
            || request.observer_endpoint_digest != payload.observer_endpoint_digest
            || observed.operation_id.as_str() != request_id
            || physical.request.principal_id != observed.agent_id.to_string()
            || physical.request.worker_generation != observed.spawn_generation
            || physical.request.model != observed.model
            || physical.observation.as_ref() != Some(&payload.output)
        {
            return Err("recorded owner and physical capture differ".into());
        }
        let key = Self::lookup_key(
            binding.consumer_workspace_digest,
            observed.agent_id.as_str(),
            observed.spawn_generation,
            &observed.model,
            &binding.source_policy_id.to_string(),
            &request.observer_endpoint_digest,
            request_id,
        )?;
        let record = OrdinaryDecisionFileV1::reopen_indexed(file, index, ledger, key)?;
        if record.episode_id() != &observed.run_id {
            return Err("Decision and captured run differ".into());
        }
        Ok(record.for_inspection(binding.decision_event_digest)?)
    }

    /// Sync two private files in the same directory on a blocking thread.
    /// Associate the index with this request independently of the Decision.
    /// Calling submit_once on the returned ticket requires no extra pin write.
    pub fn reserve_indexed_once(
        &self,
        request: &NativeIntelligenceLearningRunV1,
        journal: &OrdinaryDecisionJournalV1,
        file: File,
        index: File,
        directory: &File,
        original: &NativeTerminalDecisionV1,
    ) -> Result<OrdinaryReservedDecisionV1> {
        if original.decision.episode_id.as_str() != request.intelligence.run_id {
            return Err("ordinary reservation does not identify this run".into());
        }
        Ok(journal.reserve_indexed_once(
            file,
            index,
            directory,
            self.lookup(&request.admission.request_id)?,
            self.operation(request)?,
            original,
        )?)
    }

    /// The host supplies the configured ledger and the request's own private
    /// index. No original prompt or in-memory operation digest is required.
    /// Only reopens a record. It cannot reconstruct a submission ticket.
    pub fn reopen_decision(
        &self,
        request_id: &str,
        ledger: Digest32,
        file: File,
        index: File,
    ) -> Result<OrdinaryDecisionFileV1> {
        Ok(OrdinaryDecisionFileV1::reopen_indexed(
            file,
            index,
            ledger,
            self.lookup(request_id)?,
        )?)
    }

    /// The caller first persists both ticket identities in its private request
    /// record. Consume the ticket even on cancellation. A lost response after
    /// submission may mask a durable commit. Reconcile the file, never submit
    /// another ticket to resolve ambiguity.
    pub async fn submit_once(
        &self,
        request: &NativeIntelligenceLearningRunV1,
        ticket: OrdinaryReservedDecisionV1,
        cancel: &CancellationToken,
    ) -> OrdinaryDecisionSubmissionV1 {
        use OrdinaryDecisionSubmissionV1 as Status;
        if cancel.is_cancelled() {
            return Status::CancelledBeforeQueue;
        }
        if self.operation(request).ok() != Some(ticket.operation_digest()) {
            return Status::RequestMismatch;
        }
        let result = tokio::select! {
            biased;
            _=cancel.cancelled()=>return Status::AwaitingHistory,
            r=timeout(self.wait,self.runtime.call(Request::ReservedDecision(Box::new(ticket))))=>r,
        };
        match result {
            Ok(Ok(Reply::Append(receipt))) => Status::Acknowledged(Box::new(
                SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt),
            )),
            Ok(Err(e)) => Status::OwnerError(Box::new(e)),
            Err(_) | Ok(Ok(_)) => Status::AwaitingHistory,
        }
    }

    async fn recover(
        &self,
        record: &OrdinaryDecisionFileV1,
        cancel: &CancellationToken,
    ) -> Result<(NativeDurableTerminalLearningV1, Digest32, Digest32)> {
        let (original, history) = tokio::select! {
            biased;
            _=cancel.cancelled()=>return Err("ordinary decision check cancelled".into()),
            data=timeout(self.wait,record.confirmed_for_capture(&self.runtime))=>data??,
        };
        let learning = NativeDurableTerminalLearningV1::new(
            self.runtime.clone(),
            self.policy.clone(),
            original,
            self.observer.clone(),
            self.wait,
        )?;
        Ok((
            learning,
            history.append.event_digest,
            history.ledger_binding_digest,
        ))
    }

    /// First dispatch only. Retrying this call cannot repeat a physical record.
    /// Ordinary driver admission, final-use authority and the native Observer
    /// retain their full checks. The capture status is separate from output.
    pub async fn run(
        &self,
        control: &mut DurableInferenceControl,
        request: NativeIntelligenceLearningRunV1,
        record: &OrdinaryDecisionFileV1,
        cancel: &CancellationToken,
    ) -> Result<NativeDurableLearningRunOutputV1> {
        if self.operation(&request)? != record.operation_digest()
            || record.episode_id().as_str() != request.intelligence.run_id
        {
            return Err("journal does not bind this ordinary request".into());
        }
        // An abandoned reservation can share the same signed Decision as
        // a later successful attempt. Its prefix permits inspection only.
        // Recovery of an existing physical request stays read-only.
        if !record.has_local_acknowledgement() {
            return Err("first dispatch requires this reservation's local acknowledgement".into());
        }
        let id = &request.admission.request_id;
        if control.native_record(id).is_some() || control.native_capture_record(id)?.is_some() {
            return Err("existing physical request requires read-only reconciliation".into());
        }
        let (learning, _, _) = self.recover(record, cancel).await?;
        if cancel.is_cancelled() {
            return Err("cancelled before native dispatch".into());
        }
        self.driver
            .run_intelligence_with_durable_learning(control, request, Some(&learning), cancel)
            .await
    }

    /// No prompt, new physical call, or new Observer submission on cold read.
    /// The operation is looked up by the host using its own retained request ID.
    pub async fn reconcile(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        operation: Digest32,
        record: &OrdinaryDecisionFileV1,
        cancel: &CancellationToken,
    ) -> Result<NativeDurableCaptureV1> {
        let saved = control
            .native_capture_record(request_id)?
            .ok_or("missing saved ordinary attempt")?;
        let payload: NativeObserverPayloadV1 = serde_json::from_str(&saved.request.request_json)?;
        let binding = payload.binding()?;
        if operation != record.operation_digest()
            || saved.request.native_request_id != request_id
            || binding.observation.operation_id.as_str() != request_id
            || binding.observation.agent_id != self.driver.config.agent_id
            || binding.observation.spawn_generation != self.driver.config.generation
            || binding.observation.model != self.driver.config.model
            || binding.observation.run_id != *record.episode_id()
            || binding.consumer_workspace_digest != self.workspace
            || binding.source_policy_id.to_string() != self.policy.as_str()
            || self.observer.endpoint_digest().to_string() != saved.request.observer_endpoint_digest
        {
            return Err("saved attempt does not match this host or Decision".into());
        }
        let (learning, event, ledger) = self.recover(record, cancel).await?;
        if event != binding.decision_event_digest
            || ledger.to_string() != saved.request.ledger_binding_digest
        {
            return Err("saved attempt was made against another ledger or Decision".into());
        }
        Ok(learning
            .reconcile_capture(control, request_id, cancel)
            .await)
    }
}
