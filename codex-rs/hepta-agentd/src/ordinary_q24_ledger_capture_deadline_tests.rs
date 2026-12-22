//! Two independent real boundary regressions. The first runs the original A
//! product path after its ready request has expired. The second registers real
//! Root/UID60001/Cell/Ledger inputs and exercises the actual expired capture.

use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;
use std::os::unix::net::UnixDatagram;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;

use super::fixture::OrdinaryAPlan;
use super::root::write_json;
use crate::authority_host_service::generation_initial::historical_source_pin::ledger::RegisteredOriginalLedgerCaptureV1;
use crate::ordinary_q24_process_child_tests::OriginalChild;
use crate::ordinary_q24_process_child_tests::OriginalChildDescriptors;

const CONSUMER: &str = "neuron_generation_current::initial_root_tests::ordinary::ledger_capture_deadline::original_deadline_consumer_child";
const COLD: &str = "neuron_generation_current::initial_root_tests::ordinary::ledger_capture_deadline::original_deadline_refusal_reopen_child";
const READY: &[u8] = b"ORIGINAL_FIVE_LANES_READY";
const STOP: &[u8] = b"ORIGINAL_DEADLINE_OBSERVED";
const CLOSED: &[u8] = b"ORIGINAL_EXPIRED_CONSUMER_CLOSED";

#[test]
#[ignore = "actual UID0/protected Root bind and both production binaries"]
fn ordinary_a_captures_after_original_ready_deadline() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    let retained = super::run_original_a_with_before_task(
        &runtime,
        /*independent business value*/ 2_i64 << 32,
        |running| {
            let observed_ready = Instant::now();
            let after_all_original_ready_requests = observed_ready
                .checked_add(Duration::from_millis(500))
                .ok_or_else(|| anyhow::anyhow!("original readiness end overflow"))?;
            assert!(after_all_original_ready_requests < running.end);
            std::thread::sleep(
                after_all_original_ready_requests.saturating_duration_since(Instant::now()),
            );
            assert!(Instant::now() >= after_all_original_ready_requests);
            running.require_live()?;
            write_json(
                &running
                    .plan
                    .protected
                    .path()
                    .join("original-ready-boundary.json"),
                &serde_json::json!({
                    "complete_original_ready_observed_before_wait": true,
                    "elapsed_after_ready_micros": observed_ready.elapsed().as_micros(),
                    "unchanged_ready_budget_ms": 500,
                    "original_session_still_live": true,
                    "business_2s_budget_unchanged": true
                }),
            )
        },
    )?;
    // The unmodified original completion, independent Observer, process exit,
    // Source readback and archive assertions must all succeed after this wait.
    retained.archive_phase()
}

fn receive(socket: &UnixDatagram, expected: &[u8]) -> io::Result<()> {
    socket.set_read_timeout(Some(super::super::LIFETIME))?;
    let mut buffer = [0_u8; 64];
    let length = socket.recv(&mut buffer)?;
    assert_eq!(&buffer[..length], expected);
    Ok(())
}

fn send(socket: &UnixDatagram, expected: &[u8]) -> io::Result<()> {
    assert_eq!(socket.send(expected)?, expected.len());
    Ok(())
}

fn declare_short_original_component_session(plan: &OrdinaryAPlan) -> anyhow::Result<()> {
    let mut config: crate::HostAuthorityServiceConfig =
        serde_json::from_slice(&std::fs::read(&plan.root.service)?)?;
    assert_eq!(config.timeout_ms, 500);
    assert_eq!(config.lifetime_ms, super::root::LIFETIME_MS);
    // This independent negative fixture declares the existing Root component
    // lifetime before opening its service or registering any Initial input.
    // Neither the original A fixture nor an existing session is modified.
    config.lifetime_ms = super::super::LIFETIME.as_millis().try_into()?;
    assert_eq!(config.lifetime_ms, 15_000);
    let mut original = OpenOptions::new()
        .write(true)
        .truncate(true)
        .open(&plan.root.service)?;
    original.write_all(&serde_json::to_vec(&config)?)?;
    original.sync_all()?;
    File::open(plan.protected.path())?.sync_all()?;
    Ok(())
}

