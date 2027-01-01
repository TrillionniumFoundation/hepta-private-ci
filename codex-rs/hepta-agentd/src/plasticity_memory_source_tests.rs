//! A real integer backend inside the original Sparse Cell owner/history chain.
//! Authored model, feature, NDU and admission inputs are synthetic. These methods
//! do not install a changed model or upgrade historical data into use authority.

use super::*;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;

const Q24: i64 = 1 << 24;

fn memory_bytes() -> Vec<u8> {
    let mut bytes = b"HMCELL3\0".to_vec();
    for value in [1_u16, 2, 1, 2] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes.extend_from_slice(&4_096_u32.to_le_bytes());
    bytes.extend_from_slice(&7_u32.to_le_bytes());
    for value in [4_096_i16, 0, 0, 4_096, 0, 0, 0] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

fn memory_definition() -> (CellDefinitionV1, Vec<u8>, Vec<u8>) {
    let bytes = memory_bytes();
    let artifact = MemoryCellArtifactV1::from_bytes(&bytes).expect("real HMCELL3 payload");
    let mut definition = cell_fixture::definition();
    let manifest = serde_json::to_vec(&serde_json::json!({
        "schema": "hepta.memory.native-model.v1",
        "model_id": definition.runtime.model_id.as_str(),
        "generation": definition.runtime.generation.get(),
        "weights_sha256": artifact.digest().to_string(),
        "encoder_sha256": definition.runtime.encoder_digest.to_string(),
        "preprocessor_sha256": definition.runtime.preprocessor_digest.to_string(),
        "source_set_sha256": d("authored-memory-source-fixture").to_string(),
        "input_dimension": artifact.input_dimension(),
        "hidden_width": artifact.hidden_width(),
        "output_bits": artifact.output_bits()
    }))
    .expect("frozen manifest");
    definition.native.model_digest = artifact.head_digest();
    definition.runtime.head_digest = artifact.head_digest();
    definition.runtime.weights_digest = artifact.digest();
    definition.runtime.model_manifest_digest = Digest32::of_bytes(&manifest);
    definition.runtime.quantization_digest = Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1);
    definition.runtime.native_config_digest = definition.native.digest().expect("Sparse profile");
    definition.bundle_digest = Digest32::of_parts(&[
        b"authored-memory-cell-bundle.v1",
        artifact.digest().as_array(),
        definition.runtime.model_manifest_digest.as_array(),
    ]);
    (definition, bytes, manifest)
}

fn control_request(definition: &CellDefinitionV1) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: id("memory-control-request"),
        generation: definition.runtime.generation,
        model_id: definition.runtime.model_id.clone(),
        encoder_digest: definition.runtime.encoder_digest,
        head_digest: definition.runtime.head_digest,
        weights_digest: definition.runtime.weights_digest,
        input_digest: d("memory-control-input"),
        feature_vector_q24: vec![Q24, Q24 / 2],
        expected_output_width: definition.runtime.state_width,
    }
}

#[test]
fn actual_memory_control_preserves_request_tuple_and_rejects_stale_model() {
    let (definition, bytes, manifest) = memory_definition();
    let mut control = MemoryCellModelPortV1::from_bytes(&bytes, &manifest, &definition.runtime)
        .expect("explicitly selected synthetic host fixture");
    let request = control_request(&definition);
    let receipt = control
        .execute_feature(&request)
        .expect("actual integer control execution");
    verify_neuron_feature_receipt_v1(&request, &receipt).expect("original control verifier");
    assert_eq!(receipt.drive_q24, vec![Q24, 0, 0, 0, 0]);
    assert_eq!(
        receipt.runtime_tuple.weights_digest,
        Digest32::of_bytes(&bytes)
    );
    assert!(!receipt.authority.grants_any());
    assert!(receipt.transient_allocation_bytes >= 2 * std::mem::size_of::<i64>() as u64);
    let mut stale = request.clone();
    stale.generation = stale.generation.next().expect("next generation");
    assert_eq!(
        control.execute_feature(&stale),
        Err(NeuronModelError::Rejected)
    );
    let mut substitute = request.clone();
    substitute.weights_digest = d("substitute-weights");
    assert_eq!(
        control.execute_feature(&substitute),
        Err(NeuronModelError::Rejected)
    );
    let mut invalid = request.clone();
    invalid.feature_vector_q24[0] = Q24 + 1;
    assert_eq!(
        control.execute_feature(&invalid),
        Err(NeuronModelError::Rejected)
    );
    let mut changed_bytes = bytes;
    changed_bytes[34] = 1;
    assert!(matches!(
        MemoryCellModelPortV1::from_bytes(&changed_bytes, &manifest, &definition.runtime),
        Err(MemoryCellModelError::BindingMismatch)
    ));
}

