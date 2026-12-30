//! Compare the private index with ancestry read through the public manifest API.
use super::*;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;

fn ancestry_is_eligible(registry: &ArtifactRegistry, artifact: &StableId) -> bool {
    let mut next = Some(artifact);
    let mut visited = BTreeSet::new();
    while let Some(current) = next {
        if !visited.insert(current.clone())
            || registry.state(current) != Some(ArtifactState::Candidate)
        {
            return false;
        }
        let Some(manifest) = registry.manifest(current) else {
            return false;
        };
        next = manifest.predecessor_id.as_ref();
    }
    true
}

fn assert_ancestry_agreement(registry: &ArtifactRegistry, artifacts: &[StableId]) {
    let actual: Vec<_> = artifacts
        .iter()
        .map(|artifact| (artifact.clone(), registry.is_eligible(artifact)))
        .collect();
    let expected: Vec<_> = artifacts
        .iter()
        .map(|artifact| (artifact.clone(), ancestry_is_eligible(registry, artifact)))
        .collect();
    assert_eq!(actual, expected);

    let mut eligible: Vec<_> = artifacts
        .iter()
        .filter(|artifact| ancestry_is_eligible(registry, artifact))
        .filter_map(|artifact| registry.manifest(artifact).cloned())
        .collect();
    eligible.sort_by(|left, right| left.artifact_id.cmp(&right.artifact_id));
    let listed: Vec<_> = registry
        .eligible_candidates(ArtifactKind::Policy, Digest32::of_bytes(b"objective"))
        .into_iter()
        .cloned()
        .collect();
    assert_eq!(listed, eligible);
    assert!(!registry.is_eligible(&id("not-registered")));
}

#[test]
fn eligibility_index_preserves_branching_lineage_replay_and_direct_states() {
    let mut registry = ArtifactRegistry::new();
    let mut artifacts = Vec::new();
    let forest = [
        ("a", None),
        ("b", None),
        ("a-left", Some("a")),
        ("a-right", Some("a")),
        ("a-grandchild", Some("a-left")),
        ("b-child", Some("b")),
    ];
    for (index, (name, parent)) in forest.into_iter().enumerate() {
        let mut candidate = manifest(name, index as u64 + 1);
        candidate.predecessor_id = parent.map(id);
        must(registry.append(register(&format!("register-{name}"), candidate)));
        artifacts.push(id(name));
        assert_ancestry_agreement(&registry, &artifacts);
    }
    let changes = [
        ArtifactEvent::Quarantine(StateChange {
            event_id: id("quarantine-a-left"),
            artifact_id: id("a-left"),
            evaluator_id: id("independent-evaluator"),
            reason_digest: Digest32::of_bytes(b"regression"),
        }),
        ArtifactEvent::Revoke(StateChange {
            event_id: id("revoke-a"),
            artifact_id: id("a"),
            evaluator_id: id("deletion-authority"),
            reason_digest: Digest32::of_bytes(b"withdrawal"),
        }),
        ArtifactEvent::Revoke(StateChange {
            event_id: id("revoke-a-left"),
            artifact_id: id("a-left"),
            evaluator_id: id("deletion-authority"),
            reason_digest: Digest32::of_bytes(b"withdrawal"),
        }),
    ];
    for change in changes {
        let original = must(registry.append(change.clone()));
        let before_replay = registry.snapshot();
        let replay = must(registry.append(change));
        assert_eq!(replay, crate::RegistryAppendReceipt {
            disposition: RegistryAppendDisposition::IdempotentReplay,
            ..original
        });
        assert_eq!(registry.snapshot(), before_replay);
        assert_ancestry_agreement(&registry, &artifacts);
        let restored = must(ArtifactRegistry::from_snapshot(registry.snapshot()));
        assert_eq!(restored.snapshot(), registry.snapshot());
        assert_ancestry_agreement(&restored, &artifacts);
        assert_ancestry_agreement(&registry.clone(), &artifacts);
    }
    assert_eq!(
        artifacts.iter().map(|artifact| registry.state(artifact)).collect::<Vec<_>>(),
        vec![
            Some(ArtifactState::Revoked),
            Some(ArtifactState::Candidate),
            Some(ArtifactState::Revoked),
            Some(ArtifactState::Candidate),
            Some(ArtifactState::Candidate),
            Some(ArtifactState::Candidate),
        ]
    );
    let mut valid = manifest("b-grandchild", 20);
    valid.predecessor_id = Some(id("b-child"));
    must(registry.append(register("register-b-grandchild", valid)));
    artifacts.push(id("b-grandchild"));
    assert_ancestry_agreement(&registry, &artifacts);
}

