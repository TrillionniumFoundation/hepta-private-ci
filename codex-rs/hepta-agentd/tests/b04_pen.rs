//! Opt-in test of Pen advice as a read-only input to an ordinary Agentd turn.
//! The test is the explicit model caller. The child receives only fixture text.
#![cfg(unix)]

use std::fs::File;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use app_test_support::MockResponsesConfig;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::HcsnPenModelErrorV1;
use codex_hepta_agentd::HcsnPenModelPredictionV1;
use codex_hepta_agentd::HcsnPenPhaseProfileV1;
use codex_hepta_agentd::PublishedHcsnPenPhaseModelV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeModelV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_learning_artifacts as art;
use codex_hepta_memory as memory;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/fleet.rs"]
mod fleet;
#[allow(dead_code, reason = "only the artifact owner and clock are needed")]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[allow(dead_code, reason = "the caller uses the public Replay host directly")]
#[path = "../src/hcsn_pen_runtime_test_support.rs"]
mod pen;

// The publication helper uses this namespace only for the native millisecond clock.
use owners as authbus_ingress;
use owners::TestResult;
use owners::digest;

fn id(name: &str) -> StableId {
    owners::id(name).expect("fixture ID")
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

struct PenInput<'a> {
    publication: &'a pen::Publication,
    host: AgentdSharedReplayHostV1,
    owner: art::LearningArtifactOwnerService,
    model: PublishedHcsnPenPhaseModelV1,
}

impl<'a> PenInput<'a> {
    async fn open(
        publication: &'a pen::Publication,
        source: &Arc<memory::CognitiveStore>,
        agent: &fleet::AgentFixture,
        owner: art::LearningArtifactOwnerService,
    ) -> TestResult<Self> {
        let host = AgentdSharedReplayHostV1::new(
            Arc::clone(source),
            memory::FederationConsumerAccess::new(
                agent.agent_id.clone(),
                memory::workspace_binding_digest(&agent.workspace),
            ),
            "native.terminal".into(),
            agent.agent_id.clone(),
        )?;
        let model = host
            .load_pen_phase(
                &owner,
                publication.manifest.clone(),
                publication.source.policy_id(),
                File::open(&publication.snapshot)?,
                File::open(&publication.payload)?,
            )
            .await?;
        Ok(Self {
            publication,
            host,
            owner,
            model,
        })
    }

