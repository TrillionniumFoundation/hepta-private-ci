//! Real Unix acquisition -> existing worker's sole claim -> actual CPU Reader.
//! Owner/issuer fixtures do not establish deployed policy or ordinary admission.
use super::*;
use crate::final_use_authorizer::UnixFinalUseAuthorizer;
use crate::final_use_authorizer::feature_issuer_test_support as issuer;

fn open_worker(authorizer: &UnixFinalUseAuthorizer, fixture: &Fixture) -> NeuronMicrobatchWorkerV1 {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(fixture.root.path().join("metrics"))
        .fixture_value("metrics file");
    authorizer
        .new_neuron_feature_worker(
            id("worker"),
            generation(),
            d("scope"),
            NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
                .fixture_value("metrics owner"),
        )
        .fixture_value("existing worker constructor")
}

#[tokio::test]
async fn acquired_grant_runs_reader_once_and_cold_recovery_never_reacquires() -> issuer::Result<()>
{
    let (fixture, mut backend) = sequence_fixture(vec![Q, 0, 0, Q]);
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let mut worker = open_worker(&authorizer, &fixture);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        let mut response = issuer::response(request)?;
        // The worker was already constructed. This update must reach the same store.
        response.revocations.revision = 2;
        Ok(serde_json::to_value(response)?)
    }));
    let acquired = authorizer.acquire_neuron_feature_v2(&fixture.plan).await?;
    let original = control.get("request").cloned();
    let receipt = fixture.run(&mut control, &mut worker, &mut backend, acquired.signed())?;
    assert_eq!(receipt.drive_q24, vec![10_485_760]);
    assert_eq!(backend.calls, 1);
    assert_eq!(control.get("request").cloned(), original);
    assert!(!receipt.authority.grants_any());
    let observed = server.await??;
    assert_eq!(observed.validate()?.digest(), fixture.plan.digest());
    let signed = acquired.signed().clone();
    drop(acquired);
    drop(worker);
    drop(control);
    drop(authorizer);
    let mut config = issuer::config(
        fixture.root.path(),
        fixture.root.path().join("feature.sock"),
    );
    config.revocation_revision = 2;
    let authorizer = UnixFinalUseAuthorizer::from_config(config)?;
    let mut worker = open_worker(&authorizer, &fixture);
    let mut control = fixture.control();
    let before = fs::read(fixture.root.path().join("control"))?;
    let metrics = fs::read(fixture.root.path().join("metrics"))?;
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan)?,
        Some(receipt)
    );
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(backend.calls, 1);
    assert_eq!(fs::read(fixture.root.path().join("control"))?, before);
    assert_eq!(fs::read(fixture.root.path().join("metrics"))?, metrics);
    Ok(())
}

#[tokio::test]
async fn preexisting_worker_sees_acquired_revocation_and_never_enters_backend() -> issuer::Result<()>
{
    let (fixture, mut backend) = sequence_fixture(vec![Q, 0, 0, Q]);
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let mut worker = open_worker(&authorizer, &fixture);
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let before = fs::read(fixture.root.path().join("control"))?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        let mut response = issuer::response(request)?;
        response.revocations.revision = 2;
        response
            .revocations
            .revoked_grant_ids
            .insert("test.feature-grant".into());
        Ok(serde_json::to_value(response)?)
    }));
    let acquired = authorizer.acquire_neuron_feature_v2(&fixture.plan).await?;
    assert!(matches!(
        fixture.run(&mut control, &mut worker, &mut backend, acquired.signed()),
        Err(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::FinalUse(FinalUseError::Revoked)
        ))
    ));
    assert_eq!(backend.calls, 0);
    assert_eq!(fs::read(fixture.root.path().join("control"))?, before);
    server.await??;
    Ok(())
}
