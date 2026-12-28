//! Explicit test caller of the Replay host. All publications are independent
//! generation-one fixtures, with no dispatch, adoption or training claim.
#![cfg(unix)]

use std::fs::File;
use std::io::Read;
use std::sync::Arc;

use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::HcsnPenModelErrorV1;
use codex_hepta_agentd::HcsnPenPhaseProfileV1;
use codex_hepta_agentd::PublishedHcsnPenPhaseModelV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeModelV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts as art;
use codex_hepta_memory as memory;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[allow(
    dead_code,
    reason = "register a test consumer without starting a daemon"
)]
#[path = "support/fleet.rs"]
mod fleet;
#[allow(dead_code, reason = "only local test owners are used")]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[allow(dead_code, reason = "the caller uses the public Replay host")]
#[path = "../src/hcsn_pen_runtime_test_support.rs"]
mod pen;

use owners as authbus_ingress;
use owners::TestResult;
use owners::digest;

const SIZE: usize = 10_664;

fn id(value: &str) -> StableId {
    owners::id(value).expect("test ID")
}

struct Owner {
    artifacts: art::LearningArtifactOwnerService,
}

struct Fixture {
    root: tempfile::TempDir,
    identity: fleet::AgentFixture,
    source: Arc<memory::CognitiveStore>,
    artifact_config: art::LearningArtifactOwnerServiceConfigV1,
    owner: Option<Owner>,
}

fn consumer(
    source: &Arc<memory::CognitiveStore>,
    agent: &fleet::AgentFixture,
) -> TestResult<AgentdSharedReplayHostV1> {
    Ok(AgentdSharedReplayHostV1::new(
        Arc::clone(source),
        memory::FederationConsumerAccess::new(
            agent.agent_id.clone(),
            memory::workspace_binding_digest(&agent.workspace),
        ),
        "native.terminal".into(),
        agent.agent_id.clone(),
    )?)
}

async fn load(
    host: &AgentdSharedReplayHostV1,
    owner: &art::LearningArtifactOwnerService,
    publication: &pen::Publication,
) -> Result<PublishedHcsnPenPhaseModelV1, HcsnPenModelErrorV1> {
    host.load_pen_phase(
        owner,
        publication.manifest.clone(),
        publication.source.policy_id(),
        File::open(&publication.snapshot).expect("signed snapshot"),
        File::open(&publication.payload).expect("published payload"),
    )
    .await
}

struct Panel<'a> {
    reference: HcsnPenPhaseV1,
    dev: &'a [u8; 128],
    expected: Digest32,
}

async fn evaluate(
    host: &AgentdSharedReplayHostV1,
    owner: &art::LearningArtifactOwnerService,
    publication: &pen::Publication,
    model: &mut PublishedHcsnPenPhaseModelV1,
    panel: &Panel<'_>,
) -> TestResult<(Digest32, Digest32)> {
    let mut logits = Vec::new();
    let original = pen::ROWS[12..]
        .chunks_exact(/*chunk_size*/ 61)
        .map(|row| (&row[2..18], Some(u16::from_le_bytes([row[19], row[20]]))));
    let extra = panel
        .dev
        .chunks_exact(/*chunk_size*/ 16)
        .map(|row| (row, None));
    for (row, spike_count) in original.chain(extra) {
        let points: [u8; 16] = row.try_into()?;
        let expected = panel.reference.predict(&points)?;
        let actual = host.predict_pen_phase(model, owner, &points).await?;
        assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(actual.artifact_id, publication.manifest.artifact_id);
        assert_eq!(actual.input_digest, Digest32::of_bytes(&points));
        assert_eq!(actual.prediction.spike_count, expected.spike_count);
        if let Some(count) = spike_count {
            assert_eq!(actual.prediction.spike_count, count);
        }
        assert_eq!(actual.prediction.class(), expected.class());
        assert_eq!(
            actual.prediction.logits.map(f32::to_bits),
            expected.logits.map(f32::to_bits)
        );
        for logit in actual.prediction.logits {
            assert!(logit.is_finite());
            logits.extend_from_slice(&logit.to_le_bytes());
        }
    }
    let batch = 8 * 10 * 4;
    assert_eq!(logits.len(), 2 * batch);
    let (original, extra) = logits.split_at(batch);
    let dev = Digest32::of_bytes(extra);
    assert_eq!(dev, panel.expected);
    Ok((Digest32::of_bytes(original), dev))
}

