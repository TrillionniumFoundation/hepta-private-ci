//! Same-run causal state consumption through the real Reader and both WALs.
//! Source selection, reservations and independent issuer keys remain fixtures.
//! Drop/reopen is within this process; this does not activate ordinary Agentd.

use super::*;
use codex_hepta_neuron::CellDecisionReceiptV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::os::unix::fs::PermissionsExt;
use tokio::net::UnixListener;

struct Completed {
    input: CellStepInputV1,
    context: SequenceReaderPlanContextV1,
    receipt: CellDecisionReceiptV1,
}

fn owner_bytes(host: &Host) -> issuer::Result<[Vec<u8>; 4]> {
    let read = |name: &str| fs::read(host.root.path().join(name));
    Ok([
        read("control")?,
        read("metrics")?,
        read("cell-journal")?,
        read("cell-witness")?,
    ])
}

fn issuer_listener(host: &Host) -> issuer::Result<UnixListener> {
    let socket = host.root.path().join("feature.sock");
    match fs::remove_file(&socket) {
        Ok(()) => {}
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let listener = UnixListener::bind(&socket)?;
    fs::set_permissions(socket, fs::Permissions::from_mode(/*mode*/ 0o600))?;
    Ok(listener)
}

fn operation_attempt(host: &Host, operation: &StableId) -> issuer::Result<File> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(host.root.path().join(format!("acquire.{operation}")))?;
    file.sync_all()?;
    File::open(host.root.path())?.sync_all()?;
    Ok(file)
}

fn unique_fixture_grant(
    request: &NeuronFeatureGrantRequestV2,
) -> issuer::Result<serde_json::Value> {
    let mut response = issuer::response(request)?;
    let NeuronFeatureGrantOutcomeV2::Granted { grant } = &mut response.result else {
        return Err("fixture grant required".into());
    };
    // A distinct actual plan consumes its own synthetic grant. Reusing the
    // original fixture's one-use grant would correctly reject step two.
    let plan = Digest32::from_array(request.plan_digest);
    grant.grant.grant_id = format!("test.feature-grant.{plan}");
    grant.grant.nonce = request.plan_digest;
    grant.signature = SigningKey::from_bytes(&[23; 32])
        .sign(&grant.grant.signing_bytes()?)
        .to_bytes()
        .to_vec();
    Ok(serde_json::to_value(response)?)
}

async fn execute(
    host: &mut Host,
    run: &mut CellPopulationRunV1<FileAnchorWitnessStore>,
    caller: &mut SequenceReaderHostV2,
    control: &mut DurableInferenceControl,
    reader: &CellSequenceReaderV1<'_>,
    input: CellStepInputV1,
) -> issuer::Result<Completed> {
    let CellDeferredPreparationV1::Ready(prepared) =
        run.prepare_deferred_step(reader, input.clone(), input.monotonic_micros + 1)?
    else {
        return Err("fresh actual operation required".into());
    };
    bind_context(host, &prepared);
    host.context.reservation_id = id(&format!("reservation.{}", input.operation_id.as_str()));
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    host.assign(control, &plan);
    let original_assignment = control.get(host.context.request_id.as_str()).cloned();
    let listener = issuer_listener(host)?;
    let server = tokio::spawn(issuer::serve_once(listener, unique_fixture_grant));
    // The real bridge samples admission and native dispatch, then recovery
    // samples readback, decision and commit. Require every phase exactly once.
    let mut samples = [10, 20, 30, 40, 50]
        .into_iter()
        .map(|offset| input.monotonic_micros + offset);
    let receipt = caller
        .dispatch_prepared_cell(
            run,
            CellSequenceDispatchV1 {
                reader,
                context: &host.context,
                control,
                attempt_file: operation_attempt(host, &input.operation_id)?,
                resources: NeuronHostResourceSampleV1::default(),
                prepared: *prepared,
            },
            || samples.next().expect("five original clock phases"),
        )
        .await?;
    assert_eq!(samples.next(), None);
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert_eq!(
        control.get(host.context.request_id.as_str()).cloned(),
        original_assignment
    );
    assert_eq!(receipt.cost.queue_age_micros, 10);
    assert!(!receipt.authority.grants_any());
    Ok(Completed {
        input,
        context: host.context.clone(),
        receipt,
    })
}

fn reopen_caller(host: &Host) -> issuer::Result<SequenceReaderHostV2> {
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    open_host(authorizer, host)
}

