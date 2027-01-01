use std::collections::BTreeMap;

use codex_hepta_cognitive_types::CognitiveSnapshot;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::build_snapshot;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tempfile::TempDir;

use codex_hepta_compact_engine::durable_v2::COMPACTION_TRUST_SCHEMA_VERSION;
use codex_hepta_compact_engine::durable_v2::CognitiveSnapshotKeyV1;
use codex_hepta_compact_engine::durable_v2::CompactionInputRecordV2;
use codex_hepta_compact_engine::durable_v2::CompactionPolicyV2;
use codex_hepta_compact_engine::durable_v2::CompactionPublicationEvidenceV1;
use codex_hepta_compact_engine::durable_v2::CompactionPublicationRequestV1;
use codex_hepta_compact_engine::durable_v2::CompactionQualificationV2;
use codex_hepta_compact_engine::durable_v2::CompactionSemanticPayloadV2;
use codex_hepta_compact_engine::durable_v2::CompactionTrustRoleV1;
use codex_hepta_compact_engine::durable_v2::CompactionTrustedPrincipalV1;
use codex_hepta_compact_engine::durable_v2::QualifiedCandidateBuildRequestV1;
use codex_hepta_compact_engine::durable_v2::SignedCompactionEvaluationReceiptV1;
use codex_hepta_compact_engine::durable_v2::SignedCompactionTokenAccountingV1;
use codex_hepta_compact_engine::durable_v2::SignedCompactionTrustManifestV1;
use codex_hepta_compact_engine::durable_v2::SignedRetentionSelectionReceiptV1;
use codex_hepta_compact_engine::durable_v2::SignedSemanticGenerationReceiptV1;
use codex_hepta_compact_engine::durable_v2::TokenizationReceiptV1;
use codex_hepta_compact_engine::durable_v2::TrustEnrollmentV1;
use codex_hepta_compact_engine::durable_v2::TrustedCompactionEvaluatorV1;
use codex_hepta_compact_engine::durable_v2::TrustedCompactionProofRequestV1;
use codex_hepta_compact_engine::durable_v2::TrustedRetentionSelectorV1;
use codex_hepta_compact_engine::durable_v2::TrustedSemanticGeneratorV1;
use codex_hepta_compact_engine::durable_v2::TrustedTokenizerV1;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionPublicationV1;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionTrustRegistryV1;
use codex_hepta_compact_engine::durable_v2::build_qualified_candidate;
use codex_hepta_compact_engine::durable_v2::compaction_input_manifest_digest;
use codex_hepta_compact_engine::durable_v2::compaction_qualification_digest;
use codex_hepta_compact_engine::durable_v2::prove_compaction;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("valid generation: {error}"))
}

fn revision(value: u64) -> Revision {
    Revision::new(value).unwrap_or_else(|error| panic!("valid revision: {error}"))
}

fn enrollment(
    role: CompactionTrustRoleV1,
    key_id: &str,
    signing_key: &SigningKey,
    now: u64,
) -> TrustEnrollmentV1 {
    TrustEnrollmentV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        role,
        key_id: id(key_id),
        trust_epoch: 1,
        valid_from_unix_seconds: now - 100,
        valid_until_unix_seconds: now + 10_000,
        revoked_at_unix_seconds: None,
        predecessor_key_digest: None,
        implementation_digest: digest(&format!("{key_id}:implementation")),
        attestation_digest: digest(&format!("{key_id}:attestation")),
        verifying_key: signing_key.verifying_key().to_bytes(),
    }
}

pub(super) struct ProductTrustFixture {
    pub(super) now: u64,
    pub(super) root: SigningKey,
    selector_key: SigningKey,
    generator_key: SigningKey,
    tokenizer_key: SigningKey,
    evaluator_key: SigningKey,
    selector: TrustedRetentionSelectorV1,
    generator: TrustedSemanticGeneratorV1,
    tokenizer: TrustedTokenizerV1,
    evaluator: TrustedCompactionEvaluatorV1,
    pub(super) registry: VerifiedCompactionTrustRegistryV1,
    pub(super) manifest_bytes: Vec<u8>,
}

