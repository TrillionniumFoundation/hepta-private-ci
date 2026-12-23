//! Same-UID/synthetic-key qualification with the original durable owners.
//! Two executor workers match the production Agentd runtime: synchronous
//! durable fixture initialization must not starve its original Root read feed.
use super::*;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
use crate::AgentdConfig;
use crate::AgentdRootWriterTrust;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use std::error::Error;

use crate::root_writer_proof::tests::fixture;
use crate::root_writer_proof::tests::observation;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Write;
use std::os::fd::FromRawFd;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicU64;
pub(crate) struct Frontier {
    value: Mutex<FinalUseFrontier>,
    commits: AtomicU64,
    wait: AtomicBool,
    entered: AtomicBool,
    fail: AtomicBool,
}
impl AuthorityFrontierStore<FinalUseFrontier> for Frontier {
    fn load(&self, _: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        Ok(*self
            .value
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?)
    }
    fn compare_and_set(
        &self,
        _: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        self.entered.store(true, Ordering::Release);
        let started = std::time::Instant::now();
        eprintln!(
            "fixture frontier CAS entered: wait={}, boottime_ns={}",
            self.wait.load(Ordering::Acquire),
            boottime_ns().map_err(|_| AuthorityTrustError::Unavailable)?
        );
        let bound = std::time::Instant::now() + Duration::from_secs(1);
        while self.wait.load(Ordering::Acquire) {
            if std::time::Instant::now() >= bound {
                eprintln!(
                    "fixture frontier CAS wait expired after {:?}",
                    started.elapsed()
                );
                return Err(AuthorityTrustError::Unavailable);
            }
            std::thread::sleep(Duration::from_millis(1));
        }
        if self.fail.load(Ordering::Acquire) {
            return Err(AuthorityTrustError::Unavailable);
        }
        let mut value = self
            .value
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *value != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *value = *next;
        self.commits.fetch_add(1, Ordering::AcqRel);
        eprintln!(
            "fixture frontier CAS completed after {:?}",
            started.elapsed()
        );
        Ok(())
    }
}
pub(crate) fn owner(
    session: &AgentdRootAuthoritySession,
    key: [u8; 32],
) -> TestResult<(FinalUseAuthority, Arc<Frontier>, tempfile::TempDir)> {
    let head = session.revocations()?;
    let frontier = Arc::new(Frontier {
        value: Mutex::new(FinalUseFrontier::for_initial_head(&head)?),
        commits: AtomicU64::new(0),
        wait: AtomicBool::new(false),
        entered: AtomicBool::new(false),
        fail: AtomicBool::new(false),
    });
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir()?;
    let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
        directory.path(),
        "root-issuer".into(),
        vec![FinalUseIssuerTrustKey {
            key_id: "synthetic-fixture".into(),
            verifying_key: key,
            not_before_authority_epoch: 2,
            not_after_authority_epoch: 2,
        }],
        head,
        session.clock(),
        frontier.clone(),
    )?;
    Ok((authority, frontier, directory))
}
pub(crate) async fn connected() -> TestResult<(
    AgentdRootAuthoritySession,
    Arc<AtomicU64>,
    std::thread::JoinHandle<TestResult<()>>,
    [u8; 32],
)> {
    let (trust, proof) = fixture()?;
    connected_with_unix_time(trust, proof, 2_000).await
}

