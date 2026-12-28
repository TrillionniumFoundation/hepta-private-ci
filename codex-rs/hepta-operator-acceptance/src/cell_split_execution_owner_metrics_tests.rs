//! Original b860 metrics cases adapted to the stronger current owner.
use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkErrorV1;
use codex_hepta_types::PhaseMetricSinkV1;
use pretty_assertions::assert_eq;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

// A deliberately untrusted telemetry adapter: status can claim healthy even
// when record fails. The owner must latch the observed error itself.
#[derive(Debug, Default)]
pub(super) struct CapturedPhaseMetrics {
    events: Mutex<Vec<PhaseMetricEventV1>>,
    refuse_records: AtomicBool,
    refuse_flush: AtomicBool,
    unhealthy: AtomicBool,
}

impl PhaseMetricSinkV1 for CapturedPhaseMetrics {
    fn record(&self, event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.refuse_records.load(Ordering::SeqCst) {
            return Err(PhaseMetricSinkErrorV1::Backpressure);
        }
        self.events.lock().expect("fixture metrics").push(event);
        Ok(())
    }

    fn healthy(&self) -> bool {
        !self.unhealthy.load(Ordering::Acquire)
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.refuse_flush.load(Ordering::SeqCst) {
            return Err(PhaseMetricSinkErrorV1::Unavailable);
        }
        Ok(())
    }
}

#[test]
fn coordinator_observes_real_cas_and_cns_port_rpcs_and_verified_signatures() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("frozen owner")
    .with_metric_sink(metrics.clone());

    for _ in 0..3 {
        assert!(owner.advance().expect("owner effect").is_some());
    }
    assert!(!owner.metrics_poisoned);
    assert_eq!(state.borrow().executions, 3);
    let expected = [
        PhaseMetricKindV1::Cas,
        PhaseMetricKindV1::Signature,
        PhaseMetricKindV1::Signature,
        PhaseMetricKindV1::Cns,
        PhaseMetricKindV1::Signature,
    ];
    let events = metrics.events.lock().expect("observed phases");
    assert_eq!(events.len(), expected.len());
    for (event, phase) in events.iter().zip(expected) {
        assert_eq!(event.phase, phase);
        assert_eq!(
            event.scope_digest,
            Digest32::from_str(&plan().scope_digest).expect("exact scope digest")
        );
        assert!(!event.operation_digest.is_zero());
        assert!(event.succeeded);
    }
}

#[test]
fn failed_telemetry_cannot_replay_effect_or_hide_pending_owner_reconciliation() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut port = FixturePort::new(state.clone());
    port.drop_ack = true;
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    metrics.refuse_records.store(true, Ordering::SeqCst);
    let mut owner = CellSplitExecutionOwnerV1::open(root.path(), plan(), trust(), port)
        .expect("frozen owner")
        .with_metric_sink(metrics);

    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Ambiguous)
    ));
    assert_eq!(state.borrow().executions, 1);
    assert!(owner.pending);
    assert!(owner.metrics_poisoned);

    // No second dispatch: read the original owner result after lost ACK.
    let receipt = owner
        .advance()
        .expect("reconcile")
        .expect("original receipt");
    assert_eq!(receipt.intent.step.index(), 0);
    assert_eq!(state.borrow().executions, 1);
    assert_eq!(owner.completed_steps(), 1);
    assert!(!owner.pending);
    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split telemetry unavailable for new effects"
        ))
    ));
    assert_eq!(state.borrow().executions, 1);
}

#[test]
fn unhealthy_telemetry_before_admission_never_prepares_or_dispatches_an_effect() {
    let root = private_tempdir();
    let observed = Rc::new(RefCell::new(Observed::default()));
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    metrics.unhealthy.store(true, Ordering::Release);
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(observed.clone()),
    )
    .expect("single split owner")
    .with_metric_sink(metrics.clone());

    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split telemetry unavailable for new effects"
        ))
    ));
    assert!(owner.metrics_poisoned);
    assert_eq!(owner.completed_steps(), 0);
    assert_eq!(observed.borrow().executions, 0);
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
    assert!(metrics.events.lock().expect("telemetry").is_empty());

    // An observed loss must not be erased by a later optimistic healthy flag.
    metrics.unhealthy.store(false, Ordering::Release);
    assert!(owner.advance().is_err());
    assert_eq!(observed.borrow().executions, 0);
}