#[test]
fn rejected_and_historical_events_cannot_restore_index_eligibility() {
    let mut registry = ArtifactRegistry::new();
    let original = register("original", manifest("root", 1));
    let original_receipt = must(registry.append(original.clone()));
    let mut descendant = manifest("child", 2);
    descendant.predecessor_id = Some(id("root"));
    must(registry.append(register("child", descendant)));
    must(registry.append(ArtifactEvent::Quarantine(StateChange {
        event_id: id("quarantine"),
        artifact_id: id("root"),
        evaluator_id: id("independent-evaluator"),
        reason_digest: Digest32::of_bytes(b"regression"),
    })));
    let before = registry.snapshot();
    let replay = must(registry.append(original));
    assert_eq!(replay, crate::RegistryAppendReceipt {
        disposition: RegistryAppendDisposition::IdempotentReplay,
        ..original_receipt
    });
    let mut extension = manifest("invalid-extension", 3);
    extension.predecessor_id = Some(id("child"));
    assert_eq!(
        must_err(registry.append(register("invalid-extension", extension))),
        ArtifactRegistryError::PredecessorUnavailable("child".to_owned())
    );
    assert_eq!(
        must_err(registry.append(ArtifactEvent::Revoke(StateChange {
            event_id: id("invalid-self-evaluation"),
            artifact_id: id("child"),
            evaluator_id: id("candidate-generator"),
            reason_digest: Digest32::of_bytes(b"self"),
        }))),
        ArtifactRegistryError::ProducerSelfEvaluates("child".to_owned())
    );
    assert_eq!(registry.snapshot(), before);
    assert_ancestry_agreement(&registry, &[id("root"), id("child")]);
}

#[test]
fn deep_lineage_invalidation_is_iterative_and_survives_full_snapshot_replay() {
    let mut registry = ArtifactRegistry::new();
    let mut previous = None;
    let mut artifacts = Vec::new();
    for index in 0..MAX_DURABLE_ARTIFACT_RECORDS - 2 {
        let name = format!("deep-{index:04}");
        let mut candidate = manifest(&name, index as u64 + 1);
        candidate.predecessor_id = previous;
        must(registry.append(register(&format!("register-{name}"), candidate)));
        previous = Some(id(&name));
        artifacts.push(id(&name));
    }
    let Some(tail) = artifacts.last() else {
        panic!("registered chain must have a final artifact");
    };
    assert!(registry.is_eligible(tail));
    assert!(ancestry_is_eligible(&registry, tail));
    for event in [
        ArtifactEvent::Quarantine(StateChange {
            event_id: id("deep-quarantine"),
            artifact_id: id("deep-0000"),
            evaluator_id: id("independent-evaluator"),
            reason_digest: Digest32::of_bytes(b"regression"),
        }),
        ArtifactEvent::Revoke(StateChange {
            event_id: id("deep-revoke"),
            artifact_id: id("deep-0000"),
            evaluator_id: id("deletion-authority"),
            reason_digest: Digest32::of_bytes(b"withdrawal"),
        }),
    ] {
        must(registry.append(event));
    }
    let restored = must(ArtifactRegistry::from_snapshot(registry.snapshot()));
    assert_eq!(restored.snapshot(), registry.snapshot());
    assert_eq!(
        artifacts.iter().map(|artifact| restored.is_eligible(artifact)).collect::<Vec<_>>(),
        vec![false; artifacts.len()]
    );
    assert_eq!(restored.state(tail), Some(ArtifactState::Candidate));
    let at_capacity = restored.snapshot();
    let mut restored = restored;
    assert_eq!(
        must_err(restored.append(register("over-capacity", manifest("extra", 1)))),
        ArtifactRegistryError::RecordLimitExceeded
    );
    assert_eq!(restored.snapshot(), at_capacity);
}
