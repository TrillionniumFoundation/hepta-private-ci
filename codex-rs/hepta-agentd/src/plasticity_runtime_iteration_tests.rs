use super::*;
use crate::DurableIterationJournalErrorV1;
use crate::DurableIterationTerminalJournalV1;
use crate::SelfIterationParameterSubmissionV1;
use crate::SelfIterationPlasticityErrorV1;
use crate::SelfIterationRuntimeErrorV1;
use crate::SelfIterationTopologySubmissionV1;
use crate::parameter_iteration_proposal_id_v1;
use crate::topology_iteration_proposal_id_v1;
use codex_hepta_learning_artifacts::IterationEnvelopeV1;
use std::sync::atomic::AtomicUsize;

const ITERATION_FENCE: u64 = 7;

struct RunningIteration {
    handle: PlasticityRuntimeHandleV1,
    state: Arc<AgentdState>,
    parameter: ParameterPlasticityProductRequestV1,
    topology: TopologyPlasticityProductRequestV1,
    stores: Arc<Mutex<PlasticityRuntimeStoresV1>>,
    cancellation: CancellationToken,
    task: tokio::task::JoinHandle<Result<(), AgentdError>>,
    _daemon: AgentdFixture,
    root: TempDir,
    baseline_product: [Vec<u8>; 4],
}

impl RunningIteration {
    async fn start(maximum_records: Option<usize>) -> TestResult<Self> {
        Self::with_clock(maximum_records, Arc::new(|| Ok(50))).await
    }

    async fn with_clock(
        maximum_records: Option<usize>,
        clock: Arc<dyn Fn() -> Result<u64, AgentdError> + Send + Sync>,
    ) -> TestResult<Self> {
        let mut baseline_product = None;
        let fixture = SchedulerFixture::with_bootstrap(|bootstrap, root| {
            // Capture the real initialized files before any runtime owner exists.
            // Reopen that same complete, unacknowledged bootstrap with its
            // original scopes/fences; never unlock a running product writer.
            drop(bootstrap.parameter_writer);
            drop(bootstrap.parameter_anchor_store);
            drop(bootstrap.topology_writer);
            drop(bootstrap.topology_anchor_store);
            baseline_product = Some(closed_product_image(root)?);
            let files = runtime_files(root);
            let (parameter_writer, parameter_anchor_store) =
                crate::resume_agentd_plasticity_writer_v1(
                    existing_file(&files.parameter_registry),
                    existing_file(&files.parameter_anchor),
                    digest("parameter-registry:scope"),
                    /*maximum_records*/ 32,
                )?;
            let (topology_writer, topology_anchor_store) = crate::resume_agentd_topology_writer_v1(
                existing_file(&files.topology_registry),
                existing_file(&files.topology_anchor),
                digest("topology-registry:scope"),
                /*maximum_records*/ 32,
            )?;
            let bootstrap = PlasticityRuntimeBootstrapV1 {
                parameter_writer,
                parameter_anchor_store,
                topology_writer,
                topology_anchor_store,
                ..bootstrap
            };
            match maximum_records {
                Some(maximum_records) => {
                    let scope = digest("iteration:runtime:scope");
                    let journal = DurableIterationTerminalJournalV1::bootstrap_new(
                        new_file(&root.join("iteration-terminal")),
                        scope,
                        ITERATION_FENCE,
                        maximum_records,
                    )?;
                    Ok(bootstrap.with_iteration_journal(journal, scope, ITERATION_FENCE)?)
                }
                None => Ok(bootstrap),
            }
        })
        .await?;
        let baseline_product = baseline_product
            .ok_or_else(|| std::io::Error::other("bootstrap image was not captured"))?;
        let SchedulerFixture {
            mut owner,
            handle,
            state,
            parameter,
            topology,
            _daemon,
            root,
        } = fixture;
        state.attach_plasticity_runtime(handle.clone())?;
        let stores = Arc::clone(&owner.stores);
        let cancellation = CancellationToken::new();
        let task_state = Arc::clone(&state);
        let lifetime = RuntimeExecutionLifetimeV1 {
            cancellation: cancellation.clone(),
            service_clock: RuntimeServiceClockV1::Fixture(clock),
            _process_writer_lock: None,
        };
        let task = tokio::spawn(async move { owner.run_commands(task_state, lifetime).await });
        Ok(Self {
            handle,
            state,
            parameter,
            topology,
            stores,
            cancellation,
            task,
            _daemon,
            root,
            baseline_product,
        })
    }

