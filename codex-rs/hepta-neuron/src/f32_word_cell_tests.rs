use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::{checked, d, definition, feature_receipt, id, input};
use crate::*;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn stem() -> F32WordStemProfileV1 {
    let generation = checked(Generation::new(1));
    let projectors = ["text", "image", "audio", "video"].into_iter().map(|name| {
        let modality = id(name);
        let mut weights = vec![0; 4 * 768];
        weights[0] = Q;
        let bias = vec![0; 4];
        let digest = canonical_modality_projector_digest_v1(
            &modality, generation, 768, 4, &weights, &bias,
        );
        checked(ModalityProjectorV1::new(modality, generation, digest, 768, 4, weights, bias))
    }).collect();
    checked(F32WordStemProfileV1::new(checked(MultimodalStemProjectionV1::new(
        generation, projectors,
    ))))
}

fn projected(stem: &F32WordStemProfileV1, word: u32) -> F32WordStemOutputV1 {
    let mut words = [0; 768];
    words[0] = word;
    checked(stem.project(&[
        F32WordSlotV1::Present {
            modality_id: id("text"), kind: F32WordKindV1::Raw,
            source_digest: d("fixture raw input"), producer_digest: d("fixture declared producer"),
            words: Arc::new(words),
        },
        F32WordSlotV1::Missing, F32WordSlotV1::Missing, F32WordSlotV1::Missing,
    ]))
}

fn fixture() -> (F32WordCellProfileV1, CellDefinitionV1, CellStepInputV1, F32WordCellStateV1) {
    let mut definition = definition();
    let profile = checked(F32WordCellProfileV1::new(
        stem(), [3, 4, 5],
        definition.candidates.iter().map(|c| c.candidate_id.clone()).collect(),
    ));
    // This is a deterministic feature-control fixture, not a trained production head.
    definition.runtime.encoder_digest = profile.encoder_digest();
    definition.runtime.input_feature_dimension = profile.feature_width();
    definition.state_schema_digest = profile.state_schema_digest();
    definition.bundle_digest = d("fixture explicit f32-word-cell bundle");
    definition.max_input_bytes = 4096;
    let mut request = input("f32-run");
    request.observation.clear();
    request.candidates[1].allowed = false;
    let state = F32WordCellStateV1 {
        remaining_micros: 90, decoder: Some(vec![1, 2, 3]),
        context: None, generated_prefix: Some(vec![]),
    };
    (profile, definition, request, state)
}

struct Journal(PathBuf);

impl Journal {
    fn new() -> Self {
        let number = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!("hepta-f32-cell-{}-{number}", std::process::id()));
        checked(fs::create_dir(&path));
        Self(path)
    }

    fn file(&self, name: &str) -> File {
        checked(OpenOptions::new().read(true).write(true).create(true).truncate(false).open(self.0.join(name)))
    }

    fn open(&self, definition: &CellDefinitionV1, request: &CellStepInputV1) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
        let witness = checked(FileAnchorWitnessStore::open(
            self.file("witness"),
            JournalScope { scope_digest: d("f32 fixture journal"), objective_digest: d("f32 fixture owner") },
            definition.runtime.generation, 64,
        ));
        checked(CellOwnerJournalV1::open(self.file("journal"), witness, vec![CellJournalPartitionV1 {
            scope: request.scope.clone(), definition: definition.clone(),
            source_frontier: request.source_frontier, writer_epoch: 1,
        }], 64))
    }
}

impl Drop for Journal {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[derive(Default)]
struct Control {
    calls: usize,
    reads: usize,
    request: Option<NeuronFeatureRequestV1>,
    receipt: Option<NeuronFeatureReceiptV1>,
    fail: bool,
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        self.request = Some(request.clone());
        let receipt = feature_receipt(request, 20);
        self.receipt = Some(receipt.clone());
        if self.fail { Err(NeuronModelError::Indeterminate) } else { Ok(receipt) }
    }
}

impl CellInferenceReadbackPortV1 for Control {
    fn read_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        assert_eq!(Some(request), self.request.as_ref());
        Ok(self.receipt.clone())
    }
}

