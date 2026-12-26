//! Opt-in, serial credit for one binary question over a committed Sparse/MEM read.
//! This value belongs to the host. It is not a journal, an outcome authenticator,
//! a new policy grant, or a way to commit a Cell. The host must retain the
//! original evidence and obtain an independent outcome before settling.
use crate::AgentdCommittedSparseMemFeaturesV1;
use crate::AgentdIntelligenceProductOutcomeV1;
use crate::AgentdPreparedCellRunV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "intelligence_forecast_checkpoint.rs"]
mod checkpoint;
#[path = "intelligence_forecast_owner.rs"]
mod owner;
pub use owner::AgentdForecastBindingV1;
pub use owner::AgentdForecastOwnerV1;
pub use owner::AgentdForecastReadIntentV1;
pub use owner::AgentdForecastStorageErrorV1;

const UNIT: u64 = 1 << 22;
const SCALE: u64 = 1 << 52;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdForecastErrorV1 {
    Domain,
    Pending,
    Stale,
    Binding,
    Numerical,
}

use AgentdForecastErrorV1 as Error;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdForecastOutcomeV1 {
    Negative,
    Positive,
}

impl AgentdForecastOutcomeV1 {
    fn target(self) -> u64 {
        match self {
            Self::Negative => 0,
            Self::Positive => UNIT,
        }
    }
}

/// A reference model for verifying the native integer readout and update.
/// Implementations must return only arithmetic on these arguments. No
/// capability to write a host record is conveyed by either method.
pub trait AgentdForecastKernelV1 {
    fn predict_q22(&mut self, loss_q44: [u64; 9], scores_q22: [u64; 9]) -> Result<u64, Error>;
    fn update_q44(
        &mut self,
        loss_q44: [u64; 9],
        scores_q22: [u64; 9],
        outcome: AgentdForecastOutcomeV1,
    ) -> Result<[u64; 9], Error>;
}

/// Arithmetic checked independently with 128-bit products. The host checks
/// every scalar input before invoking this evaluator.
fn reference(loss: [u64; 9], scores: [u64; 9]) -> u64 {
    let multiply = |a: u64, b: u64| {
        ((u128::from(a) * u128::from(b) + u128::from(SCALE / 2)) / u128::from(SCALE)) as u64
    };
    let minimum = loss.into_iter().min().unwrap_or_default();
    let (mut sum, mut mass) = (0, 0);
    for (old, p) in loss.into_iter().zip(scores) {
        let mut weight = SCALE;
        for k in (1..=8).rev() {
            weight = SCALE - (multiply(old - minimum, weight) + k / 2) / k;
        }
        for _ in 0..7 {
            weight = multiply(weight, weight);
        }
        let small = (weight + (1 << 14)) >> 15;
        sum += small * p;
        mass += small;
    }
    (sum + mass / 2) / mass
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AgentdSparseMemForecastV1 {
    parent: Digest32,
    model: Digest32,
    lineage: Digest32,
    state: Digest32,
    features: Digest32,
    request: Digest32,
    anchor: u64,
    scores: [u64; 9],
    q22: u64,
}

impl AgentdSparseMemForecastV1 {
    pub fn model_digest(&self) -> Digest32 {
        self.model
    }

    pub fn confidence_q32(&self) -> u64 {
        self.q22 << 10
    }

    pub fn identity_digest(&self) -> Digest32 {
        let mut b = b"hepta.agentd.sparse-mem.forecast.v1\0".to_vec();
        for digest in [self.model, self.state, self.features, self.request] {
            b.extend_from_slice(digest.as_array());
        }
        b.extend_from_slice(&self.anchor.to_be_bytes());
        for x in self.scores.into_iter().chain([self.q22]) {
            b.extend_from_slice(&x.to_be_bytes());
        }
        Digest32::of_bytes(&b)
    }
}

/// The feedback owner binds one independently observed binary fact to the
/// original prediction. The bit concerns the positive question, regardless
/// of which action was selected. A missing result must remain pending.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AgentdForecastFeedbackV1 {
    pub prediction_digest: Digest32,
    pub evidence_digest: Digest32,
    pub outcome: AgentdForecastOutcomeV1,
}

