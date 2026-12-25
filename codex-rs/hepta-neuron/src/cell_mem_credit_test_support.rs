//! Deterministic ordinary-test fixtures. No HIA library or production issuer.
use super::*;
use crate::CellJournalPartitionV2;
use crate::FileAnchorWitnessStore;
use crate::JournalScope;
use crate::WitnessStoreError;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use codex_hepta_types::Generation;
use std::cell::Cell;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::rc::Rc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

pub(super) const Q: i32 = 1 << 24;
pub(super) type Owner = CellMemCreditOwnerV1<TestWitness, TestWitness, Clock, FixtureEncoder>;

#[derive(Clone)]
pub(super) struct Clock(pub(super) Rc<Cell<u64>>);
impl CellMemCreditClockV1 for Clock {
    fn epoch(&self) -> Digest32 {
        d("mem-credit-clock")
    }
    fn now_micros(&mut self) -> Result<u64, CellExecutionError> {
        Ok(self.0.get())
    }
}
pub(super) struct TestWitness {
    inner: FileAnchorWitnessStore,
    fail_at: Rc<Cell<Option<u64>>>,
}
impl AnchorWitnessStore for TestWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        old: Option<JournalAnchor>,
        new: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fail_at.get() == Some(new.sequence) {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.inner.compare_and_swap(old, new)
    }
}
// Match the existing Neuron journal fixtures: create a fresh PID/serial
// directory, refuse a collision, and clean it up after the fixture is dropped.
pub(super) struct TestDirectory(PathBuf);
impl TestDirectory {
    fn new() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root =
            std::env::temp_dir().join(format!("hepta-mem-credit-{}-{serial}", std::process::id()));
        checked(std::fs::create_dir(&root));
        Self(root)
    }
    pub(super) fn path(&self) -> &Path {
        &self.0
    }
}
impl Drop for TestDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}
pub(super) struct Fixture {
    pub(super) dir: TestDirectory,
    pub(super) clock: Clock,
    pub(super) fail_credit: Rc<Cell<Option<u64>>>,
    pub(super) budget: CellMemCreditBudgetV1,
}
impl Fixture {
    pub(super) fn new() -> Self {
        let dir = TestDirectory::new();
        checked(std::fs::create_dir(dir.path().join("materials")));
        Self {
            dir,
            clock: Clock(Rc::new(Cell::new(10))),
            fail_credit: Rc::new(Cell::new(None)),
            budget: checked(CellMemCreditBudgetV1::new(
                64 * 1024 * 1024,
                64 * 1024 * 1024,
                4096,
                4096,
            )),
        }
    }
    pub(super) fn file(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.dir.path().join(name)),
        )
    }
    fn witness(&self, name: &str, failure: Rc<Cell<Option<u64>>>) -> TestWitness {
        TestWitness {
            inner: checked(FileAnchorWitnessStore::open(
                self.file(name),
                JournalScope {
                    scope_digest: d(name),
                    objective_digest: d("mem-credit-test-objective"),
                },
                checked(Generation::new(1)),
                4096,
            )),
            fail_at: failure,
        }
    }
    pub(super) fn inner(&self) -> CellOwnerJournalV1<TestWitness> {
        let definition = crate::cell_mem_tests::mem_definition();
        checked(CellOwnerJournalV1::open_heterogeneous(
            self.file("memory"),
            self.witness("memory-witness", Rc::new(Cell::new(None))),
            vec![CellJournalPartitionV2::MemPair(
                crate::CellMemJournalPartitionV1 {
                    scope: scope("credit-run"),
                    definition,
                    source_frontier: d("credit-frontier"),
                    writer_epoch: 7,
                },
            )],
            4096,
        ))
    }
    pub(super) fn profile(&self) -> CellMemCreditProfileV1 {
        checked(CellMemCreditProfileV1::new(
            scope("credit-run"),
            self.clock.epoch(),
            checked(CellMemCreditLibrariesV1::new(
                d("mem-library"),
                d("forward-library"),
                d("trace-library"),
            )),
            Q as u32,
            self.budget,
        ))
    }
    pub(super) fn open_result(&self) -> Result<Owner, CellExecutionError> {
        let material = CellMemCreditMaterialsV1::open(
            self.dir.path().join("materials"),
            d("material-store"),
            self.budget.material_bytes(),
        )?;
        CellMemCreditOwnerV1::open(
            self.inner(),
            self.file("credit"),
            self.witness("credit-witness", self.fail_credit.clone()),
            material,
            self.profile(),
            self.clock.clone(),
            FixtureEncoder,
        )
    }
    pub(super) fn open(&self) -> Owner {
        checked(self.open_result())
    }
    pub(super) fn operation(&self, name: &str, sequence: u64) -> CellMemCreditOperationV1 {
        checked(CellMemCreditOperationV1::new(
            id(name),
            sequence,
            self.window(1_000_000),
        ))
    }
    pub(super) fn window(&self, deadline: u64) -> CellMemCreditWindowV1 {
        checked(CellMemCreditWindowV1::new(self.clock.epoch(), 0, deadline))
    }
    pub(super) fn request(
        &self,
        name: &str,
        sequence: u64,
        slot: usize,
    ) -> CellMemCreditReadRequestV1 {
        checked(CellMemCreditReadRequestV1::new(
            self.operation(name, sequence),
            slot,
            id(name),
            d("consumer"),
            d("context"),
            id("squared-loss"),
            d("outcome-source"),
        ))
    }
}

