//! Installed-owner dataflow over actual Reader arithmetic and durable files.
//! Source selection, reservation and issuer authorization remain explicit test
//! fixtures. The production adapter does not construct any of those facts.

use super::*;
use crate::CellSequenceRunHostV1;
use crate::CellSequenceRunPreparationV1;
use crate::CellSequenceRunPreparedV1;
use std::collections::VecDeque;
use std::sync::Mutex;

type Samples = Arc<Mutex<VecDeque<u64>>>;

fn installed(
    host: &Host,
    table: Vec<CellJournalPartitionV1>,
    source: SequenceReaderProviderV1,
    samples: &Samples,
) -> issuer::Result<CellSequenceRunHostV1<FileAnchorWitnessStore, impl FnMut() -> u64>> {
    let clock = Arc::clone(samples);
    Ok(CellSequenceRunHostV1::install(
        open_run(host, table.clone())?,
        reopen_caller(host)?,
        host.control(),
        source,
        table[0].scope.clone(),
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        move || {
            clock
                .lock()
                .expect("clock queue")
                .pop_front()
                .expect("only declared real clock phases")
        },
    )?)
}

fn prepare(
    caller: &mut CellSequenceRunHostV1<FileAnchorWitnessStore, impl FnMut() -> u64>,
    input: CellStepInputV1,
    deadline_unix_ms: u64,
) -> issuer::Result<CellSequenceRunPreparedV1> {
    let reservation = id(&format!("installed.reservation.{}", input.operation_id));
    match caller.prepare(input, reservation, deadline_unix_ms)? {
        CellSequenceRunPreparationV1::Ready(prepared) => Ok(*prepared),
        CellSequenceRunPreparationV1::Replayed(_) => Err("expected unadmitted preparation".into()),
    }
}

fn assign(
    host: &Host,
    caller: &mut CellSequenceRunHostV1<FileAnchorWitnessStore, impl FnMut() -> u64>,
    prepared: &CellSequenceRunPreparedV1,
) -> issuer::Result<()> {
    let context = prepared.context();
    let plan = prepared.plan();
    let submitted = caller.submit_inference(
        host.now,
        InferenceRequest {
            request_id: context.request_id.to_string(),
            principal_id: "subject".into(),
            model_digest: plan.runtime().model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
            maximum_tokens: 1,
            deadline_ms: context.deadline_unix_ms,
            semantic_digest: plan.digest().to_string(),
        },
    )?;
    let reserved = caller.reserve_inference(
        host.now,
        context.request_id.as_str(),
        submitted.revision,
        Reservation {
            reservation_id: context.reservation_id.to_string(),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: context.deadline_unix_ms,
        },
    )?;
    caller.assign_inference(
        context.request_id.as_str(),
        reserved.revision,
        Assignment {
            worker_id: context.worker_id.to_string(),
            worker_generation: 1,
            assignment_digest: d("fixture assignment").to_string(),
        },
    )?;
    Ok(())
}

async fn execute_installed(
    host: &Host,
    caller: &mut CellSequenceRunHostV1<FileAnchorWitnessStore, impl FnMut() -> u64>,
    samples: &Samples,
    input: CellStepInputV1,
) -> issuer::Result<Completed> {
    samples
        .lock()
        .expect("clock queue")
        .extend([1, 10, 20, 30, 40, 50].map(|offset| input.monotonic_micros + offset));
    let prepared = prepare(caller, input.clone(), host.context.deadline_unix_ms)?;
    let context = prepared.context().clone();
    let plan_digest = prepared.plan().digest();
    assign(host, caller, &prepared)?;
    let assigned = caller
        .inference_record(context.request_id.as_str())
        .cloned();
    let server = tokio::spawn(issuer::serve_once(
        issuer_listener(host)?,
        unique_fixture_grant,
    ));
    let receipt = caller
        .execute(
            prepared,
            operation_attempt(host, &input.operation_id)?,
            NeuronHostResourceSampleV1::default(),
        )
        .await?;
    assert!(samples.lock().expect("clock queue").is_empty());
    assert_eq!(server.await??.validate()?.digest(), plan_digest);
    assert_eq!(
        caller
            .inference_record(context.request_id.as_str())
            .cloned(),
        assigned
    );
    assert_eq!(receipt.cost.queue_age_micros, 10);
    assert!(!receipt.authority.grants_any());
    Ok(Completed {
        input,
        context,
        receipt,
    })
}

