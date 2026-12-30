//! Synthetic credentials and observations through actual durable ledger owners.
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_learning_ledger::*;
use codex_hepta_neuron::*;
use codex_hepta_plasticity::ParameterMutationRuleV1;
use codex_hepta_plasticity::ParameterMutationSurfaceV1;
use codex_hepta_plasticity::build_parameter_mutation_policy_v1;
use codex_hepta_types::FixedQ32;

use super::*;

#[path = "native_terminal_owners_test_support.rs"]
pub(crate) mod owners;
pub(crate) use owners::digest;

pub(crate) fn id(value: &str) -> StableId {
    owners::id(value).expect("fixture id")
}

pub(crate) struct Fixture {
    pub root: tempfile::TempDir,
    pub ledger: LedgerWriter,
    pub signing: owners::Signing,
    pub frozen: FrozenTerminalCellV1,
    pub head: CellHeadV1,
    pub definition: CellDefinitionV1,
    pub profile: TerminalHeadUpdateProfileV1,
    pub policy: ParameterMutationPolicyV1,
}

impl Fixture {
    pub fn new(targets: &[FixedQ32]) -> Self {
        let root = tempfile::tempdir().expect("fixture directory");
        let now = owners::now_ms().expect("clock");
        let (mut ledger, signing) = owners::learning(
            &root.path().join("ledger"),
            owners::WitnessMode::Writable,
            now,
        )
        .expect("durable ledger");
        let mut predecessor = Digest32::ZERO;
        for (index, target) in targets.iter().enumerate() {
            let name = format!("head-{index}");
            let decision = owners::decision(&name).expect("decision");
            let evidence = signing
                .sign(
                    LearningEvidenceRoleV1::Generator,
                    &decision_signing_payload_v2(&decision).expect("payload"),
                )
                .expect("Generator signature");
            let appended = ledger
                .append_decision(predecessor, decision.clone(), &evidence, now)
                .expect("actual production decision");
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{name}.outcome-record")),
                outcome_id: id(&format!("{name}.outcome")),
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(now - 20),
                value: Some(*target),
                unit_profile_digest: digest("native-reward-units"),
                support_digest: digest(&format!("{name}.actual-observation")),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now - 10,
                    expected_delay_profile_digest: digest("native-delay-profile"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(now - 5),
                },
            };
            let evidence = signing
                .sign(
                    LearningEvidenceRoleV1::Observer,
                    &outcome_signing_payload_v2(&outcome),
                )
                .expect("independent Observer signature");
            predecessor = ledger
                .append_outcome(appended.chain_digest, outcome, &evidence, now)
                .expect("actual production outcome")
                .chain_digest;
        }
        let freeze = DatasetFreezePlanV2 {
            snapshot_id: id("head-frozen-dataset"),
            objective_digest: digest("native-objective"),
            inclusion_policy_digest: digest("observed-terminal-action-only"),
        };
        let snapshot = ledger.snapshot().expect("snapshot");
        let evidence = signing
            .sign(
                LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(&snapshot, &freeze).expect("freeze payload"),
            )
            .expect("Evaluator signature");
        let dataset = ledger
            .freeze_dataset(freeze, &evidence, now)
            .expect("owner-derived dataset");
        let generation = Generation::new(/*value*/ 1).expect("generation");
        let actions = vec![id("abstain"), id("read")];
        let frozen = freeze_terminal_cell_from_owner_v1(
            &ledger,
            &dataset,
            TerminalCellProfileV1 {
                artifact_id: id("candidate:head"),
                producer_id: id("native-cell-producer"),
                generation: generation.next().expect("next"),
                sensor_id: id("constant-terminal-state"),
                objective_digest: digest("native-objective"),
                run_snapshot_digest: digest("native-run-snapshot"),
                unit_profile_digest: digest("native-reward-units"),
                action_ids: actions.clone(),
                minimum_samples_per_action: 1,
            },
            now,
        )
        .expect("freeze selected-action targets");
        let weights = vec![1, 2, 0, 0, 3, 4, 5, 6];
        // The unchanged uncertainty row ranges over 128 +/- 8*(5+6).
        let bias = vec![7, 0, 11, 128];
        let encoder = digest("encoder");
        let head_digest = canonical_cell_head_digest_v1(
            &id("cell"),
            generation,
            encoder,
            /*input_width*/ 2,
            /*action_width*/ 2,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ 0,
        );
        let head = CellHeadV1::new(
            id("cell"),
            generation,
            encoder,
            head_digest,
            /*input_width*/ 2,
            /*action_width*/ 2,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        )
        .expect("base head");
        let definition = definition(&head);
        let profile = TerminalHeadUpdateProfileV1 {
            scope: CellScopeV1 {
                agent_id: id("agent"),
                cell_id: id("cell"),
                run_id: id("run"),
                principal_digest: digest("principal"),
            },
            base_bundle_digest: definition.bundle_digest,
            source_frontier: digest("frontier"),
            selected_artifact_digest: digest("selected-artifact-manifest"),
            action_ids: actions,
            action_id: id("read"),
            action_index: 1,
            layer_id: id("layer:action"),
            parameter_id: id("parameter:read-bias"),
            window: ProposalWindowV2 {
                window_id: id("window"),
                window_digest: digest("window"),
            },
            lower_bound: FixedQ32::from_raw(-4 * (1 << 32)),
            upper_bound: FixedQ32::from_raw(4 * (1 << 32)),
            output_difference_budget_q24: 4 * (1 << 24),
        };
        let policy = build_parameter_mutation_policy_v1(
            id("parameter-policy"),
            digest("mutation-grammar"),
            profile.selected_artifact_digest,
            profile.window.clone(),
            vec![ParameterMutationRuleV1 {
                parameter_id: profile.parameter_id.clone(),
                layer_id: profile.layer_id.clone(),
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: profile.lower_bound,
                maximum_delta: profile.upper_bound,
            }],
        )
        .expect("mutation policy");
        Self {
            root,
            ledger,
            signing,
            frozen,
            head,
            definition,
            profile,
            policy,
        }
    }

    pub fn port(&self) -> TerminalHeadUpdatePortV1<'_> {
        TerminalHeadUpdatePortV1::new(
            &self.ledger,
            self.frozen.clone(),
            self.head.clone(),
            self.profile.clone(),
            self.policy.clone(),
        )
        .expect("owner-derived port")
    }

    pub fn cell_owner(&self) -> CellPartitionOwnerV1 {
        let mut owner = CellPartitionOwnerV1::new(
            /*max_partitions*/ 1, /*max_receipts_per_partition*/ 16,
        )
        .expect("Cell owner");
        owner
            .admit(
                self.profile.scope.clone(),
                &self.definition,
                self.profile.source_frontier,
                /*writer_epoch*/ 1,
            )
            .expect("actual owner admission");
        owner
    }
}

pub(crate) fn budget() -> CellUpdateBudgetV1 {
    CellUpdateBudgetV1 {
        maximum_dataset_bytes: 1_000_000,
        maximum_steps: 1,
        maximum_elapsed_micros: 10_000_000,
        maximum_working_bytes: u64::MAX,
    }
}

fn definition(head: &CellHeadV1) -> CellDefinitionV1 {
    const Q: i64 = 1 << 24;
    let native = SparseConfig {
        model_digest: head.head_digest(),
        normalization_digest: digest("normalizer"),
        generation: head.generation(),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: head.generation(),
        model_id: id("model"),
        model_manifest_digest: digest("manifest"),
        encoder_digest: head.encoder_digest(),
        head_digest: head.head_digest(),
        weights_digest: digest("weights"),
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().expect("native digest"),
        input_feature_dimension: 2,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("calibration"),
            ood_artifact_digest: digest("ood"),
            generation: head.generation(),
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: head.cell_id().clone(),
        bundle_digest: digest("bundle"),
        state_schema_digest: digest("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("read"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}