    fn parameter_submission(&self) -> TestResult<SelfIterationParameterSubmissionV1> {
        let mut request = self.parameter.clone();
        let envelope = envelope(
            "iteration:parameter",
            request.admission.objective_digest,
            request.coverage.mutation_grammar_digest,
        );
        request.proposal_id =
            parameter_iteration_proposal_id_v1(&envelope, &request.coverage, &request)?;
        Ok(SelfIterationParameterSubmissionV1 {
            envelope,
            coverage: request.coverage.clone(),
            coverage_attestation: request.coverage_attestation.clone(),
            request,
            deadline_unix_seconds: 80,
        })
    }

    fn topology_submission(&self) -> TestResult<SelfIterationTopologySubmissionV1> {
        let mut request = self.topology.clone();
        let envelope = envelope(
            "iteration:topology",
            request.admission.objective_digest,
            digest("iteration:topology:grammar"),
        );
        request.proposal_id = topology_iteration_proposal_id_v1(&envelope, &request)?;
        Ok(SelfIterationTopologySubmissionV1 {
            envelope,
            request,
            deadline_unix_seconds: 80,
        })
    }

    fn initial_product_image(&self) -> [Vec<u8>; 4] {
        self.baseline_product.clone()
    }

    fn journal_image(&self) -> TestResult<Vec<u8>> {
        let mut stores = self
            .stores
            .lock()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        let journal = stores
            .iteration_journal
            .as_mut()
            .ok_or_else(|| std::io::Error::other("journal absent"))?;
        Ok(journal.test_bytes_preserving_cursor()?)
    }

    fn record_count(&self) -> TestResult<usize> {
        let stores = self
            .stores
            .lock()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        let journal = stores
            .iteration_journal
            .as_ref()
            .ok_or_else(|| std::io::Error::other("journal absent"))?;
        Ok(journal.record_count())
    }

    async fn shutdown_image(self) -> TestResult<[Vec<u8>; 4]> {
        self.cancellation.cancel();
        tokio::time::timeout(Duration::from_secs(5), self.task).await???;
        let stores = Arc::try_unwrap(self.stores)
            .map_err(|_| std::io::Error::other("runtime stores remain owned after shutdown"))?
            .into_inner()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        drop(stores);
        closed_product_image(self.root.path())
    }
}

fn closed_product_image(root: &Path) -> TestResult<[Vec<u8>; 4]> {
    let files = runtime_files(root);
    Ok([
        fs::read(files.parameter_registry)?,
        fs::read(files.parameter_anchor)?,
        fs::read(files.topology_registry)?,
        fs::read(files.topology_anchor)?,
    ])
}

fn envelope(
    name: &str,
    objective_digest: Digest32,
    grammar_digest: Digest32,
) -> IterationEnvelopeV1 {
    IterationEnvelopeV1 {
        envelope_id: id(name),
        base_commit: digest("iteration:base:commit"),
        base_tree: digest("iteration:base:tree"),
        objective_digest,
        grammar_digest,
        maximum_files: 8,
        maximum_diff_bytes: 4_096,
        maximum_candidates: 8,
        maximum_parallel_sandboxes: 2,
        expiry_unix_seconds: 80,
    }
}

#[tokio::test]
async fn missing_journal_rejects_before_product_and_preserves_ordinary_submission() -> TestResult {
    let fixture = RunningIteration::start(None).await?;
    let before = fixture.initial_product_image();
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(
            fixture.parameter_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::JournalUnavailable
        ))
    ));
    assert!(!fixture.root.path().join("iteration-terminal").exists());
    assert_eq!(fixture.shutdown_image().await?, before);
    let compatible = RunningIteration::start(None).await?;
    let before = compatible.initial_product_image();
    compatible
        .handle
        .propose_parameter(compatible.parameter.clone(), /*now*/ 50)
        .await?;
    assert_ne!(compatible.shutdown_image().await?, before);
    Ok(())
}

#[tokio::test]
async fn outer_metadata_and_full_evaluator_authentication_reject_before_product() -> TestResult {
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let journal_before = fixture.journal_image()?;
    let mut mismatched = fixture.parameter_submission()?;
    mismatched.coverage.coverage_digest = digest("unbound outer coverage");
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(mismatched, /*now*/ 50, CancellationToken::new())
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::SubmissionRejected(
                SelfIterationPlasticityErrorV1::Binding("product coverage")
            )
        ))
    ));
    let mut invalid_evaluator = fixture.parameter_submission()?;
    invalid_evaluator
        .request
        .no_change_attestation
        .as_mut()
        .ok_or_else(|| std::io::Error::other("fixture evaluator absent"))?
        .signature[0] ^= 1;
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(
            invalid_evaluator,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::ParameterAuthenticationRejected(_)
        ))
    ));
    let mut invalid_topology = fixture.topology_submission()?;
    invalid_topology.envelope.maximum_candidates = 1;
    let result = fixture
        .state
        .submit_self_iteration_topology_v1(
            invalid_topology,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::SubmissionRejected(
                SelfIterationPlasticityErrorV1::CandidateBudgetExceeded
            )
        ))
    ));
    assert_eq!(fixture.journal_image()?, journal_before);
    assert_eq!(fixture.record_count()?, 0);
    assert_eq!(fixture.shutdown_image().await?, before);
    Ok(())
}