impl ProductTrustFixture {
    pub(super) fn new(owner_id: &StableId, now: u64) -> Self {
        let root = SigningKey::from_bytes(&[29_u8; 32]);
        let selector_key = SigningKey::from_bytes(&[31_u8; 32]);
        let generator_key = SigningKey::from_bytes(&[37_u8; 32]);
        let tokenizer_key = SigningKey::from_bytes(&[41_u8; 32]);
        let evaluator_key = SigningKey::from_bytes(&[43_u8; 32]);
        let selector = TrustedRetentionSelectorV1 {
            enrollment: enrollment(
                CompactionTrustRoleV1::RetentionSelector,
                "selector:e2e:key",
                &selector_key,
                now,
            ),
        };
        let generator = TrustedSemanticGeneratorV1 {
            enrollment: enrollment(
                CompactionTrustRoleV1::SemanticGenerator,
                "generator:e2e:key",
                &generator_key,
                now,
            ),
        };
        let tokenizer = TrustedTokenizerV1 {
            enrollment: enrollment(
                CompactionTrustRoleV1::Tokenizer,
                "tokenizer:e2e:key",
                &tokenizer_key,
                now,
            ),
            tokenizer_digest: digest("tokenizer:e2e"),
        };
        let evaluator = TrustedCompactionEvaluatorV1 {
            enrollment: enrollment(
                CompactionTrustRoleV1::Evaluator,
                "evaluator:e2e:key",
                &evaluator_key,
                now,
            ),
            evaluator_id: id("evaluator:e2e:independent"),
        };
        let mut manifest = SignedCompactionTrustManifestV1 {
            schema_version: 1,
            owner_id: owner_id.clone(),
            sequence: 1,
            predecessor_manifest_digest: None,
            valid_from_unix_seconds: now - 100,
            valid_until_unix_seconds: now + 10_000,
            entries: vec![
                CompactionTrustedPrincipalV1 {
                    enrollment: selector.enrollment.clone(),
                    principal_id: id("principal:e2e:selector"),
                    subject_id: id("subject:e2e:selector"),
                    artifact_digest: selector.enrollment.implementation_digest,
                },
                CompactionTrustedPrincipalV1 {
                    enrollment: generator.enrollment.clone(),
                    principal_id: id("principal:e2e:generator"),
                    subject_id: id("subject:e2e:generator"),
                    artifact_digest: digest("model:e2e"),
                },
                CompactionTrustedPrincipalV1 {
                    enrollment: tokenizer.enrollment.clone(),
                    principal_id: id("principal:e2e:tokenizer"),
                    subject_id: id("subject:e2e:tokenizer"),
                    artifact_digest: tokenizer.tokenizer_digest,
                },
                CompactionTrustedPrincipalV1 {
                    enrollment: evaluator.enrollment.clone(),
                    principal_id: id("principal:e2e:evaluator"),
                    subject_id: evaluator.evaluator_id.clone(),
                    artifact_digest: digest("evaluation-profile:e2e"),
                },
            ],
            signature: [0_u8; 64],
        };
        manifest.signature = root
            .sign(
                &manifest
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("manifest signing bytes: {error:?}")),
            )
            .to_bytes();
        let manifest_bytes = manifest
            .encode()
            .unwrap_or_else(|error| panic!("canonical manifest: {error:?}"));
        let registry = VerifiedCompactionTrustRegistryV1::verify(
            root.verifying_key().to_bytes(),
            &manifest_bytes,
        )
        .unwrap_or_else(|error| panic!("verified registry: {error:?}"));
        Self {
            now,
            root,
            selector_key,
            generator_key,
            tokenizer_key,
            evaluator_key,
            selector,
            generator,
            tokenizer,
            evaluator,
            registry,
            manifest_bytes,
        }
    }
}

fn snapshot_key(compact_generation: u64, frontier: u64) -> CognitiveSnapshotKeyV1 {
    CognitiveSnapshotKeyV1::new(LaneCGenerationVectorV1 {
        scope_id: id("scope:e2e"),
        purpose_id: id("purpose:e2e"),
        memory_ledger_frontier: frontier,
        knowledge_fact_frontier: frontier,
        tombstone_frontier: frontier.saturating_sub(1),
        source_ledger_frontier: frontier,
        knowledge_graph_generation: generation(frontier),
        compact_checkpoint_generation: generation(compact_generation),
        prompt_registry_revision: revision(frontier),
        retrieval_profile_digest: codex_hepta_memory::sqlite_owner_retrieval_policy_v1()
            .unwrap_or_else(|error| panic!("existing retrieval policy: {error:?}"))
            .digest(),
        encoder_preprocessor_digest: digest("encoder:e2e"),
        authority_epoch: frontier,
        model_digest: digest("model:e2e"),
        tokenizer_digest: digest("tokenizer:e2e"),
        template_digest: digest("template:e2e"),
        tool_schema_digest: digest("tools:e2e"),
    })
    .unwrap_or_else(|error| panic!("snapshot key: {error:?}"))
}

