use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::{checked, d, definition, feature_receipt, id, input};
use crate::*;

const Q: i64 = 1 << 24;
static NEXT: AtomicU64 = AtomicU64::new(0);

fn fixture() -> (RouteACellBundleV1, F32WordStemOutputV1, CellStepInputV1, F32WordCellStateV1) {
    let generation = checked(Generation::new(/*value*/ 1));
    let projectors = ["text", "image", "audio", "video"].into_iter().map(|name| {
        let modality = id(name);
        let mut weights = vec![0; 4 * 768];
        weights[0] = Q;
        let bias = vec![0; 4];
        let digest = canonical_modality_projector_digest_v1(
            &modality, generation, /*input_width*/ 768, /*output_width*/ 4, &weights, &bias,
        );
        checked(ModalityProjectorV1::new(
            modality, generation, digest, /*input_width*/ 768, /*output_width*/ 4, weights, bias,
        ))
    }).collect();
    let stem = checked(F32WordStemProfileV1::new(checked(MultimodalStemProjectionV1::new(
        generation, projectors,
    ))));
    let mut definition = definition();
    let base = checked(F32WordCellProfileV1::new(
        stem.clone(), [3, 4, 5],
        definition.candidates.iter().map(|c| c.candidate_id.clone()).collect(),
    ));
    let profile = checked(RouteAFrameProfileV1::new(base, /*state_width*/ 5));
    definition.runtime.encoder_digest = profile.encoder_digest();
    definition.runtime.input_feature_dimension = profile.feature_width();
    definition.state_schema_digest = profile.state_schema_digest();
    definition.max_input_bytes = 4096;
    let width = profile.feature_width();
    let mut weights = vec![0; 5 * width];
    for (column, weight) in [(0, Q), (17, -Q), (28, Q), (30, Q), (39, Q / 2), (44, Q)] {
        weights[3 * width + column] = weight;
    }
    let bias = vec![0, 0, 0, 0, Q / 4];
    let digest = canonical_cell_head_digest_v1(
        &definition.cell_id, generation, profile.encoder_digest(), width, /*action_width*/ 3,
        &weights, &bias, /*abstain_threshold_q24*/ Q,
    );
    let head = checked(CellHeadV1::new(
        definition.cell_id.clone(), generation, profile.encoder_digest(), digest, width,
        /*action_width*/ 3, weights, bias, /*abstain_threshold_q24*/ Q,
    ));
    let mut wrong_width = definition.clone();
    wrong_width.native.width = 6;
    assert_eq!(RouteACellBundleV1::new(profile.clone(), wrong_width, head.clone()),
        Err(CellExecutionError::IncompatibleBundle));
    let mut wrong_role = definition.clone();
    wrong_role.runtime.encoder_digest = d("old encoder");
    assert_eq!(RouteACellBundleV1::new(profile.clone(), wrong_role, head.clone()),
        Err(CellExecutionError::IncompatibleBundle));
    let bundle = checked(RouteACellBundleV1::new(profile, definition, head));
    let mut words = [0; 768];
    words[0] = 0x3f80_0000;
    let source = checked(stem.project(&[
        F32WordSlotV1::Present {
            modality_id: id("text"), kind: F32WordKindV1::Raw,
            source_digest: d("fixture raw bytes"), producer_digest: d("declared fixture producer"),
            words: Arc::new(words),
        },
        F32WordSlotV1::Missing, F32WordSlotV1::Missing, F32WordSlotV1::Missing,
    ]));
    let mut request = input("route-a");
    request.observation.clear();
    request.candidates[1].allowed = false;
    (bundle, source, request, F32WordCellStateV1 {
        remaining_micros: 90, decoder: Some(vec![1, 2, 3]),
        context: None, generated_prefix: Some(vec![]),
    })
}

struct Journal(PathBuf);

