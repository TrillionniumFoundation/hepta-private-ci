use std::fs::File;
#[cfg(unix)]
use std::fs::OpenOptions;
use std::future::Future;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::pin::Pin;
use std::sync::Arc;
#[cfg(unix)]
use std::sync::atomic::AtomicBool;
#[cfg(unix)]
use std::sync::atomic::Ordering;

#[cfg(unix)]
use std::os::unix::fs::FileExt;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Serialize;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use crate::AuthBusAlgorithm;
use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityHost;
use crate::AuthBusAuthorityStore;
use crate::AuthPolicy;
use crate::AuthorityOperationalSnapshot;
use crate::IssuerPurpose;
use crate::IssuerRecord;
use crate::IssuerRegistration;
use crate::IssuerRetirement;
use crate::IssuerSpec;
use crate::PolicyDecision;
use crate::PolicySpec;
use crate::QuotaReservation;
use crate::QuotaSnapshot;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::Settlement;
use crate::SignedSettlementEvidence;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeSample;

#[cfg(unix)]
const CHECKPOINT_SCHEMA_VERSION: u32 = 1;
const WRITER_LEASE_SCHEMA_VERSION: u32 = 1;
const MAX_CONTROL_FILE_BYTES: u64 = 4096;

const MAX_QUEUED_MUTATIONS: usize = 64;

#[path = "owner_maintenance.rs"]
mod maintenance;

#[path = "owner_health.rs"]
mod health;

type AuthorityCommand = Box<dyn FnOnce() -> Pin<Box<dyn Future<Output = ()> + Send>> + Send>;

struct AuthorityState {
    host: Arc<AuthBusAuthorityHost>,
    lease: Arc<AuthorityWriterLease>,
}

/// The only public constructor for the durable AuthBus authority owner.
///
/// The lower-level SQLite store and checkpoint host stay crate-private. Every
/// mutation is serialized through this owner, holds a process-external writer
/// lease, and completes checkpoint publication before returning. Once accepted
/// into the bounded writer queue, a mutation continues even if its caller stops
/// waiting for the result. Dropping a caller does not roll back accepted work.
/// If the writer task fails or its runtime shuts down, an accepted request can
/// have an unknown outcome. A lost acknowledgement is not proof of rollback;
/// reopening still requires the durable checkpoint recovery checks.
pub struct AuthBusAuthorityOwner {
    state: Arc<AuthorityState>,
    writer: mpsc::Sender<AuthorityCommand>,
    #[cfg(test)]
    pub(crate) host: Arc<AuthBusAuthorityHost>,
}

impl AuthBusAuthorityOwner {
    /// Open an already-bootstrapped authority owner.
    pub async fn open(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        let lease = AuthorityWriterLease::acquire(&checkpoint_path, database_path, owner_id)?;
        Self::open_with_lease(
            database_path,
            checkpoint_path,
            owner_id,
            lease,
            AuthBusAlgorithm::Ed25519V1,
        )
        .await
    }

    /// Open an already-bootstrapped ML-DSA-65 authority owner.
    /// Classical owners remain bound to their original profile and cannot upgrade here.
    pub async fn open_pq(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        let lease = AuthorityWriterLease::acquire(&checkpoint_path, database_path, owner_id)?;
        Self::open_with_lease(
            database_path,
            checkpoint_path,
            owner_id,
            lease,
            AuthBusAlgorithm::MlDsa65V2,
        )
        .await
    }

