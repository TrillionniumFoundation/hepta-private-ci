use super::*;
use codex_hepta_kg::KnowledgeEdgeIdentityV2;
use codex_hepta_kg::KnowledgeEdgeV2;
use codex_hepta_kg::KnowledgeNodeV2;
use codex_hepta_kg::KnowledgeProjectionInputV2;
use codex_hepta_kg::KnowledgeSupportV2;
use codex_hepta_kg::build_complete_generation;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn source_policy_preserves_directed_semantics_and_cannot_cross_default_seal() {
    let pricing = super::super::tests::priced_for_test([
        FixedQ32::from_raw(/*raw*/ 1),
        FixedQ32::from_raw(/*raw*/ 100),
    ]);
    let scope = super::super::evidence_scope_digest(&pricing.candidates);
    let public = SigningKey::from_bytes(&[7; 32]).verifying_key().to_bytes();
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: pricing.candidates.receipt.objective_digest,
        authority_epoch: 1,
        signers: vec![TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id("evaluator"),
                credential_chain_digest: digest("credential"),
                signing_key_digest: Digest32::of_bytes(&public),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: 1,
                expires_at: 10_000,
            },
            controller_id: id("controller:evaluator"),
            verifying_key: public,
            roles: vec![LearningEvidenceRoleV1::Evaluator],
            revoked_at: None,
        }],
    })
    .expect("verifier");
    let priced = VerifiedPricedPromptCandidatesV2 {
        value: pricing,
        scope_digest: scope,
        trust_digest: verifier.trust_digest(),
        authority_epoch: 1,
        issued_at_unix_ms: 1,
        valid_until_unix_ms: 9_000,
        evidence_lineage_digest: digest("lineage"),
        generator_controller_id: id("controller:generator"),
        evaluator_controller_ids: BTreeSet::from([id("controller:evaluator")]),
    };
    let support = |label: &str| KnowledgeSupportV2 {
        source_id: id(&format!("support:{label}")),
        source_revision: Revision::new(/*value*/ 1).expect("revision"),
        source_fact_digest: digest(&format!("fact:{label}")),
        validity_digest: digest(&format!("validity:{label}")),
        valid_from_unix_seconds: None,
        valid_to_unix_seconds: None,
        tombstoned: false,
    };
    for (relation, disposition) in [
        (
            KnowledgeRelationKindV2::PromptDominates,
            PromptCandidateDispositionV1::Dominated,
        ),
        (
            KnowledgeRelationKindV2::PromptSupersedes,
            PromptCandidateDispositionV1::Superseded,
        ),
    ] {
        let graph = build_complete_generation(
            Generation::new(/*value*/ 1).expect("generation"),
            KnowledgeProjectionInputV2 {
                source_snapshot_digest: digest("kg-source"),
                generation_vector_digest: priced.canonical().candidates.generation_vector_digest,
                graph_profile_digest: digest("kg-profile"),
                complete_source_cut: true,
                nodes: ["factor:000", "factor:001"]
                    .into_iter()
                    .map(|factor| KnowledgeNodeV2 {
                        node_id: id(factor),
                        node_kind_id: id("kind:prompt-factor"),
                        payload_digest: digest(factor),
                        supports: vec![support(factor)],
                    })
                    .collect(),
                edges: vec![KnowledgeEdgeV2 {
                    identity: KnowledgeEdgeIdentityV2 {
                        source_node_id: id("factor:000"),
                        relation,
                        target_node_id: id("factor:001"),
                    },
                    confidence: ProbabilityQ32::ONE,
                    validity_digest: digest("edge-validity"),
                    supports: vec![support("edge")],
                }],
            },
        )
        .expect("directed relation graph");
        let request = raw::PromptPortfolioRequestV1 {
            portfolio_id: id("portfolio:directed-source-policy"),
            graph_query_id: id("query:directed-source-policy"),
            token_budget: 100,
            maximum_selected_factors: 2,
            requested_valid_until_unix_ms: 10_000,
        };
        let default = super::super::select_verified_portfolio_v2(
            &priced,
            &graph,
            Vec::new(),
            &verifier,
            request.clone(),
            /*now_unix_ms*/ 10,
        )
        .expect("default selection");
        assert_eq!(
            default.canonical().receipt.factor_ids,
            vec![id("factor:001")]
        );
        let audited = select_context_bound_portfolio_with_audit_v3(
            &priced,
            &graph,
            Vec::new(),
            &verifier,
            request,
            /*now_unix_ms*/ 10,
        )
        .expect("source policy selection");
        assert_eq!(
            audited.canonical().receipt.factor_ids,
            vec![id("factor:000")]
        );
        assert_eq!(
            audited.audit().candidate_decisions,
            vec![
                PromptCandidateDecisionV1 {
                    factor_id: id("factor:000"),
                    disposition: PromptCandidateDispositionV1::Selected,
                },
                PromptCandidateDecisionV1 {
                    factor_id: id("factor:001"),
                    disposition
                },
            ],
        );
        assert_eq!(audited.audit().evidence_age_millis, 9);
        assert_eq!(audited.validate_seal(), Ok(()));
        assert_eq!(
            audited.canonical().selection_method,
            raw::PromptSelectionMethodV1::AuditedSourcePolicyV3,
        );
        assert_eq!(
            audited.canonical().optimality,
            raw::PromptOptimalityDisclosureV1::AuditedSourcePolicyV3,
        );
        assert_eq!(
            super::super::verify_selected_prompt_portfolio_v2(
                audited.canonical().clone(),
                audited.context.clone(),
            ),
            Err(VerifiedPromptErrorV2::IdentityMismatch(
                "portfolio solver disclosure",
            )),
        );

        // Replacing both public disclosure labels cannot turn the source seal
        // into a default V2 context: its context digest has a separate domain.
        let mut relabeled = audited.canonical().clone();
        relabeled.selection_method = raw::PromptSelectionMethodV1::GreedyPrerequisiteBundleV1;
        relabeled.optimality = raw::PromptOptimalityDisclosureV1::HeuristicNoCertificate;
        assert_eq!(
            super::super::verify_selected_prompt_portfolio_v2(relabeled, audited.context.clone()),
            Err(VerifiedPromptErrorV2::DigestMismatch("portfolio receipt")),
        );
        let mut relabeled_source = audited.clone();
        relabeled_source.value.selection_method =
            raw::PromptSelectionMethodV1::GreedyPrerequisiteBundleV1;
        assert_eq!(
            relabeled_source.validate_seal(),
            Err(VerifiedPromptErrorV2::IdentityMismatch(
                "portfolio solver disclosure",
            )),
        );

        // A default result and its own context also cannot become a source
        // result merely by adopting the V3 labels and an unrelated V3 audit.
        let mut relabeled_default = audited.clone();
        relabeled_default.value = default.canonical().clone();
        relabeled_default.value.selection_method =
            raw::PromptSelectionMethodV1::AuditedSourcePolicyV3;
        relabeled_default.value.optimality =
            raw::PromptOptimalityDisclosureV1::AuditedSourcePolicyV3;
        relabeled_default.context = default.context().clone();
        assert_eq!(
            relabeled_default.validate_seal(),
            Err(VerifiedPromptErrorV2::DigestMismatch("portfolio receipt")),
        );
    }
}