pub(crate) async fn connected_with_unix_time(
    trust: crate::AgentdRootWriterTrust,
    proof: crate::HostSignedWriterAuthorizationV1,
    unix_base_ms: u64,
) -> TestResult<(
    AgentdRootAuthoritySession,
    Arc<AtomicU64>,
    std::thread::JoinHandle<TestResult<()>>,
    [u8; 32],
)> {
    let key = trust.verifying_key;
    let (client, mut server) = UnixStream::pair()?;
    let pid = std::process::id();
    let boot_id = std::fs::read_to_string("/proc/sys/kernel/random/boot_id")?
        .trim()
        .to_string();
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat"))?;
    let peer = AgentdRootAuthorityPeer {
        pid,
        boot_id: boot_id.clone(),
        process_start_ticks: stat
            .rsplit_once(") ")
            .ok_or("fixture process stat has no comm terminator")?
            .1
            .split_whitespace()
            .nth(19)
            .ok_or("fixture process stat has no start time")?
            .parse()?,
    };
    // SAFETY: live test PID; syscall returns exclusively owned descriptor.
    let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, pid, 0) };
    assert!(fd >= 0);
    let pidfd = unsafe { OwnedFd::from_raw_fd(fd as i32) };
    let stream = RootObservationStream::from_stream_for_uid(
        client,
        peer,
        pidfd,
        Duration::from_millis(300),
        Duration::from_secs(10),
        unsafe { libc::geteuid() },
    )?;
    let head = Arc::new(AtomicU64::new(1));
    let next_head = Arc::clone(&head);
    let base = boottime_ns()?;
    let peer_boot = boot_id.clone();
    let worker = std::thread::spawn(move || -> TestResult<()> {
        server.set_read_timeout(Some(Duration::from_secs(2)))?;
        loop {
            let mut prefix = [0; 4];
            if server.read_exact(&mut prefix).is_err() {
                return Ok(());
            }
            let mut request = vec![0; u32::from_be_bytes(prefix) as usize];
            server.read_exact(&mut request)?;
            let value: serde_json::Value = serde_json::from_slice(&request)?;
            let response = if value["operation"] == HOST_WRITER_AUTHORIZATION_V1 {
                serde_json::to_vec(&HostWriterAuthorizationReadResponseV1 {
                    schema_version: 1,
                    operation: HOST_WRITER_AUTHORIZATION_V1.into(),
                    proof: proof.clone(),
                })?
            } else {
                assert_eq!(value["operation"], HOST_AUTHORITY_OBSERVATION_V2);
                let mut sample = observation(&proof)?;
                let elapsed = (boottime_ns()? - base) / 1_000_000;
                sample.clock.boot_id = peer_boot.clone();
                sample.clock.anchor_boottime_ns = base;
                sample.clock.anchor_unix_ms = unix_base_ms;
                sample.clock.ceiling_unix_ms = unix_base_ms + 1_001 + elapsed;
                sample.observed_unix_ms = unix_base_ms + elapsed;
                sample.revocations.revision = next_head.load(Ordering::Acquire);
                if sample.revocations.revision > 1 {
                    sample
                        .revocations
                        .revoked_grant_ids
                        .insert("revoked-effect".into());
                }
                sample.writer.store_revision = 7 + sample.revocations.revision;
                serde_json::to_vec(&sample)?
            };
            if server
                .write_all(&(response.len() as u32).to_be_bytes())
                .is_err()
                || server.write_all(&response).is_err()
            {
                return Ok(());
            }
        }
    });
    let session = AgentdRootAuthoritySession::connect_owned_stream(
        stream,
        boot_id,
        base,
        Duration::from_secs(10),
        trust,
    )
    .await?;
    Ok((session, head, worker, key))
}
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn exact_original_consumers_activate_writer_and_drop_fences_retained_clones() {
    let (session, _, peer, key) = connected().await.unwrap();
    let authority = session.authority();
    let verifier = session.verifier();
    assert!(verifier.verify(&authority, &authority.agent_id).is_err());
    let (device, _, _device_dir) = owner(&session, key).unwrap();
    let (notes, _, _notes_dir) = owner(&session, key).unwrap();
    session
        .activate_final_use_owners(vec![device, notes])
        .await
        .unwrap();
    verifier.verify(&authority, &authority.agent_id).unwrap();
    let (trust, _) = fixture().unwrap();
    verifier
        .verify_sender_process_binding(
            &authority,
            &authority.agent_id,
            &trust.local_lease_id,
            trust.local_lease_generation,
            trust.spawn_generation,
        )
        .unwrap();
    for (lease_id, local, spawn) in [
        (
            "wrong-local-lease",
            trust.local_lease_generation,
            trust.spawn_generation,
        ),
        (
            trust.local_lease_id.as_str(),
            trust.local_lease_generation + 1,
            trust.spawn_generation,
        ),
        (
            trust.local_lease_id.as_str(),
            trust.local_lease_generation,
            trust.spawn_generation + 1,
        ),
    ] {
        assert!(
            verifier
                .verify_sender_process_binding(
                    &authority,
                    &authority.agent_id,
                    lease_id,
                    local,
                    spawn,
                )
                .is_err()
        );
    }
    let mut changed = authority.clone();
    changed.owner_epoch += 1;
    assert!(verifier.verify(&changed, &changed.agent_id).is_err());
    verifier.verify(&authority, &authority.agent_id).unwrap();
    let clock = session.clock();
    drop(session);
    assert!(verifier.verify(&authority, &authority.agent_id).is_err());
    assert!(clock.now_unix_ms().is_err());
    tokio::time::sleep(Duration::from_millis(20)).await;
    peer.join().unwrap().unwrap();
}
// Opening both original durable owners performs synchronous filesystem I/O.
// Match the production multi-worker runtime so that initialization cannot
// starve the unchanged 100 ms Root feed past its 500 ms observation fence.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn both_original_frontiers_finish_before_new_head_is_published() {
    let (session, head, peer, key) = connected().await.unwrap();
    let (device, first, _device_dir) = owner(&session, key).unwrap();
    let (notes, second, _notes_dir) = owner(&session, key).unwrap();
    session
        .activate_final_use_owners(vec![device.clone(), notes.clone()])
        .await
        .unwrap();
    second.wait.store(true, Ordering::Release);
    head.store(2, Ordering::Release);
    tokio::time::timeout(Duration::from_secs(2), async {
        while !second.entered.load(Ordering::Acquire) {
            tokio::time::sleep(Duration::from_millis(2)).await;
        }
    })
    .await
    .unwrap();
    eprintln!(
        "test observed second frontier entry: boottime_ns={}",
        boottime_ns().unwrap()
    );
    let before = std::time::Instant::now();
    assert!(
        session
            .verifier()
            .verify(&session.authority(), &session.authority().agent_id)
            .is_err()
    );
    assert!(before.elapsed() < Duration::from_millis(30));
    assert_eq!(first.commits.load(Ordering::Acquire), 1);
    assert_eq!(second.commits.load(Ordering::Acquire), 0);
    second.wait.store(false, Ordering::Release);
    eprintln!(
        "test released second frontier: boottime_ns={}",
        boottime_ns().unwrap()
    );
    let current = tokio::time::timeout(Duration::from_millis(300), async {
        loop {
            if let Ok(current) = session.revocations() {
                break current;
            }
            tokio::time::sleep(Duration::from_millis(2)).await;
        }
    })
    .await
    .unwrap_or_else(|error| {
        panic!(
            "original observation did not resume: {error}; updater_finished={}, first_commits={}, second_commits={}, second_wait={}",
            session.worker.is_finished(),
            first.commits.load(Ordering::Acquire),
            second.commits.load(Ordering::Acquire),
            second.wait.load(Ordering::Acquire),
        )
    });
    assert_eq!(current.revision, 2);
    assert_eq!(device.revocation_head().unwrap(), current);
    assert_eq!(notes.revocation_head().unwrap(), current);
    assert_eq!(second.commits.load(Ordering::Acquire), 1);
    drop(session);
    tokio::time::sleep(Duration::from_millis(20)).await;
    peer.join().unwrap().unwrap();
}
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn uncertain_original_consumer_update_fences_even_with_fresh_root_responses() {
    let (session, head, peer, key) = connected().await.unwrap();
    let (device, first, _device_dir) = owner(&session, key).unwrap();
    let (notes, second, _notes_dir) = owner(&session, key).unwrap();
    session
        .activate_final_use_owners(vec![device, notes])
        .await
        .unwrap();
    second.fail.store(true, Ordering::Release);
    head.store(2, Ordering::Release);
    tokio::time::timeout(Duration::from_secs(2), async {
        while !second.entered.load(Ordering::Acquire) {
            tokio::time::sleep(Duration::from_millis(2)).await;
        }
    })
    .await
    .unwrap();
    tokio::time::sleep(Duration::from_millis(20)).await;
    assert_eq!(first.commits.load(Ordering::Acquire), 1);
    assert!(session.clock().now_unix_ms().is_err());
    assert!(
        session
            .verifier()
            .verify(&session.authority(), &session.authority().agent_id)
            .is_err()
    );
    assert!(session.activate_final_use_owners(Vec::new()).await.is_err());
    drop(session);
    tokio::time::sleep(Duration::from_millis(20)).await;
    peer.join().unwrap().unwrap();
}