#[tokio::test]
async fn installed_owner_consumes_state_then_reopens_and_reads_exact_history() -> issuer::Result<()>
{
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let source = reader(host.context.deadline_unix_ms);
    let model = CellSequenceReaderV1::bind(
        &source,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&model);
    host.context.scope_digest = table[0].scope.digest();
    let mut first_input = input(&model, &table);
    first_input.operation_id = id("installed-a");
    let samples = Arc::new(Mutex::new(VecDeque::new()));
    let mut caller = installed(&host, table.clone(), source, &samples)?;
    let first = execute_installed(&host, &mut caller, &samples, first_input).await?;
    let first_state = caller.snapshot()?.checkpoint.expect("first state");
    let mut second_input = first.input.clone();
    second_input.operation_id = id("installed-b");
    second_input.monotonic_micros = 200;
    let second = execute_installed(&host, &mut caller, &samples, second_input).await?;
    let second_snapshot = caller.snapshot()?;
    let second_state = second_snapshot.checkpoint.clone().expect("second state");
    assert_eq!(
        second.receipt.checkpoint_before,
        first.receipt.checkpoint_after
    );
    assert_eq!(second.receipt.representation, first.receipt.representation);
    assert_ne!(
        first_state.temporal_state_digest(),
        second_state.temporal_state_digest()
    );
    assert_ne!(
        first_state.eligibility_digest(),
        second_state.eligibility_digest()
    );
    let before = owner_bytes(&host)?;
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 2);

    let mut caller = installed(
        &host,
        table,
        reader(host.context.deadline_unix_ms),
        &samples,
    )?;
    assert_eq!(caller.snapshot()?, second_snapshot);
    assert_eq!(owner_bytes(&host)?, before);
    let mut third_input = second.input.clone();
    third_input.operation_id = id("installed-c");
    third_input.monotonic_micros = 400;
    let third = execute_installed(&host, &mut caller, &samples, third_input).await?;
    assert_eq!(
        third.receipt.checkpoint_before,
        second.receipt.checkpoint_after
    );
    assert_eq!(caller.snapshot()?.revision, 3);
    let before_replays = owner_bytes(&host)?;
    let listener = issuer_listener(&host)?;
    for completed in [&first, &second, &third] {
        assert_eq!(
            caller.recover_existing(completed.input.clone(), &completed.context)?,
            completed.receipt
        );
    }
    assert!(samples.lock().expect("clock queue").is_empty());
    assert_eq!(owner_bytes(&host)?, before_replays);
    let mut changed = second.input;
    changed.observation.push(0);
    assert!(matches!(
        caller.recover_existing(changed, &second.context),
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::OperationConflict
        ))
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 3);
    println!(
        "HEPTA_INSTALLED_CELL actual_reader_calls=3 retained_owner=1 reopened=1 historical_clock_samples=0"
    );
    Ok(())
}

#[tokio::test]
async fn installed_owner_rejects_a_previous_incarnation_token_without_dispatch()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let source = reader(host.context.deadline_unix_ms);
    let model = CellSequenceReaderV1::bind(
        &source,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&model);
    host.context.scope_digest = table[0].scope.digest();
    let input = input(&model, &table);
    let samples = Arc::new(Mutex::new(VecDeque::from([50])));
    let mut caller = installed(&host, table.clone(), source, &samples)?;
    let stale = prepare(&mut caller, input.clone(), host.context.deadline_unix_ms)?;
    let before = owner_bytes(&host)?;
    drop(caller);
    let mut caller = installed(
        &host,
        table,
        reader(host.context.deadline_unix_ms),
        &samples,
    )?;
    let listener = issuer_listener(&host)?;
    assert_eq!(
        caller
            .execute(
                stale,
                operation_attempt(&host, &input.operation_id)?,
                NeuronHostResourceSampleV1::default(),
            )
            .await,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::CommitConflict
        ))
    );
    assert_eq!(owner_bytes(&host)?, before);
    assert_eq!(caller.snapshot()?.revision, 0);
    assert!(samples.lock().expect("clock queue").is_empty());
    assert_eq!(
        fs::metadata(
            host.root
                .path()
                .join(format!("acquire.{}", input.operation_id))
        )?
        .len(),
        0
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 0);
    Ok(())
}

#[tokio::test]
async fn installed_owner_honors_current_control_cancellation_before_cell_pending()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let source = reader(host.context.deadline_unix_ms);
    let model = CellSequenceReaderV1::bind(
        &source,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&model);
    host.context.scope_digest = table[0].scope.digest();
    let input = input(&model, &table);
    let samples = Arc::new(Mutex::new(VecDeque::from([50])));
    let mut caller = installed(&host, table, source, &samples)?;
    let prepared = prepare(&mut caller, input.clone(), host.context.deadline_unix_ms)?;
    assign(&host, &mut caller, &prepared)?;
    let context = prepared.context().clone();
    let revision = caller
        .inference_record(context.request_id.as_str())
        .expect("assigned original request")
        .revision;
    caller.cancel_inference(context.request_id.as_str(), revision)?;
    let before = owner_bytes(&host)?;
    let listener = issuer_listener(&host)?;
    assert_eq!(
        caller
            .execute(
                prepared,
                operation_attempt(&host, &input.operation_id)?,
                NeuronHostResourceSampleV1::default(),
            )
            .await,
        Err(CellSequenceBridgeErrorV1::ReconcileOnly)
    );
    assert_eq!(owner_bytes(&host)?, before);
    assert_eq!(caller.snapshot()?.revision, 0);
    assert!(samples.lock().expect("clock queue").is_empty());
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 0);
    Ok(())
}

#[path = "cell_sequence_canonical_deadline_tests.rs"]
mod canonical_deadline;