    async fn open_with_lease(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
        lease: AuthorityWriterLease,
        algorithm: AuthBusAlgorithm,
    ) -> Result<Self, AuthBusAuthorityError> {
        let lease = Arc::new(lease);
        lease.assert_current()?;
        validate_database_files(database_path)?;
        let host = match algorithm {
            AuthBusAlgorithm::Ed25519V1 => {
                AuthBusAuthorityHost::open(
                    database_path,
                    checkpoint_path,
                    owner_id,
                    Arc::clone(&lease),
                )
                .await?
            }
            AuthBusAlgorithm::MlDsa65V2 => {
                AuthBusAuthorityHost::open_pq(
                    database_path,
                    checkpoint_path,
                    owner_id,
                    Arc::clone(&lease),
                )
                .await?
            }
        };
        if let Err(error) =
            validate_database_files(database_path).and_then(|()| lease.assert_current())
        {
            host.close().await;
            return Err(error);
        }
        let host = Arc::new(host);
        let state = Arc::new(AuthorityState {
            host: Arc::clone(&host),
            lease,
        });
        let (writer, mut commands) = mpsc::channel::<AuthorityCommand>(MAX_QUEUED_MUTATIONS);
        // The idle worker owns no authority state. Accepted commands retain the
        // host and both leases until their mutation and checkpoint finish.
        let writer_task = tokio::spawn(async move {
            while let Some(command) = commands.recv().await {
                command().await;
            }
        });
        // Closing every sender drains accepted commands before the worker exits.
        drop(writer_task);
        Ok(Self {
            state,
            writer,
            #[cfg(test)]
            host,
        })
    }

    async fn mutate<T, Factory, Operation, OperationFuture>(
        &self,
        make_operation: Factory,
    ) -> Result<T, AuthBusAuthorityError>
    where
        T: Send + 'static,
        Factory: FnOnce() -> Operation,
        Operation: FnOnce(Arc<AuthBusAuthorityHost>) -> OperationFuture + Send + 'static,
        OperationFuture: Future<Output = Result<T, AuthBusAuthorityError>> + Send + 'static,
    {
        // Reserve capacity before copying borrowed input into an owned request.
        // Cancellation while waiting for capacity has not accepted any work.
        let permit = self.writer.reserve().await.map_err(|_| {
            AuthBusAuthorityError::Storage("authority writer is unavailable".to_owned())
        })?;
        let operation = make_operation();
        let state = Arc::clone(&self.state);
        let (reply, response) = oneshot::channel();
        let command: AuthorityCommand = Box::new(move || {
            Box::pin(async move {
                let result = async {
                    state.lease.assert_current()?;
                    // A previous command can publish the external successor
                    // before its local checkpoint acknowledgement fails. Keep
                    // that frontier recognizable before another SQLite write.
                    state.host.sync_checkpoint().await?;
                    state.lease.assert_current()?;
                    let result = operation(Arc::clone(&state.host)).await;
                    state.lease.assert_current()?;
                    result
                }
                .await;
                // Release this request's lease references before waking its
                // caller. The response itself never owns authority state.
                drop(state);
                let _ = reply.send(result);
            })
        });
        // This synchronous insertion is the acceptance point. The worker never
        // cancels an accepted command when its response receiver is dropped.
        permit.send(command);
        response.await.map_err(|_| {
            AuthBusAuthorityError::Storage(
                "authority writer stopped before acknowledging accepted work".to_owned(),
            )
        })?
    }

    /// Bootstrap a brand-new database and its independently retained checkpoint.
    ///
    /// This intentionally refuses to adopt an existing database. Restore and
    /// migration workflows must verify an existing witness rather than minting a
    /// new generation for unknown state.
    pub async fn bootstrap_new(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        Self::bootstrap_with_algorithm(
            database_path,
            checkpoint_path,
            owner_id,
            AuthBusAlgorithm::Ed25519V1,
        )
        .await
    }

    /// Bootstrap a new ML-DSA-65 owner with the same private-file and witness rules.
    /// Existing databases and checkpoints are refused exactly as in the classical constructor.
    pub async fn bootstrap_new_pq(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        Self::bootstrap_with_algorithm(
            database_path,
            checkpoint_path,
            owner_id,
            AuthBusAlgorithm::MlDsa65V2,
        )
        .await
    }

