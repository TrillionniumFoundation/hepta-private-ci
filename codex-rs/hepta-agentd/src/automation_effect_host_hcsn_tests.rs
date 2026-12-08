//! Engineering host composition with real native transport fault fixtures.
//! These temporary shell replies exercise authorization and recovery; they do
//! not replace the explicit signed real-worker qualification.
use super::tests::Fixture;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;
use anyhow::Context;
use codex_hepta_automation::HCSN_SUPERVISOR_SCHEMA_VERSION;
use codex_hepta_automation::HcsnJobEvidenceV1;
use codex_hepta_automation::HcsnJobIdentityV1;
use codex_hepta_automation::HcsnJobObservationV1;
use codex_hepta_automation::HcsnJobStateV1;
use codex_hepta_automation::HcsnSupervisorActionV1;
use codex_hepta_automation::HcsnSupervisorCommandV1;
use codex_hepta_automation::TaskFlowReconcileOutcome;
use codex_hepta_automation::TaskFlowRunState;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

struct EngineeringHost {
    fixture: Fixture,
    file: PathBuf,
    store: PathBuf,
    config: serde_json::Value,
    signer: SigningKey,
    intent: AuthorizedEffectIntent,
    now: u64,
}

impl EngineeringHost {
    async fn new() -> anyhow::Result<Self> {
        let fixture = Fixture::new().await?;
        let root = fixture
            .identity
            .layout
            .automation_root()
            .join("hcsn-fixture");
        fs::create_dir(&root)?;
        let source = root.join("qualification/hcsn_training");
        fs::create_dir_all(&source)?;
        let script = source.join("supervisor.py");
        fs::write(
            &script,
            b"# pinned transport fault fixture; no training worker\n",
        )?;
        let executable = root.join("fault-executable");
        fs::write(
            &executable,
            br#"#!/bin/sh
printf 'contact\n' >> "$5/contacts"
cat >> "$5/requests.jsonl"
printf '\n' >> "$5/requests.jsonl"
exec cat "$5/reply.json"
"#,
        )?;
        fs::set_permissions(&executable, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let store = root.join("store");
        fs::create_dir(&store)?;
        fs::set_permissions(&store, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let signer = SigningKey::from_bytes(&[29_u8; 32]);
        let scope = Sha256Digest::for_bytes(b"hcsn-engineering-host-scope");
        let mut intent = effect_intent(&scope);
        intent.operation_id = "hcsn.training.start".to_string();
        let revocations = root.join("revocations.json");
        fs::write(
            &revocations,
            serde_json::to_vec(&FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            })?,
        )?;
        fs::set_permissions(&revocations, fs::Permissions::from_mode(/*mode*/ 0o600))?;
        let config = serde_json::json!({
            "schema_version": 2, "provider": "hcsn_process_v1",
            "authority_profile": "engineering_ed25519_v1", "provider_scope": "provider:fixture",
            "final_use_scope_sha256": scope, "final_use_signer_id": "automation-security-owner",
            "final_use_verifying_key_hex": hex(&signer.verifying_key().to_bytes()),
            "final_use_revocations_file": revocations, "python_executable": executable,
            "python_sha256": Sha256Digest::for_bytes(&fs::read(&executable)?),
            "repository_root": root, "supervisor_sha256": Sha256Digest::for_bytes(&fs::read(&script)?),
            "durable_root": store, "timeout_ms": 2000,
        });
        let file = root.join("host.json");
        fs::write(&file, serde_json::to_vec(&config)?)?;
        fs::set_permissions(&file, fs::Permissions::from_mode(/*mode*/ 0o600))?;
        let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let result = Self {
            fixture,
            file,
            store,
            config,
            signer,
            intent,
            now,
        };
        result.reply(HcsnJobStateV1::Reserved)?;
        Ok(result)
    }

    fn reply(&self, state: HcsnJobStateV1) -> anyhow::Result<()> {
        let identity = HcsnJobIdentityV1::for_taskflow(
            "provider:fixture",
            &self.intent.run_id,
            &self.intent.step_id,
            self.intent.payload_digest.clone(),
        )?;
        let observation = HcsnJobObservationV1 {
            schema_version: HCSN_SUPERVISOR_SCHEMA_VERSION,
            dispatch: identity.clone(),
            target: identity,
            state,
            process: None,
            evidence: (state == HcsnJobStateV1::Failed).then(|| HcsnJobEvidenceV1 {
                receipt_sha256: Sha256Digest::for_bytes(b"engineering-failure-receipt"),
                candidate_sha256: None,
                handoff_sha256: None,
            }),
        };
        fs::write(
            self.store.join("reply.json"),
            serde_json::to_vec(&observation)?,
        )?;
        Ok(())
    }

    fn contacts(&self) -> anyhow::Result<usize> {
        match fs::read_to_string(self.store.join("contacts")) {
            Ok(value) => Ok(value.lines().count()),
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(0),
            Err(error) => Err(error.into()),
        }
    }
}

#[tokio::test]
async fn production_hcsn_profile_is_refused_before_state_creation() -> anyhow::Result<()> {
    let mut local = EngineeringHost::new().await?;
    local.config["authority_profile"] = serde_json::json!("production_ml_dsa65_v2");
    fs::write(&local.file, serde_json::to_vec(&local.config)?)?;
    assert!(AgentdAutomationEffectHost::open(&local.fixture.identity, &local.file).is_err());
    assert!(!local.store.join("taskflow-requests").exists());
    assert!(
        !local
            .fixture
            .identity
            .layout
            .automation_root()
            .join("final-use-authority")
            .exists()
    );
    assert_eq!(local.contacts()?, 0);
    local.fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn engineering_host_retains_authorized_bytes_and_cold_lookup_never_relaunches()
-> anyhow::Result<()> {
    let local = EngineeringHost::new().await?;
    let host = AgentdAutomationEffectHost::open(&local.fixture.identity, &local.file)?;
    prepare_effect(&local.fixture, local.now, &local.intent).await?;
    let grant = signed_final_use(&local.intent, local.now, &local.signer)?;
    let mut invalid = grant.clone();
    invalid.signature[0] ^= 1;
    assert!(
        host.execute(
            &local.fixture.store,
            &local.intent,
            tests::WIRE,
            &invalid,
            "hcsn-host-dispatch",
            local.now + 5
        )
        .await
        .is_err()
    );
    assert_eq!(
        (
            local.contacts()?,
            fs::read_dir(local.store.join("taskflow-requests"))?.count(),
            host.authority.capacity()?.used_nonces
        ),
        (0, 0, 0)
    );
    let receipt = host
        .execute(
            &local.fixture.store,
            &local.intent,
            tests::WIRE,
            &grant,
            "hcsn-host-dispatch",
            local.now + 5,
        )
        .await?;
    assert_eq!(
        receipt.observation,
        Some(TaskFlowStepObservation::Indeterminate)
    );
    let pending = local
        .fixture
        .store
        .authorized_taskflow_effect_attempt(
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
        )
        .await?
        .context("pending")?;
    let identity = HcsnJobIdentityV1::for_taskflow(
        "provider:fixture",
        &local.intent.run_id,
        &local.intent.step_id,
        local.intent.payload_digest.clone(),
    )?;
    assert_eq!(pending.provider_effect_key.as_ref(), Some(&identity.key));
    let retained = local
        .store
        .join("taskflow-requests")
        .join(format!("{}.json", pending.intent_digest.as_str()));
    let saved = fs::read(&retained)?;
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&saved)?,
        serde_json::json!({
            "intent": local.intent, "wire_payload": String::from_utf8(tests::WIRE.to_vec())?,
        })
    );
    assert_eq!(fs::metadata(&retained)?.permissions().mode() & 0o777, 0o600);
    drop(host);
    let reopened = AgentdAutomationEffectHost::open(&local.fixture.identity, &local.file)?;
    assert!(
        reopened
            .execute(
                &local.fixture.store,
                &local.intent,
                tests::WIRE,
                &grant,
                "hcsn-host-dispatch",
                local.now + 6
            )
            .await
            .is_err()
    );
    assert_eq!(local.contacts()?, 1);
    local.reply(HcsnJobStateV1::Failed)?;
    let AgentdAutomationEffectReconcileOutcome::Observed(terminal) = reopened
        .reconcile(
            &local.fixture.store,
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
            local.now + 7,
        )
        .await?
    else {
        anyhow::bail!("terminal observation required");
    };
    assert_eq!(
        (terminal.observation, terminal.final_outcome),
        (
            Some(TaskFlowStepObservation::Indeterminate),
            Some(TaskFlowReconcileOutcome::Failed)
        )
    );
    assert_eq!(
        (
            local.contacts()?,
            fs::read(&retained)?,
            reopened.authority.capacity()?.used_nonces
        ),
        (2, saved, 1)
    );
    let commands = fs::read_to_string(local.store.join("requests.jsonl"))?
        .lines()
        .map(serde_json::from_str::<HcsnSupervisorCommandV1>)
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(
        commands.iter().map(|x| x.action).collect::<Vec<_>>(),
        vec![
            HcsnSupervisorActionV1::Start,
            HcsnSupervisorActionV1::Status
        ]
    );
    assert_eq!(commands[1], commands[0].status());
    local.fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn hcsn_tampered_retention_and_provider_drift_stay_unresolved_without_contact()
-> anyhow::Result<()> {
    let local = EngineeringHost::new().await?;
    let host = AgentdAutomationEffectHost::open(&local.fixture.identity, &local.file)?;
    prepare_effect(&local.fixture, local.now, &local.intent).await?;
    let grant = signed_final_use(&local.intent, local.now, &local.signer)?;
    host.execute(
        &local.fixture.store,
        &local.intent,
        tests::WIRE,
        &grant,
        "hcsn-host-dispatch",
        local.now + 5,
    )
    .await?;
    let digest = local.intent.digest()?;
    let retained = local
        .store
        .join("taskflow-requests")
        .join(format!("{}.json", digest.as_str()));
    let bytes = fs::read(&retained)?;
    let mut value: serde_json::Value = serde_json::from_slice(&bytes)?;
    value["wire_payload"] = serde_json::json!("substituted");
    fs::write(&retained, serde_json::to_vec(&value)?)?;
    assert!(matches!(
        host.reconcile(
            &local.fixture.store,
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
            local.now + 6
        )
        .await?,
        AgentdAutomationEffectReconcileOutcome::Indeterminate
    ));
    fs::write(&retained, bytes)?;
    let hardlink = local.store.join("request-hardlink");
    fs::hard_link(&retained, &hardlink)?;
    assert!(matches!(
        host.reconcile(
            &local.fixture.store,
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
            local.now + 7
        )
        .await?,
        AgentdAutomationEffectReconcileOutcome::Indeterminate
    ));
    let mut different_provider = local
        .fixture
        .store
        .authorized_taskflow_effect_attempt(
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
        )
        .await?
        .context("retained provider identity")?;
    different_provider.provider_effect_key = Some(
        ProviderEffectKey::for_operation(
            "provider:other",
            &local.intent.run_id,
            &local.intent.step_id,
        )
        .map_err(|error| anyhow::anyhow!("{error:?}"))?,
    );
    assert!(matches!(
        host.provider_intent(&different_provider),
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(local.contacts()?, 1);
    assert_eq!(host.authority.capacity()?.used_nonces, 1);
    local.fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_terminal_after_stale_fence_settles_without_another_provider_lookup()
-> anyhow::Result<()> {
    let local = EngineeringHost::new().await?;
    let host = AgentdAutomationEffectHost::open(&local.fixture.identity, &local.file)?;
    prepare_effect(&local.fixture, local.now, &local.intent).await?;
    let grant = signed_final_use(&local.intent, local.now, &local.signer)?;
    host.execute(
        &local.fixture.store,
        &local.intent,
        tests::WIRE,
        &grant,
        "hcsn-host-dispatch",
        local.now + 5,
    )
    .await?;
    let stale = TaskFlowFence::new(
        local.fixture.identity.agent_id.clone(),
        "stale-owner",
        /*owner_epoch*/ 2,
        /*generation*/ 1,
        "stale-fence",
    )?;
    let terminal = AuthorizedEffectProviderReceipt {
        outcome: AuthorizedEffectOutcome::Failed,
        receipt_digest: Sha256Digest::for_bytes(b"durable-terminal-after-lost-owner"),
    };
    // The registered recovery owner records its terminal evidence before the
    // stale projection fence refuses settlement, preserving a real recovery gap.
    assert!(
        local
            .fixture
            .store
            .recover_authorized_taskflow_effect(
                &local.intent.run_id,
                &local.intent.step_id,
                local.intent.attempt,
                &stale,
                AuthorizedEffectRecovery::Observed(terminal.clone()),
                local.now + 6
            )
            .await
            .is_err()
    );
    local.reply(HcsnJobStateV1::Unknown)?;
    let AgentdAutomationEffectReconcileOutcome::Observed(receipt) = host
        .reconcile(
            &local.fixture.store,
            &local.intent.run_id,
            &local.intent.step_id,
            local.intent.attempt,
            local.now + 7,
        )
        .await?
    else {
        anyhow::bail!("durable terminal was discarded");
    };
    assert_eq!(
        (
            receipt.observation,
            receipt.final_outcome,
            receipt.receipt_digest
        ),
        (
            Some(TaskFlowStepObservation::Indeterminate),
            Some(TaskFlowReconcileOutcome::Failed),
            Some(terminal.receipt_digest)
        )
    );
    assert_eq!(
        local.contacts()?,
        1,
        "terminal local evidence must not perform fresh status I/O"
    );
    assert_eq!(
        local
            .fixture
            .store
            .taskflow_run(&local.intent.run_id)
            .await?
            .context("run")?
            .state,
        TaskFlowRunState::Failed
    );
    local.fixture.store.close().await;
    Ok(())
}
