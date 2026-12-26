//! Client-local request IDs never identify durable owner publications.

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::AcknowledgmentFixture;
use super::ContextPlanningHostV1;
use super::prepare_revalidation_with_retrieval_context;
use super::prepare_with_retrieval_context_and_learning;

#[tokio::test]
async fn concurrent_reads_with_same_wire_request_id_have_distinct_owner_facts() {
    let fixture = AcknowledgmentFixture::new(166, 128).await;
    let (first, second) = tokio::join!(fixture.read("lemon", 1), fixture.read("lemon", 1));
    assert_eq!(first.items, second.items);
    assert_eq!(first.snapshot_digest, second.snapshot_digest);
    assert_eq!(first.read_digest, second.read_digest);
    assert_ne!(first.plan, second.plan);
    let first_episode = fixture.expected_episode(1, &first);
    let second_episode = fixture.expected_episode(1, &second);
    assert_ne!(first_episode, second_episode);
    fixture.assert_no_append();
    let (second_ack, first_ack) =
        tokio::join!(fixture.acknowledge(&second), fixture.acknowledge(&first));
    second_ack.unwrap();
    first_ack.unwrap();
    fixture.acknowledge(&second).await.unwrap();
    fixture.acknowledge(&first).await.unwrap();
    let facts = fixture.facts();
    assert_eq!(facts.len(), 2);
    assert_ne!(facts[0].record_id, facts[1].record_id);
    let mut observed = facts
        .iter()
        .map(|fact| fact.episode_id.as_str())
        .collect::<Vec<_>>();
    observed.sort_unstable();
    let mut expected = vec![first_episode.as_str(), second_episode.as_str()];
    expected.sort_unstable();
    assert_eq!(observed, expected);
    let mut digests = facts
        .iter()
        .map(|fact| fact.published_context_digest.unwrap())
        .collect::<Vec<_>>();
    digests.sort();
    let mut expected_digests = vec![
        Digest32::of_bytes(&serde_json::to_vec(&first).unwrap()),
        Digest32::of_bytes(&serde_json::to_vec(&second).unwrap()),
    ];
    expected_digests.sort();
    assert_eq!(digests, expected_digests);
    assert_eq!(fixture.sink.append_attempt_count(), 2);
}

#[tokio::test]
async fn new_owner_host_same_generation_has_distinct_incarnation_and_no_old_lease() {
    let fixture = AcknowledgmentFixture::new(167, 128).await;
    let first = fixture.read("lemon", 1).await;
    let first_episode = fixture.expected_episode(1, &first);
    fixture.acknowledge(&first).await.unwrap();
    let second_host = ContextPlanningHostV1::default();
    assert!(
        prepare_revalidation_with_retrieval_context(
            &second_host,
            &fixture.store,
            &fixture.owner,
            &first.snapshot_digest,
            &first.read_digest,
            first.omitted_records,
            &first.items,
            first.plan.as_ref(),
            None,
            /*body_generation*/ 1,
            Some(&fixture.current),
        )
        .await
        .is_err()
    );
    let second = prepare_with_retrieval_context_and_learning(
        &second_host,
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        None,
        Some(&fixture.current),
        Some(&fixture.sink),
        Some(1),
    )
    .await
    .unwrap()
    .publish();
    assert_eq!(first.items, second.items);
    assert_ne!(first.plan, second.plan);
    let second_id = second_host
        .leases
        .lock()
        .unwrap()
        .values()
        .next()
        .unwrap()
        .lease
        .publication_id;
    assert_ne!(first_episode, format!("retrieval-episode-v2:1:{second_id}"));
    prepare_revalidation_with_retrieval_context(
        &second_host,
        &fixture.store,
        &fixture.owner,
        &second.snapshot_digest,
        &second.read_digest,
        second.omitted_records,
        &second.items,
        second.plan.as_ref(),
        None,
        /*body_generation*/ 1,
        Some(&fixture.current),
    )
    .await
    .unwrap()
    .acknowledge()
    .await
    .unwrap();
    let facts = fixture.facts();
    assert_eq!(facts.len(), 2);
    assert_eq!(facts[0].episode_id.as_str(), first_episode);
    assert_eq!(
        facts[1].episode_id.as_str(),
        format!("retrieval-episode-v2:1:{second_id}")
    );
    assert_ne!(facts[0].record_id, facts[1].record_id);
    assert_eq!(fixture.sink.append_attempt_count(), 2);
}

#[tokio::test]
async fn unavailable_owner_identity_entropy_cannot_publish_or_append() {
    let fixture = AcknowledgmentFixture::new(168, 128).await;
    fixture.plans.publication_ids.fail_next_entropy_for_test();
    assert!(fixture.prepare("lemon", 1).await.is_err());
    fixture.assert_no_append();
    assert!(fixture.plans.leases.lock().unwrap().is_empty());
    // An unissued, side-effect-free failure can recover when the OS source is
    // available; no guessed timestamp/process ID is substituted for entropy.
    let response = fixture.read("lemon", 1).await;
    fixture.assert_no_append();
    fixture.acknowledge(&response).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 1);
}

#[tokio::test]
async fn exhausted_owner_identity_sequence_cannot_publish_or_append() {
    let fixture = AcknowledgmentFixture::new(169, 128).await;
    fixture.plans.publication_ids.exhaust_sequence_for_test();
    let (first, second) = tokio::join!(fixture.prepare("lemon", 1), fixture.prepare("lemon", 1));
    assert!(first.is_err() && second.is_err());
    fixture.assert_no_append();
    assert!(fixture.plans.leases.lock().unwrap().is_empty());
}
