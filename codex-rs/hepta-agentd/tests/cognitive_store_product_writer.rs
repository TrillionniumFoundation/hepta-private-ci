#![cfg(unix)]

use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdProductionWriterHost;
use codex_hepta_agentd::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;
use codex_hepta_cognitive_store::CognitiveAccess;
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::CognitiveScope;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_cognitive_store::ForgetMemoryDraft;
use codex_hepta_cognitive_store::KgFactSetDraft;
use codex_hepta_cognitive_store::LedgerSourceKind;
use codex_hepta_cognitive_store::MemoryDraft;
use codex_hepta_cognitive_store::MemoryLifecycleState;
use codex_hepta_cognitive_store::MemoryRevisionDraft;
use codex_hepta_cognitive_store::MemoryVerification;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityToken;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_cognitive_store::ProductionDurableWriter;
#[cfg(feature = "qualification-cognitive-write")]
use codex_hepta_cognitive_store::ProductionWriterError;
use codex_hepta_cognitive_store::SourceDraft;
use codex_hepta_cognitive_store::bind_canonical_event_to_durable_receipt;
use codex_hepta_cognitive_types::hnmf::ContractDigestV1;
use codex_hepta_cognitive_types::hnmf::ContractIdV1;
use codex_hepta_cognitive_types::hnmf::MemoryEventV1;
use codex_hepta_cognitive_types::hnmf::MemoryLifecycleV1;
use codex_hepta_cognitive_types::hnmf::MemoryScopeV1;
use codex_hepta_cognitive_types::hnmf::MemoryVerificationStateV1;
use codex_hepta_cognitive_types::hnmf::ModalityKindV1;
use codex_hepta_cognitive_types::hnmf::ModalitySpanRefV1;
use codex_hepta_cognitive_types::hnmf::ObservedIntervalV1;
use codex_hepta_cognitive_types::hnmf::PrivacyClassV1;
use codex_hepta_cognitive_types::hnmf::ProvenanceRefV1;
use codex_hepta_cognitive_types::hnmf::RetentionPolicyV1;
use codex_hepta_cognitive_types::hnmf::SpanRangeV1;
use codex_hepta_compact_engine::durable_v2::COMPACTION_TRUST_SCHEMA_VERSION;
use codex_hepta_compact_engine::durable_v2::CompactionOperationStatusV1;
use codex_hepta_compact_engine::durable_v2::CompactionTrustRoleV1;
use codex_hepta_compact_engine::durable_v2::CompactionTrustedPrincipalV1;
use codex_hepta_compact_engine::durable_v2::SignedCompactionTrustManifestV1;
use codex_hepta_compact_engine::durable_v2::TrustEnrollmentV1;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseBindingV1;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseErrorV1;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseFuture;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseValidatorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
#[cfg(feature = "qualification-cognitive-write")]
use codex_hepta_memory::LocalLeaseOutboxError;
use codex_hepta_memory::LocalOutcomeState;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tempfile::TempDir;

#[tokio::test]
#[cfg(feature = "qualification-cognitive-write")]
async fn agentd_product_host_persists_queued_intent_and_fences_release()
-> Result<(), Box<dyn Error>> {
    let temp = TempDir::new()?;
    let fleet_root = temp.path().join("fleet");
    fs::create_dir_all(&fleet_root)?;
    let fleet = HeptaFleetRoot::parse(fleet_root)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c058")?;
    let layout = fleet.layout().agent(&owner);
    let store = DurableCognitiveStore::open(&layout).await?;
    let before = store.recovery_anchor().await?;

    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"agentd-product-writer-test-grant"),
        7,
        11,
        now_unix_seconds()?.saturating_add(300),
        ProductionAuthorityToken::from_verified_bytes(
            b"agentd-product-writer-test-fence".to_vec(),
        )?,
    )?;
    let verifier = |lease: &ProductionAuthorityLease, expected: &AgentId| -> Result<(), String> {
        if lease.agent_id != *expected {
            return Err("authority owner mismatch".to_string());
        }
        if lease.grant_digest != Sha256Digest::for_bytes(b"agentd-product-writer-test-grant") {
            return Err("unexpected grant digest".to_string());
        }
        Ok(())
    };

    let host = AgentdProductionWriterHost::open_with_store(
        store,
        authority,
        &verifier,
        "agentd-product-writer-test",
        1,
    )
    .await?;
    let queued = host
        .writer()
        .admit(
            "occurrence:product-writer:1",
            "cognitive.product.test",
            r#"{"kind":"memory-write"}"#,
        )
        .await?;
    assert_eq!(queued.owner_agent_id, owner);
    assert!(!queued.replayed);
    assert!(!queued.external_effect);

    let after = host.writer().recovery_anchor().await?;
    assert_ne!(after, before);
    let release = host.writer().release().await;
    assert!(matches!(
        release,
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(ref reason)))
            if reason.contains("occurrence:product-writer:1")
    ));
    assert_eq!(
        host.writer().status(&queued.occurrence_key).await?,
        LocalOutcomeState::Queued
    );
    assert_eq!(host.writer().recovery_anchor().await?, after);
    let settled = host
        .writer()
        .rollback_occurrence(
            &queued.occurrence_key,
            "qualification fixture never dispatched",
        )
        .await?;
    assert_eq!(settled.state, LocalOutcomeState::RolledBack);
    assert!(!settled.external_effect);
    host.writer().release().await?;
    let released = host.writer().recovery_anchor().await?;
    assert_ne!(released, after);
    drop(host);

    let reopened = DurableCognitiveStore::open(&layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, released);
    Ok(())
}

