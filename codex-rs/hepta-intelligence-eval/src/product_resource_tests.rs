//! Functional fixtures use virtual time and test observer keys. They exercise
//! the public producer and verifier; they do not claim target-host qualification.
#![cfg(test)]
use super::*;
use crate::CellSplitEvaluationDispositionV1;
use crate::CellSplitEvaluationProfileV1;
use crate::CellSplitEvaluationRequestV1;
use crate::CellSplitLongHorizonEvaluationReceiptV1;
use crate::CellSplitProductEvaluationRequestV1;
use crate::CellSplitResourceEvidenceOriginV1;
use crate::CellSplitResourceMetricArmV1;
use crate::CellSplitResourceMetricMeasurementsV1;
use crate::CellSplitResourceReceiptV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::ObservedFutureWindowV1;
use crate::cell_split_bound_estimand_digest_v1;
use crate::cell_split_product_window_signing_payload_v1;
use crate::evaluate_cell_split_long_horizon_with_standalone_resource_v1 as evaluate_cell_split_long_horizon_v1;
use crate::future_window_signing_payload_v1;
use crate::longitudinal_evaluation_signing_payload_v3;
use codex_hepta_types::CellBundleBindingV1;
use codex_hepta_types::CellBundleInheritanceV1;
use codex_hepta_types::CellBundleModeV1;
use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellChildPortBindingV1;
use codex_hepta_types::CellChildV1;
use codex_hepta_types::CellParentDispositionV1;
use codex_hepta_types::CellParentRetirementPlanV1;
use codex_hepta_types::CellPortCompatibilityV1;
use codex_hepta_types::CellResourceDeltaV1;
use codex_hepta_types::CellRouteModeV1;
use codex_hepta_types::CellSplitEvaluationBindingV1;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::CellStateSplitPlanV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::CellStateTransformV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn split_digest(seed: u8) -> Digest32 {
    Digest32::of_bytes(&[seed])
}

fn transform(seed: u8, kind: CellStateTransformKindV1) -> CellStateTransformV1 {
    CellStateTransformV1 {
        kind,
        source_schema_digest: split_digest(seed),
        target_schema_digest: split_digest(seed + 1),
        mapping_digest: match kind {
            CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                split_digest(seed + 2)
            }
            CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => Digest32::ZERO,
        },
    }
}

