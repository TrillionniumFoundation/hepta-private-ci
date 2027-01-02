//! Actual Unix cancellation/acquisition and the existing Q24 provider. All
//! authority/source/reservation selections here are fixtures, not deployment.
use super::*;
use crate::tests::FixtureValue as _;
#[path = "cell_sequence_bridge_tests.rs"]
mod cell_bridge;
use crate::NeuronFeatureAcquisitionFenceErrorV2;
use crate::SequenceReaderHostErrorV2;
use crate::SequenceReaderHostOutcomeV2;
use crate::SequenceReaderHostV2;
use crate::final_use_authorizer::NeuronFeatureGrantAcquisitionErrorV2;
use crate::final_use_authorizer::NeuronFeatureGrantOutcomeV2;
use crate::final_use_authorizer::NeuronFeatureGrantRequestV2;
use crate::final_use_authorizer::UnixFinalUseAuthorizer;
use crate::final_use_authorizer::feature_issuer_test_support as issuer;
use std::os::unix::fs::OpenOptionsExt;
use std::time::Duration;
use tokio::io::AsyncReadExt;
use tokio::sync::oneshot;

fn reader(expiry: u64) -> SequenceReaderProviderV1 {
    provider(
        sequence(
            identity(FeatureModalityV3::Text),
            vec![Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        ),
        3,
    )
}

fn attempt_file(host: &Host) -> issuer::Result<File> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(host.root.path().join("acquire"))?;
    file.sync_all()?;
    File::open(host.root.path())?.sync_all()?;
    Ok(file)
}

fn metrics(host: &Host) -> issuer::Result<NeuronMetricsGroupCommitWriterV1> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(host.root.path().join("metrics"))?;
    Ok(NeuronMetricsGroupCommitWriterV1::open(
        file,
        host.context.scope_digest,
        Generation::new(/*value*/ 1).fixture_value("generation"),
    )?)
}

fn open_host(
    authorizer: UnixFinalUseAuthorizer,
    host: &Host,
) -> issuer::Result<SequenceReaderHostV2> {
    Ok(authorizer.into_sequence_reader_host(
        host.context.worker_id.clone(),
        Generation::new(/*value*/ 1).fixture_value("generation"),
        host.context.scope_digest,
        metrics(host)?,
    )?)
}

fn original_bytes(host: &Host) -> issuer::Result<(Vec<u8>, Vec<u8>)> {
    Ok((
        fs::read(host.root.path().join("control"))?,
        fs::read(host.root.path().join("metrics"))?,
    ))
}

