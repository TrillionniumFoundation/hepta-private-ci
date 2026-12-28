//! Bounded, versioned checkpoint of one binary forecast history. The owner
//! persists its identity separately with the same committed generation as
//! the corresponding host events. Restoring does not run or authorize a tool.
use super::AgentdForecastFeedbackV1 as Feedback;
use super::AgentdForecastHistoryV1 as History;
use super::AgentdForecastOutcomeV1 as Outcome;
use super::AgentdSparseMemForecastV1 as Forecast;
use super::Digest32;
use super::Error;
use super::StableId;
use super::UNIT;
use super::reference;

const MAGIC: &[u8; 8] = b"HEPF0001";
const BASE: usize = MAGIC.len() + 32 + 32 + 9 * 8 + 2;
const PRIOR: usize = 32 + 8 + 32 + 32 + 1;
const PENDING: usize = 6 * 32 + 8 + 9 * 8;

struct Cursor<'a>(&'a [u8]);

impl Cursor<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let (bytes, tail) = self.0.split_first_chunk::<N>().ok_or(Error::Binding)?;
        self.0 = tail;
        Ok(*bytes)
    }

    fn digest(&mut self) -> Result<Digest32, Error> {
        Ok(Digest32::from_array(self.take()?))
    }

    fn word(&mut self) -> Result<u64, Error> {
        Ok(u64::from_be_bytes(self.take()?))
    }

    fn words(&mut self, maximum: u64) -> Result<[u64; 9], Error> {
        let mut values = [0; 9];
        for value in &mut values {
            *value = self.word()?;
            if *value > maximum {
                return Err(Error::Numerical);
            }
        }
        Ok(values)
    }

    fn bit(&mut self) -> Result<bool, Error> {
        match self.take()? {
            [0] => Ok(false),
            [1] => Ok(true),
            _ => Err(Error::Binding),
        }
    }
}

impl History {
    /// Canonical state bytes. Store Digest32::of_bytes of the entire result in
    /// the external current-generation record. The loss head alone is shared
    /// between the pre-record and post-record states of a pending forecast.
    pub fn checkpoint_bytes(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(BASE + PRIOR + PENDING);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(Self::pair_digest(&self.positive, &self.negative).as_array());
        bytes.extend_from_slice(self.head.as_array());
        for loss in self.loss {
            bytes.extend_from_slice(&loss.to_be_bytes());
        }
        bytes.push(u8::from(self.prior.is_some()));
        if let Some((lineage, sequence, last)) = self.prior {
            bytes.extend_from_slice(lineage.as_array());
            bytes.extend_from_slice(&sequence.to_be_bytes());
            bytes.extend_from_slice(last.prediction_digest.as_array());
            bytes.extend_from_slice(last.evidence_digest.as_array());
            bytes.push(u8::from(last.outcome == Outcome::Positive));
        }
        bytes.push(u8::from(self.pending.is_some()));
        if let Some((p, receipt)) = self.pending {
            for v in [p.model, p.lineage, p.state, p.features, p.request, receipt] {
                bytes.extend_from_slice(v.as_array());
            }
            bytes.extend_from_slice(&p.anchor.to_be_bytes());
            for score in p.scores {
                bytes.extend_from_slice(&score.to_be_bytes());
            }
        }
        bytes
    }

    /// The expected digest must come from a committed owner witness. A digest
    /// recomputed from the supplied bytes cannot establish freshness or origin.
    /// Matching a previous settlement after restore never calls the kernel.
    pub fn from_checkpoint(
        positive: StableId,
        negative: StableId,
        expected: Digest32,
        bytes: &[u8],
    ) -> Result<Self, Error> {
        if !(BASE..=BASE + PRIOR + PENDING).contains(&bytes.len())
            || expected.is_zero()
            || Digest32::of_bytes(bytes) != expected
        {
            return Err(Error::Binding);
        }
        let mut reader = Cursor(bytes);
        let mut history = Self::new(positive, negative)?;
        if &reader.take::<8>()? != MAGIC || reader.digest()? != history.head {
            return Err(Error::Binding);
        }
        let head = reader.digest()?;
        // With L0=0 and L' = round(15 L / 16) + error^2 the closed
        // interval [0,16*UNIT^2] is invariant, including both endpoints.
        history.loss = reader.words(16 * UNIT * UNIT)?;
        if reader.bit()? {
            let lineage = reader.digest()?;
            let sequence = reader.word()?;
            let last = Feedback {
                prediction_digest: reader.digest()?,
                evidence_digest: reader.digest()?,
                outcome: if reader.bit()? {
                    Outcome::Positive
                } else {
                    Outcome::Negative
                },
            };
            if last.evidence_digest.is_zero() || Self::feedback_head(last, history.loss) != head {
                return Err(Error::Binding);
            }
            history.head = head;
            history.prior = Some((lineage, sequence, last));
        } else if head != history.head || history.loss != [0; 9] {
            return Err(Error::Binding);
        }
        if reader.bit()? {
            let model = reader.digest()?;
            let lineage = reader.digest()?;
            let state = reader.digest()?;
            let features = reader.digest()?;
            let request = reader.digest()?;
            let receipt = reader.digest()?;
            let anchor = reader.word()?;
            let scores = reader.words(UNIT)?;
            if receipt.is_zero()
                || history
                    .prior
                    .is_some_and(|(old, seq, _)| old != lineage || seq >= anchor)
            {
                return Err(Error::Binding);
            }
            let forecast = Forecast {
                parent: head,
                model,
                lineage,
                state,
                features,
                request,
                anchor,
                scores,
                q22: reference(history.loss, scores),
            };
            history.pending = Some((forecast, receipt));
        }
        if !reader.0.is_empty() {
            return Err(Error::Binding);
        }
        Ok(history)
    }
}
