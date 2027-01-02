//! Additional current-owner custody and physical Evidence integration cases.
use super::metrics_tests::CapturedPhaseMetrics;
use super::*;
use codex_hepta_evidence::metrics_group_commit::MetricPhaseV1;
use codex_hepta_evidence::metrics_group_commit::MetricsCommittedSampleQueryV1;
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricSinkErrorV1;
use codex_hepta_types::PhaseMetricSinkV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[cfg(unix)]
fn replace_ack_with_identical_bytes(path: &std::path::Path) {
    use std::os::unix::fs::MetadataExt as _;

    let before = fs::metadata(path).expect("original physical ACK");
    let bytes = fs::read(path).expect("original ACK bytes");
    let replacement = path.with_extension("equal-byte-replacement");
    fs::write(&replacement, &bytes).expect("separate replacement inode");
    fs::set_permissions(&replacement, before.permissions()).expect("same private mode");
    fs::rename(&replacement, path).expect("replace named ACK");
    let after = fs::metadata(path).expect("replacement ACK");
    assert_ne!((before.dev(), before.ino()), (after.dev(), after.ino()));
    assert_eq!(fs::read(path).expect("equal bytes"), bytes);
}

#[cfg(unix)]
#[test]
fn live_ack_audit_rejects_equal_byte_inode_replacement_at_every_step() {
    for index in 0..4 {
        let root = private_tempdir();
        let state = Rc::new(RefCell::new(Observed::default()));
        {
            let mut owner = CellSplitExecutionOwnerV1::open(
                root.path(),
                plan(),
                trust(),
                FixturePort::new(state.clone()),
            )
            .expect("new original split")
            .with_metric_sink(Arc::new(CapturedPhaseMetrics::default()));
            for _ in 0..4 {
                owner.advance().expect("one signed physical effect");
            }
            assert_eq!(state.borrow().executions, 4);
        }
        let port = FixturePort::new(state.clone());
        let swap = port.replace_identical_during_live_readback.clone();
        let mut auditor =
            CellSplitExecutionOwnerV1::open_existing(root.path(), plan(), trust(), port)
                .expect("original read-only owner");
        auditor
            .verified_metrics_ack_ledger_v1()
            .expect("original physical ACKs");
        let path = root
            .path()
            .join(format!("cell-split-{index:02}-metrics-acked.json"));
        let before = fs::read(&path).expect("original ACK bytes");
        *swap.borrow_mut() = Some(path.clone());
        assert!(matches!(
            auditor.verified_metrics_ack_ledger_v1(),
            Err(CellSplitExecutionErrorV1::Invalid(
                "original metrics acknowledgment changed"
            ))
        ));
        assert_eq!(fs::read(path).expect("same original bytes"), before);
        assert_eq!(state.borrow().executions, 4, "audit never dispatches");
        assert_eq!(auditor.completed_steps(), 4);
    }
}

#[cfg(unix)]
#[test]
fn cold_recovery_pins_original_ack_inodes_before_slow_signed_owner_readback() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("new original split")
        .with_metric_sink(Arc::new(CapturedPhaseMetrics::default()));
        for _ in 0..4 {
            owner.advance().expect("one signed physical effect");
        }
    }
    let path = root.path().join("cell-split-03-metrics-acked.json");
    let before = fs::read(&path).expect("original ACK bytes");
    let port = FixturePort::new(state.clone());
    *port.replace_identical_during_live_readback.borrow_mut() = Some(path.clone());
    assert!(matches!(
        CellSplitExecutionOwnerV1::open_existing(root.path(), plan(), trust(), port),
        Err(CellSplitExecutionErrorV1::Invalid(
            "original metrics acknowledgment changed"
        ))
    ));
    assert_eq!(fs::read(path).expect("same original bytes"), before);
    assert_eq!(state.borrow().executions, 4);
}

#[cfg(unix)]
#[derive(Debug, Default)]
struct AckReplacingFlushSink {
    replace_on_flush: Mutex<Option<std::path::PathBuf>>,
}