fn record(record_id: &str, revision_value: u64) -> MemoryRecord {
    MemoryRecord {
        record_id: id(record_id),
        revision: revision(revision_value),
        kind: MemoryKind::Fact,
        content_digest: digest(&format!("{record_id}:content:{revision_value}")),
        predecessor_digest: None,
        citations: Vec::new(),
        state: RecordState::Live,
    }
}

fn tokenization_receipt(
    fixture: &ProductTrustFixture,
    subject_digest: Digest32,
    encoded_bytes: u64,
    token_count: u64,
) -> TokenizationReceiptV1 {
    let mut receipt = TokenizationReceiptV1 {
        subject_digest,
        tokenizer_digest: fixture.tokenizer.tokenizer_digest,
        tokenizer_implementation_digest: fixture.tokenizer.enrollment.implementation_digest,
        encoded_bytes,
        token_count,
        signature: [0_u8; 64],
    };
    receipt.signature = fixture
        .tokenizer_key
        .sign(&receipt.signing_bytes())
        .to_bytes();
    receipt
}

pub(super) fn sealed_publication(
    fixture: &ProductTrustFixture,
    record_ids: &[&str],
    compact_generation: u64,
    checkpoint_generation: u64,
    predecessor: Option<Digest32>,
    nonce_label: &str,
) -> VerifiedCompactionPublicationV1 {
    let source_snapshot = snapshot_key(compact_generation, checkpoint_generation + 20);
    let mut inputs = Vec::with_capacity(record_ids.len());
    let mut heads = BTreeMap::<StableId, MemoryRecord>::new();
    for (index, record_id) in record_ids.iter().enumerate() {
        let record = record(record_id, 1);
        heads.insert(record.record_id.clone(), record.clone());
        inputs.push(CompactionInputRecordV2 {
            tokenization_receipt: tokenization_receipt(fixture, record.record_digest(), 64, 8),
            retention_reason_digest: digest(&format!("reason:{record_id}")),
            record,
            retention_priority: u32::try_from(record_ids.len() - index)
                .unwrap_or_else(|error| panic!("priority: {error:?}")),
            encoded_bytes: 64,
            token_count: 8,
        });
    }
    let source_memory_snapshot: CognitiveSnapshot = build_snapshot(
        generation(checkpoint_generation + 20),
        heads.into_values().collect(),
    )
    .unwrap_or_else(|error| panic!("source memory snapshot: {error:?}"));
    let policy = CompactionPolicyV2 {
        policy_id: id("policy:e2e"),
        algorithm_digest: digest("algorithm:e2e"),
        compatibility_digest: digest("compatibility:e2e"),
        tokenizer_digest: fixture.tokenizer.tokenizer_digest,
        tokenizer_implementation_digest: fixture.tokenizer.enrollment.implementation_digest,
        maximum_retained_records: u32::try_from(record_ids.len())
            .unwrap_or_else(|error| panic!("record limit: {error:?}")),
        maximum_retained_bytes: u64::try_from(record_ids.len())
            .unwrap_or_else(|error| panic!("records: {error:?}"))
            * 64,
        maximum_retained_tokens: u64::try_from(record_ids.len())
            .unwrap_or_else(|error| panic!("records: {error:?}"))
            * 8,
        maximum_payload_bytes: 4_096,
        maximum_payload_tokens: 512,
        protected_record_ids: vec![id(record_ids[0])],
    };
    let mut selection_receipt = SignedRetentionSelectionReceiptV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        key_id: fixture.selector.enrollment.key_id.clone(),
        trust_epoch: 1,
        issued_at_unix_seconds: fixture.now - 10,
        expires_at_unix_seconds: fixture.now + 1_000,
        nonce: digest(&format!("{nonce_label}:selection")),
        source_snapshot_digest: source_snapshot.vector_digest,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        policy_digest: policy.digest(),
        input_manifest_digest: compaction_input_manifest_digest(&inputs),
        tokenizer_key_id: fixture.tokenizer.enrollment.key_id.clone(),
        tokenizer_trust_epoch: 1,
        tokenizer_key_digest: fixture.tokenizer.enrollment.key_digest(),
        signature: [0_u8; 64],
    };
    selection_receipt.signature = fixture
        .selector_key
        .sign(&selection_receipt.signing_bytes())
        .to_bytes();

    let payload = format!("checkpoint:{nonce_label}:{}", record_ids.join(",")).into_bytes();
    let payload_digest = Digest32::of_bytes(&payload);
    let payload_tokenization_receipt = tokenization_receipt(
        fixture,
        payload_digest,
        u64::try_from(payload.len()).unwrap_or_else(|error| panic!("payload bytes: {error:?}")),
        u64::try_from(payload.len()).unwrap_or_else(|error| panic!("payload tokens: {error:?}")),
    );
    let mut semantic_payload = CompactionSemanticPayloadV2 {
        source_snapshot_digest: source_snapshot.vector_digest,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        payload_digest,
        payload,
        generator_implementation_digest: fixture.generator.enrollment.implementation_digest,
        generator_receipt_digest: digest("placeholder"),
        tokenizer_digest: fixture.tokenizer.tokenizer_digest,
        encoded_bytes: payload_tokenization_receipt.encoded_bytes,
        token_count: payload_tokenization_receipt.token_count,
        tokenization_receipt: payload_tokenization_receipt,
    };
    let mut generation_receipt = SignedSemanticGenerationReceiptV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        key_id: fixture.generator.enrollment.key_id.clone(),
        trust_epoch: 1,
        issued_at_unix_seconds: fixture.now - 9,
        expires_at_unix_seconds: fixture.now + 1_000,
        nonce: digest(&format!("{nonce_label}:generation")),
        source_snapshot_digest: source_snapshot.vector_digest,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        policy_digest: policy.digest(),
        selection_receipt_digest: selection_receipt.receipt_digest(),
        payload_digest,
        tokenizer_key_id: fixture.tokenizer.enrollment.key_id.clone(),
        tokenizer_trust_epoch: 1,
        tokenizer_key_digest: fixture.tokenizer.enrollment.key_digest(),
        tokenization_receipt_digest: semantic_payload.tokenization_receipt.receipt_digest(),
        signature: [0_u8; 64],
    };
    generation_receipt.signature = fixture
        .generator_key
        .sign(&generation_receipt.signing_bytes())
        .to_bytes();
    semantic_payload.generator_receipt_digest = generation_receipt.receipt_digest();

    let candidate = build_qualified_candidate(QualifiedCandidateBuildRequestV1 {
        source_snapshot: source_snapshot.clone(),
        source_memory_snapshot: &source_memory_snapshot,
        generation: generation(checkpoint_generation),
        predecessor_checkpoint_digest: predecessor,
        policy: &policy,
        semantic_payload: &semantic_payload,
        selector: &fixture.selector,
        selection_receipt: &selection_receipt,
        generator: &fixture.generator,
        generation_receipt: &generation_receipt,
        tokenizer: &fixture.tokenizer,
        inputs: inputs.clone(),
        verification_time_unix_seconds: fixture.now,
    })
    .unwrap_or_else(|error| panic!("qualified candidate: {error:?}"));
    let mut qualification = CompactionQualificationV2 {
        tokenizer_implementation_digest: fixture.tokenizer.enrollment.implementation_digest,
        tokenizer_attestation_digest: fixture.tokenizer.enrollment.attestation_digest,
        tokenizer_key_digest: fixture.tokenizer.enrollment.key_digest(),
        evaluator_id: fixture.evaluator.evaluator_id.clone(),
        evaluator_implementation_digest: fixture.evaluator.enrollment.implementation_digest,
        evaluation_artifact_digest: digest(&format!("{nonce_label}:evaluation")),
        attestation_digest: fixture.evaluator.enrollment.attestation_digest,
        retained_query_suite_digest: digest(&format!("{nonce_label}:queries")),
        reconstruction_obligation_digest: digest(&format!("{nonce_label}:reconstruction")),
        contradiction_holdout_digest: digest(&format!("{nonce_label}:contradiction")),
        retained_queries_passed: true,
        reconstruction_passed: true,
        contradictions_preserved: true,
        deletion_non_resurrection_passed: true,
        signature: [0_u8; 64],
    };
    qualification.signature = fixture
        .evaluator_key
        .sign(&qualification.signing_bytes(candidate.candidate_digest()))
        .to_bytes();
    let mut evaluation_receipt = SignedCompactionEvaluationReceiptV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        key_id: fixture.evaluator.enrollment.key_id.clone(),
        trust_epoch: 1,
        issued_at_unix_seconds: fixture.now - 5,
        expires_at_unix_seconds: fixture.now + 1_000,
        nonce: digest(&format!("{nonce_label}:evaluation-receipt")),
        candidate_digest: candidate.candidate_digest(),
        qualification_digest: compaction_qualification_digest(
            candidate.candidate_digest(),
            &qualification,
        ),
        signature: [0_u8; 64],
    };
    evaluation_receipt.signature = fixture
        .evaluator_key
        .sign(&evaluation_receipt.signing_bytes())
        .to_bytes();
    let proof = prove_compaction(TrustedCompactionProofRequestV1 {
        candidate: &candidate,
        evaluator: &fixture.evaluator,
        qualification: qualification.clone(),
        evaluation_receipt: &evaluation_receipt,
        verification_time_unix_seconds: fixture.now,
    })
    .unwrap_or_else(|error| panic!("qualified proof: {error:?}"));
    proof
        .witness
        .verify_proof(&proof.proof)
        .unwrap_or_else(|error| panic!("proof reconstruction: {error:?}"));

    let mut token_accounting_receipt = SignedCompactionTokenAccountingV1 {
        schema_version: 1,
        key_id: fixture.tokenizer.enrollment.key_id.clone(),
        trust_epoch: 1,
        issued_at_unix_seconds: fixture.now - 4,
        expires_at_unix_seconds: fixture.now + 1_000,
        nonce: digest(&format!("{nonce_label}:token-batch")),
        source_snapshot_digest: source_snapshot.vector_digest,
        source_memory_snapshot_digest: source_memory_snapshot.snapshot_digest,
        policy_digest: policy.digest(),
        input_manifest_digest: compaction_input_manifest_digest(&inputs),
        payload_digest,
        payload_tokenization_receipt_digest: semantic_payload.tokenization_receipt.receipt_digest(),
        signature: [0_u8; 64],
    };
    token_accounting_receipt.signature = fixture
        .tokenizer_key
        .sign(
            &token_accounting_receipt
                .signing_bytes()
                .unwrap_or_else(|error| panic!("token batch signing bytes: {error:?}")),
        )
        .to_bytes();

    VerifiedCompactionPublicationV1::verify(
        CompactionPublicationRequestV1 {
            source_snapshot,
            source_memory_snapshot,
            generation: generation(checkpoint_generation),
            predecessor_checkpoint_digest: predecessor,
            evidence: CompactionPublicationEvidenceV1 {
                policy,
                semantic_payload,
                inputs,
                selection_receipt,
                generation_receipt,
                token_accounting_receipt,
                qualification,
                evaluation_receipt,
            },
        },
        &fixture.registry,
        fixture.now,
    )
    .unwrap_or_else(|error| panic!("sealed publication: {error:?}"))
}