fn split() -> CellSplitV1 {
    let children = vec![
        CellChildV1 {
            child_cell_id: id("cell.a"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: split_digest(/*seed*/ 10),
            lineage_digest: split_digest(/*seed*/ 17),
            child_definition_digest: split_digest(/*seed*/ 11),
            child_bundle_digest: split_digest(/*seed*/ 12),
            dataset_partition_digest: split_digest(/*seed*/ 13),
            task_objective_digest: split_digest(/*seed*/ 14),
            route_predicate_digest: split_digest(/*seed*/ 15),
            fallback_route_digest: split_digest(/*seed*/ 16),
            route_mode: CellRouteModeV1::Exclusive,
        },
        CellChildV1 {
            child_cell_id: id("cell.b"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: split_digest(/*seed*/ 20),
            lineage_digest: split_digest(/*seed*/ 27),
            child_definition_digest: split_digest(/*seed*/ 21),
            child_bundle_digest: split_digest(/*seed*/ 22),
            dataset_partition_digest: split_digest(/*seed*/ 23),
            task_objective_digest: split_digest(/*seed*/ 24),
            route_predicate_digest: split_digest(/*seed*/ 25),
            fallback_route_digest: split_digest(/*seed*/ 26),
            route_mode: CellRouteModeV1::Exclusive,
        },
    ];
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: split_digest(/*seed*/ 30),
            organ_adapter_digest: split_digest(/*seed*/ 40),
            cell_adapter_digest: split_digest(50 + index as u8),
            head_digest: split_digest(60 + index as u8),
            compatibility_digest: split_digest(70 + index as u8),
        })
        .collect();
    let ports = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: split_digest(80 + index as u8),
            output_port_digest: split_digest(90 + index as u8),
            termination_port_digest: split_digest(100 + index as u8),
            compatibility_digest: split_digest(110 + index as u8),
        })
        .collect();
    CellSplitV1 {
        split_id: id("split.automation"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        parent_cell_id: id("cell.parent"),
        organ_id: id("organ.retrieval"),
        parent_scope_digest: split_digest(/*seed*/ 1),
        predecessor_generation: Generation::new(/*value*/ 7).expect("generation"),
        successor_generation: Generation::new(/*value*/ 8).expect("generation"),
        parent_definition_digest: split_digest(/*seed*/ 2),
        parent_bundle_digest: split_digest(/*seed*/ 3),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: CellBundleModeV1::CloneMutable,
            head_mode: CellBundleModeV1::CloneMutable,
            compatibility_digest: split_digest(/*seed*/ 4),
            children: bundles,
        },
        state: CellStateSplitPlanV1 {
            recurrent: transform(/*seed*/ 120, CellStateTransformKindV1::Partition),
            eligibility: transform(/*seed*/ 123, CellStateTransformKindV1::Partition),
            optimizer: transform(/*seed*/ 126, CellStateTransformKindV1::Reset),
            cache_policy: CellCachePolicyV1::Revalidate,
            in_flight_policy: codex_hepta_types::CellInFlightPolicyV1::Drain,
            state_evidence_digest: split_digest(/*seed*/ 129),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: split_digest(/*seed*/ 130),
            parent_output_port_digest: split_digest(/*seed*/ 131),
            circuit_route_digest: split_digest(/*seed*/ 132),
            abi_digest: split_digest(/*seed*/ 133),
            children: ports,
        },
        resources: CellResourceDeltaV1 {
            inference_latency_micros: 100,
            training_steps: 200,
            communication_bytes: 300,
            migration_bytes: 400,
            evaluation_steps: 500,
            resident_bytes: 600,
            checkpoint_bytes: 700,
        },
        retirement: CellParentRetirementPlanV1 {
            disposition: CellParentDispositionV1::Retire,
            drain_watermark_digest: split_digest(/*seed*/ 134),
            tombstone_digest: split_digest(/*seed*/ 135),
            deletion_lineage_digest: split_digest(/*seed*/ 136),
            rollback_digest: split_digest(/*seed*/ 137),
        },
        evaluation: CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline.no-change"),
            evaluation_id: id("evaluation.automation"),
            evaluator_id: id("evaluator"),
            evaluation_receipt_digest: split_digest(/*seed*/ 138),
            retention_receipt_digest: split_digest(/*seed*/ 139),
            negative_transfer_receipt_digest: split_digest(/*seed*/ 140),
            cost_receipt_digest: split_digest(/*seed*/ 141),
        },
        rollback_predecessor_digest: split_digest(/*seed*/ 142),
        evidence_digest: split_digest(/*seed*/ 143),
    }
}

// A preregistered, bounded fixture with enough independent clusters for the
// unchanged conservative ten-comparison intervals to demonstrate superiority.
fn expand_complete_holdout(original: &mut Fixture) {
    let inputs = original.provider.inputs.as_mut().expect("provider inputs");
    let target_template = inputs.targets[0].clone();
    let candidate_template = inputs.candidate_observations[0].clone();
    let baseline_template = inputs.baseline_observations[0].clone();
    inputs.targets.clear();
    inputs.candidate_observations.clear();
    inputs.baseline_observations.clear();
    inputs.assignments.clear();
    for index in 0..2_048 {
        let decision_id = id(&format!("decision-{index}"));
        let mut target = target_template.clone();
        target.decision_id = decision_id.clone();
        target.principal_lineage = id(&format!("principal-{index}"));
        target.episode_lineage = id(&format!("episode-{index}"));
        inputs.targets.push(target);
        let mut candidate = candidate_template.clone();
        let mut baseline = baseline_template.clone();
        candidate.decision_id = decision_id.clone();
        baseline.decision_id = decision_id.clone();
        for action in &mut candidate.actions {
            action.evaluation_probability =
                ProbabilityQ32::from_raw(if action.action_id == id("a") {
                    1_u64 << 32
                } else {
                    0
                })
                .expect("candidate probability");
        }
        for action in &mut baseline.actions {
            action.evaluation_probability =
                ProbabilityQ32::from_raw(if action.action_id == id("a") {
                    1_u64 << 30
                } else {
                    3_u64 << 30
                })
                .expect("baseline probability");
        }
        inputs.candidate_observations.push(candidate);
        inputs.baseline_observations.push(baseline);
        inputs.assignments.push(ClusterAssignment {
            decision_id,
            cluster_id: id(&format!("cluster-{index}")),
        });
    }
    original.cross_fold.folds[0].holdout_principals = inputs
        .targets
        .iter()
        .map(|row| row.principal_lineage.clone())
        .collect();
    original.cross_fold.folds[0].holdout_episodes = inputs
        .targets
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
}

