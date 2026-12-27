//! Continuation freshness protocol fixtures, not a production owner/provider.
use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct PausedOracle {
    original: Oracle,
    changed: Arc<AtomicBool>,
    calls: Arc<AtomicUsize>,
}

impl CanonicalFreshnessOracleV1 for PausedOracle {
    fn current(
        &mut self,
        owner_id: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let mut current = self.original.current(owner_id)?;
        if self.changed.load(Ordering::SeqCst) && owner_id == &id("learning.eval") {
            current.generation = generation(current.generation.get() + 1);
        }
        Ok(current)
    }
}

#[test]
fn deferred_dispatch_rechecks_all_owners_without_replaying_the_prefix() {
    let req = bounded_request();
    let changed = Arc::new(AtomicBool::new(false));
    let calls = Arc::new(AtomicUsize::new(0));
    let mut oracle = PausedOracle {
        original: Oracle::new(&req.snapshot),
        changed: Arc::clone(&changed),
        calls,
    };
    let mut ports = Ports::new();
    let mut prefix = suspend_after_ndu(
        req,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(10),
    )
    .expect("actual prefix");
    let mut before = prefix.neural_input().expect("bound input");
    let after = prefix
        .revalidate_neural_input()
        .expect("all owners current");
    assert!(after.budget_micros <= before.budget_micros);
    before.budget_micros = after.budget_micros;
    assert_eq!(before, after);
    changed.store(true, Ordering::SeqCst);
    assert_eq!(
        prefix.revalidate_neural_input(),
        Err(CanonicalIntelligenceError::StaleOwner(id("learning.eval")))
    );
    assert_eq!(
        prefix.resume(),
        Err(CanonicalIntelligenceError::StaleOwner(id("learning.eval")))
    );
    assert_eq!(
        ports.calls,
        vec![
            CanonicalStageV1::ObjectiveValidated,
            CanonicalStageV1::UtilityEvaluated
        ]
    );
}

#[test]
fn dispatch_revalidation_keeps_original_cutoff_and_avoids_expired_owner_contact() {
    let mut req = bounded_request();
    req.budget.neural_micros = 20_000;
    let calls = Arc::new(AtomicUsize::new(0));
    let mut oracle = PausedOracle {
        original: Oracle::new(&req.snapshot),
        changed: Arc::new(AtomicBool::new(false)),
        calls: Arc::clone(&calls),
    };
    let mut ports = Ports::new();
    let mut prefix = suspend_after_ndu(
        req,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(10),
    )
    .expect("prefix");
    let cutoff = prefix.neural_deadline();
    prefix.revalidate_neural_input().expect("fresh");
    assert_eq!(prefix.neural_deadline(), cutoff);
    std::thread::sleep(cutoff.saturating_duration_since(Instant::now()) + Duration::from_millis(2));
    let before = calls.load(Ordering::SeqCst);
    assert_eq!(
        prefix.revalidate_neural_input(),
        Err(CanonicalIntelligenceError::ContinuationDeadline(
            CanonicalStageV1::NeuralSignalCollected
        ))
    );
    assert_eq!(calls.load(Ordering::SeqCst), before);
    assert_eq!(prefix.neural_deadline(), cutoff);
    drop(prefix);
    assert_eq!(
        ports.calls,
        vec![
            CanonicalStageV1::ObjectiveValidated,
            CanonicalStageV1::UtilityEvaluated
        ]
    );
}
