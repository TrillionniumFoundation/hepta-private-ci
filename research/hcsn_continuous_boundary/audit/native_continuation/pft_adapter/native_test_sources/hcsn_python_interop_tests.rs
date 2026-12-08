fn hcsn_interop_binding() -> PftBoundaryBindingV1 {
    PftBoundaryBindingV1 {
        operation_id: id("hcsn-qvi-pft-qualification-20261208"),
        base_checkpoint_digest: "5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de"
            .parse()
            .fixture("digest"),
        batch_measure_digest: "7debccced3e0b4fbaaa3812b9f34ecfcaf0b563d3fca59e987b4344871612c35"
            .parse()
            .fixture("digest"),
        boundary_digest: "a1b6617a96956637423e697535652d1df100219c5b889de4004fb3807927209a"
            .parse()
            .fixture("digest"),
        dataset_digest: "5d628283d972dbfff5bac6059539c1e54688a4a55ec3cfa668205e55a1ddd491"
            .parse()
            .fixture("digest"),
        graph_digest: "838b69a2c3c9b3fe09b863653c58daec80050d90cebf5a40c036f2e6e7986e5a"
            .parse()
            .fixture("digest"),
        request_digest: "dcb5c3a1e501f2a4000eff2c9304d6ea625f0a03a9a44d27100179c1093a6dbb"
            .parse()
            .fixture("digest"),
        residual_metric_digest: "edc5f155d0aee983cd9d44877a8f75c6fab28baac1565fd216d32c84f5eb44d1"
            .parse()
            .fixture("digest"),
        runtime_tuple_digest: "1871066d888b048d435d88c40ca24f26d9c2e0168fc554237bf7dd1fce3f98b8"
            .parse()
            .fixture("digest"),
        training_code_digest: "d53141c6fa6566fe09f614a6e6628a7857bde5899c8bd3e234f96ca6d901bc53"
            .parse()
            .fixture("digest"),
        variable_layout_digest: "80a822b24b20c8eb3acedf090be56531c0f6eb65c34f009885be34dc1047b80f"
            .parse()
            .fixture("digest"),
        variable_metric_digest: "8a24527c892fdbd125909bfa828bd41f826b11df9f9c11abad8658ce83f243bf"
            .parse()
            .fixture("digest"),
        outer_step_budget: 9,
        logical_owners: 9,
        trainable_parameters: 166,
        target_generation: Generation::new(1).fixture("generation"),
    }
}
fn hcsn_interop_bytes(name: &str) -> Vec<u8> {
    std::fs::read(
        std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../interop")
            .join(name),
    )
    .fixture("interop bytes")
}
#[test]
fn hcsn_actual_compiler_wire_and_native_admission_content_checks() {
    let binding = hcsn_interop_binding();
    let bytes = hcsn_interop_bytes("handoff.bin");
    let payload = hcsn_interop_bytes("candidate.bin");
    let solver = hcsn_interop_bytes("solver_record.json");
    let linear = hcsn_interop_bytes("linear_check.json");
    let forward = hcsn_interop_bytes("forward_check.json");
    let receipt = hcsn_interop_bytes("worker_receipt.json");
    let outcome = decode_pft_boundary_handoff_v1(&binding.operation_id, &bytes)
        .fixture("actual Python output");
    assert_eq!(outcome.binding, binding);
    assert_eq!(outcome.terminal, PftBoundaryTerminalV1::Converged);
    assert_eq!(outcome.candidate_digest, Digest32::of_bytes(&payload));
    assert_eq!(outcome.solver_trace_digest, Digest32::of_bytes(&solver));
    assert_eq!(outcome.linear_check_digest, Digest32::of_bytes(&linear));
    assert_eq!(outcome.forward_check_digest, Digest32::of_bytes(&forward));
    assert_eq!(outcome.receipt_digest, Digest32::of_bytes(&receipt));
    assert_eq!(
        (
            outcome.accepted_outer_steps,
            outcome.attempted_linear_solves,
            outcome.participating_owners,
            outcome.accounted_parameters
        ),
        (1, 9, 9, 166)
    );
    assert_eq!(handoff(&outcome), bytes);
    let fixture = Fixture::new();
    let mut request = fixture.request.clone();
    request.operation_id = binding.operation_id.clone();
    request.payload = payload.clone();
    let m = &mut request.admission.validated_manifest.manifest;
    m.kind = ArtifactKind::Model;
    m.provenance_mode = ProvenanceModeV1::DatasetDerived;
    m.generation = binding.target_generation;
    m.training_code_digest = binding.training_code_digest;
    m.runtime_tuple_digest = binding.runtime_tuple_digest;
    m.source_dataset_digests = vec![binding.dataset_digest];
    m.bytes_digest = outcome.candidate_digest;
    m.encoded_size_bytes = payload.len() as u64;
    m.lineage_digests = vec![
        binding.request_digest,
        binding.graph_digest,
        binding.variable_metric_digest,
        binding.residual_metric_digest,
        binding.variable_layout_digest,
        binding.batch_measure_digest,
        binding.base_checkpoint_digest,
        binding.boundary_digest,
        outcome.solver_trace_digest,
        outcome.linear_check_digest,
        outcome.forward_check_digest,
        outcome.receipt_digest,
        Digest32::of_bytes(&bytes),
    ];
    let evidence = || PftBoundaryEvidenceV1 {
        solver_record: &solver,
        linear_check: &linear,
        forward_check: &forward,
        worker_receipt: &receipt,
    };
    // This uses a test fixture admission only. Its signatures were NOT reissued
    // for the scientific model. No production owner/publication is called.
    assert!(
        prepare_pft_boundary_publication_v1(&binding, &bytes, evidence(), request.clone()).is_ok()
    );
    let mut bad = request.clone();
    bad.payload.push(0);
    assert_eq!(
        prepare_pft_boundary_publication_v1(&binding, &bytes, evidence(), bad).err(),
        Some(PftBoundaryCandidateErrorV1::PayloadMismatch)
    );
    let mut bad = request.clone();
    bad.admission
        .validated_manifest
        .manifest
        .lineage_digests
        .pop();
    assert_eq!(
        prepare_pft_boundary_publication_v1(&binding, &bytes, evidence(), bad).err(),
        Some(PftBoundaryCandidateErrorV1::MissingLineage)
    );
    let mut bad_evidence = evidence();
    bad_evidence.linear_check = b"fake numerical check";
    assert_eq!(
        prepare_pft_boundary_publication_v1(&binding, &bytes, bad_evidence, request).err(),
        Some(PftBoundaryCandidateErrorV1::EvidenceMismatch)
    );
    println!(
        "HCSN_NATIVE_INTEROP actual_compiler_bytes=639 parameters=166 partitions=9 native_prepare_content_checks=true production_admission=false production_publication=false activation=false"
    );
}

