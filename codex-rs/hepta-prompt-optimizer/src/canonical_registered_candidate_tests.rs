use super::*;

fn rehash_candidate_receipt(value: &mut EnumeratedPromptCandidatesV1) {
    value.receipt.receipt_digest = digest_candidate_receipt(
        &value.receipt.set_id,
        value.receipt.objective_digest,
        value.receipt.state_digest,
        value.registry_snapshot.registry_digest,
        value.registry_snapshot.snapshot_digest,
        value.model_tuple.digest(),
        value.receipt.selection_grammar_digest,
        &value.receipt.candidate_factor_ids,
        value.candidates_digest,
        value.canonical_order_digest,
        value.omitted_count,
    );
}

#[test]
fn authenticated_candidate_proofs_cannot_be_reused_for_mutated_public_inputs() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let original = &inputs.candidates;
    let reopened = verify_registered_prompt_candidates_v3(
        original.canonical().clone(),
        original.source_context().clone(),
    )?;
    assert_eq!(&reopened, original);
    price_registered_factors_v3(
        reopened,
        &inputs.completeness,
        &inputs.completeness_evidence,
        inputs.prices.clone(),
        &inputs.verifier,
        &inputs.policy,
        /*now_unix_ms*/ 100,
    )?;
    for tamper in [
        "snapshot-checksum",
        "snapshot-owner",
        "snapshot-revision",
        "lifecycle-frontier",
        "revocation-frontier",
        "model",
        "vector",
        "candidate-token",
        "candidate-binding",
        "candidate-order",
        "candidate-receipt",
        "candidate-factor-source",
        "candidate-id-list",
    ] {
        let mut candidates = original.canonical().clone();
        match tamper {
            "snapshot-checksum" => {
                candidates.registry_snapshot.snapshot_digest = digest("wrong checksum")
            }
            "snapshot-owner" => {
                candidates.registry_snapshot.registry_digest = digest("other owner")
            }
            "snapshot-revision" => {
                candidates.registry_snapshot.revision =
                    candidates.registry_snapshot.revision.next()?
            }
            "lifecycle-frontier" => candidates.registry_snapshot.lifecycle_frontier -= 1,
            "revocation-frontier" => candidates.registry_snapshot.revocation_frontier += 1,
            "model" => candidates.model_tuple.locale_id = id("locale:other"),
            "vector" => candidates.generation_vector_digest = digest("other vector"),
            "candidate-token" => {
                candidates.candidates[0].realization.token_cost += 1;
                candidates.candidates[0].binding_digest =
                    candidates.candidates[0].realization.digest();
            }
            "candidate-binding" => {
                candidates.candidates[0].binding_digest = digest("other binding")
            }
            "candidate-order" => candidates.candidates.reverse(),
            "candidate-receipt" => candidates.receipt.receipt_digest = digest("other receipt"),
            "candidate-factor-source" => {
                candidates.candidates[1].factor_id = id("factor:unregistered");
                candidates.candidates[1].realization.factor_id = id("factor:unregistered");
                candidates.candidates[1].binding_digest =
                    candidates.candidates[1].realization.digest();
            }
            "candidate-id-list" => candidates.receipt.candidate_factor_ids.reverse(),
            _ => unreachable!(),
        }
        if matches!(
            tamper,
            "snapshot-owner" | "snapshot-revision" | "lifecycle-frontier" | "revocation-frontier"
        ) {
            candidates.registry_snapshot.snapshot_digest =
                candidates.registry_snapshot.compute_snapshot_digest();
            rehash_candidate_receipt(&mut candidates);
            candidates.registry_snapshot.validate()?;
        }
        let reopened =
            verify_registered_prompt_candidates_v3(candidates, original.source_context().clone());
        assert!(
            reopened.is_err(),
            "mutated authentic input: {tamper}: {reopened:?}"
        );
    }
    Ok(())
}

#[test]
fn rehashed_candidate_receipt_cannot_replace_the_captured_enumeration() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    for tamper in ["state", "objective", "grammar", "set-id", "omitted-count"] {
        let mut value = inputs.candidates.canonical().clone();
        match tamper {
            "state" => value.receipt.state_digest = digest("other state"),
            "objective" => value.receipt.objective_digest = digest("other objective"),
            "grammar" => value.receipt.selection_grammar_digest = digest("other grammar"),
            "set-id" => value.receipt.set_id = id("set:other"),
            "omitted-count" => value.omitted_count += 1,
            _ => unreachable!(),
        }
        rehash_candidate_receipt(&mut value);
        crate::verified::verify_enumerated_prompt_candidates_v2(value.clone())?;
        assert_eq!(
            verify_registered_prompt_candidates_v3(
                value,
                inputs.candidates.source_context().clone()
            ),
            Err(VerifiedPromptErrorV2::Canonical(
                CanonicalPromptError::CandidateCompletenessBinding
            )),
            "captured enumeration cannot be replaced by public rehash: {tamper}",
        );
    }
    Ok(())
}

#[test]
fn candidate_missing_from_complete_interaction_graph_cannot_be_selected() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let absent = graph(&["factor:a"], Vec::new());
    absent.validate()?;
    let query = query_relations(
        &absent,
        KnowledgeRelationQueryV2 {
            query_id: id("query:coverage-proof"),
            generation_digest: absent.generation_digest,
            seed_node_ids: vec![id("factor:a"), id("factor:b")],
            valid_at_unix_seconds: Some(0),
            relation_kinds: vec![KnowledgeRelationKindV2::PromptConflicts],
            maximum_edges: MAX_CANONICAL_INTERACTION_EDGES,
        },
    )?;
    assert_eq!(query.omitted_count, 0);
    assert_eq!(
        select_registered_portfolio_v3(
            &priced,
            &absent,
            Vec::new(),
            &inputs.verifier,
            portfolio_request(),
            /*now_unix_ms*/ 100
        ),
        Err(VerifiedPromptErrorV2::KnowledgeGraph(
            "candidate missing from complete interaction graph".to_owned()
        )),
    );
    let represented = graph(&["factor:a", "factor:b"], Vec::new());
    let selected = select_registered_portfolio_v3(
        &priced,
        &represented,
        Vec::new(),
        &inputs.verifier,
        portfolio_request(),
        /*now_unix_ms*/ 100,
    )?;
    assert_eq!(
        selected.canonical().receipt.factor_ids,
        vec![id("factor:a"), id("factor:b")]
    );
    assert_eq!(
        selected.receipt().registry_digest,
        priced
            .canonical()
            .candidates
            .registry_snapshot
            .registry_digest
    );
    assert_eq!(
        selected.receipt().receipt_digest,
        selected
            .receipt()
            .compute_receipt_digest(selected.canonical())
    );
    Ok(())
}
