use super::*;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_kg::build_prompt_factor_projection_v1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::PromptFactorRelation;
use codex_hepta_prompt_registry::PromptFactorRelationKind;
use codex_hepta_prompt_registry::final_use_admission_binding;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use crate::CandidateDisposition;
use crate::OptimizationRequest;
use crate::PromptCandidate;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("id: {error:?}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn register_admitted_factor(
    registry: &mut DurablePromptRegistry,
    authority: &FinalUseAuthority,
    signing_key: &SigningKey,
    factor_id: &str,
    nonce: [u8; 32],
) {
    let factor_id = id(factor_id);
    let factor = PromptFactor {
        factor_id: factor_id.clone(),
        proposer_id: id("proposer:graph-tests"),
        semantic_version: id("semantic:v1"),
        semantic_purpose: "inspect graph evidence before selection".to_owned(),
        authority_class: "registered_prompt_factor".to_owned(),
        eligible_objective_dimensions: vec![id("dimension:truth")],
        content_digest: digest(&format!("factor-content:{factor_id}")),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    };
    registry
        .register_factor(factor.clone())
        .expect("register factor");
    let reviewer = id("reviewer:graph-tests");
    let scope = digest("scope:graph-tests");
    let evidence = digest(&format!("factor-admission:{factor_id}"));
    let binding = final_use_admission_binding(&factor, &reviewer, scope, evidence)
        .expect("factor admission binding");
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("timestamp fits");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:graph".to_owned(),
        authority_epoch: 1,
        grant_id: format!("admission:graph:{factor_id}"),
        nonce,
        binding,
        not_before_unix_ms: now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: now.saturating_add(/*rhs*/ 30_000),
    };
    let signed = SignedFinalUseGrant {
        signature: signing_key
            .sign(&grant.signing_bytes().expect("signing bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    registry
        .admit_factor_final_use(authority, &signed, &factor_id, scope, evidence)
        .expect("admit factor through final-use authority");
}

fn graph() -> PromptFactorProjectionV1 {
    let root = tempfile::tempdir().expect("fixture root");
    let mut durable = DurablePromptRegistry::open_state_dir(
        &root.path().join("registry"),
        /*maximum_records*/ 32,
    )
    .expect("registry");
    let signing_key = SigningKey::from_bytes(&[23; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &root.path().join("authority"),
        "review-authority:graph".to_owned(),
        signing_key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("final-use authority");
    for (index, factor_id) in ["factor:a", "factor:b", "factor:c"].into_iter().enumerate() {
        register_admitted_factor(
            &mut durable,
            &authority,
            &signing_key,
            factor_id,
            [u8::try_from(index + 1).expect("small fixture"); 32],
        );
    }
    // Derive the graph from factors admitted through the production boundary.
    // Relations use the public projection API on this owned snapshot.
    let mut registry = durable.registry().expect("admitted registry").clone();
    registry
        .register_factor_relation(PromptFactorRelation {
            relation_id: id("relation:a-b-conflict"),
            left_factor_id: id("factor:a"),
            right_factor_id: id("factor:b"),
            kind: PromptFactorRelationKind::Conflicts,
            evidence_digest: digest("evidence:a-b-conflict"),
        })
        .unwrap_or_else(|error| panic!("register conflict: {error:?}"));
    registry
        .register_factor_relation(PromptFactorRelation {
            relation_id: id("relation:a-c-complement"),
            left_factor_id: id("factor:a"),
            right_factor_id: id("factor:c"),
            kind: PromptFactorRelationKind::Complements,
            evidence_digest: digest("evidence:a-c-complement"),
        })
        .unwrap_or_else(|error| panic!("register complement: {error:?}"));
    registry
        .register_factor_relation(PromptFactorRelation {
            relation_id: id("relation:b-c-substitute"),
            left_factor_id: id("factor:b"),
            right_factor_id: id("factor:c"),
            kind: PromptFactorRelationKind::Substitutes,
            evidence_digest: digest("evidence:b-c-substitute"),
        })
        .unwrap_or_else(|error| panic!("register substitute: {error:?}"));
    let source = registry.factor_graph_source_v1();
    build_prompt_factor_projection_v1(
        Generation::new(/*value*/ 1).expect("generation"),
        digest("prompt-generation-vector"),
        &source,
    )
    .unwrap_or_else(|error| panic!("factor graph: {error:?}"))
}

fn candidate(name: &str, factor_id: &str, gain: i64, registry_digest: Digest32) -> PromptCandidate {
    PromptCandidate {
        candidate_id: id(name),
        factor_id: id(factor_id),
        realization_id: id(&format!("realization:{name}")),
        admitted: true,
        legal: true,
        expected_gain: FixedQ32::from_raw(gain),
        cost: 1,
        registry_digest,
        support_digest: digest(&format!("candidate-support:{name}")),
    }
}

#[test]
fn graph_conflicts_are_hard_constraints_and_receipt_binds_relation_view() {
    let factor_graph = graph();
    let registry_digest = factor_graph.registry_snapshot_digest();
    let request = OptimizationRequest {
        decision_id: id("decision:graph"),
        objective_digest: digest("objective"),
        registry_snapshot_digest: registry_digest,
        budget: 3,
        maximum_selected: 3,
        candidates: vec![
            candidate("candidate:a", "factor:a", /*gain*/ 30, registry_digest),
            candidate("candidate:b", "factor:b", /*gain*/ 20, registry_digest),
            candidate("candidate:c", "factor:c", /*gain*/ 10, registry_digest),
        ],
    };
    let receipt = optimize_with_factor_graph(request, &factor_graph)
        .unwrap_or_else(|error| panic!("graph optimize: {error:?}"));
    assert_eq!(
        receipt.portfolio.selected,
        vec![id("candidate:a"), id("candidate:c")]
    );
    assert_eq!(receipt.observed_relation_count, 3);
    assert_eq!(receipt.observed_complement_count, 1);
    assert_eq!(receipt.observed_substitute_count, 1);
    assert_eq!(receipt.observed_conflict_count, 1);
    assert!(!receipt.relation_request_digest.is_zero());
    assert_eq!(
        receipt.factor_graph_generation_digest,
        factor_graph.generation().generation_digest
    );
    assert_eq!(
        receipt.portfolio.total_expected_gain,
        FixedQ32::from_raw(/*raw*/ 40)
    );
    assert!(receipt.portfolio.decisions.iter().any(|decision| {
        decision.candidate_id == id("candidate:b")
            && decision.disposition == CandidateDisposition::GraphConflict
    }));
    receipt
        .validate()
        .unwrap_or_else(|error| panic!("bound receipt: {error:?}"));
    assert!(!receipt.authority.grants_any());
}

#[test]
fn explicit_compat_graph_receipt_binds_its_distinct_inner_profile() {
    let factor_graph = graph();
    let registry_digest = factor_graph.registry_snapshot_digest();
    let request = OptimizationRequest {
        decision_id: id("decision:compat-graph"),
        objective_digest: digest("objective"),
        registry_snapshot_digest: registry_digest,
        budget: 3,
        maximum_selected: 3,
        candidates: vec![
            candidate("candidate:a", "factor:a", /*gain*/ 30, registry_digest),
            candidate("candidate:b", "factor:b", /*gain*/ 20, registry_digest),
            candidate("candidate:c", "factor:c", /*gain*/ 10, registry_digest),
        ],
    };
    let current =
        optimize_with_factor_graph(request.clone(), &factor_graph).expect("current graph");
    let explicit = crate::compat::optimize_with_factor_graph(request, &factor_graph)
        .expect("explicit compatibility graph");
    explicit.validate().expect("compatibility graph binding");
    assert_ne!(
        explicit.portfolio.receipt_digest,
        current.portfolio.receipt_digest
    );
    assert_ne!(explicit.receipt_digest, current.receipt_digest);
    let mut same_selection = explicit;
    same_selection.portfolio.receipt_digest = current.portfolio.receipt_digest;
    same_selection.receipt_digest = current.receipt_digest;
    assert_eq!(same_selection, current);
}

#[test]
fn candidate_factor_missing_from_complete_graph_fails_closed() {
    let factor_graph = graph();
    let registry_digest = factor_graph.registry_snapshot_digest();
    let request = OptimizationRequest {
        decision_id: id("decision:missing"),
        objective_digest: digest("objective"),
        registry_snapshot_digest: registry_digest,
        budget: 1,
        maximum_selected: 1,
        candidates: vec![candidate(
            "candidate:x",
            "factor:x",
            /*gain*/ 10,
            registry_digest,
        )],
    };
    let error = match optimize_with_factor_graph(request, &factor_graph) {
        Err(error) => error,
        Ok(receipt) => panic!("missing factor: {receipt:?}"),
    };
    assert!(
        matches!(&error, Error::FactorGraph(message) if message.contains("factor:x")),
        "unexpected error: {error:?}"
    );
}

#[test]
fn registry_snapshot_drift_fails_closed_before_selection() {
    let factor_graph = graph();
    let request = OptimizationRequest {
        decision_id: id("decision:stale-registry"),
        objective_digest: digest("objective"),
        registry_snapshot_digest: digest("different-registry"),
        budget: 1,
        maximum_selected: 1,
        candidates: vec![candidate(
            "candidate:a",
            "factor:a",
            /*gain*/ 10,
            factor_graph.registry_snapshot_digest(),
        )],
    };
    let error = match optimize_with_factor_graph(request, &factor_graph) {
        Err(error) => error,
        Ok(receipt) => panic!("stale registry: {receipt:?}"),
    };
    assert!(
        matches!(&error, Error::FactorGraph(message) if message.contains("registry snapshot")),
        "unexpected error: {error:?}"
    );
}

#[test]
fn graph_substitutes_are_hard_redundancy_constraints() {
    let factor_graph = graph();
    let registry_digest = factor_graph.registry_snapshot_digest();
    let request = OptimizationRequest {
        decision_id: id("decision:substitute"),
        objective_digest: digest("objective"),
        registry_snapshot_digest: registry_digest,
        budget: 2,
        maximum_selected: 2,
        candidates: vec![
            candidate("candidate:b", "factor:b", /*gain*/ 20, registry_digest),
            candidate("candidate:c", "factor:c", /*gain*/ 10, registry_digest),
        ],
    };
    let receipt = optimize_with_factor_graph(request, &factor_graph)
        .unwrap_or_else(|error| panic!("graph optimize: {error:?}"));
    assert_eq!(receipt.portfolio.selected, vec![id("candidate:b")]);
    assert_eq!(receipt.observed_substitute_count, 1);
    assert!(receipt.portfolio.decisions.iter().any(|decision| {
        decision.candidate_id == id("candidate:c")
            && decision.disposition == CandidateDisposition::GraphSubstitute
    }));
}
