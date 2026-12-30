use std::fs::File;
use std::time::Duration;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_neuron::HcsnPenPhaseErrorV1;

use crate::HcsnPenModelErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;
use super::support::MODEL;
use super::support::TestResult;
use super::support::load;
use super::support::publish;

#[tokio::test]
async fn pen_rejects_signed_wrong_family_source_normalization_and_nonfinite_payload()
-> TestResult<()> {
    for case in 0..5 {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        let mut payload = MODEL.to_vec();
        if case == 3 {
            payload[408..412].copy_from_slice(&f32::NAN.to_le_bytes());
        }
        let publication = publish(&mut fixture, &payload, |manifest| match case {
            0 => manifest.schema_profile_digest = digest("wrong-family"),
            1 => manifest.lineage_digests = vec![digest("another-source-use")],
            2 => manifest.normalization_digest = digest("wrong-normalization"),
            4 => manifest.predecessor_ids = vec![id("first-parent"), id("second-parent")],
            _ => {}
        })
        .await?;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        assert!(matches!(
            fixture.handle.call(publication.request()?).await,
            Err(Error::PenPhase(_))
        ));
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
    Ok(())
}

#[tokio::test]
async fn pen_registered_finite_overflow_emits_no_logits_and_destroys_handle() -> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let mut payload = MODEL.to_vec();
    let readout = 4 + 2050 + 48 + 24 + 48;
    for field in readout..readout + 48 {
        payload[8 + 4 * field..12 + 4 * field].copy_from_slice(&f32::MAX.to_le_bytes());
    }
    let publication = publish(&mut fixture, &payload, |_| {}).await?;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await?;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::PenPhase(HcsnPenModelErrorV1::Payload(
            HcsnPenPhaseErrorV1::Arithmetic
        )))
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
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    Ok(())
}

#[tokio::test]
async fn pen_loaded_adapter_rechecks_owner_dataset_withdrawal_and_permanently_closes()
-> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await?;
    let owner = fixture.owner.as_mut().expect("owner");
    let mut model = owner
        .replay
        .load_pen_phase(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
        )
        .await
        .expect("loaded adapter");
    let mut withdrawals = owner.artifacts.withdrawal_registry().clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("fixture-withdrawal"),
            dataset_digest: publication.manifest.source_dataset_digests[0],
            source_tombstone_digest: digest("fixture-source-tombstone"),
            authority_id: id("fixture-withdrawal-authority"),
            credential_chain_digest: digest("fixture-withdrawal-credential"),
            signing_key_digest: digest("fixture-withdrawal-key"),
            authority_epoch: 1,
            issued_at: crate::authbus_ingress::now_ms().expect("clock"),
        })
        .expect("fixture host withdrawal frontier");
    // Use the existing host-owned monotonic installation API, not a new untrusted RPC.
    owner
        .artifacts
        .install_withdrawal_frontier(withdrawals)
        .expect("monotonic frontier");
    assert!(matches!(
        owner
            .replay
            .predict_pen_phase(&mut model, &owner.artifacts, &[0; 16])
            .await,
        Err(HcsnPenModelErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(matches!(
        owner
            .replay
            .predict_pen_phase(&mut model, &owner.artifacts, &[0; 16])
            .await,
        Err(HcsnPenModelErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(
        owner
            .replay
            .load_pen_phase(
                &owner.artifacts,
                publication.manifest,
                publication.source.policy_id(),
                File::open(publication.snapshot).expect("snapshot"),
                File::open(publication.payload).expect("payload")
            )
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn pen_manifest_expiry_after_load_closes_the_live_runtime_handle() -> TestResult<()> {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |manifest| {
        manifest.expires_at = manifest.created_at + 3_000
    })
    .await?;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let model = load(&fixture, &publication).await?;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    tokio::time::sleep(Duration::from_millis(
        publication.manifest.expires_at.saturating_sub(now) + 1,
    ))
    .await;
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await,
        Err(Error::PenPhase(HcsnPenModelErrorV1::Manifest(
            ArtifactClosureError::ManifestTimeWindow
        )))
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
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    Ok(())
}