async fn exercise(
    slot: usize,
    payload: &[u8],
    expected: Digest32,
    dev: &[u8; 128],
    reference_logits: Digest32,
) -> TestResult<(Digest32, Digest32)> {
    assert_eq!(Digest32::of_bytes(payload), expected);
    let panel = Panel {
        reference: HcsnPenPhaseV1::load(payload, expected)?,
        dev,
        expected: reference_logits,
    };
    let mut fleet = fleet::FleetHarness::new()?;
    let identity = fleet.register(
        &format!("018f4f72-5f8f-7cc1-8f55-{slot:012}"),
        "pen-readback",
    )?;
    let root = tempfile::tempdir()?;
    let source_id = AgentId::parse(&format!("00000000-0000-4000-8000-{slot:012}"))
        .map_err(|e| e.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(root.path().join("source"))?
        .layout()
        .agent(&source_id);
    let access = memory::CognitiveAccess::agent_private(source_id);
    let artifact_config =
        owners::new_artifact_config(&root.path().join("artifacts"), owners::now_ms()?)?;
    let artifacts = art::LearningArtifactOwnerService::open(artifact_config.clone())?;
    let mut fixture = Fixture {
        root,
        identity,
        source: Arc::new(memory::CognitiveStore::open(&layout).await?),
        artifact_config,
        owner: Some(Owner { artifacts }),
    };
    let publication = pen::publish(&mut fixture, payload, |_| {}).await;
    let source_use = HcsnPenPhaseProfileV1::source_use_digest(&publication.source)?;
    assert_eq!(publication.manifest.bytes_digest, expected);
    assert_eq!(publication.manifest.generation.get(), 1);
    assert_eq!(publication.manifest.encoded_size_bytes, SIZE as u64);
    let pin = fixture
        .artifact_config
        .required_current_head
        .clone()
        .ok_or("signed head missing")?;
    let owner = fixture.owner.take().ok_or("missing owner")?.artifacts;
    let current = owner.current_registry_view(owners::now_ms()?)?;
    assert_eq!(current.receipt().head_digest, pin.witness.head_digest);
    let entry = current
        .registry()
        .manifest(&publication.manifest.artifact_id)
        .ok_or("registration missing")?;
    assert_eq!(entry.content_digest, expected);
    assert_eq!(entry.generation, publication.manifest.generation);
    let host = consumer(&fixture.source, &fixture.identity)?;
    let mut model = load(&host, &owner, &publication).await?;
    let (first, dev_first) = evaluate(&host, &owner, &publication, &mut model, &panel).await?;
    drop(model);
    drop(host);
    drop(owner);
    drop(fixture.source);

    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    source
        .revalidate_shared_experience(&publication.source)
        .await?;
    let mut config = fixture.artifact_config;
    config.now = owners::now_ms()?;
    let owner = art::LearningArtifactOwnerService::open(config.clone())?;
    let restored = owner.current_registry_view(owners::now_ms()?)?;
    assert_eq!(current.receipt(), restored.receipt());
    assert_eq!(current.witness_digest(), restored.witness_digest());
    assert_eq!(current.trust_digest(), restored.trust_digest());
    let host = consumer(&source, &fixture.identity)?;
    let mut model = load(&host, &owner, &publication).await?;
    let (second, dev_second) = evaluate(&host, &owner, &publication, &mut model, &panel).await?;
    assert_eq!(first, second);
    assert_eq!(dev_first, dev_second);

    source
        .revoke_shared_experience(&access, &publication.source)
        .await?;
    let points: [u8; 16] = pen::ROWS[14..30].try_into()?;
    assert!(matches!(
        host.predict_pen_phase(&mut model, &owner, &points).await,
        Err(HcsnPenModelErrorV1::Source(
            SharedTerminalCellError::Source(memory::CognitiveStoreError::AccessDenied(_))
        ))
    ));
    assert!(matches!(
        host.predict_pen_phase(&mut model, &owner, &points).await,
        Err(HcsnPenModelErrorV1::Pin(
            art::PinnedCandidateLoadError::Unavailable
        ))
    ));
    drop(model);
    drop(host);
    drop(owner);
    drop(source);

    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    assert!(matches!(
        source
            .revalidate_shared_experience(&publication.source)
            .await,
        Err(memory::CognitiveStoreError::AccessDenied(_))
    ));
    config.now = owners::now_ms()?;
    let owner = art::LearningArtifactOwnerService::open(config)?;
    let host = consumer(&source, &fixture.identity)?;
    assert!(matches!(
        load(&host, &owner, &publication).await,
        Err(HcsnPenModelErrorV1::Source(
            SharedTerminalCellError::Source(memory::CognitiveStoreError::AccessDenied(_))
        ))
    ));
    let head = pin.witness.head_digest;
    println!(
        "p8_trial slot={slot} model={expected} source={source_use} head={head} first={first} second={second} dev_first={dev_first} dev_second={dev_second} rows=16 generation=1 denied=true unavailable=true reopen_denied=true"
    );
    Ok((first, dev_first))
}

#[tokio::test]
#[ignore = "requires an explicit pinned numeric readback sequence"]
async fn readback_authorized_pen_publications() -> TestResult<()> {
    assert_eq!(
        Digest32::of_bytes(pen::ROWS),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10".parse()?
    );
    assert_eq!(pen::ROWS.len(), 12 + 8 * 61);
    let mut dev = [0_u8; 128];
    let mut points = File::open(std::env::var("HEPTA_PEN_INTEGRATION_POINTS")?)?;
    points.read_exact(&mut dev)?;
    assert_eq!(points.read(&mut [0_u8; 1])?, 0);
    let expected_dev: Digest32 = std::env::var("HEPTA_PEN_INTEGRATION_POINT_PIN")?.parse()?;
    assert_eq!(Digest32::of_bytes(&dev), expected_dev);
    let mut results = std::collections::BTreeMap::new();
    for record in std::env::var("HEPTA_PEN_INTEGRATION_RESULTS")?.split(',') {
        let (key, value) = record.split_once('=').ok_or("missing result")?;
        let model = key.parse::<Digest32>()?;
        let output = value.parse::<Digest32>()?;
        assert!(results.insert(model.to_string(), output).is_none());
    }
    assert_eq!(results.len(), 6);
    let mut input = File::open(std::env::var("HEPTA_PEN_INTEGRATION_FILE")?)?;
    let pins = std::env::var("HEPTA_PEN_INTEGRATION_PINS")?;
    let pins = pins
        .split(',')
        .map(str::parse::<Digest32>)
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(pins.len(), 9);
    let mut payload = [0_u8; SIZE];
    let mut seen = std::collections::BTreeMap::new();
    for (index, pin) in pins.into_iter().enumerate() {
        input.read_exact(&mut payload)?;
        assert!(payload[..8704] == pen::MODEL[..8704]);
        if index == 0 {
            assert!(payload.as_slice() == pen::MODEL);
        }
        let reference = *results
            .get(&pin.to_string())
            .ok_or("missing expected logits")?;
        let output = exercise(index + 1, &payload, pin, &dev, reference).await?;
        if let Some(prior) = seen.insert(pin.to_string(), output) {
            assert_eq!(prior, output);
        }
    }
    assert_eq!(input.read(&mut [0_u8; 1])?, 0);
    assert_eq!(seen.len(), results.len());
    println!("p8_total slots=9 distinct={} predictions=288", seen.len());
    Ok(())
}
