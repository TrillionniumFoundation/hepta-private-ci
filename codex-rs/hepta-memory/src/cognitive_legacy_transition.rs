//! Explicit, Current-authenticated transition of the finite original ARM lineage.
//! Suspect sources and retained transition artifacts are never opened by SQLite.

use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_paths::HeptaAgentLayout;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::Sqlite;
use sqlx::Transaction;

use super::super::CognitiveCommitGate;
use super::super::CognitiveStore;
use super::super::CognitiveStoreOpenGuard;
use super::super::legacy_lineage;
use super::super::legacy_lineage::LegacyPrefix;
use super::super::protect_database_file;
use super::super::publish_active_database;
use super::super::recovered_database_filename;
use super::super::resolve_active_database_path;
#[cfg(not(windows))]
use super::super::sync_cognitive_directory;
use super::super::verify_store;
use super::CognitiveRecoveryAnchor;
use super::CognitiveRecoveryError;
use super::capture;
use super::capture_legacy;
use super::cleanup_candidate_sidecars;
use super::cleanup_recovery_candidate;
use super::reconcile_failed_recovery_candidate;
use super::recovery_error;
use crate::LocalLeaseState;
use crate::ObjectiveSenderCheckpoint;
use crate::ObjectiveSenderWriterFence;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityVerifier;
use crate::ProductionDurableWriter;
use crate::cognitive_checkpoint::CognitiveCheckpointTransport;
use crate::cognitive_checkpoint::ProtectedCognitiveCheckpoint;
use crate::cognitive_checkpoint_wire::CognitiveCheckpointReceipt;
use crate::cognitive_checkpoint_wire::CognitiveCheckpointWriterBinding;
use crate::cognitive_path::canonical_path_without_redirection;
use crate::local_lease_outbox::load_lease_chain;

