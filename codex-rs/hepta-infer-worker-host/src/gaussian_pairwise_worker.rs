//! One pinned local computation process. No journal, permission or business ACK.
//!
//! This boundary contains a native allocator trap while its Tokio runtime is
//! alive. It is not a hostile-code sandbox or recovery after host-process loss.
//! Retained observations also require the original worker handle to remain alive.

#![deny(clippy::await_holding_invalid_type)]
#![deny(clippy::large_enum_variant)]

use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_neuron::GaussianPairwiseFrameErrorV1;
use codex_hepta_neuron::GaussianPairwiseFrameV1;
use codex_hepta_neuron::GaussianPairwiseLocalPurposeV1;
use codex_hepta_neuron::GaussianPairwiseRequestV1;
use codex_hepta_types::Digest32;
use sha2::Digest;
use sha2::Sha256;
use tempfile::TempDir;
use tokio::process::Command;
use tokio::sync::Mutex;
use tokio::sync::Semaphore;
use tokio_util::sync::CancellationToken;

#[path = "gaussian_pairwise_worker_process.rs"]
mod process;
use process::collect;
use process::command;
use process::observation;

const PROFILE: &str = "gaussian-pairwise-frame-v1";
const MAX_BINARY_BYTES: u64 = 512 * 1024 * 1024;
const MAX_WALL: Duration = Duration::from_secs(5);
const CLEANUP_WALL: Duration = Duration::from_secs(2);

/// A failed local attempt never authorizes a retry, model call or checkpoint.
#[derive(Debug)]
pub enum GaussianPairwiseWorkerErrorV1 {
    Cancelled,
    Deadline,
    Io(String),
    ChildExit,
    Unreaped,
    PreviousCompletionPending,
    Output(GaussianPairwiseFrameErrorV1),
    Task(String),
}

/// Measured process facts and total local wall time, not CPU or billing authority.
#[derive(Debug)]
pub struct GaussianPairwiseWorkerObservationV1 {
    pub purpose: GaussianPairwiseLocalPurposeV1,
    pub executable_digest: Digest32,
    pub request_digest: Digest32,
    pub elapsed_nanos: u128,
    pub child_pid: Option<u32>,
    pub exit_code: Option<i32>,
    pub signal: Option<i32>,
    /// The original Child was waited; this is not a process-group census.
    pub reaped: bool,
    pub cleanup_signal_sent: bool,
    /// Retained bytes, possibly a bounded prefix when the output cap is exceeded.
    pub stdout_bytes: usize,
    /// Digest of exactly the retained stdout bytes, not unobserved output.
    pub stdout_digest: Digest32,
    pub stderr: Vec<u8>,
}

/// Complete output and its original process observation; not an owner receipt.
#[derive(Debug)]
pub struct GaussianPairwiseWorkerAttemptV1 {
    observation: GaussianPairwiseWorkerObservationV1,
    result: Result<GaussianPairwiseFrameV1, GaussianPairwiseWorkerErrorV1>,
}

impl GaussianPairwiseWorkerAttemptV1 {
    pub fn observation(&self) -> &GaussianPairwiseWorkerObservationV1 {
        &self.observation
    }

    pub fn frame(&self) -> Result<&GaussianPairwiseFrameV1, &GaussianPairwiseWorkerErrorV1> {
        self.result.as_ref()
    }

    pub fn into_frame(self) -> Result<GaussianPairwiseFrameV1, GaussianPairwiseWorkerErrorV1> {
        self.result
    }
}

struct Prepared {
    _directory: TempDir,
    executable: PathBuf,
    digest: Digest32,
    slot: Semaphore,
    completion: Mutex<Completion>,
    #[cfg(test)]
    dispatch_test_events: Option<Arc<DispatchTestEvents>>,
}

#[cfg(test)]
#[derive(Default)]
struct DispatchTestEvents {
    spawned: tokio::sync::Notify,
    resume_collect: tokio::sync::Notify,
    stored: tokio::sync::Notify,
    child_pid: std::sync::atomic::AtomicU32,
    spawn_count: std::sync::atomic::AtomicUsize,
}

enum Completion {
    Ready,
    Running,
    Complete(Box<GaussianPairwiseWorkerAttemptV1>),
    Unresolved,
}

