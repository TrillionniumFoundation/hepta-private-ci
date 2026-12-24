//! Original full two-window fixture observations and population.
use super::*;
use pretty_assertions::assert_eq;

pub(super) struct Source {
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

pub(super) struct Window {
    pub(super) cross_fold: CrossFoldPlanV1,
    pub(super) roles: Vec<MetricRoleContractV2>,
    pub(super) sources: Vec<ProductMetricSourceContractV1>,
    pub(super) candidate_plan: TemporalEvaluationPlan,
    pub(super) baseline_plan: TemporalEvaluationPlan,
    pub(super) provider: CognitiveRankArtifactHoldoutProviderV1<Source>,
    pub(super) timing: Arc<Mutex<Option<(u64, u64)>>>,
    pub(super) releases: Arc<AtomicUsize>,
}

fn temporal(name: &str, objective: Digest32, before: u64) -> TestResult<TemporalEvaluationPlan> {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest: objective,
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}.fold")),
            fold_id: id(&format!("{name}.fold")),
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
pub(super) fn window(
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
    actions.push(id("abstain"));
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
                decision_id: id(&format!("{key}.decision")),
                principal_lineage: id(&format!("{key}.principal")),
                episode_lineage: id(&format!("{key}.episode")),
                window_id: id(&format!("{key}.past")),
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
        let decision_id = id(&format!("{key}.decision"));
        targets.push(HeldOutTarget {
            decision_id: decision_id.clone(),
            principal_lineage: id(&format!("{key}.principal")),
            episode_lineage: id(&format!("{key}.episode")),
            window_id: id(name),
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
            cluster_id: id(&format!("{key}.cluster")),
        });
        contexts.push(CognitiveRankEvaluationContextV1 {
            decision_id,
            query: query.to_owned(),
            items: items.to_vec(),
        });
    }
    let contexts_digest = cognitive_rank_context_digest_v1(&contexts)?;
    let cross_fold = CrossFoldPlanV1 {
        plan_id: id(&format!("{name}.plan")),
        claim_scope: EvaluationClaimScopeV1::SystemLongitudinal,
        candidate_id: candidate.artifact_id.clone(),
        baseline_id: baseline.artifact_id.clone(),
        objective_digest: candidate.objective_digest,
        dataset_digest: dataset.snapshot.dataset_digest,
        estimand_digest: digest("same-query-exact-memory-first-context-independent-label.v1"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("first-context-choice"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: id(&format!("{name}.fold-a")),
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
                holdout_windows: vec![id(name)],
                model_digest: Digest32::of_bytes(&candidate.bytes),
                predictions_digest: contexts_digest,
            },
            CrossFoldPartitionV1 {
                fold_id: id(&format!("{name}.fold-b")),
                training_principals: vec![id(&format!("{name}.other-trainer"))],
                training_episodes: vec![id(&format!("{name}.other-past-episode"))],
                training_windows: vec![id(&format!("{name}.other-past-window"))],
                holdout_principals: vec![id(&format!("{name}.other-observer"))],
                holdout_episodes: vec![id(&format!("{name}.other-future-episode"))],
                holdout_windows: vec![id(other)],
                model_digest: Digest32::of_bytes(&candidate.bytes),
                predictions_digest: contexts_digest,
            },
        ],
        final_holdout_window_id: id(name),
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
                    id("rank-window-a-snapshot"),
                    id("rank-window-b-snapshot"),
                    dataset.snapshot.snapshot_id.clone(),
                ],
                future_window_ids: vec![id(name), id(other)],
            },
            contexts,
        }),
    };
    let mut provider = CognitiveRankArtifactHoldoutProviderV1::new(
        source,
        candidate.clone(),
        baseline.clone(),
        digest("exact-cognitive-rank-product-compiled-profile.v1"),
        contexts_digest,
    )?;
    let mut cross_fold = cross_fold;
    cross_fold.final_holdout_digest = provider.manifest_digest()?;
    Ok(Window {
        cross_fold,
        roles: vec![MetricRoleContractV2 {
            metric_id: id("first-context-choice"),
            role: MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::ZERO,
            },
        }],
        sources: vec![ProductMetricSourceContractV1 {
            metric_id: id("first-context-choice"),
            source: ProductMetricSourceV1::DoublyRobust,
        }],
        candidate_plan,
        baseline_plan,
        provider,
        timing,
        releases,
    })
}