impl CognitiveStore {
    /// Explicitly convert an independently authenticated original ARM Current,
    /// or resume its already authenticated completed Current after a crash.
    ///
    /// This is not an ordinary-open fallback. Only exact original ARM prefixes
    /// 18..=21, source16d prefixes 16..=20, and their approved append-only
    /// continuations are admitted.
    /// All source bytes come through retained descriptor-bound copies. Original
    /// migration records keep their versions, descriptions, checksums and data.
    ///
    /// The fixed peer and retained verifier must be the production identities
    /// already selected by the caller. No caller-supplied local lease digest is
    /// accepted: the original chain is checked inside the authenticated copy,
    /// the existing production writer performs any permitted lease transition,
    /// and the publication fence is derived from that exact resulting chain.
    ///
    /// A completed image is durably retained before publishing its Current.
    /// Recovery from an ACK/pointer interruption requires the independently
    /// authenticated new Current and its exact image; Dirty, Publishing,
    /// unknown lineages, missing images and mismatched cuts remain closed.
    /// The returned store is already bound to the returned original coordinator.
    pub async fn open_with_legacy_transition<T: CognitiveCheckpointTransport + 'static>(
        layout: &HeptaAgentLayout,
        authority: &ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        spawn_generation: u64,
        transport: Arc<T>,
        expected_current: CognitiveCheckpointReceipt,
        deadline: Duration,
    ) -> Result<(Self, Arc<ProtectedCognitiveCheckpoint<T>>), CognitiveRecoveryError> {
        let expected = expected_current.head.last_current.clone();
        if expected.profile != super::PROFILE
            || expected.owner_agent_id != *layout.agent_id()
            || expected_current.head.owner_agent_id != *layout.agent_id()
        {
            return Err(CognitiveRecoveryError::AccessDenied(
                "legacy transition Current has a foreign owner or profile".to_string(),
            ));
        }
        let prefix =
            LegacyPrefix::from_schema_digest(expected.schema_digest.as_str()).ok_or_else(|| {
                CognitiveRecoveryError::AccessDenied(
                    "Current does not identify an approved original legacy schema".to_string(),
                )
            })?;
        let binding = expected_current.head.writer_binding.clone();
        verify_authority(
            authority,
            verifier.as_ref(),
            layout.agent_id(),
            &binding,
            spawn_generation,
        )?;
        let gate = CognitiveCommitGate::default();
        let coordinator = Arc::new(
            ProtectedCognitiveCheckpoint::new(transport, expected_current, gate.clone(), deadline)
                .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?,
        );
        let attempt = gate.checkpoint_attempt();
        coordinator
            .observed_current_receipt()
            .await
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;

        let root = canonical_path_without_redirection(layout.cognitive_root())
            .map_err(indeterminate)?
            .ok_or_else(|| {
                CognitiveRecoveryError::Indeterminate(
                    "legacy transition root is redirected".to_string(),
                )
            })?;
        let exclusive =
            CognitiveStoreOpenGuard::acquire_exclusive(&root).map_err(storage_unavailable)?;
        let config = SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::try_from(root.clone()).map_err(storage_unavailable)?,
        );
        // A completed Current resumes only its content-addressed retained
        // image. Do not guess from an old active pointer or silently open it.
        let source = if prefix.is_complete() {
            artifact_path(&root, &expected)
        } else {
            resolve_active_database_path(&root).map_err(indeterminate)?
        };
        let source_guard = config
            .bind_existing_recovery_database(&source)
            .map_err(recovery_error)?;
        let grant_fence = authority
            .fencing_token_digest()
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
        let staging = root.join(recovered_database_filename(&expected, &grant_fence));
        config
            .materialize_identity_bound_recovery_copy(&source_guard, &staging)
            .map_err(recovery_error)?;
        let mut candidates = vec![staging.clone()];
        let mut opened_pools = Vec::new();
        let result = async {
            let connection_gate = gate.clone();
            let pool = config
                .open_durable_evidence_pool_guarded(&staging, move || {
                    connection_gate.commit_allowed()
                })
                .await
                .map_err(storage_unavailable)?;
            opened_pools.push(pool.clone());
            let mut store = CognitiveStore {
                pool,
                observation_pool: None,
                checkpoint_barrier: None,
                bound_publication: None,
                owner_agent_id: layout.agent_id().clone(),
                path: staging.clone(),
                commit_gate: gate.clone(),
                federation_peer_pools: std::sync::Arc::default(),
                _open_guard: Some(Arc::new(exclusive)),
                local_lease_clock: crate::cognitive_store::lease_clock::LocalLeaseClock::default(),
            };
            let mut transaction = store
                .pool
                .begin_with("BEGIN IMMEDIATE")
                .await
                .map_err(storage_unavailable)?;
            let found = legacy_lineage::recognize(&mut transaction)
                .await
                .map_err(indeterminate)?;
            // Resolve shared completed schema identities only from the exact
            // checked ledger inside this descriptor-bound copy. capture_legacy
            // below binds every ledger byte to the authenticated Current cut.
            let prefix = found
                .filter(|found| {
                    found.schema_digest() == expected.schema_digest.as_str()
                        && found.is_complete() == prefix.is_complete()
                })
                .ok_or_else(|| {
                    CognitiveRecoveryError::AccessDenied(
                        "source ledger is not the exact lineage identified by Current".to_string(),
                    )
                })?;
            let observed = capture_legacy(&mut transaction, layout.agent_id(), prefix)
                .await
                .map_err(indeterminate)?;
            if observed != expected {
                return Err(CognitiveRecoveryError::AccessDenied(
                    "legacy source differs from independently retained Current".to_string(),
                ));
            }
            // Read and validate the original chain before any private change.
            // Missing/released/expired heads supply no authority: the existing
            // live-verifier writer below alone decides whether a successor is legal.
            load_lease_chain(&mut transaction, &binding.lease_id, layout.agent_id())
                .await
                .map_err(indeterminate)?;
            if !prefix.is_current_schema() {
                legacy_lineage::migrator_for(prefix)
                    .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
                    .await
                    .map_err(indeterminate)?;
                transaction.commit().await.map_err(indeterminate)?;
            } else {
                transaction.rollback().await.map_err(indeterminate)?;
            }
            verify_store(&store.pool, layout.agent_id())
                .await
                .map_err(indeterminate)?;
            verify_authority(
                authority,
                verifier.as_ref(),
                layout.agent_id(),
                &binding,
                spawn_generation,
            )?;
            // This handle never escapes this private, inactive candidate.
            // Reuse the original checked acquisition/reopen/expired-takeover
            // rules, including the live verifier; do not invent a lease receipt.
            let writer = ProductionDurableWriter::open_with_live_verifier(
                store.clone(),
                authority.clone(),
                Arc::clone(&verifier),
                binding.lease_id.clone(),
                binding.generation,
            )
            .await
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
            writer
                .verify_current_authority()
                .await
                .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
            drop(writer);
            let mut transaction = store
                .pool
                .begin_with("BEGIN IMMEDIATE")
                .await
                .map_err(storage_unavailable)?;
            let completed = capture(&mut transaction, layout.agent_id())
                .await
                .map_err(indeterminate)?;
            let original_fence = checked_fence(&mut transaction, authority, &binding).await?;
            transaction.rollback().await.map_err(indeterminate)?;
            store.pool.close().await;
            config
                .checkpoint_private_recovery_database(&staging)
                .await
                .map_err(storage_unavailable)?;
            cleanup_candidate_sidecars(&staging)?;
            sync_private(&root, &staging)?;

            // Keep this image independent of every writable generation.
            // Its name uses the authenticated content cut, not a transient
            // process/grant, so a new authorized publisher can find it.
            let artifact = artifact_path(&root, &completed);
            match std::fs::symlink_metadata(&artifact) {
                Ok(_) => {}
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    let guard = config
                        .bind_existing_recovery_database(&staging)
                        .map_err(recovery_error)?;
                    config
                        .materialize_identity_bound_recovery_copy(&guard, &artifact)
                        .map_err(recovery_error)?;
                    sync_private(&root, &artifact)?;
                }
                Err(error) => return Err(storage_unavailable(error)),
            }
            let artifact_guard = config
                .bind_existing_recovery_database(&artifact)
                .map_err(recovery_error)?;
            let candidate = root.join(recovered_database_filename(&completed, &grant_fence));
            config
                .materialize_identity_bound_recovery_copy(&artifact_guard, &candidate)
                .map_err(recovery_error)?;
            candidates.push(candidate.clone());
            let connection_gate = gate.clone();
            store.pool = config
                .open_durable_evidence_pool_guarded(&candidate, move || {
                    connection_gate.commit_allowed()
                })
                .await
                .map_err(storage_unavailable)?;
            opened_pools.push(store.pool.clone());
            store.path = candidate.clone();
            verify_store(&store.pool, layout.agent_id())
                .await
                .map_err(indeterminate)?;
            let mut transaction = store
                .pool
                .begin_with("BEGIN IMMEDIATE")
                .await
                .map_err(storage_unavailable)?;
            if legacy_lineage::recognize(&mut transaction)
                .await
                .map_err(indeterminate)?
                != Some(prefix.completed_prefix())
                || capture(&mut transaction, layout.agent_id())
                    .await
                    .map_err(indeterminate)?
                    != completed
                || checked_fence(&mut transaction, authority, &binding).await? != original_fence
            {
                return Err(CognitiveRecoveryError::Indeterminate(
                    "retained transition image differs after descriptor-copy verification"
                        .to_string(),
                ));
            }
            transaction.rollback().await.map_err(indeterminate)?;
            // The final generation must itself be durable before its pointer
            // can become active, even when the retained image was pre-existing.
            store.pool.close().await;
            config
                .checkpoint_private_recovery_database(&candidate)
                .await
                .map_err(storage_unavailable)?;
            cleanup_candidate_sidecars(&candidate)?;
            sync_private(&root, &candidate)?;
            let connection_gate = gate.clone();
            store.pool = config
                .open_durable_evidence_pool_guarded(&candidate, move || {
                    connection_gate.commit_allowed()
                })
                .await
                .map_err(storage_unavailable)?;
            opened_pools.push(store.pool.clone());
            let mut transaction = store
                .pool
                .begin_with("BEGIN IMMEDIATE")
                .await
                .map_err(storage_unavailable)?;
            // Fence before the actual writer transaction can roll back on cancellation.
            let publication_attempt = gate.checkpoint_attempt();
            if capture(&mut transaction, layout.agent_id())
                .await
                .map_err(indeterminate)?
                != completed
                || checked_fence(&mut transaction, authority, &binding).await? != original_fence
            {
                return Err(CognitiveRecoveryError::Indeterminate(
                    "transition candidate changed during final checkpoint/reopen".to_string(),
                ));
            }
            gate.manage_commits();
            verify_authority(
                authority,
                verifier.as_ref(),
                layout.agent_id(),
                &binding,
                spawn_generation,
            )?;
            if completed != expected {
                // Hold the actual SQLite BEGIN IMMEDIATE lock throughout the
                // existing Dirty -> Publishing -> Current CAS protocol.
                coordinator.before_checkout().await;
                gate.require_open().map_err(indeterminate)?;
                coordinator
                    .acknowledge_current(&completed, &original_fence)
                    .await
                    .map_err(indeterminate)?;
            }
            let observed = coordinator
                .observed_current_receipt()
                .await
                .map_err(indeterminate)?;
            if observed.head.last_current != completed {
                return Err(CognitiveRecoveryError::Indeterminate(
                    "protected peer did not retain the exact completed Current".to_string(),
                ));
            }
            verify_authority(
                authority,
                verifier.as_ref(),
                layout.agent_id(),
                &binding,
                spawn_generation,
            )?;
            publish_active_database(&root, &candidate).map_err(indeterminate)?;
            let mut pending = Box::pin(transaction.rollback());
            let rollback_attempt = publication_attempt;
            pending.as_mut().await.map_err(indeterminate)?;
            rollback_attempt.acknowledge();
            cleanup_recovery_candidate(&staging);
            let bound = store
                .bind_retained_checkpoint(coordinator, completed)
                .await
                .map_err(indeterminate)?;
            attempt.acknowledge();
            Ok(bound)
        }
        .await;
        match result {
            Ok(bound) => Ok(bound),
            Err(mut error) => {
                for pool in opened_pools {
                    pool.close().await;
                }
                // A retained image is never deleted here. Unknown ACK or
                // pointer durability can require it on the next trusted admission.
                for candidate in candidates.iter().rev() {
                    error = reconcile_failed_recovery_candidate(&root, candidate, error);
                }
                Err(error)
            }
        }
    }
}