    async fn bootstrap_with_algorithm(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
        algorithm: AuthBusAlgorithm,
    ) -> Result<Self, AuthBusAuthorityError> {
        let lease = AuthorityWriterLease::acquire(&checkpoint_path, database_path, owner_id)?;
        for path in [
            database_path.to_path_buf(),
            database_companion_path(database_path, "-wal"),
            database_companion_path(database_path, "-shm"),
            checkpoint_path.clone(),
        ] {
            if control_entry_exists(&path)? {
                return Err(AuthBusAuthorityError::AlreadyExists);
            }
        }

        prepare_new_database_file(database_path)?;
        validate_database_files(database_path)?;
        lease.assert_current()?;
        let store = AuthBusAuthorityStore::open_with_algorithm(database_path, algorithm).await?;
        let frontier = store.authority_frontier_digest().await;
        store.pool.close().await;
        let frontier = frontier?;
        lease.assert_current()?;
        write_initial_checkpoint(
            &checkpoint_path,
            owner_id,
            crate::AuthorityCheckpoint {
                generation: 1,
                digest: frontier,
            },
        )?;
        Self::open_with_lease(database_path, checkpoint_path, owner_id, lease, algorithm).await
    }

    #[must_use]
    pub fn admin(&self) -> AuthBusAdminPort<'_> {
        AuthBusAdminPort { owner: self }
    }

    #[must_use]
    pub fn effects(&self) -> AuthBusEffectPort<'_> {
        AuthBusEffectPort { owner: self }
    }

    #[must_use]
    pub fn read(&self) -> AuthBusReadPort<'_> {
        AuthBusReadPort { owner: self }
    }
}

#[derive(Clone, Copy)]
pub struct AuthBusAdminPort<'a> {
    owner: &'a AuthBusAuthorityOwner,
}

impl AuthBusAdminPort<'_> {
    pub async fn enroll_issuer(
        &self,
        purpose: IssuerPurpose,
        spec: IssuerSpec,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.enroll_issuer(purpose, spec).await })
            .await
    }

    pub async fn rotate_issuer(
        &self,
        purpose: IssuerPurpose,
        spec: IssuerSpec,
        expected_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                move |host| async move {
                    host.rotate_issuer(purpose, spec, expected_epoch, expected_revision)
                        .await
                }
            })
            .await
    }

    pub async fn revoke_issuer(
        &self,
        purpose: IssuerPurpose,
        issuer_id: &StableId,
        key_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let issuer_id = issuer_id.clone();
                move |host| async move {
                    host.revoke_issuer(purpose, &issuer_id, key_epoch, expected_revision)
                        .await
                }
            })
            .await
    }

    pub async fn retire_issuer_epoch(
        &self,
        purpose: IssuerPurpose,
        issuer_id: &StableId,
        key_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRetirement, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let issuer_id = issuer_id.clone();
                move |host| async move {
                    host.retire_issuer_epoch(purpose, &issuer_id, key_epoch, expected_revision)
                        .await
                }
            })
            .await
    }

    pub async fn create_policy(
        &self,
        spec: PolicySpec,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.create_policy(spec, time).await })
            .await
    }

    pub async fn replace_policy(
        &self,
        spec: PolicySpec,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                move |host| async move { host.replace_policy(spec, expected_revision, time).await }
            })
            .await
    }

    pub async fn revoke_policy(
        &self,
        policy_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let policy_id = policy_id.clone();
                move |host| async move {
                    host.revoke_policy(&policy_id, expected_revision, time)
                        .await
                }
            })
            .await
    }

    pub async fn retire_policy(
        &self,
        policy_id: &StableId,
        expected_revision: u64,
        retired_at_ms: u64,
    ) -> Result<(), AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let policy_id = policy_id.clone();
                move |host| async move {
                    host.retire_policy(&policy_id, expected_revision, retired_at_ms)
                        .await
                }
            })
            .await
    }

    pub async fn create_quota(
        &self,
        spec: QuotaSpec,
        time: TrustedTimeSample,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.create_quota(spec, time).await })
            .await
    }

    pub async fn replace_quota(
        &self,
        spec: QuotaSpec,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                move |host| async move { host.replace_quota(spec, expected_revision, time).await }
            })
            .await
    }

    pub async fn compact_terminal_reservations(
        &self,
        older_than_ms: u64,
        limit: u32,
    ) -> Result<u32, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                move |host| async move {
                    host.compact_terminal_reservations(older_than_ms, limit)
                        .await
                }
            })
            .await
    }

    pub async fn sync_checkpoint(&self) -> Result<(), AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.sync_checkpoint().await })
            .await
    }
}

