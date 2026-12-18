//! Synthetic metadata only. No amounts, weights, predictions, files, or events are
//! manufactured as real evidence. Tests have not run at source-review creation.

use super::*;

fn d(value: u8) -> Digest {
    Digest::from_lower_hex(&format!("{value:02x}").repeat(32)).unwrap()
}

fn a(value: u8, bytes: u64) -> ArtifactClaim {
    ArtifactClaim { sha256: d(value), byte_length: bytes }
}

fn head(value: u8) -> HeadClaim {
    HeadClaim {
        checkpoint: Some(a(value, 4096)),
        frozen_base: Some(a(4, 644_000_000)),
        feature_producer_profile: Some(a(5, 300)),
        arithmetic_profile: Some(a(6, 400)),
        family: Some(HeadFamily::IndependentLinear768To1WithBiasF32),
        sealed_at_ms: Some(90),
        seal_receipt: Some(a(value + 10, 300)),
    }
}

fn episode(index: u8) -> EpisodeClaim {
    EpisodeClaim {
        row_id: Some(d(30 + index)), episode_id: Some(d(40 + index)),
        reward_id: Some(d(50 + index)), input_id: Some(d(60 + index)),
        forecast_id: Some(d(70 + index)),
        symbol: Some("EUR.USD".to_owned()), currency: Some("USD".to_owned()),
        requested_base_quantity: Some(25_000),
        request_id: Some(format!("synthetic-request-{index}")),
        behavior_model_id: Some("synthetic-behavior".to_owned()),
        complete_behavior_model: Some(a(80, 100)),
        behavior_policy_profile: Some(a(81, 100)),
        producer_manifest: Some(a(82, 100)),
        original_request: Some(a(90 + index, 100)),
        original_forecast: Some(a(100 + index, 100)),
        original_reward: Some(a(110 + index, 100)),
        feature_text_sha256: Some(d(120 + index)),
        selected_action: Some(ObservedAction::Buy),
        action_evidence: Some(a(130 + index, 100)),
        event_times: Some(EventTimeClaim {
            basis: Some(TimeBasis::SourceBoundEventUnixMilliseconds),
            source_artifact: Some(a(140 + index, 100)),
            input_available_ms: Some(100 + u64::from(index)),
            decision_ms: Some(105 + u64::from(index)),
            first_open_fill_ms: Some(110 + u64::from(index)),
            final_close_fill_ms: Some(150 + u64::from(index)),
            label_available_ms: Some(160 + u64::from(index)),
        }),
    }
}

fn request() -> EvaluationRequest {
    let episodes = vec![episode(0), episode(1)];
    let evidence = PredictionBatchClaim {
        candidate_head: Some(d(1)), baseline_head: Some(d(2)),
        feature_producer_profile: Some(d(5)), arithmetic_profile: Some(d(6)),
        ordered_row_ids: episodes.iter().map(|e| e.row_id.unwrap()).collect(),
        ordered_input_ids: episodes.iter().map(|e| e.input_id.unwrap()).collect(),
        features_f32le_n_by_768: Some(a(170, 2 * 768 * 4)),
        candidate_predictions_f32le: Some(a(171, 8)),
        baseline_predictions_f32le: Some(a(172, 8)),
        labels_f32le: Some(a(173, 8)),
        independent_replay_receipt: Some(a(174, 100)),
    };
    EvaluationRequest {
        intent: Intent::HeldoutPredictionQuality,
        contract: Some(ContractClaim {
            source_financial_profile: Some(Digest::from_lower_hex(ORIGINAL_FINANCIAL_PROFILE_SHA256).unwrap()),
            objective_manifest: Some(a(3, 100)), symbol: Some("EUR.USD".to_owned()),
            currency: Some("USD".to_owned()), requested_base_quantity: Some(25_000),
            target_scale_usd: Some(100), representation: Some(Representation::FrozenLayaMaskedMeanL2Normalized768),
            head_family: Some(HeadFamily::IndependentLinear768To1WithBiasF32),
            metric: Some(QualityMetric::MeanHuberScaledNetUsdDelta1),
            quality_direction: Some(QualityDirection::LowerIsBetter),
            outcome: Some(OutcomeDefinition::UndiscountedFlatToFlatNetUsd),
            cost_definition: Some(CostDefinition::ReportedExecutionCommissionsOnly),
        }),
        candidate: Some(head(1)), baseline: Some(head(2)),
        split: Some(SplitClaim {
            manifest: Some(a(7, 100)), registered_at_ms: Some(80),
            first_input_ms: Some(100), last_input_ms: Some(120), label_deadline_ms: Some(180),
            training_episode_ids: vec![d(20)], selection_episode_ids: vec![d(21)],
            complete_lineage_receipt: Some(a(8, 100)), independent_label_receipt: Some(a(9, 100)),
        }),
        episodes, evidence: Some(EvaluationEvidenceClaim::IndependentHeadPredictions(evidence)),
        policy: None,
    }
}

