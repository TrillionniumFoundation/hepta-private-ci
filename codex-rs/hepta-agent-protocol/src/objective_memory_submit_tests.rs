//! Wire binding only; these ordinary values do not create an owner capability.

use super::*;

#[test]
fn objective_submission_receipt_binds_publication_query_and_read_refusal() {
    let receipt = ObjectiveMemorySubmissionV1 {
        publication: ObjectiveMemoryPublicationV1 {
            owner_agent_id: "owner".to_string(),
            spawn_generation: 2,
            generation: 3,
            run_id: "run".to_string(),
            objective_digest: "1".repeat(64),
            objective_protocol_digest: "2".repeat(64),
            signed_body_digest: "3".repeat(64),
            publication_digest: "4".repeat(64),
            publication_sequence: 5,
            publication_chain_digest: "6".repeat(64),
            idempotent: false,
        },
        query_sha256: "7".repeat(64),
        requested_limit: 4,
        read: ObjectiveMemoryReadResultV1::Refused {
            code: "cognitive_read_unavailable".to_string(),
            message: "actual read was unavailable after publication".to_string(),
        },
        submission_digest: String::new(),
    };
    let original = receipt.recompute_digest().expect("wire binding");
    let mut wire = serde_json::to_value(&receipt).expect("wire fields");
    for key in [
        "owner_agent_id",
        "run_id",
        "objective_digest",
        "objective_protocol_digest",
        "signed_body_digest",
        "publication_digest",
        "publication_chain_digest",
    ] {
        let old = wire["publication"][key].clone();
        wire["publication"][key] = serde_json::json!("different");
        let changed: ObjectiveMemorySubmissionV1 =
            serde_json::from_value(wire.clone()).expect("wire");
        assert_ne!(
            changed.recompute_digest().expect("changed binding"),
            original,
            "{key}"
        );
        wire["publication"][key] = old;
    }
    for key in ["spawn_generation", "generation", "publication_sequence"] {
        let old = wire["publication"][key].clone();
        wire["publication"][key] = serde_json::json!(99);
        let changed: ObjectiveMemorySubmissionV1 =
            serde_json::from_value(wire.clone()).expect("wire");
        assert_ne!(
            changed.recompute_digest().expect("changed binding"),
            original,
            "{key}"
        );
        wire["publication"][key] = old;
    }
    let mut changed = receipt.clone();
    changed.publication.idempotent = true;
    assert_ne!(changed.recompute_digest().expect("retry binding"), original);
    let mut changed = receipt.clone();
    changed.query_sha256 = "8".repeat(64);
    assert_ne!(changed.recompute_digest().expect("query binding"), original);
    let mut changed = receipt.clone();
    changed.requested_limit = 1;
    assert_ne!(changed.recompute_digest().expect("limit binding"), original);
    let mut changed = receipt;
    changed.read = ObjectiveMemoryReadResultV1::ExplicitAbstain;
    assert_ne!(
        changed.recompute_digest().expect("outcome binding"),
        original
    );
}
