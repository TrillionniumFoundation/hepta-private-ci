use super::*;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::PromptFactorGraphSourceV1;
use codex_hepta_prompt_registry::PromptFactorRelation;
use codex_hepta_prompt_registry::PromptFactorRelationKind;
use codex_hepta_prompt_registry::PromptRegistry;
use codex_hepta_prompt_registry::final_use_admission_binding;
use codex_hepta_prompt_registry::final_use_revoke_binding;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use rand::TryRngCore;
use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

struct RegistryFixture {
    registry: DurablePromptRegistry,
    authority: FinalUseAuthority,
    signing_key: SigningKey,
    _directory: tempfile::TempDir,
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn now_unix_ms() -> TestResult<u64> {
    Ok(u64::try_from(
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
    )?)
}

fn signed_grant(
    signing_key: &SigningKey,
    grant_id: &str,
    binding: FinalUseBinding,
) -> TestResult<SignedFinalUseGrant> {
    let now = now_unix_ms()?;
    let mut rng = rand::rngs::OsRng;
    let words = [
        rng.try_next_u64()?,
        rng.try_next_u64()?,
        rng.try_next_u64()?,
        rng.try_next_u64()?,
    ];
    let nonce = std::array::from_fn(|index| words[index / 8].to_le_bytes()[index % 8]);
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:kg-tests".to_owned(),
        authority_epoch: 1,
        grant_id: grant_id.to_owned(),
        nonce,
        binding,
        not_before_unix_ms: now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: now.saturating_add(/*rhs*/ 30_000),
    };
    let signature = signing_key
        .sign(&grant.signing_bytes()?)
        .to_bytes()
        .to_vec();
    Ok(SignedFinalUseGrant { grant, signature })
}

fn conflict_relation() -> PromptFactorRelation {
    PromptFactorRelation {
        relation_id: id("relation:a:b:conflict"),
        left_factor_id: id("factor:a"),
        right_factor_id: id("factor:b"),
        kind: PromptFactorRelationKind::Conflicts,
        evidence_digest: digest("conflict-evidence"),
    }
}