#[derive(Debug, Eq, PartialEq)]
pub struct AgentdForecastHistoryV1 {
    positive: StableId,
    negative: StableId,
    head: Digest32,
    prior: Option<(Digest32, u64, AgentdForecastFeedbackV1)>,
    pending: Option<(AgentdSparseMemForecastV1, Digest32)>,
    loss: [u64; 9],
}

impl AgentdForecastHistoryV1 {
    pub fn new(positive: StableId, negative: StableId) -> Result<Self, Error> {
        if positive == negative {
            return Err(Error::Domain);
        }
        let head = Self::pair_digest(&positive, &negative);
        Ok(Self {
            positive,
            negative,
            head,
            prior: None,
            pending: None,
            loss: [0; 9],
        })
    }

    fn pair_digest(positive: &StableId, negative: &StableId) -> Digest32 {
        let mut b = b"hepta.agentd.sparse-mem.binary.v1\0".to_vec();
        for id in [positive, negative] {
            b.extend_from_slice(Digest32::of_bytes(id.as_str().as_bytes()).as_array());
        }
        Digest32::of_bytes(&b)
    }

    fn feedback_head(feedback: AgentdForecastFeedbackV1, loss: [u64; 9]) -> Digest32 {
        let mut b = b"hepta.agentd.sparse-mem.feedback.v1\0".to_vec();
        b.extend_from_slice(feedback.prediction_digest.as_array());
        b.extend_from_slice(feedback.evidence_digest.as_array());
        b.extend_from_slice(&feedback.outcome.target().to_be_bytes());
        for v in loss {
            b.extend_from_slice(&v.to_be_bytes());
        }
        Digest32::of_bytes(&b)
    }

    pub fn head(&self) -> Digest32 {
        self.head
    }

    pub fn pending(&self) -> Option<AgentdSparseMemForecastV1> {
        self.pending.map(|v| v.0)
    }

    /// Evaluation receipt selected when the outstanding prediction was recorded.
    pub fn pending_receipt(&self) -> Option<Digest32> {
        self.pending.map(|v| v.1)
    }

    /// Read only the immutable witness in the existing scorer callback. This
    /// does not install anything. Subsequent currentness checks can still fail.
    pub fn preview(
        &self,
        features: &AgentdCommittedSparseMemFeaturesV1,
        template: &CalibratedDecisionRequestV1,
        kernel: &mut impl AgentdForecastKernelV1,
    ) -> Result<AgentdSparseMemForecastV1, Error> {
        if self.pending.is_some() {
            return Err(Error::Pending);
        }
        let request = codex_hepta_intuition::canonical_calibrated_request_digest_v1(template)
            .map_err(|_| Error::Domain)?;
        if request != features.template_digest {
            return Err(Error::Binding);
        }
        let pair = features.readset();
        let sparse = &pair.sparse.partition_snapshot;
        let mem = &pair.mem.partition_snapshot;
        let mut b = b"hepta.agentd.sparse-mem.readout.v1\0".to_vec();
        for key in [
            pair.journal_header_digest,
            sparse.scope.digest(),
            mem.scope.digest(),
            sparse.definition_digest,
            mem.definition_digest,
            template.objective_digest,
            template.objective_class_digest,
            template.policy_digest,
            canonical_candidate_identity_digest_v2(&template.candidates)
                .map_err(|_| Error::Domain)?,
        ] {
            b.extend_from_slice(key.as_array());
        }
        for epoch in [
            sparse.writer_epoch,
            mem.writer_epoch,
            template.policy_generation,
        ] {
            b.extend_from_slice(&epoch.to_be_bytes());
        }
        let lineage = Digest32::of_bytes(&b);
        let anchor = pair.shared_frame_anchor.sequence;
        if let Some((previous, sequence, _)) = self.prior
            && (previous != lineage || sequence >= anchor)
        {
            return Err(Error::Stale);
        }
        for id in [&self.positive, &self.negative] {
            if !template.candidates.iter().any(|c| &c.candidate_id == id) {
                return Err(Error::Domain);
            }
        }
        let activation = pair.sparse.activation_q24().ok_or(Error::Domain)?;
        let [first, latest] = mem.checkpoint.registers().map_err(|_| Error::Domain)?;
        if !first.present || !latest.present {
            return Err(Error::Domain);
        }
        let s = *activation.first().ok_or(Error::Domain)?;
        let f = i64::from(first.value_q24);
        let l = i64::from(latest.value_q24);
        if [s, f, l].into_iter().any(|v| !(0..=1 << 24).contains(&v)) {
            return Err(Error::Domain);
        }
        // Nine explicit hypotheses. Each is rounded once from the Q24 data.
        let scores = [
            (s + 2) / 4,
            (f + 2) / 4,
            (l + 2) / 4,
            (s + f + 4) / 8,
            (s + l + 4) / 8,
            (f + l + 4) / 8,
            (s + f + l + 6) / 12,
            (s.min(f).min(l) + 2) / 4,
            (s.max(f).max(l) + 2) / 4,
        ]
        .map(|v| v as u64);
        let q22 = kernel.predict_q22(self.loss, scores)?;
        if q22 != reference(self.loss, scores) {
            return Err(Error::Numerical);
        }
        b.extend_from_slice(self.head.as_array());
        for value in self.loss {
            b.extend_from_slice(&value.to_be_bytes());
        }
        Ok(AgentdSparseMemForecastV1 {
            parent: self.head,
            model: Digest32::of_bytes(&b),
            lineage,
            state: features.state_digest(),
            features: features.feature_snapshot_digest(),
            request,
            anchor,
            scores,
            q22,
        })
    }

