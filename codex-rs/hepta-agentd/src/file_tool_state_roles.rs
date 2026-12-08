//! Today's independently signed current-source freeze for conditional state.
//! Historical tool execution remains external/unanchored. This is neither a
//! GoalError Dataset nor authority to update, publish, select, or adopt a model.
use super::*;
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_dataset::PolicyToolStateDatasetEntryV1;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_signed_independent_roles_v1;
use serde_json::Value;
use serde_json::json;

pub(crate) struct FileToolStateDatasetRolesV1 {
    observer: FileLearningCustodyV1,
    evaluator: FileLearningCustodyV1,
}

/// Complete original signatures and source bytes. Private construction and
/// current revalidation are both required; a descriptor digest is not a grant.
pub(crate) struct FrozenToolStateDatasetV1 {
    roles: Arc<FileToolStateDatasetRolesV1>,
    proposal: Vec<u8>,
    parameter_scope: String,
    observation_payload: Vec<u8>,
    observation: SignedLearningEvidenceV1,
    freeze_payload: Vec<u8>,
    freeze: SignedLearningEvidenceV1,
    descriptor: Vec<u8>,
}

pub(crate) struct CapturedToolStateFreezeV1 {
    frozen: Option<FrozenToolStateDatasetV1>,
    report: Value,
    completion: std::result::Result<(), String>,
}
impl CapturedToolStateFreezeV1 {
    pub(crate) fn report(&self) -> &Value {
        &self.report
    }
    pub(crate) fn checked(&self) -> Result<&FrozenToolStateDatasetV1> {
        self.completion.as_ref().map_err(|error| {
            format!("original Tool freeze retained; current use refused: {error}")
        })?;
        self.frozen
            .as_ref()
            .ok_or_else(|| "complete original Tool freeze absent".into())
    }
}

pub(crate) struct FrozenToolStateDatasetEntryV1<'a> {
    frozen: &'a FrozenToolStateDatasetV1,
    source: &'a PolicyToolStateDatasetEntryV1<'a>,
    current: &'a dyn Fn() -> Result<()>,
}
impl FrozenToolStateDatasetEntryV1<'_> {
    pub(crate) fn check_current(&self) -> Result<()> {
        (self.current)()
    }
    pub(crate) fn descriptor_bytes(&self) -> &[u8] {
        self.frozen.descriptor_bytes()
    }
    pub(crate) fn digest(&self) -> Digest32 {
        self.frozen.digest()
    }
    pub(crate) fn parameter_scope(&self) -> &str {
        self.frozen.parameter_scope()
    }
    pub(crate) fn proposal_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.frozen.proposal)
    }
    /// The caller already performed full source admission. This last role
    /// scope holds the real Ledger writer and never reenters its Artifact owner.
    pub(crate) fn with_verified_roles<T>(
        &self,
        consume: impl FnOnce(&ToolStateFinalRoleGateV1<'_>) -> T,
    ) -> Result<T> {
        self.frozen.with_verified_roles(self.source, consume)
    }
}

/// Only created under the original locked Ledger, Memory cut and SQLite Replay
/// scope. It tightens already verified windows; it cannot construct CURRENT.
pub(crate) struct ToolStateFinalRoleGateV1<'a> {
    observed: VerifiedLearningEvidenceV1,
    evaluated: VerifiedLearningEvidenceV1,
    source: &'a PolicyToolStateDatasetEntryV1<'a>,
}
impl ToolStateFinalRoleGateV1<'_> {
    pub(crate) fn recheck_observed_time(&self, now: u64) -> Result<()> {
        self.source.recheck_immutable_time(now)?;
        verify_signed_independent_roles_v1(&self.observed, &self.evaluated, now)?;
        Ok(())
    }
}

pub(crate) struct FrozenToolStateDatasetOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) source_and_role_postcheck: Result<()>,
    pub(crate) admission_elapsed_nanos: u128,
    pub(crate) callback_elapsed_nanos: u128,
    pub(crate) current_check_calls: u64,
    pub(crate) current_check_elapsed_nanos: u128,
}

#[derive(Debug, thiserror::Error)]
#[error("signed Tool Dataset admission failed after {elapsed_nanos} ns: {source}")]
struct ToolStateFreezeAdmissionErrorV1 {
    elapsed_nanos: u128,
    #[source]
    source: Box<dyn std::error::Error + Send + Sync>,
}