#[derive(Clone, Copy)]
pub struct AuthBusEffectPort<'a> {
    owner: &'a AuthBusAuthorityOwner,
}

impl AuthBusEffectPort<'_> {
    pub async fn trusted_time_challenge(
        &self,
    ) -> Result<Option<crate::TrustedTimeChallenge>, AuthBusAuthorityError> {
        self.owner
            .mutate(|| move |host| async move { host.trusted_time_challenge().await })
            .await
    }

    pub async fn observe_trusted_time_attestation(
        &self,
        attestation: &SignedTrustedTimeAttestation,
    ) -> Result<TrustedTimeSample, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let attestation = SignedTrustedTimeAttestation {
                    claims: attestation.claims.clone(),
                    signature: attestation.signature.clone(),
                };
                move |host| async move { host.observe_trusted_time_attestation(&attestation).await }
            })
            .await
    }

    pub async fn authorize(
        &self,
        principal: &StableId,
        action: &StableId,
        scope_digest: Digest32,
        policy_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<PolicyDecision, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let principal = principal.clone();
                let action = action.clone();
                move |host| async move {
                    host.authorize(&principal, &action, scope_digest, policy_revision, time)
                        .await
                }
            })
            .await
    }

    pub async fn reserve(
        &self,
        decision: &PolicyDecision,
        request: ReservationRequest,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let decision = decision.clone();
                move |host| async move { host.reserve(&decision, request, time).await }
            })
            .await
    }

    pub async fn mark_dispatch_attempted(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        dispatch_digest: Digest32,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let reservation_id = reservation_id.clone();
                move |host| async move {
                    host.mark_dispatch_attempted(
                        &reservation_id,
                        expected_revision,
                        dispatch_digest,
                        time,
                    )
                    .await
                }
            })
            .await
    }

    /// Adopt an existing reservation or durably close an absent operation.
    /// The caller must control this operation. A successful None response is
    /// published in the owner checkpoint and forbids later reservation.
    /// Read-only absence does not provide this guarantee.
    pub async fn seal_unreserved_operation(
        &self,
        operation_id: &StableId,
        effect_digest: Digest32,
        time: TrustedTimeSample,
    ) -> Result<Option<QuotaReservation>, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let operation_id = operation_id.clone();
                move |host| async move {
                    host.seal_unreserved_operation(&operation_id, effect_digest, time)
                        .await
                }
            })
            .await
    }

    /// Claim one reservation transition through the serialized owner.
    /// The receipt records the claim and does not grant final-use authority.
    pub async fn claim_dispatch_attempt(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        dispatch_digest: Digest32,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let reservation_id = reservation_id.clone();
                move |host| async move {
                    host.claim_dispatch_attempt(
                        &reservation_id,
                        expected_revision,
                        dispatch_digest,
                        time,
                    )
                    .await
                }
            })
            .await
    }

    pub async fn mark_indeterminate(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let reservation_id = reservation_id.clone();
                move |host| async move {
                    host.mark_indeterminate(&reservation_id, expected_revision, time)
                        .await
                }
            })
            .await
    }

    pub async fn cancel_reservation(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let reservation_id = reservation_id.clone();
                move |host| async move {
                    host.cancel_reservation(&reservation_id, expected_revision, time)
                        .await
                }
            })
            .await
    }

    pub async fn reconcile_expired_reservation(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let reservation_id = reservation_id.clone();
                move |host| async move {
                    host.reconcile_expired_reservation(&reservation_id, expected_revision, time)
                        .await
                }
            })
            .await
    }

    pub async fn settle(
        &self,
        evidence: &SignedSettlementEvidence,
        time: TrustedTimeSample,
    ) -> Result<Settlement, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let evidence = SignedSettlementEvidence {
                    claims: evidence.claims.clone(),
                    signature: evidence.signature.clone(),
                };
                move |host| async move { host.settle(&evidence, time).await }
            })
            .await
    }
    /// Settle against the caller's expected issuer identity and epoch.
    ///
    /// The supplied identity is a selector. The same serialized owner reads
    /// the current durable key and revocation state inside its transaction;
    /// caller-owned registration snapshots cannot grant settlement authority.
    pub async fn settle_for_issuer(
        &self,
        issuer_id: &StableId,
        key_epoch: Generation,
        evidence: &SignedSettlementEvidence,
        time: TrustedTimeSample,
    ) -> Result<Settlement, AuthBusAuthorityError> {
        self.owner
            .mutate(|| {
                let issuer_id = issuer_id.clone();
                let evidence = SignedSettlementEvidence {
                    claims: evidence.claims.clone(),
                    signature: evidence.signature.clone(),
                };
                move |host| async move {
                    host.settle_for_issuer(&issuer_id, key_epoch, &evidence, time)
                        .await
                }
            })
            .await
    }
}