#[test]
fn actual_memory_cell_frame_enters_original_history_resolver_without_owner_conversion() {
    let (definition, bytes, manifest) = memory_definition();
    let witness = FileAnchorWitnessStore::open(
        tempfile().expect("independent witness"),
        JournalScope {
            scope_digest: d("cell-owner"),
            objective_digest: d("journal-owner"),
        },
        definition.runtime.generation,
        /*max_records*/ 64,
    )
    .expect("original Cell witness owner");
    let mut owner = CellOwnerJournalV1::open(
        tempfile().expect("original Cell journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: cell_fixture::scope("run1"),
            definition: definition.clone(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
    .expect("original Sparse Cell owner");
    let mut control = MemoryCellModelPortV1::from_bytes(&bytes, &manifest, &definition.runtime)
        .expect("real original payload");
    let input = cell_fixture::input("run1");
    let prepared = prepare_cell_step(
        &definition,
        &owner,
        &cell_fixture::Encoder,
        input,
        /*now_micros*/ 10,
    )
    .expect("original Cell prepare");
    let mut clock = [11_u64, 12].into_iter();
    let inferred = infer_cell_with_clock(prepared, &mut owner, &mut control, || {
        clock.next().expect("two original clock samples")
    })
    .expect("real model enters existing inference admission");
    let proposal = decide_cell(inferred, /*now_micros*/ 13).expect("original decision");
    let receipt = commit_cell_step(&mut owner, proposal, /*now_micros*/ 14)
        .expect("original Cell frame commit");
    let committed = owner
        .witnessed_checkpoint(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest,
        )
        .expect("original complete Cell receipt");
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: committed.shared_frame_anchor,
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    let original = owner
        .witnessed_plasticity_action(&query)
        .expect("typed original action");
    assert_eq!(original.weights_digest(), Digest32::of_bytes(&bytes));
    assert_eq!(original.generation(), definition.runtime.generation);
    assert!(
        original
            .eligibility()
            .eligibility_q24()
            .iter()
            .any(|value| *value != 0)
    );
    let owner = Arc::new(Mutex::new(owner));
    let (resolver, evidence_query) =
        super::resolver(&owner, &query, None).expect("same live owner captured");
    let observed = resolver
        .resolve(&evidence_query)
        .expect("same-owner original history");
    assert_eq!(observed.evidence_digest, original.eligibility_digest());
    assert_eq!(
        observed.selected_artifact_digest,
        Digest32::of_bytes(&bytes)
    );

    // A later real operation advances this same owner. The original action
    // remains bound to its original frame and the original model, not a new head.
    let mut later = cell_fixture::input("run1");
    later.operation_id = id("later-real-memory-action");
    later.monotonic_micros = 20;
    let mut guard = owner.lock().expect("same Cell owner");
    let prepared = prepare_cell_step(
        &definition,
        &*guard,
        &cell_fixture::Encoder,
        later,
        /*now_micros*/ 20,
    )
    .expect("later original model prepare");
    let mut clock = [21_u64, 22].into_iter();
    let inferred = infer_cell_with_clock(prepared, &mut *guard, &mut control, || {
        clock.next().expect("later original clock samples")
    })
    .expect("later real model");
    let proposal = decide_cell(inferred, /*now_micros*/ 23).expect("later decision");
    commit_cell_step(&mut *guard, proposal, /*now_micros*/ 24).expect("later real commit");
    let retained = guard
        .witnessed_plasticity_action(&query)
        .expect("original retained action");
    assert_eq!(
        retained.action_subject_digest(),
        original.action_subject_digest()
    );
    assert_eq!(retained.eligibility(), original.eligibility());
    assert_ne!(
        retained.observed_current_head(),
        original.observed_current_head()
    );
    drop(guard);
    let after = resolver
        .resolve(&evidence_query)
        .expect("same original source after later work");
    assert_eq!(after.evidence_digest, observed.evidence_digest);
    assert_ne!(
        after.owner_store_head_digest,
        observed.owner_store_head_digest
    );
}
