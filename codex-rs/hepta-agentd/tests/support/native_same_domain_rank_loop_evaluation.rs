//! Test-only controlled holdout. Exact model bytes execute for every policy row.
//! Fixture outcomes are independent test labels, not measured user usefulness.
//! It uses the original fenced owner and unchanged estimator/selection gates.
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::SystemTime;

use super::TestResult;
use super::evaluation_owners;
use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveRankArtifactHoldoutProviderV1;
use codex_hepta_agentd::CognitiveRankEvaluationContextV1;
use codex_hepta_agentd::CognitiveRankHoldoutInputsV1;
use codex_hepta_agentd::CognitiveRankHoldoutSourceV1;
use codex_hepta_agentd::cognitive_action_id;
use codex_hepta_agentd::cognitive_rank_context_digest_v1;
use codex_hepta_agentd::cognitive_rank_evaluation_semantics_v1;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const ROWS: usize = 4096;
const MIN_WINDOW_MICROS: u64 = 50_000;

pub(super) fn clock() -> TestResult<SelfEvolutionSelectionClockV1> {
    Ok(SelfEvolutionSelectionClockV1::from_system_time(
        SystemTime::now(),
    )?)
}
fn id(value: &str) -> TestResult<StableId> {
    evaluation_owners::id(value)
}
fn digest(value: &str) -> Digest32 {
    evaluation_owners::digest(value)
}

pub(super) fn pin(artifact: &TabularOperatorArtifactV1) -> TestResult<TabularPayloadPinV1> {
    Ok(TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&encode_tabular_payload_v1(artifact)?),
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    })
}

