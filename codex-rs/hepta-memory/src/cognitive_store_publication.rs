//! Signed, single-use admission for the recovered-generation pointer effect.

#[cfg(not(windows))]
use std::fs;
#[cfg(not(windows))]
use std::fs::OpenOptions;
#[cfg(not(windows))]
use std::io::Write;
use std::path::Path;
#[cfg(not(windows))]
use std::path::PathBuf;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::claim_final_use;
use sha2::Digest;
use sha2::Sha256;

#[cfg(not(windows))]
use super::COGNITIVE_ACTIVE_DB_POINTER;
#[cfg(not(windows))]
use super::COGNITIVE_RECOVERED_DB_PREFIX;
use super::CognitiveRecoveryAnchor;
use super::CognitiveRecoveryError;
#[cfg(not(windows))]
use super::CognitiveStoreError;
use super::publish_active_database;
#[cfg(not(windows))]
use super::unavailable;
#[cfg(not(windows))]
use super::valid_recovered_database_filename;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityVerifier;
use crate::framing::frame_part;

/// Host-owned issuer connection for the exact prepared recovery publication.
/// Implementations return an externally signed grant, never a locally minted
/// permission. Memory computes the binding after choosing the fresh candidate
/// name; no caller-supplied candidate or payload digest is trusted.
pub trait CognitiveRecoveryGrantProvider: Send + Sync {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, String>;
}

/// Explicit authority owner and issuer connection for one recovery attempt.
/// The host must coordinate lease revocation through this same final-use owner:
/// an independent verifier's revocation is not locked by this value. The owner
/// admits a single effect before expiry; it does not freeze time or retroactively
/// cancel an already-entered rename. There is deliberately no default.
/// Owners requiring mandatory control retain their current `ControlRequired`
/// refusal through the existing raw-claim API; this adapter supplies no override.
#[derive(Clone, Copy)]
pub struct CognitiveRecoveryPublication<'a> {
    pub authority: &'a FinalUseAuthority,
    pub grants: &'a dyn CognitiveRecoveryGrantProvider,
}

pub(super) enum RecoveryPublication<'a> {
    VerifierOnly,
    Guarded(CognitiveRecoveryPublication<'a>),
}

impl RecoveryPublication<'_> {
    pub(super) fn publish<V: ProductionAuthorityVerifier + ?Sized>(
        &self,
        root: &Path,
        candidate: &Path,
        expected: &CognitiveRecoveryAnchor,
        lease: &ProductionAuthorityLease,
        verifier: &V,
        on_publication_entry: impl FnOnce(),
    ) -> Result<(), CognitiveRecoveryError> {
        let Self::Guarded(publication) = self else {
            on_publication_entry();
            return publish_active_database(root, candidate)
                .map_err(|error| CognitiveRecoveryError::Unavailable(error.to_string()));
        };
        // Non-Windows prepares/fsyncs before entering the effect fence and
        // removes only its unpublished temporary file on denial. Windows keeps
        // its retained private handles and performs the existing write-through
        // publication wholly inside the same effect fence.
        #[cfg(not(windows))]
        let prepared = PreparedActiveDatabase::prepare(root, candidate)
            .map_err(|error| CognitiveRecoveryError::Unavailable(error.to_string()))?;
        let fence = lease
            .fencing_token_digest()
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
        let binding = FinalUseBinding {
            subject_id: expected.owner_agent_id.as_str().to_string(),
            destination_id: format!("hepta.memory.recovery:{}", expected.owner_agent_id),
            request_sha256: framed_digest(
                b"hepta:cognitive:recovery-publication:request:v1",
                &[
                    lease.grant_digest.as_str().as_bytes(),
                    &lease.authority_epoch.to_be_bytes(),
                    &lease.owner_epoch.to_be_bytes(),
                    &lease.lease_expires_at_unix_seconds.to_be_bytes(),
                    fence.as_str().as_bytes(),
                ],
            ),
            scope_sha256: framed_digest(
                b"hepta:cognitive:recovery-publication:scope:v1",
                &[
                    root.as_os_str().as_encoded_bytes(),
                    expected.owner_agent_id.as_str().as_bytes(),
                    expected.schema_digest.as_str().as_bytes(),
                ],
            ),
            payload_sha256: framed_digest(
                b"hepta:cognitive:recovery-publication:payload:v1",
                &[
                    expected.profile.as_bytes(),
                    expected.state_digest.as_str().as_bytes(),
                    candidate.as_os_str().as_encoded_bytes(),
                ],
            ),
        };
        let signed = publication
            .grants
            .signed_grant(&binding)
            .map_err(CognitiveRecoveryError::AccessDenied)?;
        let authority = publication.authority;
        let token = claim_final_use(authority, &signed, &binding)
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
        authority
            .with_verified_effect(token, &binding, || {
                verifier
                    .verify(lease, &expected.owner_agent_id)
                    .map_err(CognitiveRecoveryError::AccessDenied)?;
                lease
                    .validate_for_agent(&expected.owner_agent_id)
                    .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?;
                // Only an admitted publication can make the active pointer
                // ambiguous. Earlier denial retains the exact unpublished identity.
                on_publication_entry();
                // The effect fence is retained across both rename and directory
                // fsync. A nonce is never refunded after uncertain publication.
                #[cfg(not(windows))]
                let result = prepared.publish();
                #[cfg(windows)]
                let result = publish_active_database(root, candidate);
                result.map_err(|error| CognitiveRecoveryError::Unavailable(error.to_string()))
            })
            .map_err(|error| CognitiveRecoveryError::AccessDenied(error.to_string()))?
    }
}