/// A private copy of an explicitly pinned worker, with one active child at a time.
pub struct GaussianPairwiseWorkerV1 {
    prepared: Arc<Prepared>,
}

enum Delivery {
    Stored,
    Denied(Box<GaussianPairwiseWorkerAttemptV1>),
}

impl GaussianPairwiseWorkerV1 {
    pub fn prepare(executable: &Path, expected_digest: Digest32) -> io::Result<Self> {
        if expected_digest.is_zero() {
            return Err(io::Error::other("worker digest must be nonzero"));
        }
        let mut source = File::open(executable)?;
        let metadata = source.metadata()?;
        if !metadata.is_file() || metadata.len() == 0 || metadata.len() > MAX_BINARY_BYTES {
            return Err(io::Error::other("worker binary size or kind"));
        }
        let directory = tempfile::Builder::new()
            .prefix("hepta-gp-worker-")
            .tempdir()?;
        let private_executable = directory.path().join("hepta-infer-worker");
        let mut output = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o500)
            .open(&private_executable)?;
        let mut digest = Sha256::new();
        let mut count = 0_u64;
        let mut chunk = [0_u8; 65_536];
        loop {
            let read = source.read(&mut chunk)?;
            if read == 0 {
                break;
            }
            count = count
                .checked_add(read as u64)
                .ok_or_else(|| io::Error::other("worker binary length overflow"))?;
            if count > MAX_BINARY_BYTES {
                return Err(io::Error::other("worker binary too large"));
            }
            digest.update(&chunk[..read]);
            output.write_all(&chunk[..read])?;
        }
        let actual: [u8; 32] = digest.finalize().into();
        if count != metadata.len() || &actual != expected_digest.as_array() {
            return Err(io::Error::other("worker binary differs from explicit pin"));
        }
        output.flush()?;
        output.sync_all()?;
        output.set_permissions(std::fs::Permissions::from_mode(0o500))?;
        drop(output);
        Ok(Self {
            prepared: Arc::new(Prepared {
                _directory: directory,
                executable: private_executable,
                digest: expected_digest,
                slot: Semaphore::new(1),
                completion: Mutex::new(Completion::Ready),
                #[cfg(test)]
                dispatch_test_events: None,
            }),
        })
    }

    /// Consume a completion retained after the original caller future was dropped.
    /// `None` is not a replay permission; a still-running attempt remains owned.
    /// An unreaped child permanently fences this prepared handle.
    /// Recovered output is historical computation, not renewed current authority.
    pub async fn take_completed(&mut self) -> Option<GaussianPairwiseWorkerAttemptV1> {
        let mut state = self.prepared.completion.lock().await;
        match std::mem::replace(&mut *state, Completion::Unresolved) {
            Completion::Complete(attempt) => {
                if attempt.observation.child_pid.is_none() || attempt.observation.reaped {
                    *state = Completion::Ready;
                }
                Some(*attempt)
            }
            other => {
                *state = other;
                None
            }
        }
    }

    /// Charge the returned local cost before the original owner's final checks.
    /// Dropping this future requests cleanup in an owned task; no retry occurs.
    pub async fn execute(
        &mut self,
        request: &GaussianPairwiseRequestV1,
        purpose: GaussianPairwiseLocalPurposeV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> GaussianPairwiseWorkerAttemptV1 {
        let started = Instant::now();
        let deadline = deadline.min(started + MAX_WALL);
        let prepared = Arc::clone(&self.prepared);
        let request = request.clone();
        let fallback = observation(&request, purpose, prepared.digest);
        let attempt_cancellation = cancellation.child_token();
        let _cancel_on_drop = attempt_cancellation.clone().drop_guard();
        let command = command(&prepared, purpose);
        let task = tokio::spawn(perform(
            prepared,
            request,
            purpose,
            started,
            deadline,
            attempt_cancellation,
            command,
        ));
        let mut attempt = match task.await {
            Ok(Delivery::Denied(attempt)) => *attempt,
            Ok(Delivery::Stored) => match self.take_completed().await {
                Some(attempt) => attempt,
                None => {
                    *self.prepared.completion.lock().await = Completion::Unresolved;
                    GaussianPairwiseWorkerAttemptV1 {
                        observation: fallback,
                        result: Err(GaussianPairwiseWorkerErrorV1::Task(
                            "original completion is missing".into(),
                        )),
                    }
                }
            },
            Err(error) => {
                *self.prepared.completion.lock().await = Completion::Unresolved;
                GaussianPairwiseWorkerAttemptV1 {
                    observation: GaussianPairwiseWorkerObservationV1 {
                        elapsed_nanos: started.elapsed().as_nanos(),
                        ..fallback
                    },
                    result: Err(GaussianPairwiseWorkerErrorV1::Task(error.to_string())),
                }
            }
        };
        if attempt.result.is_ok() {
            if cancellation.is_cancelled() {
                attempt.result = Err(GaussianPairwiseWorkerErrorV1::Cancelled);
            } else if Instant::now() >= deadline {
                attempt.result = Err(GaussianPairwiseWorkerErrorV1::Deadline);
            }
        }
        attempt.observation.elapsed_nanos = started.elapsed().as_nanos();
        attempt
    }
}