#[tokio::test]
async fn actual_host_executes_once_and_cold_readback_has_no_issuer_or_wal_write()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let host = Host::new(unix_ms()? + 60_000);
    let reader = reader(host.context.deadline_unix_ms);
    let plan = reader.freeze_plan(&host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let original_owner = control.get("request").cloned();
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let outcome = caller
        .run_existing(
            &reader,
            &host.context,
            &mut control,
            attempt_file(&host)?,
            NeuronHostResourceSampleV1::default(),
        )
        .await?;
    let SequenceReaderHostOutcomeV2::Executed(receipt) = outcome else {
        panic!("fresh execution")
    };
    assert_eq!(receipt.drive_q24, vec![10_485_760]);
    assert_eq!(receipt.runtime_tuple, reader.runtime().clone());
    assert!(!receipt.authority.grants_any());
    assert_eq!(control.get("request").cloned(), original_owner);
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    let bytes = original_bytes(&host)?;
    let fence = fs::read(host.root.path().join("acquire"))?;
    assert_eq!(fence.len(), 40);
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    fs::remove_file(host.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    assert_eq!(
        caller
            .run_existing(
                &reader,
                &host.context,
                &mut control,
                attempt_file(&host)?,
                NeuronHostResourceSampleV1::default()
            )
            .await?,
        SequenceReaderHostOutcomeV2::Recovered(receipt)
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, bytes);
    assert_eq!(fs::read(host.root.path().join("acquire"))?, fence);
    println!("HEPTA_ASYNC_HOST_EVIDENCE acquired=1 executed=1 recovered=1 cold_socket_contacts=0");
    Ok(())
}

#[tokio::test]
async fn cancellation_after_actual_request_is_durably_fenced_before_either_execution_wal()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let host = Host::new(unix_ms()? + 60_000);
    let reader = reader(host.context.deadline_unix_ms);
    let plan = reader.freeze_plan(&host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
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
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let before = original_bytes(&host)?;
    let mut operation = Box::pin(caller.run_existing(
        &reader,
        &host.context,
        &mut control,
        attempt_file(&host)?,
        NeuronHostResourceSampleV1::default(),
    ));
    let observed = tokio::select! {
        request = observed_rx => request?,
        outcome = &mut operation => panic!("completed before deliberate cancellation: {outcome:?}"),
    };
    assert_eq!(observed.validate()?.digest(), plan.digest());
    let fence = fs::read(host.root.path().join("acquire"))?;
    assert_eq!(fence.len(), 40);
    drop(operation);
    release_tx.send(()).map_err(|_| "release receiver")?;
    server.await??;
    assert_eq!(original_bytes(&host)?, before);
    assert_eq!(control.neuron_feature_request_record(plan.request())?, None);
    drop(caller);
    drop(control);
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    assert_eq!(
        caller
            .run_existing(
                &reader,
                &host.context,
                &mut control,
                attempt_file(&host)?,
                NeuronHostResourceSampleV1::default()
            )
            .await?,
        SequenceReaderHostOutcomeV2::ReconcileOnly
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, before);
    assert_eq!(fs::read(host.root.path().join("acquire"))?, fence);
    println!(
        "HEPTA_ASYNC_HOST_CANCEL request_observed=1 execution_wal_writes=0 cold_socket_contacts=0"
    );
    Ok(())
}

#[tokio::test]
async fn existing_control_or_worker_intent_never_acquires_even_with_empty_host_file()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    for worker_intent in [false, true] {
        let host = Host::new(unix_ms()? + 60_000);
        let reader = reader(host.context.deadline_unix_ms);
        let plan = reader.freeze_plan(&host.context)?;
        let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
        if worker_intent {
            metrics(&host)?.record_dispatch_intent(plan.digest(), /*request_count*/ 1)?;
        }
        let mut caller = open_host(authorizer, &host)?;
        let mut control = host.control();
        host.assign(&mut control, &plan);
        if !worker_intent {
            control.begin_neuron_feature_request(
                unix_ms()?,
                plan.request().clone(),
                plan.runtime().clone(),
            )?;
        }
        let before = original_bytes(&host)?;
        assert_eq!(
            caller
                .run_existing(
                    &reader,
                    &host.context,
                    &mut control,
                    attempt_file(&host)?,
                    NeuronHostResourceSampleV1::default()
                )
                .await?,
            SequenceReaderHostOutcomeV2::ReconcileOnly
        );
        assert!(
            tokio::time::timeout(Duration::from_millis(50), listener.accept())
                .await
                .is_err()
        );
        assert_eq!(original_bytes(&host)?, before);
        assert!(fs::read(host.root.path().join("acquire"))?.is_empty());
    }
    Ok(())
}

