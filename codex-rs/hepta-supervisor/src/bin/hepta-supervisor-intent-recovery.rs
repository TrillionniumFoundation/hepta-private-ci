use std::ffi::OsString;
use std::io::Read;
use std::path::PathBuf;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_supervisor::ProductionRecoveryDecision;
use codex_hepta_supervisor::RecoveryDiagnosticContext;
use codex_hepta_supervisor::SignedIntentStatus;
use codex_hepta_supervisor::SupervisordClient;
use codex_hepta_supervisor::SupervisordControlFence;
use codex_hepta_supervisor::diagnose_recovery;
use codex_hepta_supervisor::read_signed_intent;
use serde::Deserialize;

const MAX_SIGNED_REQUEST_BYTES: u64 = 65_536;

const USAGE: &str = "usage: hepta-supervisor-intent-recovery inspect <run-root>\n\
    hepta-supervisor-intent-recovery abort <run-root> <intent-sha256>\n\
    hepta-supervisor-intent-recovery diagnose <run-root> [--live-process-present] \
    [--observed-release RELEASE] [--authority-epoch N] [--admission-frontier-sha256 SHA256]\n\
    hepta-supervisor-intent-recovery resolve-signed --socket ABSOLUTE_SOCKET --request ABSOLUTE_JSON";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SignedRecoveryRequest {
    fence: SupervisordControlFence,
    decision: ProductionRecoveryDecision,
}

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let command = args
        .next()
        .and_then(|value| value.into_string().ok())
        .context(USAGE)?;
    if command == "resolve-signed" {
        return resolve_signed(args);
    }
    let run_root = PathBuf::from(args.next().context(USAGE)?);

    match command.as_str() {
        "inspect" => {
            if args.next().is_some() {
                bail!("inspect accepts only <run-root>");
            }
            let intent = read_signed_intent(&run_root)?
                .context("no signed supervisor intent exists at this run root")?;
            println!("{}", serde_json::to_string_pretty(&intent)?);
        }
        "abort" => {
            let expected_digest = args
                .next()
                .and_then(|value| value.into_string().ok())
                .context("abort requires the exact intent-sha256 shown by inspect")?;
            if args.next().is_some() {
                bail!("abort accepts <run-root> <intent-sha256>");
            }
            let intent = read_signed_intent(&run_root)?
                .context("no signed supervisor intent exists at this run root")?;
            if !matches!(
                intent.status,
                SignedIntentStatus::Prepared
                    | SignedIntentStatus::Queued
                    | SignedIntentStatus::RecoveryRequired
            ) {
                bail!(
                    "signed supervisor intent is already terminal: {:?}",
                    intent.status
                );
            }
            if intent.intent_sha256.as_str() != expected_digest {
                bail!("intent digest changed; inspect again before issuing an abort directive");
            }
            bail!(
                "digest-only abort cannot resolve a signed supervisor intent; an independently signed production recovery decision is required"
            );
        }
        "diagnose" => {
            let diagnostic = diagnose_recovery(&run_root, &diagnostic_context(args)?);
            println!("{}", serde_json::to_string_pretty(&diagnostic)?);
            if diagnostic.recovery_required {
                std::process::exit(2);
            }
        }
        _ => bail!(
            "unknown command {command:?}; expected inspect, abort, diagnose or resolve-signed"
        ),
    }
    Ok(())
}

fn resolve_signed(mut args: impl Iterator<Item = OsString>) -> Result<()> {
    let mut socket = None;
    let mut request_path = None;
    while let Some(flag) = args.next() {
        let value = args.next().context("every option requires a value")?;
        match flag.to_str() {
            Some("--socket") if socket.is_none() => socket = Some(PathBuf::from(value)),
            Some("--request") if request_path.is_none() => {
                request_path = Some(PathBuf::from(value));
            }
            _ => bail!("{USAGE}"),
        }
    }
    let socket = socket.context("resolve-signed requires --socket")?;
    let request_path = request_path.context("resolve-signed requires --request")?;
    if !socket.is_absolute() || !request_path.is_absolute() {
        bail!("socket and request paths must be absolute");
    }
    let metadata = std::fs::symlink_metadata(&request_path)?;
    if !metadata.file_type().is_file()
        || metadata.file_type().is_symlink()
        || metadata.len() > MAX_SIGNED_REQUEST_BYTES
    {
        bail!("signed recovery request must be a bounded regular non-symlink file");
    }
    let mut options = std::fs::OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    let file = options.open(&request_path)?;
    let opened = file.metadata()?;
    if !opened.file_type().is_file() || opened.len() > MAX_SIGNED_REQUEST_BYTES {
        bail!("opened signed recovery request is not a bounded regular file");
    }
    let mut bytes = Vec::new();
    file.take(MAX_SIGNED_REQUEST_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_SIGNED_REQUEST_BYTES {
        bail!("signed recovery request exceeds its bound");
    }
    let request: SignedRecoveryRequest =
        serde_json::from_slice(&bytes).context("decode signed recovery request")?;
    let client = SupervisordClient::new(socket)?;
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    // Preserve the existing RPC deadline, verifier, owner lock and error outcome.
    // This adapter neither signs nor retries or writes a local recovery directive.
    let state =
        runtime.block_on(client.resolve_production_recovery(request.fence, request.decision))?;
    println!("{}", serde_json::to_string_pretty(&state)?);
    Ok(())
}

fn diagnostic_context(
    mut args: impl Iterator<Item = OsString>,
) -> Result<RecoveryDiagnosticContext> {
    let mut context = RecoveryDiagnosticContext::default();
    while let Some(flag) = args.next() {
        match flag.to_str() {
            Some("--live-process-present") if !context.live_process_present => {
                context.live_process_present = true;
            }
            Some("--observed-release") if context.observed_release.is_none() => {
                context.observed_release = Some(next_utf8(&mut args, "observed release")?);
            }
            Some("--authority-epoch") if context.current_authority_epoch.is_none() => {
                context.current_authority_epoch = Some(
                    next_utf8(&mut args, "authority epoch")?
                        .parse()
                        .context("invalid authority epoch")?,
                );
            }
            Some("--admission-frontier-sha256")
                if context.current_admission_frontier_sha256.is_none() =>
            {
                context.current_admission_frontier_sha256 = Some(
                    Sha256Digest::parse(next_utf8(&mut args, "admission frontier")?)
                        .map_err(|error| anyhow::anyhow!(error))?,
                );
            }
            _ => bail!("{USAGE}"),
        }
    }
    Ok(context)
}

fn next_utf8(args: &mut impl Iterator<Item = OsString>, label: &str) -> Result<String> {
    args.next()
        .with_context(|| format!("missing {label}"))?
        .into_string()
        .map_err(|_| anyhow::anyhow!("{label} is not UTF-8"))
}