use std::fs;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread::ThreadId;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityToken;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_cognitive_store::ProductionDurableWriter;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use sqlx::Row;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

use crate::AgentdConfig;
use crate::AgentdProductionWriterHost;
use crate::AgentdPromptPipelineOwner;
use crate::CurrentMemoryRetrievalContext;
use crate::OwnerCompactRetrievalContext;
use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

pub(super) fn actual_now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_else(|error| panic!("test wall clock: {error:?}"))
        .as_secs()
}

pub(super) struct ExternalFixture {
    owner: AgentId,
    context: Mutex<RetrievalExecutionContextV1>,
    threads: Mutex<Vec<ThreadId>>,
}

impl ExternalFixture {
    pub(super) fn context(&self) -> RetrievalExecutionContextV1 {
        self.context
            .lock()
            .unwrap_or_else(|error| panic!("fixture context: {error:?}"))
            .clone()
    }

    pub(super) fn replace(&self, context: RetrievalExecutionContextV1) {
        context
            .validate()
            .unwrap_or_else(|error| panic!("valid explicit external fixture: {error:?}"));
        *self
            .context
            .lock()
            .unwrap_or_else(|error| panic!("fixture context: {error:?}")) = context;
    }

    pub(super) fn threads(&self) -> Vec<ThreadId> {
        self.threads
            .lock()
            .unwrap_or_else(|error| panic!("fixture call threads: {error:?}"))
            .clone()
    }
}

