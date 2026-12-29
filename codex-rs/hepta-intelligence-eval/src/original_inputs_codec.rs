//! Bounded owner-local encoding of the complete original provider response.
//!
//! Vector order and fields ignored by today's estimator are retained. This
//! codec neither authenticates provenance nor grants another provider call.
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::ClusterAssignment;
use crate::HeldOutTarget;
use crate::OpeAction;
use crate::OpeRow;
use crate::OutcomeTrainingSample;
use crate::TemporalComparisonInputsV1;

pub(crate) const MAX_INPUT_BYTES: usize = 32 * 1024 * 1024;
const MAX_TRAINING: usize = 100_000;
const MAX_ROWS: usize = 16_384;
const MAX_ACTIONS: usize = 128;
const MAX_ACTION_CELLS: usize = 262_144;
const MAX_IDS: usize = 100_000;
const INPUT_MAGIC: &[u8; 8] = b"HPINPUT1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum CodecError {
    Limit,
    Malformed,
}

struct Encoder {
    bytes: Vec<u8>,
    actions_left: usize,
}

impl Encoder {
    fn put(&mut self, value: &[u8]) -> Result<(), CodecError> {
        if value.len() > MAX_INPUT_BYTES.saturating_sub(self.bytes.len()) {
            return Err(CodecError::Limit);
        }
        self.bytes.extend_from_slice(value);
        Ok(())
    }

    fn count(&mut self, count: usize, maximum: usize) -> Result<(), CodecError> {
        if count > maximum {
            return Err(CodecError::Limit);
        }
        self.put(
            &u32::try_from(count)
                .map_err(|_| CodecError::Limit)?
                .to_be_bytes(),
        )
    }

    fn id(&mut self, value: &StableId) -> Result<(), CodecError> {
        let bytes = value.as_str().as_bytes();
        self.put(&(bytes.len() as u16).to_be_bytes())?;
        self.put(bytes)
    }

    fn actions(&mut self, count: usize) -> Result<(), CodecError> {
        self.actions_left = self
            .actions_left
            .checked_sub(count)
            .ok_or(CodecError::Limit)?;
        self.count(count, MAX_ACTIONS)
    }

    fn rows(&mut self, rows: &[OpeRow]) -> Result<(), CodecError> {
        self.count(rows.len(), MAX_ROWS)?;
        self.actions_left = MAX_ACTION_CELLS;
        for row in rows {
            self.id(&row.decision_id)?;
            self.id(&row.chosen_action)?;
            self.put(&[u8::from(row.complete_candidates)])?;
            self.actions(row.actions.len())?;
            for action in &row.actions {
                self.id(&action.action_id)?;
                self.put(&action.behavior_probability.raw().to_be_bytes())?;
                self.put(&action.evaluation_probability.raw().to_be_bytes())?;
                self.put(&action.predicted_outcome.raw().to_be_bytes())?;
            }
            match row.finalized_outcome {
                None => self.put(&[0])?,
                Some(outcome) => {
                    self.put(&[1])?;
                    self.put(&outcome.raw().to_be_bytes())?;
                }
            }
            self.put(&row.outcome_observed_at.to_be_bytes())?;
            self.put(row.outcome_evidence.as_array())?;
            self.put(row.outcome_model_evidence.as_array())?;
        }
        Ok(())
    }
}

pub(crate) fn encode(inputs: &TemporalComparisonInputsV1) -> Result<Vec<u8>, CodecError> {
    let mut out = Encoder {
        bytes: Vec::new(),
        actions_left: MAX_ACTION_CELLS,
    };
    out.put(INPUT_MAGIC)?;
    out.count(inputs.training.len(), MAX_TRAINING)?;
    for row in &inputs.training {
        for id in [
            &row.decision_id,
            &row.principal_lineage,
            &row.episode_lineage,
            &row.window_id,
            &row.action_id,
        ] {
            out.id(id)?;
        }
        out.put(&row.outcome.raw().to_be_bytes())?;
        out.put(&row.observed_at.to_be_bytes())?;
        out.put(row.evidence_digest.as_array())?;
    }
    out.count(inputs.targets.len(), MAX_ROWS)?;
    for target in &inputs.targets {
        for id in [
            &target.decision_id,
            &target.principal_lineage,
            &target.episode_lineage,
            &target.window_id,
        ] {
            out.id(id)?;
        }
        out.put(&target.decision_at.to_be_bytes())?;
        out.actions(target.actions.len())?;
        for action in &target.actions {
            out.id(action)?;
        }
    }
    out.rows(&inputs.candidate_observations)?;
    out.rows(&inputs.baseline_observations)?;
    out.count(inputs.assignments.len(), MAX_ROWS)?;
    for row in &inputs.assignments {
        out.id(&row.decision_id)?;
        out.id(&row.cluster_id)?;
    }
    for ids in [&inputs.snapshot_ids, &inputs.future_window_ids] {
        out.count(ids.len(), MAX_IDS)?;
        for id in ids {
            out.id(id)?;
        }
    }
    Ok(out.bytes)
}

struct Decoder<'a> {
    remaining: &'a [u8],
    actions_left: usize,
}