struct ResourceFixture {
    original: Fixture,
    split: CellSplitV1,
    profile: CellSplitEvaluationProfileV1,
    plan: ProductFrozenEvaluationPlanV1,
    keys: [SigningKey; 4],
    principals: [AuthenticatedPrincipalV1; 4],
    verifier: LearningEvidenceVerifierV1,
    timing: LongitudinalTimeEvidenceV1,
    resources: CellSplitResourceReceiptV1,
    resource_evidence: SignedLearningEvidenceV1,
    store: MemoryCas,
    runner: ProductEvaluationRunnerV1<MemoryCas>,
}

impl ResourceFixture {
    fn new() -> Self {
        let mut original = fixture();
        let split = split();
        let profile = CellSplitEvaluationProfileV1 {
            utility: id("resource.utility"),
            retention: id("resource.retention"),
            task_coverage: id("resource.task-coverage"),
            negative_transfer: id("resource.negative-transfer"),
            latency: id("resource.latency"),
            memory: id("resource.memory"),
            communication: id("resource.communication"),
            training_cost: id("resource.training-cost"),
            failure_rate: id("resource.failure-rate"),
            rollback_rate: id("resource.rollback-rate"),
            minimum_future_window_micros: 10,
            base_estimand_digest: digest("resource-base-estimand"),
        };
        let metrics = [
            (
                &profile.utility,
                EvaluationDirectionV1::Maximize,
                ProductMetricSourceV1::DoublyRobust,
            ),
            (
                &profile.retention,
                EvaluationDirectionV1::Maximize,
                ProductMetricSourceV1::DoublyRobust,
            ),
            (
                &profile.task_coverage,
                EvaluationDirectionV1::Maximize,
                ProductMetricSourceV1::DoublyRobust,
            ),
            (
                &profile.negative_transfer,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::Snips,
            ),
            (
                &profile.latency,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceLatencySeconds,
            ),
            (
                &profile.memory,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceResidentMiB,
            ),
            (
                &profile.communication,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceCommunicationMiB,
            ),
            (
                &profile.training_cost,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceTrainingSteps,
            ),
            (
                &profile.failure_rate,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceFailureRate,
            ),
            (
                &profile.rollback_rate,
                EvaluationDirectionV1::Minimize,
                ProductMetricSourceV1::ResourceRollbackRate,
            ),
        ];
        original.cross_fold.plan_id = split.evaluation.evaluation_id.clone();
        original.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
        original.cross_fold.candidate_id = split.split_id.clone();
        original.cross_fold.baseline_id = split.evaluation.no_change_baseline_id.clone();
        original.cross_fold.estimand_digest =
            cell_split_bound_estimand_digest_v1(&split, &profile).expect("split estimand");
        original.cross_fold.simultaneous_comparisons = 10;
        original.cross_fold.metric_contracts = metrics
            .iter()
            .map(|(id, direction, _)| MetricContractV1 {
                metric_id: (**id).clone(),
                direction: *direction,
                safety_floor: None,
            })
            .collect();
        original.sources = metrics
            .iter()
            .map(|(id, _, source)| ProductMetricSourceContractV1 {
                metric_id: (**id).clone(),
                source: *source,
            })
            .collect();
        original.roles = metrics
            .iter()
            .map(|(id, _, source)| MetricRoleContractV2 {
                metric_id: (**id).clone(),
                role: if **id == profile.utility {
                    MetricRoleV2::PrimarySuperiority {
                        minimum_improvement: FixedQ32::ZERO,
                    }
                } else {
                    MetricRoleV2::NonInferiority {
                        maximum_regression: if source.is_resource() {
                            FixedQ32::ZERO
                        } else {
                            FixedQ32::ONE
                        },
                    }
                },
            })
            .collect();
        expand_complete_holdout(&mut original);
        for plan in [&mut original.candidate_plan, &mut original.baseline_plan] {
            let maximum_weight_raw = 2_i64 << 32;
            plan.ope.maximum_weight = FixedQ32::from_raw(maximum_weight_raw);
            plan.confidence.simultaneous_comparisons = 10;
            plan.plan_digest = plan.canonical_digest().expect("temporal plan");
        }
        let inputs = original.provider.inputs.as_mut().expect("provider inputs");
        inputs.snapshot_ids = vec![id("snapshot-1"), id("snapshot-2"), id("snapshot-3")];
        inputs.future_window_ids = vec![id("final-window"), id("other-window"), id("third-window")];
        let plan = freeze_product_evaluation_plan_v1(
            original.cross_fold.clone(),
            original.roles.clone(),
            original.sources.clone(),
            &original.candidate_plan,
            &original.baseline_plan,
        )
        .expect("product plan");
        let keys = [
            SigningKey::from_bytes(&[41; 32]),
            SigningKey::from_bytes(&[42; 32]),
            SigningKey::from_bytes(&[43; 32]),
            SigningKey::from_bytes(&[44; 32]),
        ];
        let principal = |name: &str, key: &SigningKey| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("resource-eval-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 200,
        };
        let principals = [
            principal("proposer", &keys[0]),
            principal("evaluator", &keys[1]),
            principal("timing-observer", &keys[2]),
            principal("resource-observer", &keys[3]),
        ];
        let signers = [
            LearningEvidenceRoleV1::Generator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Observer,
            LearningEvidenceRoleV1::Observer,
        ]
        .into_iter()
        .enumerate()
        .map(|(index, role)| TrustedLearningSignerV1 {
            principal: principals[index].clone(),
            controller_id: id(&format!("controller-{index}")),
            verifying_key: keys[index].verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        })
        .collect();
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest("resource-eval-scope"),
            objective_digest: original.cross_fold.objective_digest,
            authority_epoch: 7,
            signers,
        })
        .expect("observer trust");
        let template = SignedLearningEvidenceV1 {
            evidence_id: id("observer-template"),
            principal_id: principals[2].principal_id.clone(),
            role: LearningEvidenceRoleV1::Observer,
            trust_digest: verifier.trust_digest(),
            scope_digest: digest("resource-eval-scope"),
            objective_digest: original.cross_fold.objective_digest,
            authority_epoch: 7,
            issued_at: 95,
            expires_at: 180,
            payload_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        let timing = LongitudinalTimeEvidenceV1 {
            frozen_unix_micros: 10,
            windows: vec![
                ObservedFutureWindowV1 {
                    window_id: id("final-window"),
                    snapshot_id: id("snapshot-1"),
                    starts_unix_micros: 11,
                    ends_unix_micros: 50,
                    observation_count: 2_048,
                    observed_source_cut: digest("observed-cut-1"),
                },
                ObservedFutureWindowV1 {
                    window_id: id("other-window"),
                    snapshot_id: id("snapshot-2"),
                    starts_unix_micros: 51,
                    ends_unix_micros: 70,
                    observation_count: 2_048,
                    observed_source_cut: digest("observed-cut-2"),
                },
                ObservedFutureWindowV1 {
                    window_id: id("third-window"),
                    snapshot_id: id("snapshot-3"),
                    starts_unix_micros: 71,
                    ends_unix_micros: 90,
                    observation_count: 2_048,
                    observed_source_cut: digest("observed-cut-3"),
                },
            ],
            observer: template.clone(),
        };
        let baseline = CellResourceDeltaV1 {
            inference_latency_micros: 200,
            training_steps: 400,
            communication_bytes: 600,
            migration_bytes: 800,
            evaluation_steps: 1_000,
            resident_bytes: 1_200,
            checkpoint_bytes: 1_400,
        };
        let resources = CellSplitResourceReceiptV1 {
            split_id: split.split_id.clone(),
            measurement_id: id("resource-observation"),
            target_host_id: id("host.virtual-fixture"),
            origin: CellSplitResourceEvidenceOriginV1::TargetHostMeasurement,
            resources: split.resources,
            dispatch_receipt_digest: digest("dispatch"),
            restart_receipt_digest: digest("restart"),
            rollback_receipt_digest: digest("rollback"),
            source_tree_digest: digest("source-tree"),
            observed_window_digest: Digest32::ZERO,
            metric_measurements: Some(CellSplitResourceMetricMeasurementsV1 {
                candidate: CellSplitResourceMetricArmV1 {
                    resources: split.resources,
                    observations: 6_144,
                    failures: 48,
                    rollbacks: 1,
                },
                baseline: CellSplitResourceMetricArmV1 {
                    resources: baseline,
                    observations: 6_144,
                    failures: 96,
                    rollbacks: 2,
                },
            }),
        };
        let store = MemoryCas::default();
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            store.clone(),
            digest("resource-holdout-binding"),
            HoldoutWriterFenceV1 {
                owner_id: id("resource-evaluation-owner"),
                generation: 1,
                lease_digest: digest("resource-lease"),
            },
        )
        .expect("fenced holdout owner");
        let mut fixture = Self {
            original,
            split,
            profile,
            plan,
            keys,
            principals,
            verifier,
            timing,
            resources,
            resource_evidence: template,
            store,
            runner: ProductEvaluationRunnerV1::new(owner),
        };
        fixture.attest_observations();
        fixture
    }

    fn sign(
        &self,
        index: usize,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        issued_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!(
                "{}-{issued_at}",
                self.principals[index].principal_id.as_str()
            )),
            principal_id: self.principals[index].principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: self.principals[index].scope_digest,
            objective_digest: self.original.cross_fold.objective_digest,
            authority_epoch: 7,
            issued_at,
            expires_at: 180,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }

    fn attest_observations(&mut self) {
        let bytes = cell_split_product_window_signing_payload_v1(
            &self.plan,
            &self.timing,
            self.profile.minimum_future_window_micros,
        )
        .expect("pre-consumption public observer payload");
        self.timing.observer = self.sign(
            /*index*/ 2,
            LearningEvidenceRoleV1::Observer,
            &bytes,
            /*issued_at*/ 95,
        );
        self.resources.observed_window_digest = Digest32::of_bytes(&bytes);
        self.resource_evidence = self.sign(
            /*index*/ 3,
            LearningEvidenceRoleV1::Observer,
            &self.resources.signing_payload(),
            /*issued_at*/ 96,
        );
    }

    fn produce(&mut self) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        self.runner.evaluate_cell_split_temporal_comparison(
            CellSplitProductEvaluationRequestV1 {
                product_plan: &self.plan,
                candidate_plan: &self.original.candidate_plan,
                baseline_plan: &self.original.baseline_plan,
                split: &self.split,
                profile: &self.profile,
                resources: &self.resources,
                timing: &self.timing,
                resource_evidence: &self.resource_evidence,
                verifier: &self.verifier,
                now_unix_micros: 110,
            },
            &mut self.original.provider,
        )
    }

    fn qualify(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
    ) -> (
        ProductQualificationReceiptV1,
        IndependentEvaluationBundleV1,
        SignedEvaluationEvidenceV1,
    ) {
        let context = ProductQualificationContextV1 {
            generator: self.principals[0].clone(),
            evaluator: self.principals[1].clone(),
            retention_receipt_digests: vec![digest("retention-evidence")],
            unlearning_receipt_digest: digest("unlearning-evidence"),
        };
        let bundle = self
            .runner
            .qualification_bundle(temporal, &context)
            .expect("public product bundle");
        let payload = longitudinal_evaluation_signing_payload_v3(
            &bundle,
            &self.original.roles,
            &self.timing,
            self.profile.minimum_future_window_micros,
        )
        .expect("longitudinal evaluation payload");
        let evidence = SignedEvaluationEvidenceV1 {
            generator_plan: self.sign(
                /*index*/ 0,
                LearningEvidenceRoleV1::Generator,
                bundle.frozen_plan.plan_digest.as_array(),
                /*issued_at*/ 10,
            ),
            evaluator_bundle: self.sign(
                /*index*/ 1,
                LearningEvidenceRoleV1::Evaluator,
                &payload,
                /*issued_at*/ 100,
            ),
        };
        let mut sink = Sink::default();
        let qualification = self
            .runner
            .qualify_and_persist(
                temporal,
                &context,
                &evidence,
                ProductTimingEvidenceV1::SystemLongitudinal {
                    timing: &self.timing,
                    minimum_window_micros: self.profile.minimum_future_window_micros,
                },
                &self.verifier,
                /*now*/ 110,
                &mut sink,
            )
            .expect("public product qualification");
        assert_eq!(sink.persisted, vec![qualification.publication_digest]);
        (qualification, bundle, evidence)
    }

    fn evaluate(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
        qualification: &ProductQualificationReceiptV1,
        bundle: IndependentEvaluationBundleV1,
        evidence: &SignedEvaluationEvidenceV1,
    ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, crate::CellSplitEvaluationErrorV1> {
        evaluate_cell_split_long_horizon_v1(
            CellSplitEvaluationRequestV1 {
                split: &self.split,
                profile: &self.profile,
                temporal,
                qualification,
                bundle,
                roles: self.original.roles.clone(),
                evidence,
                timing: &self.timing,
                resources: &self.resources,
                resource_evidence: &self.resource_evidence,
            },
            &self.verifier,
            /*now_unix_micros*/ 110,
        )
    }
}

