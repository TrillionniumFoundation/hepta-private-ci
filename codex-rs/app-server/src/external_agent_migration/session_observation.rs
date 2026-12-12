use codex_app_server_protocol::RequestId;
use codex_external_agent_migration::sessions::ExternalAgentSessionMigration;
use codex_external_agent_migration::sessions::ExternalSessionObservation;
use codex_external_agent_migration::sessions::PendingSessionImport;
use codex_external_agent_migration::sessions::SessionMetadataMode;
use codex_external_agent_migration::sessions::prepare_observed_session_import;
use codex_external_agent_migration::sessions::prepare_validated_session_import_with_metadata_mode;
use std::fmt;
use std::io;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

/// Explicit embedding capability for observing selected local session sources.
/// Ordinary runtimes leave it absent. Installing an owner does not authorize any
/// particular import; the owner must check current consent for each request.
/// Each host belongs to one embedding scope. Sharing an owner across runtimes
/// requires a wrapper that verifies each runtime's configured home and consent.
#[derive(Clone)]
pub struct ExternalSessionObservationHost(Arc<dyn ExternalSessionObservationOwner>);

impl ExternalSessionObservationHost {
    pub fn new(owner: Arc<dyn ExternalSessionObservationOwner>) -> Self {
        Self(owner)
    }
}

impl fmt::Debug for ExternalSessionObservationHost {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ExternalSessionObservationHost")
            .finish_non_exhaustive()
    }
}

impl PartialEq for ExternalSessionObservationHost {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

impl Eq for ExternalSessionObservationHost {}

/// An embedding-owned consent and capture boundary, separate from display import.
///
/// Implementations must obtain current, explicit consent before invoking `capture`,
/// and keep their authorization/revocation boundary valid through capture and
/// acceptance. A display request, pathname, content digest or this trait's return
/// value is not a substitute for that consent. `DisplayOnly` must not call capture.
/// The callback may be invoked at most once and requires the authorized revision.
/// Imports run in the original background task: disconnect does not revoke them.
/// Connection/request IDs are provenance, not a live connection or consent lease.
///
/// Only the bounded original observation is delivered. This interface grants no
/// training, retention, model update, tool execution, reward or teacher authenticity;
/// those uses still require their original owners and current permissions.
pub trait ExternalSessionObservationOwner: Send + Sync {
    fn with_authorized_observation(
        &self,
        request: &ExternalSessionObservationRequest,
        capture: &mut dyn FnMut(
            &ExternalSessionObservationBinding,
        ) -> io::Result<ExternalSessionObservation>,
    ) -> io::Result<ExternalSessionObservationDisposition>;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExternalSessionObservationDisposition {
    DisplayOnly,
    Captured,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) struct SessionObservationImportContext {
    pub(super) import_id: String,
    pub(super) connection_id: u64,
    pub(super) request_id: RequestId,
}

/// Identity of this actual AppServer import and its selected parser/context.
/// Source-declared identifiers and permissions remain unverified source material.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExternalSessionObservationRequest {
    context: SessionObservationImportContext,
    codex_home: PathBuf,
    selected_session: ExternalAgentSessionMigration,
    canonical_source_path: PathBuf,
    metadata_mode: SessionMetadataMode,
}

impl ExternalSessionObservationRequest {
    /// The actual importer's configured runtime home, not a source declaration or
    /// filesystem authority. The embedding must bind it to its own trusted scope.
    pub fn codex_home(&self) -> &Path {
        &self.codex_home
    }

    pub fn import_id(&self) -> &str {
        &self.context.import_id
    }

    pub fn connection_id(&self) -> u64 {
        self.context.connection_id
    }

    pub fn request_id(&self) -> &RequestId {
        &self.context.request_id
    }

    pub fn selected_session(&self) -> &ExternalAgentSessionMigration {
        &self.selected_session
    }

    pub fn canonical_source_path(&self) -> &Path {
        &self.canonical_source_path
    }

    pub fn metadata_mode(&self) -> SessionMetadataMode {
        self.metadata_mode
    }