impl Journal {
    fn new() -> Self {
        let number = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!("hepta-route-a-{}-{number}", std::process::id()));
        checked(fs::create_dir(&path));
        Self(path)
    }
    fn file(&self, name: &str) -> File {
        checked(OpenOptions::new().read(true).write(true).create(true).truncate(false).open(self.0.join(name)))
    }
    fn open(&self, definition: &CellDefinitionV1, input: &CellStepInputV1) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
        let witness = checked(FileAnchorWitnessStore::open(
            self.file("witness"),
            JournalScope { scope_digest: d("route-a journal"), objective_digest: d("route-a owner") },
            definition.runtime.generation, /*max_records*/ 64,
        ));
        checked(CellOwnerJournalV1::open(self.file("journal"), witness, vec![CellJournalPartitionV1 {
            scope: input.scope.clone(), definition: definition.clone(),
            source_frontier: input.source_frontier, writer_epoch: 1,
        }], /*max_records*/ 64))
    }
}
impl Drop for Journal {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

#[derive(Default)]
struct Control {
    calls: usize,
    reads: usize,
    request: Option<NeuronFeatureRequestV1>,
    receipt: Option<NeuronFeatureReceiptV1>,
    indeterminate: bool,
}
impl NeuronInferenceControlPort for Control {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        self.request = Some(request.clone());
        let receipt = feature_receipt(request, /*latency*/ 20);
        self.receipt = Some(receipt.clone());
        if self.indeterminate { Err(NeuronModelError::Indeterminate) } else { Ok(receipt) }
    }
}
impl CellInferenceReadbackPortV1 for Control {
    fn read_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        assert_eq!(Some(request), self.request.as_ref());
        Ok(self.receipt.clone())
    }
}
fn clock<const N: usize>(times: [u64; N]) -> impl FnMut() -> u64 {
    let mut times = times.into_iter();
    move || times.next().expect("bounded clock samples")
}

#[test]
fn route_a_head_consumes_owned_state_and_replays_without_redispatch() {
    let (bundle, source, request, state) = fixture();
    let bound = checked(bundle.bind(&source, &request, &state));
    let journal = Journal::new();
    let mut owner = journal.open(bundle.definition(), &request);
    let mut control = Control::default();
    let first = bound.execute(&mut owner, &mut control, clock([10, 11, 14, 15, 16]));
    let receipt = first.result().as_ref().expect("committed first decision").clone();
    let observation = first.observation().expect("actual scalar work");
    let mut expected = vec![Q, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, Q, Q, Q];
    expected.extend_from_slice(&[
        0, 0, 10, 0, 0, 100, 0, 0, 90, Q, 0, Q,
        Q, 3, 0x010203, 0, 0, 0, 0, Q, 0, 0, 0,
    ]);
    expected.resize(77, 0);
    assert_eq!(observation.request().feature_vector_q24, expected);
    assert_eq!(Some(observation.request()), control.request.as_ref());
    assert_eq!(observation.scalar().as_ref().expect("head").value_q24, Q / 2 + 90);
    assert_eq!(observation.native(), Some(&Ok(control.receipt.clone().expect("native receipt"))));
    assert_eq!(observation.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.cost.queue_age_micros, 6);
    drop(owner);
    let before = checked(fs::read(journal.0.join("journal")));
    let mut owner = journal.open(bundle.definition(), &request);
    let replay = bound.execute(&mut owner, &mut control, || 20);
    assert_eq!(replay.result(), &Ok(receipt));
    assert!(replay.replayed() && replay.observation().is_none());
    assert_eq!(checked(fs::read(journal.0.join("journal"))), before);
    let mut changed = state.clone();
    changed.generated_prefix = Some(vec![0]);
    let conflict = checked(bundle.bind(&source, &request, &changed))
        .execute(&mut owner, &mut control, || 20);
    assert_eq!(conflict.result(), &Err(CellExecutionError::OperationConflict));
    assert_eq!(control.calls, 1);
    let mut next = request.clone();
    next.operation_id = id("second");
    next.monotonic_micros = 20;
    next.deadline_micros = 110;
    let second = checked(bundle.bind(&source, &next, &state))
        .execute(&mut owner, &mut control, clock([20, 21, 24, 25, 26]));
    assert!(second.result().is_ok());
    let observed = second.observation().expect("second actual scalar");
    expected.truncate(43);
    expected[22] = 20;
    expected[25] = 110;
    expected.extend_from_slice(&[
        Q, Q, Q / 2, 0, 0, 0, Q, 0, 0, 0, 0, Q, 0, 0, 0, 0,
        7 * Q / 64, -Q / 64, -Q / 64, -Q / 64, -Q / 64,
        Q, 0, 0, 0, 0, 0, 0, 1, 0, 0, 10, 0, 0,
    ]);
    assert_eq!(observed.request().feature_vector_q24, expected);
    assert_eq!(Some(observed.request()), control.request.as_ref());
    assert_eq!(observed.scalar().as_ref().expect("head").value_q24, 3 * Q / 2 + 90);
    next.operation_id = id("expired-after-admission");
    next.monotonic_micros = 30;
    next.deadline_micros = 120;
    let expired = checked(bundle.bind(&source, &next, &state))
        .execute(&mut owner, &mut control, clock([30, 31, 121]));
    assert_eq!(expired.result(), &Err(CellExecutionError::DeadlineExceeded));
    assert!(expired.observation().is_none());
    assert_eq!(control.calls, 2);
    assert_eq!(checked(owner.pending_inference(&request.scope)).expect("pending").host_queue_age_micros, None);
}

