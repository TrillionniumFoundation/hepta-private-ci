//! Unix integration fixture. Only the frozen public task reference may be
//! delivered. Native inference, model selection and Replay confer no grants.
use std::collections::BTreeSet;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AutomationEffectObservation;
use codex_hepta_agentd::MAX_AUTOMATION_EFFECT_WIRE_BYTES;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowDefinition;
use codex_hepta_automation::TaskFlowEdgeSpec;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowNodeKind;
use codex_hepta_automation::TaskFlowNodeSpec;
use codex_hepta_automation::TaskFlowStepState;
use codex_hepta_automation::TaskFlowTransition;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_supervisor::AgentCommand;
use codex_hepta_supervisor::AgentRelease;
use codex_hepta_types::Digest32;
use codex_model_provider::HttpProviderEffectConfig;
use codex_model_provider::HttpProviderEffectContractAttestation;
use codex_model_provider::PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::Request;
use wiremock::ResponseTemplate;
use wiremock::matchers::body_bytes;
use wiremock::matchers::header;
use wiremock::matchers::method;
use wiremock::matchers::path;

use super::FIRST;
use super::fleet;
use super::owners;

const WIRE: &[u8] = br#"{"chain_source":"660e56ddb933c9a30740599d86ea932d07dc6f5e","configuration_sha256":"587164e594fbd9e10024e563671529886934c4c227035c72268cbd852327a002","manifest_sha256":"5c1cff9c48852a7f42d7e69a7dc7545f3d31579b4486a53d208a7cca184a1308","packet_bytes":57412,"packet_sha256":"53279b321e4a1db820fec95b59daaadc720f9369a1ef27aee3c6bab34d51ad21","role":"task","schema":"hepta-pon-local-reference-v1","target_block":"1db59e0f4ad4cebbbad427ddad9474b840a112b227d0bc2bb13b041c8dddd1ef"}"#;
const REF_SHA: &str = "38afba218685f3641feb64c8e50e1819876de1a1971134993514fa2991189422";
const PROVIDER: &str = "provider/b04-local-v1";
const DESTINATION: &str = "local:pon-reference";
const SIGNER: &str = "b04-test-only";
const COMMIT: &str = "b04-stage-reference";
const STEP: &str = "stage";

fn scope() -> Sha256Digest {
    Sha256Digest::for_bytes(b"local-pon-reference-v1")
}

