use super::*;
use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveContextRevalidation;

fn snapshot() -> CognitiveContextSnapshot {
    CognitiveContextSnapshot {
        snapshot_digest: "a".repeat(64),
        read_digest: "b".repeat(64),
        omitted_records: 0,
        items: vec![CognitiveContextItem {
            memory_id: "fixture-memory".to_string(),
            revision: 1,
            content: "verified source".to_string(),
            content_sha256: Digest32::of_bytes(b"verified source").to_string(),
        }],
        plan: None,
    }
}

fn acknowledgment(snapshot: &CognitiveContextSnapshot) -> CognitiveContextAcknowledgmentV1 {
    CognitiveContextAcknowledgmentV1 {
        schema_version: 1,
        revalidation: CognitiveContextRevalidation {
            snapshot_digest: snapshot.snapshot_digest.clone(),
            read_digest: snapshot.read_digest.clone(),
            verified_item_count: snapshot.items.len() as u16,
        },
        retrieval_assignment: Some(CognitiveRetrievalAssignmentSelectorV1 {
            schema_version: 1,
            owner_agent_id: codex_hepta_contracts::AgentId::parse(
                "00000000-0000-4000-8000-000000000141",
            )
            .expect("owner"),
            owner_generation: 7,
            publication_id: "c".repeat(64),
            original_request_id: 3,
            ledger_binding_digest: "d".repeat(64),
            record_id: format!("retrieval-assignment-v2:{}", "e".repeat(64)),
            episode_id: format!("retrieval-episode-v2:3:{}", "c".repeat(64)),
            sequence: 1,
            event_digest: "f".repeat(64),
            predecessor_chain_digest: "0".repeat(64),
            chain_digest: "1".repeat(64),
            context_exposed: !snapshot.items.is_empty(),
            published_context_digest: (!snapshot.items.is_empty()).then(|| {
                Digest32::of_bytes(&serde_json::to_vec(snapshot).expect("snapshot")).to_string()
            }),
        }),
    }
}

#[test]
fn exact_snapshot_and_all_selector_coordinates_survive_explicit_domain_adaptation() -> Result<()> {
    let snapshot = snapshot();
    let selector = validated_selector(&snapshot, acknowledgment(&snapshot))?.ok_or("selector")?;
    let adapted = native_selector(selector.clone());
    assert_eq!(owner_selector(&adapted)?, selector);
    assert_eq!(
        serde_json::to_value(&adapted)?,
        serde_json::to_value(&selector)?
    );
    Ok(())
}

#[test]
fn wrong_response_or_published_context_is_refused_before_journal_retention() {
    let snapshot = snapshot();
    let mut variants = Vec::new();
    let mut value = acknowledgment(&snapshot);
    value.revalidation.snapshot_digest = "2".repeat(64);
    variants.push(value);
    let mut value = acknowledgment(&snapshot);
    value.revalidation.read_digest = "2".repeat(64);
    variants.push(value);
    let mut value = acknowledgment(&snapshot);
    value.revalidation.verified_item_count = 0;
    variants.push(value);
    let mut value = acknowledgment(&snapshot);
    value
        .retrieval_assignment
        .as_mut()
        .expect("selector")
        .published_context_digest = Some("2".repeat(64));
    variants.push(value);
    let mut value = acknowledgment(&snapshot);
    value
        .retrieval_assignment
        .as_mut()
        .expect("selector")
        .context_exposed = false;
    value
        .retrieval_assignment
        .as_mut()
        .expect("selector")
        .published_context_digest = None;
    variants.push(value);
    for value in variants {
        assert!(validated_selector(&snapshot, value).is_err());
    }
}

#[test]
fn missing_and_empty_ack_stay_distinct_and_neither_invents_exposed_context() -> Result<()> {
    let mut empty = snapshot();
    empty.items.clear();
    let selector = validated_selector(&empty, acknowledgment(&empty))?.ok_or("empty assignment")?;
    assert!(!selector.context_exposed);
    assert_eq!(selector.published_context_digest, None);
    let mut missing = acknowledgment(&empty);
    missing.retrieval_assignment = None;
    assert_eq!(validated_selector(&empty, missing)?, None);
    Ok(())
}

#[test]
fn typed_final_use_ack_checks_exact_response_without_adapting_a_legacy_selector() {
    let snapshot = snapshot();
    let legacy = acknowledgment(&snapshot);
    assert!(validate_typed_acknowledgment(&snapshot, legacy.clone()).is_err());
    let mut typed = legacy;
    typed.retrieval_assignment = None;
    assert!(validate_typed_acknowledgment(&snapshot, typed.clone()).is_ok());
    for index in 0..3 {
        let mut different = typed.clone();
        match index {
            0 => different.revalidation.snapshot_digest = "2".repeat(64),
            1 => different.revalidation.read_digest = "2".repeat(64),
            2 => different.revalidation.verified_item_count = 0,
            _ => unreachable!(),
        }
        assert!(validate_typed_acknowledgment(&snapshot, different).is_err());
    }
}