fn framed_digest(domain: &[u8], parts: &[&[u8]]) -> [u8; 32] {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, domain);
    for part in parts {
        frame_part(&mut hasher, part);
    }
    hasher.finalize().into()
}

#[cfg(not(windows))]
pub(super) struct PreparedActiveDatabase {
    root: PathBuf,
    temporary: PathBuf,
    pointer: PathBuf,
}

#[cfg(not(windows))]
impl PreparedActiveDatabase {
    pub(super) fn prepare(root: &Path, database: &Path) -> Result<Self, CognitiveStoreError> {
        if database.parent() != Some(root) {
            return Err(CognitiveStoreError::Invalid(
                "recovered cognitive database must remain in the private root".to_string(),
            ));
        }
        let file_name = database
            .file_name()
            .and_then(|value| value.to_str())
            .filter(|value| valid_recovered_database_filename(value))
            .ok_or_else(|| {
                CognitiveStoreError::Invalid(
                    "recovered cognitive database has an invalid generation name".to_string(),
                )
            })?;
        let generation = file_name
            .strip_prefix(COGNITIVE_RECOVERED_DB_PREFIX)
            .and_then(|value| value.strip_suffix(".sqlite3"))
            .unwrap_or("invalid");
        let temporary = root.join(format!(
            "{COGNITIVE_ACTIVE_DB_POINTER}.tmp-{}-{}",
            std::process::id(),
            &generation[..generation.len().min(/*other*/ 16)]
        ));
        let mut options = OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options
                .mode(0o600)
                .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
        }
        let mut file = options.open(&temporary).map_err(|error| {
            unavailable(format!(
                "open cognitive active pointer temporary file: {error}"
            ))
        })?;
        let prepared = Self {
            root: root.to_path_buf(),
            temporary,
            pointer: root.join(COGNITIVE_ACTIVE_DB_POINTER),
        };
        let written = (|| {
            file.write_all(file_name.as_bytes()).map_err(|error| {
                unavailable(format!("write cognitive active pointer payload: {error}"))
            })?;
            file.write_all(b"\n").map_err(|error| {
                unavailable(format!(
                    "write cognitive active pointer terminator: {error}"
                ))
            })?;
            file.sync_all().map_err(|error| {
                unavailable(format!(
                    "sync cognitive active pointer temporary file: {error}"
                ))
            })
        })();
        // Close before cleanup even on platforms that cannot unlink open files.
        drop(file);
        written?;
        Ok(prepared)
    }

    pub(super) fn publish(self) -> Result<(), CognitiveStoreError> {
        #[cfg(all(test, unix))]
        tests::before_pointer_rename(&self.root);
        fs::rename(&self.temporary, &self.pointer)
            .map_err(|error| unavailable(format!("rename cognitive active pointer: {error}")))?;
        #[cfg(all(test, unix))]
        tests::after_pointer_rename(&self.root)?;
        fs::File::open(&self.root)
            .and_then(|directory| directory.sync_all())
            .map_err(unavailable)
    }
}

#[cfg(not(windows))]
impl Drop for PreparedActiveDatabase {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.temporary);
    }
}

#[cfg(all(test, not(windows)))]
#[path = "cognitive_store_publication_functional_tests.rs"]
mod functional_tests;

#[cfg(all(test, unix))]
#[path = "cognitive_store_publication_tests.rs"]
pub(super) mod tests;
