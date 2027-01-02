use super::*;
use pretty_assertions::assert_eq;
use std::io::Cursor;

#[cfg(unix)]
#[path = "owner_pending_retirement_pft_tests.rs"]
mod retirement_tests;

fn shards() -> Vec<PftParameterShardV1> {
    (0..2)
        .map(|owner| PftParameterShardV1 {
            spec: PftParameterShardSpecV1 {
                owner,
                parameters: 20,
                encoding: PftParameterEncodingV1::Float64LittleEndian,
                layout_digest: digest(&format!("owner-{owner}-layout")),
            },
            bytes_digest: Digest32::of_bytes(&[owner as u8; 160]),
        })
        .collect()
}

#[test]
fn complete_shards_publish_through_the_same_fenced_owner() {
    for missing in 0..=4 {
        let shards = shards();
        let fixture = Fixture::with_payload(|binding| {
            let lineage = shards
                .iter()
                .flat_map(|shard| [shard.bytes_digest, shard.spec.layout_digest])
                .enumerate()
                .filter_map(|(index, value)| (index != missing).then_some(value))
                .collect();
            (
                encode_pft_parameter_shards_v1(binding, &shards).fixture("manifest"),
                lineage,
            )
        });
        let mut data = [Cursor::new(vec![0; 160]), Cursor::new(vec![1; 160])];
        let mut readers: Vec<_> = data
            .iter_mut()
            .enumerate()
            .map(|(owner, reader)| PftParameterShardReaderV1 {
                owner: owner as u32,
                reader,
            })
            .collect();
        let layouts: Vec<_> = shards.iter().map(|shard| shard.spec.clone()).collect();
        let proof = verify_pft_parameter_shards_v1(
            &fixture.binding,
            &layouts,
            &fixture.request.payload,
            &mut readers,
        )
        .fixture("all shard bytes");
        let prepared = prepare_pft_sharded_boundary_publication_v1(
            &proof,
            &handoff(&fixture.outcome),
            evidence(),
            fixture.request.clone(),
        );
        if missing != 4 {
            assert_eq!(
                prepared.err(),
                Some(PftParameterShardErrorV1::MissingShardLineage)
            );
            continue;
        }
        let prepared = prepared.fixture("prepare manifest candidate");
        for change in 0..2 {
            let mut foreign = fixture.outcome.clone();
            if change == 0 {
                foreign.binding.operation_id = id("another-job");
            } else {
                foreign.binding.request_digest = digest("another-request");
            }
            assert_eq!(
                prepare_pft_sharded_boundary_publication_v1(
                    &proof,
                    &handoff(&foreign),
                    evidence(),
                    fixture.request.clone()
                )
                .err(),
                Some(PftParameterShardErrorV1::Boundary(
                    PftBoundaryCandidateErrorV1::RequestMismatch
                ))
            );
        }
        let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
        let payloads = full_payloads();
        let receipt = prepared
            .clone()
            .publish_with_shards(&mut owner, &proof, &payloads)
            .fixture("publish");
        assert_eq!(
            prepared
                .publish_with_shards(&mut owner, &proof, &payloads)
                .fixture("retry"),
            receipt
        );
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            owner.registry().state(&id("pft-boundary-candidate")),
            Some(ArtifactState::Candidate)
        );
        let mut replaced = fixture.request.clone();
        replaced.payload.push(0);
        assert_eq!(
            prepare_pft_sharded_boundary_publication_v1(
                &proof,
                &handoff(&fixture.outcome),
                evidence(),
                replaced
            )
            .err(),
            Some(PftParameterShardErrorV1::PayloadMismatch)
        );
    }
}

const ZERO: [u8; 160] = [0; 160];
const ONE: [u8; 160] = [1; 160];

fn full_payloads() -> [PftParameterShardPayloadV1<'static>; 2] {
    [
        PftParameterShardPayloadV1 {
            owner: 0,
            bytes: &ZERO,
        },
        PftParameterShardPayloadV1 {
            owner: 1,
            bytes: &ONE,
        },
    ]
}

