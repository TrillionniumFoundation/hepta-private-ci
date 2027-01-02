//! Structural diagnostics for an explicitly unverified financial evaluation request.
//!
//! This crate never reads artifacts, runs a model, scores predictions, authenticates
//! a producer, calls NDU, or grants an acceptance capability. A complete schema is
//! still a collection of unverified claims. There is no `VerifiedPrediction`,
//! `PolicyEffect`, or `accept_candidate` output type in this crate.

use std::collections::BTreeSet;

pub const MAX_ROWS: usize = 64;
pub const MAX_LINEAGE_IDS: usize = 4096;
pub const ORIGINAL_FINANCIAL_PROFILE_SHA256: &str =
    "c94aa21ba0bac75570dda132bb06aea212b0090e24ce3448839e9447cbd0f5c2";
pub const ORIGINAL_DATA_SOURCE_SHA256: &str =
    "a04888a21dfb4340ae3113923eab08a0816d42536b4ac786f8d584ef8f454314";
pub const ORIGINAL_TRAIN_SOURCE_SHA256: &str =
    "785958e293e0b522f4f3b1db98b3f18b382176d67fca1f76d6d9649bf286d74f";

/// A parsed SHA-256 identity, not a proof that matching bytes were read.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Digest([u8; 32]);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DigestError {
    NotLowerHex64,
}

impl Digest {
    pub fn from_lower_hex(value: &str) -> Result<Self, DigestError> {
        let bytes = value.as_bytes();
        if bytes.len() != 64 {
            return Err(DigestError::NotLowerHex64);
        }
        let nibble = |b: u8| match b {
            b'0'..=b'9' => Some(b - b'0'),
            b'a'..=b'f' => Some(b - b'a' + 10),
            _ => None,
        };
        let mut out = [0_u8; 32];
        for (index, pair) in bytes.chunks_exact(2).enumerate() {
            let hi = nibble(pair[0]).ok_or(DigestError::NotLowerHex64)?;
            let lo = nibble(pair[1]).ok_or(DigestError::NotLowerHex64)?;
            out[index] = (hi << 4) | lo;
        }
        Ok(Self(out))
    }

    pub fn as_bytes(&self) -> &[u8; 32] {
        &self.0
    }
}

