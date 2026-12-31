//! Process fixtures exercise Agentd ownership and wire handling. They are not
//! native Chain, independent-operator, model-use, or paid-settlement evidence.

use super::tests::Fixture;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;
use ed25519_dalek::SigningKey;
use serde_json::json;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

const PACKET: &[u8] = b"process-fixture-exact-packet\0original-raw-bytes";

pub(super) struct ProcessFixture {
    pub(super) config: PathBuf,
    pub(super) executable: PathBuf,
    pub(super) store: PathBuf,
    pub(super) revocations: PathBuf,
    pub(super) signing_key: SigningKey,
    pub(super) scope: Sha256Digest,
}

pub(super) fn now_ms() -> anyhow::Result<u64> {
    Ok(u64::try_from(
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
    )?)
}

fn local_observation() -> serde_json::Value {
    json!({"clock_scope":"local-wall","production_activation":false,"result":{
        "schema":"pon-native-exact-packet-observation-v3", "block":"11".repeat(32),
        "stored_exact":true,"block_height":1,"block_chainwork_hex":format!("{:0128x}",100),
        "active_tip":"11".repeat(32),"active_tip_height":1,"active_tip_chainwork_hex":format!("{:0128x}",100),
        "active_chain_member":true,"active_depth":0,"active_work_depth_hex":"00".repeat(64),
        "active_membership_sql_lookups":1,"active_membership_sql_budget":1024,"generation":2,
        "accepted_task":null,"local_target_only":true,"global_absence_authority":false,
        "confirmation_authority":false,"finality_authority":false,"execution_authority":false,
        "production_activation":false}})
}

impl ProcessFixture {
    pub(super) fn new(fixture: &Fixture, timeout_ms: u64) -> anyhow::Result<Self> {
        let root = fixture.identity.layout.automation_root();
        let store = root.join("process-fixture-chain-store");
        fs::create_dir(&store)?;
        fs::set_permissions(&store, fs::Permissions::from_mode(0o700))?;
        let executable = root.join("process-fixture-native.sh");
        // Reading to EOF detects accidentally retained stdin.
        let script = r#"#!/bin/sh
set -eu
umask 077
operation=$1
shift
store=
while [ "$#" -gt 0 ]; do
    case "$1" in
        --store) store=$2; shift 2 ;;
        --development|--packet-stdin) shift ;;
        *) shift 2 ;;
    esac
done
printf '%s\n' "$operation" >> "$store/calls"
cat > "$store/received-$operation"
cmp "$store/expected" "$store/received-$operation"
if [ -f "$store/stall" ]; then
    (printf started > "$store/descendant-started"; sleep 3; printf late > "$store/late") & wait
fi
case "$operation" in
    submit) printf '{"fixture":"submit-return-is-not-a-receipt"}\n' ;;
    packet-status) cat "$store/response.json" ;;
    *) exit 9 ;;
