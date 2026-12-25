use std::collections::BTreeMap;

use codex_hepta_control_plane::RuntimeModuleLifecycleV1;
use codex_hepta_control_plane::RuntimeModulePromotionWitnessV1;
use codex_hepta_control_plane::RuntimeModuleRegistryCheckpointV1;
use codex_hepta_control_plane::RuntimeModuleRegistryV1;
use codex_hepta_control_plane::RuntimeModuleStateClassV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::RuntimeTopologyCandidateV1;
use codex_hepta_types::RuntimeTopologyOperationV1;
use codex_hepta_types::StableId;

use super::MAX_PENDING_TOPOLOGIES;
use super::RuntimeModuleSupervisorErrorV1;
use super::RuntimeModuleSupervisorV1;
use super::validate_runtime_dependency_graph;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeModuleSelectionCheckpointV1 {
    pub module_id: StableId,
    pub generation: Generation,
    pub selection_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeModulePendingPromotionCheckpointV1 {
    pub candidate_digest: Digest32,
    pub module_id: StableId,
    pub witness: RuntimeModulePromotionWitnessV1,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeModuleRetirementCheckpointV1 {
    pub module_id: StableId,
    pub generation: Generation,
    pub witness_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeModuleSupervisorCheckpointV1 {
    pub registry: RuntimeModuleRegistryCheckpointV1,
    pub selections: Vec<RuntimeModuleSelectionCheckpointV1>,
    pub pending_topologies: Vec<RuntimeTopologyCandidateV1>,
    pub pending_promotions: Vec<RuntimeModulePendingPromotionCheckpointV1>,
    pub retirement_ready: Vec<RuntimeModuleRetirementCheckpointV1>,
}

impl RuntimeModuleSupervisorV1 {
    pub fn checkpoint(&self) -> RuntimeModuleSupervisorCheckpointV1 {
        RuntimeModuleSupervisorCheckpointV1 {
            registry: self.registry.checkpoint(),
            selections: self
                .selections
                .iter()
                .map(|((module_id, generation), selection_digest)| {
                    RuntimeModuleSelectionCheckpointV1 {
                        module_id: module_id.clone(),
                        generation: *generation,
                        selection_digest: *selection_digest,
                    }
                })
                .collect(),
            pending_topologies: self.pending_topologies.values().cloned().collect(),
            pending_promotions: self
                .pending_promotions
                .iter()
                .map(|((candidate_digest, module_id), witness)| {
                    RuntimeModulePendingPromotionCheckpointV1 {
                        candidate_digest: *candidate_digest,
                        module_id: module_id.clone(),
                        witness: witness.clone(),
                    }
                })
                .collect(),
            retirement_ready: self
                .retirement_ready
                .iter()
                .map(|((module_id, generation), witness_digest)| {
                    RuntimeModuleRetirementCheckpointV1 {
                        module_id: module_id.clone(),
                        generation: *generation,
                        witness_digest: *witness_digest,
                    }
                })
                .collect(),
        }
    }

    pub fn restore_checkpoint(
        checkpoint: RuntimeModuleSupervisorCheckpointV1,
    ) -> Result<Self, RuntimeModuleSupervisorErrorV1> {
        if checkpoint.pending_topologies.len() > MAX_PENDING_TOPOLOGIES {
            return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
        }
        // Check the bounded working-set metadata as well as each forward
        // reference. Bootstrap has no selection entry; a fresh stateless
        // rollback retains regression evidence in its record without inventing
        // a new independently verified selection.
        let selection_records_valid = checkpoint.registry.records.iter().all(|record| {
            let selected = checkpoint.selections.iter().find(|selection| {
                selection.module_id == record.abi.module_id
                    && selection.generation == record.abi.generation
            });
            let reserved = checkpoint
                .registry
                .active_reservations
                .iter()
                .any(|reservation| {
                    reservation.module_id == record.abi.module_id
                        && reservation.generation == record.abi.generation
                });
            match record.lifecycle {
                RuntimeModuleLifecycleV1::Registered => false,
                RuntimeModuleLifecycleV1::Shadow | RuntimeModuleLifecycleV1::Canary => {
                    selected.is_some()
                }
                RuntimeModuleLifecycleV1::Active
                | RuntimeModuleLifecycleV1::Quiescing
                | RuntimeModuleLifecycleV1::Quarantined
                    if reserved =>
                {
                    match (record.selection_digest, selected) {
                        (None, None) => true,
                        (Some(digest), Some(selection)) => selection.selection_digest == digest,
                        (Some(digest), None) => {
                            record.abi.predecessor_generation.is_some()
                                && record.abi.state_class == RuntimeModuleStateClassV1::Stateless
                                && record.abi.authoritative_domains.is_empty()
                                && record.abi.effect_scope.is_empty()
                                && record.canary_digest == Some(digest)
                                && record.handoff_digest.is_none()
                        }
                        _ => false,
                    }
                }
                RuntimeModuleLifecycleV1::Retired | RuntimeModuleLifecycleV1::Quarantined => {
                    selected.is_none()
                }
                _ => false,
            }
        });
        let registry = RuntimeModuleRegistryV1::restore_checkpoint(checkpoint.registry)?;
        if !selection_records_valid {
            return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
        }
        validate_runtime_dependency_graph(&registry.snapshot())?;
        let mut selections = BTreeMap::new();
        for selection in checkpoint.selections {
            if selection.selection_digest.is_zero()
                || registry
                    .record(&selection.module_id, selection.generation)
                    .is_none_or(|record| match record.lifecycle {
                        RuntimeModuleLifecycleV1::Shadow | RuntimeModuleLifecycleV1::Canary => {
                            false
                        }
                        RuntimeModuleLifecycleV1::Active
                        | RuntimeModuleLifecycleV1::Quiescing
                        | RuntimeModuleLifecycleV1::Quarantined => {
                            registry.active_generation(&selection.module_id)
                                != Some(selection.generation)
                                || record.selection_digest != Some(selection.selection_digest)
                        }
                        _ => true,
                    })
                || selections
                    .insert(
                        (selection.module_id, selection.generation),
                        selection.selection_digest,
                    )
                    .is_some()
            {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointDuplicate);
            }
        }

        let mut pending_topologies = BTreeMap::new();
        for candidate in checkpoint.pending_topologies {
            candidate.validate()?;
            if !candidate.changed {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
            }
            if pending_topologies
                .insert(candidate.candidate_digest, candidate)
                .is_some()
            {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointDuplicate);
            }
        }

        let mut pending_promotions = BTreeMap::new();
        for promotion in checkpoint.pending_promotions {
            let Some(candidate) = pending_topologies.get(&promotion.candidate_digest) else {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
            };
            let Some(record) =
                registry.record(&promotion.module_id, candidate.candidate_generation)
            else {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
            };
            if record.lifecycle != RuntimeModuleLifecycleV1::Canary
                || record.abi.candidate_artifact_digest != promotion.candidate_digest
                || !candidate.deltas.iter().any(|delta| {
                    delta.module_id == promotion.module_id
                        && delta.operation != RuntimeTopologyOperationV1::Retire
                        && delta.candidate_digest == record.abi.implementation_digest
                })
                || selections.get(&(promotion.module_id.clone(), candidate.candidate_generation))
                    != Some(&promotion.witness.selection_digest)
            {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
            }
            promotion.witness.validate_for(&record.abi)?;
            if let Some(predecessor) = record.abi.predecessor_generation {
                let previous = registry.record(&promotion.module_id, predecessor).ok_or(
                    codex_hepta_control_plane::RuntimeModuleRegistryError::UnknownPredecessor,
                )?;
                promotion.witness.validate_for(&previous.abi)?;
            }
            if pending_promotions
                .insert(
                    (promotion.candidate_digest, promotion.module_id),
                    promotion.witness,
                )
                .is_some()
            {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointDuplicate);
            }
        }

        let mut retirement_ready = BTreeMap::new();
        for retirement in checkpoint.retirement_ready {
            if retirement.witness_digest.is_zero()
                || registry.active_generation(&retirement.module_id) != Some(retirement.generation)
                || retirement_ready
                    .insert(
                        (retirement.module_id, retirement.generation),
                        retirement.witness_digest,
                    )
                    .is_some()
            {
                return Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid);
            }
        }

        let mut restored = Self {
            registry,
            selections,
            pending_topologies,
            pending_promotions,
            retirement_ready,
        };
        restored.prune_lifecycle_metadata();
        Ok(restored)
    }
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeSet;

    use codex_hepta_control_plane::RuntimeModuleAbiV1;

    use super::*;

    fn abi(
        value: u64,
        previous: Option<u64>,
    ) -> Result<RuntimeModuleAbiV1, Box<dyn std::error::Error>> {
        Ok(RuntimeModuleAbiV1 {
            module_id: StableId::new("checkpoint.module")?,
            owner_id: StableId::new("checkpoint.owner")?,
            generation: Generation::new(value)?,
            implementation_digest: Digest32::of_bytes(format!("implementation:{value}").as_bytes()),
            candidate_artifact_digest: Digest32::of_bytes(format!("candidate:{value}").as_bytes()),
            predecessor_generation: previous.map(Generation::new).transpose()?,
            rollback_predecessor_digest: previous.map_or(Digest32::ZERO, |old| {
                Digest32::of_bytes(format!("implementation:{old}").as_bytes())
            }),
            state_class: RuntimeModuleStateClassV1::Stateless,
            dependencies: Vec::new(),
            input_ports: Vec::new(),
            output_ports: Vec::new(),
            authoritative_domains: BTreeSet::new(),
            effect_scope: BTreeSet::new(),
        })
    }

    #[test]
    fn checkpoint_rejects_missing_pending_and_divergent_active_selection()
    -> Result<(), Box<dyn std::error::Error>> {
        let mut owner = RuntimeModuleSupervisorV1::new();
        owner.register_bootstrap(abi(1, None)?)?;
        owner.register_shadow_for_test(abi(2, Some(1))?, Digest32::of_bytes(b"selection"))?;
        let mut missing = owner.checkpoint();
        missing.selections.clear();
        assert!(matches!(
            RuntimeModuleSupervisorV1::restore_checkpoint(missing),
            Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid)
        ));
        let module = StableId::new("checkpoint.module")?;
        owner.enter_canary(&module, Generation::new(2)?)?;
        owner.promote_stateless(&module, Generation::new(2)?, Digest32::of_bytes(b"canary"))?;
        let mut divergent = owner.checkpoint();
        divergent.selections[0].selection_digest = Digest32::of_bytes(b"other selection");
        assert!(matches!(
            RuntimeModuleSupervisorV1::restore_checkpoint(divergent),
            Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid)
        ));
        let mut absent_promoted = owner.checkpoint();
        absent_promoted.selections.clear();
        assert!(matches!(
            RuntimeModuleSupervisorV1::restore_checkpoint(absent_promoted),
            Err(RuntimeModuleSupervisorErrorV1::CheckpointInvalid)
        ));
        Ok(())
    }

    #[test]
    fn checkpoint_keeps_bootstrap_and_stateless_rollback_without_fabricated_selection()
    -> Result<(), Box<dyn std::error::Error>> {
        let mut owner = RuntimeModuleSupervisorV1::new();
        owner.register_bootstrap(abi(1, None)?)?;
        let bootstrap = owner.checkpoint();
        assert!(bootstrap.selections.is_empty());
        assert_eq!(
            RuntimeModuleSupervisorV1::restore_checkpoint(bootstrap.clone())?.checkpoint(),
            bootstrap
        );
        let module = StableId::new("checkpoint.module")?;
        owner.register_shadow_for_test(abi(2, Some(1))?, Digest32::of_bytes(b"selection"))?;
        owner.enter_canary(&module, Generation::new(2)?)?;
        owner.promote_stateless(&module, Generation::new(2)?, Digest32::of_bytes(b"canary"))?;
        owner.rollback_to_predecessor_for_test(
            &module,
            Generation::new(2)?,
            Generation::new(3)?,
            Digest32::of_bytes(b"regression"),
        )?;
        let rollback = owner.checkpoint();
        assert!(rollback.selections.is_empty());
        assert_eq!(
            RuntimeModuleSupervisorV1::restore_checkpoint(rollback.clone())?.checkpoint(),
            rollback
        );
        Ok(())
    }

    #[test]
    fn checkpoint_cannot_restore_pending_readiness_without_predecessor_handoff()
    -> Result<(), Box<dyn std::error::Error>> {
        let mut owner = RuntimeModuleSupervisorV1::new();
        let mut first = abi(1, None)?;
        first.state_class = RuntimeModuleStateClassV1::Stateful;
        let previous_digest = first.implementation_digest;
        owner.register_bootstrap(first)?;
        let mut next = abi(2, Some(1))?;
        let module = next.module_id.clone();
        let implementation_digest = next.implementation_digest;
        let selection_digest = Digest32::of_bytes(b"independent-selection");
        let baseline = owner.topology();
        let mut candidate = RuntimeTopologyCandidateV1 {
            proposal_digest: Digest32::of_bytes(b"proposal"),
            candidate_id: StableId::new("checkpoint.candidate")?,
            candidate_digest: Digest32::ZERO,
            baseline_generation: Generation::new(1)?,
            candidate_generation: Generation::new(2)?,
            selected_topology_digest: baseline.digest,
            evaluation_digest: Digest32::of_bytes(b"evaluation"),
            rollback_predecessor_digest: baseline.digest,
            changed: true,
            deltas: vec![codex_hepta_types::RuntimeTopologyDeltaV1 {
                module_id: module.clone(),
                operation: RuntimeTopologyOperationV1::Replace,
                related_module_ids: Vec::new(),
                predecessor_digest: previous_digest,
                candidate_digest: implementation_digest,
                evidence_digest: Digest32::of_bytes(b"replacement-evidence"),
            }],
        };
        candidate.candidate_digest = candidate.content_digest()?;
        candidate.validate()?;
        next.candidate_artifact_digest = candidate.candidate_digest;
        owner.register_shadow_for_test(next, selection_digest)?;
        owner.enter_canary(&module, Generation::new(2)?)?;
        owner
            .pending_topologies
            .insert(candidate.candidate_digest, candidate);
        owner.promote_or_stage(
            &module,
            Generation::new(2)?,
            RuntimeModulePromotionWitnessV1 {
                selection_digest,
                canary_digest: Digest32::of_bytes(b"canary"),
                handoff_digest: Digest32::of_bytes(b"predecessor-handoff"),
            },
        )?;
        let valid = owner.checkpoint();
        assert_eq!(
            RuntimeModuleSupervisorV1::restore_checkpoint(valid.clone())?.checkpoint(),
            valid
        );
        let mut invalid = valid;
        invalid.pending_promotions[0].witness.handoff_digest = Digest32::ZERO;
        assert!(matches!(
            RuntimeModuleSupervisorV1::restore_checkpoint(invalid),
            Err(RuntimeModuleSupervisorErrorV1::Registry(
                codex_hepta_control_plane::RuntimeModuleRegistryError::MissingWriterHandoff
            ))
        ));
        Ok(())
    }
}
