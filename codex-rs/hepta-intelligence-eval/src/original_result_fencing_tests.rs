use super::fixture::*;
use super::*;
use pretty_assertions::assert_eq;

use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

impl crate::FinalHoldoutCurrentStoreV1 for MemoryCas {
    fn load_current(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        // This actual read takes the same Mutex as the actual CAS implementation.
        self.load(binding)
    }
}

struct PausedCurrentStore {
    memory: MemoryCas,
    reads: Arc<AtomicUsize>,
    entered: mpsc::Sender<()>,
    proceed: mpsc::Receiver<()>,
}
impl FinalHoldoutCasStoreV1 for PausedCurrentStore {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        self.memory.load(binding)
    }
    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &crate::FinalHoldoutCasRecordV1,
    ) -> Result<(), crate::FinalHoldoutCasStoreError> {
        self.memory.compare_and_swap(binding, expected, next)
    }
}
impl crate::FinalHoldoutCurrentStoreV1 for PausedCurrentStore {
    fn load_current(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        let read = self.reads.fetch_add(1, Ordering::SeqCst) + 1;
        if read == 2 {
            self.entered
                .send(())
                .map_err(|_| crate::FinalHoldoutCasStoreError::Indeterminate)?;
            self.proceed
                .recv_timeout(Duration::from_secs(15))
                .map_err(|_| crate::FinalHoldoutCasStoreError::Indeterminate)?;
        }
        self.memory.load(binding)
    }
}

struct FunctionalSession<S> {
    fixture: Fixture,
    plan: ProductFrozenEvaluationPlanV1,
    runner: ProductEvaluationRunnerV1<crate::BudgetedFinalHoldoutCasStoreV1<S>>,
    original: Original,
    provider: ObservedProvider,
    policy: crate::ProductOriginalResultPolicyV1,
}
impl<S: crate::FinalHoldoutCurrentStoreV1> FunctionalSession<S> {
    fn new(case: &Case, store: S) -> Self {
        let risk = case.risk();
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            crate::BudgetedFinalHoldoutCasStoreV1::new(store, risk.clone()),
            risk.binding(),
            case.fence(/*generation*/ 1),
        )
        .expect("functional synchronized owner");
        let runner = ProductEvaluationRunnerV1::new(owner);
        let mut fixture = fixture();
        let plan = freeze(&fixture);
        let policy = case.policy();
        let binding = runner
            .original_result_binding_v1(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &policy,
            )
            .expect("functional binding");
        let original = Original::create(new_file(&case.file("original.bin")), binding.clone())
            .expect("actual result file");
        let provider = ObservedProvider {
            inputs: fixture.provider.inputs.take(),
            manifest: fixture.provider.manifest,
            mode: Mode::Return,
            path: case.path.clone(),
            binding,
        };
        Self {
            fixture,
            plan,
            runner,
            original,
            provider,
            policy,
        }
    }
}

struct TakeoverAfterProvider {
    inner: ObservedProvider,
    memory: MemoryCas,
    risk: crate::FinalHoldoutRiskPolicyV1,
    fence: HoldoutWriterFenceV1,
    recovered: Option<FencedFinalHoldoutOwnerV1<crate::BudgetedFinalHoldoutCasStoreV1<MemoryCas>>>,
}
impl FinalHoldoutProviderV1 for TakeoverAfterProvider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.inner.manifest_digest()
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        let inputs = self.inner.release_after_consumption(receipt)?;
        self.recovered = Some(
            FencedFinalHoldoutOwnerV1::recover(
                crate::BudgetedFinalHoldoutCasStoreV1::new(self.memory.clone(), self.risk.clone()),
                self.risk.binding(),
                self.fence.clone(),
            )
            .expect("actual newer-fence CAS after provider"),
        );
        Ok(inputs)
    }
}