esac
"#;
        fs::write(&executable, script)?;
        fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
        fs::write(store.join("native.sqlite"), b"process-fixture-only")?;
        fs::set_permissions(
            store.join("native.sqlite"),
            fs::Permissions::from_mode(0o600),
        )?;
        fs::write(store.join("expected"), PACKET)?;
        fs::write(
            store.join("response.json"),
            serde_json::to_vec(&local_observation())?,
        )?;
        let signing_key = SigningKey::from_bytes(&[29; 32]);
        let scope = Sha256Digest::for_bytes(b"native-local-fixture-scope");
        let revocations = root.join("native-fixture-revocations.json");
        fs::write(
            &revocations,
            serde_json::to_vec(&FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            })?,
        )?;
        fs::set_permissions(&revocations, fs::Permissions::from_mode(0o600))?;
        let config = root.join("native-fixture-host.json");
        fs::write(
            &config,
            serde_json::to_vec(&json!({
                "schema_version":2,"provider_kind":"trillionnium-pon-local-v3",
                "provider_scope":"provider/native-fixture-v1","destination_id":"provider:fixture",
                "final_use_scope_sha256":scope.as_str(),"final_use_signer_id":"automation-security-owner",
                "final_use_verifying_key_hex":hex(&signing_key.verifying_key().to_bytes()),
                "final_use_revocations_file":revocations,
                "native":{"profile":"closed-development-store-v1","binary":executable,
                    "binary_sha256":Sha256Digest::for_bytes(script.as_bytes()).as_str(),"store":store,
                    "state_backend":"legacy-v2","genesis_time":1,
                    "evaluation_policy":"legacy-first-two-v3","task_profile":"legacy-task-v1",
                    "model_profile":"linear-expert-dev-v1","workers":1,"timeout_ms":timeout_ms}
            }))?,
        )?;
        fs::set_permissions(&config, fs::Permissions::from_mode(0o600))?;
        Ok(Self {
            config,
            executable,
            store,
            revocations,
            signing_key,
            scope,
        })
    }

    pub(super) fn calls(&self) -> anyhow::Result<Vec<String>> {
        match fs::read_to_string(self.store.join("calls")) {
            Ok(text) => Ok(text.lines().map(str::to_owned).collect()),
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(Vec::new()),
            Err(error) => Err(error.into()),
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_dispatches_original_packet_once_and_replays_terminal_receipt()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let now = now_ms()?;
    let mut intent = effect_intent(&process.scope);
    intent.payload_digest = Sha256Digest::for_bytes(PACKET);
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &process.signing_key)?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    let receipt = host
        .execute(
            &fixture.store,
            &intent,
            PACKET,
            &grant,
            "native-record",
            now + 5,
        )
        .await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Succeeded)
    );
    assert_eq!(process.calls()?, vec!["submit", "packet-status"]);
    assert_eq!(fs::read(process.store.join("received-submit"))?, PACKET);
    drop(host);
    fixture.store.close().await;
    let reopened = AutomationStore::open(&fixture.identity.layout).await?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    assert_eq!(
        host.execute(
            &reopened,
            &intent,
            PACKET,
            &grant,
            "native-record",
            now_ms()?
        )
        .await?,
        receipt
    );
    assert_eq!(process.calls()?, vec!["submit", "packet-status"]);
    reopened.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_cold_reconciliation_uses_durable_packet_without_second_submit()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let now = now_ms()?;
    let mut intent = effect_intent(&process.scope);
    intent.payload_digest = Sha256Digest::for_bytes(PACKET);
    let fence = prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &process.signing_key)?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    fs::write(process.store.join("response.json"), b"{")?;
    let receipt = host
        .execute(
            &fixture.store,
            &intent,
            PACKET,
            &grant,
            "native-record",
            now + 5,
        )
        .await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    let pending = fixture
        .store
        .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, 1)
        .await?
        .unwrap();
    assert_eq!(
        fixture
            .store
            .authorized_taskflow_effect_packet(&pending, &fence)
            .await?,
        Some(PACKET.to_vec())
    );
    drop(host);
    fixture.store.close().await;
    let reopened = AutomationStore::open(&fixture.identity.layout).await?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    fs::write(
        process.store.join("response.json"),
        serde_json::to_vec(&local_observation())?,
    )?;
    let outcome = host
        .reconcile(&reopened, &intent.run_id, &intent.step_id, 1, now_ms()?)
        .await?;
    let AgentdAutomationEffectReconcileOutcome::Observed(receipt) = outcome else {
        anyhow::bail!("missing terminal observation")
    };
    assert_eq!(
        receipt.final_outcome,
        Some(codex_hepta_automation::TaskFlowReconcileOutcome::Succeeded)
    );
    assert_eq!(
        process.calls()?,
        vec!["submit", "packet-status", "packet-status"]
    );
    reopened.close().await;
    Ok(())
}

struct DigestOnlyUnknown {
    provider_scope: String,
}