    /// Accept only the actual post-selection result for this exact preview.
    /// Preparation is not execution. This does not validate an external effect.
    pub fn record(
        &mut self,
        proposal: AgentdSparseMemForecastV1,
        prepared: &AgentdPreparedCellRunV1,
    ) -> Result<(), Error> {
        if proposal.parent != self.head {
            return Err(Error::Stale);
        }
        if self.pending().is_some_and(|p| p != proposal) {
            return Err(Error::Pending);
        }
        let policy = prepared.policy();
        let product = &policy.product;
        let confidence = proposal.confidence_q32();
        let AgentdIntelligenceProductOutcomeV1::Ready(ready) = prepared.outcome() else {
            return Err(Error::Binding);
        };
        if product.scoring.feature_snapshot_digest != proposal.features
            || policy.request.state_digest != proposal.state
            || product.scoring.model_artifact_digest != proposal.model
            || product.profile.scorer.model_digest != proposal.model
            || ready.envelope.evaluation_receipt_digest.is_zero()
        {
            return Err(Error::Binding);
        }
        for (id, expected) in [
            (&self.positive, confidence),
            (&self.negative, (1_u64 << 32) - confidence),
        ] {
            let actual = policy
                .request
                .candidates
                .iter()
                .find(|c| &c.candidate_id == id)
                .ok_or(Error::Binding)?;
            if actual.calibrated_confidence.raw() != expected {
                return Err(Error::Binding);
            }
        }
        let receipt = ready.envelope.evaluation_receipt_digest;
        if self.pending_receipt().is_some_and(|old| old != receipt) {
            return Err(Error::Binding);
        }
        self.pending = Some((proposal, receipt));
        Ok(())
    }

    /// Single outstanding question. Only the latest exact duplicate is
    /// replayable. Retain the original state on all rejected updates.
    pub fn settle(
        &mut self,
        feedback: AgentdForecastFeedbackV1,
        kernel: &mut impl AgentdForecastKernelV1,
    ) -> Result<Digest32, Error> {
        if feedback.evidence_digest.is_zero() {
            return Err(Error::Binding);
        }
        if let Some((_, _, last)) = self.prior {
            if last == feedback {
                return Ok(self.head);
            }
            if last.prediction_digest == feedback.prediction_digest
                || last.evidence_digest == feedback.evidence_digest
            {
                return Err(Error::Binding);
            }
        }
        let pending = self.pending().ok_or(Error::Stale)?;
        if pending.identity_digest() != feedback.prediction_digest {
            return Err(Error::Binding);
        }
        let target = feedback.outcome.target();
        let updated = kernel.update_q44(self.loss, pending.scores, feedback.outcome)?;
        for ((old, p), value) in self.loss.into_iter().zip(pending.scores).zip(updated) {
            if value != (15 * old + 8) / 16 + p.abs_diff(target).pow(2) {
                return Err(Error::Numerical);
            }
        }
        self.head = Self::feedback_head(feedback, updated);
        self.loss = updated;
        self.pending = None;
        self.prior = Some((pending.lineage, pending.anchor, feedback));
        Ok(self.head)
    }
}
