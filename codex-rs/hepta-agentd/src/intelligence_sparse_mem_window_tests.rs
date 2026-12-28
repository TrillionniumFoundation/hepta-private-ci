//! Original read-use clocks and physical worker lifetime remain bounded.
use pretty_assertions::assert_eq;

use super::*;
use tokio::time::timeout;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_clock_changes_at_every_boundary_refuse_late_features() {
    for (at, change) in [
        (1, "expired"),
        (1, "epoch"),
        (2, "backward"),
        (3, "epoch"),
        (4, "expired"),
        (5, "backward"),
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let (source, query) = produce(
            path.path(),
            &value,
            /*observation*/ 1,
            MEM_Q24 / 2,
            &mut LiteralMemPort::default(),
        );
        let calls = Arc::new(AtomicUsize::new(0));
        let seen = Arc::clone(&calls);
        let clock = move || {
            let call = seen.fetch_add(1, Ordering::SeqCst) + 1;
            let mut sample = fixed_clock();
            if call == at {
                match change {
                    "expired" => sample.micros = READ_DEADLINE,
                    "epoch" => sample.epoch = digest("changed-clock"),
                    "backward" => sample.micros -= 1,
                    _ => unreachable!(),
                }
            }
            sample
        };
        let capture = Arc::new(Mutex::new(Vec::new()));
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &source,
            read_use(&value, query),
            clock,
            Arc::clone(&capture),
            ScoreMode::Exact,
        );
        assert!(
            complete(
                stage,
                canonical_input(&value),
                value.inputs.intuition_request
            )
            .await
            .is_err(),
            "{at}/{change}"
        );
        assert_eq!(calls.load(Ordering::SeqCst), at);
        assert_eq!(capture.lock().expect("capture").len(), usize::from(at >= 4));
        assert_eq!(owner_bytes(path.path()), before);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_completion_keeps_its_context_template_and_private_expiry() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let (source, query) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut LiteralMemPort::default(),
    );
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request.clone();
    let before = owner_bytes(path.path());
    let stage = boxed_stage(
        path.path(),
        &source,
        read_use(&value, query),
        || crate::AgentdSparseMemClockSampleV1 {
            micros: READ_DEADLINE - 1_000_000,
            ..fixed_clock()
        },
        Arc::new(Mutex::new(Vec::new())),
        ScoreMode::Exact,
    );
    let completion = complete(stage, input.clone(), template.clone())
        .await
        .expect("original timely completion");
    assert!(completion.binds(&input, &template));
    for change in [
        "snapshot",
        "objective",
        "run",
        "ndu",
        "candidates",
        "template",
    ] {
        let mut input = input.clone();
        let mut template = template.clone();
        match change {
            "snapshot" => input.snapshot_digest = digest("changed-snapshot"),
            "objective" => input.objective_digest = digest("changed-objective"),
            "run" => input.run_id = id("changed-run"),
            "ndu" => input.predecessor_digest = digest("changed-ndu"),
            "candidates" => input.candidate_set_digest = digest("changed-candidates"),
            "template" => template.sequence += 1,
            _ => unreachable!(),
        }
        assert!(!completion.binds(&input, &template), "{change}");
    }
    tokio::time::sleep(Duration::from_millis(1_050)).await;
    assert!(!completion.binds(&input, &template));
    assert_eq!(owner_bytes(path.path()), before);
}