#[tokio::test]
async fn agentd_product_host_recovers_exact_cut_into_fenced_writer_generation()
-> Result<(), Box<dyn Error>> {
    let temp = TempDir::new()?;
    let root = temp.path().canonicalize()?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c059")?;
    let binding = WorkspaceBinding::new(workspace.clone(), &fleet_root)?;
    let manifest = AgentManifest::new(owner.clone(), binding, ResourceBudget::local_default())?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &owner,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;

    let config = AgentdConfig::load(
        fleet_path,
        owner.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )?;

    let store = DurableCognitiveStore::open(&config.identity().layout).await?;
    let before_acquisition = store.recovery_anchor().await?;

    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"agentd-product-recovery-test-grant"),
        /*authority_epoch*/ 13,
        /*owner_epoch*/ 17,
        now_unix_seconds()?.saturating_add(300),
        ProductionAuthorityToken::from_verified_bytes(
            b"agentd-product-recovery-test-fence".to_vec(),
        )?,
    )?;
    let authority_live = Arc::new(AtomicBool::new(true));
    let authority_live_for_verifier = Arc::clone(&authority_live);
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        move |lease: &ProductionAuthorityLease, expected_owner: &AgentId| -> Result<(), String> {
            if !authority_live_for_verifier.load(Ordering::SeqCst) {
                return Err("production authority revoked".to_string());
            }
            if lease.agent_id != *expected_owner {
                return Err("authority owner mismatch".to_string());
            }
            if lease.grant_digest != Sha256Digest::for_bytes(b"agentd-product-recovery-test-grant")
            {
                return Err("unexpected recovery grant digest".to_string());
            }
            Ok(())
        },
    );

    let predecessor = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        authority.clone(),
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*generation*/ 1,
    )
    .await?;
    let expected = predecessor.recovery_anchor().await?;
    assert_eq!(expected.profile, before_acquisition.profile);
    assert_eq!(expected.owner_agent_id, before_acquisition.owner_agent_id);
    assert_eq!(expected.schema_digest, before_acquisition.schema_digest);
    assert_ne!(expected.state_digest, before_acquisition.state_digest);
    // Reopen the same active lease rather than creating a new generation.
    let source_path = store.path().to_path_buf();
    drop(predecessor);
    store.close().await;
    let retained_source = fs::read(&source_path)?;

    let stale = AgentdProductionWriterHost::open_with_recovery(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&before_acquisition),
        authority.clone(),
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*lease_generation*/ 1,
    )
    .await;
    let stale_error = stale.err().ok_or("pre-acquisition cut was accepted")?;
    assert!(
        stale_error
            .to_string()
            .contains("recovery candidate differs from independently retained current cut"),
        "unexpected stale cut rejection: {stale_error}"
    );
    assert_eq!(fs::read(&source_path)?, retained_source);

    let host = AgentdProductionWriterHost::open_with_recovery(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&expected),
        authority,
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*lease_generation*/ 1,
    )
    .await?;
    assert_eq!(host.recovered_source_anchor(), Some(&expected));
    let recovered_anchor = host.writer().recovery_anchor().await?;
    assert_eq!(recovered_anchor, expected);
    assert_eq!(host.writer().generation(), 1);
    assert_eq!(host.writer().lease_id(), "agentd-product-recovery-test");
    host.writer().verify_current_authority().await?;
    assert_eq!(host.writer().recovery_anchor().await?, expected);

    let compaction_now = now_unix_seconds()?;
    let compaction_root = SigningKey::from_bytes(&[41; 32]);
    let evaluator = SigningKey::from_bytes(&[42; 32]);
    let evaluator_implementation = Digest32::of_bytes(b"qualification evaluator");
    let mut compaction_manifest = SignedCompactionTrustManifestV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        owner_id: StableId::new(owner.as_str().to_string())?,
        sequence: 1,
        predecessor_manifest_digest: None,
        valid_from_unix_seconds: compaction_now,
        valid_until_unix_seconds: compaction_now + 300,
        entries: vec![CompactionTrustedPrincipalV1 {
            enrollment: TrustEnrollmentV1 {
                schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
                role: CompactionTrustRoleV1::Evaluator,
                key_id: StableId::new("compact:qualification:key".to_string())?,
                trust_epoch: 1,
                valid_from_unix_seconds: compaction_now,
                valid_until_unix_seconds: compaction_now + 300,
                revoked_at_unix_seconds: None,
                predecessor_key_digest: None,
                implementation_digest: evaluator_implementation,
                attestation_digest: Digest32::of_bytes(b"qualification attestation"),
                verifying_key: evaluator.verifying_key().to_bytes(),
            },
            principal_id: StableId::new("compact:qualification:principal".to_string())?,
            subject_id: StableId::new("compact:qualification:subject".to_string())?,
            artifact_digest: evaluator_implementation,
        }],
        signature: [0; 64],
    };
    compaction_manifest.signature = compaction_root
        .sign(&compaction_manifest.signing_bytes()?)
        .to_bytes();
    let compaction_database = root.join("compact.db");
    let compaction = AgentdCompactionCheckpointHostV1::open(
        Arc::new(host.clone()),
        &format!("sqlite://{}", compaction_database.display()),
        compaction_root.verifying_key().to_bytes(),
        &[compaction_manifest.encode()?],
        "compact:qualification:owner",
        /*lease_epoch*/ 1,
        compaction_now + 120,
        compaction_now,
    )
    .await?;
    assert_eq!(compaction.owner_agent_id(), owner.as_str());
    assert_eq!(compaction.reconcile_startup(compaction_now).await?, 0);
    let compaction_clock = FixtureCompactionClock(compaction_now * 1_000);
    assert_eq!(
        compaction
            .query_publication_operation("operation:qualification:absent", &compaction_clock)
            .await?,
        CompactionOperationStatusV1::Absent,
    );
    let source_validator = RejectUnexpectedCurrentSourceUse(AtomicBool::default());
    assert_eq!(compaction.metrics_snapshot().await.sample_count, 0);
    assert!(
        compaction
            .recover_current_checkpoint(
                "scope:product-recovery",
                "purpose:product-recovery",
                &compaction_clock,
                &source_validator,
            )
            .await?
            .is_none()
    );
    let timing = compaction.metrics_snapshot().await;
    assert_eq!(timing.sample_count, 1);
    assert_eq!(timing.successful_operations, 1);
    assert_eq!(timing.failed_operations, 0);
    assert!(!source_validator.0.load(Ordering::SeqCst));
    assert_eq!(host.writer().recovery_anchor().await?, expected);

    let now = i64::try_from(now_unix_seconds()?)?;
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let content = "Production semantic memory survives recovery.";
    let source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:1".to_string(),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let draft = MemoryDraft {
        stable_key: "product-recovery-semantic-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: scope.clone(),
            content: content.to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let written = host
        .remember_with_kg(&access, &source, &draft, &KgFactSetDraft::default())
        .await?;
    written.validate()?;
    assert_eq!(written.write.memory.id.revision, 1);
    assert_eq!(written.write.source.revision, 1);
    assert!(!written.provenance_event_id.is_empty());
    assert!(!written.provenance_outbox_id.is_empty());
    assert!(!written.provenance_commit_event_id.is_empty());

    let canonical_event = MemoryEventV1 {
        event_id: ContractIdV1::new("event:production-semantic-write:1")?,
        episode_id: ContractIdV1::new("episode:production-semantic-write")?,
        scope: MemoryScopeV1::AgentPrivate {
            agent_id: ContractIdV1::new(owner.as_str())?,
        },
        observed_interval: ObservedIntervalV1 {
            start_unix_ms: u64::try_from(now)?.saturating_mul(1000),
            end_unix_ms: None,
        },
        modality_spans: vec![ModalitySpanRefV1 {
            span_id: ContractIdV1::new("span:production-semantic-write:1")?,
            modality: ModalityKindV1::Text,
            asset_sha256: ContractDigestV1::parse(
                Sha256Digest::for_bytes(content.as_bytes()).as_str(),
            )?,
            range: SpanRangeV1::ByteRange {
                start: 0,
                end: u64::try_from(content.len())?,
            },
            preprocessor_manifest_sha256: ContractDigestV1::parse(
                Sha256Digest::for_bytes(b"production-semantic-preprocessor").as_str(),
            )?,
            feature_blob_sha256: None,
            symbolic_projection_sha256: None,
            uncertainty_ppm: 0,
            privacy_class: PrivacyClassV1::AgentPrivate,
            redaction_mask_sha256: None,
        }],
        cross_modal_bindings: Vec::new(),
        semantic_keys: BTreeSet::from(["production-memory".to_string()]),
        provenance: vec![ProvenanceRefV1 {
            source_id: ContractIdV1::new(written.write.source.source_id.as_str())?,
            source_revision: written.write.source.revision,
            source_sha256: ContractDigestV1::parse(written.source_content_sha256.as_str())?,
            observed_at_unix_ms: u64::try_from(written.source_observed_at_unix_seconds)?
                .saturating_mul(1000),
        }],
        verification: MemoryVerificationStateV1::Verified,
        retention_policy: RetentionPolicyV1::Persistent {
            retain_until_unix_ms: None,
        },
        objective_digest: ContractDigestV1::parse(
            Sha256Digest::for_bytes(b"production-objective").as_str(),
        )?,
        ndu_state_digest: ContractDigestV1::parse(
            Sha256Digest::for_bytes(b"production-ndu").as_str(),
        )?,
        causal_parents: BTreeSet::new(),
        temporal_neighbors: BTreeSet::new(),
        behavior_propensity_ppm: None,
        lifecycle: MemoryLifecycleV1::Active,
    };
    let canonical_binding = bind_canonical_event_to_durable_receipt(&canonical_event, &written)?;
    canonical_binding.validate()?;
    assert_eq!(
        canonical_binding.source_revision, written.write.source.revision,
        "canonical/durable bridge must carry the authoritative source revision"
    );

    let written_occurrence = format!("cognitive-mutation:{}", written.operation_digest.as_str());
    assert_eq!(
        host.writer().status(&written_occurrence).await?,
        LocalOutcomeState::Committed
    );

    let cut_before_invalid = host.writer().recovery_anchor().await?;
    let invalid_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:invalid".to_string(),
        content: b"invalid semantic mutation".to_vec(),
        observed_at_unix_seconds: now,
    };
    let invalid_draft = MemoryDraft {
        stable_key: "product-recovery-invalid-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: scope.clone(),
            content: "invalid semantic mutation".to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Tombstoned {
                reason: "invalid semantic mutation".to_string(),
            },
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    assert!(
        host.remember_with_kg(
            &access,
            &invalid_source,
            &invalid_draft,
            &KgFactSetDraft::default(),
        )
        .await
        .is_err()
    );
    assert_eq!(
        host.writer().recovery_anchor().await?,
        cut_before_invalid,
        "failed semantic mutation must roll back its provenance admission/outbox"
    );

    let corrected_content = "Production semantic memory remains current after correction.";
    let correction_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:2".to_string(),
        content: corrected_content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let correction = MemoryRevisionDraft {
        scope: scope.clone(),
        content: corrected_content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: now,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    };
    let corrected = host
        .correct_with_kg(
            &access,
            &written.write.memory.id.memory_id,
            /*expected_revision*/ 1,
            &correction_source,
            &correction,
            &KgFactSetDraft::default(),
        )
        .await?;
    corrected.validate()?;
    assert_eq!(corrected.write.memory.id.revision, 2);

    let forget_reason = "Production semantic memory is explicitly forgotten.";
    let forget_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:3".to_string(),
        content: forget_reason.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let forget = ForgetMemoryDraft {
        scope: scope.clone(),
        reason: forget_reason.to_string(),
        valid_from_unix_seconds: now,
        citations: Vec::new(),
    };
    let forgotten = host
        .forget_with_kg(
            &access,
            &written.write.memory.id.memory_id,
            /*expected_revision*/ 2,
            &forget_source,
            &forget,
        )
        .await?;
    forgotten.validate()?;
    assert_eq!(forgotten.write.memory.id.revision, 3);
    assert!(matches!(
        forgotten.write.memory.lifecycle,
        MemoryLifecycleState::Tombstoned { .. }
    ));

    let cut_before_revoked_write = host.writer().recovery_anchor().await?;
    authority_live.store(false, Ordering::SeqCst);
    assert!(matches!(
        compaction.reconcile_startup(compaction_now + 1).await,
        Err(AgentdError::ProductionWriter(_))
    ));
    assert!(matches!(
        compaction
            .query_publication_operation("operation:qualification:absent", &compaction_clock)
            .await,
        Err(AgentdError::ProductionWriter(_)),
    ));
    assert!(matches!(
        compaction
            .recover_current_checkpoint(
                "scope:product-recovery",
                "purpose:product-recovery",
                &compaction_clock,
                &source_validator,
            )
            .await,
        Err(AgentdError::ProductionWriter(_)),
    ));
    let timing = compaction.metrics_snapshot().await;
    assert_eq!(timing.sample_count, 2);
    assert_eq!(timing.successful_operations, 1);
    assert_eq!(timing.failed_operations, 1);
    assert!(!source_validator.0.load(Ordering::SeqCst));
    let revoked_content = "This write must be rejected after live revocation.";
    let revoked_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:revoked".to_string(),
        content: revoked_content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let revoked_draft = MemoryDraft {
        stable_key: "product-recovery-revoked-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope,
            content: revoked_content.to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    assert!(
        host.remember_with_kg(
            &access,
            &revoked_source,
            &revoked_draft,
            &KgFactSetDraft::default(),
        )
        .await
        .is_err()
    );
    assert_eq!(
        host.writer().recovery_anchor().await?,
        cut_before_revoked_write,
        "revoked authority must not advance the cognitive owner cut"
    );
    authority_live.store(true, Ordering::SeqCst);
    host.writer().release().await?;
    drop(compaction);
    drop(host);

    let reopened = DurableCognitiveStore::open(&config.identity().layout).await?;
    let post_recovery_anchor = reopened.recovery_anchor().await?;
    assert_ne!(post_recovery_anchor, expected);
    Ok(())
}

// Empty checkpoint recovery must never request source-owner admission.
struct RejectUnexpectedCurrentSourceUse(AtomicBool);

impl CurrentSourceUseValidatorV1 for RejectUnexpectedCurrentSourceUse {
    fn validate_current_use<'a>(
        &'a self,
        _binding: &'a CurrentSourceUseBindingV1,
        _now_unix_seconds: u64,
    ) -> CurrentSourceUseFuture<'a> {
        Box::pin(async move {
            self.0.store(true, Ordering::SeqCst);
            Err(CurrentSourceUseErrorV1::Unavailable)
        })
    }
}

