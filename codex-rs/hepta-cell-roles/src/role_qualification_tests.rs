use crate::RoleIndependentEvaluatorDispositionV1;
use crate::RoleQualificationEvidenceOriginV1;
use crate::RoleQualificationOwnerErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::role_gates::CellRoleMetricKindV1;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::of_bytes(&[seed])
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::MemoryRead;
    let profile = profile();
    let capability = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: digest(1),
        output_schema_digest: digest(2),
        state_schema_digest: digest(3),
        input_port_digest: digest(4),
        output_port_digest: digest(5),
        termination_port_digest: digest(6),
        owner_module: id("hepta.memory.read.owner"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: digest(8),
        evaluation_profile_digest: profile.content_digest().expect("profile digest"),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.memory-read.1"),
        generation: Generation::new(1).expect("generation"),
        scope_digest: digest(10),
        lineage_digest: digest(11),
        role,
        capability_profile: capability,
        parameter_bundle_digest: digest(12),
        state_schema_digest: digest(3),
        port_abi_digest: digest(13),
        owner_module: id("hepta.memory.read.owner"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("learning.eval.memory-read"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn profile() -> CellRoleMetricProfileV1 {
    CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::MemoryRead,
        digest(20),
        digest(21),
        digest(22),
        digest(23),
    )
}

fn metric_receipt(definition: &CellDefinitionV2) -> CellRoleMetricReceiptV1 {
    let profile = profile();
    let metrics = CellRoleMetricKindV1::standard_for_role(CellRoleV1::MemoryRead)
        .iter()
        .map(|kind| crate::role_gates::CellRoleMetricV1 {
            kind: *kind,
            unit: kind.unit(),
            value: 1,
            sample_count: 1,
            observation_digest: digest(kind.tag()),
        })
        .collect();
    CellRoleMetricReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        role: definition.role,
        proposer_id: id("memory-read.proposer"),
        evaluator_id: id("learning.eval.memory-read"),
        profile_digest: profile.content_digest().expect("profile digest"),
        baseline_digest: digest(21),
        evaluation_window_digest: digest(23),
        metrics,
        evidence_digest: digest(24),
        authority: AuthorityPosture::DENY_ALL,
    }
}

struct FixtureOwner {
    definition: CellDefinitionV2,
}

impl RoleQualificationOwnerV1 for FixtureOwner {
    fn definition(&self) -> &CellDefinitionV2 {
        &self.definition
    }

    fn reload_artifact(
        &mut self,
    ) -> Result<RoleQualificationArtifactReceiptV1, RoleQualificationOwnerErrorV1> {
        Ok(RoleQualificationArtifactReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            role: self.definition.role,
            definition_digest: self.definition.content_digest().expect("definition"),
            artifact_digest: digest(30),
            cas_receipt_digest: digest(31),
            registry_receipt_digest: digest(32),
            state_checkpoint_digest: digest(33),
            reload_receipt_digest: digest(34),
            origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn step(
        &mut self,
        input_frontier_digest: Digest32,
    ) -> Result<CellStepReceiptV1, RoleQualificationOwnerErrorV1> {
        Ok(CellStepReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            scope_digest: self.definition.scope_digest,
            role: self.definition.role,
            capability_digest: self.definition.capability_digest().expect("capability"),
            input_frontier_digest,
            state_predecessor_digest: digest(35),
            state_successor_digest: digest(36),
            output_digest: digest(37),
            uncertainty_ppm: 1,
            ood_ppm: 2,
            resource_receipt_digest: digest(38),
            evidence_digest: digest(39),
            status: CellStepStatusV1::Accepted,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn exercise_fault(
        &mut self,
        kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationFaultReceiptV1, RoleQualificationOwnerErrorV1> {
        Ok(RoleQualificationFaultReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            role: self.definition.role,
            kind,
            recovery_receipt_digest: digest(40),
            rollback_receipt_digest: digest(41),
            tombstone_receipt_digest: digest(42),
            no_resurrection_witness_digest: digest(43),
            recovered: true,
            rollback_verified: true,
            no_resurrection_verified: true,
            origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[test]
fn harness_joins_owner_artifact_step_metrics_fault_and_evaluator() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = FixtureOwner { definition };
    let receipt = harness
        .qualify(
            &mut owner,
            digest(50),
            &metric_receipt(&harness.definition),
            RoleQualificationFaultKindV1::CheckpointRestart,
            digest(51),
        )
        .expect("qualification receipt");
    assert_eq!(receipt.role, CellRoleV1::MemoryRead);
    assert_eq!(
        receipt.origin,
        RoleQualificationEvidenceOriginV1::RepositoryQualification
    );
    assert!(receipt.validate().is_ok());
    assert!(!receipt.content_digest().is_zero());
}

#[test]
fn harness_rejects_owner_definition_mismatch() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = FixtureOwner {
        definition: {
            let mut value = definition;
            value.generation = Generation::new(2).expect("generation");
            value
        },
    };
    let result = harness.qualify(
        &mut owner,
        digest(50),
        &metric_receipt(&harness.definition),
        RoleQualificationFaultKindV1::ArtifactReload,
        digest(51),
    );
    assert_eq!(
        result,
        Err(RoleQualificationErrorV1::Binding("owner definition"))
    );
}

#[test]
fn target_host_origin_does_not_create_acceptance_flag() {
    let definition = definition();
    let mut owner = FixtureOwner { definition };
    let artifact = owner.reload_artifact().expect("artifact");
    assert_eq!(
        artifact.origin,
        RoleQualificationEvidenceOriginV1::RepositoryQualification
    );
    assert!(!artifact.content_digest().is_zero());
    // The receipt shape intentionally has no production/retention bit.
    let fields = format!("{artifact:?}");
    assert!(!fields.contains("production_qualified"));
}

#[test]
fn typed_independent_evaluator_path_binds_pre_evaluator_evidence() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut evidence_owner = FixtureOwner {
        definition: definition.clone(),
    };
    let input = digest(50);
    let artifact = evidence_owner.reload_artifact().expect("artifact");
    let step = evidence_owner.step(input).expect("step");
    let metric = metric_receipt(&definition);
    let fault = evidence_owner
        .exercise_fault(RoleQualificationFaultKindV1::Rollback)
        .expect("fault");
    let evaluated_receipt_digest = harness
        .evidence_bundle_digest(&artifact, &step, &metric, &fault)
        .expect("evidence digest");
    let evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        role: definition.role,
        evaluator_id: id("independent.observer"),
        proposer_id: id("memory-read.proposer"),
        evaluated_receipt_digest,
        disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
        evidence_digest: digest(52),
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut owner = FixtureOwner { definition };
    let receipt = harness
        .qualify_with_independent_evaluator(
            &mut owner,
            input,
            &metric,
            RoleQualificationFaultKindV1::Rollback,
            &evaluator,
        )
        .expect("typed evaluation");
    assert_eq!(receipt.evaluator_receipt_digest, evaluator.content_digest());
}

#[test]
fn typed_independent_evaluator_rejects_self_evaluation() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut evidence_owner = FixtureOwner {
        definition: definition.clone(),
    };
    let input = digest(50);
    let artifact = evidence_owner.reload_artifact().expect("artifact");
    let step = evidence_owner.step(input).expect("step");
    let metric = metric_receipt(&definition);
    let fault = evidence_owner
        .exercise_fault(RoleQualificationFaultKindV1::Rollback)
        .expect("fault");
    let evaluator = RoleIndependentEvaluatorReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        role: definition.role,
        evaluator_id: id("memory-read.proposer"),
        proposer_id: id("memory-read.proposer"),
        evaluated_receipt_digest: harness
            .evidence_bundle_digest(&artifact, &step, &metric, &fault)
            .expect("evidence digest"),
        disposition: RoleIndependentEvaluatorDispositionV1::Retain,
        evidence_digest: digest(53),
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut owner = FixtureOwner { definition };
    let result = harness.qualify_with_independent_evaluator(
        &mut owner,
        input,
        &metric,
        RoleQualificationFaultKindV1::Rollback,
        &evaluator,
    );
    assert_eq!(result, Err(RoleQualificationErrorV1::EvaluatorIsProposer));
}

#[derive(Clone, Copy)]
enum ReceiptSubstitution {
    Scope,
    Capability,
    FaultKind,
}

struct SubstitutingOwner {
    original: FixtureOwner,
    substitution: ReceiptSubstitution,
}

impl RoleQualificationOwnerV1 for SubstitutingOwner {
    fn definition(&self) -> &CellDefinitionV2 {
        self.original.definition()
    }

    fn reload_artifact(
        &mut self,
    ) -> Result<RoleQualificationArtifactReceiptV1, RoleQualificationOwnerErrorV1> {
        self.original.reload_artifact()
    }

    fn step(
        &mut self,
        input_frontier_digest: Digest32,
    ) -> Result<CellStepReceiptV1, RoleQualificationOwnerErrorV1> {
        let mut receipt = self.original.step(input_frontier_digest)?;
        match self.substitution {
            ReceiptSubstitution::Scope => receipt.scope_digest = digest(80),
            ReceiptSubstitution::Capability => receipt.capability_digest = digest(81),
            ReceiptSubstitution::FaultKind => {}
        }
        Ok(receipt)
    }

    fn exercise_fault(
        &mut self,
        kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationFaultReceiptV1, RoleQualificationOwnerErrorV1> {
        let mut receipt = self.original.exercise_fault(kind)?;
        if matches!(self.substitution, ReceiptSubstitution::FaultKind) {
            receipt.kind = RoleQualificationFaultKindV1::Rollback;
        }
        Ok(receipt)
    }
}

#[test]
fn harness_rejects_step_scope_and_capability_substitution() {
    for substitution in [ReceiptSubstitution::Scope, ReceiptSubstitution::Capability] {
        let definition = definition();
        let harness =
            RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
        let mut owner = SubstitutingOwner {
            original: FixtureOwner { definition },
            substitution,
        };
        assert_eq!(
            harness.qualify(
                &mut owner,
                digest(50),
                &metric_receipt(&harness.definition),
                RoleQualificationFaultKindV1::ArtifactReload,
                digest(51),
            ),
            Err(RoleQualificationErrorV1::Binding("step receipt"))
        );
    }
}

#[test]
fn evidence_digest_rejects_step_scope_and_capability_substitution() {
    for substitution in [ReceiptSubstitution::Scope, ReceiptSubstitution::Capability] {
        let definition = definition();
        let harness =
            RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
        let mut owner = SubstitutingOwner {
            original: FixtureOwner { definition },
            substitution,
        };
        let artifact = owner.reload_artifact().expect("artifact");
        let step = owner.step(digest(50)).expect("structural step");
        let fault = owner
            .exercise_fault(RoleQualificationFaultKindV1::ArtifactReload)
            .expect("fault");
        assert_eq!(
            harness.evidence_bundle_digest(
                &artifact,
                &step,
                &metric_receipt(&harness.definition),
                &fault,
            ),
            Err(RoleQualificationErrorV1::Binding("step receipt"))
        );
    }
}

#[test]
fn harness_rejects_a_different_fault_than_requested() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = SubstitutingOwner {
        original: FixtureOwner { definition },
        substitution: ReceiptSubstitution::FaultKind,
    };
    assert_eq!(
        harness.qualify(
            &mut owner,
            digest(50),
            &metric_receipt(&harness.definition),
            RoleQualificationFaultKindV1::ArtifactReload,
            digest(51),
        ),
        Err(RoleQualificationErrorV1::Binding("requested fault kind"))
    );
}

#[derive(Clone, Copy, Debug)]
enum QualificationBindingDrift {
    DefinitionObjective,
    CapabilityObjective,
    MetricObjective,
    EvaluationProfile,
}

fn change_qualification_binding(
    drift: QualificationBindingDrift,
    definition: &mut CellDefinitionV2,
    profile: &mut CellRoleMetricProfileV1,
) -> RoleQualificationErrorV1 {
    match drift {
        QualificationBindingDrift::DefinitionObjective => definition.objective_digest = digest(91),
        QualificationBindingDrift::CapabilityObjective => {
            definition.capability_profile.objective_digest = digest(92);
        }
        QualificationBindingDrift::MetricObjective => profile.objective_digest = digest(93),
        QualificationBindingDrift::EvaluationProfile => {
            definition.capability_profile.evaluation_profile_digest = digest(94);
            return RoleQualificationErrorV1::Binding("evaluation profile");
        }
    }
    RoleQualificationErrorV1::Binding("objective")
}

#[test]
fn harness_rejects_objective_and_evaluation_profile_mismatch() {
    for drift in [
        QualificationBindingDrift::DefinitionObjective,
        QualificationBindingDrift::CapabilityObjective,
        QualificationBindingDrift::MetricObjective,
        QualificationBindingDrift::EvaluationProfile,
    ] {
        let mut definition = definition();
        let mut profile = profile();
        let error = change_qualification_binding(drift, &mut definition, &mut profile);
        assert_eq!(
            RoleQualificationHarnessV1::new(definition, profile),
            Err(error),
            "drift: {drift:?}"
        );
    }
}

#[test]
fn all_qualification_entrypoints_revalidate_public_configuration() {
    for drift in [
        QualificationBindingDrift::DefinitionObjective,
        QualificationBindingDrift::CapabilityObjective,
        QualificationBindingDrift::MetricObjective,
        QualificationBindingDrift::EvaluationProfile,
    ] {
        let definition = definition();
        let mut harness =
            RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
        let mut owner = FixtureOwner { definition };
        let input = digest(50);
        let artifact = owner.reload_artifact().expect("artifact");
        let step = owner.step(input).expect("step");
        let metric = metric_receipt(&harness.definition);
        let fault = owner
            .exercise_fault(RoleQualificationFaultKindV1::Rollback)
            .expect("fault");
        let evaluator = RoleIndependentEvaluatorReceiptV1 {
            cell_id: harness.definition.cell_id.clone(),
            generation: harness.definition.generation,
            role: harness.definition.role,
            evaluator_id: id("independent.observer"),
            proposer_id: id("memory-read.proposer"),
            evaluated_receipt_digest: harness
                .evidence_bundle_digest(&artifact, &step, &metric, &fault)
                .expect("evidence digest"),
            disposition: RoleIndependentEvaluatorDispositionV1::InsufficientEvidence,
            evidence_digest: digest(52),
            authority: AuthorityPosture::DENY_ALL,
        };
        let error = change_qualification_binding(
            drift,
            &mut harness.definition,
            &mut harness.metric_profile,
        );
        assert_eq!(
            harness.qualify(
                &mut owner,
                input,
                &metric,
                RoleQualificationFaultKindV1::Rollback,
                digest(51),
            ),
            Err(error.clone()),
            "legacy qualification, drift: {drift:?}"
        );
        assert_eq!(
            harness.qualify_with_independent_evaluator(
                &mut owner,
                input,
                &metric,
                RoleQualificationFaultKindV1::Rollback,
                &evaluator,
            ),
            Err(error.clone()),
            "typed qualification, drift: {drift:?}"
        );
        assert_eq!(
            harness.evidence_bundle_digest(&artifact, &step, &metric, &fault),
            Err(error),
            "evidence bundle, drift: {drift:?}"
        );
    }
}

struct MismatchedOwner {
    inner: FixtureOwner,
    field: usize,
}

impl RoleQualificationOwnerV1 for MismatchedOwner {
    fn definition(&self) -> &CellDefinitionV2 {
        &self.inner.definition
    }

    fn reload_artifact(
        &mut self,
    ) -> Result<RoleQualificationArtifactReceiptV1, RoleQualificationOwnerErrorV1> {
        self.inner.reload_artifact()
    }

    fn step(
        &mut self,
        input_frontier_digest: Digest32,
    ) -> Result<CellStepReceiptV1, RoleQualificationOwnerErrorV1> {
        let mut step = self.inner.step(input_frontier_digest)?;
        match self.field {
            0 => step.scope_digest = digest(/*seed*/ 61),
            1 => step.capability_digest = digest(/*seed*/ 62),
            _ => {}
        }
        Ok(step)
    }

    fn exercise_fault(
        &mut self,
        kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationFaultReceiptV1, RoleQualificationOwnerErrorV1> {
        let mut fault = self.inner.exercise_fault(kind)?;
        if self.field == 2 {
            fault.kind = RoleQualificationFaultKindV1::Rollback;
        }
        Ok(fault)
    }
}

#[test]
fn harness_rejects_step_scope_and_capability_drift() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    for field in 0..2 {
        let mut owner = MismatchedOwner {
            inner: FixtureOwner {
                definition: definition.clone(),
            },
            field,
        };
        let result = harness.qualify(
            &mut owner,
            digest(/*seed*/ 50),
            &metric_receipt(&definition),
            RoleQualificationFaultKindV1::CheckpointRestart,
            digest(/*seed*/ 51),
        );
        assert_eq!(
            result,
            Err(RoleQualificationErrorV1::Binding("step receipt"))
        );
    }
}

#[test]
fn evidence_bundle_rejects_step_scope_and_capability_drift() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = FixtureOwner {
        definition: definition.clone(),
    };
    let artifact = owner.reload_artifact().expect("artifact");
    let step = owner.step(digest(/*seed*/ 50)).expect("step");
    let metric = metric_receipt(&definition);
    let fault = owner
        .exercise_fault(RoleQualificationFaultKindV1::CheckpointRestart)
        .expect("fault");
    harness
        .evidence_bundle_digest(&artifact, &step, &metric, &fault)
        .expect("matching records");
    for field in 0..2 {
        let mut other = step.clone();
        if field == 0 {
            other.scope_digest = digest(/*seed*/ 61);
        } else {
            other.capability_digest = digest(/*seed*/ 62);
        }
        other.validate().expect("valid step shape");
        assert_eq!(
            harness.evidence_bundle_digest(&artifact, &other, &metric, &fault),
            Err(RoleQualificationErrorV1::Binding("step receipt"))
        );
    }
}

#[test]
fn harness_rejects_a_different_fault_scenario() {
    let definition = definition();
    let harness = RoleQualificationHarnessV1::new(definition.clone(), profile()).expect("harness");
    let mut owner = MismatchedOwner {
        inner: FixtureOwner {
            definition: definition.clone(),
        },
        field: 2,
    };
    let result = harness.qualify(
        &mut owner,
        digest(/*seed*/ 50),
        &metric_receipt(&definition),
        RoleQualificationFaultKindV1::CheckpointRestart,
        digest(/*seed*/ 51),
    );
    assert_eq!(
        result,
        Err(RoleQualificationErrorV1::Binding("requested fault kind"))
    );
}
