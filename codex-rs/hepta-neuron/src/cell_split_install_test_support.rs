//! Literal control-port fixtures; these are not qualified production artifacts.

use super::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;

pub(super) const Q: i64 = 1 << 24;

pub(super) fn catalog() -> Vec<CellJournalPartitionV1> {
    ["parent", "left", "right", "spectator"]
        .iter()
        .enumerate()
        .map(|(index, name)| {
            let mut definition = definition();
            definition.cell_id = id(name);
            definition.bundle_digest = d(&format!("{name}-bundle"));
            definition.native.model_digest = d(&format!("{name}-head"));
            definition.native.width = if index == 0 { 10 } else { 5 };
            definition.native.top_k = if index == 0 { 2 } else { 1 };
            definition.native.generation = checked(Generation::new(if index == 1 || index == 2 {
                2
            } else {
                1
            }));
            definition.runtime.config_id = id(&format!("{name}-config"));
            definition.runtime.generation = definition.native.generation;
            definition.runtime.head_digest = definition.native.model_digest;
            definition.runtime.state_width = definition.native.width;
            definition.runtime.native_config_digest = checked(definition.native.digest());
            definition.runtime.calibration.generation = definition.native.generation;
            let mut scope = scope("split-run");
            scope.cell_id = definition.cell_id.clone();
            CellJournalPartitionV1 {
                scope,
                definition,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

pub(super) fn descriptor(specs: &[CellJournalPartitionV1]) -> SparseSplitDescriptorV1 {
    SparseSplitDescriptorV1 {
        parent_scope: specs[0].scope.clone(),
        child_scopes: [specs[1].scope.clone(), specs[2].scope.clone()],
        partition: checked(CellStateSplitPlanV1::shared_partition(
            specs[0].scope.cell_id.clone(),
            vec![
                specs[1].scope.cell_id.clone(),
                specs[2].scope.cell_id.clone(),
            ],
            vec![specs[1].scope.digest(), specs[2].scope.digest()],
            specs[0].definition.native.generation,
            specs[1].definition.native.generation,
            vec![(0..5).collect(), (5..10).collect()],
        )),
        proposal_subject_digest: d("fixture-split-subject"),
    }
}

pub(super) fn open(fixture: &Fixture) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    let specs = catalog();
    checked(CellOwnerJournalV1::open_sparse_split_profile(
        fixture.file("journal"),
        fixture.witness(),
        specs.clone(),
        descriptor(&specs),
        /*max_records*/ 64,
    ))
}

pub(super) fn request(
    spec: &CellJournalPartitionV1,
    operation: &str,
    time: u64,
) -> CellStepInputV1 {
    let mut request = input("split-run");
    request.scope = spec.scope.clone();
    request.operation_id = id(operation);
    request.monotonic_micros = time;
    request.deadline_micros = time + 100;
    request
}

pub(super) fn split_request(parent: &CellDecisionReceiptV1) -> SparseSplitRequestV1 {
    SparseSplitRequestV1 {
        operation_id: id("split-install"),
        descriptor_digest: checked(descriptor(&catalog()).digest()),
        parent_operation_id: parent.operation_id.clone(),
        parent_semantic_request_digest: parent.semantic_request_digest,
    }
}

#[derive(Default)]
pub(super) struct Control {
    pub(super) calls: usize,
    pub(super) reads: usize,
    pub(super) unknown: bool,
    pub(super) concentrated: bool,
    receipt: Option<NeuronFeatureReceiptV1>,
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        let mut drive = vec![0; request.expected_output_width];
        drive[0] = Q;
        if request.expected_output_width == 10 {
            drive[if self.concentrated { 1 } else { 5 }] = Q / 2;
        }
        let receipt = checked(build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: drive,
                prediction_q24: vec![0; request.expected_output_width],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ));
        self.receipt = Some(receipt.clone());
        if self.unknown {
            Err(NeuronModelError::Indeterminate)
        } else {
            Ok(receipt)
        }
    }
}

impl CellInferenceReadbackPortV1 for Control {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        Ok(self.receipt.clone())
    }
}

pub(super) fn step<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    spec: &CellJournalPartitionV1,
    input: CellStepInputV1,
    control: &mut Control,
) -> Result<CellDecisionReceiptV1, CellExecutionError> {
    let now = input.monotonic_micros;
    let prepared = match enter_cell_step(&spec.definition, journal, &Encoder, input, now)? {
        CellStepEntryV1::Ready(prepared) => *prepared,
        CellStepEntryV1::Replayed(receipt) => return Ok(*receipt),
    };
    let mut clock = || now + 1;
    let inferred = infer_cell_with_clock(prepared, journal, control, &mut clock)?;
    let proposal = decide_cell(inferred, now + 2)?;
    commit_cell_step(journal, proposal, now + 3)
}
