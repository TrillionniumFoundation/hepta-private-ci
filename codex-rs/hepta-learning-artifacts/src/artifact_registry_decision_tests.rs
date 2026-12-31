use super::*;
use codex_hepta_types::Generation;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid test identity")
}

fn digest(value: u8) -> Digest32 {
    let mut bytes = [0; 32];
    bytes[31] = value;
    Digest32::from_array(bytes)
}

fn manifest(name: &str) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id(name),
        kind: ArtifactKind::Policy,
        generation: Generation::new(1).expect("nonzero"),
        predecessor_id: None,
        content_digest: digest(1),
        objective_digest: digest(2),
        support_digest: digest(3),
        producer_id: id("producer"),
        compatibility_digest: digest(4),
        encoded_size_bytes: 1024,
    }
}

fn register(registry: &mut ArtifactRegistry, event: &str, manifest: ArtifactManifest) {
    registry
        .append(ArtifactEvent::Register {
            event_id: id(event),
            manifest,
        })
        .expect("register");
}

fn index(registry: &ArtifactRegistry) -> Vec<(StableId, ArtifactManifest, ArtifactState)> {
    registry
        .artifacts
        .iter()
        .map(|(id, entry)| (id.clone(), entry.manifest.clone(), entry.state))
        .collect()
}

fn assert_rejected(
    registry: &mut ArtifactRegistry,
    event: ArtifactEvent,
    error: ArtifactRegistryError,
) {
    let before = (
        registry.snapshot(),
        registry.event_digests.clone(),
        index(registry),
    );
    assert_eq!(registry.append(event), Err(error));
    assert_eq!(
        (
            registry.snapshot(),
            registry.event_digests.clone(),
            index(registry)
        ),
        before
    );
}

fn rejected_manifest(
    registry: &mut ArtifactRegistry,
    manifest: ArtifactManifest,
    error: ArtifactRegistryError,
) {
    assert_rejected(
        registry,
        ArtifactEvent::Register {
            event_id: id("attempt"),
            manifest,
        },
        error,
    );
}

#[test]
fn manifest_digest_size_and_identity_errors_keep_original_priority() {
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "first", manifest("existing"));
    let mut value = manifest("existing");
    value.predecessor_id = Some(id("missing"));
    value.encoded_size_bytes = 0;
    value.content_digest = Digest32::ZERO;
    value.objective_digest = Digest32::ZERO;
    value.support_digest = Digest32::ZERO;
    value.compatibility_digest = Digest32::ZERO;
    for (offset, label) in ["content", "objective", "support", "compatibility"]
        .into_iter()
        .enumerate()
    {
        rejected_manifest(
            &mut registry,
            value.clone(),
            ArtifactRegistryError::EmptyDigest(label),
        );
        let nonzero = digest(1 << offset);
        match offset {
            0 => value.content_digest = nonzero,
            1 => value.objective_digest = nonzero,
            2 => value.support_digest = nonzero,
            3 => value.compatibility_digest = nonzero,
            _ => unreachable!(),
        }
    }
    rejected_manifest(
        &mut registry,
        value.clone(),
        ArtifactRegistryError::ZeroEncodedSize,
    );
    value.encoded_size_bytes = MAX_ARTIFACT_BYTES + 1;
    rejected_manifest(
        &mut registry,
        value.clone(),
        ArtifactRegistryError::ArtifactTooLarge {
            actual: MAX_ARTIFACT_BYTES + 1,
            maximum: MAX_ARTIFACT_BYTES,
        },
    );
    value.encoded_size_bytes = MAX_ARTIFACT_BYTES;
    rejected_manifest(
        &mut registry,
        value.clone(),
        ArtifactRegistryError::ArtifactAlreadyExists("existing".to_owned()),
    );
    value.artifact_id = id("new");
    rejected_manifest(
        &mut registry,
        value,
        ArtifactRegistryError::PredecessorNotFound("missing".to_owned()),
    );
}