fn full_fixture() -> (Fixture, VerifiedPftParameterShardsV1) {
    let shards = shards();
    let fixture = Fixture::with_payload(|binding| {
        (
            encode_pft_parameter_shards_v1(binding, &shards).fixture("manifest"),
            shards
                .iter()
                .flat_map(|shard| [shard.bytes_digest, shard.spec.layout_digest])
                .collect(),
        )
    });
    let proof = proof_for(&fixture.binding, &fixture.request.payload);
    (fixture, proof)
}

fn proof_for(binding: &PftBoundaryBindingV1, manifest: &[u8]) -> VerifiedPftParameterShardsV1 {
    let layouts: Vec<_> = shards().into_iter().map(|shard| shard.spec).collect();
    let mut cursors = [Cursor::new(ZERO), Cursor::new(ONE)];
    let mut readers: Vec<_> = cursors
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    verify_pft_parameter_shards_v1(binding, &layouts, manifest, &mut readers)
        .fixture("new complete proof")
}

fn contract_path(fixture: &Fixture) -> PathBuf {
    let operation = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
    fixture
        .root
        .join("transactions")
        .join(format!("{operation}.pft-contract-v1"))
}

fn sidecar_path(fixture: &Fixture) -> PathBuf {
    let digest = Digest32::of_bytes(&fixture.request.payload);
    let shard = shards().remove(0);
    fixture
        .root
        .join(format!("pft-shards-{digest}"))
        .join(format!("owner-0-{}.bin", shard.bytes_digest))
}

fn truncate_fixture_to_phase(fixture: &Fixture, phase: u32) {
    let operation = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
    for code in phase + 1..5 {
        std::fs::remove_file(
            fixture
                .root
                .join("transactions")
                .join(format!("{operation}-{code}.checkpoint")),
        )
        .fixture("fixture crash before later checkpoint");
    }
    for (first_phase, directory) in [
        (1, "payloads"),
        (2, "registries"),
        (3, "witnesses"),
        (3, "heads"),
    ] {
        if phase < first_phase {
            for entry in
                std::fs::read_dir(fixture.root.join(directory)).fixture("fixture directory")
            {
                std::fs::remove_file(entry.fixture("fixture entry").path())
                    .fixture("remove later immutable artifact");
            }
        }
    }
}

#[test]
fn owner_sharded_preflight_rejects_bad_signature_lease_bytes_and_generic_route_without_writes() {
    for failure in 0..4 {
        let (fixture, proof) = full_fixture();
        let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
        assert!(LearningArtifactOwnerService::open(fixture.config.clone()).is_err());
        let mut request = fixture.request.clone();
        let mut payloads = full_payloads();
        match failure {
            0 => request.signed_current_head.signature[0] ^= 1,
            1 => request.now = 1001,
            2 => payloads[0].bytes = &ONE,
            3 => {}
            _ => unreachable!(),
        }
        let result = if failure == 3 {
            owner.publish(request)
        } else {
            owner.publish_pft_shards(request, &proof, &payloads)
        };
        assert!(result.is_err());
        assert!(!contract_path(&fixture).exists());
        assert!(!sidecar_path(&fixture).exists());
        assert_eq!(
            std::fs::read_dir(fixture.root.join("transactions"))
                .fixture("transactions")
                .count(),
            0
        );
    }
}

#[test]
fn every_recovery_phase_requires_original_contract_and_complete_sidecars() {
    for phase in 0..5 {
        for legacy in [false, true] {
            let (fixture, proof) = full_fixture();
            let mut owner =
                LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
            let receipt = owner
                .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
                .fixture("initial ACK");
            drop(owner);
            truncate_fixture_to_phase(&fixture, phase);
            if legacy {
                // The unchanged V1 checkpoint bytes now have precisely the old
                // manifest-only layout: no new contract or complete sidecars.
                std::fs::remove_file(contract_path(&fixture)).fixture("legacy has no contract");
                std::fs::remove_dir_all(
                    sidecar_path(&fixture).parent().fixture("bundle directory"),
                )
                .fixture("legacy has no shard bytes");
            }
            let mut config = fixture.config.clone();
            if phase >= 3 {
                config.required_current_head = Some(fixture.request.signed_current_head.clone());
            }
            let mut reopened =
                LearningArtifactOwnerService::open(config).fixture("reopen exact phase");
            let result =
                reopened.publish_pft_shards(fixture.request.clone(), &proof, &full_payloads());
            if legacy {
                assert!(matches!(
                    result,
                    Err(LearningArtifactOwnerServiceError::Host(
                        ArtifactOwnerHostError::LegacyShardedCheckpoint
                    ))
                ));
                assert!(!contract_path(&fixture).exists());
                assert!(!sidecar_path(&fixture).exists());
            } else {
                assert_eq!(result.fixture("reconcile full sidecars"), receipt);
            }
        }
    }
}