#[cfg(unix)]
impl PhaseMetricSinkV1 for AckReplacingFlushSink {
    fn record(&self, _event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        Ok(())
    }

    fn healthy(&self) -> bool {
        true
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if let Some(path) = self.replace_on_flush.lock().expect("flush hook").take() {
            replace_ack_with_identical_bytes(&path);
        }
        Ok(())
    }
}

#[cfg(unix)]
#[test]
fn slow_flush_cannot_replace_prior_ack_and_authorize_a_successor() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let sink = Arc::new(AckReplacingFlushSink::default());
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("new original split")
    .with_metric_sink(sink.clone());
    owner.advance().expect("original CAS is committed");
    *sink.replace_on_flush.lock().expect("arm flush hook") =
        Some(root.path().join("cell-split-00-metrics-acked.json"));
    let second = owner
        .advance()
        .expect("original migration cannot be repeated")
        .expect("signed physical migration");
    assert_eq!(second.intent.step.index(), 1);
    assert_eq!(owner.completed_steps(), 2);
    assert_eq!(state.borrow().executions, 2);
    assert!(owner.metrics_poisoned);
    assert!(!owner.pending);
    assert!(root.path().join("cell-split-01-committed.json").exists());
    assert!(
        !root
            .path()
            .join("cell-split-01-metrics-acked.json")
            .exists()
    );
    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split telemetry unavailable for new effects"
        ))
    ));
    assert_eq!(state.borrow().executions, 2);
    assert!(!root.path().join("cell-split-02-prepared.json").exists());
}

