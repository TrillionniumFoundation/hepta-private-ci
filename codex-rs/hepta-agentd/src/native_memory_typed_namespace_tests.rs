//! Original typed receipt journal/recovery checks on the current owner.
use super::*;
use pretty_assertions::assert_eq;

impl codex_hepta_neuron::NeuronInferenceControlPort for FixtureModel {
    fn execute_feature(
        &mut self,
        request: &codex_hepta_infer_core::NeuronFeatureRequestV1,
    ) -> Result<codex_hepta_infer_core::NeuronFeatureReceiptV1, NeuronModelError> {
        use codex_hepta_infer_core::NeuronFeatureObservationV1;
        use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
        use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
        use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
        use codex_hepta_infer_core::build_neuron_feature_receipt_view_v1;
        let pins = &self.0.pins;
        build_neuron_feature_receipt_view_v1(
            &NeuronFeatureRequestViewV1::from(request),
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: parse_digest(&pins.manifest_sha256).unwrap(),
                weights_digest: parse_digest(&pins.weights_digest).unwrap(),
                tokenizer_digest: parse_digest(&pins.tokenizer_digest).unwrap(),
                preprocessor_digest: parse_digest(&pins.preprocessor_digest).unwrap(),
                quantization_digest: parse_digest(&pins.quantization_digest).unwrap(),
                runtime_digest: parse_digest(&pins.runtime_digest).unwrap(),
                device_digest: parse_digest(&pins.device_digest).unwrap(),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![1 << 23; request.expected_output_width],
                prediction_q24: vec![0; request.expected_output_width],
                observed_memory_bytes: 8,
                transient_allocation_bytes: 8,
                queue_age_micros: 0,
                latency_micros: 1,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

#[tokio::test]
async fn durable_shadow_namespace_rejects_source_and_profile_substitution_before_recovery() {
    let mut f = fixture().await;
    f.config.output_width = 5;
    let subject = StableId::new("subject:namespace-fixture").unwrap();
    let objective = Digest32::of_bytes(b"controlled objective fixture");
    let owner = f.writer.owner_agent_id().as_str();
    let (mut runtime, namespace) = open_runtime(
        files(
            f.temp.path(),
            NativeMemoryShadowStartV1::BootstrapTypedInference,
        ),
        profile(&f.config),
        &f.config,
        f.admission.binding(),
        owner,
        NativeMemoryJournalContext {
            subject: &subject,
            objective,
            binding: None,
        },
    )
    .unwrap();
    let features = query_features(&f.admission.query().key.question().unwrap()).unwrap();
    let input = NeuronTickInputV1 {
        tick_id: f.admission.query().request_id.clone(),
        subject_id: subject.clone(),
        logical_sequence: 1,
        monotonic_time_micros: 1,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&features),
        feature_vector_q24: features,
        objective_digest: objective,
        ndu_snapshot_digest: Digest32::of_bytes(b"controlled NDU fixture"),
        body_generation: None,
        modulator_digest: None,
    };
    runtime
        .tick_shadow(
            &mut codex_hepta_neuron::InferenceControlModelPort::new(&mut FixtureModel(
                f.config.clone(),
            )),
            input,
        )
        .unwrap();
    let expected = runtime.current_anchor().unwrap();
    drop(runtime);
    let journal_before = std::fs::read(f.temp.path().join("shadow-journal")).unwrap();
    let witness_before = std::fs::read(f.temp.path().join("shadow-witness")).unwrap();
    let mut source = f.admission.binding().clone();
    source.event_digest = Digest32::of_bytes(b"another source event");
    assert!(
        open_runtime(
            files(
                f.temp.path(),
                NativeMemoryShadowStartV1::RecoverTypedInference
            ),
            profile(&f.config),
            &f.config,
            &source,
            owner,
            NativeMemoryJournalContext {
                subject: &subject,
                objective,
                binding: None
            }
        )
        .is_err()
    );
    let mut changed = f.config.clone();
    changed.config_id = "config:another-registered-profile".to_string();
    assert!(
        open_runtime(
            files(
                f.temp.path(),
                NativeMemoryShadowStartV1::RecoverTypedInference
            ),
            profile(&changed),
            &changed,
            f.admission.binding(),
            owner,
            NativeMemoryJournalContext {
                subject: &subject,
                objective,
                binding: None
            }
        )
        .is_err()
    );
    assert_eq!(
        std::fs::read(f.temp.path().join("shadow-journal")).unwrap(),
        journal_before
    );
    assert_eq!(
        std::fs::read(f.temp.path().join("shadow-witness")).unwrap(),
        witness_before
    );
    let (recovered, restored_namespace) = open_runtime(
        files(
            f.temp.path(),
            NativeMemoryShadowStartV1::RecoverTypedInference,
        ),
        profile(&f.config),
        &f.config,
        f.admission.binding(),
        owner,
        NativeMemoryJournalContext {
            subject: &subject,
            objective,
            binding: None,
        },
    )
    .unwrap();
    assert_eq!(restored_namespace, namespace);
    assert_eq!(recovered.current_anchor().unwrap(), expected);
    drop(recovered);
    std::fs::remove_file(f.temp.path().join("shadow-witness")).unwrap();
    assert!(
        open_runtime(
            files(
                f.temp.path(),
                NativeMemoryShadowStartV1::RecoverTypedInference
            ),
            profile(&f.config),
            &f.config,
            f.admission.binding(),
            owner,
            NativeMemoryJournalContext {
                subject: &subject,
                objective,
                binding: None
            }
        )
        .is_err()
    );
    assert!(
        open_runtime(
            files(
                f.temp.path(),
                NativeMemoryShadowStartV1::BootstrapTypedInference
            ),
            profile(&f.config),
            &f.config,
            f.admission.binding(),
            owner,
            NativeMemoryJournalContext {
                subject: &subject,
                objective,
                binding: None
            }
        )
        .is_err()
    );
    assert_eq!(
        std::fs::read(f.temp.path().join("shadow-journal")).unwrap(),
        journal_before
    );
}

#[tokio::test]
async fn raw_and_typed_witnesses_reject_cross_encoding_recovery_without_changing_bytes() {
    let mut f = fixture().await;
    f.config.output_width = 5;
    let subject = StableId::new("subject:encoding-fixture").unwrap();
    let objective = Digest32::of_bytes(b"same encoding fixture objective");
    let binding = crate::NativeMemoryContextBindingV1::from_checked_owners(
        StableId::new("run:encoding-fixture").unwrap(),
        Digest32::of_bytes(b"checked objective owner"),
        Digest32::of_bytes(b"checked NDU owner"),
        Digest32::of_bytes(b"checked clock domain"),
    )
    .unwrap();
    for context_binding in [None, Some(&binding)] {
        for encoding in [
            NativeMemoryShadowEncodingV1::Raw,
            NativeMemoryShadowEncodingV1::TypedInference,
        ] {
            let root = tempfile::tempdir().unwrap();
            let start = match encoding {
                NativeMemoryShadowEncodingV1::Raw => NativeMemoryShadowStartV1::Bootstrap,
                NativeMemoryShadowEncodingV1::TypedInference => {
                    NativeMemoryShadowStartV1::BootstrapTypedInference
                }
            };
            let context = NativeMemoryJournalContext {
                subject: &subject,
                objective,
                binding: context_binding,
            };
            let (mut runtime, namespace) = open_runtime(
                files(root.path(), start),
                profile(&f.config),
                &f.config,
                f.admission.binding(),
                f.writer.owner_agent_id().as_str(),
                context,
            )
            .unwrap();
            let features = query_features(&f.admission.query().key.question().unwrap()).unwrap();
            let input = NeuronTickInputV1 {
                tick_id: f.admission.query().request_id.clone(),
                subject_id: subject.clone(),
                logical_sequence: 1,
                monotonic_time_micros: 1,
                checkpoint_digest: Digest32::ZERO,
                input_feature_digest: canonical_feature_vector_digest_v1(&features),
                feature_vector_q24: features,
                objective_digest: objective,
                ndu_snapshot_digest: Digest32::of_bytes(b"controlled NDU fixture"),
                body_generation: None,
                modulator_digest: None,
            };
            let mut model = FixtureModel(f.config.clone());
            let observation = match encoding {
                NativeMemoryShadowEncodingV1::Raw => runtime.tick_shadow(&mut model, input),
                NativeMemoryShadowEncodingV1::TypedInference => runtime.tick_shadow(
                    &mut codex_hepta_neuron::InferenceControlModelPort::new(&mut model),
                    input,
                ),
            }
            .unwrap();
            assert!(observation.abstain);
            assert!(!observation.authority.grants_any());
            let anchor = runtime.current_anchor().unwrap();
            drop(runtime);
            let journal_before = std::fs::read(root.path().join("shadow-journal")).unwrap();
            let witness_before = std::fs::read(root.path().join("shadow-witness")).unwrap();
            let wrong = match encoding {
                NativeMemoryShadowEncodingV1::Raw => [
                    NativeMemoryShadowStartV1::RecoverTypedInference,
                    NativeMemoryShadowStartV1::BootstrapTypedInference,
                ],
                NativeMemoryShadowEncodingV1::TypedInference => [
                    NativeMemoryShadowStartV1::Recover,
                    NativeMemoryShadowStartV1::Bootstrap,
                ],
            };
            for start in wrong {
                assert!(
                    open_runtime(
                        files(root.path(), start),
                        profile(&f.config),
                        &f.config,
                        f.admission.binding(),
                        f.writer.owner_agent_id().as_str(),
                        context,
                    )
                    .is_err()
                );
                assert_eq!(
                    std::fs::read(root.path().join("shadow-journal")).unwrap(),
                    journal_before
                );
                assert_eq!(
                    std::fs::read(root.path().join("shadow-witness")).unwrap(),
                    witness_before
                );
            }
            let start = match encoding {
                NativeMemoryShadowEncodingV1::Raw => NativeMemoryShadowStartV1::Recover,
                NativeMemoryShadowEncodingV1::TypedInference => {
                    NativeMemoryShadowStartV1::RecoverTypedInference
                }
            };
            let (recovered, recovered_namespace) = open_runtime(
                files(root.path(), start),
                profile(&f.config),
                &f.config,
                f.admission.binding(),
                f.writer.owner_agent_id().as_str(),
                context,
            )
            .unwrap();
            assert_eq!(recovered_namespace, namespace);
            assert_eq!(recovered.current_anchor().unwrap(), anchor);
        }
    }
}
