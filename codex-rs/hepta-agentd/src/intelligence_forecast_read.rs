//! Optional read-only two-partition protocol. The host owns the query key,
//! admission, response authentication and the independent intent commitment.
//! No file access, external dispatch or automatic retry is performed here.
use super::AgentdForecastOwnerV1 as Owner;
use super::AgentdPreparedCellRunV1;
use super::Digest32;
use super::Error;
use super::Feedback;
use super::Storage;
use crate::AgentdForecastOutcomeV1 as Outcome;
use crate::AgentdIntelligenceProductOutcomeV1;
use codex_hepta_intelligence::AdvisoryDecisionV1;

const LENGTH: usize = 4 + 8 + 1 + 32 * 5 + 8 * 2;

/// The original host must durably retain the exact bytes and independently
/// protect the digest before reading. Never recompute the expected digest
/// from a reply or from an untrusted returned intent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdForecastReadIntentV1 {
    first: Outcome,
    bytes: Vec<u8>,
}

impl AgentdForecastReadIntentV1 {
    pub fn first_partition(&self) -> Outcome {
        self.first
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }
}

fn opposite(side: Outcome) -> Outcome {
    match side {
        Outcome::Negative => Outcome::Positive,
        Outcome::Positive => Outcome::Negative,
    }
}

impl Owner {
    fn bind_read(&self, key: u64, first: Outcome) -> Result<AgentdForecastReadIntentV1, Storage> {
        let anchor = self.anchor()?;
        let history = self.history()?;
        let forecast = history.pending().ok_or(Error::Stale)?;
        let receipt = history.pending_receipt().ok_or(Error::Stale)?;
        let mut bytes = Vec::with_capacity(LENGTH);
        bytes.extend_from_slice(b"HRA2");
        bytes.extend_from_slice(&key.to_be_bytes());
        bytes.push(u8::from(first == Outcome::Positive));
        bytes.extend_from_slice(self.scope.scope_digest.as_array());
        bytes.extend_from_slice(self.scope.objective_digest.as_array());
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&anchor.sequence.to_be_bytes());
        bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
        bytes.extend_from_slice(forecast.identity_digest().as_array());
        bytes.extend_from_slice(receipt.as_array());
        Ok(AgentdForecastReadIntentV1 { first, bytes })
    }

    /// Build a plan for a registered prediction. Recheck the original
    /// preparation and take the selected partition from the actual decision.
    /// The host must associate exactly one key with this pending prediction.
    /// This does not grant read permission or authenticate that association.
    pub fn partition_read_intent(
        &self,
        key: u64,
        prepared: &AgentdPreparedCellRunV1,
    ) -> Result<AgentdForecastReadIntentV1, Storage> {
        let mut history = self.stage()?;
        let pending = history.pending().ok_or(Error::Stale)?;
        if prepared.policy().request.objective_digest != self.scope.objective_digest {
            return Err(Error::Binding.into());
        }
        history.record(pending, prepared)?;
        let AgentdIntelligenceProductOutcomeV1::Ready(ready) = prepared.outcome() else {
            return Err(Error::Binding.into());
        };
        let AdvisoryDecisionV1::Selected { candidate_id, .. } = &ready.envelope.decision.decision
        else {
            return Err(Error::Binding.into());
        };
        let first = if *candidate_id == history.positive {
            Outcome::Positive
        } else if *candidate_id == history.negative {
            Outcome::Negative
        } else {
            return Err(Error::Binding.into());
        };
        self.bind_read(key, first)
    }

    /// Reconcile already retained, authenticated 16-byte records, including
    /// after recovery. The verifier must check the key and partition. It
    /// returns None only for a verified explicit miss, never an I/O error.
    /// A missing suffix reports Pending. Two misses return Ok(None) without
    /// learning. Only Some(feedback) can be presented to settle.
    pub fn verify_partition_read(
        &self,
        expected_intent: Digest32,
        retained: &[u8],
        replies: &[[u8; 16]],
        verify: impl Fn(u64, Outcome, &[u8; 16]) -> Result<Option<Outcome>, Error>,
    ) -> Result<Option<Feedback>, Storage> {
        if retained.len() != LENGTH
            || expected_intent.is_zero()
            || Digest32::of_bytes(retained) != expected_intent
            || replies.len() > 2
        {
            return Err(Error::Binding.into());
        }
        let key = u64::from_be_bytes(retained[4..12].try_into().map_err(|_| Error::Binding)?);
        let first = match retained[12] {
            0 => Outcome::Negative,
            1 => Outcome::Positive,
            _ => return Err(Error::Binding.into()),
        };
        let intent = self.bind_read(key, first)?;
        if intent.as_bytes() != retained {
            return Err(Error::Binding.into());
        }
        let mut transcript = intent.bytes;
        for (i, partition) in [first, opposite(first)].into_iter().enumerate() {
            let response = replies.get(i).ok_or(Error::Pending)?;
            transcript.extend_from_slice(response);
            if let Some(outcome) = verify(key, partition, response)? {
                if outcome != partition || replies.len() != i + 1 {
                    return Err(Error::Binding.into());
                }
                let pending = self.history()?.pending().ok_or(Error::Stale)?;
                return Ok(Some(Feedback {
                    prediction_digest: pending.identity_digest(),
                    evidence_digest: Digest32::of_bytes(&transcript),
                    outcome,
                }));
            }
        }
        Ok(None)
    }
}
