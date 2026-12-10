use std::ffi::OsString;
use std::path::PathBuf;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_supervisor::RecoveryDiagnosticContext;
use codex_hepta_supervisor::SignedIntentRecoveryDirective;
use codex_hepta_supervisor::SignedIntentStatus;
use codex_hepta_supervisor::diagnose_recovery;
use codex_hepta_supervisor::read_signed_intent;
use codex_hepta_supervisor::write_signed_intent_recovery_directive;

const USAGE: &str = "usage: hepta-supervisor-intent-recovery inspect <run-root>\n\
    hepta-supervisor-intent-recovery abort <run-root> <intent-sha256>\n\
    hepta-supervisor-intent-recovery diagnose <run-root> [--live-process-present] \
    [--observed-release RELEASE] [--authority-epoch N] [--admission-frontier-sha256 SHA256]";

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let command = args
        .next()
        .and_then(|value| value.into_string().ok())
        .context(USAGE)?;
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
            let directive = SignedIntentRecoveryDirective::abort(intent.intent_sha256)?;
            write_signed_intent_recovery_directive(&run_root, &directive)?;
            println!("{}", serde_json::to_string_pretty(&directive)?);
        }
        "diagnose" => {
            let diagnostic = diagnose_recovery(&run_root, &diagnostic_context(args)?);
            println!("{}", serde_json::to_string_pretty(&diagnostic)?);
            if diagnostic.recovery_required {
                std::process::exit(2);
            }
        }
        _ => bail!("unknown command {command:?}; expected inspect, abort or diagnose"),
    }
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
                        .map_err(|error| anyhow::anyhow!(error.to_string()))?,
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
