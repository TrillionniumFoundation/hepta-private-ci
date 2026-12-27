//! Local journal microprofile for the current owner-bound abort handshake.
//! All request and owner identities are synthetic; no provider is contacted.

use std::error::Error;
use std::fs;
use std::hint::black_box;
use std::path::PathBuf;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use serde_json::json;

const DEFAULT_SAMPLES: usize = 200;
const MAX_SAMPLES: usize = 512;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

fn main() -> Result<()> {
    let samples = parse_samples()?;
    let mut directory = ProfileDirectory::create()?;
    let path = directory.path.join("control.journal");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ samples + 16)?;

    let mut reserve_us = Vec::with_capacity(samples);
    let mut owner_bind_us = Vec::with_capacity(samples);
    let mut dispatch_us = Vec::with_capacity(samples);
    let mut abort_prepare_us = Vec::with_capacity(samples);
    let mut abort_confirm_us = Vec::with_capacity(samples);

    for index in 0..samples {
        let request_id = format!("profile.request.{index}");
        let owner_run_id = format!("profile.run.{index}");
        let digest = format!("{:064x}", index + 1);
        let binding = NativeOwnerBinding {
            run_id: owner_run_id,
            generation: 1,
            expected_revision: 2,
            request_digest: digest.clone(),
            context_digest: "7".repeat(/*n*/ 64),
            compilation_receipt_digest: "8".repeat(/*n*/ 64),
        };

        let started = Instant::now();
        let reserved = control.reserve_native(
            NativeRequest {
                request_id: request_id.clone(),
                principal_id: "profile.principal".to_string(),
                worker_generation: 1,
                model: "profile-model".to_string(),
                payload_digest: digest.clone(),
            },
            /*maximum_in_flight*/ 1,
        )?;
        black_box(&reserved);
        reserve_us.push(elapsed_us(started));

        let started = Instant::now();
        let bound = control.bind_native_owner(&request_id, binding.clone())?;
        black_box(&bound);
        owner_bind_us.push(elapsed_us(started));

        let started = Instant::now();
        let (dispatched, token) = control.dispatch_native_with_pre_effect_abort(
            &request_id,
            NativeDispatch {
                thread_id: format!("profile.thread.{index}"),
                model_provider: "profile-provider".to_string(),
                context_digest: digest.clone(),
                owner_context_digest: Some("c".repeat(/*n*/ 64)),
                codex_payload_digest: Some("e".repeat(/*n*/ 64)),
                codex_request_digest: Some(digest),
                app_server_version: Some("1.2.3".to_string()),
                protocol_id: Some("codex.app-server.v2".to_string()),
                codex_source_admission_digest: Some("f".repeat(/*n*/ 64)),
                codex_home_digest: Some("1".repeat(/*n*/ 64)),
                codex_connection_id: Some(7),
                codex_session_id: Some(format!("profile.session.{index}")),
                codex_deadline_ms: Some(10_000),
                codex_authority_epoch: Some(9),
                codex_revocation_revision: Some(3),
                codex_revocation_head_sha256: Some("3".repeat(/*n*/ 64)),
                codex_authority_witness_sha256: Some("2".repeat(/*n*/ 64)),
            },
        )?;
        black_box(&dispatched);
        dispatch_us.push(elapsed_us(started));

        let reason = "repository microprofile pre-effect abort".to_string();
        let started = Instant::now();
        let pending = control.abort_native_before_effect(token, reason.clone())?;
        black_box(&pending);
        abort_prepare_us.push(elapsed_us(started));
        if pending.state != NativeReservationState::AbortPendingOwner {
            return Err("owner-bound abort did not retain capacity pending acknowledgement".into());
        }

        // This example supplies a synthetic negative acknowledgement directly
        // to the trusted local journal port. It does not authenticate Agentd.
        let owner_revision = binding
            .expected_revision
            .checked_add(/*rhs*/ 1)
            .ok_or("synthetic owner revision overflow")?;
        let started = Instant::now();
        let confirmed =
            control.acknowledge_native_owner_abort(&request_id, binding, reason, owner_revision)?;
        black_box(&confirmed);
        abort_confirm_us.push(elapsed_us(started));
        if confirmed.state != NativeReservationState::Released {
            return Err("synthetic owner acknowledgement did not release capacity".into());
        }
    }

    drop(control);
    let journal_bytes = fs::metadata(&path)?.len();
    let output = json!({
        "schema": "hepta.runtime-codex.repository-microprofile.v2",
        "schemaVersion": 2,
        "module": "runtime.codex",
        "samples": samples,
        "maximumInFlight": 1,
        "host": {
            "os": std::env::consts::OS,
            "arch": std::env::consts::ARCH,
            "peakRssKiB": peak_rss_kib(),
        },
        "journalBytes": journal_bytes,
        "journalBytesPerSample": journal_bytes as f64 / samples as f64,
        "latencyMicros": {
            "reserve": summary(&mut reserve_us),
            "ownerBindFsync": summary(&mut owner_bind_us),
            "dispatchFsync": summary(&mut dispatch_us),
            "abortPendingFsync": summary(&mut abort_prepare_us),
            "abortConfirmFsync": summary(&mut abort_confirm_us),
        },
        "claimBoundary": {
            "repositoryMicroprofileOnly": true,
            "realProvider": false,
            "syntheticOwnerAcknowledgement": true,
            "authenticatedAgentd": false,
            "targetHostAccepted": false,
            "productionSlo": false,
        }
    });
    directory.remove()?;
    println!("{}", serde_json::to_string_pretty(&output)?);
    Ok(())
}