#[test]
fn predecessor_lifecycle_generation_objective_kind_priority_and_full_width() {
    let mut registry = ArtifactRegistry::new();
    let mut parent = manifest("parent");
    parent.generation = Generation::new(u64::MAX - 1).expect("nonzero");
    register(&mut registry, "parent-event", parent.clone());
    let mut child = manifest("child");
    child.predecessor_id = Some(parent.artifact_id.clone());
    child.generation = parent.generation;
    child.objective_digest = digest(99);
    child.kind = ArtifactKind::Model;
    rejected_manifest(
        &mut registry,
        child.clone(),
        ArtifactRegistryError::GenerationNotAdvanced,
    );
    child.generation = Generation::new(u64::MAX).expect("nonzero");
    rejected_manifest(
        &mut registry,
        child.clone(),
        ArtifactRegistryError::ObjectiveLineageMismatch,
    );
    child.objective_digest = parent.objective_digest;
    rejected_manifest(
        &mut registry,
        child.clone(),
        ArtifactRegistryError::ArtifactKindLineageMismatch,
    );
    child.kind = parent.kind;
    register(&mut registry, "child-event", child.clone());
    let mut grandchild = child;
    grandchild.artifact_id = id("grandchild");
    grandchild.predecessor_id = Some(id("child"));
    rejected_manifest(
        &mut registry,
        grandchild.clone(),
        ArtifactRegistryError::GenerationNotAdvanced,
    );
    registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("revoke-parent"),
            artifact_id: id("parent"),
            evaluator_id: id("reviewer"),
            reason_digest: digest(9),
        }))
        .expect("revoke ancestor");
    grandchild.objective_digest = digest(99);
    grandchild.kind = ArtifactKind::Code;
    rejected_manifest(
        &mut registry,
        grandchild,
        ArtifactRegistryError::PredecessorUnavailable("child".to_owned()),
    );
    assert!(!registry.is_eligible(&id("child")));
}

#[test]
fn state_change_reason_missing_self_revoked_and_same_priorities() {
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "registered", manifest("candidate"));
    let mut change = StateChange {
        event_id: id("state-event"),
        artifact_id: id("missing"),
        evaluator_id: id("producer"),
        reason_digest: Digest32::ZERO,
    };
    assert_rejected(
        &mut registry,
        ArtifactEvent::Quarantine(change.clone()),
        ArtifactRegistryError::EmptyDigest("state-change reason"),
    );
    change.reason_digest = digest(5);
    assert_rejected(
        &mut registry,
        ArtifactEvent::Quarantine(change.clone()),
        ArtifactRegistryError::ArtifactNotFound("missing".to_owned()),
    );
    change.artifact_id = id("candidate");
    assert_rejected(
        &mut registry,
        ArtifactEvent::Quarantine(change.clone()),
        ArtifactRegistryError::ProducerSelfEvaluates("candidate".to_owned()),
    );
    change.evaluator_id = id("reviewer");
    registry
        .append(ArtifactEvent::Quarantine(change.clone()))
        .expect("quarantine");
    change.event_id = id("quarantine-again");
    assert_rejected(
        &mut registry,
        ArtifactEvent::Quarantine(change.clone()),
        ArtifactRegistryError::StateAlreadyApplied("candidate".to_owned()),
    );
    change.event_id = id("revoke");
    registry
        .append(ArtifactEvent::Revoke(change.clone()))
        .expect("revoke quarantined");
    change.event_id = id("after-revoke");
    change.evaluator_id = id("producer");
    assert_rejected(
        &mut registry,
        ArtifactEvent::Revoke(change.clone()),
        ArtifactRegistryError::ProducerSelfEvaluates("candidate".to_owned()),
    );
    change.evaluator_id = id("reviewer");
    assert_rejected(
        &mut registry,
        ArtifactEvent::Revoke(change.clone()),
        ArtifactRegistryError::RevokedArtifactCannotTransition("candidate".to_owned()),
    );
    assert_rejected(
        &mut registry,
        ArtifactEvent::Quarantine(change),
        ArtifactRegistryError::RevokedArtifactCannotTransition("candidate".to_owned()),
    );

    let revoked = registry.snapshot();
    assert_eq!(
        ArtifactRegistry::from_snapshot(revoked.clone())
            .expect("exact revoked snapshot replay")
            .snapshot(),
        revoked
    );
}