#[test]
#[ignore = "actual UID0/protected Root bind, UID60001 and original five-lane consumers"]
fn original_session_expiry_rejects_ledger_capture_and_keeps_refusal_armed() -> anyhow::Result<()> {
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()?;
    let plan = OrdinaryAPlan::prepare(&runtime)?;
    declare_short_original_component_session(&plan)?;
    let original_completion_end = Instant::now() + Duration::from_secs(60);
    let (offer, receive_fd) = UnixDatagram::pair()?;
    let executable = File::open(std::env::current_exe()?)?;
    let mut command = Command::new("/usr/bin/setpriv");
    command
        .args([
            "--reuid=60001",
            "--regid=60001",
            "--clear-groups",
            "--no-new-privs",
            "--inh-caps=-all",
            "--ambient-caps=-all",
            "--bounding-set=-all",
        ])
        .arg(format!("/proc/self/fd/{}", executable.as_raw_fd()))
        .args([
            "--exact",
            CONSUMER,
            "--ignored",
            "--nocapture",
            "--test-threads=1",
        ])
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .env(
            "HEPTA_LEDGER_DEADLINE_CHILD_FD",
            receive_fd.as_raw_fd().to_string(),
        )
        .env(
            "HEPTA_LEDGER_DEADLINE_ROOT_PID",
            std::process::id().to_string(),
        )
        .env("HEPTA_LEDGER_DEADLINE_ROOT_STATE", &plan.root.current)
        .env(
            "HEPTA_LEDGER_DEADLINE_DEPLOYMENT_FD",
            plan.sealed.as_raw_fd().to_string(),
        )
        .current_dir("/");
    let consumer = OriginalChild::spawn(
        &mut command,
        OriginalChildDescriptors {
            inherited: vec![
                receive_fd.as_raw_fd(),
                executable.as_raw_fd(),
                plan.sealed.as_raw_fd(),
            ],
            own_pidfd_slot: None,
        },
    )?;
    drop((receive_fd, executable));
    let credential_end = Instant::now() + Duration::from_secs(2);
    while crate::authority_host_runtime::verify_process_credentials(
        consumer.lifetime().pid,
        60001,
        60001,
    )
    .is_err()
    {
        consumer.require_live()?;
        assert!(Instant::now() < credential_end);
        std::thread::sleep(Duration::from_millis(5));
    }
    let registration = crate::HostAuthorityRegistration {
        schema_version: 1,
        peer_pid: consumer.lifetime().pid,
        boot_id: consumer.lifetime().boot_id.clone(),
        process_start_ticks: consumer.lifetime().start_ticks,
        registered_identity: plan.registered.clone(),
        checkpoint_owner_agent_id: plan.identity.agent_id.clone(),
        publisher_epoch: 1,
    };
    write_json(&plan.root.registration, &registration)?;
    let prepared = runtime.block_on(
        crate::PreparedHostAuthoritySession::prepare_fresh_from_registered(
            &plan.root.service,
            &plan.root.registration,
            consumer.original_pidfd()?,
        ),
    )?;
    let (mut prepared, local) = prepared.handoff_fresh_agent_filesystem()?;
    let sealed = prepared.seal_bootstrap(&local)?;
    let files = crate::RootGenerationInitialDeploymentFilesV1::open_original_initial_deployment(
        &plan.root.initial,
    )?;
    prepared.require_original_historical_deployment(&files)?;
    let (_initial_capability, _initial_offer) =
        prepared.enable_generation_initial(plan.deployment.clone())?;
    prepared.enable_initial_source_capture_from_deployment(&plan.root.source)?;
    let root_pin = super::super::support::pidfd(std::process::id())?;
    let ready_socket = offer.try_clone()?;
    let proof = prepared.exercise_original_ledger_expiry_for_test(
        files,
        move || {
            crate::send_root_production_handoff(
                ready_socket,
                &sealed,
                &root_pin,
                super::super::TIMEOUT,
            )
            .map_err(io::Error::other)
        },
        || receive(&offer, READY),
        || {
            send(&offer, STOP)?;
            receive(&offer, CLOSED)
        },
        &plan.root.current,
    )?;
    let consumer = consumer.wait_success_until(original_completion_end)?;
    consumer.require_dead()?;
    let consumer_logs = plan.protected.path().join("expiry-consumer");
    std::fs::create_dir(&consumer_logs)?;
    super::super::owned_mode(&consumer_logs, 0, 0, 0o700)?;
    consumer.archive_original_logs(&consumer_logs)?;
    assert!(
        std::fs::read_to_string(consumer_logs.join("stdout.log"))?
            .contains("ORIGINAL_LEDGER_EXPIRY_ACTUAL_UID60001_CONSUMER_CLOSED")
    );
    write_json(
        &plan
            .protected
            .path()
            .join("actual-expired-ledger-capture.json"),
        &proof,
    )?;
    let target = plan
        .protected
        .path()
        .join("original-expired-ledger-target.json");
    write_json(&target, &plan.deployment.target)?;
    let mut cold = Command::new(std::env::current_exe()?);
    cold.args([
        "--exact",
        COLD,
        "--ignored",
        "--nocapture",
        "--test-threads=1",
    ])
    .env("HEPTA_LEDGER_DEADLINE_ROOT_STATE", &plan.root.current)
    .env("HEPTA_LEDGER_DEADLINE_ORIGINAL_TARGET", &target)
    .env(
        "HEPTA_LEDGER_DEADLINE_PARENT_PID",
        std::process::id().to_string(),
    );
    let cold = OriginalChild::spawn(&mut cold, OriginalChildDescriptors::default())?
        .wait_success_until(original_completion_end)?;
    cold.require_dead()?;
    let cold_logs = plan.protected.path().join("expiry-cold-reopen");
    std::fs::create_dir(&cold_logs)?;
    super::super::owned_mode(&cold_logs, 0, 0, 0o700)?;
    cold.archive_original_logs(&cold_logs)?;
    assert!(
        std::fs::read_to_string(cold_logs.join("stdout.log"))?
            .contains("ORIGINAL_LEDGER_EXPIRY_COLD_REOPEN_ASSERTIONS_PASSED")
    );
    RegisteredOriginalLedgerCaptureV1::assert_expired_refusal_after_new_process_open_for_test(
        &plan.root.current,
        &plan.deployment.target,
    )?;
    eprintln!(
        "ORIGINAL_LEDGER_EXPIRY_EVIDENCE={}",
        plan.protected.path().display()
    );
    let _ = plan.protected.keep();
    let _ = plan.runtime.keep();
    Ok(())
}

