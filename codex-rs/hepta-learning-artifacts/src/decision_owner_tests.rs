use super::*;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;
use std::fs;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn probability_ppm(ppm: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(
        ((u128::from(ProbabilityQ32::ONE.raw()) * u128::from(ppm)) / 1_000_000) as u64,
    )
    .expect("probability")
}

fn profile_and_request() -> (CanonicalPolicyProfileV1, CalibratedDecisionRequestV1) {
    let policy = digest("decision-policy");
    let objective_class = digest("decision-objective-class");
    let calibration = digest("decision-calibration");
    let ood = digest("decision-ood");
    let candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("candidate:one"),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::ONE,
        calibrated_confidence: probability_ppm(900_000),
        ood_score: probability_ppm(100_000),
        assignment_probability: ProbabilityQ32::ZERO,
        support_digest: digest("candidate-support"),
    }];
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("decision-profile"),
        policy_digest: policy,
        objective_class_digest: objective_class,
        generation: 1,
        valid_from_sequence: 1,
        expires_after_sequence: 100,
        minimum_confidence: probability_ppm(700_000),
        maximum_ece_ppm: 30_000,
        maximum_ood_false_acceptance_ppm: 2_000,
        maximum_in_domain_score: probability_ppm(500_000),
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: policy,
            feature_schema_digest: digest("features"),
            output_schema_digest: digest("outputs"),
            score_semantics_digest: digest("semantics"),
            scorer_contract_digest: digest("scorer"),
        },
        calibration_dataset_digest: digest("calibration-data"),
        ood_dataset_digest: digest("ood-data"),
        calibration_artifact_digest: calibration,
        ood_artifact_digest: ood,
    };
    let completeness = CandidateSetCompletenessBindingV1 {
        receipt_digest: digest("complete"),
        generator_digest: digest("generator"),
        grammar_digest: digest("grammar"),
        hard_filter_digest: digest("filter"),
        truncation_digest: digest("truncation"),
        candidate_set_digest: canonical_candidate_set_digest_v1(&candidates)
            .expect("candidate set"),
        canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)
            .expect("candidate order"),
        candidate_count: 1,
        omitted_count_bound: 0,
    };
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("decision:one"),
        objective_digest: digest("objective"),
        objective_class_digest: objective_class,
        state_digest: digest("initial-state"),
        policy_digest: policy,
        policy_generation: 1,
        sequence: 1,
        minimum_confidence: profile.minimum_confidence,
        maximum_ece_ppm: profile.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: profile.maximum_ood_false_acceptance_ppm,
        risk_class: RiskClass::Low,
        completeness,
        calibration: CalibrationArtifactV1 {
            artifact_digest: calibration,
            policy_digest: policy,
            objective_class_digest: objective_class,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            measured_ece_ppm: 10_000,
            subgroup_audit_digest: digest("subgroup"),
        },
        ood: OodArtifactV1 {
            artifact_digest: ood,
            policy_digest: policy,
            detector_digest: digest("detector"),
            support_digest: digest("ood-support"),
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            maximum_in_domain_score: profile.maximum_in_domain_score,
            measured_false_acceptance_ppm: 1_000,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    (profile, request)
}