#[test]
fn hcsn_native_identity_generation_and_endianness_bounds() {
    assert_eq!(
        Digest32::of_bytes(b"abc").to_string(),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
    for invalid in [
        "".to_string(),
        "a/b".to_string(),
        "神经元".to_string(),
        "x".repeat(129),
    ] {
        assert!(StableId::new(invalid).is_err());
    }
    assert!(StableId::new("x".repeat(128)).is_ok());
    assert!(Generation::new(0).is_err());
    assert_eq!(Generation::new(u64::MAX).fixture("maximum").get(), u64::MAX);
    assert!(Generation::new(u64::MAX).fixture("maximum").next().is_err());
    let binding = hcsn_interop_binding();
    let bytes = hcsn_interop_bytes("handoff.bin");
    let counts_at = bytes.len() - 64;
    for (index, value) in [
        (0, 0_u64),
        (2, u64::from(u32::MAX) + 1),
        (6, u64::from(u32::MAX) + 1),
    ] {
        let mut bad = bytes.clone();
        bad[counts_at + 8 * index..counts_at + 8 * (index + 1)]
            .copy_from_slice(&value.to_be_bytes());
        assert_eq!(
            decode_pft_boundary_handoff_v1(&binding.operation_id, &bad).err(),
            Some(PftBoundaryCandidateErrorV1::InvalidHandoff)
        );
    }
    let mut maximum = bytes.clone();
    maximum[counts_at..counts_at + 8].copy_from_slice(&u64::MAX.to_be_bytes());
    assert_eq!(
        decode_pft_boundary_handoff_v1(&binding.operation_id, &maximum)
            .fixture("u64 generation")
            .binding
            .target_generation
            .get(),
        u64::MAX
    );
    assert_eq!(
        decode_pft_boundary_handoff_v1(&id("wrong-operation"), &bytes).err(),
        Some(PftBoundaryCandidateErrorV1::RequestMismatch)
    );
    let mut unknown = bytes.clone();
    unknown[HANDOFF_MAGIC.len()] = 3;
    assert_eq!(
        decode_pft_boundary_handoff_v1(&binding.operation_id, &unknown).err(),
        Some(PftBoundaryCandidateErrorV1::InvalidHandoff)
    );
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert_eq!(
        decode_pft_boundary_handoff_v1(&binding.operation_id, &trailing).err(),
        Some(PftBoundaryCandidateErrorV1::InvalidHandoff)
    );
    println!(
        "HCSN_NATIVE_TYPES sha256=true stable_id_ascii_1_128=true generation_nonzero_u64=true counts_big_endian=true owners_u32=true"
    );
}

fn hcsn_actual_fixture() -> Fixture {
    let root = std::env::temp_dir().join(format!(
        "hepta-pft-boundary-publication-{}-{}",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    ));
    std::fs::create_dir(&root).fixture("create unique test dir");
    let binding = hcsn_interop_binding();
    let payload = hcsn_interop_bytes("candidate.bin");
    let shard_lineage: Vec<Digest32> = Vec::new();
    let outcome =
        decode_pft_boundary_handoff_v1(&binding.operation_id, &hcsn_interop_bytes("handoff.bin"))
            .fixture("actual compiler outcome");
    let scope = DatasetWithdrawalScopeV1 {
        authority_domain_id: id("test-authority"),
        registry_id: id("withdrawals"),
        scope_id: id("test-scope"),
    };
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope.clone());
    let key = SigningKey::from_bytes(&[19; 32]);
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("test-signer"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("artifacts"),
        withdrawal_scope_digest: scope.digest(),
        minimum_registry_generation: generation(),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("test-lease"),
        producer_id: id("worker"),
        registry_id: id("artifacts"),
        withdrawal_scope_digest: scope.digest(),
        signer_id: id("test-signer"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 1,
        expires_at: 1000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    let mut manifest = LearningArtifactManifestV2 {
        artifact_id: id("pft-boundary-candidate"),
        kind: ArtifactKind::Model,
        generation: generation(),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![binding.dataset_digest],
        lineage_digests: vec![
            binding.request_digest,
            binding.graph_digest,
            binding.variable_metric_digest,
            binding.residual_metric_digest,
            binding.variable_layout_digest,
            binding.batch_measure_digest,
            binding.boundary_digest,
            binding.base_checkpoint_digest,
            outcome.solver_trace_digest,
            outcome.linear_check_digest,
            outcome.forward_check_digest,
            outcome.receipt_digest,
            Digest32::of_bytes(&handoff(&outcome)),
        ],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: outcome.candidate_digest,
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: binding.training_code_digest,
        runtime_tuple_digest: binding.runtime_tuple_digest,
        device_profile_digest: Digest32::of_bytes(
            codex_hepta_neuron::hcsn_qvi::DEVICE_PROFILE.as_bytes(),
        ),
        objective_class_digest: Digest32::of_bytes(
            codex_hepta_neuron::hcsn_qvi::OBJECTIVE_PROFILE.as_bytes(),
        ),
        compatibility_digest: Digest32::of_bytes(
            codex_hepta_neuron::hcsn_qvi::COMPATIBILITY_PROFILE.as_bytes(),
        ),
        schema_profile_digest: Digest32::of_bytes(
            codex_hepta_neuron::hcsn_qvi::SCHEMA_PROFILE.as_bytes(),
        ),
        normalization_digest: Digest32::of_bytes(
            codex_hepta_neuron::hcsn_qvi::NORMALIZATION_PROFILE.as_bytes(),
        ),
        producer_id: id("worker"),
        created_at: 1,
        expires_at: 1000,
    };
    manifest.lineage_digests.extend(shard_lineage);
    let admission =
        admit_manifest_at_withdrawal_head_v3(&withdrawals, withdrawals.head_digest(), manifest, 10)
            .fixture("manifest admission");
    let host = LearningArtifactOwnerHost::open(&root, trust.clone(), lease.clone(), 10)
        .fixture("preview owner");
    let mut registry = ArtifactRegistry::new();
    let transaction = ArtifactPublicationTransactionV1::begin(
        binding.operation_id.clone(),
        admission.clone(),
        &withdrawals,
        &registry,
        Digest32::ZERO,
        10,
    )
    .fixture("preview transaction");
    host.stage_compatibility_registration(&transaction, &mut registry, 10)
        .fixture("preview registry");
    drop(host);
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: scope.digest(),
        binding: digest("storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("artifacts"),
            generation: generation(),
            head_digest: registry.snapshot().head_digest,
            predecessor_head_digest: Digest32::ZERO,
            authority_epoch: 1,
            signer_id: id("test-signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 10,
            expires_at: 1000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let request = LearningArtifactPublishRequestV1 {
        operation_id: binding.operation_id.clone(),
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: Digest32::ZERO,
        now: 10,
    };
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: root.clone(),
        trust,
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("storage"),
        now: 10,
    };
    Fixture {
        root,
        config,
        binding,
        outcome,
        request,
    }
}

#[test]
fn hcsn_actual_pft_owner_cold_decode_predict_and_reject_tampering() {
    use codex_hepta_neuron::hcsn_qvi;
    let fixture = hcsn_actual_fixture();
    let handoff_bytes = hcsn_interop_bytes("handoff.bin");
    let solver = hcsn_interop_bytes("solver_record.json");
    let linear = hcsn_interop_bytes("linear_check.json");
    let forward = hcsn_interop_bytes("forward_check.json");
    let worker = hcsn_interop_bytes("worker_receipt.json");
    let prepared = prepare_pft_boundary_publication_v1(
        &fixture.binding,
        &handoff_bytes,
        PftBoundaryEvidenceV1 {
            solver_record: &solver,
            linear_check: &linear,
            forward_check: &forward,
            worker_receipt: &worker,
        },
        fixture.request.clone(),
    )
    .fixture("scientific PFT content gate");
    assert_eq!(
        fixture.binding.runtime_tuple_digest,
        Digest32::of_bytes(hcsn_qvi::RUNTIME_PROFILE.as_bytes())
    );
    assert_eq!(fixture.request.payload.len(), hcsn_qvi::MODEL_BYTES);
    let mut owner =
        LearningArtifactOwnerService::open(fixture.config.clone()).fixture("actual owner");
    let receipt = prepared
        .publish(&mut owner)
        .fixture("test-signed owner publish");
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let artifact_id = fixture
        .request
        .admission
        .validated_manifest
        .manifest
        .artifact_id
        .clone();
    let manifest = owner
        .registry()
        .manifest(&artifact_id)
        .fixture("registered model")
        .clone();
    let cold = fixture.root.with_extension("hcsn-qvi-cold");
    std::fs::create_dir(&cold).fixture("separate cold files");
    let snapshot = cold.join("snapshot");
    let payload = cold.join("payload");
    write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot).fixture("snapshot path"),
        owner.registry(),
        fixture.config.storage_binding,
    )
    .fixture("signed-current snapshot copy");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&payload).fixture("payload path"),
        owner.registry(),
        &artifact_id,
        &fixture.request.payload,
    )
    .fixture("registered payload copy");
    drop(owner);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let mut reopened =
        LearningArtifactOwnerService::open(config).fixture("cold reopen signed owner");
    let current = reopened
        .current_registry_view(10)
        .fixture("fresh signed CURRENT");
    let spec = PinnedCandidateSpec {
        registry_receipt: current.receipt(),
        manifest,
    };
    let loaded = load_pinned_candidate(
        std::fs::File::open(&snapshot).fixture("independent snapshot fd"),
        std::fs::File::open(&payload).fixture("independent payload fd"),
        spec.clone(),
    )
    .fixture("pinned cold load");
    let model = hcsn_qvi::Model::decode(loaded.bytes()).fixture("HCSNQ001 typed decoder");
    let mut cache = RevalidatingCandidate::new(loaded);
    let data = hcsn_interop_bytes("prediction.bin");
    assert_eq!(&data[..8], b"HCSNPI01");
    let steps = u32::from_be_bytes(data[8..12].try_into().fixture("steps")) as usize;
    let mut offset = 12;
    let mut number = || {
        let value = f64::from_le_bytes(data[offset..offset + 8].try_into().fixture("f64"));
        offset += 8;
        value
    };
    let inputs: Vec<[f64; 5]> = (0..steps)
        .map(|_| std::array::from_fn(|_| number()))
        .collect();
    let expected: [f64; 10] = std::array::from_fn(|_| number());
    let actual = cache
        .with_current(current, |_| model.forward(&inputs, codex_hepta_neuron::hcsn_qvi::TraceMode::Omit))
        .fixture("fresh-current consumer")
        .fixture("native full law");
    let error = actual
        .logits
        .iter()
        .zip(expected)
        .map(|(a, b)| (a - b).abs())
        .fold(0.0_f64, f64::max);
    assert!(error < 2e-9);
    let mut changed = fixture.request.payload.clone();
    changed[198] ^= 1;
    std::fs::write(&payload, changed).fixture("mutate only owned cold file");
    assert!(
        load_pinned_candidate(
            std::fs::File::open(&snapshot).fixture("snapshot"),
            std::fs::File::open(&payload).fixture("tampered payload"),
            spec
        )
        .is_err()
    );
    assert!(reopened.current_registry_view(1001).is_err());
    let mut withdrawals = fixture.config.withdrawal_registry.clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("qvi-withdraw-after-publish"),
            dataset_digest: fixture.binding.dataset_digest,
            source_tombstone_digest: digest("qvi-tombstone"),
            authority_id: id("test-authority"),
            credential_chain_digest: digest("test-credentials"),
            signing_key_digest: digest("test-notice-key"),
            authority_epoch: 1,
            issued_at: 11,
        })
        .fixture("withdrawal");
    reopened
        .install_withdrawal_frontier(withdrawals)
        .fixture("current withdrawal frontier");
    assert!(
        reopened
            .withdrawal_registry()
            .admit_manifest(
                fixture
                    .request
                    .admission
                    .validated_manifest
                    .manifest
                    .clone(),
                12
            )
            .is_err()
    );
    std::fs::remove_dir_all(cold).fixture("cleanup owned cold files");
    println!(
        "HCSN_FULL_RESEARCH_CHAIN {{\"parameters\":166,\"model_bytes\":1526,\"real_pft_content_gate\":true,\"actual_owner_test_publication\":true,\"signed_current_cold_reopen\":true,\"typed_native_prediction\":true,\"logit_error\":{error},\"payload_tamper_rejected\":true,\"expired_current_rejected\":true,\"dataset_withdrawal_rejected\":true,\"production_admission\":false,\"activation\":false}}"
    );
}
