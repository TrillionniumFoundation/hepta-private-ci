//! Original Source17-owner fanout fixture with its original 15-second budget.
//! The explicit Current profile adapts the private call, not the assertions.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn product_v2_reports_peer_truncation_before_aggregation() {
    let temp = TempDir::new().expect("temp dir");
    let consumer_id = agent_id(220);
    let consumer_layout = layout(&temp, &consumer_id);
    let consumer = CognitiveStore::open(&consumer_layout)
        .await
        .expect("consumer store");
    let consumer_workspace = workspace("runtime-v2-peer-truncation");
    let mut owner_layouts = Vec::new();
    for raw_id in 1..=17 {
        let owner_id = agent_id(raw_id);
        let owner_layout = layout(&temp, &owner_id);
        let owner = CognitiveStore::open(&owner_layout)
            .await
            .expect("owner store");
        let owner_access = CognitiveAccess::agent_private(owner_id);
        owner
            .grant_federated_recall(
                &owner_access,
                &FederationGrantRequest {
                    consumer_agent_id: consumer_id.clone(),
                    scope: FederationGrantScope::new(
                        CognitiveScope::AgentPrivate,
                        consumer_workspace.clone(),
                    ),
                    effective_at_unix_seconds: 100,
                    expires_at_unix_seconds: 1_000,
                },
            )
            .await
            .expect("grant");
        owner_layouts.push(owner_layout);
    }

    // Preserve the original Source private helper's 15-second test budget
    // explicitly; the default production profile still uses two seconds.
    let defaults = MemoryFederationHostProfile::default();
    let profile = MemoryFederationHostProfile::try_new(
        std::time::Duration::from_secs(15),
        defaults.max_owner_candidates(),
        defaults.max_admitted_peers(),
        defaults.discovery_concurrency(),
        defaults.attempt_concurrency(),
        defaults.revalidation_concurrency(),
    )
    .expect("original Source fanout budget");
    let runtime = CognitiveRuntime::from_open_result(Ok(consumer)).with_federation_sources_profile(
        consumer_id.clone(),
        owner_layouts,
        profile,
    );
    let access = FederationConsumerAccess::new(consumer_id, consumer_workspace);
    // Measure the peer cap rather than disk throughput on a loaded runner.
    // The default public composition still uses its original two-second budget.
    let (batch, coverage) = runtime
        .retrieve_product_federated_with_budget(
            &access,
            &RetrievalRequest::new("anything", 150),
            std::time::Duration::from_secs(15),
        )
        .await
        .expect("bounded product retrieval");
    assert!(batch.candidates.is_empty());
    assert_eq!(coverage.requested_peers, 16);
    assert_eq!(coverage.completed_peers, 16, "coverage: {coverage:?}");
    assert_eq!(coverage.failed_peers, 0);
    assert_eq!(coverage.truncated_peers, 1);
    assert_eq!(coverage.omitted_peer_candidates, 0);
}
