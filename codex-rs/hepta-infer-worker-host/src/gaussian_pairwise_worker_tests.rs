use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;

use super::*;
use codex_hepta_neuron::GaussianPairwiseObservationV1;

const MODEL: &[u8] = include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/native_t1.bin");

fn worker() -> GaussianPairwiseWorkerV1 {
    let path = std::env::var_os("HEPTA_TEST_GAUSSIAN_WORKER_EXE")
        .expect("explicit same-source hepta-infer-worker required");
    let digest = std::env::var("HEPTA_TEST_GAUSSIAN_WORKER_SHA256")
        .expect("same-source worker SHA256 required")
        .parse::<Digest32>()
        .unwrap();
    GaussianPairwiseWorkerV1::prepare(Path::new(&path), digest).unwrap()
}

fn seed_request() -> GaussianPairwiseRequestV1 {
    let seed = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    GaussianPairwiseRequestV1::seed(MODEL, seed.generation()).unwrap()
}

#[tokio::test]
async fn actual_worker_captures_seed_then_original_input_step_without_owner() {
    let mut worker = worker();
    let cancellation = CancellationToken::new();
    let request = seed_request();
    let seed = worker
        .execute(
            &request,
            GaussianPairwiseLocalPurposeV1::FreshTransition,
            Instant::now() + MAX_WALL,
            &cancellation,
        )
        .await;
    assert_eq!(seed.frame().unwrap().as_bytes(), SEED);
    assert!(seed.observation().reaped);
    assert_eq!(seed.observation().exit_code, Some(0));
    assert_eq!(
        seed.observation().request_digest,
        Digest32::of_bytes(request.as_bytes())
    );
    let first_request = GaussianPairwiseRequestV1::step(
        MODEL,
        seed.frame().unwrap(),
        GaussianPairwiseObservationV1::Negative,
    )
    .unwrap();
    let first = worker
        .execute(
            &first_request,
            GaussianPairwiseLocalPurposeV1::FreshTransition,
            Instant::now() + MAX_WALL,
            &cancellation,
        )
        .await;
    let actual = first.frame().unwrap();
    assert_eq!(&actual.as_bytes()[..88], &FIRST[..88]);
    assert_eq!(&actual.as_bytes()[120..], &FIRST[120..]);
    assert_eq!(
        first_request.decode_output(actual.as_bytes()).as_ref(),
        Ok(actual)
    );
    assert!(first.observation().reaped && first.observation().elapsed_nanos > 0);
    println!(
        "gaussian_worker_success seed={:?} step={:?}",
        seed.observation(),
        first.observation()
    );
}

