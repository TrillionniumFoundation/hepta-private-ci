//! Metadata-only qualification. Test keys sign a registry view, an artifact
//! selection and precisely that Selection observation. No training or use.
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::*;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const NOW: u64 = 40;

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(id) => id,
        Err(error) => panic!("invalid fixture id: {error}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn learning_trust(selector: &SigningKey) -> Result<ledger::ActivatedLearningTrustV1> {
    let key = SigningKey::from_bytes(&[41; 32]);
    let root = ledger::LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("learning-authority-domain"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 100,
        revoked_at: None,
    };
    let principal = ledger::AuthenticatedPrincipalV1 {
        principal_id: id("selector"),
        credential_chain_digest: digest("selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector.verifying_key().to_bytes()),
        scope_digest: root.scope_digest,
        authority_epoch: 1,
        authenticated_at: 2,
        expires_at: 100,
    };
    let trust = ledger::LearningEvidenceTrustV1 {
        scope_digest: root.scope_digest,
        objective_digest: digest("objective"),
        authority_epoch: 1,
        signers: vec![ledger::TrustedLearningSignerV1 {
            principal,
            controller_id: id("selector-controller"),
            verifying_key: selector.verifying_key().to_bytes(),
            roles: vec![ledger::LearningEvidenceRoleV1::Selector],
            revoked_at: None,
        }],
    };
    let mut distribution = ledger::SignedLearningTrustDistributionV1 {
        distribution: ledger::LearningTrustDistributionV1 {
            distribution_id: id("distribution"),
            generation: 1,
            effective_at: 3,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: 2,
        expires_at: 95,
        signature: [0; 64],
    };
    distribution.signature = key.sign(&distribution.signing_bytes()?).to_bytes();
    Ok(ledger::activate_learning_trust(
        &root,
        distribution,
        /*previous*/ None,
        NOW,
    )?)
}

struct Registry {
    current: art::VerifiedCurrentRegistryViewV1,
    policy: art::ArtifactSelectionVerifierV1,
    ticket: art::SignedArtifactSelectionV1,
}

struct RegistryPayload {
    content_digest: Digest32,
    encoded_size_bytes: u64,
    compatibility_digest: Digest32,
}

fn registry(dir: &Path, selector: &SigningKey) -> Result<Registry> {
    registry_with_payload(
        dir,
        selector,
        RegistryPayload {
            content_digest: digest("payload"),
            encoded_size_bytes: 7,
            compatibility_digest: digest("compatibility"),
        },
    )
}

fn registry_with_payload(
    dir: &Path,
    selector: &SigningKey,
    payload: RegistryPayload,
) -> Result<Registry> {
    let key = SigningKey::from_bytes(&[42; 32]);
    let signer = art::TrustedArtifactSignerV1 {
        signer_id: id("registry-owner"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 5,
        valid_from: 1,
        expires_at: 100,
        revoked_at: None,
    };
    let trust = art::ArtifactOwnerTrustV1 {
        registry_id: id("registry"),
        withdrawal_scope_digest: digest("withdrawal-scope"),
        minimum_registry_generation: Generation::new(/*value*/ 1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer.clone()],
    };
    let manifest = art::ArtifactManifest {
        artifact_id: id("retained"),
        kind: art::ArtifactKind::Model,
        generation: Generation::new(/*value*/ 1)?,
        predecessor_id: None,
        content_digest: payload.content_digest,
        objective_digest: digest("objective"),
        support_digest: digest("support"),
        producer_id: id("producer"),
        compatibility_digest: payload.compatibility_digest,
        encoded_size_bytes: payload.encoded_size_bytes,
    };
    let mut registry = art::ArtifactRegistry::new();
    registry.append(art::ArtifactEvent::Register {
        event_id: id("register"),
        manifest: manifest.clone(),
    })?;
    let file = dir.join("registry");
    let receipt = art::write_registry_snapshot(
        art::CreateOnlyArtifactFile::create(&file)?,
        &registry,
        digest("binding"),
    )?;
    let mut head = art::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        binding: receipt.binding,
        witness: art::RegistryHeadWitnessV1 {
            registry_id: trust.registry_id.clone(),
            generation: trust.minimum_registry_generation,
            head_digest: receipt.head_digest,
            predecessor_head_digest: trust.genesis_predecessor_head_digest,
            authority_epoch: 1,
            signer_id: signer.signer_id,
            signing_key_digest: Digest32::of_bytes(&signer.verifying_key),
            issued_at: 10,
            expires_at: 100,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    let current = art::ArtifactOwnerVerifierV1::new(trust.clone())?.verify_current_registry_view(
        File::open(file)?,
        receipt,
        &head,
        &art::RegistryHeadRequirementV1 {
            registry_id: trust.registry_id.clone(),
            minimum_generation: trust.minimum_registry_generation,
            expected_predecessor_head_digest: trust.genesis_predecessor_head_digest,
            minimum_authority_epoch: 1,
            now: NOW,
        },
    )?;
    let policy = art::ArtifactSelectionVerifierV1::new(
        art::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![art::TrustedArtifactSelectorV1 {
                selector_id: id("selector"),
                verifying_key: selector.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 5,
                valid_from: 10,
                expires_at: 100,
                revoked_at: None,
            }],
        },
        &trust,
    )?;
    let mut ticket = art::SignedArtifactSelectionV1 {
        selection_id: id("retention"),
        artifact_id: manifest.artifact_id,
        registry_id: trust.registry_id,
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        registry_head_digest: receipt.head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id,
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: id("selector"),
        selector_credential_digest: digest("selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: 20,
        expires_at: 80,
        signature: [0; 64],
    };
    ticket.signature = selector.sign(&ticket.signing_bytes()).to_bytes();
    Ok(Registry {
        current,
        policy,
        ticket,
    })
}

struct Saved {
    file: PathBuf,
    pin: art::LearningIterationSnapshotReceiptV1,
    scope: art::FrozenLearningScopeV2,
    attestation: ledger::SignedLearningEvidenceV1,
}

fn save(
    dir: &Path,
    registry: &Registry,
    trust: &ledger::ActivatedLearningTrustV1,
    selector: &SigningKey,
    operation: &str,
) -> Result<Saved> {
    save_for_principal(dir, registry, trust, selector, operation, id("principal"))
}

fn save_for_principal(
    dir: &Path,
    registry: &Registry,
    trust: &ledger::ActivatedLearningTrustV1,
    selector: &SigningKey,
    operation: &str,
    principal_id: StableId,
) -> Result<Saved> {
    use art::LearningIterationObservationV1 as Event;
    let ticket = &registry.ticket;
    let verified = registry.policy.verify(ticket, &registry.current, NOW)?;
    let bundle = art::CellCompatibilityBundleV1 {
        artifact_id: ticket.artifact_id.clone(),
        generation: ticket.artifact_generation,
        components: art::CellBundleComponentsV1 {
            base: digest("base"),
            organ_adapter: None,
            cell_adapter: None,
            heads: digest("heads"),
            composition: digest("composition"),
            encoder: digest("encoder"),
            tokenizer: digest("tokenizer"),
            normalizer: digest("normalizer"),
            calibration: digest("calibration"),
            numeric_profile: digest("numeric"),
            output_schema: digest("output"),
            state_schema: digest("state"),
            state_semantics: digest("semantics"),
        },
        training_lineage: None,
        rollback_predecessor: None,
    };
    let request = art::LearningIterationRequestV1 {
        operation_id: id(operation),
        principal_id,
        agent_id: id("agent"),
        cell_id: id("cell"),
        source_run_id: id("run"),
        completed_task_receipt: digest("task"),
        selected_artifact_digest: ticket.content_digest,
        evaluation_profile: digest("frozen-profile"),
        selected_bundle: bundle.clone(),
        envelope: art::IterationEnvelopeV1 {
            envelope_id: id("envelope"),
            base_commit: digest("commit"),
            base_tree: digest("tree"),
            objective_digest: ticket.objective_digest,
            grammar_digest: digest("grammar"),
            maximum_files: 1,
            maximum_diff_bytes: 128,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: 90,
        },
        budget: art::LearningIterationBudgetV1 {
            maximum_dataset_rows: 1,
            maximum_dataset_bytes: 16,
            maximum_training_steps: 1,
            maximum_training_milliseconds: 1,
            maximum_artifact_bytes: 16,
        },
    };
    let owners = art::LearningIterationOwnersV1 {
        evidence_trust_digest: trust.verifier().trust_digest(),
        experience: id("experience"),
        dataset: id("dataset"),
        trainer: id("trainer"),
        evaluator: id("evaluator"),
        proposal: id("proposal"),
        selector: ticket.selector_id.clone(),
        next_use_observer: id("observer"),
    };
    let scope = art::FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        art::LearningUpdateScopeV2::Cell,
        digest("rule"),
    )?;
    let mut c = art::LearningIterationCoordinatorV1::new(request, owners)?
        .with_frozen_scope(scope.clone())?;
    let mut candidate = bundle.clone();
    candidate.artifact_id = id("qualification-candidate");
    candidate.generation = bundle.generation.next()?;
    candidate.components.cell_adapter = Some(digest("cell-adapter"));
    candidate.training_lineage = Some(art::CellTrainingLineageV1 {
        source_bundle: bundle.digest()?,
        dataset: digest("dataset"),
        update_rule: digest("rule"),
        evaluation_profile: digest("frozen-profile"),
    });
    candidate.rollback_predecessor = Some(bundle.digest()?);
    let candidate_bundle = candidate.digest()?;
    let events = [
        Event::Experience {
            episode_digest: digest("episode"),
            completed_task_receipt: digest("task"),
        },
        Event::Dataset {
            snapshot_digest: digest("dataset"),
            episode_digest: digest("episode"),
            withdrawal_frontier: digest("withdrawals"),
            rows: 1,
            bytes: 8,
        },
        Event::Training {
            candidate: Box::new(candidate),
            steps: 1,
            milliseconds: 1,
            artifact_bytes: 8,
        },
        Event::Evaluation {
            candidate_bundle,
            evaluation_profile: digest("frozen-profile"),
            disposition: art::LearningEvaluationDispositionV1::NoUpdate,
        },
        Event::Selection {
            candidate_bundle: bundle.digest()?,
            selection_digest: verified.selection_digest(),
        },
    ];
    for observation in events {
        let snapshot = c.snapshot();
        let stage = observation.stage();
        let record = art::LearningIterationReceiptV1 {
            operation_id: snapshot.request.operation_id.clone(),
            predecessor: snapshot.head_digest,
            actor_id: snapshot.owners.owner(stage).clone(),
            evidence_digest: if stage == art::LearningIterationStageV1::Selection {
                verified.selection_digest()
            } else {
                digest(&format!("qualification:{stage:?}"))
            },
            observed_unix_seconds: 20 + u64::try_from(snapshot.receipts.len())?,
            observation,
        };
        c.record(record, NOW)?;
    }
    let selection = c.snapshot().receipts.last().ok_or("selection")?;
    assert_eq!(
        selection.observation.stage(),
        art::LearningIterationStageV1::Selection
    );
    let payload = art::learning_iteration_receipt_signing_bytes_v1(selection)?;
    let mut attestation = ledger::SignedLearningEvidenceV1 {
        evidence_id: id("selector-ack"),
        principal_id: ticket.selector_id.clone(),
        role: ledger::LearningEvidenceRoleV1::Selector,
        trust_digest: trust.verifier().trust_digest(),
        scope_digest: trust.verifier().scope_digest(),
        objective_digest: ticket.objective_digest,
        authority_epoch: trust.verifier().authority_epoch(),
        issued_at: 25,
        expires_at: 70,
        payload_digest: Digest32::of_bytes(&payload),
        signature: [0; 64],
    };
    attestation.signature = selector.sign(&attestation.signing_bytes()).to_bytes();
    let pin = art::write_learning_iteration_snapshot_beneath(dir, "checkpoint", &c, &scope)?;
    Ok(Saved {
        file: dir.join("checkpoint"),
        pin,
        scope,
        attestation,
    })
}

impl Saved {
    fn pins<'a>(
        &'a self,
        registry: &'a Registry,
        trust: &'a ledger::ActivatedLearningTrustV1,
    ) -> RetainedSelectionPinsV1<'a> {
        RetainedSelectionPinsV1 {
            owner_checkpoint: self.pin,
            frozen_scope: &self.scope,
            current_registry: &registry.current,
            selection_policy: &registry.policy,
            learning_trust: trust,
        }
    }
}

#[test]
fn matching_selection_reopens_read_only_and_still_waits_for_a_task() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = registry(dir.path(), &selector)?;
    let saved = save(dir.path(), &registry, &trust, &selector, "iteration")?;
    let before = std::fs::read(&saved.file)?;
    for _ in 0..2 {
        let wait = recheck_retained_selection_v1(
            File::open(&saved.file)?,
            &saved.pins(&registry, &trust),
            &registry.ticket,
            &saved.attestation,
            NOW,
        )?;
        assert_eq!(wait, art::RetainedUseWaitV1::NextTask);
    }
    let pins = saved.pins(&registry, &trust);
    let read = || -> Result<RetainedSelectionReadbackV1> {
        Ok(read_retained_selection_v1(
            File::open(&saved.file)?,
            &pins,
            &registry.ticket,
            &saved.attestation,
            NOW,
        )?)
    };
    let original = art::read_learning_iteration_snapshot(
        File::open(&saved.file)?,
        saved.pin,
        saved.scope.clone(),
    )?;
    let snapshot = original.snapshot();
    let last = snapshot.receipts.last().ok_or("selection")?;
    let previous = last.predecessor;
    let mut operation = b"hepta.agentd.learning-retained-task-operation.v1\0".to_vec();
    operation.extend_from_slice(snapshot.request.operation_id.as_str().as_bytes());
    operation.extend_from_slice(previous.as_array());
    let source = art::CellStatePartitionV1 {
        principal_id: snapshot.request.principal_id.clone(),
        agent_id: snapshot.request.agent_id.clone(),
        cell_id: snapshot.request.cell_id.clone(),
        run_id: snapshot.request.source_run_id.clone(),
    };
    let original_ticket = registry
        .policy
        .verify(&registry.ticket, &registry.current, NOW)?;
    let baseline = snapshot.request.selected_bundle.digest()?;
    let observed = serde_json::to_value(read()?)?;
    assert_eq!(
        observed,
        serde_json::json!({
            "schema": "hepta.agentd.retained-selection-pins.v1",
            "authority": "DENY_ALL",
            "current_permission": "NOT_EXPORTED",
            "snapshot_sha256": Digest32::of_bytes(&before).to_string(),
            "scope_binding": saved.scope.binding().to_string(),
            "records": saved.pin.records,
            "learning_head": saved.pin.head_digest.to_string(),
            "learning_decision_head": previous.to_string(),
            "selection_digest": original_ticket.selection_digest().to_string(),
            "source_task_receipt": snapshot.request.completed_task_receipt.to_string(),
            "source_selected_artifact": registry.ticket.content_digest.to_string(),
            "source_selected_bundle": baseline.to_string(),
            "source_partition_digest": source.digest().to_string(),
            "retained_operation_digest": Digest32::of_bytes(&operation).to_string(),
            "principal_is_digest": false,
        })
    );
    assert_eq!(serde_json::to_value(read()?)?, observed);
    eprintln!("B04_RETAINED_SELECTION {observed}");
    assert_eq!(std::fs::read(&saved.file)?, before);
    Ok(())
}

