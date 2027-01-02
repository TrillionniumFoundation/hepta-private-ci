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
use support::load;
use support::publish;

#[path = "hcsn_pen_runtime_rejection_tests.rs"]
mod rejection;

#[tokio::test]
async fn pen_signed_cold_load_executes_raw_cells_and_source_revocation_destroys_handle() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await;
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
    let mut maximum = 0.0_f32;
    for row in ROWS[12..].as_chunks::<61>().0 {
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
            maximum = maximum.max((actual - reference).abs());
        }
    }
    println!("native owner raw rows=8 max_scalar_logit_abs={maximum}");
    assert!(maximum <= 0.003);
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
    assert!(fixture.handle.call(publication.request()).await.is_err());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn pen_manifest_queue_and_shared_resident_capacity_are_bounded() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let mut publication = publish(&mut fixture, MODEL, |_| {}).await;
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
                fixture.handle.call(publication.request())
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
        models.push(load(&fixture, &publication).await);
    }
    assert!(matches!(
        fixture.handle.call(publication.request()).await,
        Err(Error::ModelCapacity)
    ));
    models.pop();
    let model = load(&fixture, &publication).await;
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
    let model = load(&fixture, &publication).await;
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
}

#[tokio::test]
async fn pen_current_registry_corruption_never_falls_back_to_cached_bytes() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await;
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
    let model = load(&fixture, &publication).await;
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
}

type PenTestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

// Reconstruct the terminal actor, Replay store and sole artifact owner. Agentd's
// admission state, workspace, generation and original learning sink stay live.
async fn reopen_pen_owner(
    mut fixture: Fixture,
    publication: &support::Publication,
    pins: &codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1,
    manifest_digest: Digest32,
) -> PenTestResult<Fixture> {
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::FederationConsumerAccess;
    use std::sync::Arc;

    assert!(fixture.owner.is_none());
    assert!(fixture.cancellation.is_cancelled());
    let identity = &fixture.identity;
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(identity.fleet_root.clone())?;
    let layout = fleet.layout().agent(fixture.source.owner_agent_id());
    assert_eq!(Arc::strong_count(&fixture.source), 1);
    drop(fixture.source);
    fixture.source = Arc::new(CognitiveStore::open(&layout).await?);
    let replay = crate::AgentdSharedReplayHostV1::new(
        Arc::clone(&fixture.source),
        FederationConsumerAccess::new(
            identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&identity.workspace),
        ),
        "native.terminal".into(),
        identity.agent_id.clone(),
    )?;

    let now = crate::authbus_ingress::now_ms()?;
    let mut config = pins.clone();
    config.required_current_head = Some(publication.signed_head.clone());
    config.now = now;
    let owner = codex_hepta_learning_artifacts::LearningArtifactOwnerService::open(config)?;
    let current = owner.current_registry_view(now)?;
    assert!(owner.status(now).ready);
    assert_eq!(
        current.receipt().head_digest,
        publication.signed_head.witness.head_digest
    );
    let record = current
        .registry()
        .manifest(&publication.manifest.artifact_id)
        .ok_or("missing signed Pen model")?;
    assert_eq!(record.content_digest, Digest32::of_bytes(MODEL));
    assert_eq!(record.support_digest, manifest_digest);
    let (bootstrap, handle) = crate::SharedTerminalRuntimeBootstrapV1::new(
        identity.agent_id.clone(),
        identity.spawn_generation,
        replay,
        Arc::clone(&fixture.learning),
        owner,
        /*capacity*/ 1,
    )?;
    fixture.config = fixture.config.with_shared_terminal_runtime(bootstrap)?;
    fixture.owner = fixture.config.take_shared_terminal_runtime();
    fixture.handle = handle;
    fixture.cancellation = tokio_util::sync::CancellationToken::new();
    Ok(fixture)
}

async fn pen_prediction(
    fixture: &Fixture,
    publication: &support::Publication,
    model: crate::SharedTerminalRuntimeModelV1,
    row: &[u8],
) -> PenTestResult<crate::HcsnPenModelPredictionV1> {
    let points = row[2..18].try_into()?;
    let Reply::PenPhasePrediction(output) = fixture
        .handle
        .call(Request::PredictPenPhase { model, points })
        .await?
    else {
        return Err("missing Pen prediction".into());
    };
    assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(output.artifact_id, publication.manifest.artifact_id);
    assert_eq!(output.input_digest, Digest32::of_bytes(&points));
    assert_eq!(
        output.prediction.spike_count,
        u16::from_le_bytes([row[19], row[20]])
    );
    for (actual, reference) in output
        .prediction
        .logits
        .iter()
        .zip(row[21..].chunks_exact(4))
    {
        let expected = f32::from_le_bytes(reference.try_into()?);
        assert!((actual - expected).abs() <= 0.003);
    }
    Ok(output)
}

#[tokio::test]
#[ignore = "opt in to local signed Pen model inference across terminal restarts"]
async fn pen_reopens_original_publication_for_next_input_and_keeps_revocation() -> PenTestResult<()>
{
    use crate::HcsnPenModelErrorV1;
    use crate::SharedTerminalCellError;
    use codex_hepta_memory::CognitiveStoreError;

    assert_eq!(
        Digest32::of_bytes(MODEL).to_string(),
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
    );
    assert_eq!(
        Digest32::of_bytes(ROWS).to_string(),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"
    );
    let (mut fixture, pins) = Fixture::with_artifact_pins(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    fixture.state.mark_app_server_ready()?;
    let task = fixture.start();
    let mut rows = ROWS[12..].chunks_exact(61);
    let first_row = rows.next().ok_or("first frozen input")?;
    let next_row = rows.next().ok_or("next frozen input")?;
    let model = load(&fixture, &publication).await;
    let first = pen_prediction(&fixture, &publication, model.clone(), first_row).await?;
    fixture.cancellation.cancel();
    task.await??;
    drop(model);

    let mut fixture = Box::pin(reopen_pen_owner(
        fixture,
        &publication,
        &pins,
        first.manifest_digest,
    ))
    .await?;
    fixture
        .source
        .revalidate_shared_experience(&publication.source)
        .await?;
    let task = fixture.start();
    let model = load(&fixture, &publication).await;
    let next = pen_prediction(&fixture, &publication, model.clone(), next_row).await?;
    assert_ne!(next.input_digest, first.input_digest);
    assert_eq!(next.manifest_digest, first.manifest_digest);
    assert_eq!(
        pen_prediction(&fixture, &publication, model, first_row).await?,
        first
    );
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await?;
    fixture.cancellation.cancel();
    task.await??;

    let mut fixture = Box::pin(reopen_pen_owner(
        fixture,
        &publication,
        &pins,
        first.manifest_digest,
    ))
    .await?;
    assert!(matches!(
        fixture
            .source
            .revalidate_shared_experience(&publication.source)
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    let task = fixture.start();
    let result = fixture.handle.call(publication.request()).await;
    fixture.cancellation.cancel();
    task.await??;
    assert!(matches!(
        result,
        Err(Error::PenPhase(HcsnPenModelErrorV1::Source(
            SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
        )))
    ));
    assert!(crate::authbus_ingress::now_ms()? < publication.manifest.expires_at);
    println!(
        "PEN_REOPEN publication=1 actors=3 pinned_reopens=2 distinct_rows=2 repeated_equal=true replay_revoked=true cold_load=access_denied authority=deny_all"
    );
    Ok(())
}

#[path = "hcsn_pen_process_tests.rs"]
mod process;