fn retain_signature(
    captured: Result<CapturedLearningSignatureV1>,
    original: &mut Option<SignedLearningEvidenceV1>,
    report: &mut Value,
) -> Result<()> {
    match captured {
        Ok(captured) => {
            // A complete signature must survive a later current/journal error.
            // Its presence is not proof that SIGNED.json became durable.
            *original = Some(captured.original);
            *report = json!({"call_attempted":true,"capture_returned":true,"original_signature_returned":true,
                "current_check_passed":captured.current.is_ok(),"current_check_error":captured.current.as_ref().err().map(ToString::to_string),
                "journal_resolution":if captured.current.is_ok(){"SIGNER_RETURNED_CURRENT"}else{"UNKNOWN_DURABILITY; RECONCILE ORIGINAL INTENT"},
                "signed_file_separately_read_back":false,"retry_authorized":false});
            captured.current
        }
        Err(error) => {
            *report = json!({"call_attempted":true,"capture_returned":false,"original_signature_returned":false,
                "actual_signing_status":"UNKNOWN","journal_resolution":"UNKNOWN; RECONCILE ORIGINAL INTENT",
                "error":error.to_string(),"retry_authorized":false});
            Err(error)
        }
    }
}

impl FileToolStateDatasetRolesV1 {
    pub(crate) fn open(
        observer: FileLearningSignerConfigV1,
        evaluator: FileLearningSignerConfigV1,
        learning: Arc<IntuitionPolicyLearningSink>,
        clock: Arc<HostAnchoredAuthorityClockV1>,
    ) -> Result<Arc<Self>> {
        let observer =
            FileLearningCustodyV1::open(observer, Role::Observer, learning.clone(), clock.clone())?;
        let evaluator = FileLearningCustodyV1::open(evaluator, Role::Evaluator, learning, clock)?;
        if observer.principal.principal_id == evaluator.principal.principal_id
            || observer.controller == evaluator.controller
        {
            return Err("Tool source Observer and freeze Evaluator require independent actual enrolled controllers".into());
        }
        Ok(Arc::new(Self {
            observer,
            evaluator,
        }))
    }

