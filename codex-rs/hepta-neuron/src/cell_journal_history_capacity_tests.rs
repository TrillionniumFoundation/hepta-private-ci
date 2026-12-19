use super::*;
use codex_hepta_infer_core::*;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

struct WideEncoder;

impl CellInputEncoderV1 for WideEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: (0..512).map(|value| value * 1024).collect(),
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct WideModel;

impl NeuronInferenceControlPort for WideModel {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        Ok(checked(build_neuron_feature_receipt_v1(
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
                drive_q24: vec![Q; request.expected_output_width],
                prediction_q24: vec![0; request.expected_output_width],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )))
    }
}

#[test]
fn real_wide_history_exceeds_material_budget_without_poisoning_the_owner() {
    let fixture = Fixture::new();
    let mut definition = definition();
    definition.native.width = 256;
    definition.native.top_k = 16;
    definition.runtime.state_width = 256;
    definition.runtime.input_feature_dimension = 512;
    definition.runtime.native_config_digest = checked(definition.native.digest());
    definition.runtime.resource_envelope.checkpoint_bytes = 65536;
    definition.max_resident_bytes = 131072;
    definition.candidates = (0..256)
        .map(|index| CellCandidateV1 {
            candidate_id: checked(StableId::new(format!(
                "{index:03}{}",
                "a".repeat(/*n*/ 125)
            ))),
            activation_index: index,
            kind: if index == 255 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    let witness = checked(FileAnchorWitnessStore::open(
        fixture.file("witness"),
        JournalScope {
            scope_digest: d("wide-journal"),
            objective_digest: d("wide-owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 256,
    ));
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope("run1"),
            definition: definition.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 256,
    ));
    let mut queries = Vec::new();
    let mut expected = Vec::new();
    let mut expected_admissions = Vec::new();
    let mut pending = None;
    for index in 0..=24 {
        let now = 10 + index * 10;
        let mut request = input("run1");
        request.operation_id = checked(StableId::new(format!("wide-{index}")));
        request.monotonic_micros = now;
        request.deadline_micros = now + 1000;
        request.candidates = definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect();
        let prepared = checked(prepare_cell_step(
            &definition,
            &journal,
            &WideEncoder,
            request,
            now,
        ));
        let inferred = checked(infer_cell(prepared, &mut journal, &mut WideModel, now + 1));
        let admission_at_commit = checked(
            checked(journal.pending_inference(&scope("run1"))).ok_or("wide admission"),
        );
        let proposed = checked(decide_cell(inferred, now + 2));
        if index == 24 {
            pending = Some(proposed);
            break;
        }
        let receipt = checked(commit_cell_step(&mut journal, proposed, now + 3));
        let (query, state) = capture(&journal, &receipt);
        queries.push(query);
        expected_admissions.push(CellHistoricalAdmissionV1 {
            checkpoint: state.clone(),
            admission_at_commit,
        });
        expected.push(state);
    }
    checked(journal.file.seek(SeekFrom::Start(13)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.file.stream_position()),
    );
    assert_eq!(
        checked(journal.witnessed_history(&queries[..8])).checkpoints,
        expected[..8]
    );
    assert_eq!(
        checked(journal.witnessed_admission_history(&queries[..8])).admissions,
        expected_admissions[..8]
    );
    // The original commit/checkpoint export fits, but adding original features
    // and before-state material must reject this same set of real operations.
    assert_eq!(
        checked(journal.witnessed_history(&queries[..18])).checkpoints,
        expected[..18]
    );
    assert_eq!(
        journal.witnessed_admission_history(&queries[..18]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(
        journal.witnessed_history(&queries),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert!(journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.file.stream_position())
        ),
        before
    );
    checked(commit_cell_step(
        &mut journal,
        checked(pending.ok_or("pending")),
        /*now_micros*/ 253,
    ));
}