#[test]
fn r16_actual_final_current_read_and_takeover() {
    let case = Case::new("r16-after-comparison");
    let memory = MemoryCas::default();
    let reads = Arc::new(AtomicUsize::new(0));
    let (entered_send, entered_recv) = mpsc::channel();
    let (proceed_send, proceed_recv) = mpsc::channel();
    let store = PausedCurrentStore {
        memory: memory.clone(),
        reads: Arc::clone(&reads),
        entered: entered_send,
        proceed: proceed_recv,
    };
    let mut session = FunctionalSession::new(&case, store);
    let risk = case.risk();
    let fence = case.fence(/*generation*/ 2);
    let takeover = std::thread::spawn(move || {
        entered_recv
            .recv_timeout(Duration::from_secs(15))
            .expect("actual second current read reached");
        let next = FencedFinalHoldoutOwnerV1::recover(
            crate::BudgetedFinalHoldoutCasStoreV1::new(memory, risk.clone()),
            risk.binding(),
            fence,
        )
        .expect("legitimate newer-fence CAS");
        proceed_send
            .send(())
            .expect("allow final authoritative read");
        next
    });
    let refused = session
        .runner
        .evaluate_temporal_comparison_recoverable_v1(
            &session.plan,
            &session.fixture.candidate_plan,
            &session.fixture.baseline_plan,
            &session.policy,
            &mut session.original,
            &mut session.provider,
        )
        .expect_err("stale final current read");
    assert!(matches!(
        refused,
        crate::ProductRecoverableEvaluationErrorV1::Product(ProductEvaluationError::Holdout(
            FencedHoldoutError::StaleFence
        ))
    ));
    assert!(session.runner.holdout.is_poisoned());
    assert_eq!(reads.load(Ordering::SeqCst), 2);
    let mut current = ProductEvaluationRunnerV1::new(takeover.join().expect("takeover thread"));
    session.provider.mode = Mode::Forbidden;
    let mut replacement = Original::create(
        new_file(&case.file("empty-after-takeover.bin")),
        session.provider.binding.clone(),
    )
    .expect("empty replacement");
    let pending = current
        .evaluate_temporal_comparison_recoverable_v1(
            &session.plan,
            &session.fixture.candidate_plan,
            &session.fixture.baseline_plan,
            &session.policy,
            &mut replacement,
            &mut session.provider,
        )
        .expect_err("spent original missing");
    assert!(matches!(
        pending,
        crate::ProductRecoverableEvaluationErrorV1::Original(
            crate::ProductOriginalResultErrorV1::Pending
        )
    ));
    let recovered = current
        .evaluate_temporal_comparison_recoverable_v1(
            &session.plan,
            &session.fixture.candidate_plan,
            &session.fixture.baseline_plan,
            &session.policy,
            &mut session.original,
            &mut session.provider,
        )
        .expect("new owner reads original");
    assert_eq!(recovered.original.consumption.issue_generation, 1);
    assert_eq!(current.holdout_anchor().fence_generation, 2);
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    write_retained(
        &case.file("functional-fence-result.txt"),
        format!("synchronized_current_reads=2\n{refused:?}\n{pending:?}\n{recovered:?}\n")
            .as_bytes(),
    );

    let post = Case::new("r16-after-provider");
    let memory = MemoryCas::default();
    let mut session = FunctionalSession::new(&post, memory.clone());
    let mut provider = TakeoverAfterProvider {
        inner: session.provider,
        memory,
        risk: post.risk(),
        fence: post.fence(/*generation*/ 2),
        recovered: None,
    };
    let refused = session
        .runner
        .evaluate_temporal_comparison_recoverable_v1(
            &session.plan,
            &session.fixture.candidate_plan,
            &session.fixture.baseline_plan,
            &session.policy,
            &mut session.original,
            &mut provider,
        )
        .expect_err("takeover during original call");
    assert!(matches!(
        refused,
        crate::ProductRecoverableEvaluationErrorV1::Product(ProductEvaluationError::Holdout(
            FencedHoldoutError::StaleFence
        ))
    ));
    let mut current =
        ProductEvaluationRunnerV1::new(provider.recovered.take().expect("new current owner"));
    provider.inner.mode = Mode::Forbidden;
    let recovered = current
        .evaluate_temporal_comparison_recoverable_v1(
            &session.plan,
            &session.fixture.candidate_plan,
            &session.fixture.baseline_plan,
            &session.policy,
            &mut session.original,
            &mut provider,
        )
        .expect("historical original only");
    assert_eq!(current.holdout_anchor().record_count, 1);
    assert_eq!(recovered.original.consumption.issue_generation, 1);
    assert_eq!((post.entries("manifest"), post.entries("release")), (1, 1));
    write_retained(
        &post.file("functional-post-provider-result.txt"),
        format!("{refused:?}\n{recovered:?}\n").as_bytes(),
    );
}
