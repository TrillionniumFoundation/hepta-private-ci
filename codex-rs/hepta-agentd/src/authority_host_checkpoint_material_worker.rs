//! One Root-owned bounded worker. A timed-out caller retains the occupied
//! capacity until the original job ends; no alternate queue, retry or grant.

use super::*;
use std::sync::mpsc;

pub(crate) enum SourceCustody {
    FreshRoot(Arc<File>),
    RegisteredPublisher,
}

enum Command {
    Capture {
        source: SourceCustody,
        publisher: RetainedCheckpointPublisher,
    },
    Verify,
    Rebind(Box<CognitiveCheckpointReceipt>),
    Install,
    ReopenInstallation,
}

// The payload (including any actual installation guard) always retires before
// this share of the original locked File. Both queued work and an unread result
// use this same envelope; a caller timeout cannot strip its custody.
struct WriterHeld<T> {
    value: T,
    writer_custody: Option<Arc<File>>,
}

impl<T> WriterHeld<T> {
    fn map<U>(self, operation: impl FnOnce(T, Option<&Arc<File>>) -> U) -> WriterHeld<U> {
        let Self {
            value,
            writer_custody,
        } = self;
        let value = operation(value, writer_custody.as_ref());
        WriterHeld {
            value,
            writer_custody,
        }
    }

    fn into_value(self) -> T {
        self.value
    }
}

struct Job {
    candidate: CognitiveCheckpointReceipt,
    command: Command,
    response: mpsc::SyncSender<WriterHeld<Result<Outcome, AuthorityTrustError>>>,
}

enum Outcome {
    Verified(Box<MaterialRecord>),
    Installed(codex_hepta_memory::InstalledRootCheckpointImage),
}

pub(crate) struct RootCheckpointMaterial {
    sender: mpsc::SyncSender<WriterHeld<Job>>,
    peer: codex_hepta_memory::CognitiveCheckpointPeerLifetime,
    deadline: Duration,
    occupied: Arc<AtomicBool>,
}

impl RootCheckpointMaterial {
    pub(crate) fn open(
        profile: RootMaterialProfile,
        peer: codex_hepta_memory::CognitiveCheckpointPeerLifetime,
    ) -> Result<Self, AuthorityTrustError> {
        if profile.deadline.is_zero() || profile.deadline > Duration::from_secs(5) {
            return Err(AuthorityTrustError::Invalid);
        }
        let area = MaterialArea::open(&profile)?;
        let (sender, receiver) = mpsc::sync_channel::<WriterHeld<Job>>(1);
        let occupied = Arc::new(AtomicBool::new(false));
        let worker_occupied = Arc::clone(&occupied);
        let peer_uid = peer.uid;
        std::thread::Builder::new()
            .name("root-current-material".into())
            .spawn(move || {
                let runtime = match tokio::runtime::Builder::new_current_thread()
                    .enable_all()
                    .build()
                {
                    Ok(runtime) => runtime,
                    Err(_) => return,
                };
                while let Ok(job) = receiver.recv() {
                    let completed = job.map(|job, writer_custody| {
                        let result = runtime.block_on(async {
                            match job.command {
                                Command::Capture { source, publisher } => {
                                    publisher.require_alive()?;
                                    let uid = match source {
                                        SourceCustody::FreshRoot(_writer) => 0,
                                        SourceCustody::RegisteredPublisher => peer_uid,
                                    };
                                    let captured =
                                        area.prepare(&job.candidate, uid, writer_custody).await?;
                                    publisher.require_alive()?;
                                    Ok(Outcome::Verified(Box::new(captured)))
                                }
                                Command::Verify => area
                                    .verify(&job.candidate, writer_custody)
                                    .await
                                    .map(Box::new)
                                    .map(Outcome::Verified),
                                Command::Rebind(previous) => area
                                    .rebind(
                                        &previous,
                                        &job.candidate,
                                        writer_custody.ok_or(AuthorityTrustError::Invalid)?,
                                    )
                                    .await
                                    .map(Box::new)
                                    .map(Outcome::Verified),
                                Command::Install => area
                                    .install(
                                        &job.candidate,
                                        writer_custody.ok_or(AuthorityTrustError::Invalid)?,
                                    )
                                    .await
                                    .map(Outcome::Installed),
                                Command::ReopenInstallation => area
                                    .reopen_installation(
                                        &job.candidate,
                                        writer_custody.ok_or(AuthorityTrustError::Invalid)?,
                                    )
                                    .await
                                    .map(Outcome::Installed),
                            }
                        });
                        (job.response, result)
                    });
                    worker_occupied.store(false, Ordering::Release);
                    let WriterHeld {
                        value: (response, result),
                        writer_custody,
                    } = completed;
                    let _ = response.send(WriterHeld {
                        value: result,
                        writer_custody,
                    });
                }
            })
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        Ok(Self {
            sender,
            peer,
            deadline: profile.deadline,
            occupied,
        })
    }