    /// Binds an owner-selected revision to this exact request. This only constructs
    /// a comparison value; it neither issues nor verifies a permission grant.
    pub fn bind_revision(
        &self,
        revision: ExternalSessionObservationRevision,
    ) -> ExternalSessionObservationBinding {
        ExternalSessionObservationBinding {
            request: self.clone(),
            revision,
        }
    }
}

/// Exact byte revision and non-source timestamp fallback authorized by the owner.
/// Embedded metadata requires no fallback. MigrationFallback uses the actual file
/// mtime in seconds, as the existing display parser does; it is not an event time.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExternalSessionObservationRevision {
    pub content_sha256: [u8; 32],
    pub source_bytes: u64,
    pub display_timestamp_fallback: Option<i64>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExternalSessionObservationBinding {
    request: ExternalSessionObservationRequest,
    revision: ExternalSessionObservationRevision,
}

enum CaptureState {
    NotRequested,
    Rejected,
    Prepared(Option<Box<PendingSessionImport>>),
}

/// The actual session importer calls this inside its existing blocking preparation
/// task. Both the original parser and SHA consume the one bounded captured buffer;
/// the owner receives the observation, while the original pending import stays here.
pub(super) fn prepare_session_import(
    codex_home: &Path,
    session: ExternalAgentSessionMigration,
    metadata_mode: SessionMetadataMode,
    context: SessionObservationImportContext,
    host: Option<&ExternalSessionObservationHost>,
) -> io::Result<Option<PendingSessionImport>> {
    let Some(host) = host else {
        return prepare_validated_session_import_with_metadata_mode(
            codex_home,
            session,
            metadata_mode,
        );
    };
    let request = ExternalSessionObservationRequest {
        context,
        codex_home: codex_home.to_path_buf(),
        canonical_source_path: std::fs::canonicalize(&session.path)?,
        selected_session: session.clone(),
        metadata_mode,
    };
    let mut state = CaptureState::NotRequested;
    let disposition = catch_unwind(AssertUnwindSafe(|| {
        host.0
            .with_authorized_observation(&request, &mut |binding| {
                let first = matches!(state, CaptureState::NotRequested);
                state = CaptureState::Rejected;
                if !first || binding.request != request {
                    return Err(io::Error::new(
                        io::ErrorKind::PermissionDenied,
                        "observation must bind this request and may be captured only once",
                    ));
                }
                let prepared =
                    prepare_observed_session_import(codex_home, session.clone(), metadata_mode)?;
                let observed = prepared.observation();
                let expected_sha256 = binding
                    .revision
                    .content_sha256
                    .iter()
                    .map(|byte| format!("{byte:02x}"))
                    .collect::<String>();
                let expected_cwd = match metadata_mode {
                    SessionMetadataMode::Embedded => None,
                    SessionMetadataMode::MigrationFallback => Some(session.cwd.as_path()),
                };
                if observed.source_path() != request.canonical_source_path
                    || observed.metadata_mode() != metadata_mode
                    || observed.display_cwd_fallback() != expected_cwd
                    || observed.display_timestamp_fallback()
                        != binding.revision.display_timestamp_fallback
                    || observed.content_sha256() != expected_sha256
                    || observed.source_text().len() as u64 != binding.revision.source_bytes
                {
                    return Err(io::Error::new(
                        io::ErrorKind::PermissionDenied,
                        "observed source revision or display context differs from its binding",
                    ));
                }
                let (pending, observation) = prepared.into_parts();
                state = CaptureState::Prepared(pending.map(Box::new));
                Ok(observation)
            })
    }))
    // On unwind the local pending import is discarded; no display fallback or
    // persistence follows. The embedding retains responsibility for its locks.
    .map_err(|_| {
        io::Error::new(
            io::ErrorKind::PermissionDenied,
            "external session observation owner panicked",
        )
    })?
    // The original importer forwards errors to progress/analytics. Do not let
    // an embedding accidentally put raw source or consent records in that path.
    .map_err(|_| {
        io::Error::new(
            io::ErrorKind::PermissionDenied,
            "external session observation owner rejected the request",
        )
    })?;
    match (state, disposition) {
        (CaptureState::NotRequested, ExternalSessionObservationDisposition::DisplayOnly) => {
            prepare_validated_session_import_with_metadata_mode(codex_home, session, metadata_mode)
        }
        (CaptureState::Prepared(pending), ExternalSessionObservationDisposition::Captured) => {
            Ok(pending.map(|pending| *pending))
        }
        _ => Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "observation owner disposition does not match the actual capture",
        )),
    }
}

#[cfg(test)]
#[path = "session_observation_tests.rs"]
mod tests;