#[test]
fn telemetry_withdrawal_during_final_selector_admission_blocks_new_intent() {
    let root = private_tempdir();
    let observed = Rc::new(RefCell::new(Observed::default()));
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(observed.clone()),
    )
    .expect("single split owner")
    .with_metric_sink(metrics.clone());

    let mut admission_reads = 0_usize;
    let result = owner.advance_with_admission(|| {
        admission_reads += 1;
        if admission_reads == 2 {
            // The sink was healthy during the first preflight but failed
            // during the last potentially slow Selector/NDU callback.
            metrics.unhealthy.store(true, Ordering::Release);
        }
        Ok(())
    });
    assert!(matches!(
        result,
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split telemetry unavailable for new effects"
        ))
    ));
    assert_eq!(admission_reads, 2);
    assert!(owner.metrics_poisoned);
    assert_eq!(owner.completed_steps(), 0);
    assert_eq!(observed.borrow().executions, 0);
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
    assert!(!root.path().join("cell-split-00-committed.json").exists());
    assert!(metrics.events.lock().expect("telemetry").is_empty());

    // The current owner must keep refusing, even if an untrusted sink claims
    // recovery. Restart qualification is still an independent host concern.
    metrics.unhealthy.store(false, Ordering::Release);
    assert!(owner.advance().is_err());
    assert_eq!(observed.borrow().executions, 0);
}

#[test]
fn successful_metrics_fsync_barrier_binds_each_signed_step_across_restarts() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let writer = Arc::new(CapturedPhaseMetrics::default());
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("signed frozen owner")
        .with_metric_sink(writer.clone());
        assert!(owner.advance().expect("one original CAS").is_some());
        let accepted = root.path().join("cell-split-00-metrics-acked.json");
        assert!(accepted.exists(), "Evidence flush barrier must be durable");
        assert!(!owner.metrics_poisoned);
    }
    {
        let mut recovered = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("read exact original signed receipt")
        .with_metric_sink(writer);
        assert_eq!(recovered.completed_steps(), 1);
        assert!(recovered.advance().expect("next original step").is_some());
        assert!(
            root.path()
                .join("cell-split-01-metrics-acked.json")
                .exists()
        );
        assert_eq!(state.borrow().executions, 2);
    }
}

#[test]
fn tampered_or_missing_metrics_barrier_stays_denied_after_coordinator_restart() {
    for tampered in [false, true] {
        let root = private_tempdir();
        let state = Rc::new(RefCell::new(Observed::default()));
        let writer = Arc::new(CapturedPhaseMetrics::default());
        {
            let mut first = CellSplitExecutionOwnerV1::open(
                root.path(),
                plan(),
                trust(),
                FixturePort::new(state.clone()),
            )
            .expect("frozen owner")
            .with_metric_sink(writer.clone());
            assert!(first.advance().expect("real signed owner effect").is_some());
        }
        let marker = root.path().join("cell-split-00-metrics-acked.json");
        if tampered {
            fs::write(&marker, b"tampered metrics acknowledgment")
                .expect("simulate out-of-band altered evidence");
        } else {
            fs::remove_file(&marker).expect("simulate lost Evidence barrier");
        }
        let mut recovered = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original signed effect remains authentic")
        .with_metric_sink(writer);
        assert!(matches!(
            recovered.advance(),
            Err(CellSplitExecutionErrorV1::Invalid(
                "cell split metrics acknowledgment missing or changed"
            ))
        ));
        assert_eq!(recovered.completed_steps(), 1);
        assert_eq!(state.borrow().executions, 1);
        assert!(!root.path().join("cell-split-01-prepared.json").exists());
    }
}

#[test]
fn missing_evidence_fsync_ack_never_grants_new_effect_even_after_restart() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let unreliable = Arc::new(CapturedPhaseMetrics::default());
    unreliable.refuse_flush.store(true, Ordering::Release);
    {
        let mut first = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("frozen owner")
        .with_metric_sink(unreliable);
        let committed = first
            .advance()
            .expect("telemetry loss must not convert committed CAS into retry")
            .expect("real original owner receipt");
        assert_eq!(committed.intent.step.index(), 0);
        assert!(first.metrics_poisoned);
        assert!(matches!(
            first.advance(),
            Err(CellSplitExecutionErrorV1::Invalid(
                "cell split telemetry unavailable for new effects"
            ))
        ));
    }
    assert!(root.path().join("cell-split-00-committed.json").exists());
    assert!(
        !root
            .path()
            .join("cell-split-00-metrics-acked.json")
            .exists()
    );
    let mut restarted = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("real signed receipt survives")
    .with_metric_sink(Arc::new(CapturedPhaseMetrics::default()));
    assert!(matches!(
        restarted.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split metrics acknowledgment missing or changed"
        ))
    ));
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
}