struct CachedStage {
    read_use: crate::AgentdSparseMemReadUseV1,
    completion: Option<crate::AgentdSparseMemStageCompletionV1>,
}
impl crate::AgentdSparseMemCellStageV1 for CachedStage {
    fn read_use(&self) -> &crate::AgentdSparseMemReadUseV1 {
        &self.read_use
    }
    fn complete_in_worker(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
        _: crate::AgentdCellStageExecutionV1,
    ) -> Result<crate::AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
        Ok(self.completion.take().expect("one retained completion"))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_outer_stage_refuses_old_completion_under_a_renewed_read_use() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let (source, query) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut LiteralMemPort::default(),
    );
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request.clone();
    let original = read_use(&value, query.clone());
    let stage = boxed_stage(
        path.path(),
        &source,
        original,
        fixed_clock,
        Arc::new(Mutex::new(Vec::new())),
        ScoreMode::Exact,
    );
    let completion = complete(stage, input.clone(), template.clone())
        .await
        .expect("timely completion");
    assert!(completion.binds(&input, &template));
    let renewed = crate::AgentdSparseMemReadUseV1::new(
        &input,
        &template,
        query,
        fixed_clock().epoch,
        READ_DEADLINE + 1,
    )
    .expect("distinct host plan");
    let stage = crate::AgentdCanonicalCellStageV3::SparseMem(Box::new(CachedStage {
        read_use: renewed,
        completion: Some(completion),
    }));
    let scopes = stage.scopes();
    let before = owner_bytes(path.path());
    let result = run_stage(
        value,
        path.path(),
        stage,
        scopes,
        ReturnMode::Exact,
        Arc::new(Mutex::new(Vec::new())),
    )
    .await;
    assert!(matches!(
        result.result,
        Err(AgentdIntelligenceProductError::Canonical(_))
    ));
    assert!(result.observed.is_empty());
    assert_eq!(owner_bytes(path.path()), before);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_expired_worker_context_never_polls_owner_or_clock() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let (source, query) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut LiteralMemPort::default(),
    );
    let calls = Arc::new(AtomicUsize::new(0));
    let count = Arc::clone(&calls);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let before = owner_bytes(path.path());
    let mut stage = boxed_stage(
        path.path(),
        &source,
        read_use(&value, query),
        move || {
            count.fetch_add(1, Ordering::SeqCst);
            fixed_clock()
        },
        Arc::clone(&capture),
        ScoreMode::Exact,
    );
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request;
    let runtime = tokio::runtime::Handle::current();
    let result = tokio::task::spawn_blocking(move || {
        let execution = crate::AgentdCellStageExecutionV1::new(
            runtime,
            Instant::now() + Duration::from_millis(10),
            &input,
        )
        .expect("live token");
        std::thread::sleep(Duration::from_millis(20));
        stage.complete_in_worker(&input, template, execution)
    })
    .await
    .expect("worker");
    assert!(matches!(
        result,
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::TimedOut,
            ..
        })
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(owner_bytes(path.path()), before);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn timed_out_composite_read_holds_the_worker_until_physical_return() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let (source, query) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut LiteralMemPort::default(),
    );
    let use_ = crate::AgentdSparseMemReadUseV1::new(
        &canonical_input(&value),
        &value.inputs.intuition_request,
        query,
        fixed_clock().epoch,
        /*deadline_micros*/ 500_000,
    )
    .expect("short original read-use");
    let authority = path.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let mut runner = fixture_runner(authority, authority_verifier()).expect("runner");
    runner.worker_slots = Arc::new(tokio::sync::Semaphore::new(1));
    let runner = Arc::new(runner);
    let mut record = cell::live_record(&value);
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 1000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;
    let (entered, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel(1);
    let finished = Arc::new(AtomicUsize::new(0));
    let terminal = Arc::clone(&finished);
    let mut entered = Some(entered);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let before = owner_bytes(path.path());
    let stage = boxed_stage(
        path.path(),
        &source,
        use_,
        move || {
            entered
                .take()
                .expect("one blocked sample")
                .send(())
                .expect("announce");
            finish
                .recv_timeout(Duration::from_secs(10))
                .expect("bounded fixture release");
            terminal.fetch_add(1, Ordering::SeqCst);
            fixed_clock()
        },
        Arc::clone(&capture),
        ScoreMode::Exact,
    );
    let stage = crate::AgentdCanonicalCellStageV3::SparseMem(stage);
    let scopes = stage.scopes();
    let first_runner = Arc::clone(&runner);
    let first = tokio::spawn(async move {
        first_runner
            .prepare_canonical_cell_v3_for_run_start(
                &record,
                value.request,
                value.inputs,
                scopes,
                stage,
                /*selected_evaluation*/ None,
            )
            .await
    });
    timeout(Duration::from_secs(5), ready)
        .await
        .expect("sample began")
        .expect("entered");
    assert!(matches!(
        timeout(Duration::from_secs(3), first)
            .await
            .expect("outer deadline")
            .expect("request"),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(finished.load(Ordering::SeqCst), 0);
    assert_eq!(runner.worker_slots.available_permits(), 0);
    let next = fixture();
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), next.request, next.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Busy)
    ));
    release.send(()).expect("release sample");
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("physical return");
    assert_eq!(finished.load(Ordering::SeqCst), 1);
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(owner_bytes(path.path()), before);
}