fn artifact_path(root: &Path, cut: &CognitiveRecoveryAnchor) -> PathBuf {
    root.join(format!(
        ".hepta-legacy-current-{}.sqlite3",
        cut.state_digest.as_str()
    ))
}

fn verify_authority(
    authority: &ProductionAuthorityLease,
    verifier: &dyn ProductionAuthorityVerifier,
    owner: &codex_hepta_contracts::AgentId,
    binding: &CognitiveCheckpointWriterBinding,
    spawn_generation: u64,
) -> Result<(), CognitiveRecoveryError> {
    authority
        .validate_for_agent(owner)
        .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
    let fence = authority
        .fencing_token_digest()
        .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
    if binding.lease_id.is_empty()
        || binding.lease_id.len() > 512
        || binding.generation == 0
        || spawn_generation == 0
        || binding.authority_epoch != authority.authority_epoch
        || binding.owner_epoch != authority.owner_epoch
        || binding.authority_grant_digest != authority.grant_digest
        || binding.fencing_token_digest != fence
        || binding.expires_at_unix_seconds != authority.lease_expires_at_unix_seconds
    {
        return Err(CognitiveRecoveryError::AccessDenied(
            "Current writer binding differs from the supplied live authority".to_string(),
        ));
    }
    verifier
        .verify_sender_process_binding(
            authority,
            owner,
            &binding.lease_id,
            binding.generation,
            spawn_generation,
        )
        .map_err(CognitiveRecoveryError::AccessDenied)
}