#[tokio::test]
async fn both_kinds_return_only_after_product_anchor_and_reopenable_terminal() -> TestResult {
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let parameter = fixture
        .state
        .submit_self_iteration_parameter_v1(
            fixture.parameter_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    let topology = fixture
        .state
        .submit_self_iteration_topology_v1(
            fixture.topology_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    assert!(!parameter.committed_anchor_frame_digest.is_zero());
    assert!(!topology.committed_anchor_frame_digest.is_zero());
    assert_eq!(parameter.registry_sequence, 1);
    assert_eq!(topology.registry_sequence, 1);
    assert_eq!(fixture.record_count()?, 2);
    let journal_before = fixture.journal_image()?;
    {
        let mut stores = fixture
            .stores
            .lock()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        drop(stores.iteration_journal.take());
        let journal = DurableIterationTerminalJournalV1::reopen(
            existing_file(&fixture.root.path().join("iteration-terminal")),
            digest("iteration:runtime:scope"),
            ITERATION_FENCE,
            /*maximum_records*/ 8,
        )?;
        assert_eq!(journal.record_count(), 2);
        stores.iteration_journal = Some(journal);
    }
    assert_eq!(fixture.journal_image()?, journal_before);
    for (old, current) in before.iter().zip(fixture.shutdown_image().await?) {
        assert_ne!(*old, current);
    }
    Ok(())
}

#[tokio::test]
async fn capacity_rejects_only_new_identity_and_existing_identity_is_reauthenticated() -> TestResult
{
    let control = RunningIteration::start(Some(1)).await?;
    let submission = control.parameter_submission()?;
    let initial = control.initial_product_image();
    let expected = control
        .state
        .submit_self_iteration_parameter_v1(
            submission.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    let expected_journal = control.journal_image()?;
    let repeated = control
        .state
        .submit_self_iteration_parameter_v1(
            submission.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    assert_eq!(repeated, expected);
    assert_eq!(control.journal_image()?, expected_journal);
    assert_eq!(control.record_count()?, 1);
    let expected_image = control.shutdown_image().await?;

    let fixture = RunningIteration::start(Some(1)).await?;
    assert_eq!(fixture.initial_product_image(), initial);
    assert_eq!(fixture.parameter_submission()?, submission);
    let first = fixture
        .state
        .submit_self_iteration_parameter_v1(
            submission.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    assert_eq!(first, expected);
    let journal_before = fixture.journal_image()?;
    let result = fixture
        .state
        .submit_self_iteration_topology_v1(
            fixture.topology_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::JournalAdmissionRejected(
                DurableIterationJournalErrorV1::Capacity
            )
        ))
    ));
    let mut changed_evidence = submission.clone();
    changed_evidence.request.generator_attestation.signature[0] ^= 1;
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(
            changed_evidence,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(
            SelfIterationRuntimeErrorV1::ParameterAuthenticationRejected(_)
        ))
    ));
    assert_eq!(fixture.journal_image()?, journal_before);
    assert_eq!(journal_before, expected_journal);
    assert_eq!(fixture.record_count()?, 1);
    assert_eq!(fixture.shutdown_image().await?, expected_image);
    Ok(())
}

#[tokio::test]
async fn real_anchor_failure_after_registry_write_reports_uncertain_product_outcome() -> TestResult
{
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let journal_before = fixture.journal_image()?;
    {
        let mut stores = fixture
            .stores
            .lock()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        stores.parameter_anchor_store = AgentdPlasticityAnchorStoreV1::open(
            new_file(&fixture.root.path().join("independent-other-scope-anchor")),
            digest("independent other scope"),
        )?;
    }
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(
            fixture.parameter_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    let error = match result {
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(error)) => error,
        other => return Err(std::io::Error::other(format!("unexpected result: {other:?}")).into()),
    };
    assert!(error.outcome_may_have_been_written());
    assert!(
        matches!(error, SelfIterationRuntimeErrorV1::ParameterProductOutcomeUnknown(
        AgentdPlasticityHostErrorV1::Product(
            codex_hepta_intelligence::ParameterPlasticityProductErrorV1::AnchorPersistenceFailed
        )
    ))
    );
    assert_eq!(fixture.journal_image()?, journal_before);
    assert_eq!(fixture.record_count()?, 0);
    let after = fixture.shutdown_image().await?;
    assert_ne!(after[0], before[0]);
    assert_eq!(after[1], before[1]);
    assert_eq!(after[2], before[2]);
    assert_eq!(after[3], before[3]);
    Ok(())
}