#[derive(Clone, Copy)]
pub struct AuthBusReadPort<'a> {
    owner: &'a AuthBusAuthorityOwner,
}

impl AuthBusReadPort<'_> {
    pub async fn issuer_record(
        &self,
        purpose: IssuerPurpose,
        issuer_id: &StableId,
        key_epoch: Generation,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner
            .state
            .host
            .issuer_record(purpose, issuer_id, key_epoch)
            .await
    }

    /// Inspect the checkpoint and backlog without reconciling storage.
    /// This cutoff is diagnostic and does not establish trusted time.
    pub async fn operational_snapshot(
        &self,
        expiry_cutoff_ms: u64,
    ) -> Result<AuthorityOperationalSnapshot, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner
            .state
            .host
            .operational_snapshot(expiry_cutoff_ms)
            .await
    }

    pub async fn message_issuer(
        &self,
        issuer_id: &StableId,
        key_epoch: Generation,
    ) -> Result<IssuerRegistration, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner
            .state
            .host
            .message_issuer(issuer_id, key_epoch)
            .await
    }

    pub async fn quota_snapshot(
        &self,
        quota_key: &StableId,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner.state.host.quota_snapshot(quota_key).await
    }

    /// Read the operation's live or archived reservation without renewing it.
    pub async fn reservation_by_operation(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<QuotaReservation>, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner
            .state
            .host
            .reservation_by_operation(operation_id)
            .await
    }

    pub async fn reservation(
        &self,
        reservation_id: &StableId,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.owner.state.lease.assert_current()?;
        self.owner.state.host.reservation(reservation_id).await
    }
}

#[cfg(unix)]
#[derive(Serialize)]
struct CheckpointDocument<'a> {
    schema_version: u32,
    owner_id: &'a str,
    generation: u64,
    digest: String,
}

#[derive(Serialize)]
struct WriterLeaseDocument<'a> {
    schema_version: u32,
    owner_id: &'a str,
    process_id: u32,
    database_path_digest: String,
    checkpoint_path_digest: String,
}

pub(crate) struct AuthorityWriterLease {
    database: WriterLeaseFile,
    checkpoint: WriterLeaseFile,
}