    pub(crate) fn prepare(
        &self,
        candidate: CognitiveCheckpointReceipt,
        source: SourceCustody,
    ) -> Result<(), AuthorityTrustError> {
        let publisher = RetainedCheckpointPublisher::capture(self.peer.clone())?;
        let writer_custody = match &source {
            SourceCustody::FreshRoot(writer) => Some(Arc::clone(writer)),
            SourceCustody::RegisteredPublisher => None,
        };
        self.call(
            candidate,
            Command::Capture { source, publisher },
            writer_custody,
        )
        .map(|_| ())
    }

    pub(crate) fn verify(
        &self,
        candidate: CognitiveCheckpointReceipt,
    ) -> Result<(), AuthorityTrustError> {
        self.call(candidate, Command::Verify, /*writer_custody*/ None)
            .map(|_| ())
    }

    pub(crate) fn verify_with_writer(
        &self,
        candidate: CognitiveCheckpointReceipt,
        writer_custody: Arc<File>,
    ) -> Result<(), AuthorityTrustError> {
        self.call(candidate, Command::Verify, Some(writer_custody))
            .map(|_| ())
    }

    pub(crate) fn observe(
        &self,
        current: CognitiveCheckpointReceipt,
    ) -> Result<HostPhysicalCurrentObservation, AuthorityTrustError> {
        match self.call(current, Command::Verify, /*writer_custody*/ None)? {
            Outcome::Verified(record) => Ok(HostPhysicalCurrentObservation {
                current: record.candidate,
                material_sha256: record.image_sha256,
                material_bytes: record.image_bytes,
            }),
            Outcome::Installed(_) => Err(AuthorityTrustError::Invalid),
        }
    }

    pub(crate) fn rebind(
        &self,
        previous: CognitiveCheckpointReceipt,
        candidate: CognitiveCheckpointReceipt,
        writer_custody: Arc<File>,
    ) -> Result<(), AuthorityTrustError> {
        self.call(
            candidate,
            Command::Rebind(Box::new(previous)),
            Some(writer_custody),
        )
        .map(|_| ())
    }

    pub(crate) fn install(
        &self,
        previous: CognitiveCheckpointReceipt,
        writer_custody: Arc<File>,
    ) -> Result<codex_hepta_memory::InstalledRootCheckpointImage, AuthorityTrustError> {
        match self.call(previous, Command::Install, Some(writer_custody))? {
            Outcome::Installed(image) => Ok(image),
            Outcome::Verified(_) => Err(AuthorityTrustError::Invalid),
        }
    }

    pub(crate) fn reopen_installation(
        &self,
        current: CognitiveCheckpointReceipt,
        writer_custody: Arc<File>,
    ) -> Result<codex_hepta_memory::InstalledRootCheckpointImage, AuthorityTrustError> {
        match self.call(current, Command::ReopenInstallation, Some(writer_custody))? {
            Outcome::Installed(image) => Ok(image),
            Outcome::Verified(_) => Err(AuthorityTrustError::Invalid),
        }
    }

    fn call(
        &self,
        candidate: CognitiveCheckpointReceipt,
        command: Command,
        writer_custody: Option<Arc<File>>,
    ) -> Result<Outcome, AuthorityTrustError> {
        let (response, receiver) = mpsc::sync_channel(1);
        if self
            .occupied
            .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
            .is_err()
        {
            return Err(AuthorityTrustError::Conflict);
        }
        if self
            .sender
            .try_send(WriterHeld {
                value: Job {
                    candidate,
                    command,
                    response,
                },
                writer_custody,
            })
            .is_err()
        {
            self.occupied.store(false, Ordering::Release);
            return Err(AuthorityTrustError::Unavailable);
        }
        receiver
            .recv_timeout(self.deadline)
            .map_err(|_| AuthorityTrustError::Unavailable)?
            .into_value()
    }
}

#[cfg(test)]
#[path = "authority_host_checkpoint_material_custody_tests.rs"]
mod custody_tests;