async fn checked_fence(
    transaction: &mut Transaction<'_, Sqlite>,
    authority: &ProductionAuthorityLease,
    binding: &CognitiveCheckpointWriterBinding,
) -> Result<ObjectiveSenderWriterFence, CognitiveRecoveryError> {
    let (head, _) = load_lease_chain(transaction, &binding.lease_id, &authority.agent_id)
        .await
        .map_err(indeterminate)?;
    let head = head.ok_or_else(|| {
        CognitiveRecoveryError::AccessDenied(
            "transition candidate has no checked original writer lease".to_string(),
        )
    })?;
    let fence = authority
        .fencing_token_digest()
        .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
    if head.state != LocalLeaseState::Active
        || head.generation != binding.generation
        || head.fencing_token != fence.as_str()
        || head.authority_epoch != Some(authority.authority_epoch)
        || head.owner_epoch != Some(authority.owner_epoch)
        || head.lease_expires_at_unix_seconds != Some(authority.lease_expires_at_unix_seconds)
    {
        return Err(CognitiveRecoveryError::AccessDenied(
            "checked local lease differs from the authenticated writer binding".to_string(),
        ));
    }
    Ok(ObjectiveSenderWriterFence {
        owner_agent_id: authority.agent_id.clone(),
        lease_id: head.lease_id,
        lease_sha256: head.lease_sha256,
        generation: head.generation,
        authority_epoch: authority.authority_epoch,
        owner_epoch: authority.owner_epoch,
        authority_grant_digest: authority.grant_digest.clone(),
        fencing_token_digest: fence,
        expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
    })
}

fn sync_private(root: &Path, path: &Path) -> Result<(), CognitiveRecoveryError> {
    protect_database_file(path).map_err(storage_unavailable)?;
    #[cfg(not(windows))]
    {
        std::fs::OpenOptions::new()
            .read(true)
            .open(path)
            .and_then(|file| file.sync_all())
            .map_err(storage_unavailable)?;
        sync_cognitive_directory(root).map_err(storage_unavailable)?;
    }
    #[cfg(windows)]
    super::super::windows::sync_recovery_candidate(root, path).map_err(storage_unavailable)?;
    Ok(())
}

fn storage_unavailable(error: impl std::fmt::Display) -> CognitiveRecoveryError {
    CognitiveRecoveryError::Unavailable(error.to_string())
}

fn indeterminate(error: impl std::fmt::Display) -> CognitiveRecoveryError {
    CognitiveRecoveryError::Indeterminate(error.to_string())
}
