//! Real Cell journals/Reader arithmetic; all admission/issuer selections remain
//! explicit fixtures. Reopening here is within one test process.
use super::*;
use crate::CellSequenceBridgeErrorV1;
use crate::CellSequenceDispatchV1;
use crate::CellSequenceReaderV1;
use crate::CellSequenceReadoutV1;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateMaskV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellDeferredPreparationV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellJournalPartitionV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::SparseConfig;

#[path = "cell_sequence_bridge_behavior_tests.rs"]
mod behavior;

#[path = "neuron_sequence_bridge_tests.rs"]
mod neuron_bridge;

#[path = "cell_sequence_head_bank_bridge_tests.rs"]
mod head_bank;

fn table(reader: &CellSequenceReaderV1<'_>) -> Vec<CellJournalPartitionV1> {
    ["cell", "other-cell"]
        .into_iter()
        .map(|cell| {
            let mut definition = definition(reader);
            definition.cell_id = id(cell);
            CellJournalPartitionV1 {
                scope: CellScopeV1 {
                    agent_id: id("agent"),
                    cell_id: id(cell),
                    run_id: id("run"),
                    principal_digest: d("fixture admitted subject"),
                },
                definition,
                source_frontier: d("source-frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn open_run(
    host: &Host,
    table: Vec<CellJournalPartitionV1>,
) -> issuer::Result<CellPopulationRunV1<FileAnchorWitnessStore>> {
    let file = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(host.root.path().join(name))
    };
    let witness = FileAnchorWitnessStore::open(
        file("cell-witness")?,
        JournalScope {
            scope_digest: d("fixture complete population"),
            objective_digest: d("fixture population owner"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 128,
    )?;
    Ok(CellPopulationRunV1::open(
        file("cell-journal")?,
        witness,
        table,
        /*max_records*/ 128,
    )?)
}

fn input(reader: &CellSequenceReaderV1<'_>, table: &[CellJournalPartitionV1]) -> CellStepInputV1 {
    CellStepInputV1 {
        operation_id: id("cell-operation"),
        scope: table[0].scope.clone(),
        source_frontier: table[0].source_frontier,
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: 10,
        deadline_micros: 1_000_000,
        observation: reader.observation_bytes(),
        candidates: table[0]
            .definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    }
}

fn ready(
    run: &CellPopulationRunV1<FileAnchorWitnessStore>,
    reader: &CellSequenceReaderV1<'_>,
    input: CellStepInputV1,
) -> issuer::Result<CellPreparedDispatchV1> {
    let CellDeferredPreparationV1::Ready(prepared) =
        run.prepare_deferred_step(reader, input, /*now_micros*/ 50)?
    else {
        return Err("expected fresh preparation".into());
    };
    Ok(*prepared)
}

fn bind_context(host: &mut Host, prepared: &CellPreparedDispatchV1) {
    host.context.request_id = prepared.feature_request().request_id;
    host.context.scope_digest = prepared.input().scope.digest();
    host.context.ndu_snapshot_digest = prepared.input().ndu_snapshot_digest;
}

#[test]
fn canonical_input_binds_all_fields_and_does_not_replace_admitted_features() -> issuer::Result<()> {
    let base = reader(unix_ms()? + 60_000);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let encode = |bytes: &[u8]| {
        reader.encode(&CellEncodingRequestV1 {
            scope: &input.scope,
            source_frontier: input.source_frontier,
            encoder_digest: d("encoder"),
            observation: bytes,
            checkpoint: None,
        })
    };
    assert_eq!(
        encode(&input.observation)?,
        CellEncodedInputV1 {
            encoder_digest: d("encoder"),
            feature_vector_q24: vec![Q, 0, 0, Q],
            consumed_bytes: input.observation.len(),
            truncated_bytes: 0,
        }
    );
    // Tag, full identity, expiry, dimensions, values, mask, x/y/time of both rows.
    for offset in [0, 8, 40, 48, 50, 52, 59, 84, 86, 88, 90, 98, 100, 102] {
        let mut changed = input.observation.clone();
        changed[offset] ^= 1;
        assert!(encode(&changed).is_err(), "accepted changed byte {offset}");
    }
    let mut trailing = input.observation.clone();
    trailing.push(0);
    assert!(encode(&trailing).is_err());
    assert!(encode(&input.observation[..input.observation.len() - 1]).is_err());
    assert!(
        CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
            d("other-frontier")
        )
        .is_err()
    );
    assert!(CellSequenceReadoutV1::new(/*width*/ 1, /*drive_index*/ 0).is_err());
    let other = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 6, /*drive_index*/ 1)?,
        d("source-frontier"),
    )?;
    assert_ne!(reader.head_digest(), other.head_digest());
    assert_ne!(reader.runtime(), other.runtime());
    Ok(())
}

fn definition(reader: &CellSequenceReaderV1<'_>) -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: reader.head_digest(),
        normalization_digest: d("normalizer"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        width: reader.output_width(),
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let selected = reader.runtime();
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("cell-bundle"),
        state_schema_digest: d("cell-state"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("cell-config"),
            generation: native.generation,
            model_id: selected.model_id.clone(),
            model_manifest_digest: selected.model_manifest_digest,
            encoder_digest: d("encoder"),
            head_digest: reader.head_digest(),
            weights_digest: selected.weights_digest,
            tokenizer_digest: selected.tokenizer_digest,
            preprocessor_digest: selected.preprocessor_digest,
            quantization_digest: selected.quantization_digest,
            runtime_digest: selected.runtime_digest,
            device_digest: selected.device_digest,
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native"),
            input_feature_dimension: 4,
            state_width: reader.output_width(),
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: d("fixture calibration"),
                ood_artifact_digest: d("fixture ood"),
                generation: native.generation,
                valid_from_sequence: 1,
                expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q,
                maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000,
                maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000,
                maximum_active_ppm: 300_000,
                maximum_projection_count: 8,
                measured_ece_ppm: 1000,
                maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1000,
                maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 500_000,
                p99_latency_micros: 1_000_000,
                transient_allocation_bytes: 1_000_000,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: [
            ("action", 0, CellCandidateKindV1::Action),
            ("slow", 1, CellCandidateKindV1::SlowPath),
            ("abstain", 4, CellCandidateKindV1::Abstain),
        ]
        .into_iter()
        .map(|(name, activation_index, kind)| CellCandidateV1 {
            candidate_id: id(name),
            activation_index,
            kind,
        })
        .collect(),
        max_input_bytes: 8192,
        max_queue_age_micros: 100_000,
        max_resident_bytes: 16 * 1024 * 1024 * 1024,
    }
}