#[tokio::test]
async fn actual_terminal_write_failure_after_product_never_returns_success() -> TestResult {
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let journal_before = fixture.journal_image()?;
    {
        let mut stores = fixture
            .stores
            .lock()
            .map_err(|_| std::io::Error::other("stores poisoned"))?;
        drop(stores.iteration_journal.take());
        stores.iteration_journal = Some(DurableIterationTerminalJournalV1::reopen(
            File::open(fixture.root.path().join("iteration-terminal"))?,
            digest("iteration:runtime:scope"),
            ITERATION_FENCE,
            /*maximum_records*/ 8,
        )?);
    }
    let result = fixture
        .state
        .submit_self_iteration_parameter_v1(
            fixture.parameter_submission()?,
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    let error = match result {
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(error)) => error,
        other => return Err(std::io::Error::other(format!("unexpected result: {other:?}")).into()),
    };
    assert!(error.outcome_may_have_been_written());
    assert!(matches!(
        error,
        SelfIterationRuntimeErrorV1::JournalOutcomeUnknown(
            DurableIterationJournalErrorV1::Indeterminate(_)
        )
    ));
    assert_eq!(fixture.journal_image()?, journal_before);
    assert_eq!(fixture.record_count()?, 0);
    let after = fixture.shutdown_image().await?;
    assert_ne!(after[0], before[0]);
    assert_ne!(after[1], before[1]);
    assert_eq!(after[2], before[2]);
    assert_eq!(after[3], before[3]);
    Ok(())
}

#[tokio::test]
async fn fresh_clock_after_authentication_rejects_rollback_and_exact_expiry_before_product()
-> TestResult {
    for (first, later) in [(50_u64, 49_u64), (51, 50), (50, 80)] {
        let samples = Arc::new(AtomicUsize::new(0));
        let clock_samples = Arc::clone(&samples);
        let fixture = RunningIteration::with_clock(
            Some(8),
            Arc::new(move || {
                Ok(if clock_samples.fetch_add(1, Ordering::SeqCst) == 0 {
                    first
                } else {
                    later
                })
            }),
        )
        .await?;
        let before = fixture.initial_product_image();
        let journal_before = fixture.journal_image()?;
        let result = fixture
            .state
            .submit_self_iteration_parameter_v1(
                fixture.parameter_submission()?,
                /*now*/ 50,
                CancellationToken::new(),
            )
            .await;
        if later < first {
            assert!(matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Lifecycle(
                    AgentdError::Invalid(_)
                ))
            ));
        } else {
            assert!(matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
            ));
        }
        assert_eq!(samples.load(Ordering::SeqCst), 2);
        assert_eq!(fixture.journal_image()?, journal_before);
        assert_eq!(fixture.record_count()?, 0);
        assert_eq!(fixture.shutdown_image().await?, before);
    }
    Ok(())
}