impl AuthorityWriterLease {
    fn acquire(
        checkpoint_path: &Path,
        database_path: &Path,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        validate_owner_id(owner_id)?;
        validate_separate_private_parents(database_path, checkpoint_path)?;
        let document = WriterLeaseDocument {
            schema_version: WRITER_LEASE_SCHEMA_VERSION,
            owner_id,
            process_id: std::process::id(),
            database_path_digest: Digest32::of_bytes(database_path.as_os_str().as_encoded_bytes())
                .to_string(),
            checkpoint_path_digest: Digest32::of_bytes(
                checkpoint_path.as_os_str().as_encoded_bytes(),
            )
            .to_string(),
        };
        let payload =
            serde_json::to_vec(&document).map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
        if payload.len() as u64 > MAX_CONTROL_FILE_BYTES {
            return Err(AuthBusAuthorityError::UnsafeCheckpoint);
        }

        // Every constructor takes the database lease first. A second checkpoint
        // name cannot create a second publisher for the same database.
        let database = WriterLeaseFile::acquire(writer_lock_path(database_path)?, payload.clone())?;
        let checkpoint = WriterLeaseFile::acquire(writer_lock_path(checkpoint_path)?, payload)?;
        let lease = Self {
            database,
            checkpoint,
        };
        lease.assert_current()?;
        Ok(lease)
    }

    pub(crate) fn assert_current(&self) -> Result<(), AuthBusAuthorityError> {
        self.database.assert_current()?;
        self.checkpoint.assert_current()
    }
}

#[cfg(unix)]
#[derive(Clone, Copy, PartialEq, Eq)]
struct LeaseFileIdentity {
    device: u64,
    inode: u64,
    uid: u32,
    links: u64,
    mode: u32,
    length: u64,
    modified_seconds: i64,
    modified_nanoseconds: i64,
    changed_seconds: i64,
    changed_nanoseconds: i64,
}

#[cfg(unix)]
impl From<&std::fs::Metadata> for LeaseFileIdentity {
    fn from(metadata: &std::fs::Metadata) -> Self {
        Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            uid: metadata.uid(),
            links: metadata.nlink(),
            mode: metadata.mode(),
            length: metadata.len(),
            modified_seconds: metadata.mtime(),
            modified_nanoseconds: metadata.mtime_nsec(),
            changed_seconds: metadata.ctime(),
            changed_nanoseconds: metadata.ctime_nsec(),
        }
    }
}

struct WriterLeaseFile {
    #[cfg(unix)]
    file: File,
    path: PathBuf,
    #[cfg(unix)]
    payload: Vec<u8>,
    #[cfg(unix)]
    identity: LeaseFileIdentity,
    #[cfg(unix)]
    fenced: AtomicBool,
}

impl WriterLeaseFile {
    fn acquire(path: PathBuf, payload: Vec<u8>) -> Result<Self, AuthBusAuthorityError> {
        let mut file = create_writer_lock(&path)?;
        file.write_all(&payload)
            .and_then(|()| file.sync_all())
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        sync_parent(&path)?;
        #[cfg(unix)]
        let identity = LeaseFileIdentity::from(
            &file
                .metadata()
                .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?,
        );
        let lease = Self {
            #[cfg(unix)]
            file,
            path,
            #[cfg(unix)]
            payload,
            #[cfg(unix)]
            identity,
            #[cfg(unix)]
            fenced: AtomicBool::new(/*v*/ false),
        };
        // A failed identity check retains the witness for explicit recovery.
        // Never unlink a pathname after observing lost ownership.
        lease.assert_current()?;
        Ok(lease)
    }

    #[cfg(unix)]
    fn assert_current(&self) -> Result<(), AuthBusAuthorityError> {
        if self.fenced.load(Ordering::Acquire) {
            return Err(AuthBusAuthorityError::WriterLeaseLost);
        }
        self.validate_identity().inspect_err(|_| {
            // Restoring a pathname or directory mode cannot revive a handle
            // that has already observed lost authority.
            self.fenced.store(/*val*/ true, Ordering::Release);
        })
    }