#[test]
fn another_valid_ticket_for_the_same_model_is_not_the_saved_selection() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = registry(dir.path(), &selector)?;
    let saved = save(dir.path(), &registry, &trust, &selector, "iteration")?;
    let mut other = registry.ticket.clone();
    other.selection_id = id("another-selection");
    other.signature = selector.sign(&other.signing_bytes()).to_bytes();
    registry.policy.verify(&other, &registry.current, NOW)?;
    let pins = saved.pins(&registry, &trust);
    assert!(matches!(
        recheck_retained_selection_v1(
            File::open(&saved.file)?,
            &pins,
            &other,
            &saved.attestation,
            NOW
        ),
        Err(RetainedSelectionErrorV1::Mismatch(
            "original retained model selection"
        ))
    ));
    assert!(matches!(
        recheck_retained_selection_v1(
            File::open(&saved.file)?,
            &pins,
            &registry.ticket,
            &saved.attestation,
            /*now_unix_seconds*/ 71
        ),
        Err(RetainedSelectionErrorV1::Evidence(
            ledger::SignedEvidenceError::ValidityWindow
        ))
    ));
    Ok(())
}

#[test]
fn separate_operations_keep_their_own_scope_and_selection_attestation() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let second_dir = tempfile::tempdir()?;
    let selector = SigningKey::from_bytes(&[43; 32]);
    let trust = learning_trust(&selector)?;
    let registry = registry(dir.path(), &selector)?;
    let first = save(dir.path(), &registry, &trust, &selector, "first")?;
    let second = save(second_dir.path(), &registry, &trust, &selector, "second")?;
    let mut pins = second.pins(&registry, &trust);
    assert_eq!(
        recheck_retained_selection_v1(
            File::open(&second.file)?,
            &pins,
            &registry.ticket,
            &second.attestation,
            NOW
        )?,
        art::RetainedUseWaitV1::NextTask
    );
    assert!(matches!(
        recheck_retained_selection_v1(
            File::open(&second.file)?,
            &pins,
            &registry.ticket,
            &first.attestation,
            NOW
        ),
        Err(RetainedSelectionErrorV1::Evidence(
            ledger::SignedEvidenceError::PayloadMismatch
        ))
    ));
    assert!(matches!(
        read_retained_selection_v1(
            File::open(&second.file)?,
            &pins,
            &registry.ticket,
            &first.attestation,
            NOW
        ),
        Err(RetainedSelectionErrorV1::Evidence(
            ledger::SignedEvidenceError::PayloadMismatch
        ))
    ));
    pins.frozen_scope = &first.scope;
    assert!(matches!(
        recheck_retained_selection_v1(
            File::open(&second.file)?,
            &pins,
            &registry.ticket,
            &second.attestation,
            NOW
        ),
        Err(RetainedSelectionErrorV1::Checkpoint(
            art::ArtifactStorageError::ScopeMismatch
        ))
    ));
    Ok(())
}