#[test]
fn product_resource_observations_reach_cell_split_evaluator() {
    let mut fixture = ResourceFixture::new();
    let cross_fold = &fixture.original.cross_fold;
    let policy = crate::ProductEvaluationPolicyV2::freeze(
        crate::ProductEvaluationPolicyContextV2 {
            plan_id: cross_fold.plan_id.clone(),
            objective_digest: cross_fold.objective_digest,
            family_alpha_ppm: cross_fold.family_alpha_ppm,
            simultaneous_comparisons: cross_fold.simultaneous_comparisons,
            final_holdout_window_id: cross_fold.final_holdout_window_id.clone(),
            candidate_temporal: fixture.original.candidate_plan.clone(),
            baseline_temporal: fixture.original.baseline_plan.clone(),
        },
        crate::ProductEvaluationPolicyInputV2 {
            claim_scope: cross_fold.claim_scope,
            base_estimand_digest: cross_fold.estimand_digest,
            baseline_id: cross_fold.baseline_id.clone(),
            metric_contracts: cross_fold.metric_contracts.clone(),
            metric_roles: fixture.original.roles.clone(),
            metric_sources: fixture.original.sources.clone(),
            folds: cross_fold.folds.clone(),
        },
    )
    .expect("typed resource-source policy");
    let bytes = policy
        .canonical_commitment_bytes()
        .expect("canonical policy");
    assert_eq!(
        crate::ProductEvaluationPolicyV2::from_canonical_commitment_bytes(&bytes),
        Ok(policy),
    );
    let temporal = fixture.produce().expect("public resource producer");
    assert_eq!(fixture.original.provider.release_count, 1);
    assert_eq!(temporal.metrics.len(), 10);
    assert!(temporal.validate_integrity().is_ok());
    assert!(!temporal.authority.grants_any());
    let (qualification, bundle, evidence) = fixture.qualify(&temporal);
    assert_eq!(
        cell_split_product_window_signing_payload_v1(
            &fixture.plan,
            &fixture.timing,
            fixture.profile.minimum_future_window_micros,
        )
        .expect("before consumption payload"),
        future_window_signing_payload_v1(
            &bundle,
            &fixture.timing,
            fixture.profile.minimum_future_window_micros,
        )
        .expect("after consumption payload"),
    );
    let receipt = fixture
        .evaluate(&temporal, &qualification, bundle, &evidence)
        .expect("CellSplit evaluator");
    assert_eq!(
        receipt.disposition(),
        CellSplitEvaluationDispositionV1::EligibleForCanary
    );
    assert_eq!(
        receipt.publication_digest(),
        qualification.publication_digest
    );
    assert_eq!(
        receipt.binding().cost_receipt_digest,
        fixture.resources.receipt_digest()
    );
    assert!(!receipt.resource_authentication_digest().is_zero());
    for metric_id in [
        &fixture.profile.latency,
        &fixture.profile.memory,
        &fixture.profile.communication,
        &fixture.profile.training_cost,
        &fixture.profile.failure_rate,
        &fixture.profile.rollback_rate,
    ] {
        let metric = receipt
            .metrics()
            .iter()
            .find(|row| &row.metric_id == metric_id)
            .expect("resource metric");
        assert_eq!(metric.support_digest, fixture.resources.receipt_digest());
        assert_eq!(metric.direction, EvaluationDirectionV1::Minimize);
        assert!(metric.candidate.upper <= metric.baseline.lower);
    }
    let metric = receipt
        .metrics()
        .iter()
        .find(|row| row.metric_id == fixture.profile.failure_rate)
        .expect("failure metric");
    let expected_failure_raw = (48_i64 << 32) / 6_144;
    assert_eq!(
        metric.candidate.lower,
        FixedQ32::from_raw(expected_failure_raw)
    );
    assert_eq!(metric.candidate.lower, metric.candidate.upper);
    let mut changed = temporal.clone();
    changed.metrics[0].candidate.upper = FixedQ32::ONE;
    assert!(changed.validate_integrity().is_err());
    assert!(super::super::execution_codec::encode_execution(&temporal).is_err());
    assert!(fixture.produce().is_err());
    assert_eq!(fixture.original.provider.release_count, 1);
}