struct RejectQueue(CellOwnerJournalV1<FileAnchorWitnessStore>);

impl CellStateOwnerV1 for RejectQueue {
    fn admit_inference(&mut self, value: CellInferenceAdmissionV1) -> Result<(), CellExecutionError> {
        self.0.admit_inference(value)
    }
    fn pending_inference(&self, scope: &CellScopeV1) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        self.0.pending_inference(scope)
    }
    fn record_host_queue_age(
        &mut self, _: &CellScopeV1, _: &StableId, _: Digest32, _: u64,
    ) -> Result<(), CellExecutionError> {
        Err(CellExecutionError::OwnerUnavailable)
    }
    fn lookup(
        &self, scope: &CellScopeV1, operation: &StableId, digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.0.lookup(scope, operation, digest)
    }
    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.0.snapshot(scope)
    }
    fn commit(&mut self, proposal: CellStateProposalV1, now: u64) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.0.commit(proposal, now)
    }
    fn reconcile(
        &self, scope: &CellScopeV1, operation: &StableId, digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.0.reconcile(scope, operation, digest)
    }
}

#[test]
fn route_a_retains_head_work_and_native_errors_without_redispatch_or_cost_zero() {
    let (bundle, source, request, state) = fixture();
    let bound = checked(bundle.bind(&source, &request, &state));
    let journal = Journal::new();
    let mut owner = journal.open(bundle.definition(), &request);
    let mut control = Control { indeterminate: true, ..Control::default() };
    let failed = bound.execute(&mut owner, &mut control, clock([10, 11, 14]));
    assert_eq!(failed.result(), &Err(CellExecutionError::Backend(NeuronModelError::Indeterminate)));
    let original = failed.observation().expect("original work").clone();
    assert!(original.scalar().is_ok());
    assert_eq!(original.native(), Some(&Err(NeuronModelError::Indeterminate)));
    drop(owner);
    let mut owner = journal.open(bundle.definition(), &request);
    let held = bound.execute(&mut owner, &mut control, || 20);
    assert_eq!(held.result(), &Err(CellExecutionError::InferencePending));
    assert!(held.observation().is_none());
    let recovered = bound.recover(&mut owner, &mut control, &original, clock([120, 121, 122]));
    assert_eq!(recovered.observation(), Some(&original));
    let receipt = recovered.result().as_ref().expect("read original native receipt");
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert_eq!((receipt.cost.model_latency_micros, receipt.cost.queue_age_micros), (20, 6));
    assert_eq!((control.calls, control.reads), (1, 1));
    let mut next = request.clone();
    next.operation_id = id("queue-write-fails");
    next.monotonic_micros = 130;
    next.deadline_micros = 220;
    let bound = checked(bundle.bind(&source, &next, &state));
    let mut owner = RejectQueue(owner);
    control.indeterminate = false;
    let failed = bound.execute(&mut owner, &mut control, clock([130, 131, 134]));
    let original = failed.observation().expect("work precedes owner failure").clone();
    match failed.result() {
        Err(CellExecutionError::OwnerAfterControl { owner_error, returned, .. }) => {
            assert_eq!(owner_error.as_ref(), &CellExecutionError::OwnerUnavailable);
            assert_eq!(returned.as_ref(), &Ok(vec![control.receipt.clone().expect("original native")]));
        }
        other => panic!("expected preserved owner failure, got {other:?}"),
    }
    assert_eq!(original.native(), Some(&Ok(control.receipt.clone().expect("native"))));
    drop(owner);
    let mut owner = journal.open(bundle.definition(), &request);
    let held = bound.recover(&mut owner, &mut control, &original, || 230);
    assert_eq!(held.result(), &Err(CellExecutionError::UnmeasuredQueueCost));
    assert_eq!(held.observation(), Some(&original));
    assert_eq!((control.calls, control.reads), (2, 1));
    assert_eq!(checked(owner.pending_inference(&request.scope)).expect("held pending").host_queue_age_micros, None);
}
