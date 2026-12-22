use super::*;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: u8) -> Digest32 {
    Digest32::of_bytes(&[value])
}

pub(super) fn profile() -> CanonicalPolicyProfileV1 {
    CanonicalPolicyProfileV1 {
        profile_id: id("profile.decision"),
        policy_digest: digest(/*value*/ 1),
        objective_class_digest: digest(/*value*/ 2),
        generation: 1,
        valid_from_sequence: 1,
        expires_after_sequence: 100,
        minimum_confidence: ProbabilityQ32::from_raw(/*raw*/ 1).expect("probability"),
        maximum_ece_ppm: 10_000,
        maximum_ood_false_acceptance_ppm: 10_000,
        maximum_in_domain_score: ProbabilityQ32::from_raw(/*raw*/ 1).expect("probability"),
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest(/*value*/ 3),
            feature_schema_digest: digest(/*value*/ 4),
            output_schema_digest: digest(/*value*/ 5),
            score_semantics_digest: digest(/*value*/ 6),
            scorer_contract_digest: digest(/*value*/ 7),
        },
        calibration_dataset_digest: digest(/*value*/ 8),
        ood_dataset_digest: digest(/*value*/ 9),
        calibration_artifact_digest: digest(/*value*/ 10),
        ood_artifact_digest: digest(/*value*/ 11),
    }
}

