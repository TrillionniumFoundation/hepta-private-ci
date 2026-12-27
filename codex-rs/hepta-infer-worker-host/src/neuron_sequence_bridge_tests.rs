//! Actual selected Reader, Unix FinalUse, both execution WALs and bound neuron
//! journal/witness. Admission/calibration/signing selections remain fixtures.
use super::*;
use crate::NeuronSequenceBridgeErrorV1 as E;
use crate::NeuronSequenceDispatchV1;
use crate::NeuronSequenceOriginV1;
use crate::SequenceNeuronOwnerV1;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeBindingV2;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use std::time::Instant;

fn scope() -> JournalScope {
    JournalScope {
        scope_digest: Digest32::of_parts(&[
            b"hepta.neuron.subject-scope.v1",
            &7_u32.to_be_bytes(),
            b"subject",
        ]),
        objective_digest: d("objective"),
    }
}

fn owner(
    host: &Host,
    reader: &CellSequenceReaderV1<'_>,
    prefix: &str,
) -> issuer::Result<SequenceNeuronOwnerV1<FileAnchorWitnessStore>> {
    let file = |part: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(host.root.path().join(format!("{prefix}-{part}")))
    };
    let definition = definition(reader);
    let witness = FileAnchorWitnessStore::open(
        file("witness")?,
        scope(),
        definition.native.generation,
        /*max_records*/ 32,
    )?;
    let runtime = NeuronRuntime::bootstrap_bound_v2(
        file("journal")?,
        file("binding")?,
        scope(),
        /*max_records*/ 32,
        NeuronRuntimeBindingV2::new(definition.native, definition.runtime)?,
        witness,
    )?;
    Ok(SequenceNeuronOwnerV1::new(runtime)?)
}

fn tick() -> NeuronTickInputV1 {
    let values = vec![Q, 0, 0, Q];
    NeuronTickInputV1 {
        tick_id: id("request"),
        subject_id: id("subject"),
        logical_sequence: 1,
        monotonic_time_micros: 10,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&values),
        feature_vector_q24: values,
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

fn dispatch<'a, 's>(
    host: &'a Host,
    reader: &'a CellSequenceReaderV1<'s>,
    control: &'a mut DurableInferenceControl,
    deadline: Instant,
) -> issuer::Result<NeuronSequenceDispatchV1<'a, 's>> {
    Ok(NeuronSequenceDispatchV1 {
        reader,
        context: &host.context,
        control,
        attempt_file: attempt_file(host)?,
        resources: NeuronHostResourceSampleV1::default(),
        input: tick(),
        deadline,
    })
}

#[tokio::test]
async fn worker_readback_publishes_one_real_neuron_tick_and_rejects_foreign_owner()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    host.context.scope_digest = scope().scope_digest;
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let mut owner = owner(&host, &reader, "original")?;
    let mut foreign = self::owner(&host, &reader, "foreign")?;
    let prepared = owner.runtime().prepare_feature_request(tick())?;
    let request = reader.bind_neuron_request(&prepared, &host.context)?;
    let plan = reader.freeze_cell_plan(&request, &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let deadline = Instant::now() + Duration::from_secs(30);
    let material = caller
        .prepare_neuron_tick(
            &mut owner,
            dispatch(&host, &reader, &mut control, deadline)?,
            || Ok(()),
        )
        .await?;
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert_eq!(owner.runtime().current_anchor()?, None);
    let original = original_bytes(&host)?;
    assert!(matches!(
        material.commit(&mut foreign, || Ok(())),
        Err(E::Owner(
            codex_hepta_neuron::NeuronRuntimeError::CheckpointMismatch
        ))
    ));
    assert_eq!(foreign.runtime().current_anchor()?, None);
    // A new material is rebuilt only from the actual original dual-WAL fact.
    // Reopen both worker/control owners with no issuer listener.
    drop(caller);
    drop(control);
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    let material = caller
        .prepare_neuron_tick(
            &mut owner,
            dispatch(&host, &reader, &mut control, deadline)?,
            || Ok(()),
        )
        .await?;
    let fact = material.commit(&mut owner, || Ok(()))?;
    assert_eq!(fact.origin(), NeuronSequenceOriginV1::Recovered);
    assert_eq!(fact.original_host_queue_micros(), None);
    assert_eq!(fact.feature().drive_q24, vec![10_485_760, 0, 0, 0, 0]);
    assert_eq!(
        fact.neuron().tick.checkpoint_after,
        owner
            .runtime()
            .current_anchor()?
            .expect("actual publication")
            .checkpoint_digest
    );
    assert!(fact.neuron().tick.resource_receipt.execution_micros >= fact.feature().latency_micros);
    assert!(!fact.neuron().signal.authority.grants_any());
    let checkpoint = owner
        .runtime()
        .canonical_checkpoint(&fact.neuron().tick, host.context.deadline_unix_ms)?;
    assert_eq!(checkpoint.logical_sequence, 1);
    assert!(!checkpoint.temporal_state_digest.is_zero());
    assert_eq!(original_bytes(&host)?, original);
    assert!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(&host, &reader, &mut control, deadline)?,
                || Ok(())
            )
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, original);
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    println!(
        "HEPTA_NEURON_OWNER_BRIDGE actual_worker=1 dual_wal_readback=2 owner_publication=1 duplicate_dispatch=0"
    );
    Ok(())
}