#[test]
#[ignore = "private actual UID60001 child of the original Ledger expiry test"]
fn original_deadline_consumer_child() -> anyhow::Result<()> {
    crate::authority_host_runtime::verify_process_credentials(std::process::id(), 60001, 60001)?;
    // SAFETY: only this private child; the existing component ceiling is sixty seconds.
    unsafe { libc::alarm(60) };
    let descriptor: i32 = std::env::var("HEPTA_LEDGER_DEADLINE_CHILD_FD")?.parse()?;
    let root_pid: u32 = std::env::var("HEPTA_LEDGER_DEADLINE_ROOT_PID")?.parse()?;
    assert!(descriptor >= 3 && root_pid != std::process::id());
    let state = PathBuf::from(
        std::env::var_os("HEPTA_LEDGER_DEADLINE_ROOT_STATE")
            .ok_or_else(|| anyhow::anyhow!("original Root state missing"))?,
    );
    assert_eq!(
        std::fs::read_dir(&state).unwrap_err().kind(),
        io::ErrorKind::PermissionDenied
    );
    // SAFETY: the original parent transfers this one unique inherited descriptor.
    let socket = unsafe { UnixDatagram::from_raw_fd(descriptor) };
    let (mut sealed, root_pin) =
        crate::receive_root_production_handoff(socket.try_clone()?, super::super::LIFETIME)?;
    let mut bytes = Vec::new();
    sealed.rewind()?;
    sealed.read_to_end(&mut bytes)?;
    let bootstrap: crate::HostAuthorityPublicBootstrapV1 = serde_json::from_slice(&bytes)?;
    assert_eq!(
        (
            bootstrap.root.pid,
            bootstrap.root.uid,
            bootstrap.consumer.uid
        ),
        (root_pid, 0, 60001)
    );
    let identity = bootstrap.registered_identity.identity()?;
    sealed.rewind()?;
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()?
        .block_on(async {
            let production = crate::receive_root_production_inputs(
                sealed,
                root_pin,
                &identity,
                super::super::TIMEOUT,
                super::super::LIFETIME,
            )
            .await?;
            let deployment_fd: i32 =
                std::env::var("HEPTA_LEDGER_DEADLINE_DEPLOYMENT_FD")?.parse()?;
            assert!(deployment_fd >= 3 && deployment_fd != descriptor);
            // SAFETY: the parent transfers this exact original sealed, read-only
            // deployment descriptor to this one private UID60001 child.
            let deployment = unsafe { File::from_raw_fd(deployment_fd) };
            let now = production
                .session
                .clock()
                .now_unix_ms()
                .map_err(|error| anyhow::anyhow!("original Root clock: {error}"))?;
            let original_inputs =
                crate::AgentdProductionLaunch::open_original_inputs_for_deadline_test(
                    deployment, &identity, now,
                )?;
            send(&socket, READY)?;
            receive(&socket, STOP)?;
            // The same original session has expired. Drop cannot issue a fresh
            // permission or clear the Root's independent Armed refusal.
            drop((original_inputs, production));
            send(&socket, CLOSED)?;
            Ok::<(), anyhow::Error>(())
        })?;
    println!("ORIGINAL_LEDGER_EXPIRY_ACTUAL_UID60001_CONSUMER_CLOSED");
    Ok(())
}

#[test]
#[ignore = "private separate Root process for persistent expiry refusal readback"]
fn original_deadline_refusal_reopen_child() -> anyhow::Result<()> {
    let parent: u32 = std::env::var("HEPTA_LEDGER_DEADLINE_PARENT_PID")?.parse()?;
    assert_ne!(parent, std::process::id());
    let root = PathBuf::from(
        std::env::var_os("HEPTA_LEDGER_DEADLINE_ROOT_STATE")
            .ok_or_else(|| anyhow::anyhow!("original Root state missing"))?,
    );
    let target = PathBuf::from(
        std::env::var_os("HEPTA_LEDGER_DEADLINE_ORIGINAL_TARGET")
            .ok_or_else(|| anyhow::anyhow!("original target missing"))?,
    );
    let target = serde_json::from_slice(&std::fs::read(target)?)?;
    RegisteredOriginalLedgerCaptureV1::assert_expired_refusal_after_new_process_open_for_test(
        Path::new(&root),
        &target,
    )?;
    println!("ORIGINAL_LEDGER_EXPIRY_COLD_REOPEN_ASSERTIONS_PASSED");
    Ok(())
}
