use std::path::PathBuf;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_infer_core::control_contracts::ControlTrustStore;
use codex_hepta_infer_core::control_contracts::OutputStorageMode;
use codex_hepta_infer_core::control_contracts::ReconciledTerminalStatus;
use codex_hepta_infer_core::control_contracts::SignedExecutionAuthorityBundle;
use codex_hepta_infer_core::control_contracts::TrustKey;
use codex_hepta_infer_core::control_contracts::TrustRole;
use codex_hepta_infer_core::control_contracts::verify_execution_plan;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use codex_hepta_infer_core::recovery_contracts::RecoveryIndeterminateRetirement;
use codex_hepta_infer_core::recovery_contracts::RecoveryReconciliationReceipt;
use codex_hepta_infer_core::recovery_contracts::SignedRecoveryIndeterminateRetirement;
use codex_hepta_infer_core::recovery_contracts::SignedRecoveryReconciliationReceipt;
use ed25519_dalek::SigningKey;

use crate::NativeJournalWriterActor;
use crate::NativeJournalWriterHandle;
use crate::NativeReconcilerActor;
use crate::control_actor_signed_fixture as signed;

pub(super) struct Fixture {
    pub(super) _root: tempfile::TempDir,
    pub(super) journal: PathBuf,
    pub(super) archive: PathBuf,
    pub(super) actor: NativeJournalWriterActor,
    pub(super) writer: NativeJournalWriterHandle,
    pub(super) reconciler: NativeReconcilerActor,
    pub(super) keys: Vec<TrustKey>,
    pub(super) bundle: SignedExecutionAuthorityBundle,
    pub(super) held: NativeRunRecord,
    pub(super) now: u64,
}

impl Fixture {
    pub(super) async fn new() -> Self {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().canonicalize().unwrap();
        let journal = path.join("control.journal");
        let archive = path.join("evidence");
        let now = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_millis(),
        )
        .unwrap();
        let (mut keys, bundle) =
            signed::authority_bundle("archive-run", now, OutputStorageMode::DigestOnly);
        keys.extend([
            signed::trust_key(
                "recovery-key",
                "reconciler",
                TrustRole::ReconciliationIssuer,
                &SigningKey::from_bytes(&[7; 32]),
            ),
            signed::trust_key(
                "operator-a",
                "operator-a",
                TrustRole::RetirementOperator,
                &SigningKey::from_bytes(&[8; 32]),
            ),
            signed::trust_key(
                "operator-b",
                "operator-b",
                TrustRole::RetirementOperator,
                &SigningKey::from_bytes(&[9; 32]),
            ),
        ]);
        let trust = ControlTrustStore::new(keys.clone()).unwrap();
        let plan = Arc::new(verify_execution_plan(now, &trust, &bundle).unwrap());
        let actor = NativeJournalWriterActor::spawn(journal.clone(), /* capacity */ 8).unwrap();
        let writer = actor.handle();
        writer
            .reserve(
                signed::request("archive-run"),
                /* maximum_in_flight */ 1,
            )
            .await
            .unwrap();
        writer
            .bind_execution("archive-run".to_string(), Arc::clone(&plan), now)
            .await
            .unwrap();
        let effect = writer
            .prepare_authorized_dispatch(
                "archive-run".to_string(),
                signed::dispatch("thread-1"),
                Arc::clone(&plan),
                now,
            )
            .await
            .unwrap()
            .cross_effect_boundary();
        effect.started("turn-1".to_string()).await.unwrap();
        let mut unknown = signed::terminal_output("thread-1", "turn-1", "");
        unknown.status = NativeRunStatus::Indeterminate;
        unknown.boundary_status = NativeBoundaryStatus::Indeterminate;
        unknown.observed_output_tokens = None;
        unknown.terminal_observed = false;
        unknown.owner_authority = NativeOwnerAuthority::Unverified;
        unknown.codex_terminal_correlation_digest = None;
        unknown.stop_reason = Some("provider terminal state unavailable".to_string());
        let held = effect
            .settle_authorized(plan, now, unknown, /* protected_output */ None)
            .await
            .unwrap();
        let reconciler = NativeReconcilerActor::new(writer.clone());
        Self {
            _root: root,
            journal,
            archive,
            actor,
            writer,
            reconciler,
            keys,
            bundle,
            held,
            now,
        }
    }

    pub(super) fn receipt(&self) -> SignedRecoveryReconciliationReceipt {
        sign_receipt(RecoveryReconciliationReceipt {
            schema_version: 1,
            issuer_id: "reconciler".to_string(),
            issuer_authority_epoch: 3,
            execution_authority_epoch: 3,
            request_id: "archive-run".to_string(),
            principal_id: "principal-1".to_string(),
            execution_binding_digest: self
                .held
                .execution_binding
                .as_ref()
                .unwrap()
                .execution_binding_digest
                .clone(),
            dispatch_digest: signed::digest(
                b"hepta.inference-control.native-dispatch.v1\0",
                &serde_json::to_vec(self.held.dispatch.as_ref().unwrap()).unwrap(),
            ),
            thread_id: "thread-1".to_string(),
            turn_id: "turn-1".to_string(),
            provider_id: "provider-1".to_string(),
            model_digest: "1".repeat(/* n */ 64),
            terminal_sequence: 1,
            terminal_status: ReconciledTerminalStatus::Completed,
            output_digest: Some("4".repeat(/* n */ 64)),
            encrypted_output_reference: None,
            observed_output_tokens: Some(20),
            usage_microunits: Some(30),
            issued_at_unix_ms: self.now - 1,
            expires_at_unix_ms: self.now + 60_000,
        })
    }

    pub(super) fn retirement(&self) -> SignedRecoveryIndeterminateRetirement {
        sign_retirement(RecoveryIndeterminateRetirement {
            schema_version: 1,
            operator_authority_epoch: 3,
            execution_authority_epoch: 3,
            request_id: "archive-run".to_string(),
            principal_id: "principal-1".to_string(),
            execution_binding_digest: self
                .held
                .execution_binding
                .as_ref()
                .unwrap()
                .execution_binding_digest
                .clone(),
            dispatch_digest: signed::digest(
                b"hepta.inference-control.native-dispatch.v1\0",
                &serde_json::to_vec(self.held.dispatch.as_ref().unwrap()).unwrap(),
            ),
            record_revision: self.held.revision,
            reason_code: "provider_unrecoverable".to_string(),
            reason: "provider has no independently recoverable terminal record".to_string(),
            issued_at_unix_ms: self.now - 1,
            expires_at_unix_ms: self.now + 60_000,
        })
    }
}

pub(super) fn sign_receipt(
    receipt: RecoveryReconciliationReceipt,
) -> SignedRecoveryReconciliationReceipt {
    SignedRecoveryReconciliationReceipt {
        signature: signed::signature(
            "recovery-key",
            "reconciler",
            &SigningKey::from_bytes(&[7; 32]),
            &receipt.signing_bytes().unwrap(),
        ),
        receipt,
    }
}

pub(super) fn sign_retirement(
    retirement: RecoveryIndeterminateRetirement,
) -> SignedRecoveryIndeterminateRetirement {
    let message = retirement.signing_bytes().unwrap();
    SignedRecoveryIndeterminateRetirement {
        retirement,
        approvals: vec![
            signed::signature(
                "operator-a",
                "operator-a",
                &SigningKey::from_bytes(&[8; 32]),
                &message,
            ),
            signed::signature(
                "operator-b",
                "operator-b",
                &SigningKey::from_bytes(&[9; 32]),
                &message,
            ),
        ],
    }
}