#[path = "root_authority_resource_tests.rs"]
mod resources;

pub(crate) fn observation_worker(session: &AgentdRootAuthoritySession) -> tokio::task::AbortHandle {
    session.worker.abort_handle()
}

pub(crate) fn original_config(
    path: &std::path::Path,
    trust: &AgentdRootWriterTrust,
) -> Result<AgentdConfig, Box<dyn Error + Send + Sync>> {
    let fleet = HeptaFleetRoot::parse(path.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = path.join("workspace");
    std::fs::create_dir(&workspace)?;
    let record = registry.register(AgentManifest::new(
        trust.agent_id.clone(),
        WorkspaceBinding::new(workspace.clone(), &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    registry.compare_and_transition(&trust.agent_id, 0, AgentLifecycle::Starting)?;
    registry.compare_and_transition(&trust.agent_id, 1, AgentLifecycle::Failed)?;
    registry.compare_and_transition(&trust.agent_id, 2, AgentLifecycle::Starting)?;
    Ok(AgentdConfig::load(
        fleet.as_path().to_owned(),
        trust.agent_id.clone(),
        trust.spawn_generation,
        record.layout.home_root().to_owned(),
        record.layout.run_root().to_owned(),
        record.layout.home_root().to_owned(),
        workspace,
    )?)
}

#[path = "root_authority_file_custody_tests.rs"]
mod file_custody;

// A prior failed/cancelled refresh must not be misclassified as an intentional
// component shutdown merely because its worker has not returned yet.
pub(super) struct RefreshCompletion<'a> {
    failed: &'a AtomicBool,
    complete: bool,
}
impl<'a> RefreshCompletion<'a> {
    pub(super) fn new(failed: &'a AtomicBool) -> Self {
        Self {
            failed,
            complete: false,
        }
    }

    pub(super) fn complete(&mut self) {
        self.complete = true;
    }
}
impl Drop for RefreshCompletion<'_> {
    fn drop(&mut self) {
        if !self.complete {
            self.failed.store(true, Ordering::Release);
        }
    }
}

/// Acquire the completed refresh/consumer barrier and Drop under that permit.
/// The caller first finishes any retained task read under its original product
/// deadlines. This unchanged retirement budget covers the barrier, actual Drop
/// and worker completion; no synchronous task I/O runs inside its first poll.
/// This helper never refreshes or pre-aborts the worker.
pub(crate) async fn drop_original_production_after_idle(
    inputs: crate::AgentdRootProductionInputs,
    timeout: Duration,
) -> std::io::Result<()> {
    let live = Arc::clone(&inputs.session.live);
    let worker = inputs.session.worker.abort_handle();
    let phase = std::cell::Cell::new("original refresh barrier");
    let retirement_started = std::time::Instant::now();
    tokio::time::timeout(timeout, async {
        let _serial = live.serial.acquire().await.map_err(std::io::Error::other)?;
        let barrier_wait = retirement_started.elapsed();
        phase.set("original current observation");
        if live.refresh_failed.load(Ordering::Acquire) || worker.is_finished() {
            return Err(std::io::Error::other(
                "original Root observation worker failed or finished before deliberate Drop",
            ));
        }
        live.current().map_err(std::io::Error::other)?;
        // No task I/O remains under this permit. The same original worker and
        // current observation must still be valid immediately before Drop.
        if live.refresh_failed.load(Ordering::Acquire) || worker.is_finished() {
            return Err(std::io::Error::other(
                "original Root observation worker failed or finished before deliberate Drop",
            ));
        }
        phase.set("original session Drop");
        let drop_started = std::time::Instant::now();
        drop(inputs);
        phase.set("original worker completion");
        while !worker.is_finished() {
            tokio::task::yield_now().await;
        }
        eprintln!(
            "ROOT_SESSION_DIAGNOSTIC phase=retired barrier_wait_ms={} drop_join_ms={} total_ms={}",
            barrier_wait.as_millis(),
            drop_started.elapsed().as_millis(),
            retirement_started.elapsed().as_millis(),
        );
        Ok(())
    })
    .await
    .map_err(|_| {
        std::io::Error::new(
            std::io::ErrorKind::TimedOut,
            format!(
                "original Root deliberate Drop budget elapsed during {} after {}ms",
                phase.get(),
                retirement_started.elapsed().as_millis(),
            ),
        )
    })?
}

#[cfg(test)]
impl AgentdRootAuthoritySession {
    /// Wait only for the original feed and consumer barrier to observe one
    /// same-epoch revocation. This never refreshes, updates or grants authority.
    pub(crate) async fn component_wait_for_original_revocations(
        &self,
        consumers: [&FinalUseAuthority; 2],
        expected: &FinalUseRevocations,
        timeout: Duration,
    ) -> std::io::Result<()> {
        tokio::time::timeout(timeout, async {
            loop {
                let serial = self
                    .live
                    .serial
                    .acquire()
                    .await
                    .map_err(std::io::Error::other)?;
                if self.live.refresh_failed.load(Ordering::Acquire) || self.worker.is_finished() {
                    return Err(std::io::Error::other(
                        "original Root observation worker failed or finished",
                    ));
                }
                let device = consumers[0]
                    .revocation_head()
                    .map_err(std::io::Error::other)?;
                let notes = consumers[1]
                    .revocation_head()
                    .map_err(std::io::Error::other)?;
                let actual = self.revocations().map_err(std::io::Error::other)?;
                if device != actual || notes != actual {
                    return Err(std::io::Error::other(
                        "original Root consumer barrier did not complete one exact head",
                    ));
                }
                if &actual == expected {
                    return Ok(());
                }
                if actual.authority_epoch != expected.authority_epoch
                    || actual.revision >= expected.revision
                    || !expected
                        .revoked_grant_ids
                        .is_superset(&actual.revoked_grant_ids)
                {
                    return Err(std::io::Error::other(
                        "original Root revocation head cannot advance to the expected head",
                    ));
                }
                drop(serial);
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await
        .map_err(|_| {
            std::io::Error::new(
                std::io::ErrorKind::TimedOut,
                "original Root revocation feed did not reach the expected head",
            )
        })?
    }
}