impl<'a> Decoder<'a> {
    fn take(&mut self, size: usize) -> Result<&'a [u8], CodecError> {
        let (head, tail) = self
            .remaining
            .split_at_checked(size)
            .ok_or(CodecError::Malformed)?;
        self.remaining = tail;
        Ok(head)
    }

    fn raw<const N: usize>(&mut self) -> Result<[u8; N], CodecError> {
        self.take(N)?.try_into().map_err(|_| CodecError::Malformed)
    }

    fn count(&mut self, maximum: usize, minimum_bytes: usize) -> Result<usize, CodecError> {
        let count = u32::from_be_bytes(self.raw()?) as usize;
        if count > maximum || count > self.remaining.len() / minimum_bytes {
            return Err(CodecError::Limit);
        }
        Ok(count)
    }

    fn list<T>(
        &mut self,
        maximum: usize,
        minimum_bytes: usize,
        read: fn(&mut Self) -> Result<T, CodecError>,
    ) -> Result<Vec<T>, CodecError> {
        let count = self.count(maximum, minimum_bytes)?;
        (0..count).map(|_| read(self)).collect()
    }

    fn id(&mut self) -> Result<StableId, CodecError> {
        let size = usize::from(u16::from_be_bytes(self.raw()?));
        if !(1..=128).contains(&size) {
            return Err(CodecError::Malformed);
        }
        let text = std::str::from_utf8(self.take(size)?).map_err(|_| CodecError::Malformed)?;
        StableId::new(text).map_err(|_| CodecError::Malformed)
    }

    fn digest(&mut self) -> Result<Digest32, CodecError> {
        Ok(Digest32::from_array(self.raw()?))
    }

    fn fixed(&mut self) -> Result<FixedQ32, CodecError> {
        Ok(FixedQ32::from_raw(i64::from_be_bytes(self.raw()?)))
    }

    fn probability(&mut self) -> Result<ProbabilityQ32, CodecError> {
        ProbabilityQ32::from_raw(u64::from_be_bytes(self.raw()?)).map_err(|_| CodecError::Malformed)
    }

    fn boolean(&mut self) -> Result<bool, CodecError> {
        match self.take(/*size*/ 1)?[0] {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(CodecError::Malformed),
        }
    }

    fn action_list<T>(
        &mut self,
        minimum_bytes: usize,
        read: fn(&mut Self) -> Result<T, CodecError>,
    ) -> Result<Vec<T>, CodecError> {
        let count = self.count(MAX_ACTIONS, minimum_bytes)?;
        self.actions_left = self
            .actions_left
            .checked_sub(count)
            .ok_or(CodecError::Limit)?;
        (0..count).map(|_| read(self)).collect()
    }

    fn training(&mut self) -> Result<OutcomeTrainingSample, CodecError> {
        Ok(OutcomeTrainingSample {
            decision_id: self.id()?,
            principal_lineage: self.id()?,
            episode_lineage: self.id()?,
            window_id: self.id()?,
            action_id: self.id()?,
            outcome: self.fixed()?,
            observed_at: u64::from_be_bytes(self.raw()?),
            evidence_digest: self.digest()?,
        })
    }

    fn target(&mut self) -> Result<HeldOutTarget, CodecError> {
        Ok(HeldOutTarget {
            decision_id: self.id()?,
            principal_lineage: self.id()?,
            episode_lineage: self.id()?,
            window_id: self.id()?,
            decision_at: u64::from_be_bytes(self.raw()?),
            actions: self.action_list(/*minimum_bytes*/ 3, Self::id)?,
        })
    }

    fn action(&mut self) -> Result<OpeAction, CodecError> {
        Ok(OpeAction {
            action_id: self.id()?,
            behavior_probability: self.probability()?,
            evaluation_probability: self.probability()?,
            predicted_outcome: self.fixed()?,
        })
    }

    fn row(&mut self) -> Result<OpeRow, CodecError> {
        Ok(OpeRow {
            decision_id: self.id()?,
            chosen_action: self.id()?,
            complete_candidates: self.boolean()?,
            actions: self.action_list(/*minimum_bytes*/ 27, Self::action)?,
            finalized_outcome: if self.boolean()? {
                Some(self.fixed()?)
            } else {
                None
            },
            outcome_observed_at: u64::from_be_bytes(self.raw()?),
            outcome_evidence: self.digest()?,
            outcome_model_evidence: self.digest()?,
        })
    }

    fn assignment(&mut self) -> Result<ClusterAssignment, CodecError> {
        Ok(ClusterAssignment {
            decision_id: self.id()?,
            cluster_id: self.id()?,
        })
    }
}

pub(crate) fn decode(bytes: &[u8]) -> Result<TemporalComparisonInputsV1, CodecError> {
    if bytes.len() > MAX_INPUT_BYTES {
        return Err(CodecError::Limit);
    }
    let mut input = Decoder {
        remaining: bytes,
        actions_left: MAX_ACTION_CELLS,
    };
    if input.take(INPUT_MAGIC.len())? != INPUT_MAGIC {
        return Err(CodecError::Malformed);
    }
    let training = input.list(MAX_TRAINING, /*minimum_bytes*/ 63, Decoder::training)?;
    let targets = input.list(MAX_ROWS, /*minimum_bytes*/ 24, Decoder::target)?;
    input.actions_left = MAX_ACTION_CELLS;
    let candidate_observations = input.list(MAX_ROWS, /*minimum_bytes*/ 84, Decoder::row)?;
    input.actions_left = MAX_ACTION_CELLS;
    let baseline_observations = input.list(MAX_ROWS, /*minimum_bytes*/ 84, Decoder::row)?;
    let assignments = input.list(MAX_ROWS, /*minimum_bytes*/ 6, Decoder::assignment)?;
    let snapshot_ids = input.list(MAX_IDS, /*minimum_bytes*/ 3, Decoder::id)?;
    let future_window_ids = input.list(MAX_IDS, /*minimum_bytes*/ 3, Decoder::id)?;
    if !input.remaining.is_empty() {
        return Err(CodecError::Malformed);
    }
    Ok(TemporalComparisonInputsV1 {
        training,
        targets,
        candidate_observations,
        baseline_observations,
        assignments,
        snapshot_ids,
        future_window_ids,
    })
}
