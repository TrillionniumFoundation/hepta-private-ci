//! Actual HCSN forward and ordinary native task1 settlement under development
//! credentials. A fixture readiness signal is not a live App Server consumer;
//! test identities and balances establish no production payment authority.

use std::fs;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AutomationStore;
use codex_hepta_contracts::HcsnPenTaskResultV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;

use crate::AutomationEffectObservation;
use crate::AutomationEffectSnapshot;
use crate::HcsnPenModelErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as RuntimeError;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::automation_effect_host::AgentdAutomationEffectHost;
use crate::automation_effect_host::pon_control_tests::NativeControlFixture;
use crate::automation_effect_host::pon_native_interop_tests::native;
use crate::automation_effect_host::pon_native_interop_tests::native_binary;
use crate::automation_effect_host::tests::effect_intent;
use crate::automation_effect_host::tests::hex;
use crate::automation_effect_host::tests::prepare_effect_for_owner;
use crate::automation_effect_host::tests::signed_final_use;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;

// This module is nested under the existing Pen owner tests so its publication
// helper retains the original private artifact owner and synthetic credentials.
use super::support as pen;
use crate::automation_effect_host::pon_native_interop_tests::native_effect_configuration;
use crate::automation_effect_host::pon_native_interop_tests::require_native_stored_exact;

fn context_digest(value: &serde_json::Value, field: &str) -> anyhow::Result<[u8; 32]> {
    let text = value
        .as_str()
        .ok_or_else(|| anyhow::anyhow!("missing {field}"))?;
    anyhow::ensure!(
        text.len() == 64
            && text
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "invalid {field}"
    );
    let mut digest = [0_u8; 32];
    for (index, byte) in digest.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[index * 2..index * 2 + 2], 16)?;
    }
    Ok(digest)
}

fn chain_hash(tag: &[u8], parts: &[&[u8]]) -> [u8; 32] {
    let mut hash = Sha256::new();
    hash.update(b"TRNM-PON1\0");
    hash.update(
        u16::try_from(tag.len())
            .expect("bounded development tag")
            .to_le_bytes(),
    );
    hash.update(tag);
    for part in parts {
        hash.update(
            u32::try_from(part.len())
                .expect("bounded development part")
                .to_le_bytes(),
        );
        hash.update(part);
    }
    hash.finalize().into()
}

fn development_key(index: u64) -> SigningKey {
    SigningKey::from_bytes(&chain_hash(b"DEV-ONLY-KEY", &[&index.to_le_bytes()]))
}

// Exact existing PNX1 legacy codec for the three ordinary development task
// transactions. The native binary owns signature and state-transition checks.
fn transaction(
    network: &[u8; 32],
    signer: &SigningKey,
    nonce: u64,
    tag: u8,
    payload: &[u8],
) -> Vec<u8> {
    assert!(matches!((tag, payload.len()), (2, 80) | (4 | 5, 64)));
    let mut bytes = b"PNX1".to_vec();
    bytes.extend_from_slice(network);
    bytes.extend_from_slice(&signer.verifying_key().to_bytes());
    bytes.extend_from_slice(&nonce.to_le_bytes());
    bytes.extend_from_slice(&2_000_u64.to_le_bytes());
    bytes.extend_from_slice(&1_000_000_u64.to_le_bytes());
    bytes.push(tag);
    bytes.extend_from_slice(
        &u16::try_from(payload.len())
            .expect("task payload")
            .to_le_bytes(),
    );
    bytes.extend_from_slice(payload);
    bytes.extend_from_slice(&signer.sign(&chain_hash(b"tx-sign", &[&bytes])).to_bytes());
    bytes
}

struct ModelEvidence {
    root: Option<PathBuf>,
}

impl ModelEvidence {
    fn from_env(case: &str) -> anyhow::Result<Self> {
        anyhow::ensure!(
            matches!(case, "repository" | "cell-fetched"),
            "unknown model evidence case"
        );
        let Some(root) = std::env::var_os("HEPTA_PON_NATIVE_TEST_EVIDENCE_DIR") else {
            return Ok(Self { root: None });
        };
        let root = PathBuf::from(root);
        anyhow::ensure!(
            root.is_absolute(),
            "native evidence directory must be absolute"
        );
        let root = root.join(case);
        fs::create_dir_all(&root)?;
        Ok(Self { root: Some(root) })
    }

