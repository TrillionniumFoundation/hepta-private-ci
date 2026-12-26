//! Explicit Agentd-owned product caller for `browser.servo`.
//!
//! This host deliberately has no Browser listener. Its default one-shot mode
//! opens the real
//! persistent final-use authority, verifies the selected Browser service and
//! Servo worker artifacts, starts the private Browser child, performs one
//! bounded module-port call, and reports its original result. Normal process
//! exit then waits for the original service child and reader to settle. Unknown
//! exit may retain this host indefinitely; that cleanup wait does not extend a
//! business call's budget or establish success. Explicit --stream mode retains
//! that same port across bounded calls and requires a trusted live revocation
//! feed. A port error ends the stream without replacing the original child.

use std::collections::BTreeSet;
use std::io::BufReader;
use std::io::BufWriter;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::ExitCode;

use codex_hepta_agentd::BrowserFinalUseInvocation;
#[cfg(any(unix, windows))]
use codex_hepta_agentd::BrowserRevocationFeed;
use codex_hepta_agentd::BrowserServoCall;
use codex_hepta_agentd::BrowserServoMethod;
use codex_hepta_agentd::BrowserServoPort;
use codex_hepta_agentd::BrowserServoProcessConfig;
use codex_hepta_agentd::ChildBrowserTransport;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use serde::Deserialize;
use serde_json::Value;

#[path = "../browser_servo_product_stream.rs"]
mod product_stream;