#[tokio::test]
async fn self_iteration_uses_original_shared_byte_budget() -> TestResult {
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let journal_before = fixture.journal_image()?;
    let permits = Arc::clone(&fixture.handle.byte_budget)
        .acquire_many_owned(u32::try_from(DEFAULT_INFLIGHT_BYTES)?)
        .await?;
    let cancellation = CancellationToken::new();
    let mut call = Box::pin(fixture.handle.propose_self_iteration_parameter(
        fixture.parameter_submission()?,
        /*now*/ 50,
        cancellation.clone(),
    ));
    let pending = std::future::poll_fn(|cx| {
        std::task::Poll::Ready(std::future::Future::poll(call.as_mut(), cx).is_pending())
    })
    .await;
    assert!(pending);
    cancellation.cancel();
    assert!(matches!(
        call.await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert_eq!(fixture.handle.metrics().parameter_enqueued, 0);
    assert_eq!(fixture.journal_image()?, journal_before);
    drop(permits);
    assert_eq!(
        fixture.handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(fixture.shutdown_image().await?, before);
    Ok(())
}

#[tokio::test]
async fn journal_configuration_rejects_independent_scope_and_fence() -> TestResult {
    for wrong_scope in [true, false] {
        let checked = std::cell::Cell::new(false);
        let fixture = SchedulerFixture::with_bootstrap(|bootstrap, root| {
            let scope = digest("iteration:runtime:scope");
            let path = root.join("iteration-terminal");
            let mut journal = DurableIterationTerminalJournalV1::bootstrap_new(
                new_file(&path),
                scope,
                ITERATION_FENCE,
                /*maximum_records*/ 8,
            )?;
            let before = journal.test_bytes_preserving_cursor()?;
            let result = bootstrap.with_iteration_journal(
                journal,
                if wrong_scope {
                    digest("wrong scope")
                } else {
                    scope
                },
                if wrong_scope {
                    ITERATION_FENCE
                } else {
                    ITERATION_FENCE + 1
                },
            );
            assert!(matches!(result, Err(AgentdError::Invalid(ref message))
                if message == "plasticity terminal journal context mismatch"));
            // Rejection has consumed and dropped both owners; no file lock remains.
            assert_eq!(fs::read(&path)?, before);
            checked.set(true);
            Err(std::io::Error::other("expected fixture stop after rejected configuration").into())
        })
        .await;
        assert!(checked.get());
        let error = fixture
            .err()
            .ok_or_else(|| std::io::Error::other("configuration unexpectedly accepted"))?;
        assert_eq!(
            error.to_string(),
            "expected fixture stop after rejected configuration"
        );
    }
    Ok(())
}

#[tokio::test]
async fn caller_cancellation_after_enqueue_is_explicitly_uncertain() -> TestResult {
    // Keep the real receiver alive but do not start an owner. A cancelled
    // caller cannot infer which stage the owner might otherwise have reached.
    let fixture = SchedulerFixture::new().await?;
    let mut request = fixture.parameter.clone();
    let envelope = envelope(
        "iteration:parameter",
        request.admission.objective_digest,
        request.coverage.mutation_grammar_digest,
    );
    request.proposal_id =
        parameter_iteration_proposal_id_v1(&envelope, &request.coverage, &request)?;
    let submission = SelfIterationParameterSubmissionV1 {
        envelope,
        coverage: request.coverage.clone(),
        coverage_attestation: request.coverage_attestation.clone(),
        request,
        deadline_unix_seconds: 80,
    };
    let cancellation = CancellationToken::new();
    let mut call = Box::pin(fixture.handle.propose_self_iteration_parameter(
        submission,
        /*now*/ 50,
        cancellation.clone(),
    ));
    assert!(
        std::future::poll_fn(|cx| std::task::Poll::Ready(
            std::future::Future::poll(call.as_mut(), cx).is_pending()
        ))
        .await
    );
    assert_eq!(fixture.handle.metrics().parameter_enqueued, 1);
    cancellation.cancel();
    let error = match call.await {
        Err(PlasticityRuntimeCallErrorV1::SelfIteration(error)) => error,
        other => return Err(std::io::Error::other(format!("unexpected result: {other:?}")).into()),
    };
    assert!(error.outcome_may_have_been_written());
    assert!(matches!(
        error,
        SelfIterationRuntimeErrorV1::CancelledAfterEnqueue
    ));
    Ok(())
}

#[tokio::test]
async fn independent_outer_coverage_is_charged_before_enqueue() -> TestResult {
    let fixture = RunningIteration::start(Some(8)).await?;
    let before = fixture.initial_product_image();
    let journal_before = fixture.journal_image()?;
    let mut handle = fixture.handle.clone();
    handle.limits.maximum_inflight_accounted_bytes =
        handle.limits.maximum_inflight_accounted_bytes.min(65_536);
    let mut submission = fixture.parameter_submission()?;
    submission.coverage.gaps = vec![
        codex_hepta_plasticity::GeneratorCoverageGapV1 {
            parameter_id: StableId::new("p".repeat(128))?,
            reason: codex_hepta_plasticity::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            evidence_digest: digest("independent outer gap"),
        };
        257
    ];
    let result = handle
        .propose_self_iteration_parameter(submission, /*now*/ 50, CancellationToken::new())
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::RequestTooLarge)
    ));
    assert_eq!(handle.metrics().parameter_enqueued, 0);
    assert_eq!(handle.metrics().byte_budget_rejected, 1);
    assert_eq!(
        handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(fixture.journal_image()?, journal_before);
    assert_eq!(fixture.record_count()?, 0);
    assert_eq!(fixture.shutdown_image().await?, before);
    Ok(())
}