pub(super) fn definition(parameter_bundle_digest: Digest32) -> CellDefinitionV2 {
    let role = CellRoleV1::Decision;
    let state = digest(/*value*/ 13);
    CellDefinitionV2 {
        cell_id: id("cell.decision.owner"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        scope_digest: digest(/*value*/ 14),
        lineage_digest: digest(/*value*/ 15),
        role,
        capability_profile: CellCapabilityProfileV1 {
            role,
            observation_schema_digest: digest(/*value*/ 16),
            output_schema_digest: digest(/*value*/ 17),
            state_schema_digest: state,
            input_port_digest: digest(/*value*/ 18),
            output_port_digest: digest(/*value*/ 19),
            termination_port_digest: digest(/*value*/ 20),
            owner_module: id("hepta-intuition::decide_calibrated_v3"),
            persistence_class: CellPersistenceClassV1::Durable,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: digest(/*value*/ 21),
            resource_budget_digest: digest(/*value*/ 22),
            evaluation_profile_digest: digest(/*value*/ 23),
            authority: AuthorityPosture::DENY_ALL,
        },
        parameter_bundle_digest,
        state_schema_digest: state,
        port_abi_digest: digest(/*value*/ 24),
        owner_module: id("hepta-intuition::decide_calibrated_v3"),
        objective_digest: digest(/*value*/ 21),
        fallback_role: None,
        evidence_owner: id("hepta.learning.eval"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn checkpoint_round_trip_binds_definition_profile_and_artifact() {
    let profile = profile();
    let artifact = digest(/*value*/ 25);
    let mut owner = DecisionCellOwnerV1::load_committed(
        definition(artifact),
        profile.clone(),
        artifact,
        digest(/*value*/ 26),
    )
    .expect("owner");
    owner.state.sequence = 4;
    owner.state.current_state_digest = digest(/*value*/ 27);
    owner.state.history.push(digest(/*value*/ 27));
    let path = std::env::temp_dir().join(format!(
        "hepta-decision-checkpoint-{}-{}.bin",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    let checksum = owner.save_checkpoint(&path).expect("save");
    let mut restored = DecisionCellOwnerV1::load_committed(
        definition(artifact),
        profile,
        artifact,
        digest(/*value*/ 99),
    )
    .expect("restored owner");
    assert_eq!(
        restored.restore_checkpoint(&path).expect("restore"),
        checksum
    );
    assert_eq!(restored.state().current_state_digest, digest(/*value*/ 27));
    let mut bytes = std::fs::read(&path).expect("read");
    *bytes.last_mut().expect("bytes") ^= 0x20;
    std::fs::write(&path, bytes).expect("tamper");
    assert_eq!(
        restored.restore_checkpoint(&path),
        Err(DecisionCellOwnerErrorV1::InvalidCheckpoint)
    );
    let _ = std::fs::remove_file(path);
}

fn execution_input(
    owner: &DecisionCellOwnerV1,
) -> (CalibratedDecisionRequestV1, CellAdapterContextV1) {
    use codex_hepta_intuition::AssignmentModeV1;
    use codex_hepta_intuition::CalibratedActionCandidateV1;
    use codex_hepta_intuition::CalibrationArtifactV1;
    use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
    use codex_hepta_intuition::OodArtifactV1;
    use codex_hepta_intuition::RiskClass;
    use codex_hepta_intuition::canonical_candidate_order_digest_v1;
    use codex_hepta_intuition::canonical_candidate_set_digest_v1;
    use codex_hepta_types::FixedQ32;

    let profile = &owner.profile;
    let candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("candidate.history-boundary"),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(/*raw*/ 10),
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ONE,
        support_digest: digest(/*value*/ 31),
    }];
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("decision.history-boundary"),
        objective_digest: owner.definition.objective_digest,
        objective_class_digest: profile.objective_class_digest,
        state_digest: owner.state.current_state_digest,
        policy_digest: profile.policy_digest,
        policy_generation: profile.generation,
        sequence: owner.state.sequence + 1,
        minimum_confidence: profile.minimum_confidence,
        maximum_ece_ppm: profile.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: profile.maximum_ood_false_acceptance_ppm,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(/*value*/ 32),
            generator_digest: digest(/*value*/ 33),
            grammar_digest: digest(/*value*/ 34),
            hard_filter_digest: digest(/*value*/ 35),
            truncation_digest: digest(/*value*/ 36),
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates).expect("set"),
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)
                .expect("order"),
            candidate_count: 1,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: profile.calibration_artifact_digest,
            policy_digest: profile.policy_digest,
            objective_class_digest: profile.objective_class_digest,
            generation: profile.generation,
            valid_from_sequence: profile.valid_from_sequence,
            expires_after_sequence: profile.expires_after_sequence,
            measured_ece_ppm: 0,
            subgroup_audit_digest: digest(/*value*/ 37),
        },
        ood: OodArtifactV1 {
            artifact_digest: profile.ood_artifact_digest,
            policy_digest: profile.policy_digest,
            detector_digest: digest(/*value*/ 38),
            support_digest: digest(/*value*/ 39),
            generation: profile.generation,
            valid_from_sequence: profile.valid_from_sequence,
            expires_after_sequence: profile.expires_after_sequence,
            maximum_in_domain_score: profile.maximum_in_domain_score,
            measured_false_acceptance_ppm: 0,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let context = CellAdapterContextV1 {
        cell_id: owner.cell_id.clone(),
        generation: owner.definition.generation,
        scope_digest: owner.definition.scope_digest,
        role: CellRoleV1::Decision,
        capability_digest: owner.definition.capability_digest().expect("capability"),
        input_frontier_digest: digest(/*value*/ 40),
        state_predecessor_digest: owner.state.current_state_digest,
        resource_receipt_digest: digest(/*value*/ 41),
        evidence_digest: digest(/*value*/ 42),
    };
    (request, context)
}

#[test]
fn history_capacity_keeps_successful_and_restored_decisions_checkpointable() {
    let artifact = digest(/*value*/ 25);
    let initial = digest(/*value*/ 26);
    let mut owner =
        DecisionCellOwnerV1::load_committed(definition(artifact), profile(), artifact, initial)
            .expect("owner");
    owner
        .state
        .history
        .resize(DECISION_CHECKPOINT_MAX_HISTORY_V1 - 1, initial);
    let (request, context) = execution_input(&owner);
    let execution = owner
        .execute(request, &context, None, 0, 0)
        .expect("last history entry");
    let before = owner.state().clone();
    assert_eq!(before.history.len(), DECISION_CHECKPOINT_MAX_HISTORY_V1);
    let (request, context) = execution_input(&owner);
    assert_eq!(
        owner.execute(request, &context, None, 0, 0),
        Err(DecisionCellOwnerErrorV1::InvalidCheckpoint)
    );
    assert_eq!(owner.state(), &before);
    assert_eq!(
        owner.replay_last().expect("last successful execution"),
        &execution
    );

    let tick = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .expect("clock")
        .as_nanos();
    let directory = std::env::temp_dir().join(format!(
        "hepta-decision-history-{}-{tick}",
        std::process::id()
    ));
    fs::create_dir(&directory).expect("test directory");
    let path = directory.join("checkpoint");
    let checksum = owner
        .save_checkpoint(&path)
        .expect("persist maximum history");
    let mut restored =
        DecisionCellOwnerV1::load_committed(definition(artifact), profile(), artifact, initial)
            .expect("restored owner");
    assert_eq!(
        restored
            .restore_checkpoint(&path)
            .expect("restore maximum history"),
        checksum
    );
    let (request, context) = execution_input(&restored);
    assert_eq!(
        restored.execute(request, &context, None, 0, 0),
        Err(DecisionCellOwnerErrorV1::InvalidCheckpoint)
    );
    assert_eq!(restored.state(), &before);
    assert_eq!(
        restored.replay_last(),
        Err(DecisionCellOwnerErrorV1::NoExecution)
    );
    assert_eq!(
        restored
            .save_checkpoint(directory.join("still-readable"))
            .expect("save after rejection"),
        checksum
    );
    fs::remove_dir_all(directory).expect("cleanup");
}