impl CurrentMemoryRetrievalContext for ExternalFixture {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("external fixture owner or generation mismatch".to_string());
        }
        self.threads
            .lock()
            .unwrap_or_else(|error| panic!("fixture call threads: {error:?}"))
            .push(std::thread::current().id());
        Ok(self.context())
    }
}

pub(super) fn context_from_publication(
    publication: &VerifiedCompactionPublicationV1,
    use_resulting_generation: bool,
) -> RetrievalExecutionContextV1 {
    let mut vector = publication.candidate().source_snapshot().vector.clone();
    if use_resulting_generation {
        vector.compact_checkpoint_generation = publication.candidate().checkpoint().generation;
    }
    // Only the external provider is a test fixture. The Compact selection,
    // signed publication, durable owner, lease and live writer below are real.
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector.clone(),
        objective_digest: digest("fixture:external-objective"),
        approved_context_digest: publication.candidate().source_memory_snapshot_digest(),
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: sqlite_owner_retrieval_policy_v1()
            .unwrap_or_else(|error| panic!("existing retrieval policy: {error:?}")),
        engram_snapshot: EngramSnapshotV1::new(
            vector.digest(),
            digest("fixture:external-engram"),
            Vec::new(),
            Vec::new(),
        )
        .unwrap_or_else(|error| panic!("valid explicitly external graph: {error:?}")),
        dynamics_policy: EngramDynamicsPolicyV1::product_default()
            .unwrap_or_else(|error| panic!("existing dynamics: {error:?}")),
    };
    context
        .validate()
        .unwrap_or_else(|error| panic!("valid complete external context: {error:?}"));
    context
}

