use super::PlasticityAdmissionEvidenceV1;
use super::no_change_disposition_signing_payload_v1;
use super::plasticity_admission_signing_payload_v1;
use super::*;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_plasticity::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use tempfile::tempfile;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("id {value}: {error}"))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn generation(value: u64) -> Generation {
    Generation::new(value).unwrap_or_else(|error| panic!("generation {value}: {error}"))
}

struct Fixture {
    keys: [SigningKey; 3],
    principals: Vec<AuthenticatedPrincipalV1>,
    verifier: LearningEvidenceVerifierV1,
    profile: ParameterGeneratorProfileV3,
    generated: GeneratedParameterCandidateSetV3,
    coverage: GeneratorCoverageReceiptV1,
    admission: PlasticityAdmissionEvidenceV1,
    bundle: IndependentEvaluationBundleV1,
    roles: Vec<MetricRoleContractV2>,
}

impl Fixture {
    fn new(evaluator_controller_collision: bool) -> Self {
        Self::new_with_evaluator_controller(evaluator_controller_collision.then_some(0))
    }

    fn new_with_evaluator_controller(evaluator_controller_collision_with: Option<usize>) -> Self {
        let keys = [
            SigningKey::from_bytes(&[11; 32]),
            SigningKey::from_bytes(&[22; 32]),
            SigningKey::from_bytes(&[33; 32]),
        ];
        let principals = keys
            .iter()
            .enumerate()
            .map(|(index, key)| AuthenticatedPrincipalV1 {
                principal_id: id(&format!("plasticity-signer-{index}")),
                credential_chain_digest: digest(&format!("plasticity-credential-{index}")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("plasticity-scope"),
                authority_epoch: 7,
                authenticated_at: 10,
                expires_at: 100,
            })
            .collect::<Vec<_>>();
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest("plasticity-scope"),
            objective_digest: digest("plasticity-objective"),
            authority_epoch: 7,
            signers: principals
                .iter()
                .zip(&keys)
                .enumerate()
                .map(|(index, (principal, key))| TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: if index == 2 {
                        evaluator_controller_collision_with
                            .map(|other| id(&format!("plasticity-controller-{other}")))
                            .unwrap_or_else(|| id(&format!("plasticity-controller-{index}")))
                    } else {
                        id(&format!("plasticity-controller-{index}"))
                    },
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![match index {
                        0 => LearningEvidenceRoleV1::Generator,
                        1 => LearningEvidenceRoleV1::Observer,
                        _ => LearningEvidenceRoleV1::Evaluator,
                    }],
                    revoked_at: None,
                })
                .collect(),
        })
        .expect("trust verifier");

        let selected_artifact_digest = digest("selected-artifact");
        let window = ProposalWindowV2 {
            window_id: id("plasticity-window:1"),
            window_digest: digest("plasticity-window"),
        };
        let profile = ParameterGeneratorProfileV3 {
            selected_artifact_digest,
            window: window.clone(),
            norm_layers: vec![LayerNormDenominatorV2 {
                layer_id: id("layer:1"),
                baseline_squared_l2_raw_q64: 1_u128 << 64,
            }],
            mutation_policy: build_parameter_mutation_policy_v1(
                id("grammar:product"),
                digest("mutation-grammar-manifest"),
                selected_artifact_digest,
                window.clone(),
                vec![ParameterMutationRuleV1 {
                    parameter_id: id("parameter:1"),
                    layer_id: id("layer:1"),
                    surface: ParameterMutationSurfaceV1::LearnableParameter,
                    minimum_delta: FixedQ32::from_raw(-(1_i64 << 24)),
                    maximum_delta: FixedQ32::from_raw(1_i64 << 24),
                }],
            )
            .expect("mutation grammar"),
            update_scales: vec![FixedQ32::ONE],
            signals: vec![ParameterPlasticitySignalV3 {
                layer_id: id("layer:1"),
                parameter_id: id("parameter:1"),
                eligibility: FixedQ32::ONE,
                modulator: FixedQ32::ONE,
                learning_rate: FixedQ32::from_raw(1_i64 << 20),
                lower_bound: FixedQ32::from_raw(-(1_i64 << 24)),
                upper_bound: FixedQ32::from_raw(1_i64 << 24),
                evidence_digest: digest("parameter-evidence"),
            }],
        };
        let generated = generate_parameter_candidates_v3(profile.clone()).expect("generate");
        let update_id = generated
            .candidates
            .iter()
            .find(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
            .expect("one update")
            .candidate_id
            .clone();
        let dataset_digest = digest("plasticity-dataset");
        let owner_evidence_set_digest = digest("owner-evidence-set");
        let coverage = build_generator_coverage_receipt_v1(
            &profile,
            &generated,
            vec![id("parameter:1")],
            Vec::new(),
            owner_evidence_set_digest,
        )
        .expect("coverage");
        let admission = PlasticityAdmissionEvidenceV1 {
            baseline_id: id("artifact:baseline"),
            objective_digest: digest("plasticity-objective"),
            selected_artifact_digest,
            artifact_registry_binding: digest("artifact-registry-binding"),
            artifact_registry_head_digest: digest("artifact-registry-head"),
            qualification_evidence_head_digest: digest("qualification-evidence-head"),
            owner_evidence_set_digest,
            generator_coverage_digest: coverage.coverage_digest,
            window,
            baseline_generation: generation(/*value*/ 10),
            candidate_generation: generation(/*value*/ 11),
            dataset_digest,
            update_rule_digest: digest("update-rule"),
            modulator_digest: digest("modulator"),
            modulator_broadcast_digest: digest("modulator-broadcast"),
            eligibility_digest: digest("eligibility"),
            generator_digest: generated.generator_digest,
        };

        let roles = vec![MetricRoleContractV2 {
            metric_id: id("plasticity-metric"),
            role: MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::ZERO,
            },
        }];
        let plan = freeze_cross_fold_plan_v2(
            CrossFoldPlanV1 {
                plan_id: id("plasticity-plan"),
                claim_scope: EvaluationClaimScopeV1::Qualification,
                candidate_id: update_id.clone(),
                baseline_id: admission.baseline_id.clone(),
                objective_digest: admission.objective_digest,
                dataset_digest,
                estimand_digest: digest("plasticity-estimand"),
                metric_contracts: vec![MetricContractV1 {
                    metric_id: id("plasticity-metric"),
                    direction: EvaluationDirectionV1::Maximize,
                    safety_floor: None,
                }],
                family_alpha_ppm: 50_000,
                simultaneous_comparisons: 1,
                folds: (0..2)
                    .map(|index| CrossFoldPartitionV1 {
                        fold_id: id(&format!("plasticity-fold-{index}")),
                        training_principals: vec![id("training-principal")],
                        training_episodes: vec![id("training-episode")],
                        training_windows: vec![id("training-window")],
                        holdout_principals: vec![id(&format!("holdout-principal-{index}"))],
                        holdout_episodes: vec![id(&format!("holdout-episode-{index}"))],
                        holdout_windows: vec![id(&format!("holdout-window-{index}"))],
                        model_digest: digest("fold-model"),
                        predictions_digest: digest("fold-predictions"),
                    })
                    .collect(),
                final_holdout_window_id: id("holdout-window-1"),
                final_holdout_digest: digest("final-holdout"),
            },
            roles.clone(),
        )
        .expect("freeze plan");
        let holdout_use = FinalHoldoutRegistry::new()
            .consume(&plan)
            .expect("consume holdout");
        let bundle = IndependentEvaluationBundleV1 {
            evaluation_id: id("plasticity-evaluation"),
            candidate_id: update_id,
            baseline_id: admission.baseline_id.clone(),
            claim_scope: EvaluationClaimScopeV1::Qualification,
            generator: principals[0].clone(),
            evaluator: principals[2].clone(),
            frozen_plan: plan,
            holdout_use,
            objective_digest: admission.objective_digest,
            dataset_digest,
            estimand_digest: digest("plasticity-estimand"),
            estimate_receipt_digest: digest("estimate-receipt"),
            support_audit_digest: digest("support-audit"),
            confidence_receipt_digest: digest("confidence-receipt"),
            retention_receipt_digests: vec![],
            unlearning_receipt_digest: Digest32::ZERO,
            snapshot_ids: vec![id("plasticity-snapshot")],
            future_window_ids: vec![id("holdout-window-1")],
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            metrics: vec![MetricGateV1 {
                metric_id: id("plasticity-metric"),
                direction: EvaluationDirectionV1::Maximize,
                candidate: EvaluationIntervalV1 {
                    lower: FixedQ32::ONE,
                    upper: FixedQ32::ONE,
                },
                baseline: EvaluationIntervalV1 {
                    lower: FixedQ32::ZERO,
                    upper: FixedQ32::ZERO,
                },
                safety_floor: None,
                support_digest: digest("metric-support"),
            }],
        };
        Self {
            keys,
            principals,
            verifier,
            profile,
            generated,
            coverage,
            admission,
            bundle,
            roles,
        }
    }

    fn sign(
        &self,
        signer: usize,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> SignedLearningEvidenceV1 {
        let principal = &self.principals[signer];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("plasticity-attestation-{signer}")),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.admission.objective_digest,
            authority_epoch: 7,
            issued_at: 20,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[signer].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }

    fn request(&self) -> ParameterPlasticityProductRequestV1 {
        let generator_attestation = self.sign(
            /*signer*/ 0,
            LearningEvidenceRoleV1::Generator,
            &parameter_generator_signing_payload_v3(&self.generated),
        );
        let admission_attestation = self.sign(
            /*signer*/ 1,
            LearningEvidenceRoleV1::Observer,
            &plasticity_admission_signing_payload_v1(&self.admission),
        );
        let coverage_attestation = self.sign(
            /*signer*/ 1,
            LearningEvidenceRoleV1::Observer,
            &generator_coverage_signing_payload_v1(&self.coverage),
        );
        let generator_plan = self.sign(
            /*signer*/ 0,
            LearningEvidenceRoleV1::Generator,
            self.bundle.frozen_plan.plan_digest.as_array(),
        );
        let evaluator_bundle = self.sign(
            /*signer*/ 2,
            LearningEvidenceRoleV1::Evaluator,
            &evaluation_signing_payload_v2(&self.bundle, &self.roles).expect("evaluation payload"),
        );
        ParameterPlasticityProductRequestV1 {
            proposal_id: id("plasticity-proposal:1"),
            generator_profile: self.profile.clone(),
            generated: self.generated.clone(),
            coverage: self.coverage.clone(),
            generator_attestation,
            admission: self.admission.clone(),
            admission_attestation,
            coverage_attestation,
            no_change_attestation: None,
            evaluations: vec![CandidateEvaluationAdmissionV1 {
                bundle: self.bundle.clone(),
                metric_roles: self.roles.clone(),
                evidence: SignedEvaluationEvidenceV1 {
                    generator_plan,
                    evaluator_bundle,
                },
            }],
            expected_registry_predecessor: Digest32::ZERO,
        }
    }

    fn no_change_request(&self) -> ParameterPlasticityProductRequestV1 {
        let mut profile = self.profile.clone();
        // This exceeds the declared trust region, so deterministic generation
        // retains only the explicit no-change candidate.
        profile.signals[0].learning_rate = FixedQ32::ONE;
        let generated = generate_parameter_candidates_v3(profile.clone()).expect("no-change set");
        assert_eq!(generated.candidates.len(), 1);
        assert_eq!(
            generated.candidates[0].kind,
            ParameterCandidateKindV2::NoChange
        );

        let coverage = build_generator_coverage_receipt_v1(
            &profile,
            &generated,
            vec![id("parameter:1")],
            Vec::new(),
            self.admission.owner_evidence_set_digest,
        )
        .expect("coverage");
        let mut admission = self.admission.clone();
        admission.generator_digest = generated.generator_digest;
        admission.generator_coverage_digest = coverage.coverage_digest;
        let generator_attestation = self.sign(
            /*signer*/ 0,
            LearningEvidenceRoleV1::Generator,
            &parameter_generator_signing_payload_v3(&generated),
        );
        let admission_attestation = self.sign(
            /*signer*/ 1,
            LearningEvidenceRoleV1::Observer,
            &plasticity_admission_signing_payload_v1(&admission),
        );
        let coverage_attestation = self.sign(
            /*signer*/ 1,
            LearningEvidenceRoleV1::Observer,
            &generator_coverage_signing_payload_v1(&coverage),
        );
        let terminal_payload = no_change_disposition_signing_payload_v1(
            &generated,
            &admission,
            ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        )
        .expect("terminal payload");
        let no_change_attestation = self.sign(
            /*signer*/ 2,
            LearningEvidenceRoleV1::Evaluator,
            &terminal_payload,
        );

        ParameterPlasticityProductRequestV1 {
            proposal_id: id("plasticity-proposal:no-change"),
            generator_profile: profile,
            generated,
            coverage,
            generator_attestation,
            admission,
            admission_attestation,
            coverage_attestation,
            no_change_attestation: Some(no_change_attestation),
            evaluations: Vec::new(),
            expected_registry_predecessor: Digest32::ZERO,
        }
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
struct AnchorCommitter {
    accept: bool,
    persist_calls: usize,
    scope: Option<Digest32>,
    fence: Option<u64>,
    anchor: Option<DurableRegistryAnchorV1>,
}
impl PlasticityAnchorCommitterV1 for AnchorCommitter {
    fn persist_anchor(
        &mut self,
        registry_scope_digest: Digest32,
        writer_fence: u64,
        anchor: DurableRegistryAnchorV1,
    ) -> bool {
        self.persist_calls += 1;
        if !self.accept {
            return false;
        }
        self.scope = Some(registry_scope_digest);
        self.fence = Some(writer_fence);
        self.anchor = Some(anchor);
        true
    }
}

fn writer() -> AnchoredPlasticityWriterV1 {
    AnchoredPlasticityWriterV1::bootstrap_new(
        tempfile().expect("tempfile"),
        digest("plasticity-registry-scope"),
        /*writer_fence*/ 17,
        /*maximum_records*/ 32,
    )
    .expect("writer")
}

fn retained_file_bytes(file: &mut File) -> Vec<u8> {
    file.seek(SeekFrom::Start(0))
        .expect("seek retained descriptor");
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)
        .expect("read retained descriptor");
    bytes
}

