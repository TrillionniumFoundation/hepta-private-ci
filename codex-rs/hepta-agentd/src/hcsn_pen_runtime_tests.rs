//! Real owner tasks, durable signed registry files and raw numeric inference.

use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

#[path = "hcsn_pen_runtime_test_support.rs"]
mod support;
use support::MODEL;
use support::ROWS;
use support::TestResult;
use support::load;
use support::publish;

#[path = "hcsn_pen_runtime_rejection_tests.rs"]
mod rejection;

impl AsRef<crate::SharedTerminalRuntimeHandleV1> for Fixture {
    fn as_ref(&self) -> &crate::SharedTerminalRuntimeHandleV1 {
        &self.handle
    }
}

#[derive(Debug, Eq, PartialEq)]
struct PenRow {
    points: [u8; 16],
    manifest: Digest32,
    class: u8,
    spikes: u16,
    logits: [u32; 10],
}

async fn evaluate_pen_rows(
    fixture: &Fixture,
    publication: &support::Publication,
    model: &crate::SharedTerminalRuntimeModelV1,
) -> (Vec<PenRow>, f32) {
    assert_eq!(
        Digest32::of_bytes(MODEL),
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
            .parse()
            .expect("model SHA")
    );
    assert_eq!(
        Digest32::of_bytes(ROWS),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"
            .parse()
            .expect("raw rows SHA")
    );
    assert_eq!(ROWS.len(), 12 + 8 * 61);
    let mut rows = Vec::new();
    let mut maximum = 0.0_f32;
    for row in ROWS[12..].chunks_exact(/*chunk_size*/ 61) {
        let points: [u8; 16] = row[2..18].try_into().expect("raw coordinates");
        let Reply::PenPhasePrediction(output) = fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points,
            })
            .await
            .expect("actual native phase evaluation")
        else {
            panic!("expected logits")
        };
        assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(output.artifact_id, publication.manifest.artifact_id);
        assert_eq!(output.input_digest, Digest32::of_bytes(&points));
        assert_eq!(
            output.prediction.spike_count,
            u16::from_le_bytes([row[19], row[20]])
        );
        let reference_logits: [f32; 10] = std::array::from_fn(|index| {
            let offset = 21 + index * 4;
            f32::from_le_bytes([
                row[offset],
                row[offset + 1],
                row[offset + 2],
                row[offset + 3],
            ])
        });
        // The frozen scalar reference has an exact tie on row 1313.
        // Different native libm implementations may select either tied class.
        assert_eq!(
            reference_logits[usize::from(output.prediction.class())],
            reference_logits[usize::from(row[18])]
        );
        for (actual, reference) in output.prediction.logits.iter().zip(reference_logits) {
            assert!(actual.is_finite());
            maximum = maximum.max((actual - reference).abs());
        }
        rows.push(PenRow {
            points,
            manifest: output.manifest_digest,
            class: output.prediction.class(),
            spikes: output.prediction.spike_count,
            logits: output.prediction.logits.map(f32::to_bits),
        });
    }
    assert_eq!(rows.len(), 8);
    assert!(maximum <= 0.003);
    (rows, maximum)
}

#[tokio::test]
async fn pen_signed_cold_load_executes_raw_cells_and_source_revocation_destroys_handle()
-> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await?;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await?;
    let (rows, maximum) = evaluate_pen_rows(&fixture, &publication, &model).await;
    println!(
        "native owner raw rows={} max_scalar_logit_abs={maximum}",
        rows.len()
    );
    let mut other = Fixture::new(WitnessMode::Writable).await;
    other.state.mark_app_server_ready().expect("other ready");
    let other_task = other.start();
    assert!(matches!(
        other
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Ok(Reply::PenPhasePrediction(_))
    ));
    other.cancellation.cancel();
    other_task
        .await
        .expect("other join")
        .expect("other shutdown");
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await
        .expect("real source revoke");
    assert!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert!(fixture.handle.call(publication.request()?).await.is_err());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    Ok(())
}

#[tokio::test]
async fn pen_manifest_queue_and_shared_resident_capacity_are_bounded() -> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let mut publication = publish(&mut fixture, MODEL, |_| {}).await?;
    let original = publication.manifest.clone();
    for field in 0..3 {
        publication.manifest = original.clone();
        match field {
            0 => publication.manifest.source_dataset_digests = vec![digest("dataset"); 65],
            1 => publication.manifest.lineage_digests = vec![digest("lineage"); 1025],
            _ => publication.manifest.predecessor_ids = vec![id("parent"); 65],
        }
        // The owner is not running: a queued request would never answer.
        assert!(matches!(
            tokio::time::timeout(
                std::time::Duration::from_millis(200),
                fixture.handle.call(publication.request()?)
            )
            .await
            .expect("rejected before enqueue"),
            Err(Error::Binding("Pen manifest bounds"))
        ));
    }
    publication.manifest = original;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let mut models = Vec::new();
    for _ in 0..64 {
        models.push(load(&fixture, &publication).await?);
    }
    assert!(matches!(
        fixture.handle.call(publication.request()?).await,
        Err(Error::ModelCapacity)
    ));
    models.pop();
    let model = load(&fixture, &publication).await?;
    assert!(matches!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("state"),
                action: id("action"),
            })
            .await,
        Err(Error::Binding("model family"))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let model = load(&fixture, &publication).await?;
    assert!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [101; 16]
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    Ok(())
}