#[test]
fn product_resource_rejects_mismatched_inputs_before_consumption() {
    let mutations: [fn(&mut ResourceFixture); 10] = [
        |fixture| fixture.profile.latency = id("substituted-latency"),
        |fixture| fixture.profile.minimum_future_window_micros += 1,
        |fixture| fixture.resources.origin = CellSplitResourceEvidenceOriginV1::LocalSimulation,
        |fixture| fixture.resources.metric_measurements = None,
        |fixture| {
            fixture
                .resources
                .metric_measurements
                .as_mut()
                .expect("measurements")
                .candidate
                .observations -= 1
        },
        |fixture| {
            fixture
                .resources
                .metric_measurements
                .as_mut()
                .expect("measurements")
                .baseline
                .failures = 6_145
        },
        |fixture| {
            fixture
                .resources
                .metric_measurements
                .as_mut()
                .expect("measurements")
                .candidate
                .resources
                .training_steps -= 1
        },
        |fixture| {
            fixture
                .resources
                .metric_measurements
                .as_mut()
                .expect("measurements")
                .baseline
                .resources
                .training_steps = u64::MAX
        },
        |fixture| fixture.resources.observed_window_digest = digest("different-resource-window"),
        |fixture| fixture.timing.windows = vec![fixture.timing.windows[0].clone(); 33],
    ];
    for mutate in mutations {
        let mut fixture = ResourceFixture::new();
        let before = fixture.store.0.lock().expect("store").clone();
        mutate(&mut fixture);
        assert!(fixture.produce().is_err());
        assert_eq!(fixture.original.provider.release_count, 0);
        assert_eq!(*fixture.store.0.lock().expect("store"), before);
    }
}