#[test]
fn authenticated_product_path_generates_evaluates_appends_and_commits_anchor() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let receipt = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    )
    .expect("authenticated proposal");

    assert_eq!(
        receipt.proposal.proposer_id,
        fixture.principals[0].principal_id
    );
    assert_eq!(
        receipt.proposal.evaluator_id,
        fixture.principals[2].principal_id
    );
    assert!(!receipt.proposal.authority.grants_any());
    assert_eq!(
        receipt.disposition,
        ParameterPlasticityDispositionV1::UpdateCandidates
    );
    assert_eq!(writer.record_count().expect("count"), 1);
    assert_eq!(
        anchor_committer.scope,
        Some(digest("plasticity-registry-scope"))
    );
    assert_eq!(anchor_committer.fence, Some(17));
    assert_eq!(
        anchor_committer.anchor,
        Some(receipt.committed_registry_anchor)
    );
}

#[test]
fn no_admissible_update_is_independently_attested_and_durably_recorded() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let receipt = propose_authenticated_parameter_plasticity_v1(
        fixture.no_change_request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    )
    .expect("durable no-change disposition");

    assert_eq!(
        receipt.disposition,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate
    );
    assert_eq!(receipt.proposal.candidates.len(), 1);
    assert_eq!(
        receipt.proposal.candidates[0].kind,
        ParameterCandidateKindV2::NoChange
    );
    assert_eq!(
        receipt.proposal.evaluator_id,
        fixture.principals[2].principal_id
    );
    assert_eq!(writer.record_count().expect("count"), 1);
    assert_eq!(
        anchor_committer.anchor,
        Some(receipt.committed_registry_anchor)
    );
}