#[tokio::test]
async fn pen_current_registry_corruption_never_falls_back_to_cached_bytes() -> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await?;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await?;
    let saved = std::fs::read(&publication.snapshot).expect("snapshot bytes");
    std::fs::write(&publication.snapshot, b"corrupted fixture registry").expect("damage fixture");
    assert!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await
            .is_err()
    );
    std::fs::write(&publication.snapshot, saved).expect("restore fixture bytes");
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let model = load(&fixture, &publication).await?;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Ok(Reply::PenPhasePrediction(_))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    Ok(())
}

#[tokio::test]
async fn signed_pen_artifact_reopens_and_honors_replay_revocation() -> TestResult<()> {
    use std::sync::Arc;

    use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::CognitiveStoreError;
    use codex_hepta_paths::HeptaFleetRoot;
    use tokio_util::sync::CancellationToken;

    use crate::AgentdSharedReplayHostV1;
    use crate::HcsnPenModelErrorV1;
    use crate::SharedTerminalCellError;
    use crate::SharedTerminalRuntimeBootstrapV1;

    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await?;
    let source_layout = HeptaFleetRoot::parse(fixture.identity.fleet_root.clone())
        .expect("fleet root")
        .layout()
        .agent(publication.source.owner_id());
    let current = fixture
        .owner
        .as_ref()
        .expect("initial owner")
        .artifacts
        .current_registry_view(crate::authbus_ingress::now_ms().expect("clock"))
        .expect("signed publication");
    let entry = current
        .registry()
        .manifest(&publication.manifest.artifact_id)
        .expect("registered model");
    assert_eq!(entry.generation, publication.manifest.generation);
    assert_eq!(entry.content_digest, Digest32::of_bytes(MODEL));
    let pin = fixture
        .artifact_config
        .required_current_head
        .clone()
        .expect("retained signed head");
    assert_eq!(current.receipt().head_digest, pin.witness.head_digest);

    fixture.state.mark_app_server_ready().expect("ready");
    let mut task = fixture.start();
    let first = load(&fixture, &publication).await?;
    let (before, cold_max) = evaluate_pen_rows(&fixture, &publication, &first).await;

    // The shared terminal owner restarts inside the same Agentd generation.
    // Reopen both stores each time, without reissuing the grant or publishing again.
    enum Phase {
        Granted,
        Revoked,
    }
    for phase in [Phase::Granted, Phase::Revoked] {
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        assert!(matches!(
            fixture.handle.call(Request::Snapshot).await,
            Err(Error::Closed)
        ));
        drop(fixture.source);
        fixture.source = Arc::new(
            CognitiveStore::open(&source_layout)
                .await
                .expect("reopen Memory"),
        );
        let mut config = fixture.artifact_config.clone();
        config.now = crate::authbus_ingress::now_ms().expect("clock");
        let now = config.now;
        let artifacts = LearningArtifactOwnerService::open(config).expect("reopen at pinned head");
        let reopened = artifacts.current_registry_view(now).expect("current view");
        assert_eq!(reopened.receipt(), current.receipt());
        assert_eq!(reopened.witness_digest(), current.witness_digest());
        assert_eq!(reopened.trust_digest(), current.trust_digest());
        assert_eq!(
            reopened.registry().manifest(&entry.artifact_id),
            Some(entry)
        );
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&fixture.source),
            publication.source.consumer().clone(),
            "native.terminal".into(),
            fixture.identity.agent_id.clone(),
        )
        .expect("reopened Replay host");
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            fixture.identity.agent_id.clone(),
            fixture.identity.spawn_generation,
            replay,
            Arc::clone(&fixture.learning),
            artifacts,
            /*capacity*/ 1,
        )
        .expect("new owner");
        fixture.config = fixture
            .config
            .with_shared_terminal_runtime(bootstrap)
            .expect("attach");
        fixture.owner = fixture.config.take_shared_terminal_runtime();
        fixture.handle = handle;
        fixture.cancellation = CancellationToken::new();
        task = fixture.start();

        match phase {
            Phase::Granted => {
                let restored = load(&fixture, &publication).await?;
                assert!(!Arc::ptr_eq(&first.owner, &restored.owner));
                let (after, reopened_max) =
                    evaluate_pen_rows(&fixture, &publication, &restored).await;
                assert_eq!(before, after);
                let access = CognitiveAccess::agent_private(publication.source.owner_id().clone());
                fixture
                    .source
                    .revoke_shared_experience(&access, &publication.source)
                    .await
                    .expect("revoke Replay");
                let predict = || Request::PredictPenPhase {
                    model: restored.clone(),
                    points: before[0].points,
                };
                assert!(matches!(
                    fixture.handle.call(predict()).await,
                    Err(Error::PenPhase(HcsnPenModelErrorV1::Source(
                        SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
                    )))
                ));
                assert!(matches!(
                    fixture.handle.call(predict()).await,
                    Err(Error::Binding("model is not resident"))
                ));
                println!(
                    "pen_reopen rows={} cold_max={cold_max} reopened_max={reopened_max} identical=true replay_denied=true evicted=true",
                    before.len()
                );
            }
            Phase::Revoked => {
                assert!(matches!(
                    fixture
                        .source
                        .revalidate_shared_experience(&publication.source)
                        .await,
                    Err(CognitiveStoreError::AccessDenied(_))
                ));
            }
        }
        assert!(matches!(
            fixture.handle.call(publication.request()?).await,
            Err(Error::PenPhase(HcsnPenModelErrorV1::Source(
                SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
            )))
        ));
    }
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    println!(
        "pen_owner_lifecycle model_generation={} head_generation={} records={} payload_bytes={} policy_revision={}",
        entry.generation.get(),
        pin.witness.generation.get(),
        current.receipt().records,
        entry.encoded_size_bytes,
        publication.source.policy_revision()
    );
    Ok(())
}