    fn write(&self, name: &str, bytes: &[u8]) -> anyhow::Result<()> {
        let Some(root) = &self.root else {
            return Ok(());
        };
        // Cases use separate directories. Every rerun still needs a fresh
        // outer directory so an earlier failure's original bytes are preserved.
        let mut file = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(root.join(name))?;
        file.write_all(bytes)?;
        file.sync_all()?;
        Ok(())
    }
}

async fn make_packet(
    binary: &Path,
    common: &[String],
    root: &Path,
    name: &str,
    timestamp: u64,
    transactions: &[Vec<u8>],
    evidence: &ModelEvidence,
) -> anyhow::Result<Vec<u8>> {
    let transactions_file = root.join(format!("{name}-transactions.json"));
    fs::write(
        &transactions_file,
        serde_json::to_vec(&transactions.iter().map(|tx| hex(tx)).collect::<Vec<_>>())?,
    )?;
    let packet_file = root.join(format!("{name}.bin"));
    native(
        binary,
        common,
        "make",
        &[
            "--transactions".to_string(),
            transactions_file.to_string_lossy().into_owned(),
            "--timestamp".to_string(),
            timestamp.to_string(),
            "--output".to_string(),
            packet_file.to_string_lossy().into_owned(),
        ],
        None,
    )
    .await?;
    let packet = fs::read(packet_file)?;
    anyhow::ensure!(
        !packet.is_empty()
            && packet.len() <= codex_hepta_automation::MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES,
        "native task packet bound"
    );
    evidence.write(&format!("hcsn-{name}-packet.bin"), &packet)?;
    Ok(packet)
}