#[test]
fn lost_ack_reconciliation_cannot_invent_missing_physical_metrics_after_restart() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    {
        let mut port = FixturePort::new(state.clone());
        port.drop_ack = true;
        let mut original = CellSplitExecutionOwnerV1::open(root.path(), plan(), trust(), port)
            .expect("single original owner")
            .with_metric_sink(metrics.clone());
        assert!(matches!(
            original.advance(),
            Err(CellSplitExecutionErrorV1::Ambiguous)
        ));
        assert_eq!(state.borrow().executions, 1);
        assert!(original.pending);
        assert!(
            !root
                .path()
                .join("cell-split-00-metrics-acked.json")
                .exists()
        );
    }
    {
        let mut recovery = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("frozen original signed history")
        .with_metric_sink(metrics);
        assert!(
            recovery
                .advance()
                .expect("original signed readback")
                .is_some(),
            "lost ACK can reconcile, never repeat the physical effect"
        );
        assert_eq!(recovery.completed_steps(), 1);
        assert_eq!(state.borrow().executions, 1);
        assert!(
            !root
                .path()
                .join("cell-split-00-metrics-acked.json")
                .exists()
        );
    }
    let mut later = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("recover the signed original commit")
    .with_metric_sink(Arc::new(CapturedPhaseMetrics::default()));
    assert!(matches!(
        later.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split metrics acknowledgment missing or changed"
        ))
    ));
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
}

#[test]
fn injected_future_metrics_acceptance_never_prepares_any_original_effect() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("frozen owner")
    .with_metric_sink(Arc::new(CapturedPhaseMetrics::default()));

    // A future metrics frame without its original signed committed effect
    // is non-prefix history, even when it has a well-formed known filename.
    // An injected frame must be permission-valid so we really exercise
    // non-prefix journal denial, not an unrelated UnsafePath failure.
    crate::durable::write_private_new(&root.path().join("cell-split-02-metrics-acked.json"), b"{}")
        .expect("privately persisted injected later-step telemetry");
    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(_))
    ));
    assert_eq!(state.borrow().executions, 0);
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
}

#[test]
fn pending_only_reconciliation_never_dispatches_a_new_effect_or_reseeds_an_empty_ledger() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let denied_empty = CellSplitExecutionOwnerV1::open_pending_reconciliation(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    );
    assert!(
        denied_empty.is_err(),
        "missing old writer lock cannot be created"
    );
    assert!(!root.path().join("cell-split-frozen-plan.json").exists());
    assert!(!root.path().join(crate::durable::SIDECAR_LOCK_FILE).exists());

    {
        let mut effect_port = FixturePort::new(state.clone());
        effect_port.drop_ack = true;
        let mut owner = CellSplitExecutionOwnerV1::open(root.path(), plan(), trust(), effect_port)
            .expect("frozen new-effect owner");
        assert!(owner.advance().is_err(), "effect committed but ACK lost");
        assert_eq!(state.borrow().executions, 1);
        assert!(root.path().join("cell-split-00-prepared.json").exists());
        assert!(!root.path().join("cell-split-00-committed.json").exists());
    }

    {
        let mut recovery = CellSplitExecutionOwnerV1::open_pending_reconciliation(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("existing-only reconciliation with original pinned signer");
        assert!(recovery.reconcile_only);
        assert_eq!(
            recovery
                .reconcile_pending_only()
                .expect("signed original readback")
                .intent
                .step,
            crate::cell_split_execution_owner::CellSplitExecutionStepV1::ArtifactCas
        );
        assert_eq!(state.borrow().executions, 1);
        assert_eq!(recovery.completed_steps(), 1);
        assert!(!recovery.pending);
        assert!(matches!(
            recovery.reconcile_pending_only(),
            Err(CellSplitExecutionErrorV1::Invalid(_))
        ));
        assert!(matches!(
            recovery.advance_with_admission(|| Ok(())),
            Err(CellSplitExecutionErrorV1::Invalid(
                "reconcile-only owner cannot dispatch new effects"
            ))
        ));
        assert_eq!(state.borrow().executions, 1);
    }

    assert!(matches!(
        CellSplitExecutionOwnerV1::open_pending_reconciliation(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone())
        ),
        Err(CellSplitExecutionErrorV1::Invalid(
            "reconciliation requires an existing uncommitted prepared intent"
        ))
    ));
    let mut inspector = CellSplitExecutionOwnerV1::open_existing(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("read-only signed transcript");
    assert!(inspector.verified_transcript().expect("readback").is_none());
    assert_eq!(state.borrow().executions, 1);
}