    #[cfg(unix)]
    fn validate_identity(&self) -> Result<(), AuthBusAuthorityError> {
        let metadata_matches = || -> Result<(), AuthBusAuthorityError> {
            validate_private_regular_file(&self.path)
                .map_err(|_| AuthBusAuthorityError::WriterLeaseLost)?;
            let path_metadata = std::fs::symlink_metadata(&self.path)
                .map_err(|_| AuthBusAuthorityError::WriterLeaseLost)?;
            let file_metadata = self
                .file
                .metadata()
                .map_err(|_| AuthBusAuthorityError::WriterLeaseLost)?;
            if LeaseFileIdentity::from(&path_metadata) != self.identity
                || LeaseFileIdentity::from(&file_metadata) != self.identity
                || path_metadata.len() != self.payload.len() as u64
                || path_metadata.len() > MAX_CONTROL_FILE_BYTES
            {
                return Err(AuthBusAuthorityError::WriterLeaseLost);
            }
            Ok(())
        };
        metadata_matches()?;
        let mut bytes = vec![0; self.payload.len()];
        self.file
            .read_exact_at(&mut bytes, 0)
            .map_err(|_| AuthBusAuthorityError::WriterLeaseLost)?;
        metadata_matches()?;
        if bytes != self.payload {
            return Err(AuthBusAuthorityError::WriterLeaseLost);
        }
        Ok(())
    }

    #[cfg(not(unix))]
    fn assert_current(&self) -> Result<(), AuthBusAuthorityError> {
        Err(AuthBusAuthorityError::WriterLeaseLost)
    }
}

impl Drop for WriterLeaseFile {
    fn drop(&mut self) {
        if self.assert_current().is_ok() {
            let _ = std::fs::remove_file(&self.path);
            let _ = sync_parent(&self.path);
        }
    }
}

#[cfg(unix)]
fn create_writer_lock(path: &Path) -> Result<File, AuthBusAuthorityError> {
    match OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .mode(0o600)
        .open(path)
    {
        Ok(file) => Ok(file),
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            Err(AuthBusAuthorityError::WriterLeaseHeld)
        }
        Err(error) => Err(AuthBusAuthorityError::Storage(error.to_string())),
    }
}

#[cfg(not(unix))]
fn create_writer_lock(_path: &Path) -> Result<File, AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

