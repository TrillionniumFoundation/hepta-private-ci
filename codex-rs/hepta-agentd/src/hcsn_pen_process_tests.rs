//! A stopped, locally authorized Pen owner followed by three isolated readers.
//! A reader receives public verification pins over stdin, never a writer lease.
//! The frozen withdrawal snapshot is local to this test. Live Replay authority
//! is resolved from the original Memory store on each use.
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts as art;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_neuron::HcsnPenPredictionV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::AgentdSharedReplayHostV1;
use crate::HcsnPenPhaseProfileV1;
use crate::SharedTerminalCellError;
use crate::authbus_ingress::now_ms;
use crate::intuition_policy::shared_terminal_runtime_tests::support::owners::public_artifact_trust;

use super::Fixture;
use super::MODEL;
use super::PenTestResult;
use super::ROWS;
use super::WitnessMode;
use super::digest;
use super::id;
use super::load;
use super::pen_prediction;
use super::publish;
use super::support::frozen_manifest;

const SELECTOR: &str = "shared_terminal_runtime::pen_tests::process::pen_readers_exit_reopen_next_then_observe_revocation";
const CHILD: &str = "HEPTA_TEST_PEN_PUBLIC_READER";
const WITHDRAWALS: &str = "withdrawals.snapshot";

#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct PublicPins {
    parent: u32,
    verifying_key: [u8; 32],
    trust_time: u64,
    trust: [u8; 32],
    head: [u8; 32],
    predecessor: [u8; 32],
    published: u64,
    expires: u64,
    signature: Vec<u8>,
    scope: [u8; 32],
    withdrawal_head: [u8; 32],
    withdrawal_file: [u8; 32],
    withdrawal_size: usize,
    manifest: [u8; 32],
    policy: Sha256Digest,
    replay_use: [u8; 32],
    first_output: [u8; 32],
}

fn output_pin(prediction: &HcsnPenPredictionV1) -> [u8; 32] {
    let mut bytes = prediction.spike_count.to_le_bytes().to_vec();
    for logit in prediction.logits {
        bytes.extend(logit.to_le_bytes());
    }
    *Digest32::of_bytes(&bytes).as_array()
}

async fn produce() -> PenTestResult<(tempfile::TempDir, PublicPins, SharedExperienceUseV1)> {
    let (mut fixture, config) = Fixture::with_artifact_pins(WitnessMode::Writable).await;
    let published = publish(&mut fixture, MODEL, |_| {}).await;
    let owner = &fixture
        .owner
        .as_ref()
        .ok_or("missing original owner")?
        .artifacts;
    let trust = owner.trust_digest();
    let snapshot = art::write_dataset_withdrawal_snapshot_beneath(
        fixture.root.path(),
        WITHDRAWALS,
        owner.withdrawal_registry(),
        config.storage_binding,
    )?;
    assert_eq!(snapshot.records, 0);
    assert_eq!(
        published.signed_head.withdrawal_scope_digest,
        snapshot.scope_digest
    );
    assert_eq!(published.signed_head.binding, snapshot.binding);
    fixture.state.mark_app_server_ready()?;
    let task = fixture.start();
    let model = load(&fixture, &published).await;
    let first = pen_prediction(&fixture, &published, model, &ROWS[12..73]).await?;
    fixture.cancellation.cancel();
    task.await??;

    let witness = &published.signed_head.witness;
    let pins = PublicPins {
        parent: std::process::id(),
        verifying_key: config.trust.head_signers[0].verifying_key,
        trust_time: config.now,
        trust: *trust.as_array(),
        head: *witness.head_digest.as_array(),
        predecessor: *witness.predecessor_head_digest.as_array(),
        published: witness.issued_at,
        expires: witness.expires_at,
        signature: published.signed_head.signature.to_vec(),
        scope: *snapshot.scope_digest.as_array(),
        withdrawal_head: *snapshot.head_digest.as_array(),
        withdrawal_file: *snapshot.file_digest.as_array(),
        withdrawal_size: snapshot.encoded_bytes,
        manifest: *first.manifest_digest.as_array(),
        policy: published.source.policy_id().clone(),
        replay_use: *HcsnPenPhaseProfileV1::source_use_digest(&published.source)?.as_array(),
        first_output: output_pin(&first.prediction),
    };
    Arc::try_unwrap(fixture.source)
        .map_err(|_| "source still in use")?
        .close()
        .await;
    Ok((fixture.root, pins, published.source))
}