struct Source {
    manifest: Digest32,
    fold: TemporalFoldPlan,
    nuisance_file: PathBuf,
    nuisance_sha256: Digest32,
    inputs: Option<CognitiveRankHoldoutInputsV1>,
    reward_action: StableId,
    timing: Arc<Mutex<Option<(u64, u64)>>>,
    releases: Arc<AtomicUsize>,
}
impl CognitiveRankHoldoutSourceV1 for Source {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(self.manifest)
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<CognitiveRankHoldoutInputsV1, ProductProviderErrorV1> {
        if receipt.sequence == 0
            || self.releases.fetch_add(1, Ordering::SeqCst) != 0
            || Digest32::of_bytes(
                &std::fs::read(&self.nuisance_file)
                    .map_err(|_| ProductProviderErrorV1::Rejected)?,
            ) != self.nuisance_sha256
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let started = clock()
            .map_err(|_| ProductProviderErrorV1::Rejected)?
            .evidence_unix_micros();
        let mut inputs = self.inputs.take().ok_or(ProductProviderErrorV1::Rejected)?;
        // Observation labels come from this separately controlled fixture.
        // Neither candidate nor baseline may write a reward or propensity here.
        for target in &mut inputs.observations.targets {
            target.decision_at = started;
        }
        // This pure negative uses the actual released first target and original
        // training samples. The original fold must reject absent abstain support,
        // even though both evaluated policies assign abstain probability zero.
        let first_target = inputs
            .observations
            .targets
            .first()
            .ok_or(ProductProviderErrorV1::Rejected)?;
        let without_abstain = inputs
            .observations
            .training
            .iter()
            .filter(|sample| sample.action_id.as_str() != "abstain")
            .cloned()
            .collect::<Vec<_>>();
        if !matches!(
            fit_temporal_fold(
                &self.fold,
                &without_abstain,
                std::slice::from_ref(first_target)
            ),
            Err(TemporalFoldError::UnsupportedAction)
        ) {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let nuisance = fit_temporal_fold(
            &self.fold,
            &inputs.observations.training,
            std::slice::from_ref(first_target),
        )
        .map_err(|_| ProductProviderErrorV1::Rejected)?;
        if nuisance.predictions.len() != 1 || nuisance.predictions[0].outcomes.len() != 3 {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let sampled = clock()
            .map_err(|_| ProductProviderErrorV1::Rejected)?
            .evidence_unix_micros();
        let elapsed = sampled
            .checked_sub(started)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        if elapsed < MIN_WINDOW_MICROS {
            std::thread::sleep(Duration::from_micros(MIN_WINDOW_MICROS - elapsed));
        }
        let ended = clock()
            .map_err(|_| ProductProviderErrorV1::Rejected)?
            .evidence_unix_micros();
        if ended
            .checked_sub(started)
            .is_none_or(|elapsed| elapsed < MIN_WINDOW_MICROS)
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        // Observe independent labels at the actual end of the original window.
        // A coincident decision and outcome must remain invalid.
        for row in inputs
            .observations
            .candidate_observations
            .iter_mut()
            .chain(&mut inputs.observations.baseline_observations)
        {
            let value = if row.chosen_action == self.reward_action {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            };
            row.finalized_outcome = Some(value);
            row.outcome_observed_at = ended;
            let mut evidence = b"qualification.same-domain.independent-context-label.v1\0".to_vec();
            evidence.extend_from_slice(row.decision_id.as_str().as_bytes());
            evidence.extend_from_slice(row.chosen_action.as_str().as_bytes());
            evidence.extend_from_slice(&value.raw().to_be_bytes());
            row.outcome_evidence = Digest32::of_bytes(&evidence);
        }
        *self
            .timing
            .lock()
            .map_err(|_| ProductProviderErrorV1::Rejected)? = Some((started, ended));
        if Digest32::of_bytes(
            &std::fs::read(&self.nuisance_file).map_err(|_| ProductProviderErrorV1::Rejected)?,
        ) != self.nuisance_sha256
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        Ok(inputs)
    }
}

struct Window {
    cross_fold: CrossFoldPlanV1,
    roles: Vec<MetricRoleContractV2>,
    sources: Vec<ProductMetricSourceContractV1>,
    candidate_plan: TemporalEvaluationPlan,
    baseline_plan: TemporalEvaluationPlan,
    provider: CognitiveRankArtifactHoldoutProviderV1<Source>,
    timing: Arc<Mutex<Option<(u64, u64)>>>,
    releases: Arc<AtomicUsize>,
}

fn temporal(name: &str, objective: Digest32, before: u64) -> TestResult<TemporalEvaluationPlan> {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name)?,
        objective_digest: objective,
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}.fold")),
            fold_id: id(&format!("{name}.fold"))?,
            training_watermark: before,
            evaluation_start: before.checked_add(1).ok_or("clock overflow")?,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: digest(&format!("{name}.ope")),
            outcome_watermark: before.checked_add(600_000_000).ok_or("clock overflow")?,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(4_i64 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}.confidence")),
            assumptions_digest: digest("qualification.independent-controlled-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = plan.canonical_digest()?;
    Ok(plan)
}

#[allow(clippy::too_many_arguments)]
fn window(
    root: &Path,
    name: &str,
    other: &str,
    candidate: &TabularOperatorArtifactV1,
    baseline: &TabularOperatorArtifactV1,
    dataset: &DatasetSnapshotReceiptV3,
    query: &str,
    items: &[CognitiveContextItem],
    reward_index: usize,
    before: u64,
) -> TestResult<Window> {
    let rank_actions = items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    let mut actions = rank_actions.clone();
    actions.push(id("abstain")?);
    let reward_action = rank_actions
        .get(reward_index)
        .ok_or("reward outside original context")?
        .clone();
    let candidate_plan = temporal(
        &format!("{name}.candidate"),
        candidate.objective_digest,
        before,
    )?;
    let baseline_plan = temporal(
        &format!("{name}.baseline"),
        candidate.objective_digest,
        before,
    )?;
    let mut training = Vec::new();
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            let key = format!("{name}.nuisance-{index}-{replicate}");
            training.push(OutcomeTrainingSample {
                decision_id: id(&format!("{key}.decision"))?,
                principal_lineage: id(&format!("{key}.principal"))?,
                episode_lineage: id(&format!("{key}.episode"))?,
                window_id: id(&format!("{key}.past"))?,
                action_id: action.clone(),
                outcome: if action == &reward_action {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: before.checked_sub(1).ok_or("training clock")?,
                evidence_digest: digest(&format!("{key}.observed-fixture-label")),
            });
        }
    }
    // Preserve the actual independent fixture nuisance corpus before freezing
    // either final holdout. These are controlled test labels, not user outcomes;
    // the candidate and baseline payloads supply none of their values.
    assert_eq!(training.len(), 6);
    assert_eq!(
        training
            .iter()
            .filter(|sample| sample.action_id.as_str() == "abstain")
            .count(),
        2
    );
    let nuisance_bytes = serde_json::to_vec(&serde_json::json!({
        "scope":"independent-functional-label-fixture-not-user-efficacy",
        "minimum_per_action":candidate_plan.fold.minimum_per_action,
        "training_watermark":candidate_plan.fold.training_watermark,
        "evaluation_start":candidate_plan.fold.evaluation_start,
        "records":training.iter().map(|sample| serde_json::json!({
            "decision_id":sample.decision_id.as_str(),"principal_lineage":sample.principal_lineage.as_str(),
            "episode_lineage":sample.episode_lineage.as_str(),"window_id":sample.window_id.as_str(),
            "action_id":sample.action_id.as_str(),"outcome_raw":sample.outcome.raw(),
            "observed_at":sample.observed_at,"evidence_digest":sample.evidence_digest.to_string()
        })).collect::<Vec<_>>()
    }))?;
    let nuisance_sha256 = Digest32::of_bytes(&nuisance_bytes);
    let nuisance_file = root.join(format!("{name}.independent-nuisance-inputs.json"));
    let mut preserved = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&nuisance_file)?;
    preserved.write_all(&nuisance_bytes)?;
    preserved.sync_all()?;
    std::fs::File::open(root)?.sync_all()?;
    let mut targets = Vec::new();
    let mut candidate_observations = Vec::new();
    let mut baseline_observations = Vec::new();
    let mut assignments = Vec::new();
    let mut contexts = Vec::new();
    let half = ProbabilityQ32::from_raw(1_u64 << 31)?;
    let zero = ProbabilityQ32::from_raw(0)?;
    for index in 0..ROWS {
        let key = format!("{name}.holdout-{index}");
        let decision_id = id(&format!("{key}.decision"))?;
        targets.push(HeldOutTarget {
            decision_id: decision_id.clone(),
            principal_lineage: id(&format!("{key}.principal"))?,
            episode_lineage: id(&format!("{key}.episode"))?,
            window_id: id(name)?,
            decision_at: 0,
            actions: actions.clone(),
        });
        // Both columns start identically. The production payload adapter must
        // execute the two actual models to derive the evaluation policies.
        let row = OpeRow {
            decision_id: decision_id.clone(),
            chosen_action: rank_actions[index % rank_actions.len()].clone(),
            complete_candidates: true,
            actions: actions
                .iter()
                .map(|action| OpeAction {
                    action_id: action.clone(),
                    behavior_probability: if action.as_str() == "abstain" {
                        zero
                    } else {
                        half
                    },
                    evaluation_probability: if action.as_str() == "abstain" {
                        zero
                    } else {
                        half
                    },
                    predicted_outcome: FixedQ32::ZERO,
                })
                .collect(),
            finalized_outcome: None,
            outcome_observed_at: 0,
            outcome_evidence: Digest32::ZERO,
            outcome_model_evidence: digest("original-nuisance-model-will-be-derived"),
        };
        candidate_observations.push(row.clone());
        baseline_observations.push(row);
        assignments.push(ClusterAssignment {
            decision_id: decision_id.clone(),
            cluster_id: id(&format!("{key}.cluster"))?,
        });
        contexts.push(CognitiveRankEvaluationContextV1 {
            decision_id,
            query: query.to_owned(),
            items: items.to_vec(),
        });
    }
    let contexts_digest = cognitive_rank_context_digest_v1(&contexts)?;
    let cross_fold = CrossFoldPlanV1 {
        plan_id: id(&format!("{name}.plan"))?,
        claim_scope: EvaluationClaimScopeV1::SystemLongitudinal,
        candidate_id: candidate.artifact_id.clone(),
        baseline_id: baseline.artifact_id.clone(),
        objective_digest: candidate.objective_digest,
        dataset_digest: dataset.snapshot.dataset_digest,
        estimand_digest: digest("same-query-exact-memory-first-context-independent-label.v1"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("first-context-choice")?,
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: id(&format!("{name}.fold-a"))?,
                training_principals: training
                    .iter()
                    .map(|r| r.principal_lineage.clone())
                    .collect(),
                training_episodes: training.iter().map(|r| r.episode_lineage.clone()).collect(),
                training_windows: training.iter().map(|r| r.window_id.clone()).collect(),
                holdout_principals: targets
                    .iter()
                    .map(|r| r.principal_lineage.clone())
                    .collect(),
                holdout_episodes: targets.iter().map(|r| r.episode_lineage.clone()).collect(),
                holdout_windows: vec![id(name)?],
                model_digest: pin(candidate)?.payload_digest,
                predictions_digest: contexts_digest,
            },
            CrossFoldPartitionV1 {
                fold_id: id(&format!("{name}.fold-b"))?,
                training_principals: vec![id(&format!("{name}.other-trainer"))?],
                training_episodes: vec![id(&format!("{name}.other-past-episode"))?],
                training_windows: vec![id(&format!("{name}.other-past-window"))?],
                holdout_principals: vec![id(&format!("{name}.other-observer"))?],
                holdout_episodes: vec![id(&format!("{name}.other-future-episode"))?],
                holdout_windows: vec![id(other)?],
                model_digest: pin(candidate)?.payload_digest,
                predictions_digest: contexts_digest,
            },
        ],
        final_holdout_window_id: id(name)?,
        final_holdout_digest: Digest32::ZERO,
    };
    let timing = Arc::new(Mutex::new(None));
    let releases = Arc::new(AtomicUsize::new(0));
    let source = Source {
        manifest: {
            let mut bytes =
                format!("{name}.independent-controlled-three-action-source\0").into_bytes();
            bytes.extend_from_slice(nuisance_sha256.as_array());
            Digest32::of_bytes(&bytes)
        },
        fold: candidate_plan.fold.clone(),
        nuisance_file,
        nuisance_sha256,
        reward_action,
        timing: Arc::clone(&timing),
        releases: Arc::clone(&releases),
        inputs: Some(CognitiveRankHoldoutInputsV1 {
            observations: TemporalComparisonInputsV1 {
                training,
                targets,
                candidate_observations,
                baseline_observations,
                assignments,
                snapshot_ids: vec![
                    id("rank-window-a-snapshot")?,
                    id("rank-window-b-snapshot")?,
                    dataset.snapshot.snapshot_id.clone(),
                ],
                future_window_ids: vec![id(name)?, id(other)?],
            },
            contexts,
        }),
    };
    let mut provider = CognitiveRankArtifactHoldoutProviderV1::new(
        source,
        pin(candidate)?,
        pin(baseline)?,
        digest("exact-cognitive-rank-product-compiled-profile.v1"),
        contexts_digest,
    )?;
    let mut cross_fold = cross_fold;
    cross_fold.final_holdout_digest = provider.manifest_digest()?;
    Ok(Window {
        cross_fold,
        roles: vec![MetricRoleContractV2 {
            metric_id: id("first-context-choice")?,
            role: MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::ZERO,
            },
        }],
        sources: vec![ProductMetricSourceContractV1 {
            metric_id: id("first-context-choice")?,
            source: ProductMetricSourceV1::DoublyRobust,
        }],
        candidate_plan,
        baseline_plan,
        provider,
        timing,
        releases,
    })
}