fn save_new(file: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut handle = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(file)?;
    handle.write_all(bytes)?;
    handle.sync_all()?;
    File::open(file.parent().ok_or(std::io::ErrorKind::InvalidInput)?)?.sync_all()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn clock() -> Result<u64> {
    owners::now_ms().map_err(|_| anyhow::anyhow!("fixture clock"))
}

fn run_for(record: &NativeRunRecord) -> Result<String> {
    ensure!(record.request.request_id == FIRST);
    ensure!(record.request.worker_generation == 1);
    ensure!(
        record.observation.as_ref().is_some_and(
            codex_hepta_infer_worker_host::native_app_server::NativeRunOutput::succeeded
        )
    );
    let dispatch = record.dispatch.as_ref().context("no native dispatch")?;
    ensure!(dispatch.codex_authority_epoch == Some(9));
    ensure!(dispatch.codex_revocation_revision == Some(1));
    ensure!(
        dispatch
            .codex_authority_witness_sha256
            .as_ref()
            .is_some_and(|s| s.len() == 64)
    );
    // The grant's request digest covers the run ID. Keep all native bytes local.
    let digest = Sha256Digest::for_bytes(&serde_json::to_vec(record)?);
    Ok(format!("b04-{}", digest.as_str()))
}

pub(super) struct Stage {
    server: MockServer,
    signer: SigningKey,
    spool: PathBuf,
}

impl Stage {
    pub(super) async fn start(
        fleet: &mut fleet::FleetHarness,
        agent: &fleet::AgentFixture,
        root: &Path,
    ) -> Result<Self> {
        ensure!(WIRE.len() == 474 && WIRE.len() <= MAX_AUTOMATION_EFFECT_WIRE_BYTES);
        ensure!(Sha256Digest::for_bytes(WIRE).as_str() == REF_SHA);
        let root = root.canonicalize()?.join("test-only-pon");
        std::fs::DirBuilder::new().mode(0o700).create(&root)?;
        let server = MockServer::start().await;
        ensure!(server.address().ip().is_loopback());
        let contract = HttpProviderEffectConfig {
            dispatch_url: format!("{}/stage", server.uri()),
            lookup_url_template: format!("{}/read/{{key}}", server.uri()),
            headers: http::HeaderMap::new(),
            timeout: Duration::from_secs(2),
            contract_id: "b04-local-reference".into(),
            attestation: None,
        };
        let digest = contract.contract_sha256().map_err(anyhow::Error::msg)?;
        let statement =
            HttpProviderEffectContractAttestation::statement_for(&contract.contract_id, &digest, 1);
        // Public, deterministic test-only material, never written as credentials.
        let attester = SigningKey::from_bytes(&[101; 32]);
        let signer = SigningKey::from_bytes(&[103; 32]);
        let revocations = root.join("test-revocations.json");
        save_new(
            &revocations,
            &serde_json::to_vec(&FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            })?,
        )?;
        let host = root.join("test-host.json");
        let config = json!({
            "schema_version": 1, "provider_scope": PROVIDER,
            "destination_id": DESTINATION, "final_use_scope_sha256": scope().as_str(),
            "dispatch_url": contract.dispatch_url, "lookup_url_template": contract.lookup_url_template,
            "headers": {}, "timeout_ms": 2000, "contract_id": contract.contract_id,
            "contract_sha256": digest.as_str(), "contract_authority_epoch": 1,
            "contract_signature_hex": hex(&attester.sign(&statement).to_bytes()),
            "contract_verifying_key_hex": hex(&attester.verifying_key().to_bytes()),
            "final_use_signer_id": SIGNER,
            "final_use_verifying_key_hex": hex(&signer.verifying_key().to_bytes()),
            "final_use_revocations_file": revocations,
        });
        save_new(&host, &serde_json::to_vec(&config)?)?;
        let command = AgentCommand::new(
            fleet::agentd_binary()?,
            vec![
                "--automation-effect-host-file".into(),
                host.into_os_string(),
            ],
        )?;
        fleet.start_release(agent, AgentRelease::new("b04-pon-local", command)?)?;
        Ok(Self {
            server,
            signer,
            spool: root.join("reference.json"),
        })
    }

    // The supervisor has observed a stopped child. Hold the same exclusive
    // writer lock while preparing one local TaskFlow, release it before spawn.
    pub(super) async fn prepare(
        &self,
        agent: &fleet::AgentFixture,
        record: &NativeRunRecord,
    ) -> Result<AuthorizedEffectIntent> {
        let effect = AuthorizedEffectIntent {
            run_id: run_for(record)?,
            step_id: STEP.into(),
            attempt: 1,
            operation_id: "pon.stage".into(),
            subject_id: agent.agent_id.to_string(),
            destination_id: DESTINATION.into(),
            payload_digest: Sha256Digest::for_bytes(WIRE),
            final_use_scope_digest: scope(),
            policy_generation: 1,
            expected_predecessor_digest: None,
            dependencies: Vec::new(),
            compensation_for: None,
        };
        let writer = OpenOptions::new()
            .read(true)
            .write(true)
            .open(agent.layout.writer_lock())?;
        writer.try_lock().context("stopped fixture writer")?;
        let store = AutomationStore::open(&agent.layout).await?;
        let fence = TaskFlowFence::new(agent.agent_id.clone(), "b04-owner", 1, 1, "b04-fence")?;
        let def = TaskFlowDefinition::new(
            "b04-reference",
            1,
            STEP,
            vec![
                TaskFlowNodeSpec::effect(STEP, "pon.stage", "pon-stage-v1"),
                TaskFlowNodeSpec::new("saved", TaskFlowNodeKind::TerminalSuccess),
                TaskFlowNodeSpec::new("failed", TaskFlowNodeKind::TerminalFailure),
            ],
            vec![
                TaskFlowEdgeSpec::new(STEP, "saved"),
                TaskFlowEdgeSpec::new(STEP, "failed"),
            ],
            vec![effect.operation_id.clone()],
            scope(),
        )?;
        let now = clock()?;
        store
            .register_taskflow_definition(&def, &fence, now)
            .await?;
        let run = &effect.run_id;
        store
            .create_taskflow_run(
                run,
                &def.workflow_id,
                def.version,
                def.definition_digest(),
                FIRST,
                now,
            )
            .await?;
        let claim = store.claim_taskflow_run(run, &fence, now, 60_000).await?;
        let start = TaskFlowCommand::new(
            run,
            "b04-start",
            fence.clone(),
            claim.revision,
            TaskFlowTransition::Start,
            now,
        )?;
        store.apply_taskflow_command(&start).await?;
        let digest = effect.digest()?;
        store
            .prepare_taskflow_step(
                run,
                STEP,
                1,
                &fence,
                &digest,
                &effect.payload_digest,
                "b04-prepare",
                now,
            )
            .await?;
        let claimed = store
            .claim_taskflow_step(
                run,
                STEP,
                1,
                &fence,
                &digest,
                &effect.payload_digest,
                "b04-claim",
                now,
            )
            .await?;
        ensure!(claimed.receipt.state == TaskFlowStepState::Claimed);
        store.close().await;
        drop(writer);
        Ok(effect)
    }

    pub(super) async fn deliver(
        &self,
        client: &AgentdClient,
        effect: AuthorizedEffectIntent,
        reopened: &NativeRunRecord,
    ) -> Result<()> {
        ensure!(effect.run_id == run_for(reopened)?);
        ensure!(!self.spool.try_exists()?);
        ensure!(
            self.server
                .received_requests()
                .await
                .context("recording")?
                .is_empty()
        );
        let key = ProviderEffectKey::for_operation(PROVIDER, &effect.run_id, STEP)
            .map_err(|e| anyhow::anyhow!("local provider key: {e:?}"))?;
        let ack = json!({
            "effect_key": key.as_str(), "payload_sha256": REF_SHA,
            "provider_operation_id_sha256": Sha256Digest::for_bytes(key.as_str().as_bytes()).as_str(),
            "status": "completed",
        });
        let path_out = self.spool.clone();
        Mock::given(method("POST"))
            .and(path("/stage"))
            .and(header(PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER, key.as_str()))
            .and(body_bytes(WIRE.to_vec()))
            .respond_with(move |request: &Request| {
                if save_new(&path_out, &request.body).is_err() {
                    return ResponseTemplate::new(500);
                }
                ResponseTemplate::new(200).set_body_json(&ack)
            })
            .expect(1)
            .mount(&self.server)
            .await;
        let now = clock()?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: SIGNER.into(),
            authority_epoch: 9,
            grant_id: "b04-stage-only".into(),
            nonce: Digest32::of_bytes(effect.run_id.as_bytes()).into_array(),
            binding: effect.final_use_binding()?,
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 30_000,
        };
        let signature = self
            .signer
            .sign(&grant.signing_bytes()?)
            .to_bytes()
            .to_vec();
        let signed = SignedFinalUseGrant { grant, signature };
        let receipt = client
            .automation_execute_effect(effect.clone(), WIRE, signed.clone(), COMMIT.into())
            .await?;
        ensure!(receipt.observation == AutomationEffectObservation::Succeeded);
        ensure!(receipt.run_id == effect.run_id && receipt.step_id == STEP && receipt.attempt == 1);
        ensure!(receipt.receipt_digest.is_some());
        self.check().await?;
        // Agentd reads the already terminal receipt before any new dispatch.
        let prior = client
            .automation_execute_effect(effect, WIRE, signed, COMMIT.into())
            .await?;
        ensure!(prior == receipt);
        self.check().await?;
        eprintln!("B04_LOCAL_REFERENCE first_reloaded=true terminal_replay=true deliveries=1");
        Ok(())
    }

    pub(super) async fn read_staged_reference(&self) -> Result<Vec<u8>> {
        self.check().await?;
        let wire = std::fs::read(&self.spool)?;
        ensure!(wire == WIRE);
        Ok(wire)
    }

    pub(super) async fn check(&self) -> Result<()> {
        ensure!(
            self.server
                .received_requests()
                .await
                .context("recording")?
                .len()
                == 1
        );
        ensure!(std::fs::read(&self.spool)? == WIRE);
        Ok(())
    }
}