#[test]
fn pending_only_recovery_refuses_missing_or_tampered_original_receipt_without_reexecution() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let mut port = FixturePort::new(state.clone());
        port.drop_ack = true;
        let mut writer = CellSplitExecutionOwnerV1::open(root.path(), plan(), trust(), port)
            .expect("frozen effect owner");
        assert!(matches!(
            writer.advance(),
            Err(CellSplitExecutionErrorV1::Ambiguous)
        ));
        assert_eq!(state.borrow().executions, 1);
        assert!(root.path().join("cell-split-00-prepared.json").exists());
        assert!(!root.path().join("cell-split-00-committed.json").exists());
    }

    let (key, original_receipt) = {
        let observed = state.borrow();
        let (key, receipt) = observed
            .commits
            .iter()
            .next()
            .expect("durable original CAS");
        (key.clone(), receipt.clone())
    };
    // An unknown external effect outcome must not be adopted from the local
    // digest chain or fabricated by the coordinator after losing its ACK.
    assert!(state.borrow_mut().commits.remove(&key).is_some());
    let metrics = Arc::new(CapturedPhaseMetrics::default());
    metrics.refuse_records.store(true, Ordering::SeqCst);
    let mut recovery = CellSplitExecutionOwnerV1::open_pending_reconciliation(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("existing-only original signer and prepared intent")
    .with_metric_sink(metrics);
    assert!(matches!(
        recovery.reconcile_pending_only(),
        Err(CellSplitExecutionErrorV1::Ambiguous)
    ));
    assert!(recovery.pending);
    assert_eq!(recovery.completed_steps(), 0);
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-00-committed.json").exists());

    // Even a response that names the right effect cannot be accepted after
    // its signed bytes are replaced: the original owner must return the
    // *exact* authenticated receipt originally committed.
    let mut tampered = original_receipt.clone();
    tampered.owner_signature_bytes[0] ^= 1;
    state.borrow_mut().commits.insert(key.clone(), tampered);
    assert!(matches!(
        recovery.reconcile_pending_only(),
        Err(CellSplitExecutionErrorV1::Ambiguous)
    ));
    assert!(recovery.pending);
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-00-committed.json").exists());

    // When the original durable owner becomes reachable again, read its
    // authentic result only. A failed telemetry writer must not turn this
    // historical reconciliation into a second physical CAS operation.
    state
        .borrow_mut()
        .commits
        .insert(key, original_receipt.clone());
    assert_eq!(
        recovery
            .reconcile_pending_only()
            .expect("signed live readback"),
        original_receipt
    );
    assert_eq!(recovery.completed_steps(), 1);
    assert!(!recovery.pending);
    assert!(recovery.metrics_poisoned);
    assert_eq!(state.borrow().executions, 1);
    assert!(root.path().join("cell-split-00-committed.json").exists());
    assert!(recovery.reconcile_pending_only().is_err());
    assert!(matches!(
        recovery.advance_with_admission(|| Ok(())),
        Err(CellSplitExecutionErrorV1::Invalid(
            "reconcile-only owner cannot dispatch new effects"
        ))
    ));
    assert_eq!(state.borrow().executions, 1);
}

#[test]
fn late_admission_plan_tamper_cannot_prepare_first_effect() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("open");
    let frozen = root.path().join("cell-split-frozen-plan.json");
    let mut checks = 0_usize;

    let outcome = owner.advance_with_admission(|| {
        checks += 1;
        if checks == 2 {
            fs::write(&frozen, b"{}").expect("tamper plan during final admission");
        }
        Ok(())
    });
    assert!(matches!(
        outcome,
        Err(CellSplitExecutionErrorV1::Invalid("frozen plan drift"))
    ));
    assert_eq!(checks, 2, "the final admission boundary was reached");
    assert_eq!(
        state.borrow().executions,
        0,
        "no original effect was dispatched"
    );
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
}

#[test]
fn late_admission_committed_prefix_tamper_cannot_prepare_successor() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("open");
    owner.advance().expect("first original effect");
    let committed = root.path().join("cell-split-00-committed.json");
    let mut checks = 0_usize;

    let outcome = owner.advance_with_admission(|| {
        checks += 1;
        if checks == 2 {
            fs::write(&committed, b"{}").expect("tamper prefix during final admission");
        }
        Ok(())
    });
    assert!(matches!(outcome, Err(CellSplitExecutionErrorV1::Codec(_))));
    assert_eq!(checks, 2, "the final admission boundary was reached");
    assert_eq!(
        state.borrow().executions,
        1,
        "no successor effect was dispatched"
    );
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
}

