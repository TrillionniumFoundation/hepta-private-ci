use super::*;
#[path = "cell_population_staged_tests.rs"]
mod staged;
use crate::cell_test_support::*;
use crate::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-cell-population-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&root));
        Self(root)
    }

    fn file(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.0.join(name)),
        )
    }

    fn open(
        &self,
        specs: Vec<CellJournalPartitionV1>,
    ) -> Result<CellPopulationRunV1<FileAnchorWitnessStore>, CellExecutionError> {
        let witness = checked(FileAnchorWitnessStore::open(
            self.file("witness"),
            JournalScope {
                scope_digest: d("population"),
                objective_digest: d("owner"),
            },
            checked(Generation::new(/*value*/ 1)),
            /*max_records*/ 64,
        ));
        CellPopulationRunV1::open(
            self.file("journal"),
            witness,
            specs,
            /*max_records*/ 64,
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn head(cell: &str, revision: i64) -> CellHeadV1 {
    let generation = checked(Generation::new(/*value*/ 1));
    let mut weights = vec![0; 14];
    weights[0] = revision * Q;
    let bias = vec![0; 7];
    let digest = canonical_cell_head_digest_v1(
        &id(cell),
        generation,
        d("encoder"),
        /*input_width*/ 2,
        /*action_width*/ 5,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    checked(CellHeadV1::new(
        id(cell),
        generation,
        d("encoder"),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 5,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    ))
}

fn specs(run: &str, revision: i64) -> Vec<CellJournalPartitionV1> {
    ["mem", "pred"]
        .into_iter()
        .map(|cell| {
            let head = head(cell, revision);
            let mut definition = definition();
            definition.cell_id = id(cell);
            definition.bundle_digest = d(&format!("{cell}-bundle-{revision}"));
            definition.native.model_digest = head.head_digest();
            definition.runtime.head_digest = head.head_digest();
            definition.runtime.weights_digest = head.head_digest();
            definition.runtime.native_config_digest = checked(definition.native.digest());
            let mut scope = scope(run);
            scope.cell_id = id(cell);
            CellJournalPartitionV1 {
                scope,
                definition,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn request(run: &str, cell: &str) -> CellStepInputV1 {
    let mut request = input(run);
    request.scope.cell_id = id(cell);
    request
}

fn clock() -> impl FnMut() -> u64 {
    let mut now = 10;
    move || {
        let value = now;
        now += 1;
        value
    }
}

struct IdentityEncoder;

impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

// This fixture computes real canonical Q24 heads and records exact receipts.
// It is deliberately NOT an implementation of deployed host/Circuit authority.
struct Control {
    heads: Vec<CellHeadV1>,
    receipts: BTreeMap<StableId, NeuronFeatureReceiptV1>,
    executions: usize,
    reads: usize,
    failure: Option<NeuronModelError>,
}

impl Control {
    fn new() -> Self {
        Self {
            heads: ["mem", "pred"]
                .into_iter()
                .flat_map(|cell| [head(cell, /*revision*/ 1), head(cell, /*revision*/ 2)])
                .collect(),
            receipts: BTreeMap::new(),
            executions: 0,
            reads: 0,
            failure: None,
        }
    }
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let head = self
            .heads
            .iter()
            .find(|head| {
                head.head_digest() == request.head_digest
                    && head.head_digest() == request.weights_digest
            })
            .ok_or(NeuronModelError::Rejected)?;
        let encoder_request = SharedEncoderRequestV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&request.feature_vector_q24),
            input_features_q24: request.feature_vector_q24.clone(),
        };
        let mut encoder = checked(SharedEncoderOwnerV1::new(
            request.encoder_digest,
            request.generation,
            IdentityEncoder,
        ));
        let batch = checked(
            encoder.encode_for_cells(&encoder_request, std::slice::from_ref(head.cell_id())),
        );
        let output = checked(head.evaluate(&batch));
        let receipt = checked(build_neuron_feature_receipt_v1(
            request,
            feature_receipt(request, /*latency*/ 20).runtime_tuple,
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: output.action_logits_q24.to_vec(),
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ));
        self.executions += 1;
        self.receipts
            .insert(request.request_id.clone(), receipt.clone());
        match self.failure {
            Some(error) => Err(error),
            None => Ok(receipt),
        }
    }
}

impl CellInferenceReadbackPortV1 for Control {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        Ok(self.receipts.get(&request.request_id).cloned())
    }
}

#[test]
fn in_flight_run_uses_old_complete_table_and_new_run_consumes_successor() {
    let old_fixture = Fixture::new();
    let new_fixture = Fixture::new();
    let mut selected = specs("old", /*revision*/ 1);
    let mut old = checked(old_fixture.open(selected.clone()));
    let versions = old.version_vector().to_vec();
    let mut control = Control::new();
    let mem = checked(old.step(&Encoder, &mut control, request("old", "mem"), clock()));
    // An external host selection advances between the two real cell calls.
    selected = specs("new", /*revision*/ 2);
    let mut new = checked(new_fixture.open(selected));
    let pred = checked(old.step(&Encoder, &mut control, request("old", "pred"), clock()));
    let new_mem = checked(new.step(&Encoder, &mut control, request("new", "mem"), clock()));
    let new_pred = checked(new.step(&Encoder, &mut control, request("new", "pred"), clock()));
    assert_eq!(old.version_vector(), versions);
    assert_ne!(new.version_vector(), versions);
    assert_eq!(
        [
            mem.representation.drive_q24.as_slice(),
            pred.representation.drive_q24.as_slice(),
            new_mem.representation.drive_q24.as_slice(),
            new_pred.representation.drive_q24.as_slice()
        ],
        [
            &[Q, 0, 0, 0, 0][..],
            &[Q, 0, 0, 0, 0][..],
            &[2 * Q, 0, 0, 0, 0][..],
            &[2 * Q, 0, 0, 0, 0][..]
        ],
    );
    for receipt in [mem, pred, new_mem, new_pred] {
        assert_eq!(
            receipt.authority,
            codex_hepta_types::AuthorityPosture::DENY_ALL
        );
    }
    assert_eq!((control.executions, control.reads), (4, 0));
}

#[test]
fn reopen_rejects_mixed_or_latest_table_then_resumes_original_without_reexecution() {
    let fixture = Fixture::new();
    let original = specs("run", /*revision*/ 1);
    let mut run = checked(fixture.open(original.clone()));
    let mut control = Control::new();
    let mem = checked(run.step(&Encoder, &mut control, request("run", "mem"), clock()));
    // A second owner cannot open an already-live journal/witness.
    let second = FileAnchorWitnessStore::open(
        fixture.file("witness"),
        JournalScope {
            scope_digest: d("population"),
            objective_digest: d("owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    );
    assert!(second.is_err());
    drop(run);
    let bytes = checked(fs::read(fixture.0.join("journal")));
    let mut mixed = original.clone();
    mixed[1] = specs("run", /*revision*/ 2).remove(1);
    assert!(matches!(
        fixture.open(mixed),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        fixture.open(specs("run", /*revision*/ 2)),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
    let mut reopened = checked(fixture.open(original));
    assert_eq!(
        checked(reopened.step(&Encoder, &mut control, request("run", "mem"), clock())),
        mem
    );
    let pred = checked(reopened.step(&Encoder, &mut control, request("run", "pred"), clock()));
    assert_eq!(pred.representation.drive_q24.as_slice(), &[Q, 0, 0, 0, 0]);
    assert_eq!((control.executions, control.reads), (2, 0));
}

#[test]
fn uncertain_dispatch_reopens_and_reads_original_receipt_only() {
    let fixture = Fixture::new();
    let original = specs("run", /*revision*/ 1);
    let mut run = checked(fixture.open(original.clone()));
    let mut control = Control::new();
    control.failure = Some(NeuronModelError::Indeterminate);
    assert_eq!(
        run.step(&Encoder, &mut control, request("run", "mem"), clock()),
        Err(CellExecutionError::Backend(NeuronModelError::Indeterminate)),
    );
    assert_eq!(
        run.step(&Encoder, &mut control, request("run", "mem"), clock()),
        Err(CellExecutionError::InferencePending),
    );
    drop(run);
    let mut reopened = checked(fixture.open(original));
    let receipt =
        checked(reopened.recover_step(&Encoder, &mut control, request("run", "mem"), || 30));
    assert_eq!(
        receipt.representation.drive_q24.as_slice(),
        &[Q, 0, 0, 0, 0]
    );
    assert_eq!(
        (
            receipt.cost.model_latency_micros,
            receipt.cost.queue_age_micros
        ),
        (20, 4)
    );
    assert_eq!(
        checked(reopened.recover_step(&Encoder, &mut control, request("run", "mem"), || 40)),
        receipt,
    );
    assert_eq!((control.executions, control.reads), (1, 1));
}

#[test]
fn duplicate_cells_or_cross_run_agent_principal_table_fail_before_journal_write() {
    for variant in 0..4 {
        let fixture = Fixture::new();
        let mut table = specs("run", /*revision*/ 1);
        match variant {
            0 => table[1] = table[0].clone(),
            1 => table[1].scope.run_id = id("other-run"),
            2 => table[1].scope.agent_id = id("other-agent"),
            3 => table[1].scope.principal_digest = d("other-principal"),
            _ => unreachable!(),
        }
        assert!(matches!(
            fixture.open(table),
            Err(CellExecutionError::ScopeMismatch)
        ));
        assert_eq!(checked(fs::metadata(fixture.0.join("journal"))).len(), 0);
    }
}

#[test]
fn source_reset_preserves_versions_and_rejects_old_source_before_dispatch() {
    let fixture = Fixture::new();
    let mut run = checked(fixture.open(specs("run", /*revision*/ 1)));
    let versions = run.version_vector().to_vec();
    let mut control = Control::new();
    let mut request = request("run", "mem");
    checked(run.reset_at_frontier(&request.scope, d("new-frontier"), /*writer_epoch*/ 2));
    assert_eq!(
        run.step(&Encoder, &mut control, request.clone(), clock()),
        Err(CellExecutionError::StaleSource),
    );
    assert_eq!((control.executions, control.reads), (0, 0));
    request.source_frontier = d("new-frontier");
    let receipt = checked(run.step(&Encoder, &mut control, request.clone(), clock()));
    assert_eq!(
        receipt.representation.drive_q24.as_slice(),
        &[Q, 0, 0, 0, 0]
    );
    assert_eq!(run.version_vector(), versions);
    assert_eq!(checked(run.snapshot(&request.scope)).writer_epoch, 2);
}

#[test]
fn expired_admission_cannot_dispatch_or_invent_missing_queue_measurement() {
    let fixture = Fixture::new();
    let mut run = checked(fixture.open(specs("run", /*revision*/ 1)));
    let mut control = Control::new();
    let mut times = [10, 11, 100].into_iter();
    assert_eq!(
        run.step(&Encoder, &mut control, request("run", "mem"), || {
            times.next().expect("exact admission samples")
        }),
        Err(CellExecutionError::DeadlineExceeded),
    );
    assert_eq!(
        run.recover_step(&Encoder, &mut control, request("run", "mem"), || 101),
        Err(CellExecutionError::UnmeasuredQueueCost),
    );
    assert_eq!((control.executions, control.reads), (0, 0));
}

#[path = "cell_population_committed_tests.rs"]
mod committed;
