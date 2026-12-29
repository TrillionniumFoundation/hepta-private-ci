// Adapted from hepta-neuron's runtime fixture. The numeric calibration
// fields are worst-case sentinels outside their validity interval.
fn checked<T,E:std::fmt::Debug>(r:Result<T,E>)->T{r.expect("configuration")}
fn subject_hash()->Digest32{
    let name=subject();
    let s=name.as_str().as_bytes();
    Digest32::of_parts(&[b"hepta.neuron.subject-scope.v1",&(s.len() as u32).to_be_bytes(),s])
}
fn native_config(head:Digest32,generation:Generation) -> SparseConfig {
    SparseConfig {
        model_digest: head,
        normalization_digest: Digest32::of_bytes(b"normalization"),
        generation: generation,
        width: 8,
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
    }
}

fn runtime_config(native: &SparseConfig, weights:Digest32,encoder:Digest32,runtime:Digest32) -> NeuronRuntimeConfigV1 {
    NeuronRuntimeConfigV1 {
        config_id: checked(StableId::new("neuron.config.1")),
        generation: native.generation,
        model_id: checked(StableId::new("model.1")),
        model_manifest_digest: Digest32::of_parts(&[b"hcsn.v1.f32full",weights.as_array()]),
        encoder_digest: encoder,
        head_digest: native.model_digest,
        weights_digest: weights,
        tokenizer_digest: Digest32::of_bytes(b"panel.32.no-tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"panel.input.v1.Q24"),
        quantization_digest: Digest32::of_bytes(b"q24.rne.head.trunc"),
        runtime_digest: runtime,
        device_digest: Digest32::of_bytes(b"linux.x86_64.cpu.scalar"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 32,
        state_width: native.width,
        modulator_dimension: 4,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: Digest32::of_bytes(b"no-calibration.must-abstain"),
            ood_artifact_digest: Digest32::of_bytes(b"no-ood-data.must-abstain"),
            generation: native.generation,
            valid_from_sequence: 10_000,
            expires_after_sequence: 10_000,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1_000_000,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 30_000_000,
            p99_latency_micros: 180_000_000,
            transient_allocation_bytes: 8 << 30,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    }
}

fn subject() -> StableId {
    checked(StableId::new("subject.1"))
}

fn objective() -> Digest32 {
    Digest32::of_bytes(b"next.workflow.success.v1")
}

fn scope() -> JournalScope {
    JournalScope {
        scope_digest: subject_hash(),
        objective_digest: objective(),
    }
}

fn input(sequence: u64, checkpoint_digest: Digest32,feature_vector_q24:Vec<i64>,generation:u64) -> NeuronTickInputV1 {
    NeuronTickInputV1 {
        tick_id: checked(StableId::new(format!("tick.{sequence}"))),
        subject_id: subject(),
        logical_sequence: sequence,
        monotonic_time_micros: sequence * 1000,
        checkpoint_digest,
        input_feature_digest: canonical_feature_vector_digest_v1(&feature_vector_q24),
        feature_vector_q24,
        objective_digest: objective(),
        ndu_snapshot_digest: Digest32::of_bytes(b"offline.no-ndu-authority"),
        body_generation: Some(generation),
        modulator_digest: None,
    }
}
