//! Full current owner composition with sealed native fixtures, not Chain qualification.
use super::tests::Fixture;
use super::tests::WIRE;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;
use crate::AutomationEffectChainSnapshotV1;
use anyhow::Context;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(super) struct LocalHost {
    _native: Option<tempfile::TempDir>,
    pub(super) host: AgentdAutomationEffectHost,
    pub(super) final_use_signer: SigningKey,
    pub(super) config_file: PathBuf,
    revocations_file: PathBuf,
}

pub(super) fn now_ms() -> anyhow::Result<u64> {
    u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis()).context("clock")
}

pub(super) fn local_host(fixture: &Fixture, scope: &Sha256Digest) -> anyhow::Result<LocalHost> {
    let (native, adapter) = pon_provider::tests::fixture(Duration::from_secs(2))
        .map_err(|error| anyhow::anyhow!("native fixture: {error}"))?;
    configured_host(fixture, scope, adapter, Some(native))
}

pub(super) fn configured_host(
    fixture: &Fixture,
    scope: &Sha256Digest,
    adapter: pon_provider::PonLocalProviderEffectAdapter,
    native: Option<tempfile::TempDir>,
) -> anyhow::Result<LocalHost> {
    configured_host_with_packet_root(fixture, scope, adapter, native, None)
}

pub(super) fn configured_host_with_packet_root(
    fixture: &Fixture,
    scope: &Sha256Digest,
    adapter: pon_provider::PonLocalProviderEffectAdapter,
    native: Option<tempfile::TempDir>,
    packet_root: Option<&Path>,
) -> anyhow::Result<LocalHost> {
    let contract_signer = SigningKey::from_bytes(&[43; 32]);
    let final_use_signer = SigningKey::from_bytes(&[47; 32]);
    let root = fixture.identity.layout.automation_root();
    let revocations_file = root.join("pon-revocations.json");
    fs::write(
        &revocations_file,
        serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        })?,
    )?;
    fs::set_permissions(&revocations_file, fs::Permissions::from_mode(0o600))?;
    let mut value = json!({
        "schema_version":3, "provider_kind":"trillionnium-pon-local-v1",
        "provider_scope":"provider/fixture-v1", "destination_id":"provider:fixture",
        "final_use_scope_sha256":scope.as_str(),
        "chain_binary":adapter.binary, "chain_binary_sha256":adapter.binary_sha256.as_str(),
        "chain_store":adapter.store, "chain_state_backend":adapter.state_backend,
        "chain_genesis_time":adapter.genesis_time,
        "chain_evaluation_policy":adapter.evaluation_policy,
        "chain_task_profile":adapter.task_profile, "chain_model_profile":adapter.model_profile,
        "chain_workers":adapter.workers, "chain_min_confirmation_depth":adapter.min_confirmation_depth,
        "chain_min_confirmation_work_depth_hex":adapter.min_confirmation_work_depth_hex,
        "timeout_ms":u64::try_from(adapter.timeout.as_millis())?,
        "contract_id":"pon-fixture-contract", "contract_sha256":"00".repeat(32),
        "contract_authority_epoch":1, "contract_signature_hex":"00".repeat(64),
        "contract_verifying_key_hex":hex(&contract_signer.verifying_key().to_bytes()),
        "final_use_signer_id":"automation-security-owner",
        "final_use_verifying_key_hex":hex(&final_use_signer.verifying_key().to_bytes()),
        "final_use_revocations_file":revocations_file,
    });
    if let Some(packet_root) = packet_root {
        value["pon_packet_root"] = json!(packet_root);
    }
    let config: pon_config::AutomationEffectHostFileV3 = serde_json::from_value(value.clone())?;
    let digest = pon_config::pon_contract_digest(&config)?;
    value["contract_sha256"] = json!(digest.as_str());
    value["contract_signature_hex"] = json!(hex(&contract_signer
        .sign(&HttpProviderEffectContractAttestation::statement_for(
            "pon-fixture-contract",
            &digest,
            /*authority_epoch*/ 1,
        ),)
        .to_bytes()));
    let config_file = root.join("pon-host.json");
    fs::write(&config_file, serde_json::to_vec(&value)?)?;
    fs::set_permissions(&config_file, fs::Permissions::from_mode(0o600))?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &config_file)?;
    Ok(LocalHost {
        _native: native,
        host,
        final_use_signer,
        config_file,
        revocations_file,
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn current_owner_persists_exact_payload_and_chain_query_is_read_only_and_fenced()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let now = now_ms()?;
    let scope = Sha256Digest::for_bytes(b"pon-test-scope");
    let intent = effect_intent(&scope);
    prepare_effect(&fixture, now, &intent).await?;
    let local = local_host(&fixture, &scope)?;
    assert!(local.host.supports_chain_observation());
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    let receipt = local
        .host
        .execute(
            &fixture.store,
            &intent,
            WIRE,
            &grant,
            "pon-command",
            now + 5,
        )
        .await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
        .await?
        .context("durable pending")?;
    assert_eq!(pending.wire_payload.as_deref(), Some(WIRE));
    assert_eq!(
        pending.provider_effect_key.as_ref(),
        Some(
            &ProviderEffectKey::for_operation(
                "provider/fixture-v1",
                &intent.run_id,
                &intent.step_id,
            )
            .map_err(|error| anyhow::anyhow!("{error:?}"))?
        )
    );
    let before = fixture.store.taskflow_run(&intent.run_id).await?;
    let observed = local
        .host
        .observe_chain_v1(
            &fixture.store,
            &intent.run_id,
            &intent.step_id,
            intent.attempt,
            now + 6,
        )
        .await?;
    assert_eq!(
        observed,
        AutomationEffectChainSnapshotV1 {
            run_id: intent.run_id.clone(),
            step_id: intent.step_id.clone(),
            attempt: intent.attempt,
            observation: None,
        }
    );
    assert_eq!(fixture.store.taskflow_run(&intent.run_id).await?, before);
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?,
        Some(pending),
    );
    // The unknown physical outcome remains quarantined; a repeated command
    // cannot cross the provider boundary with the consumed final-use grant.
    assert!(
        local
            .host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "pon-command",
                now + 7
            )
            .await
            .is_err()
    );
    let mut wrong_destination = local.host.clone();
    wrong_destination.destination_id = "provider:other".to_string();
    let mut wrong_provider = local.host.clone();
    wrong_provider.provider_scope = "provider/other".to_string();
    let mut wrong_owner = local.host.clone();
    wrong_owner.agent_id =
        codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c99")?;
    for invalid in [wrong_destination, wrong_provider, wrong_owner] {
        assert!(matches!(
            invalid
                .observe_chain_v1(
                    &fixture.store,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    now + 8,
                )
                .await,
            Err(AgentdError::GenerationFenced(_))
        ));
    }
    assert!(
        local
            .host
            .observe_chain_v1(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                now + 60_001,
            )
            .await
            .is_err()
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn pon_composition_keeps_same_head_revocation_drift_before_dispatch_barrier()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let now = now_ms()?;
    let scope = Sha256Digest::for_bytes(b"pon-test-scope");
    let intent = effect_intent(&scope);
    prepare_effect(&fixture, now, &intent).await?;
    let local = local_host(&fixture, &scope)?;
    let grant = signed_final_use(&intent, now, &local.final_use_signer)?;
    fs::write(
        &local.revocations_file,
        serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::from(["changed-under-same-head".to_string()]),
        })?,
    )?;
    assert!(matches!(
        local
            .host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "pon-command",
                now + 5,
            )
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?,
        None,
    );
    fixture.store.close().await;
    Ok(())
}
