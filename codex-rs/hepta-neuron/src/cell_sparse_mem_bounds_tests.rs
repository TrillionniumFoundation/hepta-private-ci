//! Actual maximal closed shapes, not a fictional valid 128-KiB boundary.
use super::*;
use codex_hepta_infer_core::*;
use pretty_assertions::assert_eq;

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
                drive_q24: vec![1 << 24; 256],
                prediction_q24: vec![0; 256],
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
fn maximal_valid_width_policy_and_ids_capture_below_the_logical_material_cap() {
    let fixture = Fixture::new();
    let mut def = definition();
    def.cell_id = id(&"s".repeat(128));
    def.native.width = 256;
    def.native.top_k = 3;
    def.runtime.state_width = 256;
    def.runtime.native_config_digest = checked(def.native.digest());
    def.candidates = (0..256)
        .map(|index| CellCandidateV1 {
            candidate_id: id(&format!("a{index:03}{}", "x".repeat(124))),
            activation_index: index,
            kind: if index == 255 {
                CellCandidateKindV1::Abstain
            } else {
                CellCandidateKindV1::Action
            },
        })
        .collect();
    let sparse_scope = CellScopeV1 {
        agent_id: id(&"a".repeat(128)),
        cell_id: def.cell_id.clone(),
        run_id: id(&"r".repeat(128)),
        principal_digest: d("principal"),
    };
    let mut mem_def = mem_definition();
    mem_def.cell_id = id(&"m".repeat(128));
    let mem_scope = CellScopeV1 {
        cell_id: mem_def.cell_id.clone(),
        ..sparse_scope.clone()
    };
    let table = vec![
        CellJournalPartitionV2::Sparse(CellJournalPartitionV1 {
            scope: sparse_scope.clone(),
            definition: def.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }),
        CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
            scope: mem_scope.clone(),
            definition: mem_def,
            source_frontier: d("mem-frontier"),
            writer_epoch: 1,
        }),
    ];
    let mut journal = checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        fixture.witness(),
        table.clone(),
        /*max_records*/ 64,
    ));
    let input = CellStepInputV1 {
        operation_id: id(&"o".repeat(128)),
        scope: sparse_scope,
        source_frontier: d("frontier"),
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: 10,
        deadline_micros: 100,
        observation: b"input".to_vec(),
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let prepared = checked(prepare_cell_step(
        &def, &journal, &Encoder, input, /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut WideModel,
        /*now_micros*/ 11,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 12));
    let sparse = checked(commit_cell_step(
        &mut journal,
        proposed,
        /*now_micros*/ 13,
    ));
    let mem_input = CellMemStepInputV1 {
        operation_id: id(&"p".repeat(128)),
        snapshot: checked(journal.mem_snapshot(&mem_scope)),
        macro_sequence: 1,
        action: CellMemActionV1::Write(0),
    };
    let ready = super::prepared(&journal, mem_input);
    let admitted = checked(journal.admit_mem(ready));
    let proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    let mem = checked(journal.commit_mem(proposed));
    let query = plan(&journal, &sparse, &mem);
    assert!(!checked(query.identity_digest()).is_zero());
    let before = (
        journal_bytes(&mut journal),
        checked(fs::read(fixture.0.join("witness"))),
    );
    let readset = checked(journal.witnessed_sparse_mem_readset(&query));
    // All 274 counted IDs have 128 bytes, all seven vectors width 256.
    // The other 4,207 bytes are the declared fixed/prefix logical fields.
    assert_eq!(
        readset.logical_material_bytes(),
        274 * 128 + 7 * 256 * 8 + 4_207
    );
    assert_eq!(readset.sparse.receipt.policy.len(), 256);
    assert_eq!(readset.sparse.activation_q24().map(<[i64]>::len), Some(256));
    checked(journal.require_sparse_mem_readset_current(&query, &readset));
    drop(journal);
    let mut cold = checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        fixture.witness(),
        table,
        /*max_records*/ 64,
    ));
    assert_eq!(checked(cold.witnessed_sparse_mem_readset(&query)), readset);
    assert_eq!(
        (
            journal_bytes(&mut cold),
            checked(fs::read(fixture.0.join("witness")))
        ),
        before
    );
}

#[test]
fn public_material_with_out_of_domain_vectors_or_policy_is_refused_without_owner_changes() {
    let fixture = Fixture::new();
    let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
    let original = checked(journal.witnessed_sparse_mem_readset(&query));
    let before = image(&mut journal, &fixture);
    for kind in ["representation", "empty-policy", "oversize-policy"] {
        let mut invalid = original.clone();
        match kind {
            "representation" => Arc::make_mut(&mut invalid.sparse.receipt.representation)
                .drive_q24
                .resize(/*new_len*/ 257, /*value*/ 0),
            "empty-policy" => invalid.sparse.receipt.policy.clear(),
            "oversize-policy" => {
                invalid.sparse.receipt.policy = vec![invalid.sparse.receipt.policy[0].clone(); 2048]
            }
            _ => unreachable!(),
        }
        assert!(invalid.state_digest().is_err(), "{kind}");
        assert_eq!(
            journal.require_sparse_mem_readset_current(&query, &invalid),
            Err(CellExecutionError::CommitConflict)
        );
        assert_eq!(image(&mut journal, &fixture), before);
    }
}