impl AuthorizedEffectDriver for DigestOnlyUnknown {
    fn provider_effect_key(
        &self,
        intent: &AuthorizedEffectIntent,
    ) -> Result<Option<ProviderEffectKey>, AuthorizedEffectDriverError> {
        ProviderEffectKey::for_operation(&self.provider_scope, &intent.run_id, &intent.step_id)
            .map(Some)
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)
    }

    fn dispatch(
        &mut self,
        _request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        Ok(AuthorizedEffectProviderReceipt {
            outcome: AuthorizedEffectOutcome::Indeterminate,
            receipt_digest: Sha256Digest::for_bytes(b"fixture-legacy-indeterminate"),
        })
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_never_invents_legacy_packet_or_recontacts_provider() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let now = now_ms()?;
    let mut intent = effect_intent(&process.scope);
    intent.payload_digest = Sha256Digest::for_bytes(PACKET);
    let fence = prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &process.signing_key)?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    let mut legacy = DigestOnlyUnknown {
        provider_scope: host.provider_scope.clone(),
    };
    fixture
        .store
        .execute_authorized_taskflow_effect(
            &host.authority,
            &mut legacy,
            &intent,
            PACKET,
            &fence,
            &grant,
            &intent.final_use_binding()?,
            "native-record",
            now + 5,
        )
        .await?;
    assert!(matches!(
        host.reconcile(
            &fixture.store,
            &intent.run_id,
            &intent.step_id,
            1,
            now_ms()?
        )
        .await?,
        AgentdAutomationEffectReconcileOutcome::Indeterminate
    ));
    assert!(process.calls()?.is_empty());
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_changed_target_cannot_adopt_an_old_pending_attempt() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let now = now_ms()?;
    let mut intent = effect_intent(&process.scope);
    intent.payload_digest = Sha256Digest::for_bytes(PACKET);
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &process.signing_key)?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    fs::write(process.store.join("response.json"), b"{")?;
    host.execute(
        &fixture.store,
        &intent,
        PACKET,
        &grant,
        "native-record",
        now + 5,
    )
    .await?;
    drop(host);
    let replacement = process.store.with_file_name("different-fixture-store");
    fs::create_dir(&replacement)?;
    fs::write(replacement.join("native.sqlite"), b"different-fixture-only")?;
    fs::set_permissions(
        replacement.join("native.sqlite"),
        fs::Permissions::from_mode(0o600),
    )?;
    let mut config: serde_json::Value = serde_json::from_slice(&fs::read(&process.config)?)?;
    config["native"]["store"] = json!(replacement);
    fs::write(&process.config, serde_json::to_vec(&config)?)?;
    let changed = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    assert!(matches!(
        changed
            .reconcile(
                &fixture.store,
                &intent.run_id,
                &intent.step_id,
                1,
                now_ms()?
            )
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(process.calls()?, vec!["submit", "packet-status"]);
    assert!(!replacement.join("calls").exists());
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_revoked_authority_and_changed_binary_prevent_child_start()
-> anyhow::Result<()> {
    for revoked in [true, false] {
        let fixture = Fixture::new().await?;
        let process = ProcessFixture::new(&fixture, 10_000)?;
        let now = now_ms()?;
        let mut intent = effect_intent(&process.scope);
        intent.payload_digest = Sha256Digest::for_bytes(PACKET);
        prepare_effect(&fixture, now, &intent).await?;
        let grant = signed_final_use(&intent, now, &process.signing_key)?;
        let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
        if revoked {
            fs::write(
                &process.revocations,
                serde_json::to_vec(&FinalUseRevocations {
                    authority_epoch: 9,
                    revision: 2,
                    revoked_grant_ids: BTreeSet::from([grant.grant.grant_id.clone()]),
                })?,
            )?;
        } else {
            fs::write(&process.executable, b"#!/bin/sh\nexit 0\n")?;
        }
        assert!(
            host.execute(
                &fixture.store,
                &intent,
                PACKET,
                &grant,
                "native-record",
                now + 5
            )
            .await
            .is_err()
        );
        assert!(process.calls()?.is_empty());
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_timeout_and_local_missing_are_indeterminate() -> anyhow::Result<()> {
    for stall in [false, true] {
        let fixture = Fixture::new().await?;
        let process = ProcessFixture::new(&fixture, if stall { 2_000 } else { 10_000 })?;
        let now = now_ms()?;
        let mut intent = effect_intent(&process.scope);
        intent.payload_digest = Sha256Digest::for_bytes(PACKET);
        prepare_effect(&fixture, now, &intent).await?;
        let grant = signed_final_use(&intent, now, &process.signing_key)?;
        let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
        if stall {
            fs::write(process.store.join("stall"), b"fixture")?;
        } else {
            let mut missing = local_observation();
            for field in ["stored_exact", "active_chain_member"] {
                missing["result"][field] = json!(false);
            }
            for field in [
                "block_height",
                "block_chainwork_hex",
                "active_depth",
                "active_work_depth_hex",
                "active_membership_sql_lookups",
            ] {
                missing["result"][field] = json!(null);
            }
            fs::write(
                process.store.join("response.json"),
                serde_json::to_vec(&missing)?,
            )?;
        }
        let receipt = host
            .execute(
                &fixture.store,
                &intent,
                PACKET,
                &grant,
                "native-record",
                now + 5,
            )
            .await?;
        assert_eq!(
            receipt.observation,
            Some(TaskFlowStepObservation::Indeterminate)
        );
        assert_eq!(
            process
                .calls()?
                .iter()
                .filter(|call| call.as_str() == "submit")
                .count(),
            1
        );
        if stall {
            assert!(process.store.join("descendant-started").exists());
            tokio::time::sleep(Duration::from_millis(3_200)).await;
            assert!(!process.store.join("late").exists());
        }
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_fixture_dropping_lookup_cancels_the_owned_process_group() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let host = AgentdAutomationEffectHost::open(&fixture.identity, &process.config)?;
    let now = now_ms()?;
    let key = ProviderEffectKey::for_operation(&host.provider_scope, "cancel-run", "cancel-step")
        .map_err(|error| anyhow::anyhow!("provider key: {error:?}"))?;
    let intent = ProviderEffectIntent::new(key, Sha256Digest::for_bytes(PACKET));
    fs::write(process.store.join("stall"), b"fixture")?;
    let adapter = host.adapter.clone();
    let window = EffectWindow::new(std::time::Instant::now(), now, now + 30_000);
    let task = tokio::spawn(async move { adapter.lookup(&intent, Some(PACKET), window).await });
    let started = tokio::time::timeout(Duration::from_secs(5), async {
        while !process.store.join("descendant-started").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        Ok::<_, anyhow::Error>(())
    })
    .await;
    task.abort();
    let stopped = task.await;
    started??;
    assert!(stopped.unwrap_err().is_cancelled());
    tokio::time::sleep(Duration::from_millis(3_200)).await;
    assert_eq!(process.calls()?, vec!["packet-status"]);
    assert!(!process.store.join("late").exists());
    fixture.store.close().await;
    Ok(())
}