#[tokio::test]
async fn actual_hia_allocator_null_is_retained_after_waiter_drop_and_explicit_call_survives() {
    let mut worker = worker();
    let request = seed_request();
    let before = request.clone();
    let fault = PathBuf::from(
        std::env::var_os("HEPTA_TEST_GAUSSIAN_FAULT_SO")
            .expect("compiled original C fault fixture required"),
    );
    let fault_pin = std::env::var("HEPTA_TEST_GAUSSIAN_FAULT_SHA256")
        .expect("fault fixture SHA256 required")
        .parse::<Digest32>()
        .unwrap();
    assert_eq!(
        Digest32::of_bytes(&std::fs::read(&fault).unwrap()),
        fault_pin
    );
    let purpose = GaussianPairwiseLocalPurposeV1::FreshTransition;
    let mut command = command(&worker.prepared, purpose);
    // Production commands clear their environment. Only this private test adds
    // the fixture interposer, which refuses the actual HIA 43,560-byte scratch.
    command.env("LD_PRELOAD", &fault);
    let started = Instant::now();
    // Exercise the same owned task as execute, then discard its waiter. The
    // actual trap/cost must remain available before another call is admitted.
    let task = tokio::spawn(perform(
        Arc::clone(&worker.prepared),
        request.clone(),
        purpose,
        started,
        started + MAX_WALL,
        CancellationToken::new(),
        command,
    ));
    drop(task);
    tokio::time::timeout(MAX_WALL + CLEANUP_WALL + Duration::from_secs(1), async {
        loop {
            if matches!(
                &*worker.prepared.completion.lock().await,
                Completion::Complete(_)
            ) {
                break;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    let blocked = worker
        .execute(
            &request,
            purpose,
            Instant::now() + MAX_WALL,
            &CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        blocked.frame(),
        Err(GaussianPairwiseWorkerErrorV1::PreviousCompletionPending)
    ));
    assert_eq!(blocked.observation().child_pid, None);
    let failed = worker
        .take_completed()
        .await
        .expect("original child observation retained");
    assert!(matches!(
        failed.frame(),
        Err(GaussianPairwiseWorkerErrorV1::ChildExit)
    ));
    assert_eq!(failed.observation().signal, Some(libc::SIGILL));
    assert_eq!(failed.observation().stdout_bytes, 0);
    assert!(failed.observation().reaped && failed.observation().elapsed_nanos > 0);
    assert!(
        String::from_utf8_lossy(&failed.observation().stderr)
            .contains("calloc(43560) returned NULL")
    );
    assert_eq!(request, before);
    assert!(worker.take_completed().await.is_none());
    println!("gaussian_worker_allocator_null {:?}", failed.observation());
    let fresh = worker
        .execute(
            &request,
            purpose,
            Instant::now() + MAX_WALL,
            &CancellationToken::new(),
        )
        .await;
    assert_eq!(fresh.frame().unwrap().as_bytes(), SEED);
    assert!(fresh.observation().reaped);
    println!(
        "gaussian_worker_after_explicit_new_call {:?}",
        fresh.observation()
    );
}

#[tokio::test]
async fn actual_worker_numeric_rejection_has_no_accepted_frame_or_retry() {
    let mut worker = worker();
    let mut model = MODEL.to_vec();
    model[128..136].copy_from_slice(&0x7ff8_0000_0000_0000_u64.to_le_bytes());
    let request = GaussianPairwiseRequestV1::seed(&model, 7).unwrap();
    let before = request.clone();
    let failed = worker
        .execute(
            &request,
            GaussianPairwiseLocalPurposeV1::FreshTransition,
            Instant::now() + MAX_WALL,
            &CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        failed.frame(),
        Err(GaussianPairwiseWorkerErrorV1::ChildExit)
    ));
    assert!(failed.observation().reaped);
    assert_eq!(failed.observation().stdout_bytes, 0);
    assert_eq!(failed.observation().signal, None);
    assert_eq!(request, before);
    println!("gaussian_worker_numeric_refusal {:?}", failed.observation());
}

#[tokio::test]
async fn cancellation_and_absolute_deadline_reap_real_children_and_prevent_dispatch() {
    let mut worker = worker();
    let request = seed_request();
    let purpose = GaussianPairwiseLocalPurposeV1::FreshTransition;
    let cancellation = CancellationToken::new();
    cancellation.cancel();
    let not_started = worker
        .execute(&request, purpose, Instant::now() + MAX_WALL, &cancellation)
        .await;
    assert!(matches!(
        not_started.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    assert_eq!(not_started.observation().child_pid, None);
    let cancelled = collect(
        command(&worker.prepared, purpose).spawn().unwrap(),
        &request,
        purpose,
        worker.prepared.digest,
        Instant::now() + MAX_WALL,
        &cancellation,
    )
    .await;
    assert!(matches!(
        cancelled.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    assert!(cancelled.observation().child_pid.is_some() && cancelled.observation().reaped);
    let expired = Instant::now() - Duration::from_secs(1);
    let token = CancellationToken::new();
    let not_started = worker.execute(&request, purpose, expired, &token).await;
    assert!(matches!(
        not_started.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Deadline)
    ));
    assert_eq!(not_started.observation().child_pid, None);
    let timed_out = collect(
        command(&worker.prepared, purpose).spawn().unwrap(),
        &request,
        purpose,
        worker.prepared.digest,
        expired,
        &token,
    )
    .await;
    assert!(matches!(
        timed_out.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Deadline)
    ));
    assert!(timed_out.observation().child_pid.is_some() && timed_out.observation().reaped);
    println!(
        "gaussian_worker_cancel {:?} deadline {:?}",
        cancelled.observation(),
        timed_out.observation()
    );
}

#[tokio::test]
async fn public_execute_drop_after_child_spawn_retains_original_cleanup_once() {
    struct ResumeOnDrop(Arc<DispatchTestEvents>);
    impl Drop for ResumeOnDrop {
        fn drop(&mut self) {
            self.0.resume_collect.notify_one();
        }
    }

    let mut worker = worker();
    let events = Arc::new(DispatchTestEvents::default());
    Arc::get_mut(&mut worker.prepared)
        .expect("new prepared handle is unique")
        .dispatch_test_events = Some(Arc::clone(&events));
    let request = seed_request();
    let before = request.clone();
    let cancellation = CancellationToken::new();
    let purpose = GaussianPairwiseLocalPurposeV1::FreshTransition;
    let release = ResumeOnDrop(Arc::clone(&events));
    let mut future =
        Box::pin(worker.execute(&request, purpose, Instant::now() + MAX_WALL, &cancellation));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.spawned.notified() => {}
            attempt = &mut future => {
                panic!("execute completed before the original child event: {attempt:?}");
            }
        }
    })
    .await
    .expect("original child spawn event");
    let child_pid = events.child_pid.load(Ordering::SeqCst);
    assert!(child_pid > 0);
    assert_eq!(events.spawn_count.load(Ordering::SeqCst), 1);
    assert!(!cancellation.is_cancelled());

    // The public future's own DropGuard requests cancellation. The owned task
    // remains paused only at the test event after the real child was spawned,
    // before collect writes stdin. No arbitrary sleep selects this ordering.
    drop(future);
    drop(release);
    tokio::time::timeout(MAX_WALL + CLEANUP_WALL, events.stored.notified())
        .await
        .expect("original owned task retained its cleanup observation");
    let attempt = worker
        .take_completed()
        .await
        .expect("original retained completion");
    assert!(matches!(
        attempt.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    assert_eq!(attempt.observation().child_pid, Some(child_pid));
    assert_eq!(
        attempt.observation().request_digest,
        Digest32::of_bytes(request.as_bytes())
    );
    assert_eq!(attempt.observation().stdout_bytes, 0);
    assert!(attempt.observation().reaped);
    assert!(attempt.observation().elapsed_nanos > 0);
    assert_eq!(request, before);
    assert!(!cancellation.is_cancelled());
    assert_eq!(events.spawn_count.load(Ordering::SeqCst), 1);
    assert!(worker.take_completed().await.is_none());
    println!(
        "gaussian_worker_public_future_drop {:?}",
        attempt.observation()
    );
}

struct ResumeReturnOnDrop(Arc<ReturnTestEvents>);

impl Drop for ResumeReturnOnDrop {
    fn drop(&mut self) {
        self.0.resume_publication.notify_one();
    }
}

fn observe_normal_return(worker: &mut GaussianPairwiseWorkerV1) -> Arc<ReturnTestEvents> {
    let events = Arc::new(ReturnTestEvents::default());
    Arc::get_mut(&mut worker.prepared)
        .expect("new prepared handle is unique")
        .return_test_events = Some(Arc::clone(&events));
    events
}

#[tokio::test]
async fn public_execute_drop_after_normal_capture_retains_complete_original_frame() {
    let mut worker = worker();
    let events = observe_normal_return(&mut worker);
    let request = seed_request();
    let cancellation = CancellationToken::new();
    let release = ResumeReturnOnDrop(Arc::clone(&events));
    let mut future = Box::pin(worker.execute(
        &request,
        GaussianPairwiseLocalPurposeV1::FreshTransition,
        Instant::now() + MAX_WALL,
        &cancellation,
    ));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.captured.notified() => {}
            attempt = &mut future => {
                panic!("execute returned before complete normal capture: {attempt:?}");
            }
        }
    })
    .await
    .expect("original complete normal capture");
    assert_eq!(events.captured_count.load(Ordering::SeqCst), 1);
    drop(future);
    drop(release);
    tokio::time::timeout(CLEANUP_WALL, events.stored.notified())
        .await
        .expect("same task publishes its retained original return");
    let attempt = worker
        .take_completed()
        .await
        .expect("retained original completion");
    assert!(matches!(
        attempt.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    let normal = attempt
        .normal_return()
        .expect("normal frame survives denied delivery");
    assert_eq!(normal.frame().as_bytes(), SEED);
    assert_eq!(
        request.decode_output(normal.frame().as_bytes()).as_ref(),
        Ok(normal.frame())
    );
    assert_eq!(
        attempt.observation().request_digest,
        Digest32::of_bytes(request.as_bytes())
    );
    assert_eq!(attempt.observation().stdout_digest, normal.frame().digest());
    assert_eq!(attempt.observation().exit_code, Some(0));
    assert!(attempt.observation().reaped);
    assert!(!attempt.observation().cleanup_signal_sent);
    assert!(!cancellation.is_cancelled());
    assert_eq!(events.captured_count.load(Ordering::SeqCst), 1);
    assert!(worker.take_completed().await.is_none());
}

#[tokio::test]
async fn normal_capture_survives_absolute_deadline_before_public_delivery() {
    let mut worker = worker();
    let events = observe_normal_return(&mut worker);
    let request = seed_request();
    let cancellation = CancellationToken::new();
    let deadline = Instant::now() + MAX_WALL;
    let release = ResumeReturnOnDrop(Arc::clone(&events));
    let mut future = Box::pin(worker.execute(
        &request,
        GaussianPairwiseLocalPurposeV1::FreshTransition,
        deadline,
        &cancellation,
    ));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.captured.notified() => {}
            attempt = &mut future => {
                panic!("execute returned before complete normal capture: {attempt:?}");
            }
        }
    })
    .await
    .expect("original complete normal capture");
    // The original child has already completed and is held at a deterministic
    // test event. Waiting for the exact D does not race native execution.
    tokio::time::sleep_until(deadline.into()).await;
    drop(release);
    let attempt = tokio::time::timeout(CLEANUP_WALL, &mut future)
        .await
        .expect("same public execute finishes");
    assert!(matches!(
        attempt.frame(),
        Err(GaussianPairwiseWorkerErrorV1::Deadline)
    ));
    let normal = attempt
        .normal_return()
        .expect("normal frame survives deadline");
    assert_eq!(normal.frame().as_bytes(), SEED);
    assert!(normal.observed_at() < deadline);
    assert_eq!(attempt.observation().stdout_digest, normal.frame().digest());
    assert_eq!(attempt.observation().exit_code, Some(0));
    assert!(attempt.observation().reaped);
    assert!(!attempt.observation().cleanup_signal_sent);
    assert_eq!(events.captured_count.load(Ordering::SeqCst), 1);
    drop(future);
    assert!(worker.take_completed().await.is_none());
}