pub(super) struct Parameters {
    pub(super) value: crate::CellMemCreditParameterV1,
    pub(super) calls: usize,
    pub(super) fail: bool,
}
impl Parameters {
    pub(super) fn new(theta: i32, label: &str) -> Self {
        let mut head = b"literal-test-head".to_vec();
        head.extend_from_slice(&theta.to_le_bytes());
        let mut parameter_scope = scope("credit-run");
        parameter_scope.cell_id = id("head");
        let value = checked(crate::CellMemCreditParameterV1::new(
            parameter_scope,
            d("head-definition"),
            d("head-compatibility"),
            d(label),
            Digest32::of_bytes(&head),
            b"explicit-ordinary-test-source".to_vec(),
            head,
            theta,
        ));
        Self {
            value,
            calls: 0,
            fail: false,
        }
    }
}
impl CellMemCreditParameterSourceV1 for Parameters {
    fn parameters(&self) -> &crate::CellMemCreditParameterV1 {
        &self.value
    }
    fn require_current(&mut self) -> Result<(), CellExecutionError> {
        self.calls += 1;
        if self.fail {
            Err(CellExecutionError::ModelBindingMismatch)
        } else {
            Ok(())
        }
    }
}
pub(super) struct Outcome(pub(super) CellMemCreditOutcomeV1);
impl Outcome {
    pub(super) fn new(used: &CellMemReadUseV1, target: i32, observed: u64) -> Self {
        Self(checked(CellMemCreditOutcomeV1::new(
            used.use_id().clone(),
            id("squared-loss"),
            d("outcome-source"),
            observed,
            target,
        )))
    }
}
impl CellMemCreditOutcomeSourceV1 for Outcome {
    fn outcome(&self) -> &CellMemCreditOutcomeV1 {
        &self.0
    }
    fn require_current(&mut self) -> Result<(), CellExecutionError> {
        Ok(())
    }
}
pub(super) struct FixtureEncoder;
impl CellMemCreditCandidateEncoderV1 for FixtureEncoder {
    fn encode_candidate(
        &self,
        parent: &crate::CellMemCreditParameterV1,
        cumulative: i128,
        eta: u32,
    ) -> Result<Vec<u8>, CellExecutionError> {
        // Durable association fixture only. The real preserved-head two-RNE
        // codec is tested in Worker; this is not a production parameter artifact.
        let mut bytes = parent.head_bytes().to_vec();
        bytes.extend_from_slice(&cumulative.to_be_bytes());
        bytes.extend_from_slice(&eta.to_be_bytes());
        Ok(bytes)
    }
}
#[derive(Debug, Eq, PartialEq)]
pub(super) struct Observed {
    snapshot: crate::CellMemSnapshotV1,
    slots: [Option<Digest32>; 2],
    counts: [usize; 4],
    pending: Option<(Vec<u8>, usize, usize, u64)>,
    calls: (u64, u64),
    log_length: u64,
    inner_anchor: Option<JournalAnchor>,
}
pub(super) fn observed(owner: &Owner) -> Observed {
    Observed {
        snapshot: owner.state.snapshot.clone(),
        slots: owner.state.slots,
        counts: [
            owner.state.origins.len(),
            owner.state.completed.len(),
            owner.state.uses.len(),
            owner.state.credits.len(),
        ],
        pending: owner.state.pending.as_ref().map(|p| {
            let mut bytes = checked(p.intent.encode());
            bytes.extend_from_slice(p.semantic.as_array());
            for c in &p.calls {
                bytes.extend_from_slice(&checked(
                    Record::Begin {
                        kind: c.kind,
                        at: c.at,
                        library: c.library,
                        input: c.input.clone(),
                    }
                    .encode(),
                ));
                if let Some(raw) = &c.returned {
                    bytes.extend_from_slice(&checked(
                        Record::Returned {
                            kind: c.kind,
                            elapsed_nanos: 0,
                            raw: raw.clone(),
                        }
                        .encode(),
                    ));
                }
            }
            (bytes, p.remaining_records, p.calls.len(), p.remaining_calls)
        }),
        calls: (owner.state.begun, owner.state.returned),
        log_length: owner.log.length(),
        inner_anchor: owner.inner.head,
    }
}
