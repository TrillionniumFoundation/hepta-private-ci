//! Actual head bank, Unix grant exchange and Cell recovery under fixture authority.
use super::*;

#[tokio::test]
async fn head_bank_cell_recovers_the_original_vector_without_a_second_dispatch()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        host.context.deadline_unix_ms,
    );
    let base = bank_provider(Arc::clone(&source), &[0, 1, 2, 3, 4], /*cap*/ 15)?;
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::head_bank(/*width*/ 5)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let mut run = open_run(&host, table.clone())?;
    let prepared = ready(&run, &reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut times = [100, 120, 0].into_iter();
    // Retain the original computation and queue sample, but stop Cell commit.
    assert_eq!(
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: attempt_file(&host)?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || times.next().expect("original samples"),
            )
            .await,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        ))
    );
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    let original = control
        .neuron_feature_record(plan.request())?
        .expect("record")
        .receipt
        .clone()
        .expect("full vector");
    let expected: Vec<_> = (1..=5).map(|index| index * Q / 32).collect();
    assert_eq!(
        (&original.drive_q24, &original.prediction_q24),
        (&expected, &vec![0; 5])
    );
    assert_eq!(run.snapshot(&input.scope)?.revision, 0);
    let original_wals = original_bytes(&host)?;
    drop(run);
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    let caller = open_host(authorizer, &host)?;
    let control = host.control();
    let mut reopened = open_run(&host, table)?;
    let reordered = bank_provider(source, &[4, 3, 2, 1, 0], /*cap*/ 15)?;
    let wrong_reader = CellSequenceReaderV1::bind(
        &reordered,
        CellSequenceReadoutV1::head_bank(/*width*/ 5)?,
        d("source-frontier"),
    )?;
    let pending_journal = fs::read(host.root.path().join("cell-journal"))?;
    assert!(
        caller
            .recover_cell_step(
                &mut reopened,
                &wrong_reader,
                &host.context,
                &control,
                input.clone(),
                || 200
            )
            .is_err()
    );
    assert_eq!(
        fs::read(host.root.path().join("cell-journal"))?,
        pending_journal
    );
    let receipt = caller.recover_cell_step(
        &mut reopened,
        &reader,
        &host.context,
        &control,
        input.clone(),
        || 200,
    )?;
    assert_eq!(
        (
            &receipt.representation.drive_q24,
            &receipt.representation.prediction_q24
        ),
        (&expected, &vec![0; 5])
    );
    assert_eq!(receipt.cost.queue_age_micros, 20);
    assert_eq!(reopened.snapshot(&input.scope)?.revision, 1);
    let committed_journal = fs::read(host.root.path().join("cell-journal"))?;
    assert_eq!(
        caller.recover_cell_step(
            &mut reopened,
            &reader,
            &host.context,
            &control,
            input,
            || panic!("completed retry cannot re-enter the backend or clock"),
        )?,
        receipt
    );
    assert_eq!(original_bytes(&host)?, original_wals);
    assert_eq!(
        fs::read(host.root.path().join("cell-journal"))?,
        committed_journal
    );
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    assert!(!receipt.authority.grants_any());
    Ok(())
}
