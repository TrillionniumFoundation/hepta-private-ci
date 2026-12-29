use super::*;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

struct ObservedPorts {
    inner: Ports,
    calls: Arc<Mutex<Vec<CanonicalStageV1>>>,
}

macro_rules! observe_port {
    ($($method:ident),+ $(,)?) => {
        $(fn $method(
            &mut self,
            input: &CanonicalPortInputV1,
        ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
            self.calls.lock().expect("calls").push(input.stage);
            self.inner.$method(input)
        })+
    };
}

impl CanonicalOwnerPortsV1 for ObservedPorts {
    observe_port!(
        validate_objective,
        evaluate_utility,
        collect_neural_signal,
        build_prompt_portfolio,
        decide_intuition,
        compile_context,
        evaluate_candidate,
    );
}

struct LiveOracle {
    inner: Oracle,
    drift: Arc<AtomicBool>,
}

impl CanonicalFreshnessOracleV1 for LiveOracle {
    fn current(
        &mut self,
        owner: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        let mut value = self.inner.current(owner)?;
        if owner == &id("neuron.runtime") && self.drift.load(Ordering::SeqCst) {
            value.generation = generation(value.generation.get() + 1);
        }
        Ok(value)
    }
}

fn ample_request() -> CanonicalIntelligenceRunRequestV1 {
    let mut value = request();
    value.budget.total_micros = 7_000_000;
    value.budget.objective_micros = 1_000_000;
    value.budget.utility_micros = 1_000_000;
    value.budget.neural_micros = 1_000_000;
    value.budget.prompt_micros = 1_000_000;
    value.budget.intuition_micros = 1_000_000;
    value.budget.context_micros = 1_000_000;
    value.budget.evaluation_micros = 1_000_000;
    value
}

fn neural(input: &CanonicalPortInputV1) -> CanonicalPortReceiptV1 {
    Ports::new().collect_neural_signal(input).expect("neural")
}

#[test]
fn owned_resume_preserves_receipts_and_calls_each_original_prefix_once() {
    let request = ample_request();
    let mut borrowed_ports = Ports::new();
    let mut borrowed_oracle = Oracle::new(&request.snapshot);
    let expected = suspend_after_ndu(
        request.clone(),
        &mut borrowed_ports,
        &mut borrowed_oracle,
        Instant::now() + Duration::from_secs(5),
    )
    .expect("borrowed prefix")
    .resume()
    .expect("borrowed continuation");
    let calls = Arc::new(Mutex::new(Vec::new()));
    let ports = ObservedPorts {
        inner: Ports::new(),
        calls: Arc::clone(&calls),
    };
    let oracle = Oracle::new(&request.snapshot);
    let mut owned = suspend_after_ndu_owned(
        request,
        ports,
        oracle,
        Instant::now() + Duration::from_secs(5),
    )
    .expect("owned prefix");
    let prefix_stages = vec![
        CanonicalStageV1::ObjectiveValidated,
        CanonicalStageV1::UtilityEvaluated,
    ];
    assert_eq!(*calls.lock().expect("calls"), prefix_stages);
    let receipt = neural(&owned.neural_input().expect("actual input"));
    let outcome = std::thread::spawn(move || owned.resume_with_neural(receipt))
        .join()
        .expect("moved original owners")
        .expect("owned continuation");
    assert_eq!(outcome, expected);
    assert_eq!(
        *calls.lock().expect("calls"),
        vec![
            CanonicalStageV1::ObjectiveValidated,
            CanonicalStageV1::UtilityEvaluated,
            CanonicalStageV1::PromptPortfolioBuilt,
            CanonicalStageV1::IntuitionDecided,
            CanonicalStageV1::ContextCompiled,
            CanonicalStageV1::EvaluationAdmitted,
        ]
    );
}

#[test]
fn owned_pause_does_not_extend_the_original_cutoff() {
    let mut request = ample_request();
    request.budget.neural_micros = 2_000;
    let oracle = Oracle::new(&request.snapshot);
    let cutoff = Instant::now() + Duration::from_secs(1);
    let mut prefix =
        suspend_after_ndu_owned(request, Ports::new(), oracle, cutoff).expect("prefix");
    let receipt = neural(&prefix.neural_input().expect("input"));
    let neural_cutoff = prefix.neural_deadline();
    assert!(neural_cutoff <= cutoff);
    std::thread::sleep(
        neural_cutoff.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
    );
    assert_eq!(
        prefix.resume_with_neural(receipt),
        Err(CanonicalIntelligenceError::ContinuationDeadline(
            CanonicalStageV1::NeuralSignalCollected,
        ))
    );
}

#[test]
fn owned_resume_rechecks_the_original_oracle_after_async_work() {
    let request = ample_request();
    let drift = Arc::new(AtomicBool::new(false));
    let oracle = LiveOracle {
        inner: Oracle::new(&request.snapshot),
        drift: Arc::clone(&drift),
    };
    let mut prefix = suspend_after_ndu_owned(
        request,
        Ports::new(),
        oracle,
        Instant::now() + Duration::from_secs(1),
    )
    .expect("prefix");
    let receipt = neural(&prefix.neural_input().expect("input"));
    drift.store(true, Ordering::SeqCst);
    assert_eq!(
        prefix.resume_with_neural(receipt),
        Err(CanonicalIntelligenceError::StaleOwner(id("neuron.runtime")))
    );
}

#[test]
fn owned_resume_rejects_a_neural_result_from_a_different_prefix() {
    let request = ample_request();
    let oracle = Oracle::new(&request.snapshot);
    let mut prefix = suspend_after_ndu_owned(
        request,
        Ports::new(),
        oracle,
        Instant::now() + Duration::from_secs(1),
    )
    .expect("prefix");
    let mut receipt = neural(&prefix.neural_input().expect("input"));
    receipt.predecessor_digest = digest("another-ndu");
    assert_eq!(
        prefix.resume_with_neural(receipt),
        Err(CanonicalIntelligenceError::PredecessorMismatch)
    );
}