fn clock() -> impl FnMut() -> u64 {
    let mut times = [10, 11, 14, 15, 16].into_iter();
    move || match times.next() { Some(time) => time, None => panic!("unexpected clock sample") }
}

#[test]
fn f32_cell_owner_consumes_state_mask_and_replays_without_dispatch() {
    let (profile, definition, request, state) = fixture();
    let source = projected(&profile.stem, 0x3f80_0000);
    let bound = checked(profile.bind(&source, &request, &state));
    let mut expected = vec![Q, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, Q, Q, Q];
    expected.extend_from_slice(&[
        0, 0, 10, 0, 0, 100, 0, 0, 90, Q, 0, Q,
        Q, 3, 0x010203, 0, 0, 0, 0, Q, 0, 0, 0,
    ]);
    assert_eq!(bound.feature_vector_q24(), expected);
    assert_eq!(bound.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(bound.stem(), &source);
    let journal = Journal::new();
    let mut owner = journal.open(&definition, &request);
    let mut control = Control::default();
    let receipt = checked(bound.execute(&definition, &mut owner, &mut control, clock()));
    assert_eq!(control.calls, 1);
    let actual = control.request.as_ref().expect("actual feature request");
    assert_eq!(actual.feature_vector_q24, expected);
    assert_eq!(actual.encoder_digest, profile.encoder_digest());
    assert_eq!(receipt.semantic_request_digest, checked(canonical_cell_step_request_digest_v1(
        &definition, bound.step_input(),
    )));
    assert_eq!(receipt.cost.queue_age_micros, 6); // Three host + three control micros.
    assert_eq!(receipt.cost.truncated_input_bytes, 0);
    assert_eq!(checked(owner.pending_inference(&request.scope)), None);
    drop(owner);
    let before = checked(fs::read(journal.0.join("journal")));
    let mut reopened = journal.open(&definition, &request);
    assert_eq!(checked(bound.execute(&definition, &mut reopened, &mut control, || 20)), receipt);
    assert_eq!(control.calls, 1);
    assert_eq!(checked(fs::read(journal.0.join("journal"))), before);
}

#[test]
fn f32_cell_indeterminate_dispatch_keeps_pending_and_reads_only_original() {
    let (profile, definition, request, state) = fixture();
    let source = projected(&profile.stem, 0x3f80_0000);
    let bound = checked(profile.bind(&source, &request, &state));
    let journal = Journal::new();
    let mut owner = journal.open(&definition, &request);
    let mut control = Control { fail: true, ..Control::default() };
    assert_eq!(bound.execute(&definition, &mut owner, &mut control, clock()),
        Err(CellExecutionError::Backend(NeuronModelError::Indeterminate)));
    let pending = checked(owner.pending_inference(&request.scope)).expect("durable pending");
    assert_eq!(pending.host_queue_age_micros, Some(3));
    assert_eq!(pending.model_request.feature_vector_q24, bound.feature_vector_q24());
    assert_eq!(bound.execute(&definition, &mut owner, &mut control, || 20), Err(CellExecutionError::InferencePending));
    assert_eq!(control.calls, 1);
    let mut changed = state.clone();
    changed.generated_prefix = Some(vec![0]);
    let different = checked(profile.bind(&source, &request, &changed));
    assert!(matches!(different.recover(&definition, &owner, &mut control, 20), Err(CellExecutionError::OperationConflict)));
    assert_eq!(control.reads, 0);
    drop(owner);
    let mut reopened = journal.open(&definition, &request);
    assert_eq!(checked(reopened.pending_inference(&request.scope)), Some(pending));
    let inferred = checked(bound.recover(&definition, &reopened, &mut control, 120));
    let proposal = checked(decide_cell(inferred, 121));
    let receipt = checked(commit_cell_step(&mut reopened, proposal, 122));
    assert_eq!((control.calls, control.reads), (1, 1));
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert_eq!((receipt.cost.model_latency_micros, receipt.cost.queue_age_micros), (20, 6));
}

#[test]
fn f32_cell_bytes_and_wide_clock_values_are_real_features_not_only_digests() {
    let (profile, _, mut request, state) = fixture();
    let source = projected(&profile.stem, 0);
    let variants: Vec<_> = [None, Some(vec![]), Some(vec![0])].into_iter().map(|context| {
        let mut changed = state.clone();
        changed.context = context;
        checked(profile.bind(&source, &request, &changed))
    }).collect();
    assert_eq!(variants.iter().map(|x| x.feature_vector_q24().to_vec()).collect::<BTreeSet<_>>().len(), 3);
    assert_eq!(variants.iter().map(|x| x.step_input().observation.clone()).collect::<BTreeSet<_>>().len(), 3);
    request.monotonic_micros = 0x0102_0304_0506_0708;
    request.deadline_micros = request.monotonic_micros + 90;
    let wide = checked(profile.bind(&source, &request, &state));
    assert_eq!(&wide.feature_vector_q24()[20..23], &[0x0102, 0x030405, 0x060708]);
    let negative_zero = projected(&profile.stem, 0x8000_0000);
    let other = checked(profile.bind(&negative_zero, &request, &state));
    assert_eq!(other.feature_vector_q24(), wide.feature_vector_q24());
    assert_ne!(other.step_input().observation, wide.step_input().observation);
}

#[test]
fn f32_cell_deadline_mask_and_byte_limits_reject_without_discarding_input() {
    let (profile, _, request, state) = fixture();
    let source = projected(&profile.stem, 0);
    let mut changed = state.clone();
    changed.remaining_micros = 89;
    assert_eq!(profile.bind(&source, &request, &changed), Err(CellExecutionError::InvalidInput));
    for deadline in [9, 10] {
        let mut invalid = request.clone();
        invalid.deadline_micros = deadline;
        assert_eq!(profile.bind(&source, &invalid, &state), Err(CellExecutionError::DeadlineExceeded));
    }
    let mut invalid = request.clone();
    invalid.candidates.swap(0, 1);
    assert_eq!(profile.bind(&source, &invalid, &state), Err(CellExecutionError::IncompleteCandidates));
    invalid = request.clone();
    invalid.observation = b"existing input must not disappear".to_vec();
    let original = invalid.clone();
    assert_eq!(profile.bind(&source, &invalid, &state), Err(CellExecutionError::EncodingMismatch));
    assert_eq!(invalid, original);
    changed = state.clone();
    changed.generated_prefix = Some(vec![0; 6]);
    assert_eq!(profile.bind(&source, &request, &changed), Err(CellExecutionError::CapacityExceeded));
    let ids: Vec<_> = request.candidates.iter().map(|x| x.candidate_id.clone()).collect();
    let maximum = checked(F32WordCellProfileV1::new(profile.stem.clone(), [1422, 0, 0], ids.clone()));
    assert_eq!(maximum.feature_width(), 512);
    assert_eq!(F32WordCellProfileV1::new(profile.stem.clone(), [1423, 0, 0], ids),
        Err(CellExecutionError::CapacityExceeded));
    assert_eq!(F32WordCellProfileV1::new(profile.stem.clone(), [0; 3], vec![id("a"), id("a")]),
        Err(CellExecutionError::InvalidDefinition));
}

#[test]
fn f32_cell_old_layout_and_changed_owner_frontier_never_dispatch() {
    let (profile, definition, request, state) = fixture();
    let source = projected(&profile.stem, 0);
    let bound = checked(profile.bind(&source, &request, &state));
    let journal = Journal::new();
    let mut owner = journal.open(&definition, &request);
    let mut control = Control::default();
    for width in [16, 20] {
        let mut old = definition.clone();
        old.runtime.input_feature_dimension = width;
        assert_eq!(bound.execute(&old, &mut owner, &mut control, || 10), Err(CellExecutionError::IncompatibleBundle));
    }
    let mut old = definition.clone();
    old.runtime.encoder_digest = source.profile().digest();
    assert_eq!(bound.execute(&old, &mut owner, &mut control, || 10), Err(CellExecutionError::IncompatibleBundle));
    let mut stale = request.clone();
    stale.source_frontier = d("different frontier");
    let mismatched = checked(profile.bind(&source, &stale, &state));
    assert_eq!(mismatched.execute(&definition, &mut owner, &mut control, || 10), Err(CellExecutionError::StaleSource));
    assert_eq!(control.calls, 0);
    assert_eq!(checked(owner.pending_inference(&request.scope)), None);
}