fn definition(profile_digest: Digest32) -> CellDefinitionV2 {
    let state_schema = digest("decision-state-schema");
    CellDefinitionV2 {
        cell_id: id("cell.decision.integration"),
        generation: Generation::new(1).expect("generation"),
        scope_digest: digest("scope"),
        lineage_digest: digest("lineage"),
        role: CellRoleV1::Decision,
        capability_profile: CellCapabilityProfileV1 {
            role: CellRoleV1::Decision,
            observation_schema_digest: digest("observation"),
            output_schema_digest: digest("output"),
            state_schema_digest: state_schema,
            input_port_digest: digest("input-port"),
            output_port_digest: digest("output-port"),
            termination_port_digest: digest("termination-port"),
            owner_module: id("hepta-intuition::decide_calibrated_v3"),
            persistence_class: CellPersistenceClassV1::Durable,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: digest("objective"),
            resource_budget_digest: digest("budget"),
            evaluation_profile_digest: digest("evaluation"),
            authority: AuthorityPosture::DENY_ALL,
        },
        parameter_bundle_digest: profile_digest,
        state_schema_digest: state_schema,
        port_abi_digest: digest("port-abi"),
        owner_module: id("hepta-intuition::decide_calibrated_v3"),
        objective_digest: digest("objective"),
        fallback_role: None,
        evidence_owner: id("hepta.learning.eval"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

// The owner tests in this module intentionally focus on policy/state
// binding.  CAS publication and signed receipts are exercised by
// `production_owner` tests; combining both boundaries here is done by
// integration tests on target hosts where the artifact bytes are real.
#[test]
fn policy_payload_is_stable_and_nonempty() {
    assert!(!DECISION_POLICY_PAYLOAD_SCHEMA_V1.is_empty());
    assert!(!DECISION_STATE_PAYLOAD_SCHEMA_V1.is_empty());
}

#[test]
fn cas_execute_persist_reopen_and_tombstone_round_trip() {
    let key = SigningKey::from_bytes(&[41; 32]);
    let host = Some(digest("host-evidence"));
    let observer = Some(digest("observer-evidence"));
    let (profile, mut request) = profile_and_request();
    let profile_digest = canonical_policy_profile_digest_v1(&profile).expect("profile digest");
    let definition = definition(profile_digest);
    let state_owner_id = id("decision.state.owner");
    let mut state_owner =
        StateCheckpointOwnerV1::new(state_owner_id.clone(), key.clone()).expect("state owner");
    let initial_state = state_owner
        .commit(
            id("decision.state.initial"),
            definition.cell_id.clone(),
            definition.generation,
            definition.state_schema_digest,
            Digest32::ZERO,
            digest("initial-state").as_array().to_vec(),
            host,
            observer,
        )
        .expect("initial state");

    let artifact_id = id("artifact.decision.policy");
    let payload = decision_policy_artifact_payload_v1(&profile).expect("policy payload");
    let mut registry = ArtifactRegistry::new();
    registry
        .append(crate::ArtifactEvent::Register {
            event_id: id("artifact.register"),
            manifest: crate::ArtifactManifest {
                artifact_id: artifact_id.clone(),
                kind: crate::ArtifactKind::Policy,
                generation: definition.generation,
                predecessor_id: None,
                content_digest: Digest32::of_bytes(&payload),
                objective_digest: definition.objective_digest,
                support_digest: digest("artifact-support"),
                producer_id: id("decision.artifact.owner"),
                compatibility_digest: definition.port_abi_digest,
                encoded_size_bytes: payload.len() as u64,
            },
        })
        .expect("register policy");
    let artifact_root = std::env::temp_dir().join(format!(
        "hepta-decision-artifact-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    fs::create_dir(&artifact_root).expect("artifact root");
    let artifact_owner =
        ArtifactCasOwnerV1::new(id("decision.cas.owner"), key.clone()).expect("cas owner");
    let write = artifact_owner
        .write_candidate(
            id("artifact.write"),
            &artifact_root,
            "policy.bin",
            &registry,
            &artifact_id,
            &payload,
            host,
            observer,
        )
        .expect("write policy");
    let artifact = DecisionPolicyArtifactBindingV1 {
        artifact_id,
        expected_write: write,
        state_checkpoint_digest: initial_state.content_digest(),
        source_owner: id("decision.artifact.owner"),
        origin: RoleQualificationEvidenceOriginV1::RepositoryQualification,
    };
    let state_path = artifact_root.join("state.snapshot");
    DurableStateOwnerV1::persist(&state_path, &state_owner.snapshot()).expect("persist initial");
    let mut owner = DecisionCellOwnerV1::new(
        definition.clone(),
        profile.clone(),
        artifact.clone(),
        artifact_owner.clone(),
        state_owner,
        initial_state.clone(),
    )
    .expect("decision owner");
    owner
        .load_committed_artifact(
            id("artifact.load"),
            File::open(artifact_root.join("policy.bin")).expect("open policy"),
            &registry,
            "policy.bin",
        )
        .expect("load policy");
    let capability = definition.capability_digest().expect("capability");
    let context = CellAdapterContextV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: CellRoleV1::Decision,
        capability_digest: capability,
        input_frontier_digest: digest("frontier"),
        state_predecessor_digest: initial_state.state_digest,
        resource_receipt_digest: digest("resource"),
        evidence_digest: digest("evidence"),
    };
    request.state_digest = initial_state.state_digest;
    owner
        .execute(&context, request.clone(), None, 1_000, 500)
        .expect("execute");
    let successor = owner
        .commit_successor_state_persisted(&state_path)
        .expect("commit successor");
    assert_ne!(successor.state_digest, initial_state.state_digest);
    let mut repeated_context = context.clone();
    repeated_context.state_predecessor_digest = successor.state_digest;
    let mut repeated_request = request;
    repeated_request.state_digest = successor.state_digest;
    owner
        .execute(
            &repeated_context,
            repeated_request,
            /*authentication*/ None,
            /*uncertainty_ppm*/ 1_000,
            /*ood_ppm*/ 500,
        )
        .expect("real second execution with a conflicting operation identity");
    let before_conflict = owner.state_owner.snapshot();
    assert!(matches!(
        owner.commit_successor_state(),
        Err(DecisionCellOwnerErrorV1::Artifact(
            ProductionOwnerError::StateConflict(_)
        ))
    ));
    assert!(owner.pending.is_some());
    assert_eq!(owner.phase(), DecisionCellPhaseV1::Running);
    assert_eq!(owner.current_state, successor);
    assert_eq!(owner.state_owner.snapshot(), before_conflict);
    let in_memory = owner
        .recover_restart()
        .expect("explicitly discard uncommitted execution");
    assert!(!in_memory.recovered);
    assert_eq!(
        in_memory.checkpoint_receipt_digest,
        successor.receipt_digest
    );
    assert_eq!(owner.phase(), DecisionCellPhaseV1::Ready);
    assert!(
        owner
            .recover_restart_persisted(&state_path, SigningKey::from_bytes(&[98; 32]))
            .is_err()
    );
    let durable_restart = owner
        .recover_restart_persisted(&state_path, key.clone())
        .expect("actual signed snapshot reopen");
    assert!(durable_restart.recovered);
    assert_eq!(
        durable_restart.restored_state_digest,
        successor.state_digest
    );
    let intact_snapshot = fs::read(&state_path).expect("snapshot");
    fs::write(&state_path, b"corrupt decision snapshot").expect("corrupt local fixture");
    let before_failed_reopen = owner.state_owner.snapshot();
    assert!(
        owner
            .recover_restart_persisted(&state_path, key.clone())
            .is_err()
    );
    assert_eq!(owner.state_owner.snapshot(), before_failed_reopen);
    fs::write(&state_path, &intact_snapshot).expect("restore exact fixture bytes");
    owner
        .recover_restart_persisted(&state_path, key.clone())
        .expect("authenticate restored fixture");
    let mut reopened = DecisionCellOwnerV1::reopen_from_state_snapshot(
        &state_path,
        state_owner_id,
        key.clone(),
        definition,
        profile,
        artifact,
        artifact_owner,
        initial_state,
    )
    .expect("reopen active successor");
    assert_eq!(reopened.phase(), DecisionCellPhaseV1::Unloaded);
    reopened
        .load_committed_artifact(
            id("artifact.reload"),
            File::open(artifact_root.join("policy.bin")).expect("reopen policy"),
            &registry,
            "policy.bin",
        )
        .expect("reload policy");
    assert_eq!(reopened.phase(), DecisionCellPhaseV1::Ready);
    reopened.retire().expect("retire");
    let retired_snapshot = reopened.state_owner.snapshot();
    assert!(matches!(
        reopened.load_committed_artifact(
            id("artifact.after-retire"),
            File::open(artifact_root.join("policy.bin")).expect("policy"),
            &registry,
            "policy.bin",
        ),
        Err(DecisionCellOwnerErrorV1::InvalidPhase(
            DecisionCellPhaseV1::Retired
        ))
    ));
    assert_eq!(reopened.phase(), DecisionCellPhaseV1::Retired);
    assert_eq!(reopened.state_owner.snapshot(), retired_snapshot);
    let tombstone = reopened
        .tombstone_persisted(&state_path)
        .expect("tombstone");
    assert!(tombstone.tombstoned);
    let mut tombstoned = DecisionCellOwnerV1::reopen_from_state_snapshot(
        &state_path,
        id("decision.state.owner"),
        key,
        reopened.definition().clone(),
        reopened.profile.clone(),
        reopened.artifact.clone(),
        reopened.artifact_owner.clone(),
        reopened.initial_state.clone(),
    )
    .expect("reopen tombstone");
    assert_eq!(tombstoned.phase(), DecisionCellPhaseV1::Tombstoned);
    assert!(matches!(
        tombstoned.load_committed_artifact(
            id("artifact.after-tombstone"),
            File::open(artifact_root.join("policy.bin")).expect("policy"),
            &registry,
            "policy.bin",
        ),
        Err(DecisionCellOwnerErrorV1::Tombstoned)
    ));
    fs::remove_dir_all(artifact_root).expect("cleanup");
}