#[test]
fn historical_sharded_ack_rechecks_disk_and_never_repairs_or_rebinds_it() {
    let (fixture, proof) = full_fixture();
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let receipt = owner
        .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
        .fixture("publish");
    let mut expired = fixture.request.clone();
    expired.now = 1001;
    owner.begin_shutdown();
    assert_eq!(
        owner
            .acknowledged_pft_publication_receipt(&expired, &proof)
            .fixture("read-only expired lookup"),
        Some(receipt)
    );
    assert!(owner.acknowledged_publication_receipt(&expired).is_err());
    let mut other = fixture.binding.clone();
    other.outer_step_budget += 1;
    let rebound = proof_for(&other, &fixture.request.payload);
    assert!(
        owner
            .acknowledged_pft_publication_receipt(&expired, &rebound)
            .is_err()
    );
    drop(owner);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen owner");
    let path = sidecar_path(&fixture);
    std::fs::write(&path, ONE).fixture("same-length storage corruption");
    assert!(
        reopened
            .acknowledged_pft_publication_receipt(&expired, &proof)
            .is_err()
    );
    assert!(
        reopened
            .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
            .is_err()
    );
    assert_eq!(std::fs::read(&path).fixture("not repaired"), ONE);
    std::fs::remove_file(&path).fixture("missing shard");
    assert!(
        reopened
            .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
            .is_err()
    );
    assert!(!path.exists());
}

#[test]
fn historical_sharded_ack_requires_stored_manifest_and_never_repairs_it() {
    let (fixture, proof) = full_fixture();
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let receipt = owner
        .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
        .fixture("publish");
    let mut expired = fixture.request.clone();
    expired.now = 1001;
    let manifest = &fixture.request.admission.validated_manifest.manifest;
    let path = fixture.root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    let mut corrupt = fixture.request.payload.clone();
    corrupt[0] ^= 1;
    std::fs::write(&path, &corrupt).fixture("same-length manifest corruption");
    assert!(
        owner
            .acknowledged_pft_publication_receipt(&expired, &proof)
            .is_err()
    );
    assert!(
        owner
            .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
            .is_err()
    );
    assert_eq!(
        std::fs::read(&path).fixture("corrupt manifest not repaired"),
        corrupt
    );
    std::fs::remove_file(&path).fixture("missing manifest");
    assert!(
        owner
            .acknowledged_pft_publication_receipt(&expired, &proof)
            .is_err()
    );
    assert!(
        owner
            .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
            .is_err()
    );
    assert!(!path.exists());
    // This explicit fixture restoration is not an owner repair path.
    std::fs::write(&path, &fixture.request.payload).fixture("restore fixture manifest");
    assert_eq!(
        owner
            .acknowledged_pft_publication_receipt(&expired, &proof)
            .fixture("complete artifact"),
        Some(receipt)
    );
}