#[test]
fn durable_v2_evaluation_digest_binds_governed_admission_context() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);

    let mut first_writer = writer();
    let mut first_anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let first = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut first_writer,
        &mut first_anchor,
        /*now*/ 50,
    )
    .expect("first governed proposal");

    let mut changed_request = fixture.request();
    changed_request.admission.owner_evidence_set_digest = digest("owner-evidence-set:changed");
    changed_request.coverage = build_generator_coverage_receipt_v1(
        &changed_request.generator_profile,
        &changed_request.generated,
        vec![id("parameter:1")],
        Vec::new(),
        changed_request.admission.owner_evidence_set_digest,
    )
    .expect("changed coverage");
    changed_request.admission.generator_coverage_digest = changed_request.coverage.coverage_digest;
    changed_request.coverage_attestation = fixture.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Observer,
        &generator_coverage_signing_payload_v1(&changed_request.coverage),
    );
    changed_request.admission_attestation = fixture.sign(
        /*signer*/ 1,
        LearningEvidenceRoleV1::Observer,
        &plasticity_admission_signing_payload_v1(&changed_request.admission),
    );
    let mut second_writer = writer();
    let mut second_anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let second = propose_authenticated_parameter_plasticity_v1(
        changed_request,
        &fixture.verifier,
        &mut second_writer,
        &mut second_anchor,
        /*now*/ 50,
    )
    .expect("second governed proposal");

    assert_eq!(first.proposal.evaluation_digest, first.evaluation_digest);
    assert_eq!(second.proposal.evaluation_digest, second.evaluation_digest);
    assert_ne!(first.evaluation_digest, second.evaluation_digest);
}