#[test]
fn product_resource_rejects_stale_observer_bytes_and_shared_observer() {
    let mut fixture = ResourceFixture::new();
    let before = fixture.store.0.lock().expect("store").clone();
    fixture
        .resources
        .metric_measurements
        .as_mut()
        .expect("measurements")
        .baseline
        .failures -= 1;
    assert_eq!(
        fixture
            .produce()
            .expect_err("resource signature binds measurements"),
        ProductEvaluationError::Binding("resource measurement authentication"),
    );
    assert_eq!(fixture.original.provider.release_count, 0);
    assert_eq!(*fixture.store.0.lock().expect("store"), before);
    let mut fixture = ResourceFixture::new();
    let before = fixture.store.0.lock().expect("store").clone();
    fixture.resource_evidence = fixture.sign(
        /*index*/ 2,
        LearningEvidenceRoleV1::Observer,
        &fixture.resources.signing_payload(),
        /*issued_at*/ 96,
    );
    assert_eq!(
        fixture
            .produce()
            .expect_err("independent resource observer"),
        ProductEvaluationError::Binding("resource observer separation"),
    );
    assert_eq!(fixture.original.provider.release_count, 0);
    assert_eq!(*fixture.store.0.lock().expect("store"), before);
}

#[test]
fn product_resource_default_entry_refuses_missing_resource_owner() {
    let mut fixture = ResourceFixture::new();
    let before = fixture.store.0.lock().expect("store").clone();
    assert!(
        fixture
            .runner
            .evaluate_temporal_comparison(
                &fixture.plan,
                &fixture.original.candidate_plan,
                &fixture.original.baseline_plan,
                &mut fixture.original.provider,
            )
            .is_err()
    );
    assert_eq!(fixture.original.provider.release_count, 0);
    assert_eq!(*fixture.store.0.lock().expect("store"), before);
}

