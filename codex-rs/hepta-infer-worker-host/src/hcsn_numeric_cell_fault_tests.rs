use std::sync::Arc;

use tokio::io::AsyncReadExt;
use tokio::sync::oneshot;

use super::*;
use crate::final_use_authorizer::NeuronFeatureGrantRequestV2;

#[tokio::test]
async fn expired_cell_clock_after_real_grant_keeps_pending_without_numeric_observation()
-> issuer::Result<()> {
    let mut fixture = Fixture::new([Q / 2; 32])?;
    let mut run = fixture.run()?;
    let prepared = fixture.ready(&run)?;
    let plan = fixture.provider.freeze_plan(
        &fixture.source,
        &prepared.feature_request(),
        &fixture.context,
    )?;
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let mut caller = fixture.caller(authorizer)?;
    let mut control = fixture.control()?;
    fixture.assign(&mut control, &plan)?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut samples = [60, 1_000_000].into_iter();
    assert!(matches!(
        caller
            .dispatch_hcsn_numeric32(
                &mut run,
                HcsnNumeric32DispatchV1 {
                    provider: &fixture.provider,
                    source: &fixture.source,
                    context: &fixture.context,
                    control: &mut control,
                    attempt_file: fixture.attempt()?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || samples.next().expect("two clock samples")
            )
            .await,
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        ))
    ));
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert!(
        run.snapshot(&fixture.source.event().input().scope)?
            .checkpoint
            .is_none()
    );
    assert!(
        control
            .neuron_feature_record(plan.request())?
            .ok_or("original dispatched intent")?
            .receipt
            .is_none()
    );
    let before = fixture.files()?;
    assert!(matches!(
        caller.recover_hcsn_numeric32(
            &mut run,
            &fixture.provider,
            &fixture.source,
            &fixture.context,
            &control,
            || 1_000_001
        ),
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::UnmeasuredQueueCost
        ))
    ));
    assert_eq!(fixture.files()?, before);
    Ok(())
}

#[tokio::test]
async fn cancellation_during_actual_issuer_wait_keeps_original_fence_and_never_executes()
-> issuer::Result<()> {
    let mut fixture = Fixture::new([Q / 2; 32])?;
    let mut run = fixture.run()?;
    let prepared = fixture.ready(&run)?;
    let plan = fixture.provider.freeze_plan(
        &fixture.source,
        &prepared.feature_request(),
        &fixture.context,
    )?;
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let listener = Arc::new(listener);
    let accepting = Arc::clone(&listener);
    let (observed_tx, observed_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut stream, _) = accepting.accept().await?;
        let size = stream.read_u32().await? as usize;
        if size == 0 || size > 16 * 1024 {
            return Err("bounded request".into());
        }
        let mut bytes = vec![0; size];
        stream.read_exact(&mut bytes).await?;
        let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
        request.validate()?;
        observed_tx.send(request).map_err(|_| "request receiver")?;
        release_rx.await?;
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    });
    let mut caller = fixture.caller(authorizer)?;
    let mut control = fixture.control()?;
    fixture.assign(&mut control, &plan)?;
    let before = fixture.files()?;
    let mut operation = Box::pin(caller.dispatch_hcsn_numeric32(
        &mut run,
        HcsnNumeric32DispatchV1 {
            provider: &fixture.provider,
            source: &fixture.source,
            context: &fixture.context,
            control: &mut control,
            attempt_file: fixture.attempt()?,
            resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || 60,
    ));
    let observed = tokio::select! {
        request = observed_rx => request?,
        result = &mut operation => panic!("completed before cancellation: {result:?}"),
    };
    assert_eq!(observed.validate()?.digest(), plan.digest());
    assert_eq!(fs::read(fixture.root.path().join("acquire"))?.len(), 40);
    drop(operation);
    release_tx.send(()).map_err(|_| "release receiver")?;
    server.await??;
    assert!(control.neuron_feature_record(plan.request())?.is_none());
    assert!(
        run.snapshot(&fixture.source.event().input().scope)?
            .checkpoint
            .is_none()
    );
    let after = fixture.files()?;
    assert_eq!(after.get("control"), before.get("control"));
    assert_eq!(after.get("metrics"), before.get("metrics"));
    drop(caller);
    drop(control);
    drop(run);
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        fixture.root.path(),
        fixture.root.path().join("feature.sock"),
    ))?;
    let caller = fixture.caller(authorizer)?;
    let control = fixture.control()?;
    let mut run = fixture.run()?;
    let reopened = fixture.files()?;
    assert!(matches!(
        caller.recover_hcsn_numeric32(
            &mut run,
            &fixture.provider,
            &fixture.source,
            &fixture.context,
            &control,
            || 70
        ),
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::UnmeasuredQueueCost
        ))
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(fixture.files()?, reopened);
    assert_eq!(caller.worker.metrics.completed_execution_count(), 0);
    println!(
        "HEPTA_NUMERIC32_CANCEL actual_issuer_request=1 worker_executions=0 persistent_attempt_fence=1 cold_issuer_contacts=0"
    );
    Ok(())
}