#[tokio::test]
async fn identity_and_currentness_failures_do_not_contact_issuer_or_publish() -> issuer::Result<()>
{
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    host.context.scope_digest = scope().scope_digest;
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let mut owner = owner(&host, &reader, "owner")?;
    let prepared = owner.runtime().prepare_feature_request(tick())?;
    let request = reader.bind_neuron_request(&prepared, &host.context)?;
    let plan = reader.freeze_cell_plan(&request, &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let before = original_bytes(&host)?;
    for variant in 0..7 {
        let mut input = dispatch(
            &host,
            &reader,
            &mut control,
            Instant::now() + Duration::from_secs(30),
        )?;
        match variant {
            0 => input.input.objective_digest = d("other objective"),
            1 => input.input.ndu_snapshot_digest = d("other ndu"),
            2 => input.input.subject_id = id("other-subject"),
            3 => input.input.tick_id = id("other-request"),
            4 => {
                input.input.feature_vector_q24[0] = 0;
                input.input.input_feature_digest =
                    canonical_feature_vector_digest_v1(&input.input.feature_vector_q24);
            }
            5 => input.deadline = Instant::now(),
            6 => input.input.checkpoint_digest = d("other checkpoint"),
            _ => unreachable!(),
        }
        assert!(
            caller
                .prepare_neuron_tick(&mut owner, input, || Ok(()))
                .await
                .is_err()
        );
    }
    let other = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 1)?,
        d("source-frontier"),
    )?;
    assert!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(
                    &host,
                    &other,
                    &mut control,
                    Instant::now() + Duration::from_secs(30)
                )?,
                || Ok(())
            )
            .await
            .is_err()
    );
    assert!(matches!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(
                    &host,
                    &reader,
                    &mut control,
                    Instant::now() + Duration::from_secs(30)
                )?,
                || Err(E::CurrentnessUnavailable)
            )
            .await,
        Err(E::CurrentnessUnavailable)
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(30), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(owner.runtime().current_anchor()?, None);
    assert_eq!(original_bytes(&host)?, before);
    assert!(fs::read(host.root.path().join("acquire"))?.is_empty());
    Ok(())
}

#[tokio::test]
async fn original_deadline_cannot_be_extended_after_real_work_and_unconsumed_material()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    host.context.scope_digest = scope().scope_digest;
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let mut owner = owner(&host, &reader, "owner")?;
    let prepared = owner.runtime().prepare_feature_request(tick())?;
    let request = reader.bind_neuron_request(&prepared, &host.context)?;
    let plan = reader.freeze_cell_plan(&request, &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let deadline = Instant::now() + Duration::from_secs(2);
    let material = caller
        .prepare_neuron_tick(
            &mut owner,
            dispatch(&host, &reader, &mut control, deadline)?,
            || Ok(()),
        )
        .await?;
    server.await??;
    let original = original_bytes(&host)?;
    tokio::time::sleep_until(tokio::time::Instant::from_std(deadline)).await;
    assert!(matches!(
        material.commit(&mut owner, || Ok(())),
        Err(E::DeadlineExceeded)
    ));
    assert!(matches!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(
                    &host,
                    &reader,
                    &mut control,
                    Instant::now() + Duration::from_secs(30)
                )?,
                || Ok(())
            )
            .await,
        Err(E::DeadlineExceeded)
    ));
    assert_eq!(owner.runtime().current_anchor()?, None);
    assert_eq!(original_bytes(&host)?, original);
    Ok(())
}