#[test]
fn candidate_batch_preserves_identity_order_and_all_objective_bytes() {
    let mut registry = ArtifactRegistry::new();
    let objective = digest(2);
    let kinds = [
        ArtifactKind::Prompt,
        ArtifactKind::Policy,
        ArtifactKind::Model,
        ArtifactKind::Workflow,
        ArtifactKind::Skill,
        ArtifactKind::Parameters,
        ArtifactKind::Topology,
        ArtifactKind::Code,
        ArtifactKind::ExternalAdapter,
        ArtifactKind::SensorCore,
    ];
    for (number, kind) in kinds.into_iter().enumerate().rev() {
        for suffix in ["z", "a"] {
            let name = format!("artifact-{number:02}-{suffix}");
            let mut value = manifest(&name);
            value.kind = kind;
            register(&mut registry, &format!("event-{name}"), value);
        }
        let mut other = manifest(&format!("other-{number}"));
        other.kind = kind;
        let mut bytes = *objective.as_array();
        bytes[number * 3] = 1;
        other.objective_digest = Digest32::from_array(bytes);
        register(&mut registry, &format!("other-event-{number}"), other);
    }
    for (number, kind) in kinds.into_iter().enumerate() {
        let names: Vec<_> = registry
            .eligible_candidates(kind, objective)
            .iter()
            .map(|value| value.artifact_id.as_str())
            .collect();
        assert_eq!(
            names,
            [
                format!("artifact-{number:02}-a"),
                format!("artifact-{number:02}-z")
            ]
        );
    }
    assert!(
        registry
            .eligible_candidates(ArtifactKind::Policy, Digest32::ZERO)
            .is_empty()
    );
}

#[test]
fn private_dangling_and_cycle_graphs_fail_closed_without_hiding_unrelated_candidates() {
    let mut registry = ArtifactRegistry::new();
    for name in ["a", "b", "c", "d", "good"] {
        register(&mut registry, &format!("event-{name}"), manifest(name));
    }
    registry
        .artifacts
        .get_mut(&id("a"))
        .expect("a")
        .manifest
        .predecessor_id = Some(id("b"));
    registry
        .artifacts
        .get_mut(&id("b"))
        .expect("b")
        .manifest
        .predecessor_id = Some(id("a"));
    registry
        .artifacts
        .get_mut(&id("c"))
        .expect("c")
        .manifest
        .predecessor_id = Some(id("missing"));
    registry
        .artifacts
        .get_mut(&id("d"))
        .expect("d")
        .manifest
        .predecessor_id = Some(id("d"));
    for name in ["a", "b", "c", "d", "missing"] {
        assert!(!registry.is_eligible(&id(name)), "{name}");
    }
    assert!(registry.is_eligible(&id("good")));
    let names: Vec<_> = registry
        .eligible_candidates(ArtifactKind::Policy, digest(2))
        .iter()
        .map(|value| value.artifact_id.as_str())
        .collect();
    assert_eq!(names, ["good"]);
}

#[test]
fn every_digest_byte_is_decided_without_boolean_preprocessing() {
    for offset in 0..32 {
        let mut registry = ArtifactRegistry::new();
        let mut value = manifest("candidate");
        let mut bytes = [0; 32];
        bytes[offset] = 1;
        let nonzero = Digest32::from_array(bytes);
        value.content_digest = nonzero;
        value.objective_digest = nonzero;
        value.support_digest = nonzero;
        value.compatibility_digest = nonzero;
        register(&mut registry, "registered", value);
        assert!(registry.is_eligible(&id("candidate")));
        assert_eq!(
            registry
                .eligible_candidates(ArtifactKind::Policy, nonzero)
                .len(),
            1
        );
    }
}