#[test]
fn product_path_rejects_tampered_frontier_witness() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut request = fixture.request();
    request.admission.artifact_registry_head_digest = digest("tampered-head");
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let result = propose_authenticated_parameter_plasticity_v1(
        request,
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    );
    assert!(matches!(
        result,
        Err(ParameterPlasticityProductErrorV1::AdmissionEvidence(
            SignedEvidenceError::PayloadMismatch
        ))
    ));
    assert_eq!(writer.record_count().expect("count"), 0);
}

#[test]
fn product_path_rejects_generator_evaluator_controller_collision() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ true);
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let result = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    );
    assert!(matches!(
        result,
        Err(ParameterPlasticityProductErrorV1::Evaluation(
            SignedEvaluationError::Evidence(SignedEvidenceError::ControllerCollision)
        ))
    ));
    assert_eq!(writer.record_count().expect("count"), 0);
}

#[test]
fn product_path_rejects_observer_evaluator_controller_collision() {
    let fixture = Fixture::new_with_evaluator_controller(Some(1));
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let result = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    );
    assert!(matches!(
        result,
        Err(ParameterPlasticityProductErrorV1::Evaluation(
            SignedEvaluationError::Evidence(SignedEvidenceError::ControllerCollision)
        ))
    ));
    assert_eq!(writer.record_count().expect("count"), 0);
}