async fn perform(
    prepared: Arc<Prepared>,
    request: GaussianPairwiseRequestV1,
    purpose: GaussianPairwiseLocalPurposeV1,
    started: Instant,
    deadline: Instant,
    cancellation: CancellationToken,
    mut command: Command,
) -> Delivery {
    use GaussianPairwiseWorkerErrorV1 as Error;
    let mut attempt = GaussianPairwiseWorkerAttemptV1 {
        observation: observation(&request, purpose, prepared.digest),
        result: Err(Error::Cancelled),
    };
    let guard = tokio::select! {
        biased;
        _ = cancellation.cancelled() => None,
        _ = tokio::time::sleep_until(deadline.into()) => {
            attempt.result = Err(Error::Deadline);
            None
        }
        permit = prepared.slot.acquire() => match permit {
            Ok(permit) => Some(permit),
            Err(_) => {
                attempt.result = Err(Error::Task("original computation slot is closed".into()));
                None
            }
        },
    };
    let Some(_guard) = guard else {
        attempt.observation.elapsed_nanos = started.elapsed().as_nanos();
        return Delivery::Denied(Box::new(attempt));
    };
    {
        let mut state = prepared.completion.lock().await;
        match &*state {
            Completion::Ready => *state = Completion::Running,
            Completion::Complete(_) => {
                attempt.result = Err(Error::PreviousCompletionPending);
                attempt.observation.elapsed_nanos = started.elapsed().as_nanos();
                return Delivery::Denied(Box::new(attempt));
            }
            Completion::Running | Completion::Unresolved => {
                attempt.result = Err(Error::Task("prior task termination is unresolved".into()));
                attempt.observation.elapsed_nanos = started.elapsed().as_nanos();
                return Delivery::Denied(Box::new(attempt));
            }
        }
    }
    if cancellation.is_cancelled() {
        attempt.result = Err(Error::Cancelled);
    } else if Instant::now() >= deadline {
        attempt.result = Err(Error::Deadline);
    } else {
        match command.spawn() {
            Ok(child) => {
                #[cfg(test)]
                if let Some(events) = &prepared.dispatch_test_events {
                    events
                        .child_pid
                        .store(child.id().unwrap_or(0), std::sync::atomic::Ordering::SeqCst);
                    events
                        .spawn_count
                        .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                    events.spawned.notify_one();
                    events.resume_collect.notified().await;
                }
                attempt = collect(
                    child,
                    &request,
                    purpose,
                    prepared.digest,
                    deadline,
                    &cancellation,
                )
                .await
            }
            Err(error) => attempt.result = Err(Error::Io(error.to_string())),
        }
    }
    attempt.observation.elapsed_nanos = started.elapsed().as_nanos();
    // Keep the serial permit through publication. A dropped waiter cannot let
    // another invocation overwrite a completed observation or dispatch twice.
    *prepared.completion.lock().await = Completion::Complete(Box::new(attempt));
    #[cfg(test)]
    if let Some(events) = &prepared.dispatch_test_events {
        events.stored.notify_one();
    }
    Delivery::Stored
}

#[cfg(test)]
#[path = "gaussian_pairwise_worker_tests.rs"]
mod tests;