#[tokio::test]
async fn currentness_is_rechecked_inside_worker_after_actual_async_acquisition()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    host.context.scope_digest = scope().scope_digest;
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let mut owner = owner(&host, &reader, "owner")?;
    let prepared = owner.runtime().prepare_feature_request(tick())?;
    let request = reader.bind_neuron_request(&prepared, &host.context)?;
    let plan = reader.freeze_cell_plan(&request, &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let changed = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let server_changed = Arc::clone(&changed);
    let server = tokio::spawn(issuer::serve_once(listener, move |request| {
        server_changed.store(true, std::sync::atomic::Ordering::SeqCst);
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let deadline = Instant::now() + Duration::from_secs(30);
    let result = caller
        .prepare_neuron_tick(
            &mut owner,
            dispatch(&host, &reader, &mut control, deadline)?,
            || {
                if changed.load(std::sync::atomic::Ordering::SeqCst) {
                    Err(E::CurrentnessUnavailable)
                } else {
                    Ok(())
                }
            },
        )
        .await;
    assert!(matches!(result, Err(E::CurrentnessUnavailable)));
    server.await??;
    assert!(
        control
            .neuron_feature_record(&request)?
            .expect("actual dispatch intent")
            .receipt
            .is_none()
    );
    assert_eq!(owner.runtime().current_anchor()?, None);
    let original = original_bytes(&host)?;
    assert!(matches!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(&host, &reader, &mut control, deadline)?,
                || Ok(())
            )
            .await,
        Err(E::Control(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::Poisoned
        )))
    ));
    // Reopening the original worker/control removes the live poisoned flag,
    // but its durable intent still forbids another issuer/backend contact.
    drop(caller);
    drop(control);
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    assert!(matches!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(&host, &reader, &mut control, deadline)?,
                || Ok(())
            )
            .await,
        Err(E::ReconcileOnly)
    ));
    assert_eq!(original_bytes(&host)?, original);
    Ok(())
}

#[tokio::test]
async fn issuer_wait_timeout_retains_original_attempt_and_does_not_renew_on_retry()
-> issuer::Result<()> {
    use tokio::io::AsyncReadExt;
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    host.context.scope_digest = scope().scope_digest;
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let mut owner = owner(&host, &reader, "owner")?;
    let prepared = owner.runtime().prepare_feature_request(tick())?;
    let request = reader.bind_neuron_request(&prepared, &host.context)?;
    let plan = reader.freeze_cell_plan(&request, &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let original = original_bytes(&host)?;
    let (release, wait) = tokio::sync::oneshot::channel::<()>();
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await?;
        let length = usize::try_from(stream.read_u32().await?)?;
        if length == 0 || length > 16 * 1024 {
            return Err("request frame bound".into());
        }
        let mut bytes = vec![0; length];
        stream.read_exact(&mut bytes).await?;
        let request: crate::final_use_authorizer::NeuronFeatureGrantRequestV2 =
            serde_json::from_slice(&bytes)?;
        wait.await?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(request)
    });
    let deadline = Instant::now() + Duration::from_secs(1);
    let result = caller
        .prepare_neuron_tick(
            &mut owner,
            dispatch(&host, &reader, &mut control, deadline)?,
            || Ok(()),
        )
        .await;
    assert!(matches!(result, Err(E::DeadlineExceeded)));
    release.send(()).expect("issuer still held");
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert_eq!(fs::read(host.root.path().join("acquire"))?.len(), 40);
    assert_eq!(owner.runtime().current_anchor()?, None);
    assert_eq!(original_bytes(&host)?, original);
    assert!(matches!(
        caller
            .prepare_neuron_tick(
                &mut owner,
                dispatch(
                    &host,
                    &reader,
                    &mut control,
                    Instant::now() + Duration::from_secs(30)
                )?,
                || Ok(())
            )
            .await,
        Err(E::DeadlineExceeded)
    ));
    assert_eq!(original_bytes(&host)?, original);
    Ok(())
}
