use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use codex_hepta_contracts::ProviderEffectKey;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::body_bytes;
use wiremock::matchers::method;
use wiremock::matchers::path;

use super::tests::Fixture;
use super::tests::WIRE;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;

fn open_effect_host(
    fixture: &Fixture,
    server: &MockServer,
    scope: &Sha256Digest,
) -> anyhow::Result<(AgentdAutomationEffectHost, SigningKey, PathBuf)> {
    let contract_signer = SigningKey::from_bytes(&[23_u8; 32]);
    let final_use_signer = SigningKey::from_bytes(&[29_u8; 32]);
    let provider_config = HttpProviderEffectConfig {
        dispatch_url: format!("{}/dispatch", server.uri()),
        lookup_url_template: format!("{}/status/{{key}}", server.uri()),
        headers: HeaderMap::new(),
        timeout: Duration::from_secs(2),
        contract_id: "agentd-product-effect-contract".to_string(),
        attestation: None,
    };
    let contract_digest = provider_config
        .contract_sha256()
        .map_err(|error| anyhow::anyhow!("contract digest: {error}"))?;
    let statement = HttpProviderEffectContractAttestation::statement_for(
        "agentd-product-effect-contract",
        &contract_digest,
        1,
    );
    let contract_signature = contract_signer.sign(&statement).to_bytes();
    let revocations_file = fixture
        .identity
        .layout
        .automation_root()
        .join("effect-revocations.json");
    fs::write(
        &revocations_file,
        serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        })?,
    )?;
    fs::set_permissions(&revocations_file, fs::Permissions::from_mode(0o600))?;
    let host_file = fixture
        .identity
        .layout
        .automation_root()
        .join("effect-host.json");
    let host_json = serde_json::json!({
        "schema_version": 1,
        "provider_scope": "provider/fixture-v1",
        "destination_id": "provider:fixture",
        "final_use_scope_sha256": scope.as_str(),
        "dispatch_url": format!("{}/dispatch", server.uri()),
        "lookup_url_template": format!("{}/status/{{key}}", server.uri()),
        "headers": {},
        "timeout_ms": 2000,
        "contract_id": "agentd-product-effect-contract",
        "contract_sha256": contract_digest.as_str(),
        "contract_authority_epoch": 1,
        "contract_signature_hex": hex(&contract_signature),
        "contract_verifying_key_hex": hex(&contract_signer.verifying_key().to_bytes()),
        "final_use_signer_id": "automation-security-owner",
        "final_use_verifying_key_hex": hex(&final_use_signer.verifying_key().to_bytes()),
        "final_use_revocations_file": revocations_file
    });
    fs::write(&host_file, serde_json::to_vec(&host_json)?)?;
    fs::set_permissions(&host_file, fs::Permissions::from_mode(0o600))?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &host_file)?;
    Ok((host, final_use_signer, host_file))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plain_host_rejects_skill_envelopes_before_claim_or_provider_contact() -> anyhow::Result<()>
{
    // These are the original ActionSkillInvocationV1 wire fields. This fixture
    // compiles before the missing Action Skill contract and guard are restored.
    let contract_digest = Sha256Digest::for_bytes(b"act1-host-rejection-contract");
    let value = serde_json::json!({
        "schema_version": 1,
        "contract_digest": contract_digest.as_str(),
        "destination_id": "provider:fixture",
        "body": WIRE
    });
    let wire = serde_json::to_vec(&value)?;
    let mut variants = vec![("typed_v1", wire.clone())];
    for (name, field, replacement) in [
        ("future_version", "schema_version", serde_json::json!(2)),
        (
            "wrong_version_type",
            "schema_version",
            serde_json::json!("1"),
        ),
        (
            "invalid_contract_digest",
            "contract_digest",
            serde_json::Value::Null,
        ),
        (
            "invalid_destination_type",
            "destination_id",
            serde_json::json!(7),
        ),
        ("invalid_body_type", "body", serde_json::json!("opaque")),
    ] {
        let mut changed = value.clone();
        changed[field] = replacement;
        variants.push((name, serde_json::to_vec(&changed)?));
    }
    for (name, field) in [
        ("missing_version", "schema_version"),
        ("missing_body", "body"),
    ] {
        let mut changed = value.clone();
        changed.as_object_mut().context("object")?.remove(field);
        variants.push((name, serde_json::to_vec(&changed)?));
    }
    let mut extra = value;
    extra["extra"] = serde_json::json!(true);
    variants.push(("unknown_field", serde_json::to_vec(&extra)?));
    let encoded = String::from_utf8(wire)?;
    variants.push((
        "duplicate_field",
        format!(r#"{{"body":[],{}"#, &encoded[1..]).into_bytes(),
    ));
    variants.push((
        "truncated_after_skill_identity",
        format!(
            r#"{{"contract_digest":"{}","destination_id":"provider:fixture","body":["#,
            contract_digest.as_str(),
        )
        .into_bytes(),
    ));

    for (name, wire) in variants {
        let fixture = Fixture::new().await?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let mut intent = effect_intent(&scope);
        intent.payload_digest = Sha256Digest::for_bytes(&wire);
        prepare_effect(&fixture, now_ms, &intent).await?;
        let run_before = fixture.store.taskflow_run(&intent.run_id).await?;
        let server = MockServer::start().await;
        let key = ProviderEffectKey::for_operation(
            "provider/fixture-v1",
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|error| anyhow::anyhow!("provider key: {error:?}"))?;
        // Permit observation of the old defect without a teardown panic;
        // the explicit contact count assertion below still requires zero.
        Mock::given(method("POST"))
            .and(path("/dispatch"))
            .respond_with(ResponseTemplate::new(200).set_body_json(serde_json::json!({
                "effect_key": key.as_str(),
                "payload_sha256": intent.payload_digest.as_str(),
                "provider_operation_id_sha256": Sha256Digest::for_bytes(b"unchecked-goal").as_str(),
                "status": "completed"
            })))
            .expect(0..=1)
            .mount(&server)
            .await;
        let (host, signer, host_file) = open_effect_host(&fixture, &server, &scope)?;
        let before_capacity = host.authority.capacity()?;
        let before_frontier = host.authority.frontier()?;
        let grant = signed_final_use(&intent, now_ms, &signer)?;
        let result = host
            .execute(
                &fixture.store,
                &intent,
                &wire,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await;
        let provider_contacts = server
            .received_requests()
            .await
            .context("HTTP requests")?
            .len();
        eprintln!("{name}: provider_contacts={provider_contacts}, result={result:?}");
        assert!(
            matches!(result, Err(AgentdError::Invalid(ref reason))
                if reason == "action skill invocation requires a registered goal-checking host"),
            "{name}: {result:?}"
        );
        assert_eq!(host.authority.capacity()?, before_capacity, "{name}");
        assert_eq!(host.authority.frontier()?, before_frontier, "{name}");
        assert_eq!(
            fixture.store.taskflow_run(&intent.run_id).await?,
            run_before,
            "{name}"
        );
        assert_eq!(
            fixture.store.authorized_taskflow_effect_attempt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            ).await?,
            None,
            "{name}"
        );
        assert_eq!(
            fixture
                .store
                .read_authorized_taskflow_effect_receipt(&intent, "agentd-product-effect-dispatch",)
                .await?,
            None,
            "{name}"
        );
        assert_eq!(provider_contacts, 0, "{name}");
        server.verify().await;
        drop(host);
        let reopened = AgentdAutomationEffectHost::open(&fixture.identity, &host_file)?;
        assert_eq!(reopened.authority.capacity()?, before_capacity, "{name}");
        assert_eq!(reopened.authority.frontier()?, before_frontier, "{name}");
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plain_host_preserves_opaque_payloads_outside_skill_identity() -> anyhow::Result<()> {
    for wire in [
        WIRE,
        b"ordinary-non-json".as_slice(),
        br#"{"contract_digest":"ordinary-business-field"}"#.as_slice(),
        br#"{"destination_id":"ordinary-business-field"}"#.as_slice(),
        br#"{"metadata":{"contract_digest":"nested","destination_id":"nested"}}"#.as_slice(),
    ] {
        let fixture = Fixture::new().await?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let mut intent = effect_intent(&scope);
        intent.payload_digest = Sha256Digest::for_bytes(wire);
        prepare_effect(&fixture, now_ms, &intent).await?;
        let server = MockServer::start().await;
        let key = ProviderEffectKey::for_operation(
            "provider/fixture-v1",
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|error| anyhow::anyhow!("provider key: {error:?}"))?;
        Mock::given(method("POST"))
            .and(path("/dispatch"))
            .and(body_bytes(wire.to_vec()))
            .respond_with(ResponseTemplate::new(200).set_body_json(serde_json::json!({
                "effect_key": key.as_str(),
                "payload_sha256": intent.payload_digest.as_str(),
                "provider_operation_id_sha256": Sha256Digest::for_bytes(b"opaque-effect").as_str(),
                "status": "completed"
            })))
            .expect(1)
            .mount(&server)
            .await;
        let (host, signer, _) = open_effect_host(&fixture, &server, &scope)?;
        let grant = signed_final_use(&intent, now_ms, &signer)?;
        let first = host
            .execute(
                &fixture.store,
                &intent,
                wire,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await?;
        let replay = host
            .execute(
                &fixture.store,
                &intent,
                wire,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 6,
            )
            .await?;
        assert_eq!(replay, first);
        assert_eq!(
            server
                .received_requests()
                .await
                .context("HTTP requests")?
                .len(),
            1
        );
        server.verify().await;
    }
    Ok(())
}