// This explicit fixture clock is not a production source-owner validator.
struct FixtureCompactionClock(u64);

impl AuthorityClock for FixtureCompactionClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0)
    }
}

fn now_unix_seconds() -> Result<u64, std::time::SystemTimeError> {
    Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())
}

#[path = "support/cognitive_recovery_publication.rs"]
mod recovery_publication;

// This empty-selection fixture supplies its clock explicitly. Any unexpected
// attempt to release a recovered payload fails at the source-owner boundary.
struct FixedCompactionRecoveryClock(u64);

impl AuthorityClock for FixedCompactionRecoveryClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0)
    }
}

struct UnavailableCompactionSourceValidator;

impl CurrentSourceUseValidatorV1 for UnavailableCompactionSourceValidator {
    fn validate_current_use<'a>(
        &'a self,
        _binding: &'a CurrentSourceUseBindingV1,
        _now_unix_seconds: u64,
    ) -> CurrentSourceUseFuture<'a> {
        Box::pin(async { Err(CurrentSourceUseErrorV1::Unavailable) })
    }
}

#[tokio::test]
async fn agentd_product_host_recovers_exact_cut_with_guarded_publication()
-> Result<(), Box<dyn Error>> {
    let temp = TempDir::new()?;
    let root = temp.path().canonicalize()?;
    let publication = recovery_publication::PublicationFixture::new(&root.join("recovery-owner"))?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c059")?;
    let binding = WorkspaceBinding::new(workspace.clone(), &fleet_root)?;
    let manifest = AgentManifest::new(owner.clone(), binding, ResourceBudget::local_default())?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &owner,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;

    let config = AgentdConfig::load(
        fleet_path,
        owner.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )?;

    let store = DurableCognitiveStore::open(&config.identity().layout).await?;
    let before_acquisition = store.recovery_anchor().await?;

    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"agentd-product-recovery-test-grant"),
        /*authority_epoch*/ 13,
        /*owner_epoch*/ 17,
        now_unix_seconds()?.saturating_add(300),
        ProductionAuthorityToken::from_verified_bytes(
            b"agentd-product-recovery-test-fence".to_vec(),
        )?,
    )?;
    let authority_live = Arc::new(AtomicBool::new(true));
    let authority_live_for_verifier = Arc::clone(&authority_live);
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        move |lease: &ProductionAuthorityLease, expected_owner: &AgentId| -> Result<(), String> {
            if !authority_live_for_verifier.load(Ordering::SeqCst) {
                return Err("production authority revoked".to_string());
            }
            if lease.agent_id != *expected_owner {
                return Err("authority owner mismatch".to_string());
            }
            if lease.grant_digest != Sha256Digest::for_bytes(b"agentd-product-recovery-test-grant")
            {
                return Err("unexpected recovery grant digest".to_string());
            }
            Ok(())
        },
    );

    let predecessor = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        authority.clone(),
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*generation*/ 1,
    )
    .await?;
    let expected = predecessor.recovery_anchor().await?;
    assert_eq!(expected.profile, before_acquisition.profile);
    assert_eq!(expected.owner_agent_id, before_acquisition.owner_agent_id);
    assert_eq!(expected.schema_digest, before_acquisition.schema_digest);
    assert_ne!(expected.state_digest, before_acquisition.state_digest);
    // Reopen the same active lease rather than creating a new generation.
    let source_path = store.path().to_path_buf();
    drop(predecessor);
    store.close().await;
    let retained_source = fs::read(&source_path)?;

    let stale = AgentdProductionWriterHost::open_with_recovery_guarded(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&before_acquisition),
        authority.clone(),
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*lease_generation*/ 1,
        &publication.owner,
        &publication,
    )
    .await;
    let stale_error = stale.err().ok_or("pre-acquisition cut was accepted")?;
    assert!(
        stale_error
            .to_string()
            .contains("recovery candidate differs from independently retained current cut"),
        "unexpected stale cut rejection: {stale_error}"
    );
    assert_eq!(fs::read(&source_path)?, retained_source);

    publication.reject();
    let rejected = AgentdProductionWriterHost::open_with_recovery_guarded(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&expected),
        authority.clone(),
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*lease_generation*/ 1,
        &publication.owner,
        &publication,
    )
    .await;
    let rejection = rejected
        .err()
        .ok_or("missing signed publication grant was accepted")?;
    assert!(
        rejection
            .to_string()
            .contains("qualification publication issuer refused")
    );
    assert_eq!(fs::read(&source_path)?, retained_source);
    assert!(
        !config
            .identity()
            .layout
            .cognitive_root()
            .join(".cognitive-active-v1")
            .exists()
    );
    publication.allow();

    let host = AgentdProductionWriterHost::open_with_recovery_guarded(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&expected),
        authority,
        Arc::clone(&verifier),
        "agentd-product-recovery-test",
        /*lease_generation*/ 1,
        &publication.owner,
        &publication,
    )
    .await?;
    let recovered_anchor = host.writer().recovery_anchor().await?;
    assert_eq!(recovered_anchor, expected);
    assert_eq!(host.writer().generation(), 1);
    assert_eq!(host.writer().lease_id(), "agentd-product-recovery-test");
    host.writer().verify_current_authority().await?;
    assert_eq!(host.writer().recovery_anchor().await?, expected);

    let compaction_now = now_unix_seconds()?;
    let compaction_root = SigningKey::from_bytes(&[41; 32]);
    let evaluator = SigningKey::from_bytes(&[42; 32]);
    let evaluator_implementation = Digest32::of_bytes(b"qualification evaluator");
    let mut compaction_manifest = SignedCompactionTrustManifestV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        owner_id: StableId::new(owner.as_str().to_string())?,
        sequence: 1,
        predecessor_manifest_digest: None,
        valid_from_unix_seconds: compaction_now,
        valid_until_unix_seconds: compaction_now + 300,
        entries: vec![CompactionTrustedPrincipalV1 {
            enrollment: TrustEnrollmentV1 {
                schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
                role: CompactionTrustRoleV1::Evaluator,
                key_id: StableId::new("compact:qualification:key".to_string())?,
                trust_epoch: 1,
                valid_from_unix_seconds: compaction_now,
                valid_until_unix_seconds: compaction_now + 300,
                revoked_at_unix_seconds: None,
                predecessor_key_digest: None,
                implementation_digest: evaluator_implementation,
                attestation_digest: Digest32::of_bytes(b"qualification attestation"),
                verifying_key: evaluator.verifying_key().to_bytes(),
            },
            principal_id: StableId::new("compact:qualification:principal".to_string())?,
            subject_id: StableId::new("compact:qualification:subject".to_string())?,
            artifact_digest: evaluator_implementation,
        }],
        signature: [0; 64],
    };
    compaction_manifest.signature = compaction_root
        .sign(&compaction_manifest.signing_bytes()?)
        .to_bytes();
    let compaction_database = root.join("compact.db");
    let compaction = AgentdCompactionCheckpointHostV1::open(
        Arc::new(host.clone()),
        &format!("sqlite://{}", compaction_database.display()),
        compaction_root.verifying_key().to_bytes(),
        &[compaction_manifest.encode()?],
        "compact:qualification:owner",
        /*lease_epoch*/ 1,
        compaction_now + 120,
        compaction_now,
    )
    .await?;
    assert_eq!(compaction.owner_agent_id(), owner.as_str());
    assert_eq!(compaction.reconcile_startup(compaction_now).await?, 0);
    assert_eq!(compaction.metrics_snapshot().await.sample_count, 0);
    let compaction_clock = FixedCompactionRecoveryClock(
        compaction_now
            .checked_mul(1_000)
            .ok_or("test compaction timestamp exceeds the clock range")?,
    );
    assert!(
        compaction
            .recover_current_checkpoint(
                "scope:product-recovery",
                "purpose:product-recovery",
                &compaction_clock,
                &UnavailableCompactionSourceValidator,
            )
            .await?
            .is_none()
    );
    let timing = compaction.metrics_snapshot().await;
    assert_eq!(timing.sample_count, 1);
    assert_eq!(timing.successful_operations, 1);
    assert_eq!(timing.failed_operations, 0);
    assert_eq!(host.writer().recovery_anchor().await?, expected);

    let now = i64::try_from(now_unix_seconds()?)?;
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let content = "Production semantic memory survives recovery.";
    let source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:1".to_string(),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let draft = MemoryDraft {
        stable_key: "product-recovery-semantic-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: scope.clone(),
            content: content.to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let written = host
        .remember_with_kg(&access, &source, &draft, &KgFactSetDraft::default())
        .await?;
    written.validate()?;
    assert_eq!(written.write.memory.id.revision, 1);
    assert_eq!(written.write.source.revision, 1);
    assert!(!written.provenance_event_id.is_empty());
    assert!(!written.provenance_outbox_id.is_empty());
    assert!(!written.provenance_commit_event_id.is_empty());

    let canonical_event = MemoryEventV1 {
        event_id: ContractIdV1::new("event:production-semantic-write:1")?,
        episode_id: ContractIdV1::new("episode:production-semantic-write")?,
        scope: MemoryScopeV1::AgentPrivate {
            agent_id: ContractIdV1::new(owner.as_str())?,
        },
        observed_interval: ObservedIntervalV1 {
            start_unix_ms: u64::try_from(now)?.saturating_mul(1000),
            end_unix_ms: None,
        },
        modality_spans: vec![ModalitySpanRefV1 {
            span_id: ContractIdV1::new("span:production-semantic-write:1")?,
            modality: ModalityKindV1::Text,
            asset_sha256: ContractDigestV1::parse(
                Sha256Digest::for_bytes(content.as_bytes()).as_str(),
            )?,
            range: SpanRangeV1::ByteRange {
                start: 0,
                end: u64::try_from(content.len())?,
            },
            preprocessor_manifest_sha256: ContractDigestV1::parse(
                Sha256Digest::for_bytes(b"production-semantic-preprocessor").as_str(),
            )?,
            feature_blob_sha256: None,
            symbolic_projection_sha256: None,
            uncertainty_ppm: 0,
            privacy_class: PrivacyClassV1::AgentPrivate,
            redaction_mask_sha256: None,
        }],
        cross_modal_bindings: Vec::new(),
        semantic_keys: BTreeSet::from(["production-memory".to_string()]),
        provenance: vec![ProvenanceRefV1 {
            source_id: ContractIdV1::new(written.write.source.source_id.as_str())?,
            source_revision: written.write.source.revision,
            source_sha256: ContractDigestV1::parse(written.source_content_sha256.as_str())?,
            observed_at_unix_ms: u64::try_from(written.source_observed_at_unix_seconds)?
                .saturating_mul(1000),
        }],
        verification: MemoryVerificationStateV1::Verified,
        retention_policy: RetentionPolicyV1::Persistent {
            retain_until_unix_ms: None,
        },
        objective_digest: ContractDigestV1::parse(
            Sha256Digest::for_bytes(b"production-objective").as_str(),
        )?,
        ndu_state_digest: ContractDigestV1::parse(
            Sha256Digest::for_bytes(b"production-ndu").as_str(),
        )?,
        causal_parents: BTreeSet::new(),
        temporal_neighbors: BTreeSet::new(),
        behavior_propensity_ppm: None,
        lifecycle: MemoryLifecycleV1::Active,
    };
    let canonical_binding = bind_canonical_event_to_durable_receipt(&canonical_event, &written)?;
    canonical_binding.validate()?;
    assert_eq!(
        canonical_binding.source_revision, written.write.source.revision,
        "canonical/durable bridge must carry the authoritative source revision"
    );

    let written_occurrence = format!("cognitive-mutation:{}", written.operation_digest.as_str());
    assert_eq!(
        host.writer().status(&written_occurrence).await?,
        LocalOutcomeState::Committed
    );

    let cut_before_invalid = host.writer().recovery_anchor().await?;
    let invalid_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:invalid".to_string(),
        content: b"invalid semantic mutation".to_vec(),
        observed_at_unix_seconds: now,
    };
    let invalid_draft = MemoryDraft {
        stable_key: "product-recovery-invalid-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: scope.clone(),
            content: "invalid semantic mutation".to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Tombstoned {
                reason: "invalid semantic mutation".to_string(),
            },
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    assert!(
        host.remember_with_kg(
            &access,
            &invalid_source,
            &invalid_draft,
            &KgFactSetDraft::default(),
        )
        .await
        .is_err()
    );
    assert_eq!(
        host.writer().recovery_anchor().await?,
        cut_before_invalid,
        "failed semantic mutation must roll back its provenance admission/outbox"
    );

    let corrected_content = "Production semantic memory remains current after correction.";
    let correction_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:2".to_string(),
        content: corrected_content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let correction = MemoryRevisionDraft {
        scope: scope.clone(),
        content: corrected_content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: now,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    };
    let corrected = host
        .correct_with_kg(
            &access,
            &written.write.memory.id.memory_id,
            /*expected_revision*/ 1,
            &correction_source,
            &correction,
            &KgFactSetDraft::default(),
        )
        .await?;
    corrected.validate()?;
    assert_eq!(corrected.write.memory.id.revision, 2);

    let forget_reason = "Production semantic memory is explicitly forgotten.";
    let forget_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:3".to_string(),
        content: forget_reason.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let forget = ForgetMemoryDraft {
        scope: scope.clone(),
        reason: forget_reason.to_string(),
        valid_from_unix_seconds: now,
        citations: Vec::new(),
    };
    let forgotten = host
        .forget_with_kg(
            &access,
            &written.write.memory.id.memory_id,
            /*expected_revision*/ 2,
            &forget_source,
            &forget,
        )
        .await?;
    forgotten.validate()?;
    assert_eq!(forgotten.write.memory.id.revision, 3);
    assert!(matches!(
        forgotten.write.memory.lifecycle,
        MemoryLifecycleState::Tombstoned { .. }
    ));

    let cut_before_revoked_write = host.writer().recovery_anchor().await?;
    authority_live.store(false, Ordering::SeqCst);
    assert!(matches!(
        compaction.reconcile_startup(compaction_now + 1).await,
        Err(AgentdError::ProductionWriter(_))
    ));
    let revoked_content = "This write must be rejected after live revocation.";
    let revoked_source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "product-recovery-semantic-write:revoked".to_string(),
        content: revoked_content.as_bytes().to_vec(),
        observed_at_unix_seconds: now,
    };
    let revoked_draft = MemoryDraft {
        stable_key: "product-recovery-revoked-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope,
            content: revoked_content.to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    assert!(
        host.remember_with_kg(
            &access,
            &revoked_source,
            &revoked_draft,
            &KgFactSetDraft::default(),
        )
        .await
        .is_err()
    );
    assert_eq!(
        host.writer().recovery_anchor().await?,
        cut_before_revoked_write,
        "revoked authority must not advance the cognitive owner cut"
    );
    authority_live.store(true, Ordering::SeqCst);
    host.writer().release().await?;
    drop(compaction);
    drop(host);

    let reopened = DurableCognitiveStore::open(&config.identity().layout).await?;
    let post_recovery_anchor = reopened.recovery_anchor().await?;
    assert_ne!(post_recovery_anchor, expected);
    Ok(())
}