fn predictions(r: &mut EvaluationRequest) -> &mut PredictionBatchClaim {
    match r.evidence.as_mut().unwrap() {
        EvaluationEvidenceClaim::IndependentHeadPredictions(p) => p,
        EvaluationEvidenceClaim::RecordedRewardsOnly { .. } => panic!("fixture kind"),
    }
}

fn has(r: &BindingReport, field: &str, kind: IssueKind) -> bool {
    r.issues().iter().any(|i| i.field == field && i.kind == kind)
}

#[test]
fn complete_claims_remain_unverified() {
    let r = audit_claimed_bindings(&request());
    assert_eq!(r.status(), BindingStatus::CompleteClaimSchemaStillUnverified);
    assert_eq!(r.pending_proofs().len(), 7);
    assert_eq!(r.evidence_scope(), "CLAIMED_BINDINGS_ONLY_UNBOUND_NO_ACCEPTANCE_CAPABILITY");
}

#[test]
fn sha_parser_rejects_ambiguous_encodings() {
    for s in ["", "00", &"A".repeat(64), &"g".repeat(64), &"0".repeat(65)] {
        assert_eq!(Digest::from_lower_hex(s), Err(DigestError::NotLowerHex64));
    }
    assert_eq!(Digest::from_lower_hex(&"00".repeat(32)).unwrap().as_bytes(), &[0; 32]);
}

#[test]
fn reward_only_receipt_is_wrong_quality_evidence() {
    let mut r = request();
    r.evidence = Some(EvaluationEvidenceClaim::RecordedRewardsOnly { receipt: Some(a(200, 100)) });
    let report = audit_claimed_bindings(&r);
    assert_eq!(report.status(), BindingStatus::Unbound);
    assert!(has(&report, "evidence", IssueKind::WrongEvidenceKind));
}

#[test]
fn absent_outer_objects_report_precise_fields() {
    let mut r = request();
    r.contract = None; r.candidate = None; r.baseline = None; r.split = None; r.evidence = None;
    let report = audit_claimed_bindings(&r);
    for field in ["contract", "candidate", "baseline", "split", "evidence"] {
        assert!(has(&report, field, IssueKind::Missing));
    }
}

#[test]
fn btc_rewards_do_not_expand_original_eur_profile() {
    let mut r = request(); r.episodes[0].symbol = Some("BTC.USD".to_owned());
    assert!(has(&audit_claimed_bindings(&r), "episode.symbol", IssueKind::UnsupportedOriginalProfile));
}

#[test]
fn currency_quantity_and_scale_are_not_interchangeable() {
    let mut r = request(); let c = r.contract.as_mut().unwrap();
    c.currency = Some("EUR".to_owned()); c.requested_base_quantity = Some(1); c.target_scale_usd = Some(1);
    let report = audit_claimed_bindings(&r);
    for field in ["contract.currency", "contract.requested_base_quantity", "contract.target_scale_usd"] {
        assert!(has(&report, field, IssueKind::UnsupportedOriginalProfile));
    }
}

#[test]
fn objective_metric_direction_and_cost_scope_are_explicit() {
    let mut r = request(); let c = r.contract.as_mut().unwrap();
    c.objective_manifest = None; c.metric = Some(QualityMetric::HistoricalRewardAggregate);
    c.quality_direction = Some(QualityDirection::HigherIsBetter); c.cost_definition = Some(CostDefinition::AllEconomicCosts);
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "contract.objective_manifest", IssueKind::Missing));
    for field in ["contract.metric", "contract.quality_direction", "contract.cost_definition"] {
        assert!(has(&report, field, IssueKind::UnsupportedOriginalProfile));
    }
}

