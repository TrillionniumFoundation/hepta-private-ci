//! Deterministic clock cuts for historical signatures, with explicit fixture
//! keys. Full journal/source joins are exercised by the signed-ingress tests.

#[cfg(unix)]
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

#[cfg(not(unix))]
use codex_hepta_authbus::AuthBusAuthorityError;
#[cfg(unix)]
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
#[cfg(not(unix))]
use pretty_assertions::assert_eq;
use serde_json::json;

use super::*;

fn fixture_identity() -> anyhow::Result<(tempfile::TempDir, AgentdIdentity)> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let fleet_root = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = codex_hepta_fleet::FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent_id = codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = codex_hepta_fleet::AgentManifest::new(
        agent_id.clone(),
        codex_hepta_fleet::WorkspaceBinding::new(&workspace, &fleet_root)?,
        codex_hepta_fleet::ResourceBudget::local_default(),
    )?;
    let registered = registry.register(manifest)?;
    let identity = AgentdIdentity {
        agent_id,
        layout: registered.layout.clone(),
        spawn_generation: 1,
        fleet_root: fleet_root.as_path().to_path_buf(),
        workspace,
        resources: registered.manifest.resources,
        home_root: registered.layout.home_root().to_path_buf(),
        run_root: registered.layout.run_root().to_path_buf(),
        control_socket: registered.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: registered.layout.app_server_socket().to_path_buf(),
    };
    std::fs::create_dir_all(&identity.home_root)?;
    Ok((directory, identity))
}

#[cfg(unix)]
#[test]
fn historical_source_expiry_does_not_renew_actions_or_override_current_revocation()
-> anyhow::Result<()> {
    // Positive historical authentication requires the actual private registry
    // loader. Unsupported platforms exercise its explicit refusal below.
    let (_directory, identity) = fixture_identity()?;
    let mut record = crate::objective_runtime::tests::record(
        "historical.learning.source",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let key = SigningKey::from_bytes(&[91; 32]);
    record.authentication.scope_digest = objective_scope(&identity);
    record.authentication.expires_at_ms = 1_500;
    let auth = &record.authentication;
    let claims = SignedMessageClaims {
        issuer_id: auth.issuer_id.clone(),
        key_epoch: Generation::new(auth.key_epoch)?,
        message_id: auth.message_id.clone(),
        subject_id: StableId::new(identity.agent_id.as_str())?,
        scope_digest: auth.scope_digest,
        payload_digest: auth.signed_body_digest,
        sequence: auth.sequence,
        expires_at_ms: auth.expires_at_ms,
    };
    record.authentication.signature = key.sign(&claims.signing_bytes()).to_bytes();
    let public_key_hex: String = key
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let mut value = json!({
        "schema_version": 1, "agent_id": identity.agent_id.as_str(),
        "issuer_id": record.authentication.issuer_id.as_str(), "key_epoch": 1,
        "public_key_hex": public_key_hex, "revoked": false,
        "thread_ids": ["thread:historical-learning-source"]
    });
    std::fs::set_permissions(
        &identity.home_root,
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    let trust_path = identity.home_root.join("historical-source-trust.json");
    let mut trust_file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&trust_path)?;
    trust_file.write_all(&serde_json::to_vec(&value)?)?;
    trust_file.sync_all()?;
    drop(trust_file);
    let trust = TextTrust::load(&trust_path, &identity)?;
    // Original admitted time is 1000 ms; the current cut is past expiry.
    assert!(!authentication_is_current(
        &record, &trust, &identity, /*now_ms*/ 2_000
    )?);
    authenticate_learning_source_at(&record, &trust, &identity, /*now_ms*/ 2_000)?;
    assert!(authenticate_learning_source_at(&record, &trust, &identity, /*now_ms*/ 999).is_err());
    let mut corrupted = record.clone();
    corrupted.authentication.signature[0] ^= 1;
    assert!(
        authenticate_learning_source_at(&corrupted, &trust, &identity, /*now_ms*/ 2_000).is_err()
    );
    value["revoked"] = json!(true);
    std::fs::write(&trust_path, serde_json::to_vec(&value)?)?;
    let revoked = TextTrust::load(&trust_path, &identity)?;
    assert!(
        authenticate_learning_source_at(&record, &revoked, &identity, /*now_ms*/ 2_000).is_err()
    );
    value["revoked"] = json!(false);
    value["key_epoch"] = json!(2);
    std::fs::write(&trust_path, serde_json::to_vec(&value)?)?;
    let rotated = TextTrust::load(&trust_path, &identity)?;
    assert!(
        authenticate_learning_source_at(&record, &rotated, &identity, /*now_ms*/ 2_000).is_err()
    );
    Ok(())
}

#[cfg(not(unix))]
#[test]
fn historical_source_trust_registry_refuses_without_modifying_fixture_bytes() -> anyhow::Result<()>
{
    let (_directory, identity) = fixture_identity()?;
    let key = SigningKey::from_bytes(&[91; 32]);
    let public_key_hex: String = key
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let trust_path = identity.home_root.join("historical-source-trust.json");
    let expected_error = format!(
        "AuthBus text: {}",
        AuthBusAuthorityError::InvalidIssuerRegistry
    );
    for (revoked, key_epoch) in [(false, 1), (true, 1), (false, 2)] {
        let value = json!({
            "schema_version": 1, "agent_id": identity.agent_id.as_str(),
            "issuer_id": "issuer:historical-learning-source", "key_epoch": key_epoch,
            "public_key_hex": public_key_hex, "revoked": revoked,
            "thread_ids": ["thread:historical-learning-source"]
        });
        let original_bytes = serde_json::to_vec(&value)?;
        std::fs::write(&trust_path, &original_bytes)?;
        let result = TextTrust::load(&trust_path, &identity);
        assert!(
            matches!(&result, Err(AgentdError::Invalid(message)) if message == &expected_error),
            "unsupported private registry must refuse authority: {result:?}"
        );
        assert_eq!(std::fs::read(&trust_path)?, original_bytes);
    }
    Ok(())
}
