//! Authenticated in-process host. The command mutex spans journal preparation,
//! owner execution, result and audit closure; no listener or daemon is implied.

use super::clock::MonotonicHostClock;
use super::clock::RequestTime;
use super::host_metrics::ArtifactOwnerMetricCountersV1;
use super::*;
use crate::LearningArtifactOwnerService;
use codex_hepta_types::Digest32;
use std::fmt;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::RwLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[path = "host_commands.rs"]
mod commands;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerCommandResultV1 {
    pub response: Vec<u8>,
    pub should_shutdown: bool,
    pub replayed: bool,
}

pub struct LearningArtifactReferenceHostV1 {
    command: Mutex<()>,
    service: Mutex<LearningArtifactOwnerService>,
    keyring: RwLock<ArtifactOwnerKeyringV1>,
    authz_path: PathBuf,
    backup_root: PathBuf,
    maximum_request_bytes: usize,
    store: Arc<dyn OwnerDurableStoreV1>,
    journal: OwnerRequestJournalV1,
    clock: Arc<dyn ArtifactOwnerClockV1>,
    last_observed: AtomicU64,
    stopped: AtomicBool,
    started_at: u64,
    trust_digest: Digest32,
    metrics: ArtifactOwnerMetricCountersV1,
}

impl fmt::Debug for LearningArtifactReferenceHostV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LearningArtifactReferenceHostV1")
            .field("root", &self.store.root())
            .field("started_at", &self.started_at)
            .field("trust_digest", &self.trust_digest)
            .finish_non_exhaustive()
    }
}

impl LearningArtifactReferenceHostV1 {
    /// Anchor an elapsed-time clock at the embedding host's trusted bootstrap
    /// time. Wire request times never supply this clock.
    pub fn open(bootstrap: ArtifactOwnerBootstrapV1) -> Result<Self, ArtifactOwnerCommandError> {
        let clock = Arc::new(MonotonicHostClock::new(bootstrap.runtime.service.now));
        Self::open_with_clock(bootstrap, clock)
    }

    pub fn open_with_clock(
        bootstrap: ArtifactOwnerBootstrapV1,
        clock: Arc<dyn ArtifactOwnerClockV1>,
    ) -> Result<Self, ArtifactOwnerCommandError> {
        Self::open_with_optional_store(bootstrap, clock, None)
    }

    /// Supply a trusted durability adapter for the same protected owner root.
    /// It must implement the complete same-handle synchronization contract.
    pub fn open_with_clock_and_store(
        bootstrap: ArtifactOwnerBootstrapV1,
        clock: Arc<dyn ArtifactOwnerClockV1>,
        store: Arc<dyn OwnerDurableStoreV1>,
    ) -> Result<Self, ArtifactOwnerCommandError> {
        Self::open_with_optional_store(bootstrap, clock, Some(store))
    }

    fn open_with_optional_store(
        mut bootstrap: ArtifactOwnerBootstrapV1,
        clock: Arc<dyn ArtifactOwnerClockV1>,
        store: Option<Arc<dyn OwnerDurableStoreV1>>,
    ) -> Result<Self, ArtifactOwnerCommandError> {
        if !(4096..=4 * 1024 * 1024).contains(&bootstrap.runtime.maximum_request_bytes) {
            return Err(ArtifactOwnerCommandError::InvalidState);
        }
        bootstrap.runtime.service.root =
            crate::provision_private_root_v1(&bootstrap.runtime.service.root)
                .map_err(OwnerJournalError::Durability)?;
        bootstrap.runtime.service.now = bootstrap.runtime.service.now.max(clock.now());
        let root = bootstrap.runtime.service.root.clone();
        let started_at = bootstrap.runtime.service.now;
        // The writer fence precedes journal/status writes and is retained for
        // the whole host lifetime. This entry always requires durable controls.
        let service = LearningArtifactOwnerService::open_durable(bootstrap.runtime.service)?;
        let trust_digest = service.trust_digest();
        let store: Arc<dyn OwnerDurableStoreV1> = match store {
            Some(store)
                if std::fs::canonicalize(store.root())? == std::fs::canonicalize(&root)? =>
            {
                store
            }
            Some(_) => return Err(ArtifactOwnerCommandError::InvalidState),
            None => Arc::new(FsOwnerDurableStoreV1::open(&root)?),
        };
        let value = Self {
            command: Mutex::new(()),
            service: Mutex::new(service),
            keyring: RwLock::new(bootstrap.keyring),
            authz_path: bootstrap.runtime.authz_path,
            backup_root: bootstrap.runtime.backup_root,
            maximum_request_bytes: bootstrap.runtime.maximum_request_bytes,
            journal: OwnerRequestJournalV1::new(Arc::clone(&store)),
            store,
            clock,
            last_observed: AtomicU64::new(started_at),
            stopped: AtomicBool::new(false),
            started_at,
            trust_digest,
            metrics: ArtifactOwnerMetricCountersV1::default(),
        };
        value.persist_status(
            started_at,
            "durable owner recovered; admission derived from live service",
        )?;
        Ok(value)
    }