#[test]
fn public_host_payload_and_ack_cannot_bypass_typed_guard_or_expired_lease() {
    let (fixture, proof) = full_fixture();
    let config = &fixture.config;
    let host = LearningArtifactOwnerHost::open(
        &fixture.root,
        config.trust.clone(),
        config.writer_lease.clone(),
        /*now*/ 10,
    )
    .fixture("host");
    let mut staged = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        fixture.request.operation_id.clone(),
        fixture.request.admission.clone(),
        &config.withdrawal_registry,
        &staged,
        Digest32::ZERO,
        /*now*/ 10,
    )
    .fixture("pure preview");
    host.stage_compatibility_registration(&preview, &mut staged, /*now*/ 10)
        .fixture("live lease preview");
    host.record_pft_contract(
        &preview,
        &fixture.request.payload,
        &proof,
        &full_payloads(),
        /*now*/ 10,
    )
    .fixture("private live contract");
    let mut transaction = host
        .begin_publication(
            fixture.request.operation_id.clone(),
            fixture.request.admission.clone(),
            &config.withdrawal_registry,
            &ArtifactRegistry::new(),
            Digest32::ZERO,
            /*now*/ 10,
        )
        .fixture("Prepared");
    let mut drifted = transaction.clone();
    let manifest = &fixture.request.admission.validated_manifest.manifest;
    drifted
        .record_payload_durable(manifest.bytes_digest, manifest.encoded_size_bytes)
        .fixture("memory-only phase drift");
    assert!(
        host.persist_pft_sidecars(
            &drifted,
            &fixture.request.payload,
            &proof,
            &full_payloads(),
            /*now*/ 10
        )
        .is_err()
    );
    assert!(!sidecar_path(&fixture).exists());
    let guard = host
        .persist_pft_sidecars(
            &transaction,
            &fixture.request.payload,
            &proof,
            &full_payloads(),
            /*now*/ 10,
        )
        .fixture("private live durability guard");
    assert!(matches!(
        host.ensure_payload_durable(
            &mut transaction,
            &staged,
            &fixture.request.payload,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    assert!(
        host.ensure_pft_payload_durable(
            &mut transaction,
            &staged,
            &fixture.request.payload,
            &guard,
            /*now*/ 1001
        )
        .is_err()
    );
    assert_eq!(transaction.phase(), ArtifactPublicationPhaseV1::Prepared);
    host.ensure_pft_payload_durable(
        &mut transaction,
        &staged,
        &fixture.request.payload,
        &guard,
        /*now*/ 10,
    )
    .fixture("guarded payload");
    assert!(matches!(
        host.ensure_registry_durable(
            &mut transaction,
            &staged,
            &config.withdrawal_registry,
            config.storage_binding,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    assert!(
        host.ensure_pft_registry_durable(
            &mut transaction,
            &staged,
            &config.withdrawal_registry,
            config.storage_binding,
            &guard,
            /*now*/ 1001
        )
        .is_err()
    );
    std::fs::write(sidecar_path(&fixture), ONE).fixture("corrupt shard before registry");
    assert!(
        host.ensure_pft_registry_durable(
            &mut transaction,
            &staged,
            &config.withdrawal_registry,
            config.storage_binding,
            &guard,
            /*now*/ 10
        )
        .is_err()
    );
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::PayloadDurable
    );
    assert_eq!(
        std::fs::read_dir(fixture.root.join("registries"))
            .fixture("registries")
            .count(),
        0
    );
    std::fs::write(sidecar_path(&fixture), ZERO).fixture("explicit fixture restoration");
    host.ensure_pft_registry_durable(
        &mut transaction,
        &staged,
        &config.withdrawal_registry,
        config.storage_binding,
        &guard,
        /*now*/ 10,
    )
    .fixture("registry");
    assert!(matches!(
        host.ensure_witness_durable(
            &mut transaction,
            &fixture.request.signed_current_head,
            &config.withdrawal_registry,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    assert!(
        host.ensure_pft_witness_durable(
            &mut transaction,
            &fixture.request.signed_current_head,
            &config.withdrawal_registry,
            &guard,
            /*now*/ 1001
        )
        .is_err()
    );
    std::fs::write(sidecar_path(&fixture), ONE).fixture("corrupt shard before witness");
    assert!(
        host.ensure_pft_witness_durable(
            &mut transaction,
            &fixture.request.signed_current_head,
            &config.withdrawal_registry,
            &guard,
            /*now*/ 10
        )
        .is_err()
    );
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert_eq!(
        host.discover_current_head(/*now*/ 10)
            .fixture("no premature current head"),
        None
    );
    assert_eq!(
        std::fs::read_dir(fixture.root.join("heads"))
            .fixture("heads")
            .count(),
        0
    );
    std::fs::write(sidecar_path(&fixture), ZERO).fixture("explicit fixture restoration");
    host.ensure_pft_witness_durable(
        &mut transaction,
        &fixture.request.signed_current_head,
        &config.withdrawal_registry,
        &guard,
        /*now*/ 10,
    )
    .fixture("witness");
    assert!(matches!(
        host.acknowledge(
            &mut transaction,
            &config.withdrawal_registry,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    assert!(
        host.acknowledge_pft(
            &mut transaction,
            &guard,
            &config.withdrawal_registry,
            /*now*/ 1001
        )
        .is_err()
    );
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::WitnessDurable
    );
    host.acknowledge_pft(
        &mut transaction,
        &guard,
        &config.withdrawal_registry,
        /*now*/ 10,
    )
    .fixture("guarded ACK");
}

#[test]
fn public_host_rejects_memory_only_phases_before_registry_witness_or_ack_writes() {
    let (fixture, _) = full_fixture();
    let config = &fixture.config;
    let host = LearningArtifactOwnerHost::open(
        &fixture.root,
        config.trust.clone(),
        config.writer_lease.clone(),
        /*now*/ 10,
    )
    .fixture("host");
    let mut transaction = host
        .begin_publication(
            fixture.request.operation_id.clone(),
            fixture.request.admission.clone(),
            &config.withdrawal_registry,
            &ArtifactRegistry::new(),
            Digest32::ZERO,
            /*now*/ 10,
        )
        .fixture("Prepared");
    let mut staged = ArtifactRegistry::new();
    host.stage_compatibility_registration(&transaction, &mut staged, /*now*/ 10)
        .fixture("stage");
    let manifest = &fixture.request.admission.validated_manifest.manifest;
    // An old manifest-only store and a pure, caller-advanced transaction must
    // not publish a real current head through the ordinary host methods.
    let path = fixture.root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    std::fs::write(path, &fixture.request.payload).fixture("legacy manifest fixture");
    transaction
        .record_payload_durable(manifest.bytes_digest, manifest.encoded_size_bytes)
        .fixture("memory-only payload phase");
    assert!(matches!(
        host.ensure_registry_durable(
            &mut transaction,
            &staged,
            &config.withdrawal_registry,
            config.storage_binding,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    let encoded = crate::storage::encode_snapshot(&staged, config.storage_binding)
        .fixture("pure registry encoding");
    let receipt = RegistrySnapshotReceipt {
        binding: config.storage_binding,
        head_digest: staged.snapshot().head_digest,
        file_digest: Digest32::of_bytes(&encoded),
        records: staged.records().len(),
        encoded_bytes: encoded.len(),
    };
    transaction
        .record_registry_durable(
            &staged,
            receipt,
            &config.withdrawal_registry,
            /*now*/ 10,
        )
        .fixture("memory-only registry phase");
    assert!(matches!(
        host.ensure_witness_durable(
            &mut transaction,
            &fixture.request.signed_current_head,
            &config.withdrawal_registry,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    let signed = &fixture.request.signed_current_head;
    let requirement = RegistryHeadRequirementV1 {
        registry_id: signed.witness.registry_id.clone(),
        minimum_generation: signed.witness.generation,
        expected_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: signed.witness.authority_epoch,
        now: 10,
    };
    let witness_digest = validate_registry_head_witness(&signed.witness, &requirement)
        .fixture("pure witness check")
        .witness_digest;
    let encoded = crate::storage::encode_head_witness(&signed.witness, signed.binding)
        .fixture("pure witness encoding");
    let receipt = RegistryHeadWitnessReceipt {
        binding: signed.binding,
        witness_digest,
        file_digest: Digest32::of_bytes(&encoded),
        encoded_bytes: encoded.len(),
    };
    transaction
        .record_witness_durable(
            &signed.witness,
            &requirement,
            receipt,
            &config.withdrawal_registry,
            /*now*/ 10,
        )
        .fixture("memory-only witness phase");
    assert!(matches!(
        host.acknowledge(
            &mut transaction,
            &config.withdrawal_registry,
            /*now*/ 10
        ),
        Err(ArtifactOwnerHostError::ShardedPayloadRequired)
    ));
    for directory in ["registries", "witnesses", "heads"] {
        assert_eq!(
            std::fs::read_dir(fixture.root.join(directory))
                .fixture("unwritten publication directory")
                .count(),
            0
        );
    }
    assert_eq!(
        host.discover_current_head(/*now*/ 10)
            .fixture("no current head"),
        None
    );
    assert_eq!(
        host.recover_publication(&fixture.request.operation_id)
            .fixture("recovery")
            .fixture("Prepared checkpoint")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::Prepared
    );
    assert!(!contract_path(&fixture).exists());
    assert!(!sidecar_path(&fixture).exists());
}

fn recheck_sharded_ack_in_fresh_process() -> (Fixture, PathBuf, u32, std::process::Output) {
    let (fixture, proof) = full_fixture();
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let receipt = owner
        .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
        .fixture("publish");
    drop(owner);
    let executable = std::env::current_exe().fixture("test binary");
    let child = std::process::Command::new(&executable)
        .args([
            "--exact",
            "pft_boundary_candidate::tests::shard_publication_tests::owner_sharded_cold_worker",
            "--nocapture",
        ])
        .env("HEPTA_PFT_OWNER_FIXTURE_ROOT", &fixture.root)
        .env(
            "HEPTA_PFT_OWNER_STATE_PIN",
            receipt.state_digest.to_string(),
        )
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .spawn()
        .fixture("new owner process");
    let child_pid = child.id();
    let output = child.wait_with_output().fixture("reap new owner process");
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(String::from_utf8_lossy(&output.stdout).contains("COLD_OWNER_ACK_RECHECKED"));
    (fixture, executable, child_pid, output)
}

#[test]
fn owner_sharded_ack_is_rechecked_in_a_fresh_process() {
    let (_fixture, executable, child_pid, output) = recheck_sharded_ack_in_fresh_process();
    crate::test_support::artifact_fixture_evidence::sharded_cold(&executable, child_pid, &output);
}

#[test]
fn owner_sharded_cold_worker() {
    if std::env::var_os("HEPTA_PFT_OWNER_FIXTURE_ROOT").is_none()
        && std::env::var_os("HEPTA_PFT_OWNER_STATE_PIN").is_none()
    {
        // Direct suite selection still executes the real cold process.
        // Only the named parent test writes its single completion record.
        let _ = recheck_sharded_ack_in_fresh_process();
        return;
    }
    let (fixture, proof) = full_fixture();
    let mut config = fixture.config.clone();
    config.root =
        PathBuf::from(std::env::var_os("HEPTA_PFT_OWNER_FIXTURE_ROOT").fixture("external root"));
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let expected: Digest32 = std::env::var("HEPTA_PFT_OWNER_STATE_PIN")
        .fixture("external state pin")
        .parse()
        .fixture("pin");
    let owner = LearningArtifactOwnerService::open(config).fixture("cold owner");
    let receipt = owner
        .acknowledged_pft_publication_receipt(&fixture.request, &proof)
        .fixture("cold exact lookup")
        .fixture("existing ACK");
    assert_eq!(receipt.state_digest, expected);
    println!("COLD_OWNER_ACK_RECHECKED");
}

#[test]
fn partial_sidecar_io_retains_prepared_and_fences_unrelated_operations() {
    let (fixture, proof) = full_fixture();
    let first = sidecar_path(&fixture);
    let bundle = first.parent().fixture("bundle");
    std::fs::create_dir(bundle).fixture("fault fixture bundle");
    let blocked = bundle.join(format!("owner-1-{}.bin", Digest32::of_bytes(&ONE)));
    std::fs::create_dir(&blocked).fixture("block second shard with non-file");
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    assert!(
        owner
            .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
            .is_err()
    );
    assert_eq!(
        owner.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    assert_eq!(owner.registry().state(&id("pft-boundary-candidate")), None);
    assert_eq!(
        std::fs::read(&first).fixture("durable partial progress"),
        ZERO
    );
    let mut other = fixture.request.clone();
    other.operation_id = id("unrelated-operation");
    assert!(
        matches!(owner.publish_pft_shards(other, &proof, &full_payloads()),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation)) if operation == fixture.request.operation_id)
    );
    // Explicit fixture repair of the external obstruction; the API never
    // deletes or overwrites a partial/corrupt sidecar automatically.
    std::fs::remove_dir(&blocked).fixture("remove fixture obstruction");
    owner
        .publish_pft_shards(fixture.request.clone(), &proof, &full_payloads())
        .fixture("exact recovery succeeds");
    assert_eq!(owner.recovery_required(), None);
}