#[test]
fn anchor_commit_failure_poison_writer_after_durable_append() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut writer = writer();
    let mut anchor_committer = AnchorCommitter::default();
    let result = propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    );
    assert!(matches!(
        result,
        Err(ParameterPlasticityProductErrorV1::AnchorPersistenceFailed)
    ));
    assert_eq!(
        writer.record_count(),
        Err(DurableProposalRegistryError::Poisoned)
    );
}

#[test]
fn live_registry_corruption_poison_writer_on_append_and_read_boundaries() {
    enum Discovery {
        Append,
        CurrentAnchor,
        RecordCount,
    }
    for discovery in [
        Discovery::Append,
        Discovery::CurrentAnchor,
        Discovery::RecordCount,
    ] {
        let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
        let mut file = tempfile().expect("registry file");
        let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
            file.try_clone().expect("writer descriptor"),
            digest("plasticity-registry-scope"),
            /*writer_fence*/ 17,
            /*maximum_records*/ 32,
        )
        .expect("writer");
        let mut anchor_committer = AnchorCommitter {
            accept: true,
            ..AnchorCommitter::default()
        };
        let first = propose_authenticated_parameter_plasticity_v1(
            fixture.request(),
            &fixture.verifier,
            &mut writer,
            &mut anchor_committer,
            /*now*/ 50,
        )
        .expect("first acknowledged proposal");
        let retained_anchor = anchor_committer.clone();

        // Retain a cloned handle before the writer locks its file. The sequential
        // external mutation also works with Windows mandatory file locking.
        let mut damaged_bytes = retained_file_bytes(&mut file);
        damaged_bytes[0] ^= 1;
        file.seek(SeekFrom::Start(0)).expect("seek damaged header");
        file.write_all(&damaged_bytes)
            .expect("externally corrupt registry header");
        file.sync_all().expect("sync damaged header");
        match discovery {
            Discovery::Append => {
                assert!(matches!(
                    propose_authenticated_parameter_plasticity_v1(
                        fixture.request(),
                        &fixture.verifier,
                        &mut writer,
                        &mut anchor_committer,
                        /*now*/ 50,
                    ),
                    Err(ParameterPlasticityProductErrorV1::Registry(
                        DurableProposalRegistryError::Corrupt
                    ))
                ));
            }
            Discovery::CurrentAnchor => assert_eq!(
                writer.current_anchor(),
                Err(DurableProposalRegistryError::Corrupt)
            ),
            Discovery::RecordCount => assert_eq!(
                writer.record_count(),
                Err(DurableProposalRegistryError::Corrupt)
            ),
        }
        assert_eq!(writer.state(), PlasticityWriterStateV1::Poisoned);
        assert_eq!(retained_file_bytes(&mut file), damaged_bytes);
        assert_eq!(anchor_committer, retained_anchor);

        let mut next = fixture.request();
        next.proposal_id = id("plasticity-proposal:after-corruption");
        next.expected_registry_predecessor = first.registry.frame_digest;
        assert!(matches!(
            propose_authenticated_parameter_plasticity_v1(
                next,
                &fixture.verifier,
                &mut writer,
                &mut anchor_committer,
                /*now*/ 50,
            ),
            Err(ParameterPlasticityProductErrorV1::Registry(
                DurableProposalRegistryError::Poisoned
            ))
        ));
        assert_eq!(writer.state(), PlasticityWriterStateV1::Poisoned);
        assert_eq!(retained_file_bytes(&mut file), damaged_bytes);
        assert_eq!(anchor_committer, retained_anchor);
    }
}

