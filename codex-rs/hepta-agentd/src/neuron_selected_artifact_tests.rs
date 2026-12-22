    use super::*;
    use codex_hepta_neuron::JournalAnchor;
    use codex_hepta_neuron::JournalScope;
    use codex_hepta_neuron::NeuronCalibrationProfileV1;
    use codex_hepta_neuron::NeuronResourceEnvelopeV1;
    use codex_hepta_neuron::NeuronRuntimeConfigV1;
    use pretty_assertions::assert_eq;

    fn digest(name: &str) -> Digest32 {
        Digest32::of_bytes(name.as_bytes())
    }

    fn local() -> NeuronLocalCheckpointBindingV1 {
        let generation = Generation::new(/*value*/ 2).unwrap();
        let mut local = NeuronLocalCheckpointBindingV1 {
            config: NeuronRuntimeConfigV1 {
                config_id: StableId::new(/*value*/ "config").unwrap(),
                generation,
                model_id: StableId::new(/*value*/ "model").unwrap(),
                model_manifest_digest: digest(/*name*/ "model-manifest"),
                encoder_digest: digest(/*name*/ "encoder"),
                head_digest: digest(/*name*/ "head"),
                weights_digest: digest(/*name*/ "weights"),
                tokenizer_digest: digest(/*name*/ "tokenizer"),
                preprocessor_digest: digest(/*name*/ "preprocessor"),
                quantization_digest: digest(/*name*/ "quantization"),
                runtime_digest: digest(/*name*/ "runtime"),
                device_digest: digest(/*name*/ "device"),
                normalization_digest: digest(/*name*/ "normalization"),
                native_config_digest: digest(/*name*/ "native"),
                input_feature_dimension: 3,
                state_width: 5,
                modulator_dimension: 2,
                calibration: NeuronCalibrationProfileV1 {
                    calibration_artifact_digest: digest(/*name*/ "calibration"),
                    ood_artifact_digest: digest(/*name*/ "ood"),
                    generation,
                    valid_from_sequence: 1,
                    expires_after_sequence: 32,
                    zero_confidence_error_q24: 1,
                    maximum_in_domain_error_q24: 1,
                    minimum_confidence_ppm: 500_000,
                    maximum_ood_ppm: 500_000,
                    minimum_active_ppm: 100_000,
                    maximum_active_ppm: 300_000,
                    maximum_projection_count: 8,
                    measured_ece_ppm: 10_000,
                    maximum_ece_ppm: 50_000,
                    measured_false_acceptance_ppm: 5_000,
                    maximum_false_acceptance_ppm: 20_000,
                },
                resource_envelope: NeuronResourceEnvelopeV1 {
                    p95_latency_micros: 10_000,
                    p99_latency_micros: 20_000,
                    transient_allocation_bytes: 1024,
                    checkpoint_bytes: 1024,
                    write_amplification_ppm: 1_000_000,
                },
            },
            scope: JournalScope {
                scope_digest: digest(/*name*/ "scope"),
                objective_digest: digest(/*name*/ "objective"),
            },
            anchor: JournalAnchor {
                sequence: 1,
                checkpoint_digest: digest(/*name*/ "checkpoint"),
            },
            binding_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        local.binding_digest = local.computed_digest();
        local
    }

    fn descriptor(local: &NeuronLocalCheckpointBindingV1) -> NeuronSelectedModelDescriptorV1 {
        let config = &local.config;
        NeuronSelectedModelDescriptorV1 {
            schema: SCHEMA.to_owned(),
            model_id: config.model_id.to_string(),
            generation: config.generation.get(),
            scope_digest: local.scope.scope_digest.to_string(),
            objective_digest: local.scope.objective_digest.to_string(),
            model_manifest_digest: config.model_manifest_digest.to_string(),
            encoder_digest: config.encoder_digest.to_string(),
            head_digest: config.head_digest.to_string(),
            weights_digest: config.weights_digest.to_string(),
            tokenizer_digest: config.tokenizer_digest.to_string(),
            preprocessor_digest: config.preprocessor_digest.to_string(),
            quantization_digest: config.quantization_digest.to_string(),
            runtime_digest: config.runtime_digest.to_string(),
            device_digest: config.device_digest.to_string(),
            normalization_digest: config.normalization_digest.to_string(),
            native_config_digest: config.native_config_digest.to_string(),
        }
    }

    #[test]
    fn descriptor_is_small_canonical_and_exactly_binds_model_configuration() {
        let binding = local();
        let descriptor = descriptor(&binding);
        let bytes = serde_json::to_vec(&descriptor).unwrap();
        assert!(bytes.len() < MAX_DESCRIPTOR_BYTES as usize);
        let parsed = decode_descriptor(&bytes).unwrap();
        parsed.matches(&binding).unwrap();
        let mut changed = binding.clone();
        changed.config.weights_digest = digest(/*name*/ "wrong-weight");
        assert!(parsed.matches(&changed).is_err());
        let mut changed = binding.clone();
        changed.config.model_manifest_digest = digest(/*name*/ "wrong-model-manifest");
        assert!(parsed.matches(&changed).is_err());
        let mut changed = binding.clone();
        changed.scope.scope_digest = digest(/*name*/ "different-scope");
        assert!(parsed.matches(&changed).is_err());
        let mut changed = binding.clone();
        changed.config.generation = Generation::new(/*value*/ 3).unwrap();
        assert!(parsed.matches(&changed).is_err());
        let mut changed = binding;
        changed.config.tokenizer_digest = digest(/*name*/ "different-tokenizer");
        assert!(parsed.matches(&changed).is_err());
    }

    #[test]
    fn descriptor_rejects_noncanonical_unknown_duplicate_and_wrong_schema() {
        let local = local();
        let descriptor = descriptor(&local);
        let bytes = serde_json::to_vec(&descriptor).unwrap();
        let mut spaced = bytes.clone();
        spaced.push(/*value*/ b'\n');
        assert!(decode_descriptor(&spaced).is_err());
        let mut wrong = descriptor;
        wrong.schema = "unknown-v1".to_owned();
        assert!(decode_descriptor(&serde_json::to_vec(&wrong).unwrap()).is_err());
        let mut unknown = bytes.clone();
        unknown.pop();
        unknown.extend_from_slice(/*other*/ br#","unexpected":true}"#);
        assert!(decode_descriptor(&unknown).is_err());
        let mut duplicate = bytes;
        duplicate.pop();
        duplicate.extend_from_slice(/*other*/ br#","model_id":"different"}"#);
        assert!(decode_descriptor(&duplicate).is_err());
        assert!(decode_descriptor(&vec![b'x'; MAX_DESCRIPTOR_BYTES as usize + 1]).is_err());
    }

    #[test]
    fn candidate_diagnostic_rejects_authority_and_mutations() {
        let mut value = NeuronCandidateModelArtifactV1 {
            artifact_id: StableId::new(/*value*/ "candidate").unwrap(),
            artifact_generation: Generation::new(/*value*/ 2).unwrap(),
            descriptor_sha256: digest(/*name*/ "desc"),
            selection_digest: digest(/*name*/ "signature"),
            selection_trust_digest: digest(/*name*/ "trust"),
            current_registry_head_digest: digest(/*name*/ "current"),
            current_registry_witness_digest: digest(/*name*/ "witness"),
            local_checkpoint_binding_digest: digest(/*name*/ "local"),
            candidate_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        value.candidate_digest = value.computed_digest();
        assert!(value.validate_integrity());
        value.local_checkpoint_binding_digest = digest(/*name*/ "stale-checkpoint");
        assert!(!value.validate_integrity());
    }

    #[test]
    fn signed_current_model_descriptor_loads_real_pinned_artifact_and_refuses_drift() {
        use std::fs::File;

        use codex_hepta_learning_artifacts::ArtifactEvent;
        use codex_hepta_learning_artifacts::ArtifactManifest;
        use codex_hepta_learning_artifacts::ArtifactOwnerTrustV1;
        use codex_hepta_learning_artifacts::ArtifactRegistry;
        use codex_hepta_learning_artifacts::ArtifactSelectionTrustV1;
        use codex_hepta_learning_artifacts::CreateOnlyArtifactFile;
        use codex_hepta_learning_artifacts::TrustedArtifactSelectorV1;
        use codex_hepta_learning_artifacts::TrustedArtifactSignerV1;
        use codex_hepta_learning_artifacts::write_candidate_payload;
        use codex_hepta_learning_artifacts::write_registry_snapshot;
        use ed25519_dalek::Signer;
        use ed25519_dalek::SigningKey;

        use crate::cognitive_ranker::verified_fixture_current_view_with_window;

        fn id(text: &str) -> StableId {
            StableId::new(text).unwrap()
        }
        let local = local();
        let manifest_bytes = serde_json::to_vec(&descriptor(&local)).unwrap();
        let manifest = ArtifactManifest {
            artifact_id: id(/*text*/ "neuron-selected-model-descriptor"),
            kind: ArtifactKind::Model,
            generation: local.config.generation,
            predecessor_id: None,
            content_digest: Digest32::of_bytes(&manifest_bytes),
            objective_digest: local.scope.objective_digest,
            support_digest: digest(/*name*/ "approved-source-set"),
            producer_id: id(/*text*/ "independent-model-publisher"),
            compatibility_digest: digest(/*name*/ "neuron-selected-model-descriptor-v1"),
            encoded_size_bytes: manifest_bytes.len() as u64,
        };
        let mut registry = ArtifactRegistry::new();
        registry
            .append(ArtifactEvent::Register {
                event_id: id(/*text*/ "model-descriptor-register"),
                manifest: manifest.clone(),
            })
            .unwrap();
        let directory = tempfile::tempdir().unwrap();
        let payload = directory.path().join("selected-model-descriptor");
        let snapshot = directory.path().join("selected-model-registry");
        write_candidate_payload(
            CreateOnlyArtifactFile::create(&payload).unwrap(),
            &registry,
            &manifest.artifact_id,
            &manifest_bytes,
        )
        .unwrap();
        let registry_receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&snapshot).unwrap(),
            &registry,
            digest(/*name*/ "fixture-registry-binding"),
        )
        .unwrap();

        // Same independent CURRENT root identity as the existing Agentd test
        // fixture. The returned view is opaque and actually signature-verified.
        let registry_id = id(/*text*/ "agentd-current-fixture-registry");
        let withdrawal_scope = digest(/*name*/ "agentd-current-fixture-scope");
        let owner_key = SigningKey::from_bytes(&[23; 32]);
        let owner_signer = TrustedArtifactSignerV1 {
            signer_id: id(/*text*/ "agentd-current-fixture-signer"),
            verifying_key: owner_key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: 1,
            // Match the original CURRENT helper's installed owner trust; the
            // independent selector still expires at 80 below.
            expires_at: 4_102_444_800,
            revoked_at: None,
        };
        let owner_trust = ArtifactOwnerTrustV1 {
            registry_id: registry_id.clone(),
            withdrawal_scope_digest: withdrawal_scope,
            minimum_registry_generation: Generation::new(/*value*/ 1).unwrap(),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![owner_signer.clone()],
            head_signers: vec![owner_signer],
        };
        let selector_key = SigningKey::from_bytes(&[41; 32]);
        let selector = id(/*text*/ "independent-selector");
        let verifier = ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: registry_id.clone(),
                withdrawal_scope_digest: withdrawal_scope,
                minimum_authority_epoch: 4,
                selectors: vec![TrustedArtifactSelectorV1 {
                    selector_id: selector.clone(),
                    verifying_key: selector_key.verifying_key().to_bytes(),
                    minimum_authority_epoch: 4,
                    maximum_authority_epoch: 9,
                    valid_from: 10,
                    expires_at: 100,
                    revoked_at: None,
                }],
            },
            &owner_trust,
        )
        .unwrap();
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: id(/*text*/ "neuron-descriptor-selection"),
            artifact_id: manifest.artifact_id.clone(),
            registry_id,
            withdrawal_scope_digest: withdrawal_scope,
            registry_head_digest: current.receipt().head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: current.trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: None,
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            selector_id: selector,
            selector_credential_digest: digest(/*name*/ "selector-credential"),
            signing_key_digest: Digest32::of_bytes(&selector_key.verifying_key().to_bytes()),
            authority_epoch: 4,
            issued_at: 20,
            expires_at: 80,
            signature: [0; 64],
        };
        signed.signature = selector_key.sign(&signed.signing_bytes()).to_bytes();
        let receipt = verify_pinned_neuron_model_descriptor_v1(
            &local,
            &verifier,
            &signed,
            current,
            File::open(&snapshot).unwrap(),
            File::open(&payload).unwrap(),
            /*now*/ 30,
        )
        .unwrap();
        assert!(receipt.validate_integrity());
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.artifact_id, manifest.artifact_id);
        assert_eq!(
            receipt.local_checkpoint_binding_digest,
            local.binding_digest
        );

        // A diagnostic has no ambient lifetime. Revalidate with an entirely
        // fresh signed CURRENT owner read and the exact persisted files.
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        revalidate_pinned_neuron_model_descriptor_v1(
            &receipt,
            &local,
            &verifier,
            &signed,
            current,
            File::open(&snapshot).unwrap(),
            File::open(&payload).unwrap(),
            /*now*/ 31,
        )
        .unwrap();

        // Even a self-consistent, rehashed old diagnostic cannot silently
        // transplant itself onto a changed CURRENT artifact head.
        let mut rehashed_old = receipt.clone();
        rehashed_old.current_registry_head_digest = digest(/*name*/ "fabricated-old-head");
        rehashed_old.candidate_digest = rehashed_old.computed_digest();
        assert!(rehashed_old.validate_integrity());
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        assert!(
            revalidate_pinned_neuron_model_descriptor_v1(
                &rehashed_old,
                &local,
                &verifier,
                &signed,
                current,
                File::open(&snapshot).unwrap(),
                File::open(&payload).unwrap(),
                /*now*/ 31,
            )
            .is_err()
        );

        // A previously valid selection cannot survive the independent
        // selector's expiry, even if every old report hash is unchanged.
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        assert!(
            revalidate_pinned_neuron_model_descriptor_v1(
                &receipt,
                &local,
                &verifier,
                &signed,
                current,
                File::open(&snapshot).unwrap(),
                File::open(&payload).unwrap(),
                /*now*/ 81,
            )
            .is_err()
        );

        // A separately loaded model with the wrong weights cannot inherit the
        // descriptor's valid signature or registry witness.
        let mut wrong_local = local.clone();
        wrong_local.config.weights_digest = digest(/*name*/ "different-loaded-model");
        wrong_local.binding_digest = wrong_local.computed_digest();
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        assert!(
            verify_pinned_neuron_model_descriptor_v1(
                &wrong_local,
                &verifier,
                &signed,
                current,
                File::open(&snapshot).unwrap(),
                File::open(&payload).unwrap(),
                /*now*/ 30,
            )
            .is_err()
        );

        // Signing a different CURRENT head fails the independent registry
        // witness check even when the selector signature itself is valid.
        let mut drifted = signed.clone();
        drifted.registry_head_digest = digest(/*name*/ "not-the-current-registry");
        drifted.signature = selector_key.sign(&drifted.signing_bytes()).to_bytes();
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        assert!(
            verify_pinned_neuron_model_descriptor_v1(
                &local,
                &verifier,
                &drifted,
                current,
                File::open(&snapshot).unwrap(),
                File::open(&payload).unwrap(),
                /*now*/ 30,
            )
            .is_err()
        );

        // The actual pinned file bytes are checked, not only the digest in
        // the signed selection envelope.
        std::fs::write(&payload, /*contents*/ b"tampered").unwrap();
        let current = verified_fixture_current_view_with_window(
            File::open(&snapshot).unwrap(),
            registry_receipt,
            Digest32::ZERO,
            owner_key.clone(),
            /*now*/ 20,
            /*expires_at*/ 1000,
        )
        .unwrap();
        assert!(
            verify_pinned_neuron_model_descriptor_v1(
                &local,
                &verifier,
                &signed,
                current,
                File::open(&snapshot).unwrap(),
                File::open(&payload).unwrap(),
                /*now*/ 30,
            )
            .is_err()
        );
    }
