//! Checkpoint restore keeps the current predecessor and bounded-identity contracts.

use super::MAX_RUNTIME_MODULE_IDENTITIES;
use super::RuntimeModuleGenerationFenceV1;
use super::RuntimeModuleRegistryCheckpointV1;
use super::checkpoint_digest;
use crate::RuntimeModuleAbiV1;
use crate::RuntimeModuleLifecycleV1;
use crate::RuntimeModulePromotionWitnessV1;
use crate::RuntimeModuleRegistryError;
use crate::RuntimeModuleRegistryV1;
use crate::RuntimeModuleStateClassV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;

#[derive(Clone, Copy, Debug)]
enum PredecessorObligation {
    Stateful,
    ExternalStateful,
    Domain,
    Effect,
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid module identity")
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("valid generation")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn abi(epoch: u64, predecessor: Option<&RuntimeModuleAbiV1>) -> RuntimeModuleAbiV1 {
    RuntimeModuleAbiV1 {
        module_id: id("checkpoint-retained"),
        owner_id: id("checkpoint-owner"),
        generation: generation(epoch),
        implementation_digest: digest(&format!("implementation-{epoch}")),
        candidate_artifact_digest: digest(&format!("candidate-{epoch}")),
        predecessor_generation: predecessor.map(|value| value.generation),
        rollback_predecessor_digest: predecessor
            .map_or(Digest32::ZERO, |value| value.implementation_digest),
        state_class: RuntimeModuleStateClassV1::Stateless,
        dependencies: Vec::new(),
        input_ports: Vec::new(),
        output_ports: Vec::new(),
        authoritative_domains: BTreeSet::new(),
        effect_scope: BTreeSet::new(),
    }
}

fn witness(handoff_digest: Digest32) -> RuntimeModulePromotionWitnessV1 {
    RuntimeModulePromotionWitnessV1 {
        selection_digest: digest("independent-selection"),
        canary_digest: digest("observed-canary"),
        handoff_digest,
    }
}

fn promote(
    registry: &mut RuntimeModuleRegistryV1,
    candidate: &RuntimeModuleAbiV1,
    handoff_digest: Digest32,
) {
    registry
        .enter_shadow(&candidate.module_id, candidate.generation)
        .expect("shadow");
    registry
        .enter_canary(&candidate.module_id, candidate.generation)
        .expect("canary");
    registry
        .promote_after_handoff(
            &candidate.module_id,
            candidate.generation,
            witness(handoff_digest),
        )
        .expect("promote with the required original-owner evidence");
}

fn rehash(mut checkpoint: RuntimeModuleRegistryCheckpointV1) -> RuntimeModuleRegistryCheckpointV1 {
    checkpoint.checkpoint_digest = checkpoint_digest(&checkpoint);
    checkpoint
}

fn registry_at_lifecycle(lifecycle: RuntimeModuleLifecycleV1) -> RuntimeModuleRegistryV1 {
    let mut registry = RuntimeModuleRegistryV1::new();
    let first = abi(/*epoch*/ 1, /*predecessor*/ None);
    registry
        .register_candidate(first.clone())
        .expect("first candidate");
    registry
        .activate_bootstrap(&first.module_id, first.generation)
        .expect("first owner");
    if matches!(
        lifecycle,
        RuntimeModuleLifecycleV1::Registered
            | RuntimeModuleLifecycleV1::Shadow
            | RuntimeModuleLifecycleV1::Canary
    ) {
        registry
            .begin_retire(&first.module_id, first.generation)
            .expect("begin predecessor retirement");
        registry
            .finish_retire(&first.module_id, first.generation)
            .expect("retired predecessor has no selected reservation");
    }
    let next = abi(/*epoch*/ 2, Some(&first));
    registry
        .register_candidate(next.clone())
        .expect("next candidate");
    if lifecycle != RuntimeModuleLifecycleV1::Registered {
        registry
            .enter_shadow(&next.module_id, next.generation)
            .expect("shadow");
    }
    if !matches!(
        lifecycle,
        RuntimeModuleLifecycleV1::Registered | RuntimeModuleLifecycleV1::Shadow
    ) {
        registry
            .enter_canary(&next.module_id, next.generation)
            .expect("canary");
    }
    if matches!(
        lifecycle,
        RuntimeModuleLifecycleV1::Active
            | RuntimeModuleLifecycleV1::Quiescing
            | RuntimeModuleLifecycleV1::Quarantined
    ) {
        registry
            .promote_after_handoff(&next.module_id, next.generation, witness(Digest32::ZERO))
            .expect("stateless replacement");
    }
    match lifecycle {
        RuntimeModuleLifecycleV1::Quiescing => registry
            .begin_retire(&next.module_id, next.generation)
            .expect("begin retirement"),
        RuntimeModuleLifecycleV1::Quarantined => registry
            .quarantine(&next.module_id, next.generation)
            .expect("quarantine selected owner"),
        RuntimeModuleLifecycleV1::Registered
        | RuntimeModuleLifecycleV1::Shadow
        | RuntimeModuleLifecycleV1::Canary
        | RuntimeModuleLifecycleV1::Active
        | RuntimeModuleLifecycleV1::Retired => {}
    }
    assert_eq!(
        registry
            .record(&next.module_id, next.generation)
            .expect("retained successor")
            .lifecycle,
        lifecycle
    );
    registry
}

#[test]
fn stateless_successor_restoration_keeps_each_predecessor_handoff() {
    for obligation in [
        PredecessorObligation::Stateful,
        PredecessorObligation::ExternalStateful,
        PredecessorObligation::Domain,
        PredecessorObligation::Effect,
    ] {
        let mut first = abi(/*epoch*/ 1, /*predecessor*/ None);
        match obligation {
            PredecessorObligation::Stateful => {
                first.state_class = RuntimeModuleStateClassV1::Stateful;
            }
            PredecessorObligation::ExternalStateful => {
                first.state_class = RuntimeModuleStateClassV1::ExternalStateful;
            }
            PredecessorObligation::Domain => {
                first.authoritative_domains.insert(id("retained-domain"));
            }
            PredecessorObligation::Effect => {
                first.effect_scope.insert(id("retained-effect"));
            }
        }
        let mut registry = RuntimeModuleRegistryV1::new();
        registry
            .register_candidate(first.clone())
            .expect("predecessor candidate");
        registry
            .activate_bootstrap(&first.module_id, first.generation)
            .expect("predecessor owner");
        let next = abi(/*epoch*/ 2, Some(&first));
        registry
            .register_candidate(next.clone())
            .expect("stateless successor");
        promote(&mut registry, &next, digest("owner-observed-handoff"));

        for lifecycle in [
            RuntimeModuleLifecycleV1::Active,
            RuntimeModuleLifecycleV1::Quiescing,
            RuntimeModuleLifecycleV1::Quarantined,
        ] {
            let mut source = registry.clone();
            match lifecycle {
                RuntimeModuleLifecycleV1::Quiescing => source
                    .begin_retire(&next.module_id, next.generation)
                    .expect("begin retirement"),
                RuntimeModuleLifecycleV1::Quarantined => source
                    .quarantine(&next.module_id, next.generation)
                    .expect("quarantine selected owner"),
                RuntimeModuleLifecycleV1::Registered
                | RuntimeModuleLifecycleV1::Shadow
                | RuntimeModuleLifecycleV1::Canary
                | RuntimeModuleLifecycleV1::Active
                | RuntimeModuleLifecycleV1::Retired => {}
            }
            let mut checkpoint = source.checkpoint();
            assert_eq!(
                RuntimeModuleRegistryV1::restore_checkpoint(checkpoint.clone()),
                Ok(source)
            );
            checkpoint
                .records
                .iter_mut()
                .find(|record| record.abi.generation == next.generation)
                .expect("selected successor")
                .handoff_digest = None;
            assert_eq!(
                RuntimeModuleRegistryV1::restore_checkpoint(rehash(checkpoint)),
                Err(RuntimeModuleRegistryError::CheckpointInvalid),
                "{obligation:?} predecessor, {lifecycle:?} successor"
            );
        }
    }
}

#[test]
fn selected_and_pending_records_keep_immediate_predecessor_payload() {
    for lifecycle in [
        RuntimeModuleLifecycleV1::Registered,
        RuntimeModuleLifecycleV1::Shadow,
        RuntimeModuleLifecycleV1::Canary,
        RuntimeModuleLifecycleV1::Active,
        RuntimeModuleLifecycleV1::Quiescing,
        RuntimeModuleLifecycleV1::Quarantined,
    ] {
        let registry = registry_at_lifecycle(lifecycle);
        let mut checkpoint = registry.checkpoint();
        assert_eq!(
            RuntimeModuleRegistryV1::restore_checkpoint(checkpoint.clone()),
            Ok(registry)
        );
        checkpoint
            .records
            .retain(|record| record.abi.generation != generation(/*value*/ 1));
        assert_eq!(
            RuntimeModuleRegistryV1::restore_checkpoint(rehash(checkpoint)),
            Err(RuntimeModuleRegistryError::CheckpointInvalid),
            "{lifecycle:?} successor cannot lose its immediate predecessor"
        );
    }
}

#[test]
fn selected_and_pending_records_bind_immediate_predecessor_digest() {
    for lifecycle in [
        RuntimeModuleLifecycleV1::Registered,
        RuntimeModuleLifecycleV1::Shadow,
        RuntimeModuleLifecycleV1::Canary,
        RuntimeModuleLifecycleV1::Active,
        RuntimeModuleLifecycleV1::Quiescing,
        RuntimeModuleLifecycleV1::Quarantined,
    ] {
        let registry = registry_at_lifecycle(lifecycle);
        let mut checkpoint = registry.checkpoint();
        assert_eq!(
            RuntimeModuleRegistryV1::restore_checkpoint(checkpoint.clone()),
            Ok(registry)
        );
        checkpoint
            .records
            .iter_mut()
            .find(|record| record.abi.generation == generation(/*value*/ 2))
            .expect("successor")
            .abi
            .rollback_predecessor_digest = digest("different-predecessor-payload");
        assert_eq!(
            RuntimeModuleRegistryV1::restore_checkpoint(rehash(checkpoint)),
            Err(RuntimeModuleRegistryError::CheckpointInvalid),
            "{lifecycle:?} successor must bind the retained predecessor bytes"
        );
    }
}

#[test]
fn compacted_grandparent_does_not_prevent_selected_or_pending_restore() {
    let mut registry = RuntimeModuleRegistryV1::new();
    let mut first = abi(/*epoch*/ 1, /*predecessor*/ None);
    first.state_class = RuntimeModuleStateClassV1::Stateful;
    registry
        .register_candidate(first.clone())
        .expect("original stateful candidate");
    registry
        .activate_bootstrap(&first.module_id, first.generation)
        .expect("original owner");
    let second = abi(/*epoch*/ 2, Some(&first));
    registry
        .register_candidate(second.clone())
        .expect("stateless replacement");
    promote(
        &mut registry,
        &second,
        digest("observed-stateful-owner-handoff"),
    );
    let third = abi(/*epoch*/ 3, Some(&second));
    registry
        .register_candidate(third.clone())
        .expect("next stateless generation");
    promote(&mut registry, &third, Digest32::ZERO);
    // Registration can reference a retained retired predecessor. Only
    // promotion requires that predecessor to be the selected generation.
    let fourth = abi(/*epoch*/ 4, Some(&second));
    registry
        .register_candidate(fourth.clone())
        .expect("pending candidate referencing the retained older payload");
    assert!(
        registry
            .record(&first.module_id, first.generation)
            .is_none()
    );
    assert!(
        registry
            .record(&second.module_id, second.generation)
            .is_some()
    );
    assert_eq!(
        registry
            .record(&third.module_id, third.generation)
            .expect("selected stateless generation")
            .handoff_digest,
        None
    );
    let mut restored = RuntimeModuleRegistryV1::restore_checkpoint(registry.checkpoint())
        .expect("only the immediate selected and pending predecessors are pinned");
    assert_eq!(restored, registry);
    restored
        .enter_shadow(&fourth.module_id, fourth.generation)
        .expect("shadow");
    restored
        .enter_canary(&fourth.module_id, fourth.generation)
        .expect("canary");
    let before = restored.clone();
    assert_eq!(
        restored.promote_after_handoff(
            &fourth.module_id,
            fourth.generation,
            witness(Digest32::ZERO),
        ),
        Err(RuntimeModuleRegistryError::ActiveGenerationConflict)
    );
    assert_eq!(restored, before);
}

#[test]
fn identity_limit_and_existing_identity_progress_survive_restart() {
    let mut registry = RuntimeModuleRegistryV1::new();
    for index in 0..MAX_RUNTIME_MODULE_IDENTITIES {
        let mut candidate = abi(/*epoch*/ 1, /*predecessor*/ None);
        candidate.module_id = id(&format!("bounded-identity-{index}"));
        registry
            .register_candidate(candidate.clone())
            .expect("within original identity limit");
        registry
            .activate_bootstrap(&candidate.module_id, candidate.generation)
            .expect("bootstrap");
        registry
            .begin_retire(&candidate.module_id, candidate.generation)
            .expect("begin retirement");
        registry
            .finish_retire(&candidate.module_id, candidate.generation)
            .expect("finish retirement");
    }
    let checkpoint = registry.checkpoint();
    assert_eq!(
        checkpoint.generation_fences.len(),
        MAX_RUNTIME_MODULE_IDENTITIES
    );
    assert_eq!(checkpoint.records.len(), 1);
    assert!(checkpoint.active_reservations.is_empty());
    let mut restored = RuntimeModuleRegistryV1::restore_checkpoint(checkpoint.clone())
        .expect("restore the full original identity budget");
    assert_eq!(restored, registry);

    let mut extra = abi(/*epoch*/ 1, /*predecessor*/ None);
    extra.module_id = id("beyond-identity-limit");
    let before = restored.checkpoint();
    assert_eq!(
        restored.register_candidate(extra.clone()),
        Err(RuntimeModuleRegistryError::Bounds)
    );
    assert_eq!(restored.checkpoint(), before);

    let mut oversized = checkpoint;
    oversized
        .generation_fences
        .push(RuntimeModuleGenerationFenceV1 {
            module_id: extra.module_id,
            first_generation: extra.generation,
            greatest_generation: extra.generation,
        });
    assert_eq!(
        RuntimeModuleRegistryV1::restore_checkpoint(rehash(oversized)),
        Err(RuntimeModuleRegistryError::Bounds)
    );

    let last_id = id(&format!(
        "bounded-identity-{}",
        MAX_RUNTIME_MODULE_IDENTITIES - 1
    ));
    let previous = restored
        .record(&last_id, generation(/*value*/ 1))
        .expect("last retired payload")
        .abi
        .clone();
    let mut next = abi(/*epoch*/ 2, Some(&previous));
    next.module_id = last_id;
    restored
        .register_candidate(next)
        .expect("an existing identity can advance at the limit");
    assert_eq!(
        RuntimeModuleRegistryV1::restore_checkpoint(restored.checkpoint()),
        Ok(restored)
    );
}
