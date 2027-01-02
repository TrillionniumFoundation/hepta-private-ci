//! Temporary, explicitly enrolled owners for the real product-consumer test.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_agentd::CurrentMemoryRetrievalContext;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_agentd::test_support::SeededMemory;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_learning_ledger::inspect_ledger;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramNodeV1;
use codex_hepta_memory_retrieval::EngramPopulationV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::EngramSupportV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::super::Result;

pub(super) const MAX_RECORDS: usize = 64;

pub(super) fn binding() -> Digest32 {
    Digest32::of_bytes(b"native-retrieval-learning-product-fixture-v1")
}

struct CurrentRetrieval {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
}

impl CurrentMemoryRetrievalContext for CurrentRetrieval {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> std::result::Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("retrieval fixture owner or generation differs".to_string());
        }
        Ok(self.context.clone())
    }
}

pub(super) async fn current_retrieval(
    host: &CognitiveTestHost,
    memory: &SeededMemory,
) -> Result<Arc<dyn CurrentMemoryRetrievalContext>> {
    let cut = host.retrieval_owner_snapshot().await?;
    let policy = sqlite_owner_retrieval_policy_v1()?;
    let external = Digest32::of_bytes(b"native-retrieval-fixture-external-context");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("purpose:native-retrieval-qualification")?,
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(1)?,
        prompt_registry_revision: Revision::new(1)?,
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let vector_digest = vector.digest();
    let engram_snapshot = EngramSnapshotV1::new(
        vector_digest,
        Digest32::of_bytes(b"native-retrieval-fixture-engram"),
        vec![EngramNodeV1 {
            node_id: StableId::new("node:native-retrieval-qualification")?,
            population: EngramPopulationV1::SemanticConcept,
            support: vec![EngramSupportV1 {
                record_id: StableId::new(memory.memory_id().as_str())?,
                record_revision: Revision::new(memory.revision())?,
            }],
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: vector_digest,
        }],
        Vec::new(),
    )?;
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector,
        objective_digest: Digest32::of_bytes(b"retrieve relevant verified memory"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot,
        dynamics_policy: EngramDynamicsPolicyV1::product_default()?,
    };
    context.validate()?;
    Ok(Arc::new(CurrentRetrieval {
        owner: host.agent_id().clone(),
        context,
    }))
}

pub(super) fn ledger_writer(directory: &Path) -> Result<LedgerWriter> {
    // Fixture keys authorize only these temporary files. They establish no
    // independent learning acceptance or production artifact promotion.
    let now = super::super::unix_time_ms()?;
    let scope = Digest32::of_bytes(b"native-retrieval-learning-fixture-scope");
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
    ];
    let mut signers = Vec::new();
    for (index, role) in roles.into_iter().enumerate() {
        let seed = u8::try_from(index + 31)?;
        let key = SigningKey::from_bytes(&[seed; 32]);
        let name = format!("retrieval-fixture-principal-{index}");
        signers.push(TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: StableId::new(&name)?,
                credential_chain_digest: Digest32::of_bytes(name.as_bytes()),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: now - 1_000,
                expires_at: now + 60_000,
            },
            controller_id: StableId::new(format!("retrieval-fixture-controller-{index}"))?,
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        });
    }
    let trust = LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: Digest32::of_bytes(b"retrieve relevant verified memory"),
        authority_epoch: 1,
        signers,
    };
    let key = SigningKey::from_bytes(&[91; 32]);
    let root = LearningTrustRootV1 {
        root_id: StableId::new("retrieval-fixture-root")?,
        scope_digest: scope,
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: now - 10_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: StableId::new("retrieval-fixture-distribution")?,
            generation: 1,
            effective_at: now - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = key.sign(&distribution.signing_bytes()?).to_bytes();
    let activated = activate_learning_trust(&root, distribution, None, now)?;
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(directory.join(name))
    };
    let ledger = DurableLedger::create(create("ledger")?, binding(), MAX_RECORDS)?;
    let witness = LedgerWitnessStore::create(create("witness")?, binding())?;
    let parent = File::open(directory)?;
    Ok(LedgerWriter::from_durable(
        ledger, witness, activated, &parent, &parent,
    )?)
}

/// Inspect immutable copies at the test's quiescent hook. The production
/// writer and witness remain locked by their original owner. These copies are
/// historical test evidence only; they never grant current owner authority.
pub(super) fn inspect_observed_ledger(directory: &Path) -> Result<LedgerSnapshot> {
    let ledger_path = directory.join("ledger");
    let witness_path = directory.join("witness");
    let ledger_bytes = std::fs::read(&ledger_path)?;
    let witness_bytes = std::fs::read(&witness_path)?;
    let copies = tempfile::tempdir()?;
    for (name, bytes) in [
        ("ledger", ledger_bytes.as_slice()),
        ("witness", witness_bytes.as_slice()),
    ] {
        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(copies.path().join(name))?;
        file.write_all(bytes)?;
    }
    let witness = LedgerWitnessStore::recover(
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(copies.path().join("witness"))?,
        binding(),
    )?;
    let anchor = witness.frontier()?.anchor;
    drop(witness);
    // Recovery may repair an incomplete writer tail. A copied observation must
    // already be complete, so any repair invalidates this test's evidence.
    assert_eq!(std::fs::read(copies.path().join("witness"))?, witness_bytes);
    let snapshot = inspect_ledger(
        File::open(copies.path().join("ledger"))?,
        binding(),
        MAX_RECORDS,
        anchor,
    )?;
    assert_eq!(std::fs::read(copies.path().join("ledger"))?, ledger_bytes);
    assert_eq!(std::fs::read(&ledger_path)?, ledger_bytes);
    assert_eq!(std::fs::read(&witness_path)?, witness_bytes);
    copies.close()?;
    Ok(snapshot)
}