    /// `now` is a trusted embedding-host sample, not a client timestamp. Waiting
    /// time and the independently progressing host clock are sampled again at
    /// every actual authorization/effect boundary.
    pub fn handle(
        &self,
        request: SignedArtifactOwnerRequestV1,
        now: u64,
    ) -> Result<ArtifactOwnerCommandResultV1, ArtifactOwnerCommandError> {
        let time = RequestTime::new(now);
        if request.payload.len() > self.maximum_request_bytes
            || request.encode().len() > self.maximum_request_bytes
        {
            return Err(ArtifactOwnerCommandError::Capability(
                ArtifactOwnerCapabilityError::Capacity,
            ));
        }
        self.metrics
            .requests_received
            .fetch_add(1, Ordering::Relaxed);
        let _command = self
            .command
            .lock()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        if let Err(original) = self.authorize(&request, &time) {
            // A historical generation can only read its exact terminal result
            // under current read access. Missing terminal evidence cannot enter
            // prepare or execution, even if the old request once had write access.
            self.authorize_terminal_read(&request, &time)?;
            if let Some(result) = self.journal.lookup_terminal(
                &request.request_id,
                request.request_digest(),
                &request.client_id,
                request.action.as_str(),
            )? {
                self.authorize_terminal_read(&request, &time)?;
                return Ok(self.replay(result));
            }
            self.metrics
                .authentication_failures
                .fetch_add(1, Ordering::Relaxed);
            return Err(original);
        }
        self.metrics
            .requests_authenticated
            .fetch_add(1, Ordering::Relaxed);
        let disposition = self
            .journal
            .prepare(
                &request.request_id,
                request.request_digest(),
                &request.client_id,
                request.action.as_str(),
            )
            .inspect_err(|error| {
                if matches!(error, OwnerJournalError::ReplayConflict) {
                    self.metrics
                        .replay_conflicts
                        .fetch_add(1, Ordering::Relaxed);
                }
            })?;
        self.authorize(&request, &time)?;
        if let OwnerRequestDispositionV1::ReturnStored(result) = disposition {
            return Ok(self.replay(result));
        }
        let result = match self.execute(&request, &time) {
            Ok(result) => result,
            Err(error) => {
                self.metrics
                    .command_failures
                    .fetch_add(1, Ordering::Relaxed);
                OwnerStoredResultV1 {
                    response: error_response(error.code(), &error.to_string()).into_bytes(),
                    should_shutdown: false,
                    outcome: OwnerCommandOutcomeV1::Error,
                }
            }
        };
        let result = self.journal.complete(
            &request.request_id,
            request.request_digest(),
            &request.client_id,
            request.action.as_str(),
            self.current_time(&time),
            result,
        )?;
        Ok(ArtifactOwnerCommandResultV1 {
            response: result.response,
            should_shutdown: result.should_shutdown,
            replayed: false,
        })
    }

    fn replay(&self, result: OwnerStoredResultV1) -> ArtifactOwnerCommandResultV1 {
        self.metrics.exact_replays.fetch_add(1, Ordering::Relaxed);
        ArtifactOwnerCommandResultV1 {
            response: result.response,
            should_shutdown: result.should_shutdown,
            replayed: true,
        }
    }