fn validate_owner_id(owner_id: &str) -> Result<(), AuthBusAuthorityError> {
    if owner_id.is_empty() || owner_id.len() > 256 {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(())
}

#[cfg(unix)]
fn validate_separate_private_parents(
    database_path: &Path,
    checkpoint_path: &Path,
) -> Result<(), AuthBusAuthorityError> {
    if !database_path.is_absolute() || !checkpoint_path.is_absolute() {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let database_parent = private_parent(database_path)?;
    let checkpoint_parent = private_parent(checkpoint_path)?;
    if database_parent == checkpoint_parent {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(())
}

#[cfg(not(unix))]
fn validate_separate_private_parents(
    _database_path: &Path,
    _checkpoint_path: &Path,
) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(unix)]
fn private_parent(path: &Path) -> Result<PathBuf, AuthBusAuthorityError> {
    let raw_parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let parent = raw_parent
        .canonicalize()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if parent != raw_parent {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let metadata = std::fs::metadata(&parent)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if !metadata.is_dir() || metadata.mode() & 0o077 != 0 {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(parent)
}

#[cfg(unix)]
fn prepare_new_database_file(path: &Path) -> Result<(), AuthBusAuthorityError> {
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    file.sync_all()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    sync_parent(path)
}

#[cfg(not(unix))]
fn prepare_new_database_file(_path: &Path) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(unix)]
fn validate_database_files(database_path: &Path) -> Result<(), AuthBusAuthorityError> {
    validate_private_regular_file(database_path)?;
    for suffix in ["-wal", "-shm"] {
        let path = database_companion_path(database_path, suffix);
        if control_entry_exists(&path)? {
            validate_private_regular_file(&path)?;
        }
    }
    Ok(())
}

#[cfg(not(unix))]
fn validate_database_files(_database_path: &Path) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(unix)]
fn validate_private_regular_file(path: &Path) -> Result<(), AuthBusAuthorityError> {
    let parent = private_parent(path)?;
    let metadata = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let parent_metadata = std::fs::metadata(parent)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || metadata.uid() != parent_metadata.uid()
        || metadata.mode() & 0o077 != 0
        || path
            .canonicalize()
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?
            != path
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(())
}

fn database_companion_path(database_path: &Path, suffix: &str) -> PathBuf {
    let mut path = database_path.as_os_str().to_os_string();
    path.push(suffix);
    PathBuf::from(path)
}

fn control_entry_exists(path: &Path) -> Result<bool, AuthBusAuthorityError> {
    match std::fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(AuthBusAuthorityError::Storage(error.to_string())),
    }
}

fn writer_lock_path(checkpoint_path: &Path) -> Result<PathBuf, AuthBusAuthorityError> {
    let parent = checkpoint_path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let name = checkpoint_path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    Ok(parent.join(format!(".{name}.writer.lock")))
}

#[cfg(unix)]
fn write_initial_checkpoint(
    path: &Path,
    owner_id: &str,
    checkpoint: crate::AuthorityCheckpoint,
) -> Result<(), AuthBusAuthorityError> {
    use std::os::unix::fs::OpenOptionsExt;

    if checkpoint.generation == 0 || checkpoint.digest.is_zero() {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let payload = serde_json::to_vec(&CheckpointDocument {
        schema_version: CHECKPOINT_SCHEMA_VERSION,
        owner_id,
        generation: checkpoint.generation,
        digest: checkpoint.digest.to_string(),
    })
    .map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
    if payload.len() as u64 > MAX_CONTROL_FILE_BYTES {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)
        .map_err(|error| {
            if error.kind() == std::io::ErrorKind::AlreadyExists {
                AuthBusAuthorityError::AlreadyExists
            } else {
                AuthBusAuthorityError::Storage(error.to_string())
            }
        })?;
    // Keep an incomplete witness on I/O failure; bootstrap must not adopt it.
    file.write_all(&payload)
        .and_then(|()| file.sync_all())
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    sync_parent(path)
}

#[cfg(not(unix))]
fn write_initial_checkpoint(
    _path: &Path,
    _owner_id: &str,
    _checkpoint: crate::AuthorityCheckpoint,
) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

fn sync_parent(path: &Path) -> Result<(), AuthBusAuthorityError> {
    let parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    File::open(parent)
        .and_then(|directory| directory.sync_all())
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))
}

#[cfg(all(test, unix))]
#[path = "owner_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "owner_pq_tests.rs"]
mod pq_tests;

#[cfg(all(test, unix))]
#[path = "owner_pq_custody_tests.rs"]
mod pq_custody_tests;

#[cfg(all(test, windows))]
#[path = "owner_windows_tests.rs"]
mod windows_tests;

#[cfg(all(test, unix))]
#[path = "owner_bootstrap_tests.rs"]
mod bootstrap_tests;

#[cfg(all(test, unix))]
#[path = "owner_storage_tests.rs"]
mod storage_tests;

#[cfg(all(test, unix))]
#[path = "owner_lease_identity_tests.rs"]
mod lease_identity_tests;

#[cfg(all(test, unix))]
#[path = "owner_serialization_tests.rs"]
mod serialization_tests;

#[cfg(all(test, unix))]
#[path = "owner_publication_fence_tests.rs"]
mod publication_fence_tests;