pub(super) struct Fixture {
    _temp: TempDir,
    pub(super) config: Option<AgentdConfig>,
    pub(super) owner: AgentId,
    pub(super) writer: Arc<AgentdProductionWriterHost>,
    pub(super) store: Arc<CognitiveStore>,
    pub(super) compact: Arc<AgentdCompactionCheckpointHostV1>,
    pub(super) external: Arc<ExternalFixture>,
    pub(super) authority_live: Arc<AtomicBool>,
    pub(super) first: VerifiedCompactionPublicationV1,
    trust: ProductTrustFixture,
    observer: SqlitePool,
}

impl Fixture {
    pub(super) async fn new(publish: bool) -> Self {
        Self::with_authority_epoch(publish, /*authority_epoch*/ 13).await
    }

    #[cfg(test)]
    pub(super) async fn with_authority_epoch(publish: bool, authority_epoch: u64) -> Self {
        let temp = TempDir::new().expect("temporary real owner");
        let root = temp
            .path()
            .canonicalize()
            .expect("canonical temporary root");
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        fs::create_dir(&workspace).expect("workspace");
        let owner = AgentId::parse("00000000-0000-4000-8000-00000000ca11")
            .expect("actual fixture Agent id");
        let binding =
            WorkspaceBinding::new(workspace.clone(), &fleet_root).expect("workspace binding");
        let manifest = AgentManifest::new(owner.clone(), binding, ResourceBudget::local_default())
            .expect("Agent manifest");
        let record = registry.register(manifest).expect("register Agent");
        registry
            .compare_and_transition(&owner, 0, AgentLifecycle::Starting)
            .expect("starting generation");
        let config = AgentdConfig::load(
            fleet_path,
            owner.clone(),
            1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("real Agentd configuration");
        let store = DurableCognitiveStore::open(&config.identity().layout)
            .await
            .expect("initial real cognitive owner");
        let now = actual_now();
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"compact-current-test-authority"),
            authority_epoch,
            17,
            now + 300,
            ProductionAuthorityToken::from_verified_bytes(b"compact-current-test-fence".to_vec())
                .expect("external fixture authority token"),
        )
        .expect("fixture authority lease");
        let authority_live = Arc::new(AtomicBool::new(true));
        let live = Arc::clone(&authority_live);
        let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
            move |lease: &ProductionAuthorityLease, expected: &AgentId| -> Result<(), String> {
                if !live.load(Ordering::SeqCst) {
                    return Err("fixture production authority revoked".to_string());
                }
                if lease.agent_id != *expected
                    || lease.grant_digest
                        != Sha256Digest::for_bytes(b"compact-current-test-authority")
                {
                    return Err("fixture production authority mismatch".to_string());
                }
                Ok(())
            },
        );
        let predecessor = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority.clone(),
            Arc::clone(&verifier),
            "compact-current:writer",
            1,
        )
        .await
        .expect("original production writer");
        let retained = predecessor
            .recovery_anchor()
            .await
            .expect("independent exact cut");
        drop(predecessor);
        store.close().await;
        let writer = Arc::new(
            AgentdProductionWriterHost::open_with_recovery(
                &config,
                CognitiveRecoveryRequirement::ExactCurrentCut(&retained),
                authority,
                verifier,
                "compact-current:writer",
                1,
            )
            .await
            .expect("real exact-cut production host"),
        );
        assert_eq!(
            writer
                .writer()
                .recovery_anchor()
                .await
                .expect("current cut"),
            retained
        );
        let store = match writer.cognitive_runtime() {
            CognitiveRuntime::Available(store) => store,
            _ => panic!("the recovered runtime must be available"),
        };
        let trust = ProductTrustFixture::new(&id(owner.as_str()), now);
        let database_url = format!("sqlite://{}", root.join("compact.db").display());
        let compact = Arc::new(
            AgentdCompactionCheckpointHostV1::open(
                Arc::clone(&writer),
                &database_url,
                trust.root.verifying_key().to_bytes(),
                std::slice::from_ref(&trust.manifest_bytes),
                "compact-current:owner",
                1,
                now + 240,
                now,
            )
            .await
            .expect("real existing Compact owner"),
        );
        let first = sealed_publication(&trust, &["memory:async-current"], 1, 1, None, "first");
        if publish {
            compact
                .publish_checkpoint("first", &first, now + 500, now)
                .await
                .expect("real committed publication");
        }
        let external = Arc::new(ExternalFixture {
            owner: owner.clone(),
            context: Mutex::new(context_from_publication(&first, true)),
            threads: Mutex::new(Vec::new()),
        });
        let observer = crate::sqlite_test_fixture::open_test_fixture_pool(
            SqlitePoolOptions::new().max_connections(1),
            database_url
                .parse::<SqliteConnectOptions>()
                .expect("SQLite observation URL")
                .read_only(true),
        )
        .await
        .expect("read-only original owner observer");
        Self {
            _temp: temp,
            config: Some(config),
            owner,
            writer,
            store,
            compact,
            external,
            authority_live,
            first,
            trust,
            observer,
        }
    }

    pub(super) fn external_provider(&self) -> Arc<dyn CurrentMemoryRetrievalContext> {
        self.external.clone()
    }

    pub(super) fn prompt_owner(&self) -> Arc<AgentdPromptPipelineOwner> {
        let registry_path = self._temp.path().join("prompt-registry");
        let runtime_path = self._temp.path().join("prompt-runtime");
        let target = self
            .first
            .candidate()
            .source_snapshot()
            .vector
            .prompt_registry_revision;
        let mut registry = DurablePromptRegistry::open_state_dir(&registry_path, 64)
            .unwrap_or_else(|error| panic!("actual durable Prompt registry: {error:?}"));
        // Advance only through its real registration API before handing the
        // sole owner to the product pipeline. No manifest is relabelled.
        for index in 0..target.get() {
            if registry
                .registry()
                .unwrap_or_else(|error| panic!("Prompt state: {error:?}"))
                .revision()
                == target
            {
                break;
            }
            registry
                .register_factor(PromptFactor {
                    factor_id: id(&format!("factor:compact-current:{index}")),
                    proposer_id: id("proposer:compact-current"),
                    semantic_version: id("v1"),
                    semantic_purpose: "compose actual CURRENT owners".to_string(),
                    authority_class: "registered_prompt_factor".to_string(),
                    eligible_objective_dimensions: vec![id("dimension:truth")],
                    content_digest: digest(&format!("prompt:compact-current:{index}")),
                    source: FactorSource::GovernedInternal,
                    lifecycle: Lifecycle::Draft,
                })
                .unwrap_or_else(|error| panic!("actual Prompt registration: {error:?}"));
        }
        assert_eq!(
            registry
                .registry()
                .unwrap_or_else(|error| panic!("Prompt state: {error:?}"))
                .revision(),
            target
        );
        drop(registry);
        let pipeline =
            AgentdPromptPipelineOwner::open_state_dirs(&registry_path, &runtime_path, 64)
                .unwrap_or_else(|error| {
                    panic!("retain that exact original Prompt owner: {error:?}")
                });
        assert_eq!(
            pipeline
                .current_registry()
                .unwrap_or_else(|error| panic!("Prompt CURRENT: {error:?}"))
                .revision,
            target
        );
        Arc::new(pipeline)
    }

    pub(super) async fn provider(&self) -> Arc<dyn CurrentMemoryRetrievalContext> {
        Arc::new(
            OwnerCompactRetrievalContext::new(
                self.external_provider(),
                Arc::clone(&self.compact),
                &self.owner,
                1,
            )
            .await
            .unwrap_or_else(|error| panic!("actual async Compact composition: {error:?}")),
        )
    }

    pub(super) async fn publish_second(&self) -> VerifiedCompactionPublicationV1 {
        let publication = sealed_publication(
            &self.trust,
            &["memory:async-successor"],
            1,
            2,
            Some(self.first.candidate().checkpoint().checkpoint_digest),
            "second",
        );
        self.compact
            .publish_checkpoint("second", &publication, self.trust.now + 500, actual_now())
            .await
            .unwrap_or_else(|error| panic!("real successor publication: {error:?}"));
        publication
    }

    pub(super) async fn revoke_evaluator(&self) {
        let now = actual_now();
        let mut manifest = self.trust.registry.manifest().clone();
        manifest.sequence = 2;
        manifest.predecessor_manifest_digest = Some(self.trust.registry.manifest_digest());
        manifest
            .entries
            .iter_mut()
            .find(|entry| entry.enrollment.role == CompactionTrustRoleV1::Evaluator)
            .unwrap_or_else(|| panic!("original evaluator"))
            .enrollment
            .revoked_at_unix_seconds = Some(now);
        manifest.signature = self
            .trust
            .root
            .sign(
                &manifest
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("manifest bytes: {error:?}")),
            )
            .to_bytes();
        self.compact
            .install_successor_manifest(
                &manifest
                    .encode()
                    .unwrap_or_else(|error| panic!("canonical manifest: {error:?}")),
                now,
            )
            .await
            .unwrap_or_else(|error| panic!("actual signed revocation: {error:?}"));
    }

    pub(super) async fn snapshot(&self) -> OwnerSnapshot {
        snapshot(&self.observer).await
    }
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct OwnerSnapshot {
    schema: Vec<(String, String, String, Option<String>)>,
    tables: Vec<(String, Vec<String>, Vec<Vec<String>>)>,
}