/// A new metadata-only test case. The synthetic principal has the digest form
/// before the request is frozen. No production data or legacy export is read.
#[test]
fn fresh_digest_principal_stops_at_the_original_retained_selection() -> Result<()> {
    use std::fmt::Write as _;

    let dir = tempfile::tempdir()?;
    let selector = SigningKey::from_bytes(&[61; 32]);
    let trust = learning_trust(&selector)?;
    let registry = registry(dir.path(), &selector)?;
    let principal = digest("test-only:retained-selection-61:principal");
    let saved = save_for_principal(
        dir.path(),
        &registry,
        &trust,
        &selector,
        "test-only:retained-selection-61",
        id(&principal.to_string()),
    )?;
    let original = std::fs::read(&saved.file)?;
    let pins = saved.pins(&registry, &trust);
    let selection = read_retained_selection_v1(
        File::open(&saved.file)?,
        &pins,
        &registry.ticket,
        &saved.attestation,
        NOW,
    )?;
    assert!(selection.principal_is_digest);
    assert_eq!(
        selection.snapshot_sha256,
        Digest32::of_bytes(&original).to_string()
    );
    assert_eq!(selection.learning_head, saved.pin.head_digest.to_string());
    assert_eq!(selection.scope_binding, saved.scope.binding().to_string());
    assert_eq!(selection.records, saved.pin.records);
    assert_eq!(
        recheck_retained_selection_v1(
            File::open(&saved.file)?,
            &pins,
            &registry.ticket,
            &saved.attestation,
            NOW
        )?,
        art::RetainedUseWaitV1::NextTask
    );
    assert_eq!(std::fs::read(&saved.file)?, original);

    // Only these newly created qualification bytes are exposed to the
    // offline reader. Keep the native header, scope and every receipt intact.
    let mut snapshot_hex = String::with_capacity(original.len() * 2);
    for byte in original {
        write!(&mut snapshot_hex, "{byte:02x}")?;
    }
    let fixture = serde_json::json!({
        "schema": "hepta.test.retained-selection-file.v1",
        "selection": selection,
        "snapshot_hex": snapshot_hex,
    });
    eprintln!("B04_FRESH_SELECTION {fixture}");
    Ok(())
}

#[path = "gaussian_retained_adoption_tests.rs"]
mod gaussian;