    async fn submit(
        &mut self,
        label: &str,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
    ) -> TestResult<Option<Vec<HcsnPenModelPredictionV1>>> {
        assert_eq!(
            Digest32::of_bytes(pen::ROWS),
            "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10".parse()?
        );
        assert_eq!(pen::ROWS.len(), 12 + 8 * 61);
        let mut batch = Vec::new();
        let mut maximum = 0.0_f32;
        for row in pen::ROWS[12..].chunks_exact(/*chunk_size*/ 61) {
            let points: [u8; 16] = row[2..18].try_into()?;
            let output = match self
                .host
                .predict_pen_phase(&mut self.model, &self.owner, &points)
                .await
            {
                Ok(output) => output,
                Err(HcsnPenModelErrorV1::Source(SharedTerminalCellError::Source(
                    memory::CognitiveStoreError::AccessDenied(_),
                ))) if batch.is_empty() => return Ok(None),
                Err(error) => return Err(error.into()),
            };
            assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(output.input_digest, Digest32::of_bytes(&points));
            assert_eq!(output.artifact_id, self.publication.manifest.artifact_id);
            assert_eq!(
                output.prediction.spike_count,
                u16::from_le_bytes([row[19], row[20]])
            );
            let reference: [f32; 10] = std::array::from_fn(|i| {
                let offset = 21 + 4 * i;
                f32::from_le_bytes(row[offset..offset + 4].try_into().expect("one logit"))
            });
            assert_eq!(
                reference[usize::from(output.prediction.class())],
                reference[usize::from(row[18])]
            );
            for (actual, expected) in output.prediction.logits.iter().zip(reference) {
                assert!((actual - expected).abs() <= 0.003);
                maximum = maximum.max((actual - expected).abs());
            }
            batch.push(output);
        }
        assert_eq!(batch.len(), 8);
        let result = driver
            .run(
                control,
                NativeAdmission {
                    request_id: label.to_owned(),
                    maximum_in_flight: 1,
                },
                prompt(label, &batch),
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await?;
        assert!(result.succeeded());
        let record = control.native_record(label).ok_or("dispatch missing")?;
        assert_eq!(record.observation.as_ref(), Some(&result));
        let dispatch = record.dispatch.as_ref().ok_or("authority missing")?;
        assert_eq!(dispatch.codex_authority_epoch, Some(9));
        assert_eq!(dispatch.codex_revocation_revision, Some(1));
        assert!(
            dispatch
                .codex_authority_witness_sha256
                .as_ref()
                .is_some_and(|s| s.len() == 64)
        );
        println!("pen_turn label={label} max_scalar_logit_abs={maximum}");
        Ok(Some(batch))
    }
}

fn prompt(label: &str, rows: &[HcsnPenModelPredictionV1]) -> String {
    let classes = rows
        .iter()
        .map(|r| r.prediction.class())
        .collect::<Vec<_>>();
    let logits = rows
        .iter()
        .flat_map(|r| r.prediction.logits)
        .flat_map(f32::to_le_bytes)
        .collect::<Vec<_>>();
    let digest = Digest32::of_bytes(&logits);
    format!("Summarize synthetic Pen observations {label} classes {classes:?} digest {digest}.")
}

const FIRST: &str = "pen-first";
const NEXT: &str = "pen-next";
const STOP: &str = "pen-revoked";

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "explicit local Pen and supervised Agentd integration"]
async fn pen_advice_reopens_for_ordinary_turn_and_stops_on_revoke() -> TestResult<()> {
    let mut fleet = fleet::FleetHarness::new()?;
    let agent = fleet.register("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12", "pen-consumer")?;
    let provider = responses::start_mock_server().await;
    MockResponsesConfig::new(&provider.uri()).write(agent.layout.home_root())?;
    let replies = [FIRST, NEXT].map(|label| {
        responses::sse(vec![
            responses::ev_assistant_message(label, "observed"),
            responses::ev_completed(label),
        ])
    });
    let observed = responses::mount_sse_sequence(&provider, replies.into()).await;
    fleet.start(&agent)?;
    let (_, before) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    assert!(before.ready && !before.fenced);

    let root = tempfile::tempdir()?;
    let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(root.path().join("source-fleet"))?
        .layout()
        .agent(&source_id);
    let access = memory::CognitiveAccess::agent_private(source_id);
    let artifact_config =
        owners::new_artifact_config(&root.path().join("artifacts"), owners::now_ms()?)?;
    let artifacts = art::LearningArtifactOwnerService::open(artifact_config.clone())?;
    let mut fixture = Fixture {
        root,
        identity: agent,
        source: Arc::new(memory::CognitiveStore::open(&layout).await?),
        artifact_config,
        owner: Some(Owner { artifacts }),
    };
    let publication = pen::publish(&mut fixture, pen::MODEL, |_| {}).await;
    assert_eq!(
        publication.manifest.bytes_digest,
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74".parse()?
    );
    let agent = &fixture.identity;
    let owner = fixture.owner.take().ok_or("owner missing")?.artifacts;
    let mut input = PenInput::open(&publication, &fixture.source, agent, owner).await?;
    let (authorizer, issuer) = effect::start(
        &fixture.root.path().join("effect"),
        agent.agent_id.to_string(),
        /*expected_claims*/ 2,
    )
    .await?;
    let authorizer = Arc::new(authorizer);
    let make_driver = |generation| -> TestResult<AppServerModelDriver> {
        Ok(AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: agent.layout.agentd_control_socket().to_path_buf(),
            agent_id: agent.agent_id.clone(),
            generation,
            model: "gpt-5.2".to_owned(),
            timeout: Duration::from_secs(/*secs*/ 20),
        })?
        .with_turn_start_authorizer(authorizer.clone()))
    };
    let journal = fixture.root.path().join("pen.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    let first = input
        .submit(FIRST, &make_driver(1)?, &mut control)
        .await?
        .ok_or("first denied")?;
    let saved = control.native_record(FIRST).ok_or("first missing")?.clone();
    assert_eq!(observed.requests().len(), 1);
    drop(input);
    drop(fixture.source);
    drop(control);

    fleet.supervisor.stop(&agent.agent_id, Instant::now())?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
        loop {
            let report = fleet.supervisor.tick(Instant::now());
            assert!(report.faults.is_empty(), "{:?}", report.faults);
            if fleet
                .supervisor
                .snapshot(&agent.agent_id)
                .is_some_and(|s| !s.active)
                && fleet
                    .registry
                    .load()?
                    .agent(&agent.agent_id)
                    .is_some_and(|record| record.lifecycle.lifecycle == AgentLifecycle::Stopped)
            {
                return Ok::<(), anyhow::Error>(());
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 25)).await;
        }
    })
    .await??;
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (_, after) = fleet
        .wait_new_spawn(agent, /*previous_generation*/ 1)
        .await?;
    assert_ne!(before.process_id, after.process_id);
    assert!(after.ready && !after.fenced);
    let generation = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|s| s.spawn_generation)
        .ok_or("no successor")?;
    assert!(generation > 1);
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    source
        .revalidate_shared_experience(&publication.source)
        .await?;
    let mut config = fixture.artifact_config;
    assert!(config.required_current_head.is_some());
    config.now = owners::now_ms()?;
    let owner = art::LearningArtifactOwnerService::open(config)?;
    let mut input = PenInput::open(&publication, &source, agent, owner).await?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    let driver = make_driver(generation)?;
    let next = input
        .submit(NEXT, &driver, &mut control)
        .await?
        .ok_or("next denied")?;
    assert_eq!(first, next);
    for (a, b) in first.iter().zip(&next) {
        assert_eq!(
            a.prediction.logits.map(f32::to_bits),
            b.prediction.logits.map(f32::to_bits)
        );
    }
    let second = control.native_record(NEXT).ok_or("second missing")?.clone();
    assert_eq!(saved.request.worker_generation, 1);
    assert_eq!(second.request.worker_generation, generation);
    issuer.await??;
    let requests = observed.requests();
    assert_eq!(requests.len(), 2);
    for ((request, label), batch) in requests.iter().zip([FIRST, NEXT]).zip([&first, &next]) {
        // Reconstruct the evidence independently of the prompt builder.
        let mut classes = Vec::new();
        let mut bytes = Vec::new();
        for row in batch {
            classes.push(row.prediction.class());
            for logit in row.prediction.logits {
                bytes.extend_from_slice(&logit.to_bits().to_le_bytes());
            }
        }
        let evidence = Digest32::of_bytes(&bytes);
        let expected = format!("{label} classes {classes:?} digest {evidence}.");
        assert!(
            request
                .message_input_texts("user")
                .iter()
                .any(|part| part.contains(&expected))
        );
        println!(
            "pen_capture label={label} rows={} logit_bytes={} digest={evidence}",
            batch.len(),
            bytes.len()
        );
    }

    source
        .revoke_shared_experience(&access, &publication.source)
        .await?;
    assert_eq!(input.submit(STOP, &driver, &mut control).await?, None);
    let points = pen::ROWS[14..30].try_into()?;
    assert!(matches!(
        input
            .host
            .predict_pen_phase(&mut input.model, &input.owner, &points)
            .await,
        Err(HcsnPenModelErrorV1::Pin(
            art::PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(control.native_record(STOP).is_none());
    drop(input);
    drop(source);
    drop(control);
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    assert!(control.native_record(STOP).is_none());
    let sends = provider
        .received_requests()
        .await
        .ok_or("capture disabled")?
        .into_iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .count();
    assert_eq!(sends, 2);
    println!(
        "pen_ordinary rows_per_load={} generation={generation} sends={sends} bytes={} model_generation={} denied=true unavailable=true",
        first.len(),
        publication.manifest.encoded_size_bytes,
        publication.manifest.generation.get()
    );
    Ok(())
}
