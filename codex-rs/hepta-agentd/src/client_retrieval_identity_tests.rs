use super::*;
use std::assert_eq;

#[test]
fn response_key_requires_all_canonical_identity_fields() {
    let owner = codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000141")
        .expect("owner");
    let socket = std::env::current_dir()
        .expect("absolute current directory")
        .join("no-retrieval-io.sock");
    let client = AgentdClient::new(socket, owner, 1).expect("authority-free local client data");
    let prepared = client
        .prepare_cognitive_context_with_learning_v2(
            StableId::new("native:retained-original").expect("operation"),
            "bounded original query".into(),
            4,
            Sha256Digest::for_bytes(b"ledger"),
        )
        .expect("bounded identity");
    let query = prepared.recovery_query();
    let expected = RetrievalCommitQueryV2::new(
        client.expected_agent_id.clone(),
        query.original_body_generation,
        StableId::new(query.operation_id.clone()).expect("operation"),
        query.ledger_binding_digest.as_str().parse().expect("pin"),
        query.request_digest.as_str().parse().expect("input"),
    )
    .expect("same canonical derivation");
    let key = projection::key(&expected);
    assert!(client.retrieval_response_key_matches(&key, query));
    for component in 0..7 {
        let mut changed = key.clone();
        match component {
            0 => {
                changed.owner_agent_id =
                    codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000142")
                        .expect("other owner")
            }
            1 => changed.original_body_generation += 1,
            2 => changed.operation_id = "native:different".into(),
            3 => {
                changed.ledger_binding_digest = Sha256Digest::for_bytes(b"other ledger")
                    .as_str()
                    .to_string()
            }
            4 => {
                changed.request_digest =
                    Sha256Digest::for_bytes(b"other input").as_str().to_string()
            }
            5 => changed.record_id = "retrieval.v2:forged".into(),
            6 => changed.episode_id = "retrieval-episode.v2:forged".into(),
            _ => unreachable!(),
        }
        assert!(!client.retrieval_response_key_matches(&changed, query));
    }
    assert_eq!(prepared.request().request_id, 1);
    // This only tests data matching. No socket, owner or effect was invoked.
}