#[test]
fn read_only_original_ledger_audits_every_durable_metric_ack_with_live_owner_receipts() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let sink = Arc::new(CapturedPhaseMetrics::default());
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("single original owner")
        .with_metric_sink(sink);
        for index in 0..4 {
            assert_eq!(owner.completed_steps(), index);
            assert!(owner.advance().expect("signed original effect").is_some());
        }
        assert_eq!(state.borrow().executions, 4);
        assert!(
            owner.verified_metrics_ack_ledger_v1().is_err(),
            "live mutation coordinator may not forge a read-only audit"
        );
    }
    let mut opened = CellSplitExecutionOwnerV1::open_existing(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("original existing ledger only");
    let frozen = opened
        .verified_transcript()
        .expect("fresh original owner readback")
        .expect("all four original signed effects");
    let receipt = opened
        .verified_metrics_ack_ledger_v1()
        .expect("all four write-once original Evidence ACKs");
    assert_eq!(receipt.acknowledged_steps.len(), 4);
    assert_eq!(receipt.plan_digest, frozen.plan.digest().unwrap());
    assert_eq!(receipt.transcript_digest, frozen.transcript_digest);
    assert!(receipt.all_four_original_signed_owner_readbacks);
    assert!(receipt.all_four_original_metrics_ack_frames);
    assert!(!receipt.production_activation_authorized);
    for (index, step) in receipt.acknowledged_steps.iter().enumerate() {
        assert_eq!(step.index, index);
        assert_eq!(step.step, frozen.receipts[index].intent.step);
        assert_eq!(step.owner_id, frozen.receipts[index].intent.owner_id);
        assert_eq!(
            step.idempotency_key,
            frozen.receipts[index].intent.idempotency_key
        );
        assert_eq!(
            step.committed_owner_receipt_digest,
            frozen.receipts[index].receipt_digest
        );
        assert_eq!(
            step.original_metrics_ack_frame_digest,
            sha256(
                &crate::cell_split_execution_owner::metrics_ack_bytes(&frozen.receipts[index])
                    .unwrap()
            )
        );
    }
    assert_eq!(state.borrow().executions, 4, "audit may only read effects");
}

#[test]
fn read_only_ledger_never_accepts_unsigned_or_absent_original_metrics_ack() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original owner with NO Evidence sink");
        for _ in 0..4 {
            assert!(owner.advance().expect("signed fixture owner").is_some());
        }
    }
    let mut recovered = CellSplitExecutionOwnerV1::open_existing(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("signed receipt transcript is readable despite missing Evidence");
    assert!(
        recovered.verified_transcript().unwrap().is_some(),
        "forensic signed transcript is allowed without telemetry"
    );
    assert!(
        recovered.verified_metrics_ack_ledger_v1().is_err(),
        "an old unsigned effect transcript can NEVER mint a metrics ACK"
    );
    assert!(
        !root
            .path()
            .join("cell-split-00-metrics-acked.json")
            .exists(),
        "forensic Observer must never synthesize a missing frame"
    );
    assert_eq!(state.borrow().executions, 4);
}

#[test]
fn read_only_original_metrics_ack_audit_rejects_single_frame_tamper_or_loss() {
    for remove in [false, true] {
        let root = private_tempdir();
        let state = Rc::new(RefCell::new(Observed::default()));
        {
            let sink = Arc::new(CapturedPhaseMetrics::default());
            let mut owner = CellSplitExecutionOwnerV1::open(
                root.path(),
                plan(),
                trust(),
                FixturePort::new(state.clone()),
            )
            .expect("single original owner")
            .with_metric_sink(sink);
            for _ in 0..4 {
                owner.advance().expect("committed original effect");
            }
        }
        let target = root.path().join("cell-split-02-metrics-acked.json");
        if remove {
            fs::remove_file(&target).expect("remove original Evidence ACK");
        } else {
            fs::write(&target, b"[]").expect("modify original ACK in place");
        }
        let mut reopened = CellSplitExecutionOwnerV1::open_existing(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original signed effect readback remains available");
        assert!(
            reopened.verified_metrics_ack_ledger_v1().is_err(),
            "tampered/missing original ACK must fence independent Observer"
        );
        assert_eq!(state.borrow().executions, 4);
    }
}