#[test]
fn source_profile_and_head_family_are_not_inferred_from_names() {
    let mut r = request();
    r.contract.as_mut().unwrap().source_financial_profile = Some(d(220));
    r.candidate.as_mut().unwrap().family = Some(HeadFamily::Act256);
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "contract.source_financial_profile", IssueKind::UnsupportedOriginalProfile));
    assert!(has(&report, "candidate.family", IssueKind::UnsupportedOriginalProfile));
}

#[test]
fn candidate_and_baseline_share_bound_feature_arithmetic_and_base() {
    let mut r = request(); let h = r.baseline.as_mut().unwrap();
    h.frozen_base = Some(a(210, 500)); h.feature_producer_profile = Some(a(211, 100)); h.arithmetic_profile = Some(a(212, 100));
    let report = audit_claimed_bindings(&r);
    for field in ["candidate_baseline.frozen_base", "candidate_baseline.feature_producer_profile", "candidate_baseline.arithmetic_profile"] {
        assert!(has(&report, field, IssueKind::IdentityMismatch));
    }
}

#[test]
fn identical_candidate_and_baseline_are_not_falsely_called_improvement() {
    let mut r = request(); r.baseline = r.candidate.clone(); predictions(&mut r).baseline_head = Some(d(1));
    let report = audit_claimed_bindings(&r);
    assert_eq!(report.status(), BindingStatus::CompleteClaimSchemaStillUnverified);
    assert!(report.pending_proofs().contains(&PendingProof::RecomputePredeclaredPairedMetricFromStoredWords));
}

#[test]
fn missing_input_behavior_and_episode_identities_are_reported() {
    let mut r = request(); let e = &mut r.episodes[0];
    e.input_id = None; e.episode_id = None; e.behavior_model_id = None;
    e.complete_behavior_model = None; e.original_request = None; e.forecast_id = None;
    let report = audit_claimed_bindings(&r);
    for field in ["episode.input_id", "episode.episode_id", "episode.behavior_model_id", "episode.complete_behavior_model", "episode.original_request", "episode.forecast_id"] {
        assert!(has(&report, field, IssueKind::Missing));
    }
}

#[test]
fn missing_event_times_are_not_replaced_by_snapshot_time() {
    let mut r = request(); r.episodes[0].event_times = None;
    assert!(has(&audit_claimed_bindings(&r), "episode.event_times", IssueKind::Missing));
    r.episodes[0].event_times = episode(0).event_times;
    r.episodes[0].event_times.as_mut().unwrap().basis = Some(TimeBasis::SnapshotOrReadoutOnly);
    assert!(has(&audit_claimed_bindings(&r), "episode.event_times.basis", IssueKind::SnapshotIsNotEventTime));
}

#[test]
fn impossible_time_order_and_window_fail() {
    let mut r = request(); let t = r.episodes[0].event_times.as_mut().unwrap();
    t.first_open_fill_ms = Some(90); t.label_available_ms = Some(200);
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "episode.event_times.order", IssueKind::TemporalOrder));
    assert!(has(&report, "episode.event_times.evaluation_window", IssueKind::TemporalOrder));
}

#[test]
fn candidate_seal_after_evaluation_inputs_fails_prospective_scope() {
    let mut r = request(); r.candidate.as_mut().unwrap().sealed_at_ms = Some(120);
    assert!(has(&audit_claimed_bindings(&r), "candidate.prospective_seal_order", IssueKind::TemporalOrder));
}

#[test]
fn training_and_selection_episodes_cannot_be_called_heldout() {
    let mut r = request(); let id = r.episodes[0].episode_id.unwrap();
    r.split.as_mut().unwrap().training_episode_ids.push(id);
    r.split.as_mut().unwrap().selection_episode_ids.push(r.episodes[1].episode_id.unwrap());
    let report = audit_claimed_bindings(&r);
    assert_eq!(report.issues().iter().filter(|i| i.kind == IssueKind::TrainOrSelectionOverlap).count(), 2);
}

#[test]
fn duplicate_episode_reward_and_row_are_all_rejected() {
    let mut r = request(); r.episodes[1] = r.episodes[0].clone();
    let report = audit_claimed_bindings(&r);
    for field in ["episode.row_id", "episode.episode_id", "episode.reward_id"] {
        assert!(has(&report, field, IssueKind::DuplicateIdentity));
    }
}

