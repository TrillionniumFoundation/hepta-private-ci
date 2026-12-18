//! Read-only admission before dispatch. No terminal operation is allocated and
//! no learning event is appended. The terminal path revalidates every owner.

use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;

use super::*;
use crate::NativeCapturePreflightReceiptV1;
use crate::NativeCapturePreflightV1;
use crate::native_capture_process_wire::Request;
use crate::native_capture_process_wire::request_digest;

/// Kept only by the process owner, never decoded from an IPC request.
pub(crate) struct NativeCaptureAdmissionV1 {
    owner: Arc<()>,
    source: SharedExperienceUseV1,
    pub(crate) run: crate::lane_b_runtime::RunSnapshotPinV1,
    pub(crate) request: NativeCapturePreflightV1,
    pub(crate) receipt: NativeCapturePreflightReceiptV1,
}

impl NativeTerminalCaptureOwnerV1 {
    pub(crate) async fn preflight(
        &self,
        request: NativeCapturePreflightV1,
        owner_binding: Digest32,
        observer: &TrustedLearningSignerV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<NativeCaptureAdmissionV1, Error> {
        Self::require_admission(state, cancellation)?;
        if request.spawn_generation == 0
            || request.handoff_revision == 0
            || request.model.is_empty()
            || request.model.len() > 256
            || request.model.as_bytes().contains(&0)
            || [
                owner_binding,
                request.context_digest,
                request.envelope_digest,
                request.native_payload_digest,
                request.observer_endpoint_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
            || request.observer_principal != observer.principal.principal_id
            || !observer.roles.contains(&LearningEvidenceRoleV1::Observer)
        {
            return Err(Error::Binding("capture preflight shape or Observer"));
        }
        let policy_id = Sha256Digest::parse(request.policy_id.clone())
            .map_err(|_| Error::Binding("capture policy"))?;
        let source = self.replay.read_source(&policy_id).await?;
        let (ledger_binding, event, trust, run) = self.learning.with_writer(|writer| {
            Self::require_admission(state, cancellation)?;
            let run = state.native_capture_preflight_run(&request)?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            require_source_time(&source, now)?;
            if request.deadline_ms <= now
                || request.deadline_ms.saturating_sub(now) > 180_000
                || observer.principal.validate(now).is_err()
                || observer.revoked_at.is_some_and(|at| now >= at)
            {
                return Err(Error::Binding(
                    "capture preflight deadline or Observer validity",
                ));
            }
            let original = &request.decision.original;
            // Preserve the complete canonical Generator claim; history proves
            // its actual prior admission without re-signing or renewing it.
            let payload = decision_signing_payload_v2(&original.decision)?;
            if original.evidence.role != LearningEvidenceRoleV1::Generator
                || original.evidence.payload_digest != Digest32::of_bytes(&payload)
            {
                return Err(Error::Binding("capture preflight original Generator"));
            }
            let (event, ledger) = require_original_decision(writer, &request.run_id, original)?;
            Ok((ledger, event, writer.verifier().trust_digest(), run))
        })??;
        let digest = request_digest(&Request::Preflight {
            request: Box::new(request.clone()),
        })
        .map_err(|_| Error::Binding("capture preflight encoding"))?;
        let source_pin = serde_json::to_vec(&(
            source.owner_id(),
            source.policy_id(),
            source.policy_revision(),
            source.source_support_digest(),
            source.consumer().agent_id(),
            source.consumer().workspace_sha256(),
            source.expires_at_unix_seconds(),
        ))
        .map_err(|_| Error::Binding("capture preflight source encoding"))?;
        let snapshot = &run.snapshot;
        let run_pin = serde_json::to_vec(&(
            &snapshot.run_id,
            &snapshot.request_digest,
            &snapshot.objective_digest,
            &snapshot.body_digest,
            &snapshot.artifact_set_digest,
            snapshot.authority_epoch,
            snapshot.generation,
            &snapshot.fence_digest,
            snapshot.deadline_ms,
        ))
        .map_err(|_| Error::Binding("capture preflight run encoding"))?;
        let receipt = NativeCapturePreflightReceiptV1 {
            owner_binding,
            request_digest: digest,
            admission_digest: Digest32::of_parts(&[
                b"hepta.native-capture.preflight.v1\0",
                owner_binding.as_array(),
                digest.as_array(),
                ledger_binding.as_array(),
                event.as_array(),
                trust.as_array(),
                &source_pin,
                &run_pin,
            ]),
            deadline_ms: request.deadline_ms,
        };
        Ok(NativeCaptureAdmissionV1 {
            owner: Arc::clone(&self.identity),
            source,
            run,
            request,
            receipt,
        })
    }

    pub(crate) async fn prepare_admitted(
        &self,
        admission: NativeCaptureAdmissionV1,
        observation: NativeTerminalObservationV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<PreparedNativeTerminalCaptureV1, Error> {
        let expected = &admission.request;
        if !Arc::ptr_eq(&admission.owner, &self.identity)
            || SharedTerminalClockV1::NativeMilliseconds.now()? >= admission.receipt.deadline_ms
            || observation.agent_id != expected.agent_id
            || observation.spawn_generation != expected.spawn_generation
            || observation.operation_id != expected.operation_id
            || observation.run_id != expected.run_id
            || observation.handoff_revision != expected.handoff_revision
            || observation.context_digest != expected.context_digest
            || observation.envelope_digest != expected.envelope_digest
            || observation.native_payload_digest != expected.native_payload_digest
            || observation.model != expected.model
        {
            return Err(Error::Binding(
                "terminal differs from original capture preflight",
            ));
        }
        observation.validate()?;
        let mut prepared = self
            .prepare_native_terminal_with_run(
                Sha256Digest::parse(expected.policy_id.clone())
                    .map_err(|_| Error::Binding("capture policy"))?,
                observation,
                expected.decision.original.clone(),
                Some(admission.run),
                state,
                cancellation,
            )
            .await?;
        // The fresh prepare above authenticates current permission. This equality
        // additionally rejects a different source revision since preflight.
        let frozen = bind_current_source(
            &admission.source,
            prepared.binding.observation.clone(),
            &prepared.decision,
            prepared.binding.decision_event_digest,
            prepared.binding.run.clone(),
        )?;
        if prepared.binding != frozen {
            return Err(Error::Binding("capture source changed since preflight"));
        }
        prepared.limit_admission_deadline_ms(admission.receipt.deadline_ms);
        Ok(prepared)
    }
}