#[test]
fn product_resource_rates_round_outwards_for_complete_finite_windows() {
    let mut fixture = ResourceFixture::new();
    fixture.timing.windows[2].observation_count = 2_049;
    let measurements = fixture
        .resources
        .metric_measurements
        .as_mut()
        .expect("measurements");
    measurements.candidate.observations = 6_145;
    measurements.candidate.failures = 1;
    measurements.candidate.rollbacks = 1;
    measurements.baseline.observations = 6_145;
    measurements.baseline.failures = 2;
    measurements.baseline.rollbacks = 2;
    fixture.attest_observations();
    let temporal = fixture.produce().expect("complete finite-window producer");
    let metric = temporal
        .metrics
        .iter()
        .find(|row| row.metric_id == fixture.profile.failure_rate)
        .expect("failure metric");
    let expected_lower_raw = (1_i64 << 32) / 6_145;
    let expected_upper_raw = expected_lower_raw + 1;
    assert_eq!(
        metric.candidate.lower,
        FixedQ32::from_raw(expected_lower_raw)
    );
    assert_eq!(
        metric.candidate.upper,
        FixedQ32::from_raw(expected_upper_raw)
    );
    assert!(metric.candidate.upper <= metric.baseline.lower);
    assert!(temporal.validate_integrity().is_ok());
}