#[cfg(unix)]
#[test]
fn original_owner_ack_chain_uses_real_evidence_wal_and_read_only_exact_sample_queries() {
    let root = private_tempdir();
    let evidence_root = private_tempdir();
    let wal = evidence_root.path().join("physical-metrics.log");
    let marker = evidence_root.path().join("physical-metrics.log.owner-lock");
    let sink = Arc::new(
        DurablePhaseMetricSinkV1::open(
            &wal, /*capacity*/ 32, /*group_size*/ 32, /*flush_interval_ms*/ 60_000,
        )
        .expect("one real locked Evidence writer"),
    );
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut receipts = Vec::new();
    {
        let mut owner = CellSplitExecutionOwnerV1::open(
            root.path(),
            plan(),
            trust(),
            FixturePort::new(state.clone()),
        )
        .expect("original signed owner")
        .with_metric_sink(sink.clone());
        for index in 0..4 {
            let receipt = owner
                .advance()
                .expect("physical signed effect")
                .expect("new original receipt");
            assert_eq!(receipt.intent.step.index(), index);
            assert!(
                root.path()
                    .join(format!("cell-split-{index:02}-metrics-acked.json"))
                    .exists()
            );
            assert!(!owner.metrics_poisoned);
            receipts.push(receipt);
        }
        assert!(owner.verified_complete().expect("full original prefix"));
    }
    let before_wal = fs::read(&wal).expect("fsynced WAL");
    let before_marker = fs::read(&marker).expect("independent fsynced high-water marker");
    let frontier = sink
        .read_local_frontier()
        .expect("physical original history");
    assert_eq!(frontier.committed_rows, 6);
    assert_eq!(frontier.sequence, 4);
    assert_eq!(sink.status().persisted_rows, 6);
    assert_eq!(sink.status().persisted_batches, 4);
    for (index, receipt) in receipts.iter().enumerate() {
        let query = MetricsCommittedSampleQueryV1 {
            scope_digest: Digest32::from_str(&plan().scope_digest).expect("exact frozen scope"),
            operation_digest: Digest32::from_str(&receipt.intent.idempotency_key)
                .expect("exact original operation"),
            phase: MetricPhaseV1::Signature,
            succeeded: true,
        };
        let signature = sink
            .read_committed_sample(query)
            .expect("verified original WAL")
            .expect("one original signature observation");
        assert_eq!(signature.query, query);
        assert_eq!(signature.matching_rows, 1);
        assert_eq!(
            signature.first_group_sequence,
            u64::try_from(index).expect("four steps") + 1
        );
        assert_eq!(
            signature.last_group_sequence,
            signature.first_group_sequence
        );
        assert_eq!(signature.frontier, frontier);
        if index == 0 || index == 2 {
            let phase = if index == 0 {
                MetricPhaseV1::Cas
            } else {
                MetricPhaseV1::Cns
            };
            let physical = sink
                .read_committed_sample(MetricsCommittedSampleQueryV1 { phase, ..query })
                .expect("physical phase query")
                .expect("actual CAS/CNS timing");
            assert_eq!(physical.matching_rows, 1);
            assert_eq!(
                physical.first_group_sequence,
                signature.first_group_sequence
            );
        }
        assert_eq!(
            sink.read_committed_sample(MetricsCommittedSampleQueryV1 {
                operation_digest: Digest32::of_bytes(b"another physical operation"),
                ..query
            })
            .expect("read-only nonmatch"),
            None
        );
    }
    assert_eq!(fs::read(&wal).expect("unchanged WAL"), before_wal);
    assert_eq!(fs::read(&marker).expect("unchanged marker"), before_marker);
    let mut auditor = CellSplitExecutionOwnerV1::open_existing(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("original locked read-only split");
    let audited = auditor
        .verified_metrics_ack_ledger_v1()
        .expect("four physical ACK records");
    assert_eq!(audited.acknowledged_steps.len(), 4);
    assert!(audited.all_four_original_signed_owner_readbacks);
    assert!(audited.all_four_original_metrics_ack_frames);
    assert!(!audited.production_activation_authorized);
    assert_eq!(state.borrow().executions, 4);
    assert!(sink.healthy());
}

#[cfg(unix)]
#[derive(Debug)]
struct LosingWalOnFlushSink {
    actual: Arc<DurablePhaseMetricSinkV1>,
    wal: std::path::PathBuf,
    armed: AtomicBool,
}

#[cfg(unix)]
impl PhaseMetricSinkV1 for LosingWalOnFlushSink {
    fn record(&self, event: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        self.actual.record(event)
    }

    fn healthy(&self) -> bool {
        self.actual.healthy()
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.armed.swap(false, Ordering::SeqCst) {
            fs::rename(&self.wal, self.wal.with_extension("original-wal-lost"))
                .expect("retain removed original WAL as failure evidence");
        }
        self.actual.flush()
    }
}

#[cfg(unix)]
#[test]
fn real_evidence_identity_loss_denies_ack_without_repeating_the_committed_effect() {
    let root = private_tempdir();
    let evidence_root = private_tempdir();
    let wal = evidence_root.path().join("lost-physical-metrics.log");
    let actual = Arc::new(
        DurablePhaseMetricSinkV1::open(
            &wal, /*capacity*/ 32, /*group_size*/ 32, /*flush_interval_ms*/ 60_000,
        )
        .expect("one real original WAL"),
    );
    let sink = Arc::new(LosingWalOnFlushSink {
        actual: actual.clone(),
        wal,
        armed: AtomicBool::new(true),
    });
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("original owner")
    .with_metric_sink(sink);
    let receipt = owner
        .advance()
        .expect("physical commit is not converted into a retry")
        .expect("signed original CAS");
    assert_eq!(receipt.intent.step.index(), 0);
    assert_eq!(owner.completed_steps(), 1);
    assert!(!owner.pending);
    assert!(owner.metrics_poisoned);
    assert!(!actual.healthy());
    assert!(root.path().join("cell-split-00-committed.json").exists());
    assert!(
        !root
            .path()
            .join("cell-split-00-metrics-acked.json")
            .exists()
    );
    assert!(matches!(
        owner.advance(),
        Err(CellSplitExecutionErrorV1::Invalid(
            "cell split telemetry unavailable for new effects"
        ))
    ));
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
}