fn sql_identifier(name: &str) -> String {
    format!("\"{}\"", name.replace('"', "\"\""))
}

// Capture every application table and each exact SQLite value, including the
// complete outbox, admissions, lease, manifest, nonce and source-retention rows.
// No DDL, DML or schema/trigger disablement is used by this observer.
async fn snapshot(pool: &SqlitePool) -> OwnerSnapshot {
    let schema = sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema
         WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .unwrap_or_else(|error| panic!("complete application schema: {error:?}"));
    let names: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM sqlite_schema
         WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
    )
    .fetch_all(pool)
    .await
    .unwrap_or_else(|error| panic!("application tables: {error:?}"));
    let mut tables = Vec::with_capacity(names.len());
    for name in names {
        let mut column_query = sqlx::QueryBuilder::<sqlx::Sqlite>::new("PRAGMA table_info(");
        column_query.push(sql_identifier(&name)).push(")");
        let columns: Vec<String> = column_query
            .build()
            .fetch_all(pool)
            .await
            .unwrap_or_else(|error| panic!("application columns: {error:?}"))
            .into_iter()
            .map(|row| {
                row.try_get("name")
                    .unwrap_or_else(|error| panic!("column name: {error:?}"))
            })
            .collect();
        assert!(!columns.is_empty());
        let mut row_query = sqlx::QueryBuilder::<sqlx::Sqlite>::new("SELECT ");
        for (index, column) in columns.iter().enumerate() {
            if index != 0 {
                row_query.push(", ");
            }
            row_query
                .push("quote(")
                .push(sql_identifier(column))
                .push(")");
        }
        row_query.push(" FROM ").push(sql_identifier(&name));
        let mut rows: Vec<Vec<String>> = row_query
            .build()
            .fetch_all(pool)
            .await
            .unwrap_or_else(|error| panic!("complete application rows: {error:?}"))
            .into_iter()
            .map(|row| {
                (0..columns.len())
                    .map(|index| {
                        row.try_get(index)
                            .unwrap_or_else(|error| panic!("exact SQLite value: {error:?}"))
                    })
                    .collect()
            })
            .collect();
        rows.sort();
        tables.push((name, columns, rows));
    }
    OwnerSnapshot { schema, tables }
}