#[tokio::test]
async fn same_run_real_reader_consumes_prior_state_and_continues_after_cold_reopen()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    host.context.scope_digest = table[0].scope.digest();
    let mut run = open_run(&host, table.clone())?;
    let mut caller = reopen_caller(&host)?;
    let mut control = host.control();
    let mut first_input = input(&reader, &table);
    first_input.operation_id = id("next-use-a");
    let first = execute(
        &mut host,
        &mut run,
        &mut caller,
        &mut control,
        &reader,
        first_input,
    )
    .await?;
    let first_state = run
        .snapshot(&first.input.scope)?
        .checkpoint
        .expect("first committed state");
    let mut second_input = first.input.clone();
    second_input.operation_id = id("next-use-b");
    second_input.monotonic_micros = 200;
    let second = execute(
        &mut host,
        &mut run,
        &mut caller,
        &mut control,
        &reader,
        second_input,
    )
    .await?;
    let second_snapshot = run.snapshot(&second.input.scope)?;
    let second_state = second_snapshot.checkpoint.expect("second committed state");
    assert_eq!(first_state.sequence(), 1);
    assert_eq!(second_state.sequence(), 2);
    assert_eq!(second_snapshot.revision, 2);
    assert_eq!(
        second.receipt.checkpoint_before,
        first.receipt.checkpoint_after
    );
    assert_eq!(first.receipt.representation, second.receipt.representation);
    assert_eq!(
        first.receipt.representation.drive_q24,
        vec![10_485_760, 0, 0, 0, 0]
    );
    // Temporal/eligibility digests exclude operation IDs, sequence and time.
    // Equal actual Reader output produces different numerical recurrent state.
    assert_ne!(
        first_state.temporal_state_digest(),
        second_state.temporal_state_digest()
    );
    assert_ne!(
        first_state.eligibility_digest(),
        second_state.eligibility_digest()
    );
    let before_reopen = owner_bytes(&host)?;
    drop(run);
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 2);
    let mut run = open_run(&host, table)?;
    let mut caller = reopen_caller(&host)?;
    let mut control = host.control();
    assert_eq!(
        run.snapshot(&second.input.scope)?.checkpoint,
        Some(second_state.clone())
    );
    assert_eq!(owner_bytes(&host)?, before_reopen);
    let mut third_input = second.input.clone();
    third_input.operation_id = id("next-use-c");
    third_input.monotonic_micros = 400;
    let third = execute(
        &mut host,
        &mut run,
        &mut caller,
        &mut control,
        &reader,
        third_input,
    )
    .await?;
    let third_state = run
        .snapshot(&third.input.scope)?
        .checkpoint
        .expect("cold next-use state");
    assert_eq!(third_state.sequence(), 3);
    assert_eq!(
        third.receipt.checkpoint_before,
        second.receipt.checkpoint_after
    );
    assert_eq!(third.receipt.representation, second.receipt.representation);
    assert_ne!(
        third_state.temporal_state_digest(),
        second_state.temporal_state_digest()
    );
    let after = owner_bytes(&host)?;
    let listener = issuer_listener(&host)?;
    for completed in [&first, &second, &third] {
        assert_eq!(
            caller.recover_cell_step(
                &mut run,
                &reader,
                &completed.context,
                &control,
                completed.input.clone(),
                || panic!("completed readback must not sample the clock"),
            )?,
            completed.receipt
        );
    }
    let mut changed = second.input;
    changed.observation.push(0);
    assert!(matches!(
        run.prepare_deferred_step(&reader, changed, /*now_micros*/ 500),
        Err(CellExecutionError::OperationConflict)
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(owner_bytes(&host)?, after);
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 3);
    println!(
        "HEPTA_CELL_NEXT_USE actual_reader_calls=3 same_run_sequences=1,2,3 cold_reopen=1 exact_replays=3 replay_socket_contacts=0"
    );
    Ok(())
}

#[tokio::test]
async fn same_run_stale_preparation_cannot_dispatch_after_another_operation_commits()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    host.context.scope_digest = table[0].scope.digest();
    let mut run = open_run(&host, table.clone())?;
    let mut caller = reopen_caller(&host)?;
    let mut control = host.control();
    let mut stale_input = input(&reader, &table);
    stale_input.operation_id = id("competing-b");
    let stale = ready(&run, &reader, stale_input.clone())?;
    let mut first_input = input(&reader, &table);
    first_input.monotonic_micros = 100;
    let first = execute(
        &mut host,
        &mut run,
        &mut caller,
        &mut control,
        &reader,
        first_input,
    )
    .await?;
    bind_context(&mut host, &stale);
    host.context.reservation_id = id("competing-reservation-b");
    let stale_plan = reader.freeze_cell_plan(&stale.feature_request(), &host.context)?;
    host.assign(&mut control, &stale_plan);
    let before = owner_bytes(&host)?;
    let listener = issuer_listener(&host)?;
    assert_eq!(
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: operation_attempt(&host, &stale_input.operation_id)?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared: stale,
                },
                || 200,
            )
            .await,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::CommitConflict
        ))
    );
    assert_eq!(run.snapshot(&first.input.scope)?.revision, 1);
    assert_eq!(owner_bytes(&host)?, before);
    assert_eq!(
        fs::metadata(host.root.path().join("acquire.competing-b"))?.len(),
        0
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    println!(
        "HEPTA_CELL_NEXT_USE_CAS prepared_at_revision=0 current_revision=1 stale_dispatches=0 numerical_calls=1"
    );
    Ok(())
}

#[path = "cell_sequence_run_host_tests.rs"]
mod installed_run;