    fn current_time(&self, time: &RequestTime) -> u64 {
        let now = time.now(self.clock.as_ref());
        self.last_observed
            .fetch_max(now, Ordering::Relaxed)
            .max(now)
    }

    fn authorize(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
    ) -> Result<(), ArtifactOwnerCommandError> {
        let keyring = self
            .keyring
            .read()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        let verified = keyring.verify(request, self.current_time(time))?;
        debug_assert_eq!(verified.request_digest, request.request_digest());
        debug_assert_eq!(verified.keyring_digest, keyring.digest());
        debug_assert!(verified.request == *request);
        debug_assert!(!verified.authority.grants_any());
        Ok(())
    }

    fn authorize_terminal_read(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
    ) -> Result<(), ArtifactOwnerCommandError> {
        let keyring = self
            .keyring
            .read()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        Ok(keyring.verify_terminal_read(request, self.current_time(time))?)
    }

    /// A stop request is actionable only after the durable drain and exact
    /// pending publication have closed. The service lock/fence is still held.
    #[must_use]
    pub fn shutdown_requested(&self) -> bool {
        self.service
            .lock()
            .is_ok_and(|service| service.durable_drain_requested() && service.is_drained())
    }

    pub fn mark_stopped(&self, now: u64) -> Result<(), ArtifactOwnerCommandError> {
        let _command = self
            .command
            .lock()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        if !self.shutdown_requested() {
            return Err(ArtifactOwnerCommandError::NotReady);
        }
        self.stopped.store(true, Ordering::Release);
        self.persist_status(
            now,
            "durable drain complete; embedding host may release the writer fence",
        )
    }

    #[must_use]
    pub fn metrics(&self) -> ArtifactOwnerMetricsV1 {
        self.metrics.snapshot()
    }

    pub fn status(
        &self,
        now: u64,
        detail: impl Into<String>,
    ) -> Result<ArtifactOwnerRuntimeStatusV1, ArtifactOwnerCommandError> {
        let time = RequestTime::new(now);
        let keyring = self
            .keyring
            .read()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        let service = self
            .service
            .lock()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        let now = self.current_time(&time);
        let status = service.status(now);
        let phase = if self.stopped.load(Ordering::Acquire) {
            ArtifactOwnerRuntimePhaseV1::Stopped
        } else if status.draining {
            ArtifactOwnerRuntimePhaseV1::Draining
        } else if status.recovery_required.is_some() {
            ArtifactOwnerRuntimePhaseV1::Recovering
        } else if status.ready {
            ArtifactOwnerRuntimePhaseV1::Ready
        } else {
            ArtifactOwnerRuntimePhaseV1::Failed
        };
        Ok(ArtifactOwnerRuntimeStatusV1 {
            phase,
            process_id: std::process::id(),
            started_at: self.started_at,
            observed_at: now,
            keyring_generation: keyring.generation(),
            keyring_digest: keyring.digest(),
            trust_digest: self.trust_digest,
            registry_head_digest: service.registry().snapshot().head_digest,
            withdrawal_head_digest: service.withdrawal_registry().head_digest(),
            recovery_operation_id: service.recovery_required().cloned(),
            detail: detail.into(),
        })
    }

    fn persist_status(&self, now: u64, detail: &str) -> Result<(), ArtifactOwnerCommandError> {
        self.status(now, detail)?.persist(self.store.as_ref())?;
        Ok(())
    }
}

fn error_response(code: &str, detail: &str) -> String {
    format!(
        "{{\"schema\":\"hepta.learning-artifactd.error.v1\",\"code\":\"{}\",\"detail\":\"{}\"}}\n",
        escape_json(code),
        escape_json(detail)
    )
}
fn escape_json(value: &str) -> String {
    let mut output = String::with_capacity(value.len());
    for character in value.chars() {
        match character {
            '"' => output.push_str("\\\""),
            '\\' => output.push_str("\\\\"),
            '\n' => output.push_str("\\n"),
            '\r' => output.push_str("\\r"),
            '\t' => output.push_str("\\t"),
            character if character.is_control() => output.push('?'),
            character => output.push(character),
        }
    }
    output
}
