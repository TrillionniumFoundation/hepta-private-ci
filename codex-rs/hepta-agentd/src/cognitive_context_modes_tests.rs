use super::*;
use pretty_assertions::assert_eq;

use crate::cognitive_context::ContextPlanningHostV1;
use crate::cognitive_context::read_with_retrieval_application_and_learning;
use crate::config::CognitiveRetrievalApplication;

#[tokio::test]
async fn shadow_context_is_evaluated_without_changing_compatibility_delivery() {
    let (_temp, store, owner, context, compatibility_id) = fixture(/*suffix*/ 137).await;
    let hnmf_id = context.engram_snapshot.nodes[0].support[0]
        .record_id
        .as_str()
        .to_string();
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context,
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    let plans = ContextPlanningHostV1::default();
    let compatibility = crate::cognitive_context::read(
        &store, &owner, /*body_generation*/ 1, "lemon", /*limit*/ 4, /*ranker*/ None,
    )
    .await
    .expect("compatibility baseline");
    let result = read_with_retrieval_application_and_learning(
        &plans,
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        CognitiveRetrievalApplication::ObserveOnly,
        Some(&provider),
        /*learning_sink*/ None,
        Some(134),
    )
    .await
    .expect("shadow read");
    assert_eq!(result.items, compatibility.items);
    assert!(
        result
            .items
            .iter()
            .any(|item| item.memory_id == compatibility_id)
    );
    assert!(result.items.iter().any(|item| item.memory_id == hnmf_id));
}

fn stable_provider(
    owner: &AgentId,
    context: RetrievalExecutionContextV1,
) -> Arc<dyn CurrentMemoryRetrievalContext> {
    Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context,
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(/*v*/ 0)),
    })
}

#[tokio::test]
async fn observe_only_keeps_ranked_delivery_and_records_no_hnmf_exposure() {
    let (_temp, store, owner, context, compatibility_id) = fixture(/*suffix*/ 140).await;
    let compatibility = crate::cognitive_context::read(
        &store, &owner, /*body_generation*/ 1, "lemon", /*limit*/ 4, /*ranker*/ None,
    )
    .await
    .expect("compatibility");
    assert_eq!(compatibility.items.len(), 2);
    // Reuse the existing small stored-model fixture, including its real current
    // registry witness. This is deterministic test data, not a benefit claim.
    let ranked = super::super::budget::fitted_ranker(owner.clone(), &compatibility.items, &[0, 10]);
    let ranked_compatibility = crate::cognitive_context::read(
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        Some(&ranked.ranker),
    )
    .await
    .expect("ranked compatibility");
    pretty_assertions::assert_ne!(ranked_compatibility.items, compatibility.items);
    let provider = stable_provider(&owner, context);
    let (_ledger_directory, sink) = crate::cognitive_retrieval_learning::tests::sink();
    let sink = Arc::new(sink);
    let plans = ContextPlanningHostV1::default();
    let response = read_with_retrieval_application_and_learning(
        &plans,
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        Some(&ranked.ranker),
        CognitiveRetrievalApplication::ObserveOnly,
        Some(&provider),
        Some(&sink),
        Some(140),
    )
    .await
    .expect("observed read");
    assert_eq!(response.items, ranked_compatibility.items);
    assert!(
        response
            .items
            .iter()
            .any(|item| item.memory_id == compatibility_id)
    );
    let preparation =
        crate::cognitive_retrieval_learning::preparation_tests::only_preparation(&sink);
    let assignment = &preparation.assignment;
    assert_eq!(assignment.selected_candidate_indices.len(), 1);
    assert!(assignment.delivered_candidate_indices.is_empty());
    assert!(!assignment.context_exposed);
    assert_eq!(assignment.published_context_digest, None);
    assert!(preparation.prepared_candidate_indices.is_empty());
    assert_eq!(preparation.prepared_context_digest, None);
    assert_eq!(assignment.downstream_policy_digest, None);
    assert_eq!(assignment.delivery_propensity, ProbabilityQ32::ONE);
}

#[tokio::test]
async fn apply_records_exact_selected_preparation_in_actual_writer() {
    let (_temp, store, owner, context, compatibility_id) = fixture(/*suffix*/ 142).await;
    let hnmf_id = context.engram_snapshot.nodes[0].support[0]
        .record_id
        .as_str()
        .to_string();
    let provider = stable_provider(&owner, context);
    let (_ledger_directory, sink) = crate::cognitive_retrieval_learning::tests::sink();
    let sink = Arc::new(sink);
    let plans = ContextPlanningHostV1::default();
    let response = read_with_retrieval_application_and_learning(
        &plans,
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        CognitiveRetrievalApplication::Apply,
        Some(&provider),
        Some(&sink),
        Some(142),
    )
    .await
    .expect("applied read");
    assert_eq!(response.items.len(), 1);
    assert_eq!(response.items[0].memory_id, hnmf_id);
    assert!(
        response
            .items
            .iter()
            .all(|item| item.memory_id != compatibility_id)
    );
    let preparation =
        crate::cognitive_retrieval_learning::preparation_tests::only_preparation(&sink);
    let assignment = &preparation.assignment;
    assert_eq!(assignment.selected_candidate_indices.len(), 1);
    assert_eq!(
        preparation.prepared_candidate_indices,
        assignment.selected_candidate_indices
    );
    assert!(!assignment.context_exposed);
    assert!(assignment.delivered_candidate_indices.is_empty());
    assert_eq!(assignment.published_context_digest, None);
    assert_eq!(
        preparation.prepared_context_digest,
        Some(Digest32::of_bytes(
            &serde_json::to_vec(&response).expect("prepared response")
        )),
    );
    assert_eq!(assignment.downstream_policy_digest, None);
    assert_eq!(assignment.delivery_propensity, ProbabilityQ32::ONE);
}