#[test]
fn final_admission_rejection_leaves_parameter_writer_healthy_and_file_unchanged() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut file = tempfile().expect("registry file");
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
        file.try_clone().expect("writer descriptor"),
        digest("plasticity-registry-scope"),
        /*writer_fence*/ 17,
        /*maximum_records*/ 32,
    )
    .expect("writer");
    let before = retained_file_bytes(&mut file);
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let retained_anchor = anchor_committer.clone();
    let mut admission_called = false;
    assert!(matches!(
        propose_authenticated_parameter_plasticity_with_final_time_v1(
            fixture.request(),
            &fixture.verifier,
            &mut writer,
            &mut anchor_committer,
            /*now*/ 50,
            || {
                admission_called = true;
                Err(ParameterPlasticityProductErrorV1::Binding(
                    "final admission rejected",
                ))
            },
        ),
        Err(ParameterPlasticityProductErrorV1::Binding(
            "final admission rejected"
        ))
    ));
    assert!(admission_called);
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(writer.record_count(), Ok(0));
    assert_eq!(writer.current_anchor(), Ok(None));
    assert_eq!(retained_file_bytes(&mut file), before);
    assert_eq!(anchor_committer, retained_anchor);
    propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 50,
    )
    .expect("retry after rejected admission");
    assert_eq!(writer.record_count(), Ok(1));
    assert_eq!(anchor_committer.persist_calls, 1);
}

#[test]
fn coverage_expiring_at_final_admission_preserves_writer_and_allows_valid_retry() {
    let fixture = Fixture::new(/*evaluator_controller_collision*/ false);
    let mut request = fixture.request();
    request.coverage_attestation.expires_at = 60;
    request.coverage_attestation.signature = fixture.keys[1]
        .sign(&request.coverage_attestation.signing_bytes())
        .to_bytes();
    fixture
        .verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.coverage_attestation,
            &generator_coverage_signing_payload_v1(&request.coverage),
            /*now*/ 50,
        )
        .expect("coverage is initially authenticated and current");

    let mut file = tempfile().expect("registry file");
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
        file.try_clone().expect("writer descriptor"),
        digest("plasticity-registry-scope"),
        /*writer_fence*/ 17,
        /*maximum_records*/ 32,
    )
    .expect("writer");
    let before = retained_file_bytes(&mut file);
    let mut anchor_committer = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let retained_anchor = anchor_committer.clone();
    let mut admission_called = false;
    assert!(matches!(
        propose_authenticated_parameter_plasticity_with_final_time_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor_committer,
            /*now*/ 50,
            || {
                admission_called = true;
                Ok(61)
            },
        ),
        Err(ParameterPlasticityProductErrorV1::Evaluation(
            SignedEvaluationError::Evidence(SignedEvidenceError::ValidityWindow)
        ))
    ));
    assert!(admission_called);
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(writer.record_count(), Ok(0));
    assert_eq!(writer.current_anchor(), Ok(None));
    assert_eq!(retained_file_bytes(&mut file), before);
    assert_eq!(anchor_committer, retained_anchor);

    propose_authenticated_parameter_plasticity_v1(
        fixture.request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor_committer,
        /*now*/ 61,
    )
    .expect("a current coverage proof permits a later valid request");
    assert_eq!(writer.record_count(), Ok(1));
    assert_eq!(anchor_committer.persist_calls, 1);
}

#[path = "plasticity_product_replay_tests.rs"]
mod replay_tests;