async fn dispatch(
    fixture: &Fixture,
    store: &AutomationStore,
    control: &NativeControlFixture,
    scope: &Sha256Digest,
    key: &SigningKey,
    run: &str,
    packet: &[u8],
) -> anyhow::Result<(
    AutomationEffectSnapshot,
    AuthorizedEffectIntent,
    SignedFinalUseGrant,
)> {
    let now = crate::authbus_ingress::now_ms()?;
    let mut intent = effect_intent(scope);
    intent.run_id = run.to_string();
    intent.subject_id = fixture.identity.agent_id.as_str().to_string();
    intent.payload_digest = Sha256Digest::for_bytes(packet);
    prepare_effect_for_owner(&fixture.identity, store, now, &intent).await?;
    let grant = signed_final_use(&intent, now, key)?;
    let started = Instant::now();
    let result = control
        .client
        .automation_execute_effect(
            intent.clone(),
            packet,
            grant.clone(),
            format!("{run}:dispatch"),
        )
        .await;
    eprintln!(
        "real-hcsn-native-control phase={run} elapsed_ms={} result={result:?}",
        started.elapsed().as_millis()
    );
    let receipt = result?;
    assert_eq!(receipt.observation, AutomationEffectObservation::Succeeded);
    Ok((receipt, intent, grant))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires an independently identified HEPTA_PON_NATIVE_TEST_BINARY; development credentials only"]
async fn native_cli_hcsn_forward_output_is_accepted_by_same_owner_task1_route() -> anyhow::Result<()>
{
    hcsn_forward_task1(
        pen::MODEL,
        "repository",
        json!({"kind":"repository-fixture"}),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires HEPTA_PON_NATIVE_TEST_BINARY and an explicit HEPTA_PON_FETCHED_MODEL_FILE; no fixture fallback"]
async fn native_cli_hcsn_fetched_model_is_accepted_by_same_owner_task1_route() -> anyhow::Result<()>
{
    let path = PathBuf::from(std::env::var("HEPTA_PON_FETCHED_MODEL_FILE")?).canonicalize()?;
    let file = fs::File::open(&path)?;
    let expected_len = u64::try_from(pen::MODEL.len())?;
    anyhow::ensure!(
        file.metadata()?.is_file() && file.metadata()?.len() == expected_len,
        "fetched model must have the pinned model's exact length"
    );
    let mut bytes = Vec::with_capacity(pen::MODEL.len());
    file.take(expected_len + 1).read_to_end(&mut bytes)?;
    anyhow::ensure!(
        bytes.len() == pen::MODEL.len(),
        "fetched model changed length while reading"
    );
    let observed_sha256 = Digest32::of_bytes(&bytes).to_string();
    hcsn_forward_task1(
        &bytes,
        "cell-fetched",
        json!({
            "kind":"required-pinned-fetched-file","path":path,
            "observed_file_sha256":observed_sha256,"observed_file_bytes":bytes.len()
        }),
    )
    .await
}

async fn hcsn_forward_task1(
    model_bytes: &[u8],
    evidence_case: &str,
    model_source: serde_json::Value,
) -> anyhow::Result<()> {
    let evidence = ModelEvidence::from_env(evidence_case)?;
    let (binary, binary_sha256) = native_binary()?;
    assert_eq!(
        Digest32::of_bytes(model_bytes).to_string(),
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
    );
    assert_eq!(
        Digest32::of_bytes(pen::ROWS).to_string(),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"
    );
    evidence.write("hcsn-model-bytes.bin", model_bytes)?;
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let store = AutomationStore::open(&fixture.identity.layout).await?;
    fixture.state.attach_automation_store(store.clone())?;
    let root = fixture.identity.layout.automation_root().to_path_buf();
    let chain_store = root.join("hcsn-native-development-store");
    let common = vec![
        "--development".to_string(),
        "--store".to_string(),
        chain_store.to_string_lossy().into_owned(),
        "--state-backend".to_string(),
        "legacy-v2".to_string(),
        "--genesis-time".to_string(),
        "1".to_string(),
        "--evaluation-policy".to_string(),
        "legacy-first-two-v3".to_string(),
        "--task-profile".to_string(),
        "legacy-task-v1".to_string(),
        "--model-profile".to_string(),
        "linear-expert-dev-v1".to_string(),
        "--workers".to_string(),
        "1".to_string(),
    ];
    let status = native(&binary, &common, "status", &[], None).await?;
    evidence.write("hcsn-initial-status.json", &status)?;
    let status: serde_json::Value = serde_json::from_slice(&status)?;
    let network = context_digest(&status["result"]["network"], "network")?;
    let parameters = context_digest(&status["result"]["parameters"], "parameters")?;
    let owner = development_key(0);
    let provider = development_key(1);
    let owner_id = owner.verifying_key().to_bytes();
    let provider_id = provider.verifying_key().to_bytes();
    let budget = 12_345_u64;
    let deadline = 6_u64;
    let task = chain_hash(
        b"task-instance-v3",
        &[
            &network,
            &parameters,
            &owner_id,
            &1_u64.to_le_bytes(),
            &provider_id,
            &budget.to_le_bytes(),
            &deadline.to_le_bytes(),
        ],
    );
    let reserve_payload = [
        task.as_slice(),
        &provider_id,
        &budget.to_le_bytes(),
        &deadline.to_le_bytes(),
    ]
    .concat();
    let timestamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
    let reserve = make_packet(
        &binary,
        &common,
        &root,
        "reservation",
        timestamp,
        &[transaction(&network, &owner, 1, 2, &reserve_payload)],
        &evidence,
    )
    .await?;

    let scope = Sha256Digest::for_bytes(b"hcsn-native-task1-same-agentd-owner");
    let (config, key) =
        native_effect_configuration(&root, &binary, &binary_sha256, &chain_store, &scope)?;
    fixture
        .state
        .attach_automation_effect_host(Arc::new(AgentdAutomationEffectHost::open(
            &fixture.identity,
            &config,
        )?))?;
    let publication = pen::publish(&mut fixture, model_bytes, |_| {}).await;
    let manifest = &publication.manifest;
    let manifest_observation = json!({
        "schema":"hepta-artifact-manifest-field-observation-v1",
        "representation":"diagnostic fields, not the owner's canonical wire encoding",
        "artifact_id":manifest.artifact_id.as_str(),"kind":format!("{:?}", manifest.kind),
        "generation":manifest.generation.get(),"provenance_mode":format!("{:?}", manifest.provenance_mode),
        "source_dataset_digests":manifest.source_dataset_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "lineage_digests":manifest.lineage_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "predecessor_ids":manifest.predecessor_ids.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "rollback_predecessor":manifest.rollback_predecessor.as_ref().map(ToString::to_string),
        "bytes_digest":manifest.bytes_digest.to_string(),"encoded_size_bytes":manifest.encoded_size_bytes,
        "training_code_digest":manifest.training_code_digest.to_string(),
        "runtime_tuple_digest":manifest.runtime_tuple_digest.to_string(),
        "device_profile_digest":manifest.device_profile_digest.to_string(),
        "objective_class_digest":manifest.objective_class_digest.to_string(),
        "compatibility_digest":manifest.compatibility_digest.to_string(),
        "schema_profile_digest":manifest.schema_profile_digest.to_string(),
        "normalization_digest":manifest.normalization_digest.to_string(),
        "producer_id":manifest.producer_id.as_str(),"created_at":manifest.created_at,"expires_at":manifest.expires_at,
    });
    evidence.write(
        "hcsn-artifact-manifest-fields.json",
        &serde_json::to_vec_pretty(&manifest_observation)?,
    )?;
    evidence.write(
        "hcsn-owner-registry-snapshot.bin",
        &fs::read(&publication.snapshot)?,
    )?;
    fixture.state.mark_app_server_ready()?; // Explicit readiness fixture, no model-provider claim.
    let owner_task = fixture.start();
    let control = NativeControlFixture::bind(Arc::clone(&fixture.state)).await?;
    let (reserved, _, _) = dispatch(
        &fixture,
        &store,
        &control,
        &scope,
        &key,
        "native-hcsn-task-reserve",
        &reserve,
    )
    .await?;

    let model = pen::load(&fixture, &publication).await;
    let points: [u8; 16] = pen::ROWS[14..30]
        .try_into()
        .expect("first frozen raw input");
    evidence.write("hcsn-forward-input.bin", &points)?;
    let forward_started = Instant::now();
    let Reply::PenPhasePrediction(output) = fixture
        .handle
        .call(Request::PredictPenPhase {
            model: model.clone(),
            points,
        })
        .await?
    else {
        anyhow::bail!("native owner did not return its real prediction");
    };
    let forward_elapsed_ns = forward_started.elapsed().as_nanos();
    assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(output.artifact_id, publication.manifest.artifact_id);
    assert_eq!(output.input_digest, Digest32::of_bytes(&points));
    let mut raw_output = Vec::with_capacity(42);
    for value in output.prediction.logits {
        raw_output.extend_from_slice(&value.to_le_bytes());
    }
    raw_output.extend_from_slice(&output.prediction.spike_count.to_le_bytes());
    assert_eq!(raw_output.len(), 42);
    let raw_output_sha256: [u8; 32] = Sha256::digest(&raw_output).into();
    evidence.write("hcsn-forward-output.bin", &raw_output)?;
    let result = HcsnPenTaskResultV1 {
        network,
        parameters,
        task_id: task,
        artifact_id_sha256: Sha256::digest(output.artifact_id.as_str().as_bytes()).into(),
        model_sha256: Sha256::digest(model_bytes).into(),
        manifest_sha256: context_digest(
            &json!(output.manifest_digest.to_string()),
            "manifest digest",
        )?,
        input_sha256: Sha256::digest(points).into(),
        output: raw_output
            .as_slice()
            .try_into()
            .expect("exact HCSN output width"),
    };
    let envelope = result.encode()?;
    assert_eq!(HcsnPenTaskResultV1::decode(&envelope)?, result);
    let result_commitment = result.commitment()?;
    assert_eq!(result_commitment, Sha256Digest::for_bytes(&envelope));
    let output_sha256 = context_digest(&json!(result_commitment.as_str()), "result commitment")?;
    evidence.write("hcsn-result-envelope.bin", &envelope)?;
    let forward = json!({
        "schema":"hepta-hcsn-native-task1-forward-observation-v1",
        "evidence_case":evidence_case,"model_source":model_source.clone(),
        "agent_id":fixture.identity.agent_id.as_str(),"spawn_generation":fixture.identity.spawn_generation,
        "model_sha256":Digest32::of_bytes(model_bytes).to_string(),"manifest_digest":output.manifest_digest.to_string(),
        "input_hex":hex(&points),"input_sha256":output.input_digest.to_string(),
        "output_encoding":"10-f32-le-logits-then-u16-le-spike-count","output_hex":hex(&raw_output),
        "output_sha256":hex(&raw_output_sha256),"forward_elapsed_ns":forward_elapsed_ns,"predicted_class":output.prediction.class(),
        "artifact_id":output.artifact_id.as_str(),"artifact_id_sha256":hex(&result.artifact_id_sha256),
        "network":hex(&network),"parameters":hex(&parameters),
        "result_envelope_schema":"HCPENR01","result_envelope_bytes":envelope.len(),
        "result_envelope_sha256":result_commitment.as_str(),
        "task_id":hex(&task),"actual_numeric_forward":true,"test_credentials":true,
        "live_customer_consumption_verified":false,"production_payment":false
    });
    evidence.write(
        "hcsn-forward-observation.json",
        &serde_json::to_vec_pretty(&forward)?,
    )?;
    eprintln!("real-hcsn-forward {forward}");

    let result_payload = [task.as_slice(), &output_sha256].concat();
    let provider_receipt = transaction(&network, &provider, 1, 4, &result_payload);
    let customer_acceptance = transaction(&network, &owner, 2, 5, &result_payload);
    let accept_tx_id = chain_hash(b"tx-id", &[&customer_acceptance]);
    let acceptance = make_packet(
        &binary,
        &common,
        &root,
        "acceptance",
        timestamp + 1,
        &[provider_receipt, customer_acceptance],
        &evidence,
    )
    .await?;
    let (accepted, intent, grant) = dispatch(
        &fixture,
        &store,
        &control,
        &scope,
        &key,
        "native-hcsn-task-accept",
        &acceptance,
    )
    .await?;
    let raw_observation = native(
        &binary,
        &common,
        "packet-status",
        &["--packet-stdin".to_string()],
        Some(&acceptance),
    )
    .await?;
    evidence.write("hcsn-task1-packet-status.json", &raw_observation)?;
    require_native_stored_exact(&raw_observation)?;
    let parsed: serde_json::Value = serde_json::from_slice(&raw_observation)?;
    assert_eq!(
        parsed["result"]["accepted_task"],
        json!({
            "schema_version":1,"task_id":hex(&task),"owner":hex(&owner_id),"provider":hex(&provider_id),
            "output_sha256":hex(&output_sha256),"accept_tx_id":hex(&accept_tx_id),
            "accepted_in_exact_packet":true,"current_status":"settled"
        })
    );

    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await?;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points
            })
            .await,
        Err(RuntimeError::PenPhase(HcsnPenModelErrorV1::Source(_)))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase { model, points })
            .await,
        Err(RuntimeError::Binding("model is not resident"))
    ));
    // Historical exact-packet retention remains readable after source revoke;
    // this read grants neither a second forward nor a second payment.
    let before_replay_raw = native(&binary, &common, "status", &[], None).await?;
    evidence.write(
        "hcsn-before-terminal-replay-status.json",
        &before_replay_raw,
    )?;
    let before_replay: serde_json::Value = serde_json::from_slice(&before_replay_raw)?;
    let replay_started = Instant::now();
    let replay = control
        .client
        .automation_execute_effect(
            intent,
            &acceptance,
            grant,
            "native-hcsn-task-accept:dispatch".to_string(),
        )
        .await?;
    eprintln!(
        "real-hcsn-native-control phase=terminal-replay elapsed_ms={}",
        replay_started.elapsed().as_millis()
    );
    assert_eq!(replay, accepted);
    let after_replay_raw = native(&binary, &common, "status", &[], None).await?;
    evidence.write("hcsn-after-terminal-replay-status.json", &after_replay_raw)?;
    let after_replay: serde_json::Value = serde_json::from_slice(&after_replay_raw)?;
    for field in [
        "network",
        "parameters",
        "genesis",
        "tip",
        "height",
        "chainwork_hex",
        "state_root",
        "generation",
        "state_keys",
        "stored_blocks",
        "events",
    ] {
        assert!(
            !before_replay["result"][field].is_null(),
            "missing native status field {field}"
        );
        assert_eq!(
            before_replay["result"][field], after_replay["result"][field],
            "terminal replay changed {field}"
        );
    }
    let summary = json!({
        "schema":"hepta-hcsn-native-task1-development-interop-v1","binary_sha256":binary_sha256,
        "evidence_case":evidence_case,"model_source":model_source,
        "model_sha256":Digest32::of_bytes(model_bytes).to_string(),"output_sha256":hex(&output_sha256),
        "raw_output_sha256":hex(&raw_output_sha256),"result_envelope_bytes":envelope.len(),
        "output_commitment_scope":"canonical_hcsn_task_result_v1",
        "task_id":hex(&task),"accept_tx_id":hex(&accept_tx_id),"reservation_effect":reserved,"acceptance_effect":accepted,
        "reservation_packet_sha256":Sha256Digest::for_bytes(&reserve).as_str(),
        "acceptance_packet_sha256":Sha256Digest::for_bytes(&acceptance).as_str(),
        "same_agentd_state":true,"actual_numeric_forward":true,"source_revoke_blocks_new_forward":true,
        "native_task1_development_settled":true,"effect_receipt_scope":"local_packet_retention",
        "terminal_replay_native_state_unchanged":true,"per_account_balance_readback_verified":false,
        "reservation_model_input_contract_precommitted":false,
        "live_customer_consumption_verified":false,"independent_operators_verified":false,"production_payment":false
    });
    evidence.write(
        "hcsn-task1-interop-summary.json",
        &serde_json::to_vec_pretty(&summary)?,
    )?;
    eprintln!("real-hcsn-native-task1 {summary}");
    control.close().await?;
    fixture.cancellation.cancel();
    owner_task.await??;
    store.close().await;
    Ok(())
}