    /// The only signing input is a live source entry plus the complete identity
    /// validated against the actual registered child. No raw-payload signer is
    /// exported, and original expired/uncertain journal operations never renew.
    pub(crate) fn freeze(
        self: &Arc<Self>,
        source: &PolicyToolStateDatasetEntryV1<'_>,
        identity: &PolicyToolStateIdentityV1,
    ) -> CapturedToolStateFreezeV1 {
        let started = std::time::Instant::now();
        let mut observation = None;
        let mut freeze = None;
        let mut observation_return = json!({"call_attempted":false});
        let mut freeze_return = json!({"call_attempted":false});
        let mut observation_payload = Vec::new();
        let mut freeze_payload = Vec::new();
        let mut original = None;
        let mut phase_marks = Vec::new();
        let operation: Result<()> = (|| {
            source.check_current()?;
            phase_marks.push(json!({"phase":"initial_source_checked","elapsed_nanos":started.elapsed().as_nanos()}));
            if source.parameter_scope() != identity.parameter_scope() {
                return Err(
                    "Tool Dataset Replay scope differs from actual pinned child identity".into(),
                );
            }
            // Compact signed commitment keeps the existing 1 MiB signer limit.
            // Every committed byte is retained in the complete descriptor.
            observation_payload = serde_json::to_vec(&json!({
                "schema":"hepta.actual-current-tool-state-source-observation.v1",
                "target":"conditional_state_function_constraint","parameter_scope":identity.parameter_scope(),
                "complete_identity":identity.value(),"complete_proposal_bytes":source.signing_payload().len(),
                "complete_proposal_sha256":Digest32::of_bytes(source.signing_payload()).to_string(),
                "public_inputs_sha256":Digest32::of_bytes(source.public_inputs()).to_string(),
                "prior_payload_sha256":Digest32::of_bytes(source.prior_payload()).to_string(),
                "historical_execution_custody":false,"independent_goal_error_labels":0,
                "statement":"today's current-source read; no historical execution attestation"}))?;
            phase_marks.push(
                json!({"phase":"observer_sign_call","elapsed_nanos":started.elapsed().as_nanos()}),
            );
            let captured = self
                .observer
                .sign_captured_in_writer_scope(&observation_payload, |scope| {
                    source.check_current_in_learning_scope(scope)
                });
            phase_marks.push(json!({"phase":"observer_sign_return","elapsed_nanos":started.elapsed().as_nanos()}));
            retain_signature(captured, &mut observation, &mut observation_return)?;
            let observed = observation
                .as_ref()
                .ok_or("original Observer return absent")?;
            freeze_payload = serde_json::to_vec(&json!({
                "schema":"hepta.actual-current-tool-state-freeze.v1","parameter_scope":identity.parameter_scope(),
                "complete_proposal_sha256":Digest32::of_bytes(source.signing_payload()).to_string(),
                "original_observation_payload_utf8":std::str::from_utf8(&observation_payload)?,
                "original_observation":wire::Record::original(&self.observer, observed),
                "native_dataset_v3":false,"independent_science_n":0,"adoption":"NO_ADOPTION"}))?;
            // Only immutable JSON construction intervened. The full actual
            // source gate below is later and remains inside the real writer.
            phase_marks.push(
                json!({"phase":"evaluator_sign_call","elapsed_nanos":started.elapsed().as_nanos()}),
            );
            let captured = self
                .evaluator
                .sign_captured_in_writer_scope(&freeze_payload, |scope| {
                    source.check_current_in_learning_scope(scope)?;
                    self.observer
                        .verify(scope.writer, observed, &observation_payload)?;
                    Ok(())
                });
            phase_marks.push(json!({"phase":"evaluator_sign_return","elapsed_nanos":started.elapsed().as_nanos()}));
            retain_signature(captured, &mut freeze, &mut freeze_return)?;
            let evaluated = freeze.as_ref().ok_or("original Evaluator return absent")?;
            let descriptor = serde_json::to_vec(&json!({
                "schema":"hepta.original-signed-tool-state-dataset.v1",
                "target":"conditional_state_function_constraint","parameter_scope":identity.parameter_scope(),
                "complete_identity":identity.value(),
                "complete_proposal_utf8":std::str::from_utf8(source.signing_payload())?,
                "observation_payload_utf8":std::str::from_utf8(&observation_payload)?,
                "original_observation":wire::Record::original(&self.observer, observed),
                "freeze_payload_utf8":std::str::from_utf8(&freeze_payload)?,
                "original_evaluator":wire::Record::original(&self.evaluator, evaluated),
                "source_origin":"native-received-content-bound-external-unanchored",
                "native_execution_custody":false,"native_dataset_v3":false,
                "independent_goal_error_labels":0,"independent_science_n":0,
                "model_update_authority":false,"adoption":"NO_ADOPTION"}))?;
            original = Some(FrozenToolStateDatasetV1 {
                roles: self.clone(),
                proposal: source.signing_payload().to_vec(),
                parameter_scope: identity.parameter_scope().into(),
                observation_payload: observation_payload.clone(),
                observation: observed.clone(),
                freeze_payload: freeze_payload.clone(),
                freeze: evaluated.clone(),
                descriptor,
            });
            Ok(())
        })();
        // Preserve both original signatures even if withdrawal/expiry occurs
        // afterwards. A failure here never means signing was not attempted.
        phase_marks.push(
            json!({"phase":"freeze_postcheck_call","elapsed_nanos":started.elapsed().as_nanos()}),
        );
        let postcheck = if let Some(value) = &original {
            value.require_current(source)
        } else {
            source.check_current()
        };
        phase_marks.push(
            json!({"phase":"freeze_postcheck_return","elapsed_nanos":started.elapsed().as_nanos()}),
        );
        let completion = match (&operation, &postcheck) {
            (Ok(()), Ok(())) => Ok(()),
            _ => Err(format!(
                "freeze: {}; postcheck: {}",
                operation
                    .as_ref()
                    .err()
                    .map(ToString::to_string)
                    .unwrap_or_default(),
                postcheck
                    .as_ref()
                    .err()
                    .map(ToString::to_string)
                    .unwrap_or_default()
            )),
        };
        let report = json!({"schema":"hepta.captured-current-tool-state-freeze.v1",
            "status":if completion.is_ok(){"ORIGINAL_CURRENT_FREEZE"}else{"ORIGINAL_RETAINED_USE_REFUSED"},
            "complete_proposal_utf8":String::from_utf8_lossy(source.signing_payload()),
            "observation_payload_utf8":String::from_utf8_lossy(&observation_payload),
            "original_observation":observation.as_ref().map(|value|wire::Record::original(&self.observer,value)),
            "original_observation_signing_return":observation_return,
            "freeze_payload_utf8":String::from_utf8_lossy(&freeze_payload),
            "original_evaluator":freeze.as_ref().map(|value|wire::Record::original(&self.evaluator,value)),
            "original_evaluator_signing_return":freeze_return,
            "complete_descriptor_utf8":original.as_ref().map(|value|String::from_utf8_lossy(value.descriptor_bytes())),
            "dataset_sha256":original.as_ref().map(|value|value.digest().to_string()),
            "operation_error":operation.err().map(|e|e.to_string()),"postcheck_error":postcheck.err().map(|e|e.to_string()),
            "elapsed_nanos":started.elapsed().as_nanos(),"phase_elapsed_marks":phase_marks,"retry_authorized":false,
            "independent_science_n":0,"model_update_authority":false,"adoption":"NO_ADOPTION"});
        CapturedToolStateFreezeV1 {
            frozen: original,
            report,
            completion,
        }
    }
}