#[tokio::test]
async fn issuer_failure_and_post_acquire_revocation_leave_sticky_attempt_without_numerical_effect()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    for mode in ["unsupported", "denied", "disconnect", "revoked"] {
        let host = Host::new(unix_ms()? + 60_000);
        let reader = reader(host.context.deadline_unix_ms);
        let plan = reader.freeze_plan(&host.context)?;
        let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
        let mut caller = open_host(authorizer, &host)?;
        let mut control = host.control();
        host.assign(&mut control, &plan);
        let before = original_bytes(&host)?;
        let server = tokio::spawn(issuer::serve_once(listener, move |request| {
            if mode == "disconnect" {
                return Err("deliberate issuer disconnect".into());
            }
            let mut response = issuer::response(request)?;
            match mode {
                "unsupported" => {
                    response.result = NeuronFeatureGrantOutcomeV2::Unsupported {
                        reason: "not deployed".into(),
                    }
                }
                "denied" => {
                    response.result = NeuronFeatureGrantOutcomeV2::Denied {
                        reason: "fixture policy".into(),
                    }
                }
                "revoked" => {
                    response.revocations.revision = 2;
                    response
                        .revocations
                        .revoked_grant_ids
                        .insert("test.feature-grant".into());
                }
                _ => panic!("fixture mode"),
            }
            Ok(serde_json::to_value(response)?)
        }));
        let result = caller
            .run_existing(
                &reader,
                &host.context,
                &mut control,
                attempt_file(&host)?,
                NeuronHostResourceSampleV1::default(),
            )
            .await;
        match mode {
            "unsupported" => assert!(matches!(
                result,
                Err(SequenceReaderHostErrorV2::Acquisition(
                    NeuronFeatureGrantAcquisitionErrorV2::Unsupported(_)
                ))
            )),
            "denied" => assert!(matches!(
                result,
                Err(SequenceReaderHostErrorV2::Acquisition(
                    NeuronFeatureGrantAcquisitionErrorV2::Denied(_)
                ))
            )),
            "disconnect" => assert!(matches!(
                result,
                Err(SequenceReaderHostErrorV2::Acquisition(
                    NeuronFeatureGrantAcquisitionErrorV2::Transport(_)
                ))
            )),
            "revoked" => assert!(matches!(
                result,
                Err(SequenceReaderHostErrorV2::Provider(
                    SequenceProviderErrorV1::Control(NeuronFeatureControlErrorV2::Worker(
                        NeuronMicrobatchErrorV1::FinalUse(FinalUseError::Revoked)
                    ))
                ))
            )),
            _ => panic!("fixture mode"),
        }
        assert_eq!(server.await?.is_err(), mode == "disconnect");
        let fence = fs::read(host.root.path().join("acquire"))?;
        assert_eq!(fence.len(), 40);
        assert_eq!(original_bytes(&host)?, before);
        assert_eq!(control.neuron_feature_request_record(plan.request())?, None);
        // No listener remains. An accidental acquire would return Transport.
        assert_eq!(
            caller
                .run_existing(
                    &reader,
                    &host.context,
                    &mut control,
                    attempt_file(&host)?,
                    NeuronHostResourceSampleV1::default()
                )
                .await?,
            SequenceReaderHostOutcomeV2::ReconcileOnly
        );
        assert_eq!(original_bytes(&host)?, before);
        assert_eq!(fs::read(host.root.path().join("acquire"))?, fence);
    }
    Ok(())
}

#[tokio::test]
async fn busy_corrupt_wrong_plan_and_wrong_owner_are_rejected_before_acquisition()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let host = Host::new(unix_ms()? + 60_000);
    let reader = reader(host.context.deadline_unix_ms);
    let plan = reader.freeze_plan(&host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let before = original_bytes(&host)?;
    let lock = attempt_file(&host)?;
    lock.try_lock()?;
    assert!(matches!(
        caller
            .run_existing(
                &reader,
                &host.context,
                &mut control,
                attempt_file(&host)?,
                NeuronHostResourceSampleV1::default()
            )
            .await,
        Err(SequenceReaderHostErrorV2::Fence(
            NeuronFeatureAcquisitionFenceErrorV2::Busy
        ))
    ));
    drop(lock);
    for bytes in [b"HNF".to_vec(), vec![0; 41]] {
        fs::write(host.root.path().join("acquire"), &bytes)?;
        assert!(matches!(
            caller
                .run_existing(
                    &reader,
                    &host.context,
                    &mut control,
                    attempt_file(&host)?,
                    NeuronHostResourceSampleV1::default()
                )
                .await,
            Err(SequenceReaderHostErrorV2::Fence(
                NeuronFeatureAcquisitionFenceErrorV2::Corrupt
            ))
        ));
        assert_eq!(fs::read(host.root.path().join("acquire"))?, bytes);
    }
    let mut wrong = b"HNFACQ02".to_vec();
    wrong.extend_from_slice(d("different plan").as_array());
    fs::write(host.root.path().join("acquire"), &wrong)?;
    assert!(matches!(
        caller
            .run_existing(
                &reader,
                &host.context,
                &mut control,
                attempt_file(&host)?,
                NeuronHostResourceSampleV1::default()
            )
            .await,
        Err(SequenceReaderHostErrorV2::Fence(
            NeuronFeatureAcquisitionFenceErrorV2::BindingMismatch
        ))
    ));
    assert_eq!(fs::read(host.root.path().join("acquire"))?, wrong);
    // Separate fresh fixture file checks changed owner context; it does not
    // repair or clear the corrupt original request file.
    let fresh = tempfile::tempfile()?;
    let mut changed = host.context.clone();
    changed.ndu_snapshot_digest = d("other NDU");
    assert!(matches!(
        caller
            .run_existing(
                &reader,
                &changed,
                &mut control,
                fresh,
                NeuronHostResourceSampleV1::default()
            )
            .await,
        Err(SequenceReaderHostErrorV2::Control(
            NeuronFeatureControlErrorV2::BindingMismatch
        ))
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, before);
    Ok(())
}