impl PublicPins {
    fn current_reader(&self) -> PenTestResult<art::ArtifactOwnerCurrentReaderV1> {
        let scope = Digest32::from_array(self.scope);
        let trust = public_artifact_trust(self.verifying_key, scope, self.trust_time)?;
        let floor = art::SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope,
            binding: digest("native-artifact-binding"),
            witness: art::RegistryHeadWitnessV1 {
                registry_id: trust.registry_id.clone(),
                generation: Generation::new(1)?,
                head_digest: Digest32::from_array(self.head),
                predecessor_head_digest: Digest32::from_array(self.predecessor),
                authority_epoch: 1,
                signer_id: id("native-artifact-authority"),
                signing_key_digest: Digest32::of_bytes(&self.verifying_key),
                issued_at: self.published,
                expires_at: self.expires,
            },
            signature: self.signature.as_slice().try_into()?,
        };
        Ok(art::ArtifactOwnerCurrentReaderV1::open_existing(
            "artifacts",
            trust,
            floor,
            now_ms()?,
        )?)
    }

    fn withdrawals(&self) -> PenTestResult<art::DatasetWithdrawalRegistry> {
        let expected = art::DatasetWithdrawalSnapshotReceiptV1 {
            binding: digest("native-artifact-binding"),
            scope_digest: Digest32::from_array(self.scope),
            head_digest: Digest32::from_array(self.withdrawal_head),
            file_digest: Digest32::from_array(self.withdrawal_file),
            records: 0,
            encoded_bytes: self.withdrawal_size,
        };
        Ok(art::read_dataset_withdrawal_snapshot(
            File::open(WITHDRAWALS)?,
            expected,
        )?)
    }

    fn current(
        &self,
        reader: &art::ArtifactOwnerCurrentReaderV1,
    ) -> PenTestResult<art::VerifiedCurrentRegistryViewV1> {
        let view = reader.current_registry_view(now_ms()?)?;
        assert_eq!(view.trust_digest(), Digest32::from_array(self.trust));
        assert_eq!(view.receipt().head_digest, Digest32::from_array(self.head));
        let record = view
            .registry()
            .manifest(&id("native-pen-frozen-model"))
            .ok_or("missing model")?;
        assert_eq!(record.kind, art::ArtifactKind::Model);
        assert_eq!(record.support_digest, Digest32::from_array(self.manifest));
        assert_eq!(record.content_digest, Digest32::of_bytes(MODEL));
        Ok(view)
    }
}

// Only the existing test store is opened. This is the normal Memory opener,
// which may perform SQLite initialization. The readers never grant or revoke.
async fn open_source(root: &Path) -> PenTestResult<CognitiveStore> {
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let layout = fleet
        .layout()
        .agent(&AgentId::parse("00000000-0000-4000-8000-000000000031")?);
    assert!(layout.cognitive_root().is_dir());
    Ok(CognitiveStore::open(&layout).await?)
}

async fn consume(pins: &PublicPins, phase: &str, store: Arc<CognitiveStore>) -> PenTestResult<()> {
    let reader = pins.current_reader()?;
    let view = pins.current(&reader)?;
    let withdrawals = pins.withdrawals()?;
    let consumer = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
    let replay = AgentdSharedReplayHostV1::new(
        store,
        FederationConsumerAccess::new(
            consumer.clone(),
            codex_hepta_memory::workspace_binding_digest(
                &std::env::current_dir()?.join("workspace"),
            ),
        ),
        "native.terminal".into(),
        consumer,
    )?;
    let permitted = replay.read_source(&pins.policy).await;
    if phase == "revoked" {
        assert!(matches!(
            permitted,
            Err(SharedTerminalCellError::Source(
                CognitiveStoreError::AccessDenied(_)
            ))
        ));
        let _confirmed = pins.current(&reader)?;
        return Ok(());
    }
    let source = permitted?;
    assert_eq!(
        HcsnPenPhaseProfileV1::source_use_digest(&source)?,
        Digest32::from_array(pins.replay_use)
    );
    let validated =
        withdrawals.admit_manifest(frozen_manifest(MODEL, &source, pins.published), now_ms()?)?;
    assert_eq!(
        validated.manifest_digest,
        Digest32::from_array(pins.manifest)
    );
    assert_eq!(validated.authority, AuthorityPosture::DENY_ALL);
    let manifest = view
        .registry()
        .manifest(&validated.manifest.artifact_id)
        .ok_or("absent pinned model")?
        .clone();
    let receipt = view.receipt();
    let snapshot = format!(
        "artifacts/registries/{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    );
    let payload = format!(
        "artifacts/payloads/{}-{}.bin",
        manifest.artifact_id, manifest.content_digest
    );
    let candidate = art::load_pinned_candidate(
        File::open(snapshot)?,
        File::open(payload)?,
        art::PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest,
        },
    )?;
    let model = HcsnPenPhaseV1::load(candidate.bytes(), validated.manifest.bytes_digest)?;
    let mut cache = art::RevalidatingCandidate::new(candidate);

    let row = match phase {
        "first" => &ROWS[12..73],
        "next" => &ROWS[73..134],
        _ => return Err("invalid Pen test phase".into()),
    };
    let same = replay.read_source(&pins.policy).await?;
    assert!(same == source);
    let current = pins
        .withdrawals()?
        .admit_manifest(validated.manifest.clone(), now_ms()?)?;
    assert_eq!(current, validated);
    let output = cache.with_current(pins.current(&reader)?, |_| model.predict(&row[2..18]))??;
    if phase == "first" {
        assert_eq!(output_pin(&output), pins.first_output);
    }
    assert_eq!(output.spike_count, u16::from_le_bytes([row[19], row[20]]));
    for (logit, bytes) in output.logits.iter().zip(row[21..].chunks_exact(4)) {
        assert!((*logit - f32::from_le_bytes(bytes.try_into()?)).abs() <= 0.003);
    }
    Ok(())
}