#[cfg(test)]
#[path = "file_tool_state_capture_tests.rs"]
mod capture_tests;

impl FrozenToolStateDatasetV1 {
    pub(crate) fn descriptor_bytes(&self) -> &[u8] {
        &self.descriptor
    }
    pub(crate) fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.descriptor)
    }
    pub(crate) fn parameter_scope(&self) -> &str {
        &self.parameter_scope
    }
    fn require_current(&self, source: &PolicyToolStateDatasetEntryV1<'_>) -> Result<()> {
        if source.signing_payload() != self.proposal.as_slice()
            || source.parameter_scope() != self.parameter_scope
        {
            return Err("original Tool Dataset body, prior Artifact, sources or exact Replay grants changed".into());
        }
        // These immutable byte/scope comparisons do not use authority. Perform
        // the full actual source check once, after them, not both before and
        // after. Complete source I/O precedes the final authenticated role scope.
        // A trailing large source read must not stale a successful role check.
        source.check_current()?;
        self.with_verified_roles(source, |_| ())
    }

    fn with_verified_roles<T>(
        &self,
        source: &PolicyToolStateDatasetEntryV1<'_>,
        consume: impl FnOnce(&ToolStateFinalRoleGateV1<'_>) -> T,
    ) -> Result<T> {
        self.roles
            .evaluator
            .learning
            .try_with_writer(|writer| -> Result<T> {
                self.roles
                    .observer
                    .verify(writer, &self.observation, &self.observation_payload)?;
                self.roles
                    .evaluator
                    .verify(writer, &self.freeze, &self.freeze_payload)?;
                let now = self.roles.evaluator.current(writer)?;
                let verifier = writer.verifier();
                let observed = verifier.verify(
                    LearningEvidenceRoleV1::Observer,
                    &self.observation,
                    &self.observation_payload,
                    now,
                )?;
                let evaluated = verifier.verify(
                    LearningEvidenceRoleV1::Evaluator,
                    &self.freeze,
                    &self.freeze_payload,
                    now,
                )?;
                source.current_memory_unix_ms()?;
                let gate = ToolStateFinalRoleGateV1 {
                    observed,
                    evaluated,
                    source,
                };
                gate.recheck_observed_time(self.roles.evaluator.clock.now_unix_ms()?)?;
                // No Ledger/Artifact reentry or await inside this synchronous call.
                Ok(consume(&gate))
            })?
    }

    /// Synchronous use stays inside the caller's actual Memory/Artifact cut.
    /// Every callback result survives a failed trailing role/source check.
    pub(crate) fn with_current<T>(
        &self,
        source: &PolicyToolStateDatasetEntryV1<'_>,
        consume: impl FnOnce(&FrozenToolStateDatasetEntryV1<'_>) -> T,
    ) -> Result<FrozenToolStateDatasetOutcomeV1<T>> {
        let started = std::time::Instant::now();
        self.require_current(source)
            .map_err(|source| ToolStateFreezeAdmissionErrorV1 {
                elapsed_nanos: started.elapsed().as_nanos(),
                source,
            })?;
        let admission_elapsed_nanos = started.elapsed().as_nanos();
        let calls = std::cell::Cell::new(0_u64);
        let nanos = std::cell::Cell::new(0_u128);
        let current = || {
            let began = std::time::Instant::now();
            let result = self.require_current(source);
            calls.set(calls.get() + 1);
            nanos.set(nanos.get() + began.elapsed().as_nanos());
            result
        };
        let entry = FrozenToolStateDatasetEntryV1 {
            frozen: self,
            source,
            current: &current,
        };
        let consuming = std::time::Instant::now();
        let outcome = consume(&entry);
        let source_and_role_postcheck = entry.check_current();
        Ok(FrozenToolStateDatasetOutcomeV1 {
            outcome,
            source_and_role_postcheck,
            admission_elapsed_nanos,
            callback_elapsed_nanos: consuming.elapsed().as_nanos(),
            current_check_calls: calls.get(),
            current_check_elapsed_nanos: nanos.get(),
        })
    }
}