fn open_registry_with_conflict() -> TestResult<(RegistryFixture, PromptRegistry)> {
    let directory = tempfile::tempdir()?;
    let mut durable = DurablePromptRegistry::open_state_dir(
        &directory.path().join("registry"),
        /*maximum_records*/ 64,
    )?;
    let signing_key = SigningKey::from_bytes(&[23; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &directory.path().join("authority"),
        "review-authority:kg-tests".to_owned(),
        signing_key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    for (factor_id, proposer) in [("factor:a", "proposer:a"), ("factor:b", "proposer:b")] {
        let factor = PromptFactor {
            factor_id: id(factor_id),
            proposer_id: id(proposer),
            semantic_version: id("v1"),
            semantic_purpose: "inspect prompt factor relationships".to_owned(),
            authority_class: "registered_prompt_factor".to_owned(),
            eligible_objective_dimensions: vec![id("dimension:truth")],
            content_digest: digest(factor_id),
            source: FactorSource::GovernedInternal,
            lifecycle: Lifecycle::Draft,
        };
        durable.register_factor(factor.clone())?;
        let scope = digest("scope:kg-tests");
        let evidence = digest("admission");
        let binding =
            final_use_admission_binding(&factor, &id("reviewer:independent"), scope, evidence)?;
        let signed = signed_grant(
            &signing_key,
            &format!("admission:kg-tests:{factor_id}"),
            binding,
        )?;
        durable.admit_factor_final_use(&authority, &signed, &factor.factor_id, scope, evidence)?;
    }

    // The durable owner admits factors; relations are derived on an owned
    // projection snapshot through the public API, as in the optimizer.
    let mut registry = durable.registry()?.clone();
    registry.register_factor_relation(conflict_relation())?;
    Ok((
        RegistryFixture {
            registry: durable,
            authority,
            signing_key,
            _directory: directory,
        },
        registry,
    ))
}

// Test-local owner retains the real durable registry and authority. The source
// assertions consume its public read snapshot; no raw production admission API
// or conversion between Current and Source KG generations is introduced.
struct SourceRegistryFixture {
    owner: RegistryFixture,
    snapshot: PromptRegistry,
}

impl SourceRegistryFixture {
    fn factor_graph_source_v1(&self) -> PromptFactorGraphSourceV1 {
        self.snapshot.factor_graph_source_v1()
    }

    fn revision(&self) -> Revision {
        self.snapshot.revision()
    }

    fn revoke_factor(&mut self, factor_id: &StableId) -> TestResult<()> {
        let actor_id = id("reviewer:independent");
        let scope = digest("scope:kg-revocation");
        let reason = digest("revocation:kg-tests");
        let cutoff_unix_ms = now_unix_ms()?;
        let factor = self
            .owner
            .registry
            .registry()?
            .factor(factor_id)
            .ok_or("registered factor is missing")?;
        let binding = final_use_revoke_binding(factor, &actor_id, scope, reason, cutoff_unix_ms)?;
        let signed = signed_grant(
            &self.owner.signing_key,
            &format!("revocation:kg-tests:{factor_id}"),
            binding,
        )?;
        self.owner.registry.revoke_factor_final_use(
            &self.owner.authority,
            &signed,
            factor_id,
            &actor_id,
            scope,
            reason,
            cutoff_unix_ms,
        )?;
        self.snapshot = self.owner.registry.registry()?.clone();
        assert!(matches!(
            self.snapshot.register_factor_relation(conflict_relation()),
            Err(codex_hepta_prompt_registry::Error::FactorNotAdmitted(factor))
                if factor == factor_id.as_str()
        ));
        Ok(())
    }
}

fn registry_with_conflict() -> SourceRegistryFixture {
    let (owner, snapshot) =
        open_registry_with_conflict().expect("admit original source factors through durable owner");
    SourceRegistryFixture { owner, snapshot }
}

#[test]
fn registry_factor_relations_use_the_canonical_generation_and_query_kernel() {
    let registry = registry_with_conflict();
    let source = registry.factor_graph_source_v1();
    let projection = build_prompt_factor_projection_v1(
        Generation::new(1).expect("generation"),
        digest("generation-vector"),
        &source,
    )
    .expect("projection");
    projection.validate().expect("valid projection");
    assert_eq!(projection.generation.nodes.len(), 2);
    assert_eq!(projection.generation.edges.len(), 1);
    assert_eq!(
        projection.generation.edges[0].identity.relation,
        KnowledgeRelationKindV2::PromptConflicts
    );

    let result = crate::source16d_v1::query_relations(
        &projection.generation,
        crate::source16d_v1::KnowledgeRelationQueryV2 {
            query_id: id("query:prompt-factor-conflict"),
            generation_digest: projection.generation.generation_digest,
            seed_node_ids: vec![id("factor:a"), id("factor:b")],
            relation_kinds: vec![KnowledgeRelationKindV2::PromptConflicts],
            valid_at_unix_seconds: None,
            maximum_edges: 8,
        },
    )
    .expect("query");
    assert_eq!(result.edges.len(), 1);
    assert_eq!(
        result.edges[0].supports[0].source_id,
        id("relation:a:b:conflict")
    );
    assert!(!result.authority.grants_any());
}

#[test]
fn registry_revocation_removes_prompt_relation_on_rebuild() {
    let mut registry = registry_with_conflict();
    let before = registry.factor_graph_source_v1();
    registry.revoke_factor(&id("factor:b")).expect("revoke");
    let after = registry.factor_graph_source_v1();
    assert_ne!(before.source_digest(), after.source_digest());
    assert!(after.relations().is_empty());

    let projection = build_prompt_factor_projection_v1(
        Generation::new(2).expect("generation"),
        digest("generation-vector:2"),
        &after,
    )
    .expect("projection");
    assert_eq!(projection.generation.nodes.len(), 1);
    assert!(projection.generation.edges.is_empty());
    assert_eq!(projection.registry_revision, registry.revision().get());
}

#[test]
fn source_revision_is_preserved_as_projection_support_lineage() {
    let registry = registry_with_conflict();
    let source = registry.factor_graph_source_v1();
    let projection = build_prompt_factor_projection_v1(
        Generation::new(1).expect("generation"),
        digest("generation-vector"),
        &source,
    )
    .expect("projection");
    let expected = Revision::new(source.registry_revision().get()).expect("revision");
    assert_eq!(
        projection.generation.edges[0].supports[0].source_revision,
        expected
    );
}