async fn reader_process(tag: &str) -> PenTestResult<()> {
    let (phase, pin) = tag.split_once('/').ok_or("missing public input pin")?;
    assert!(matches!(phase, "first" | "next" | "revoked"));
    let mut bytes = Vec::new();
    std::io::stdin().lock().take(4097).read_to_end(&mut bytes)?;
    assert!(bytes.len() <= 4096);
    assert!(Digest32::of_bytes(&bytes).to_string() == pin);
    let pins: PublicPins = serde_json::from_slice(&bytes)?;
    assert_ne!(pins.parent, std::process::id());
    let store = Arc::new(open_source(&std::env::current_dir()?).await?);
    consume(&pins, phase, Arc::clone(&store)).await?;
    Arc::try_unwrap(store)
        .map_err(|_| "reader kept original source")?
        .close()
        .await;
    eprintln!("PEN_PROCESS_READER {phase}");
    Ok(())
}

fn run_reader(root: &Path, bytes: &[u8], phase: &str) -> PenTestResult<u32> {
    let pin = Digest32::of_bytes(bytes);
    let mut child = Command::new(std::env::current_exe()?)
        .args([
            "--exact",
            SELECTOR,
            "--ignored",
            "--nocapture",
            "--test-threads",
            "1",
        ])
        .current_dir(root)
        .env_clear()
        .env(CHILD, format!("{phase}/{pin}"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let pid = child.id();
    let sent = child
        .stdin
        .take()
        .ok_or("child input pipe")?
        .write_all(bytes);
    let output = child.wait_with_output()?;
    sent?;
    assert!(
        output.status.success(),
        "Pen reader {phase} did not complete"
    );
    let expected = format!("PEN_PROCESS_READER {phase}");
    assert_eq!(
        String::from_utf8_lossy(&output.stderr)
            .lines()
            .filter(|line| *line == expected)
            .count(),
        1
    );
    Ok(pid)
}

#[tokio::test]
#[ignore = "opt in to separate OS processes reading the local signed Pen model"]
async fn pen_readers_exit_reopen_next_then_observe_revocation() -> PenTestResult<()> {
    if let Some(tag) = std::env::var_os(CHILD) {
        return reader_process(tag.to_str().ok_or("test phase encoding")?).await;
    }
    assert_ne!(&ROWS[14..30], &ROWS[75..91]);
    assert_eq!(
        Digest32::of_bytes(MODEL).to_string(),
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
    );
    assert_eq!(
        Digest32::of_bytes(ROWS).to_string(),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"
    );
    let (root, pins, original) = Box::pin(produce()).await?;
    let packet = serde_json::to_vec(&pins)?;
    assert!(packet.len() <= 4096);
    let first = run_reader(root.path(), &packet, "first")?;
    let next = run_reader(root.path(), &packet, "next")?;
    assert_ne!(first, next);

    let owner = open_source(&root.path().canonicalize()?).await?;
    owner.revalidate_shared_experience(&original).await?;
    let access = CognitiveAccess::agent_private(owner.owner_agent_id().clone());
    owner.revoke_shared_experience(&access, &original).await?;
    owner.close().await;

    let revoked = run_reader(root.path(), &packet, "revoked")?;
    assert_ne!(revoked, first);
    assert_ne!(revoked, next);
    assert!(now_ms()? < pins.expires);
    println!(
        "PEN_PROCESS actors=1 reader_exits=3 current_readers=3 first_equal=true next_distinct=true replay_revoked=true source=access_denied predictions=3 authority=deny_all"
    );
    Ok(())
}
