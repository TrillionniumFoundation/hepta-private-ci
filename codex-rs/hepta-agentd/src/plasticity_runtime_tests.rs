use super::*;

fn control_with_test_budget(
    budget: Duration,
    cancellation: CancellationToken,
) -> Result<RuntimeRequestControlV1, PlasticityRuntimeCallErrorV1> {
    RuntimeRequestControlV1::new(
        tokio::time::Instant::now() + budget,
        /*absolute_deadline*/ None,
        cancellation,
        /*estimated_bytes*/ 0,
        /*estimated_work*/ 0,
    )
}

#[test]
fn runtime_queue_capacity_is_bounded() {
    assert!(validate_plasticity_runtime_capacity(/*capacity*/ 1).is_ok());
    assert!(validate_plasticity_runtime_capacity(MAX_PLASTICITY_RUNTIME_QUEUE).is_ok());
    assert!(validate_plasticity_runtime_capacity(/*capacity*/ 0).is_err());
    assert!(validate_plasticity_runtime_capacity(MAX_PLASTICITY_RUNTIME_QUEUE + 1).is_err());
}

#[test]
fn runtime_deadline_is_absolute_and_bounded() {
    assert!(validate_deadline(/*now*/ 10, /*deadline_unix_seconds*/ 11).is_ok());
    assert!(validate_deadline(/*now*/ 10, /*deadline_unix_seconds*/ 10).is_err());
    assert!(validate_deadline(/*now*/ 10, /*deadline_unix_seconds*/ 9).is_err());
    assert!(validate_deadline(/*now*/ 10, 10 + MAX_PLASTICITY_DEADLINE_SECONDS + 1).is_err());
}

#[test]
fn runtime_work_budget_is_bounded() {
    assert!(validate_budget(MAX_PLASTICITY_ESTIMATED_BYTES, /*estimated_work*/ 1).is_ok());
    assert!(
        validate_budget(
            MAX_PLASTICITY_ESTIMATED_BYTES + 1,
            /*estimated_work*/ 1
        )
        .is_err()
    );
    assert!(
        validate_budget(
            /*estimated_bytes*/ 1,
            MAX_PLASTICITY_ESTIMATED_WORK + 1
        )
        .is_err()
    );
}
#[tokio::test]
async fn full_queue_honors_cancellation_without_enqueue() -> Result<(), Box<dyn StdError>> {
    let (sender, mut receive_commands) = mpsc::channel(/*buffer*/ 1);
    sender.send(/*value*/ 0_u8).await?;
    let cancellation = CancellationToken::new();
    let control = control_with_test_budget(Duration::from_secs(/*secs*/ 10), cancellation.clone())?;
    let (_response, receive) = oneshot::channel::<Result<u8, PlasticityRuntimeCallErrorV1>>();
    let mut call = tokio::spawn(async move {
        send_and_receive(&sender, /*command*/ 1_u8, receive, &control).await
    });
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 30), &mut call)
            .await
            .is_err()
    );
    cancellation.cancel();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), call).await??,
        Err(PlasticityRuntimeCallErrorV1::Cancelled)
    ));
    assert_eq!(receive_commands.recv().await, Some(0));
    assert_eq!(receive_commands.recv().await, None);
    Ok(())
}

#[tokio::test]
async fn full_queue_expires_before_owner_accepts_command() -> Result<(), Box<dyn StdError>> {
    let (sender, mut receive_commands) = mpsc::channel(/*buffer*/ 1);
    sender.send(/*value*/ 0_u8).await?;
    let control = control_with_test_budget(
        Duration::from_millis(/*millis*/ 100),
        CancellationToken::new(),
    )?;
    let (_response, receive) = oneshot::channel::<Result<u8, PlasticityRuntimeCallErrorV1>>();
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 2),
        send_and_receive(&sender, /*command*/ 1_u8, receive, &control),
    )
    .await?;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
    ));
    assert_eq!(receive_commands.recv().await, Some(0));
    assert!(matches!(
        receive_commands.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    ));
    Ok(())
}

#[tokio::test]
async fn receipt_wait_uses_remaining_deadline_after_full_queue() -> Result<(), Box<dyn StdError>> {
    let (sender, mut receive_commands) = mpsc::channel(/*buffer*/ 1);
    sender.send(/*value*/ 0_u8).await?;
    let control =
        control_with_test_budget(Duration::from_secs(/*secs*/ 1), CancellationToken::new())?;
    let (_response, receive) = oneshot::channel::<Result<u8, PlasticityRuntimeCallErrorV1>>();
    let call = tokio::spawn(async move {
        send_and_receive(&sender, /*command*/ 1_u8, receive, &control).await
    });
    tokio::time::sleep(Duration::from_millis(/*millis*/ 700)).await;
    assert_eq!(receive_commands.recv().await, Some(0));
    assert_eq!(receive_commands.recv().await, Some(1));
    assert!(matches!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 550), call).await??,
        Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
    ));
    Ok(())
}

#[test]
fn legacy_evidence_clock_is_not_reinterpreted_as_wall_time() -> Result<(), Box<dyn StdError>> {
    let control = RuntimeRequestControlV1::legacy(
        CancellationToken::new(),
        /*estimated_bytes*/ 0,
        /*estimated_work*/ 0,
    )?;
    assert!(control.check().is_ok());
    assert!(matches!(
        RuntimeRequestControlV1::absolute(
            /*deadline_unix_seconds*/ 80,
            CancellationToken::new(),
            /*estimated_bytes*/ 0,
            /*estimated_work*/ 0,
        ),
        Err(PlasticityRuntimeCallErrorV1::InvalidDeadline)
    ));
    Ok(())
}

#[tokio::test]
async fn request_deadline_keeps_parent_and_other_full_queue_request_alive()
-> Result<(), Box<dyn StdError>> {
    let parent = CancellationToken::new();
    let (first_sender, mut first_commands) = mpsc::channel(/*buffer*/ 1);
    let (second_sender, mut second_commands) = mpsc::channel(/*buffer*/ 1);
    first_sender.send(/*value*/ 0_u8).await?;
    second_sender.send(/*value*/ 0_u8).await?;
    let first_control =
        control_with_test_budget(Duration::from_millis(/*millis*/ 100), parent.clone())?;
    let second_control =
        control_with_test_budget(Duration::from_secs(/*secs*/ 10), parent.clone())?;
    let (_first_response, first_receive) =
        oneshot::channel::<Result<u8, PlasticityRuntimeCallErrorV1>>();
    let (_second_response, second_receive) =
        oneshot::channel::<Result<u8, PlasticityRuntimeCallErrorV1>>();
    let first = tokio::spawn(async move {
        send_and_receive(
            &first_sender,
            /*command*/ 1_u8,
            first_receive,
            &first_control,
        )
        .await
    });
    let mut second = tokio::spawn(async move {
        send_and_receive(
            &second_sender,
            /*command*/ 1_u8,
            second_receive,
            &second_control,
        )
        .await
    });

    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), first).await??,
        Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
    ));
    assert!(
        !parent.is_cancelled(),
        "one request deadline must not cancel its caller's shared scope"
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 30), &mut second)
            .await
            .is_err(),
        "the other full-queue request must remain pending"
    );
    parent.cancel();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), second).await??,
        Err(PlasticityRuntimeCallErrorV1::Cancelled)
    ));
    assert_eq!(first_commands.recv().await, Some(0));
    assert_eq!(first_commands.recv().await, None);
    assert_eq!(second_commands.recv().await, Some(0));
    assert_eq!(second_commands.recv().await, None);
    Ok(())
}