const MAX_HOST_CONFIG_BYTES: u64 = 65_536;
const MAX_CALL_BYTES: u64 = 65_536;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HostConfig {
    signer_id: String,
    verifying_key: [u8; 32],
    authority_state_dir: PathBuf,
    authority_epoch: u64,
    revocation_revision: u64,
    revoked_grant_ids: BTreeSet<String>,
    revocation_feed_path: Option<PathBuf>,
    node_path: PathBuf,
    service_path: PathBuf,
    service_sha256: String,
    worker_path: PathBuf,
    worker_sha256: String,
    profile_root: PathBuf,
    journal_path: PathBuf,
    bwrap_path: PathBuf,
    driver_timeout_ms: u64,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
enum HostMethod {
    OpenProfile,
    AdmitEffectGrant,
    ObservePage,
    NavigateOrAct,
    ReconcileOperation,
    ReconcilePersistedOperation,
    CloseProfile,
}

impl HostMethod {
    fn module_method(self) -> BrowserServoMethod {
        match self {
            Self::OpenProfile => BrowserServoMethod::OpenProfile,
            Self::AdmitEffectGrant => BrowserServoMethod::AdmitEffectGrant,
            Self::ObservePage => BrowserServoMethod::ObservePage,
            Self::NavigateOrAct => BrowserServoMethod::NavigateOrAct,
            Self::ReconcileOperation => BrowserServoMethod::ReconcileOperation,
            Self::ReconcilePersistedOperation => BrowserServoMethod::ReconcilePersistedOperation,
            Self::CloseProfile => BrowserServoMethod::CloseProfile,
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HostCall {
    method: HostMethod,
    input: Value,
    signed_grant: Option<SignedFinalUseGrant>,
    binding: Option<FinalUseBinding>,
}

fn main() -> ExitCode {
    // Preserve the original call and output before the independent exit wait.
    // A non-panicking stderr write also keeps custody when diagnostics fail.
    let outcome = std::panic::catch_unwind(run);
    if let Ok(Err(error)) = &outcome {
        let _ = writeln!(std::io::stderr().lock(), "Error: {error:?}");
    }
    // run has returned or unwound, so every successfully constructed port has
    // dropped its input and receiver. Partial setup is retained by the registry.
    ChildBrowserTransport::finish_process_shutdown();
    match outcome {
        Ok(Ok(())) => ExitCode::SUCCESS,
        Ok(Err(_)) => ExitCode::FAILURE,
        Err(panic) => std::panic::resume_unwind(panic),
    }
}

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let usage = "usage: hepta-agentd-browser [--stream] HOST_CONFIG.json";
    let first = args.next().ok_or(usage)?;
    let stream = first == "--stream";
    let config_path = if stream {
        args.next().ok_or(usage)?
    } else {
        first
    };
    if args.next().is_some() {
        return Err(usage.into());
    }
    let config: HostConfig = serde_json::from_slice(&bounded_file(
        PathBuf::from(config_path),
        MAX_HOST_CONFIG_BYTES,
    )?)?;
    if stream && config.revocation_feed_path.is_none() {
        return Err("--stream requires revocation_feed_path in the trusted host config".into());
    }
    #[cfg(not(any(unix, windows)))]
    if config.revocation_feed_path.is_some() {
        return Err("live Browser revocation feeds require Unix or Windows".into());
    }
    let single_call: Option<HostCall> = if stream {
        None
    } else {
        Some(serde_json::from_slice(&bounded_stdin(MAX_CALL_BYTES)?)?)
    };

    let authority = FinalUseAuthority::open_state_dir(
        &config.authority_state_dir,
        config.signer_id,
        config.verifying_key,
        FinalUseRevocations {
            authority_epoch: config.authority_epoch,
            revision: config.revocation_revision,
            revoked_grant_ids: config.revoked_grant_ids,
        },
    )?;
    #[cfg(any(unix, windows))]
    let feed = config
        .revocation_feed_path
        .map(|path| BrowserRevocationFeed::start(authority.clone(), path))
        .transpose()?;
    let process = BrowserServoProcessConfig {
        node_path: config.node_path,
        service_path: config.service_path,
        service_sha256: parse_digest(&config.service_sha256, "service_sha256")?,
        worker_path: config.worker_path,
        worker_sha256: parse_digest(&config.worker_sha256, "worker_sha256")?,
        profile_root: config.profile_root,
        journal_path: config.journal_path,
        bwrap_path: config.bwrap_path,
        driver_timeout_ms: config.driver_timeout_ms,
    };
    let transport = ChildBrowserTransport::spawn(&process)?;
    let port = BrowserServoPort::new(authority, transport);
    if stream {
        let mut input = BufReader::new(std::io::stdin().lock());
        let mut output = BufWriter::new(std::io::stdout().lock());
        product_stream::run(&mut input, &mut output, |call| {
            let request =
                request_for(call).map_err(product_stream::CallFailure::before_dispatch)?;
            #[cfg(any(unix, windows))]
            refresh_for(&request, feed.as_ref())
                .map_err(product_stream::CallFailure::before_dispatch)?;
            port.call(request)
                .map_err(product_stream::CallFailure::after_dispatch)
        })?;
        return Ok(());
    }
    let request = request_for(single_call.ok_or("missing single Browser call")?)?;
    #[cfg(any(unix, windows))]
    refresh_for(&request, feed.as_ref())?;
    let result = port.call(request)?;
    serde_json::to_writer(std::io::stdout(), &result)?;
    println!();
    Ok(())
}

fn request_for(call: HostCall) -> Result<BrowserServoCall, Box<dyn std::error::Error>> {
    let module_method = call.method.module_method();
    let request = if matches!(module_method, BrowserServoMethod::NavigateOrAct) {
        let signed_grant = call
            .signed_grant
            .ok_or("navigate_or_act requires independently signed final-use grant")?;
        let binding = call
            .binding
            .ok_or("navigate_or_act requires exact FinalUseBinding")?;
        BrowserServoCall::effect(
            call.input,
            BrowserFinalUseInvocation {
                signed_grant,
                binding,
            },
        )?
    } else {
        if call.signed_grant.is_some() || call.binding.is_some() {
            return Err("non-effect Browser calls must not carry final-use authority".into());
        }
        BrowserServoCall::read(module_method, call.input)?
    };
    Ok(request)
}

#[cfg(any(unix, windows))]
fn refresh_for(
    request: &BrowserServoCall,
    feed: Option<&BrowserRevocationFeed>,
) -> Result<(), Box<dyn std::error::Error>> {
    if matches!(request.method, BrowserServoMethod::NavigateOrAct) {
        if let Some(feed) = feed {
            feed.refresh_now()?;
        }
    }
    Ok(())
}

fn bounded_file(path: PathBuf, maximum: u64) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    std::fs::File::open(&path)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(format!("{} exceeds {maximum} bytes", path.display()).into());
    }
    Ok(bytes)
}

fn bounded_stdin(maximum: u64) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    std::io::stdin().take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(format!("Browser call exceeds {maximum} bytes").into());
    }
    Ok(bytes)
}

fn parse_digest(value: &str, name: &str) -> Result<[u8; 32], Box<dyn std::error::Error>> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err(format!("{name} must be lowercase SHA-256 hex").into());
    }
    let mut output = [0u8; 32];
    for (index, slot) in output.iter_mut().enumerate() {
        let start = index * 2;
        *slot = u8::from_str_radix(&value[start..start + 2], 16)?;
    }
    Ok(output)
}