fn parse_samples() -> Result<usize> {
    let mut args = std::env::args().skip(1);
    let Some(flag) = args.next() else {
        return Ok(DEFAULT_SAMPLES);
    };
    if flag != "--samples" {
        return Err(format!("unknown argument: {flag}").into());
    }
    let value: usize = args.next().ok_or("--samples requires a value")?.parse()?;
    if args.next().is_some() || !(1..=MAX_SAMPLES).contains(&value) {
        return Err(format!("samples must be 1..={MAX_SAMPLES}").into());
    }
    Ok(value)
}

fn elapsed_us(started: Instant) -> u64 {
    u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX)
}

fn summary(values: &mut [u64]) -> serde_json::Value {
    values.sort_unstable();
    json!({
        "minimum": values[0],
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "p99": percentile(values, 99),
        "maximum": values[values.len() - 1],
    })
}

fn percentile(values: &[u64], percentile: usize) -> u64 {
    let rank = values.len().saturating_mul(percentile).saturating_add(99) / 100;
    values[rank.saturating_sub(1).min(values.len() - 1)]
}

#[cfg(target_os = "linux")]
fn peak_rss_kib() -> Option<u64> {
    let status = fs::read_to_string("/proc/self/status").ok()?;
    status.lines().find_map(|line| {
        let value = line.strip_prefix("VmHWM:")?.trim();
        value.split_whitespace().next()?.parse().ok()
    })
}

#[cfg(not(target_os = "linux"))]
fn peak_rss_kib() -> Option<u64> {
    None
}

struct ProfileDirectory {
    path: PathBuf,
    cleanup_required: bool,
}

impl ProfileDirectory {
    fn create() -> Result<Self> {
        let nonce = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let path = std::env::temp_dir().canonicalize()?.join(format!(
            "runtime-codex-microprofile-{}-{nonce}",
            std::process::id()
        ));
        let mut builder = fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(/*mode*/ 0o700);
        }
        // Creation is exclusive: never reuse a pre-existing profile directory.
        builder.create(&path)?;
        Ok(Self {
            path,
            cleanup_required: true,
        })
    }

    fn remove(&mut self) -> std::io::Result<()> {
        fs::remove_dir_all(&self.path)?;
        self.cleanup_required = false;
        Ok(())
    }
}

impl Drop for ProfileDirectory {
    fn drop(&mut self) {
        if self.cleanup_required {
            let _ = self.remove();
        }
    }
}
