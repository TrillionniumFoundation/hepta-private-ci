//! Diagnostic workload, not a production SLA. Runs only in fresh private temp
//! directories with fixture keys. No provider calls or production enrollment.
use std::error::Error;
#[cfg(unix)]
use std::time::Instant;

#[cfg(unix)]
use codex_hepta_authbus::AuthBusAuthorityOwner;
#[cfg(unix)]
use codex_hepta_authbus::AuthBusMutationDisposition;
#[cfg(unix)]
use codex_hepta_authbus::IssuerPurpose;
#[cfg(unix)]
use codex_hepta_authbus::IssuerSpec;
#[cfg(unix)]
use codex_hepta_types::Generation;
#[cfg(unix)]
use codex_hepta_types::StableId;
#[cfg(unix)]
use ed25519_dalek::SigningKey;

#[cfg(unix)]
#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    use std::os::unix::fs::PermissionsExt;
    let count = std::env::args()
        .nth(/*n*/ 1)
        .map(|value| value.parse::<usize>())
        .transpose()?
        .unwrap_or(/*default*/ 64);
    if !(1..=256).contains(&count) {
        return Err("sample count must be 1..=256".into());
    }
    let database_root = tempfile::tempdir()?;
    let checkpoint_root = tempfile::tempdir()?;
    for root in [&database_root, &checkpoint_root] {
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
    }
    let database = database_root
        .path()
        .canonicalize()?
        .join("authority.sqlite");
    let checkpoint = checkpoint_root
        .path()
        .canonicalize()?
        .join("checkpoint.json");
    let started = Instant::now();
    let host =
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "latency-fixture")
            .await?;
    let bootstrap_micros = started.elapsed().as_micros();
    let key = SigningKey::from_bytes(&[61; 32]);
    let mut samples = Vec::with_capacity(count);
    let mut observations = Vec::with_capacity(count);
    for index in 0..count {
        let started = Instant::now();
        let observation = host.mutation_observation();
        observation
            .scope(host.admin().enroll_issuer(
                IssuerPurpose::Message,
                IssuerSpec {
                    issuer_id: StableId::new(format!("issuer:latency-{index}"))?,
                    key_epoch: Generation::new(/*value*/ 1)?,
                    verifying_key: key.verifying_key().into(),
                },
            ))
            .await?;
        let snapshot = observation.snapshot();
        if snapshot.disposition != Some(AuthBusMutationDisposition::Committed)
            || snapshot.returned_success != Some(true)
        {
            return Err("completed fixture enrollment lacks its actual commit observation".into());
        }
        observations.push(snapshot);
        samples.push(started.elapsed().as_micros());
    }
    samples.sort_unstable();
    let quantile = |percent: usize| {
        samples[(samples.len() * percent)
            .div_ceil(/*rhs*/ 100)
            .saturating_sub(/*rhs*/ 1)]
    };
    let diagnostics = host.read().owner_diagnostics();
    host.close().await?;
    let started = Instant::now();
    let reopened = AuthBusAuthorityOwner::open(&database, checkpoint, "latency-fixture").await?;
    let reopen_micros = started.elapsed().as_micros();
    reopened.close().await?;
    let mut state_bytes = 0_u64;
    for root in [&database_root, &checkpoint_root] {
        for entry in std::fs::read_dir(root.path())? {
            state_bytes += entry?.metadata()?.len();
        }
    }
    println!(
        "{}",
        serde_json::json!({
            "schema": "hepta.authbus.owner-latency.v1", "diagnostic_only": true,
            "samples": samples.len(), "bootstrap_micros": bootstrap_micros,
            "reopen_micros": reopen_micros, "enroll_full_operation_micros": {
                "p50": quantile(/*percent*/ 50), "p95": quantile(/*percent*/ 95), "p99": quantile(/*percent*/ 99)
            }, "retained_state_bytes": state_bytes, "owner_diagnostics": diagnostics,
            "operation_observations": observations
        })
    );
    Ok(())
}

#[cfg(not(unix))]
fn main() -> Result<(), Box<dyn Error>> {
    Err("persistent AuthBus ownership is unsupported on this platform".into())
}