#[test]
fn product_resource_legacy_receipt_payload_remains_exact_without_measurements() {
    let mut fixture = ResourceFixture::new();
    fixture.resources.metric_measurements = None;
    let old = &fixture.resources;
    let mut expected = b"hepta.learning.cell-split.resource-receipt.v1".to_vec();
    for id in [&old.split_id, &old.measurement_id, &old.target_host_id] {
        expected.extend_from_slice(&(id.as_str().len() as u32).to_be_bytes());
        expected.extend_from_slice(id.as_str().as_bytes());
    }
    expected.push(/*value*/ 1);
    for value in [
        old.resources.inference_latency_micros,
        old.resources.training_steps,
        old.resources.communication_bytes,
        old.resources.migration_bytes,
        old.resources.evaluation_steps,
        old.resources.resident_bytes,
        old.resources.checkpoint_bytes,
    ] {
        expected.extend_from_slice(&value.to_be_bytes());
    }
    for digest in [
        old.dispatch_receipt_digest,
        old.restart_receipt_digest,
        old.rollback_receipt_digest,
        old.source_tree_digest,
        old.observed_window_digest,
    ] {
        expected.extend_from_slice(digest.as_array());
    }
    assert_eq!(old.signing_payload(), expected);
    assert!(old.validate_for(&fixture.split, &fixture.timing).is_ok());
    assert!(fixture.produce().is_err());
    assert_eq!(fixture.original.provider.release_count, 0);
}

#[test]
fn product_resource_rejects_receipt_metric_and_ope_substitution() {
    let mut fixture = ResourceFixture::new();
    let temporal = fixture.produce().expect("public resource producer");
    let (qualification, bundle, evidence) = fixture.qualify(&temporal);

    let mut different_metric = temporal.clone();
    different_metric.metrics[0].metric_id = id("substituted-metric");
    assert!(different_metric.validate_integrity().is_err());

    let mut different_ope = temporal.clone();
    different_ope.candidate = temporal.baseline.clone();
    assert!(different_ope.candidate.validate_integrity().is_ok());
    assert!(different_ope.validate_integrity().is_err());

    fixture
        .resources
        .metric_measurements
        .as_mut()
        .expect("measurements")
        .baseline
        .failures -= 1;
    fixture.resource_evidence = fixture.sign(
        /*index*/ 3,
        LearningEvidenceRoleV1::Observer,
        &fixture.resources.signing_payload(),
        /*issued_at*/ 96,
    );
    assert_eq!(
        fixture.evaluate(&temporal, &qualification, bundle, &evidence),
        Err(crate::CellSplitEvaluationErrorV1::Binding(
            "measured resource support"
        )),
    );
    assert_eq!(fixture.original.provider.release_count, 1);
}

#[path = "product_resource_window_tests.rs"]
mod window_tests;

#[path = "product_resource_observed_tests.rs"]
mod observed_bundle_profile;