/// All contents remain unverified. Paths are deliberately not accepted or opened.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ArtifactClaim {
    pub sha256: Digest,
    pub byte_length: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Representation {
    FrozenLayaMaskedMeanL2Normalized768,
    Other,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HeadFamily {
    IndependentLinear768To1WithBiasF32,
    CenteredResidual768,
    Act256,
    Other,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum QualityMetric {
    MeanHuberScaledNetUsdDelta1,
    HistoricalRewardAggregate,
    Other,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum QualityDirection {
    LowerIsBetter,
    HigherIsBetter,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CostDefinition {
    ReportedExecutionCommissionsOnly,
    AllEconomicCosts,
    Unknown,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum OutcomeDefinition {
    UndiscountedFlatToFlatNetUsd,
    Other,
}

#[derive(Clone, Debug)]
pub struct ContractClaim {
    pub source_financial_profile: Option<Digest>,
    pub objective_manifest: Option<ArtifactClaim>,
    pub symbol: Option<String>,
    pub currency: Option<String>,
    pub requested_base_quantity: Option<u32>,
    pub target_scale_usd: Option<u32>,
    pub representation: Option<Representation>,
    pub head_family: Option<HeadFamily>,
    pub metric: Option<QualityMetric>,
    pub quality_direction: Option<QualityDirection>,
    pub outcome: Option<OutcomeDefinition>,
    pub cost_definition: Option<CostDefinition>,
}

#[derive(Clone, Debug)]
pub struct HeadClaim {
    pub checkpoint: Option<ArtifactClaim>,
    pub frozen_base: Option<ArtifactClaim>,
    pub feature_producer_profile: Option<ArtifactClaim>,
    pub arithmetic_profile: Option<ArtifactClaim>,
    pub family: Option<HeadFamily>,
    pub sealed_at_ms: Option<u64>,
    pub seal_receipt: Option<ArtifactClaim>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TimeBasis {
    SourceBoundEventUnixMilliseconds,
    SnapshotOrReadoutOnly,
}

#[derive(Clone, Debug)]
pub struct EventTimeClaim {
    pub basis: Option<TimeBasis>,
    pub source_artifact: Option<ArtifactClaim>,
    pub input_available_ms: Option<u64>,
    pub decision_ms: Option<u64>,
    pub first_open_fill_ms: Option<u64>,
    pub final_close_fill_ms: Option<u64>,
    pub label_available_ms: Option<u64>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ObservedAction {
    Buy,
    Sell,
}

#[derive(Clone, Debug)]
pub struct EpisodeClaim {
    pub row_id: Option<Digest>,
    pub episode_id: Option<Digest>,
    pub reward_id: Option<Digest>,
    pub input_id: Option<Digest>,
    pub forecast_id: Option<Digest>,
    pub symbol: Option<String>,
    pub currency: Option<String>,
    pub requested_base_quantity: Option<u32>,
    pub request_id: Option<String>,
    pub behavior_model_id: Option<String>,
    pub complete_behavior_model: Option<ArtifactClaim>,
    pub behavior_policy_profile: Option<ArtifactClaim>,
    pub producer_manifest: Option<ArtifactClaim>,
    pub original_request: Option<ArtifactClaim>,
    pub original_forecast: Option<ArtifactClaim>,
    pub original_reward: Option<ArtifactClaim>,
    pub feature_text_sha256: Option<Digest>,
    pub selected_action: Option<ObservedAction>,
    pub action_evidence: Option<ArtifactClaim>,
    pub event_times: Option<EventTimeClaim>,
}

#[derive(Clone, Debug)]
pub struct SplitClaim {
    pub manifest: Option<ArtifactClaim>,
    pub registered_at_ms: Option<u64>,
    pub first_input_ms: Option<u64>,
    pub last_input_ms: Option<u64>,
    pub label_deadline_ms: Option<u64>,
    pub training_episode_ids: Vec<Digest>,
    pub selection_episode_ids: Vec<Digest>,
    pub complete_lineage_receipt: Option<ArtifactClaim>,
    pub independent_label_receipt: Option<ArtifactClaim>,
}

/// The declared arrays are opaque. Neither their hash nor a claimed verifier receipt
/// proves that candidate parameters were used; exact replay remains mandatory.
#[derive(Clone, Debug)]
pub struct PredictionBatchClaim {
    pub candidate_head: Option<Digest>,
    pub baseline_head: Option<Digest>,
    pub feature_producer_profile: Option<Digest>,
    pub arithmetic_profile: Option<Digest>,
    pub ordered_row_ids: Vec<Digest>,
    pub ordered_input_ids: Vec<Digest>,
    pub features_f32le_n_by_768: Option<ArtifactClaim>,
    pub candidate_predictions_f32le: Option<ArtifactClaim>,
    pub baseline_predictions_f32le: Option<ArtifactClaim>,
    pub labels_f32le: Option<ArtifactClaim>,
    pub independent_replay_receipt: Option<ArtifactClaim>,
}

#[derive(Clone, Debug)]
pub enum EvaluationEvidenceClaim {
    RecordedRewardsOnly { receipt: Option<ArtifactClaim> },
    IndependentHeadPredictions(PredictionBatchClaim),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Intent {
    HeldoutPredictionQuality,
    PolicyValue,
}

#[derive(Clone, Debug)]
pub enum IdentificationClaim {
    UnverifiedEconomicLawReceipt(ArtifactClaim),
    UnverifiedLoggedPolicyReceipts {
        logging_policy: ArtifactClaim,
        action_probabilities: ArtifactClaim,
        overlap_and_identification: ArtifactClaim,
    },
}

#[derive(Clone, Debug)]
pub struct PolicyClaim {
    pub candidate_decision_rule: Option<ArtifactClaim>,
    pub baseline_decision_rule: Option<ArtifactClaim>,
    pub action_mapping_receipt: Option<ArtifactClaim>,
    pub continuation_cost_reset_definition: Option<ArtifactClaim>,
    pub identification: Option<IdentificationClaim>,
}

#[derive(Clone, Debug)]
pub struct EvaluationRequest {
    pub intent: Intent,
    pub contract: Option<ContractClaim>,
    pub candidate: Option<HeadClaim>,
    pub baseline: Option<HeadClaim>,
    pub split: Option<SplitClaim>,
    pub episodes: Vec<EpisodeClaim>,
    pub evidence: Option<EvaluationEvidenceClaim>,
    pub policy: Option<PolicyClaim>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum IssueKind {
    Missing,
    EmptyOrInvalidOpaqueId,
    EmptyArtifact,
    UnsupportedOriginalProfile,
    IdentityMismatch,
    WrongEvidenceKind,
    ShapeMismatch,
    TemporalOrder,
    SnapshotIsNotEventTime,
    DuplicateIdentity,
    TrainOrSelectionOverlap,
    CapacityExceeded,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Issue {
    pub episode_index: Option<usize>,
    pub field: &'static str,
    pub kind: IssueKind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BindingStatus {
    Unbound,
    CompleteClaimSchemaStillUnverified,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PendingProof {
    ReadAndHashAllOriginalArtifacts,
    VerifyRequestForecastBehaviorLineage,
    VerifyFrozenFeatureProducerAndStoredFeatures,
    VerifyEventTimesFromOriginalSources,
    VerifyCompleteTrainSelectionAndLabelIndependence,
    IndependentlyReplayBothHeadsUnderPinnedArithmetic,
    RecomputePredeclaredPairedMetricFromStoredWords,
    VerifyDecisionRuleAndActionMapping,
    VerifyEconomicLawOrCausalIdentificationAndOverlap,
    VerifyContinuationCostResetAndNumericConversion,
}

/// Construction is private: callers cannot convert a claim report into an authority.
#[derive(Clone, Debug)]
pub struct BindingReport {
    issues: Vec<Issue>,
    pending: Vec<PendingProof>,
}

impl BindingReport {
    pub fn status(&self) -> BindingStatus {
        if self.issues.is_empty() {
            BindingStatus::CompleteClaimSchemaStillUnverified
        } else {
            BindingStatus::Unbound
        }
    }

    pub fn issues(&self) -> &[Issue] {
        &self.issues
    }

    pub fn pending_proofs(&self) -> &[PendingProof] {
        &self.pending
    }

    pub fn evidence_scope(&self) -> &'static str {
        "CLAIMED_BINDINGS_ONLY_UNBOUND_NO_ACCEPTANCE_CAPABILITY"
    }
}

fn issue(out: &mut Vec<Issue>, row: Option<usize>, field: &'static str, kind: IssueKind) {
    out.push(Issue { episode_index: row, field, kind });
}

fn required<'a, T>(
    value: &'a Option<T>, out: &mut Vec<Issue>, row: Option<usize>, field: &'static str,
) -> Option<&'a T> {
    if value.is_none() {
        issue(out, row, field, IssueKind::Missing);
    }
    value.as_ref()
}

fn artifact<'a>(
    value: &'a Option<ArtifactClaim>, out: &mut Vec<Issue>, row: Option<usize>, field: &'static str,
) -> Option<&'a ArtifactClaim> {
    let value = required(value, out, row, field)?;
    if value.byte_length == 0 {
        issue(out, row, field, IssueKind::EmptyArtifact);
    }
    Some(value)
}

fn opaque(value: &Option<String>, out: &mut Vec<Issue>, row: Option<usize>, field: &'static str) {
    if let Some(value) = required(value, out, row, field) {
        if value.is_empty() || value.len() > 256 || value.bytes().any(|b| b == 0) {
            issue(out, row, field, IssueKind::EmptyOrInvalidOpaqueId);
        }
    }
}

fn exact<T: PartialEq>(
    value: &Option<T>, expected: T, out: &mut Vec<Issue>, row: Option<usize>, field: &'static str,
) {
    if let Some(value) = required(value, out, row, field) {
        if value != &expected {
            issue(out, row, field, IssueKind::UnsupportedOriginalProfile);
        }
    }
}

fn match_claim<T: PartialEq>(
    left: Option<&T>, right: Option<&T>, out: &mut Vec<Issue>, row: Option<usize>, field: &'static str,
) {
    if let (Some(left), Some(right)) = (left, right) {
        if left != right {
            issue(out, row, field, IssueKind::IdentityMismatch);
        }
    }
}

fn check_contract(c: &ContractClaim, out: &mut Vec<Issue>) {
    let fixed = Digest::from_lower_hex(ORIGINAL_FINANCIAL_PROFILE_SHA256)
        .expect("literal financial profile digest is lower hex");
    exact(&c.source_financial_profile, fixed, out, None, "contract.source_financial_profile");
    artifact(&c.objective_manifest, out, None, "contract.objective_manifest");
    exact(&c.symbol, "EUR.USD".to_owned(), out, None, "contract.symbol");
    exact(&c.currency, "USD".to_owned(), out, None, "contract.currency");
    exact(&c.requested_base_quantity, 25_000, out, None, "contract.requested_base_quantity");
    exact(&c.target_scale_usd, 100, out, None, "contract.target_scale_usd");
    exact(&c.representation, Representation::FrozenLayaMaskedMeanL2Normalized768, out, None, "contract.representation");
    exact(&c.head_family, HeadFamily::IndependentLinear768To1WithBiasF32, out, None, "contract.head_family");
    exact(&c.metric, QualityMetric::MeanHuberScaledNetUsdDelta1, out, None, "contract.metric");
    exact(&c.quality_direction, QualityDirection::LowerIsBetter, out, None, "contract.quality_direction");
    exact(&c.outcome, OutcomeDefinition::UndiscountedFlatToFlatNetUsd, out, None, "contract.outcome");
    exact(&c.cost_definition, CostDefinition::ReportedExecutionCommissionsOnly, out, None, "contract.cost_definition");
}

fn check_head(h: &HeadClaim, is_candidate: bool, out: &mut Vec<Issue>) {
    let fields = if is_candidate {
        ["candidate.checkpoint", "candidate.frozen_base", "candidate.feature_producer_profile",
         "candidate.arithmetic_profile", "candidate.family", "candidate.sealed_at_ms", "candidate.seal_receipt"]
    } else {
        ["baseline.checkpoint", "baseline.frozen_base", "baseline.feature_producer_profile",
         "baseline.arithmetic_profile", "baseline.family", "baseline.sealed_at_ms", "baseline.seal_receipt"]
    };
    artifact(&h.checkpoint, out, None, fields[0]);
    artifact(&h.frozen_base, out, None, fields[1]);
    artifact(&h.feature_producer_profile, out, None, fields[2]);
    artifact(&h.arithmetic_profile, out, None, fields[3]);
    exact(&h.family, HeadFamily::IndependentLinear768To1WithBiasF32, out, None, fields[4]);
    required(&h.sealed_at_ms, out, None, fields[5]);
    artifact(&h.seal_receipt, out, None, fields[6]);
}

fn check_split(s: &SplitClaim, out: &mut Vec<Issue>) {
    artifact(&s.manifest, out, None, "split.manifest");
    artifact(&s.complete_lineage_receipt, out, None, "split.complete_lineage_receipt");
    artifact(&s.independent_label_receipt, out, None, "split.independent_label_receipt");
    required(&s.registered_at_ms, out, None, "split.registered_at_ms");
    required(&s.first_input_ms, out, None, "split.first_input_ms");
    required(&s.last_input_ms, out, None, "split.last_input_ms");
    required(&s.label_deadline_ms, out, None, "split.label_deadline_ms");
    if let (Some(r), Some(a), Some(b), Some(c)) =
        (s.registered_at_ms, s.first_input_ms, s.last_input_ms, s.label_deadline_ms)
    {
        if !(r < a && a <= b && b <= c) {
            issue(out, None, "split.window_order", IssueKind::TemporalOrder);
        }
    }
    for (name, values) in [
        ("split.training_episode_ids", &s.training_episode_ids),
        ("split.selection_episode_ids", &s.selection_episode_ids),
    ] {
        if values.iter().copied().collect::<BTreeSet<_>>().len() != values.len() {
            issue(out, None, name, IssueKind::DuplicateIdentity);
        }
    }
}

fn check_times(t: &EventTimeClaim, index: usize, split: Option<&SplitClaim>, out: &mut Vec<Issue>) {
    let row = Some(index);
    if let Some(basis) = required(&t.basis, out, row, "episode.event_times.basis") {
        if *basis != TimeBasis::SourceBoundEventUnixMilliseconds {
            issue(out, row, "episode.event_times.basis", IssueKind::SnapshotIsNotEventTime);
        }
    }
    artifact(&t.source_artifact, out, row, "episode.event_times.source_artifact");
    for (value, field) in [
        (&t.input_available_ms, "episode.event_times.input_available_ms"),
        (&t.decision_ms, "episode.event_times.decision_ms"),
        (&t.first_open_fill_ms, "episode.event_times.first_open_fill_ms"),
        (&t.final_close_fill_ms, "episode.event_times.final_close_fill_ms"),
        (&t.label_available_ms, "episode.event_times.label_available_ms"),
    ] {
        required(value, out, row, field);
    }
    if let (Some(a), Some(b), Some(c), Some(d), Some(e)) =
        (t.input_available_ms, t.decision_ms, t.first_open_fill_ms, t.final_close_fill_ms, t.label_available_ms)
    {
        if !(a <= b && b <= c && c <= d && d <= e) {
            issue(out, row, "episode.event_times.order", IssueKind::TemporalOrder);
        }
        if let Some(s) = split {
            if let (Some(lo), Some(hi), Some(deadline)) = (s.first_input_ms, s.last_input_ms, s.label_deadline_ms) {
                if !(lo <= a && a <= hi && e <= deadline) {
                    issue(out, row, "episode.event_times.evaluation_window", IssueKind::TemporalOrder);
                }
            }
        }
    }
}

fn check_episode(e: &EpisodeClaim, index: usize, split: Option<&SplitClaim>, out: &mut Vec<Issue>) {
    let row = Some(index);
    for (value, name) in [
        (&e.row_id, "episode.row_id"), (&e.episode_id, "episode.episode_id"),
        (&e.reward_id, "episode.reward_id"), (&e.input_id, "episode.input_id"),
        (&e.forecast_id, "episode.forecast_id"), (&e.feature_text_sha256, "episode.feature_text_sha256"),
    ] {
        required(value, out, row, name);
    }
    exact(&e.symbol, "EUR.USD".to_owned(), out, row, "episode.symbol");
    exact(&e.currency, "USD".to_owned(), out, row, "episode.currency");
    exact(&e.requested_base_quantity, 25_000, out, row, "episode.requested_base_quantity");
    opaque(&e.request_id, out, row, "episode.request_id");
    opaque(&e.behavior_model_id, out, row, "episode.behavior_model_id");
    for (value, name) in [
        (&e.complete_behavior_model, "episode.complete_behavior_model"),
        (&e.behavior_policy_profile, "episode.behavior_policy_profile"),
        (&e.producer_manifest, "episode.producer_manifest"),
        (&e.original_request, "episode.original_request"),
        (&e.original_forecast, "episode.original_forecast"),
        (&e.original_reward, "episode.original_reward"),
        (&e.action_evidence, "episode.action_evidence"),
    ] {
        artifact(value, out, row, name);
    }
    required(&e.selected_action, out, row, "episode.selected_action");
    if let Some(t) = required(&e.event_times, out, row, "episode.event_times") {
        check_times(t, index, split, out);
    }
    if let (Some(id), Some(s)) = (e.episode_id, split) {
        if s.training_episode_ids.contains(&id) || s.selection_episode_ids.contains(&id) {
            issue(out, row, "episode.episode_id", IssueKind::TrainOrSelectionOverlap);
        }
    }
}

fn check_predictions(p: &PredictionBatchClaim, r: &EvaluationRequest, out: &mut Vec<Issue>) {
    let n = r.episodes.len();
    for (value, field) in [
        (&p.candidate_head, "predictions.candidate_head"),
        (&p.baseline_head, "predictions.baseline_head"),
        (&p.feature_producer_profile, "predictions.feature_producer_profile"),
        (&p.arithmetic_profile, "predictions.arithmetic_profile"),
    ] {
        required(value, out, None, field);
    }
    if let Some(h) = &r.candidate {
        match_claim(p.candidate_head.as_ref(), h.checkpoint.as_ref().map(|a| &a.sha256), out, None, "predictions.candidate_head");
        match_claim(p.feature_producer_profile.as_ref(), h.feature_producer_profile.as_ref().map(|a| &a.sha256), out, None, "predictions.feature_producer_profile");
        match_claim(p.arithmetic_profile.as_ref(), h.arithmetic_profile.as_ref().map(|a| &a.sha256), out, None, "predictions.arithmetic_profile");
    }
    if let Some(h) = &r.baseline {
        match_claim(p.baseline_head.as_ref(), h.checkpoint.as_ref().map(|a| &a.sha256), out, None, "predictions.baseline_head");
    }
    if p.ordered_row_ids.len() != n {
        issue(out, None, "predictions.ordered_row_ids", IssueKind::ShapeMismatch);
    }
    if p.ordered_input_ids.len() != n {
        issue(out, None, "predictions.ordered_input_ids", IssueKind::ShapeMismatch);
    }
    for (i, e) in r.episodes.iter().enumerate() {
        match_claim(p.ordered_row_ids.get(i), e.row_id.as_ref(), out, Some(i), "predictions.ordered_row_ids");
        match_claim(p.ordered_input_ids.get(i), e.input_id.as_ref(), out, Some(i), "predictions.ordered_input_ids");
    }
    for (value, expected_bytes, name) in [
        (&p.features_f32le_n_by_768, n as u64 * 768 * 4, "predictions.features_f32le_n_by_768"),
        (&p.candidate_predictions_f32le, n as u64 * 4, "predictions.candidate_predictions_f32le"),
        (&p.baseline_predictions_f32le, n as u64 * 4, "predictions.baseline_predictions_f32le"),
        (&p.labels_f32le, n as u64 * 4, "predictions.labels_f32le"),
    ] {
        if let Some(a) = artifact(value, out, None, name) {
            if a.byte_length != expected_bytes {
                issue(out, None, name, IssueKind::ShapeMismatch);
            }
        }
    }
    artifact(&p.independent_replay_receipt, out, None, "predictions.independent_replay_receipt");
}

fn check_policy(p: &PolicyClaim, out: &mut Vec<Issue>) {
    for (value, name) in [
        (&p.candidate_decision_rule, "policy.candidate_decision_rule"),
        (&p.baseline_decision_rule, "policy.baseline_decision_rule"),
        (&p.action_mapping_receipt, "policy.action_mapping_receipt"),
        (&p.continuation_cost_reset_definition, "policy.continuation_cost_reset_definition"),
    ] {
        artifact(value, out, None, name);
    }
    if let Some(claim) = required(&p.identification, out, None, "policy.identification") {
        let receipts: Vec<(&ArtifactClaim, &'static str)> = match claim {
            IdentificationClaim::UnverifiedEconomicLawReceipt(a) => vec![(a, "policy.identification.law_receipt")],
            IdentificationClaim::UnverifiedLoggedPolicyReceipts { logging_policy, action_probabilities, overlap_and_identification } => vec![
                (logging_policy, "policy.identification.logging_policy"),
                (action_probabilities, "policy.identification.action_probabilities"),
                (overlap_and_identification, "policy.identification.overlap_and_identification"),
            ],
        };
        for (a, field) in receipts {
            if a.byte_length == 0 {
                issue(out, None, field, IssueKind::EmptyArtifact);
            }
        }
    }
}

/// Bounded metadata-only inspection. The function deliberately has no filesystem,
/// network, process, model, native NDU, serialization, or arithmetic scoring access.
pub fn audit_claimed_bindings(r: &EvaluationRequest) -> BindingReport {
    let mut report = BindingReport {
        issues: Vec::new(),
        pending: vec![
            PendingProof::ReadAndHashAllOriginalArtifacts,
            PendingProof::VerifyRequestForecastBehaviorLineage,
            PendingProof::VerifyFrozenFeatureProducerAndStoredFeatures,
            PendingProof::VerifyEventTimesFromOriginalSources,
            PendingProof::VerifyCompleteTrainSelectionAndLabelIndependence,
            PendingProof::IndependentlyReplayBothHeadsUnderPinnedArithmetic,
            PendingProof::RecomputePredeclaredPairedMetricFromStoredWords,
        ],
    };
    if r.intent == Intent::PolicyValue {
        report.pending.extend([
            PendingProof::VerifyDecisionRuleAndActionMapping,
            PendingProof::VerifyEconomicLawOrCausalIdentificationAndOverlap,
            PendingProof::VerifyContinuationCostResetAndNumericConversion,
        ]);
    }
    let out = &mut report.issues;
    if r.episodes.is_empty() || r.episodes.len() > MAX_ROWS {
        issue(out, None, "episodes", IssueKind::CapacityExceeded);
        return report;
    }
    if let Some(s) = &r.split {
        if s.training_episode_ids.len() > MAX_LINEAGE_IDS || s.selection_episode_ids.len() > MAX_LINEAGE_IDS {
            issue(out, None, "split.lineage_ids", IssueKind::CapacityExceeded);
            return report;
        }
    }
    if let Some(c) = required(&r.contract, out, None, "contract") {
        check_contract(c, out);
    }
    if let Some(h) = required(&r.candidate, out, None, "candidate") {
        check_head(h, true, out);
    }
    if let Some(h) = required(&r.baseline, out, None, "baseline") {
        check_head(h, false, out);
    }
    if let (Some(a), Some(b)) = (&r.candidate, &r.baseline) {
        match_claim(a.frozen_base.as_ref(), b.frozen_base.as_ref(), out, None, "candidate_baseline.frozen_base");
        match_claim(a.feature_producer_profile.as_ref(), b.feature_producer_profile.as_ref(), out, None, "candidate_baseline.feature_producer_profile");
        match_claim(a.arithmetic_profile.as_ref(), b.arithmetic_profile.as_ref(), out, None, "candidate_baseline.arithmetic_profile");
    }
    if let Some(s) = required(&r.split, out, None, "split") {
        check_split(s, out);
        for (h, field) in [(&r.candidate, "candidate.prospective_seal_order"), (&r.baseline, "baseline.prospective_seal_order")] {
            if let (Some(h), Some(reg), Some(start)) = (h, s.registered_at_ms, s.first_input_ms) {
                if let Some(seal) = h.sealed_at_ms {
                    if !(reg <= seal && seal < start) {
                        issue(out, None, field, IssueKind::TemporalOrder);
                    }
                }
            }
        }
    }
    let mut row_ids = BTreeSet::new();
    let mut episode_ids = BTreeSet::new();
    let mut reward_ids = BTreeSet::new();
    for (i, e) in r.episodes.iter().enumerate() {
        check_episode(e, i, r.split.as_ref(), out);
        for (value, seen, field) in [
            (e.row_id, &mut row_ids, "episode.row_id"),
            (e.episode_id, &mut episode_ids, "episode.episode_id"),
            (e.reward_id, &mut reward_ids, "episode.reward_id"),
        ] {
            if let Some(value) = value {
                if !seen.insert(value) {
                    issue(out, Some(i), field, IssueKind::DuplicateIdentity);
                }
            }
        }
        if i > 0 {
            let first = &r.episodes[0];
            match_claim(e.behavior_model_id.as_ref(), first.behavior_model_id.as_ref(), out, Some(i), "episode.single_behavior_model_id");
            match_claim(e.complete_behavior_model.as_ref(), first.complete_behavior_model.as_ref(), out, Some(i), "episode.single_behavior_checkpoint");
            match_claim(e.behavior_policy_profile.as_ref(), first.behavior_policy_profile.as_ref(), out, Some(i), "episode.single_behavior_policy_profile");
            match_claim(e.producer_manifest.as_ref(), first.producer_manifest.as_ref(), out, Some(i), "episode.single_producer_manifest");
        }
    }
    match required(&r.evidence, out, None, "evidence") {
        Some(EvaluationEvidenceClaim::RecordedRewardsOnly { .. }) => {
            issue(out, None, "evidence", IssueKind::WrongEvidenceKind);
        }
        Some(EvaluationEvidenceClaim::IndependentHeadPredictions(p)) => check_predictions(p, r, out),
        None => {}
    }
    if r.intent == Intent::PolicyValue {
        if let Some(p) = required(&r.policy, out, None, "policy") {
            check_policy(p, out);
        }
    }
    report
}

#[cfg(test)]
mod tests;