struct Sink {
    path: PathBuf,
}
impl ProductQualificationEvidenceSinkV1 for Sink {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let mut bytes = b"qualification.same-domain.actual-policy-evaluation.v1\0".to_vec();
        bytes.extend_from_slice(execution.as_array());
        bytes.extend_from_slice(decision.decision.evidence_digest.as_array());
        bytes.extend_from_slice(decision.authentication_digest.as_array());
        let mut f = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&self.path)
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        f.write_all(&bytes)
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        f.sync_all()
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

pub(super) struct Evaluation {
    pub selected: VerifiedSelfEvolutionSelectionV1,
    pub bundle: IndependentEvaluationBundleV1,
    pub roles: Vec<MetricRoleContractV2>,
    pub evidence: SignedEvaluationEvidenceV1,
    pub timing: LongitudinalTimeEvidenceV1,
    pub policy: SelfEvolutionSelectionPolicyV1,
    pub request: SelfEvolutionSelectionRequestV1,
    pub selector: SignedLearningEvidenceV1,
    pub holdout_anchor: FinalHoldoutCasAnchorV1,
}

#[allow(clippy::too_many_arguments)]
pub(super) fn qualify(
    root: &Path,
    candidate: &TabularOperatorArtifactV1,
    baseline: &TabularOperatorArtifactV1,
    dataset: &DatasetSnapshotReceiptV3,
    snapshot: &LedgerSnapshot,
    query: &str,
    items: &[CognitiveContextItem],
    reward_index: usize,
    signing: &evaluation_owners::Signing,
    dataset_is_native_millis: bool,
) -> TestResult<Evaluation> {
    std::fs::create_dir(root)?;
    let before = clock()?.evidence_unix_micros();
    let mut first = window(
        root,
        "rank-window-a",
        "rank-window-b",
        candidate,
        baseline,
        dataset,
        query,
        items,
        reward_index,
        before,
    )?;
    let mut second = window(
        root,
        "rank-window-b",
        "rank-window-a",
        candidate,
        baseline,
        dataset,
        query,
        items,
        reward_index,
        before,
    )?;
    let candidate_bytes = encode_tabular_payload_v1(candidate)?;
    let baseline_bytes = encode_tabular_payload_v1(baseline)?;
    let artifacts = ProductArtifactPairV1 {
        candidate: ProductArtifactPayloadV1::new(
            &candidate_bytes,
            candidate.generation,
            digest("exact-cognitive-rank-product-compiled-profile.v1"),
            cognitive_rank_evaluation_semantics_v1(),
        )?,
        baseline: ProductArtifactPayloadV1::new(
            &baseline_bytes,
            baseline.generation,
            digest("exact-cognitive-rank-product-compiled-profile.v1"),
            cognitive_rank_evaluation_semantics_v1(),
        )?,
    };
    let frozen_first = freeze_product_artifact_evaluation_plan_v1(
        first.cross_fold.clone(),
        first.roles.clone(),
        first.sources.clone(),
        &first.candidate_plan,
        &first.baseline_plan,
        artifacts,
    )?;
    let frozen_second = freeze_product_artifact_evaluation_plan_v1(
        second.cross_fold.clone(),
        second.roles.clone(),
        second.sources.clone(),
        &second.candidate_plan,
        &second.baseline_plan,
        artifacts,
    )?;
    let frozen_at = clock()?.evidence_unix_micros();
    let generator_plan = signing.sign_at(
        LearningEvidenceRoleV1::Generator,
        frozen_first
            .product_plan()
            .frozen_plan
            .plan_digest
            .as_array(),
        frozen_at,
    );
    let holdout_path = root.join("original-final-holdout-cas");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&holdout_path)?;
    let binding = digest("same-domain-original-final-holdout-owner");
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, binding)?;
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        store,
        binding,
        HoldoutWriterFenceV1 {
            owner_id: id("independent-context-evaluation-owner")?,
            generation: 1,
            lease_digest: digest("same-domain-independent-holdout-lease"),
        },
    )?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal_first = runner.evaluate_artifact_temporal_comparison(
        &frozen_first,
        &first.candidate_plan,
        &first.baseline_plan,
        artifacts,
        &mut first.provider,
    )?;
    // Exercise the actual retained bytes and original consumption receipt.
    // Invalid replacements must fail before the already-consumed source is
    // called again; these checks create no new holdout owner or observation.
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: artifacts.baseline,
                    baseline: artifacts.candidate,
                }
            )
            .is_err()
    );
    let wrong_runtime = ProductArtifactPayloadV1::new(
        &candidate_bytes,
        candidate.generation,
        digest("different-runtime-profile"),
        cognitive_rank_evaluation_semantics_v1(),
    )?;
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: wrong_runtime,
                    baseline: artifacts.baseline,
                }
            )
            .is_err()
    );
    let mut corrupt_candidate = candidate_bytes.clone();
    *corrupt_candidate
        .last_mut()
        .ok_or("original candidate payload empty")? ^= 1;
    let corrupt_payload = ProductArtifactPayloadV1::new(
        &corrupt_candidate,
        candidate.generation,
        digest("exact-cognitive-rank-product-compiled-profile.v1"),
        cognitive_rank_evaluation_semantics_v1(),
    )?;
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: corrupt_payload,
                    baseline: artifacts.baseline,
                }
            )
            .is_err()
    );
    assert_eq!(first.releases.load(Ordering::SeqCst), 1);
    let temporal_second = runner.evaluate_artifact_temporal_comparison(
        &frozen_second,
        &second.candidate_plan,
        &second.baseline_plan,
        artifacts,
        &mut second.provider,
    )?;
    assert_eq!(first.releases.load(Ordering::SeqCst), 1);
    assert_eq!(second.releases.load(Ordering::SeqCst), 1);
    let context = ProductQualificationContextV1 {
        generator: signing.principals[0].clone(),
        evaluator: signing.principals[2].clone(),
        retention_receipt_digests: vec![
            Digest32::of_bytes(&std::fs::read(&holdout_path)?),
            digest("same-domain-controlled-source-retention"),
        ],
        unlearning_receipt_digest: digest("same-domain-fixture-no-withdrawals"),
    };
    let bundle = runner.qualification_bundle(&temporal_first, &context)?;
    let first_times = first
        .timing
        .lock()
        .map_err(|_| "window timing lock")?
        .ok_or("missing first observation")?;
    let second_times = second
        .timing
        .lock()
        .map_err(|_| "window timing lock")?
        .ok_or("missing second observation")?;
    assert!(frozen_at < first_times.0 && first_times.1 <= second_times.0);
    let mut timing = LongitudinalTimeEvidenceV1 {
        frozen_unix_micros: frozen_at,
        windows: vec![
            ObservedFutureWindowV1 {
                window_id: id("rank-window-a")?,
                snapshot_id: id("rank-window-a-snapshot")?,
                starts_unix_micros: first_times.0,
                ends_unix_micros: first_times.1,
                observation_count: ROWS as u64,
                observed_source_cut: temporal_first.execution_digest,
            },
            ObservedFutureWindowV1 {
                window_id: id("rank-window-b")?,
                snapshot_id: id("rank-window-b-snapshot")?,
                starts_unix_micros: second_times.0,
                ends_unix_micros: second_times.1,
                observation_count: ROWS as u64,
                observed_source_cut: temporal_second.execution_digest,
            },
        ],
        observer: signing.sign(LearningEvidenceRoleV1::Observer, b"unadmitted placeholder"),
    };
    timing.observer = signing.sign_at(
        LearningEvidenceRoleV1::Observer,
        &future_window_signing_payload_v1(&bundle, &timing, MIN_WINDOW_MICROS)?,
        clock()?.evidence_unix_micros(),
    );
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan,
        evaluator_bundle: signing.sign_at(
            LearningEvidenceRoleV1::Evaluator,
            &longitudinal_evaluation_signing_payload_v3(
                &bundle,
                &first.roles,
                &timing,
                MIN_WINDOW_MICROS,
            )?,
            clock()?.evidence_unix_micros(),
        ),
    };
    let qualification = runner.qualify_and_persist(
        &temporal_first,
        &context,
        &evidence,
        ProductTimingEvidenceV1::SystemLongitudinal {
            timing: &timing,
            minimum_window_micros: MIN_WINDOW_MICROS,
        },
        &signing.verifier,
        clock()?.evidence_unix_micros(),
        &mut Sink {
            path: root.join("original-qualification-evidence"),
        },
    )?;
    assert_eq!(
        qualification.decision.decision.disposition,
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection
    );
    let policy = SelfEvolutionSelectionPolicyV1 {
        no_change_baseline_id: baseline.artifact_id.clone(),
        no_change_baseline_digest: Digest32::of_bytes(&baseline_bytes),
        minimum_dataset_records: 2,
        minimum_future_window_micros: MIN_WINDOW_MICROS,
    };
    let request = SelfEvolutionSelectionRequestV1 {
        selection_id: id("same-domain-independent-selection")?,
        predecessor_id: baseline.artifact_id.clone(),
        predecessor_generation: baseline.generation,
        predecessor_artifact_digest: Digest32::of_bytes(&baseline_bytes),
        candidate_id: candidate.artifact_id.clone(),
        candidate_generation: candidate.generation,
        candidate_artifact_digest: Digest32::of_bytes(&candidate_bytes),
    };
    let now = clock()?;
    let prepared = if dataset_is_native_millis {
        prepare_self_evolution_selection_for_native_ledger_v1(
            &policy,
            request.clone(),
            bundle.clone(),
            first.roles.clone(),
            &evidence,
            &timing,
            dataset,
            snapshot,
            &signing.verifier,
            now,
        )?
    } else {
        prepare_self_evolution_selection_v1(
            &policy,
            request.clone(),
            bundle.clone(),
            first.roles.clone(),
            &evidence,
            &timing,
            dataset,
            snapshot,
            &signing.verifier,
            now.evidence_unix_micros(),
        )?
    };
    let selector = signing.sign_at(
        LearningEvidenceRoleV1::Selector,
        &selection_signing_payload_v1(prepared.receipt())?,
        clock()?.evidence_unix_micros(),
    );
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &selector,
        &signing.verifier,
        clock()?.evidence_unix_micros(),
    )?;
    selected.revalidate_current(&signing.verifier, clock()?.evidence_unix_micros())?;
    // Pure explicit-clock boundary checks on an actually signature-admitted
    // opaque token. These future instants never authorize the product host.
    // Product load/use still sample real CURRENT time independently.
    let expires_at = [
        selector.expires_at,
        evidence.generator_plan.expires_at,
        evidence.evaluator_bundle.expires_at,
        timing.observer.expires_at,
    ]
    .into_iter()
    .min()
    .ok_or("selection evidence expiry")?;
    selected.revalidate_current(&signing.verifier, expires_at)?;
    assert!(
        selected
            .revalidate_current(
                &signing.verifier,
                expires_at
                    .checked_add(1)
                    .ok_or("selection expiry overflow")?
            )
            .is_err()
    );
    let holdout_anchor = runner.holdout_anchor();
    drop(runner);
    Ok(Evaluation {
        selected,
        bundle,
        roles: first.roles,
        evidence,
        timing,
        policy,
        request,
        selector,
        holdout_anchor,
    })
}