#[test]
fn mixed_behavior_requires_a_separate_profile() {
    let mut r = request(); r.episodes[1].behavior_model_id = Some("another-synthetic-behavior".to_owned());
    r.episodes[1].complete_behavior_model = Some(a(211, 100));
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "episode.single_behavior_model_id", IssueKind::IdentityMismatch));
    assert!(has(&report, "episode.single_behavior_checkpoint", IssueKind::IdentityMismatch));
}

#[test]
fn predictions_bind_candidate_and_ordered_input_row_ids() {
    let mut r = request(); let p = predictions(&mut r);
    p.candidate_head = Some(d(213)); p.ordered_row_ids.swap(0, 1); p.ordered_input_ids.pop();
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "predictions.candidate_head", IssueKind::IdentityMismatch));
    assert!(has(&report, "predictions.ordered_row_ids", IssueKind::IdentityMismatch));
    assert!(has(&report, "predictions.ordered_input_ids", IssueKind::ShapeMismatch));
}

#[test]
fn predictions_require_full_arrays_and_independent_replay_reference() {
    let mut r = request(); let p = predictions(&mut r);
    p.candidate_predictions_f32le = None; p.features_f32le_n_by_768 = Some(a(214, 100)); p.independent_replay_receipt = None;
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "predictions.candidate_predictions_f32le", IssueKind::Missing));
    assert!(has(&report, "predictions.features_f32le_n_by_768", IssueKind::ShapeMismatch));
    assert!(has(&report, "predictions.independent_replay_receipt", IssueKind::Missing));
}

#[test]
fn supplied_replay_and_label_receipt_hashes_do_not_upgrade_authority() {
    let r = audit_claimed_bindings(&request());
    for p in [PendingProof::VerifyCompleteTrainSelectionAndLabelIndependence, PendingProof::IndependentlyReplayBothHeadsUnderPinnedArithmetic] {
        assert!(r.pending_proofs().contains(&p));
    }
}

#[test]
fn policy_intent_requires_a_distinct_law_and_decision_contract() {
    let mut r = request(); r.intent = Intent::PolicyValue;
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "policy", IssueKind::Missing));
    assert!(report.pending_proofs().contains(&PendingProof::VerifyEconomicLawOrCausalIdentificationAndOverlap));
}

#[test]
fn a_claimed_law_never_establishes_policy_effect() {
    let mut r = request(); r.intent = Intent::PolicyValue;
    r.policy = Some(PolicyClaim {
        candidate_decision_rule: Some(a(215, 100)), baseline_decision_rule: Some(a(216, 100)),
        action_mapping_receipt: Some(a(217, 100)), continuation_cost_reset_definition: Some(a(218, 100)),
        identification: Some(IdentificationClaim::UnverifiedEconomicLawReceipt(a(219, 100))),
    });
    let report = audit_claimed_bindings(&r);
    assert_eq!(report.status(), BindingStatus::CompleteClaimSchemaStillUnverified);
    assert_eq!(report.pending_proofs().len(), 10);
    assert_eq!(report.evidence_scope(), "CLAIMED_BINDINGS_ONLY_UNBOUND_NO_ACCEPTANCE_CAPABILITY");
}

#[test]
fn capacity_gate_precedes_metadata_traversal() {
    let mut r = request(); r.episodes.clear();
    assert!(has(&audit_claimed_bindings(&r), "episodes", IssueKind::CapacityExceeded));
    r.episodes = vec![episode(0); MAX_ROWS + 1];
    assert!(has(&audit_claimed_bindings(&r), "episodes", IssueKind::CapacityExceeded));
}

#[test]
fn empty_artifacts_and_invalid_opaque_ids_do_not_count_as_binding() {
    let mut r = request(); r.episodes[0].request_id = Some("".to_owned());
    r.candidate.as_mut().unwrap().checkpoint.as_mut().unwrap().byte_length = 0;
    let report = audit_claimed_bindings(&r);
    assert!(has(&report, "episode.request_id", IssueKind::EmptyOrInvalidOpaqueId));
    assert!(has(&report, "candidate.checkpoint", IssueKind::EmptyArtifact));
}
