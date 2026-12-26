//! Lossless owner-local input encoding; not source admission or evaluation evidence.
//! V1 preserves vector order, duplicates, pending outcomes and unused predictions.
//! Only the binary grammar and explicit storage limits are checked here.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::ClusterAssignment;
use crate::HeldOutTarget;
use crate::OpeAction;
use crate::OpeRow;
use crate::OutcomeTrainingSample;
use crate::product_retained_v1::TemporalComparisonInputsV1;

const DOMAIN: &[u8] = b"hepta.intelligence-eval.temporal-comparison-inputs.v1\0";
const EMPTY_BYTES: usize = DOMAIN.len() + 7 * 4;

/// Opt-in storage policy; does not alter the original evaluator's defaults.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct InputCodecLimitsV1 {
    pub(crate) training_rows: usize,
    /// Independent limit for targets, each observation arm, and assignments.
    pub(crate) evaluation_rows: usize,
    pub(crate) actions_per_row: usize,
    /// Independent total for targets, candidate actions, and baseline actions.
    pub(crate) action_cells: usize,
    pub(crate) snapshot_ids: usize,
    pub(crate) future_window_ids: usize,
    /// Includes the domain, counts, and every encoded field.
    pub(crate) encoded_bytes: usize,
}

impl InputCodecLimitsV1 {
    /// Maximum encoded size under this policy, including its byte ceiling.
    /// IDs use at most 130 bytes; Q32 values retain their exact 8-byte representation.
    pub(crate) fn maximum_encoded_len(self) -> Result<usize, InputCodecErrorV1> {
        if self.encoded_bytes < EMPTY_BYTES
            || [
                self.training_rows,
                self.evaluation_rows,
                self.actions_per_row,
                self.action_cells,
                self.snapshot_ids,
                self.future_window_ids,
            ]
            .into_iter()
            .any(|count| u32::try_from(count).is_err())
        {
            return Err(InputCodecErrorV1::InvalidLimits);
        }
        let cells = self
            .evaluation_rows
            .saturating_mul(self.actions_per_row)
            .min(self.action_cells);
        let mut bound = EMPTY_BYTES;
        for (count, width) in [
            (self.training_rows, 698),
            (self.evaluation_rows, 1484),
            (cells, 438),
            (self.snapshot_ids, 130),
            (self.future_window_ids, 130),
        ] {
            bound = count
                .checked_mul(width)
                .and_then(|value| bound.checked_add(value))
                .ok_or(InputCodecErrorV1::InvalidLimits)?;
        }
        Ok(bound.min(self.encoded_bytes))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum InputCodecErrorV1 {
    InvalidLimits,
    Capacity,
    Encoding,
    Allocation,
}

impl fmt::Display for InputCodecErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for InputCodecErrorV1 {}

pub(crate) fn encode(
    inputs: &TemporalComparisonInputsV1,
    limits: InputCodecLimitsV1,
) -> Result<Vec<u8>, InputCodecErrorV1> {
    let mut writer = Writer {
        bytes: Vec::new(),
        limit: limits.maximum_encoded_len()?,
    };
    writer.put(DOMAIN)?;
    writer.rows(&inputs.training, limits.training_rows, |writer, row| {
        for id in [
            &row.decision_id,
            &row.principal_lineage,
            &row.episode_lineage,
            &row.window_id,
            &row.action_id,
        ] {
            writer.id(id)?;
        }
        writer.put(&row.outcome.raw().to_be_bytes())?;
        writer.put(&row.observed_at.to_be_bytes())?;
        writer.put(row.evidence_digest.as_array())
    })?;
    let mut remaining = limits.action_cells;
    writer.rows(&inputs.targets, limits.evaluation_rows, |writer, row| {
        for id in [
            &row.decision_id,
            &row.principal_lineage,
            &row.episode_lineage,
            &row.window_id,
        ] {
            writer.id(id)?;
        }
        writer.put(&row.decision_at.to_be_bytes())?;
        writer.rows(
            &row.actions,
            limits.actions_per_row.min(remaining),
            Writer::id,
        )?;
        remaining -= row.actions.len();
        Ok(())
    })?;
    encode_observations(&mut writer, &inputs.candidate_observations, limits)?;
    encode_observations(&mut writer, &inputs.baseline_observations, limits)?;
    writer.rows(
        &inputs.assignments,
        limits.evaluation_rows,
        |writer, row| {
            writer.id(&row.decision_id)?;
            writer.id(&row.cluster_id)
        },
    )?;
    writer.rows(&inputs.snapshot_ids, limits.snapshot_ids, Writer::id)?;
    writer.rows(
        &inputs.future_window_ids,
        limits.future_window_ids,
        Writer::id,
    )?;
    Ok(writer.bytes)
}

fn encode_observations(
    writer: &mut Writer,
    rows: &[OpeRow],
    limits: InputCodecLimitsV1,
) -> Result<(), InputCodecErrorV1> {
    let mut remaining = limits.action_cells;
    writer.rows(rows, limits.evaluation_rows, |writer, row| {
        writer.id(&row.decision_id)?;
        writer.id(&row.chosen_action)?;
        writer.put(&[u8::from(row.complete_candidates)])?;
        writer.rows(
            &row.actions,
            limits.actions_per_row.min(remaining),
            |writer, action| {
                writer.id(&action.action_id)?;
                writer.put(&action.behavior_probability.raw().to_be_bytes())?;
                writer.put(&action.evaluation_probability.raw().to_be_bytes())?;
                writer.put(&action.predicted_outcome.raw().to_be_bytes())
            },
        )?;
        remaining -= row.actions.len();
        writer.put(&[u8::from(row.finalized_outcome.is_some())])?;
        if let Some(outcome) = row.finalized_outcome {
            writer.put(&outcome.raw().to_be_bytes())?;
        }
        writer.put(&row.outcome_observed_at.to_be_bytes())?;
        writer.put(row.outcome_evidence.as_array())?;
        writer.put(row.outcome_model_evidence.as_array())
    })
}

pub(crate) fn decode(
    bytes: &[u8],
    limits: InputCodecLimitsV1,
) -> Result<TemporalComparisonInputsV1, InputCodecErrorV1> {
    if bytes.len() > limits.maximum_encoded_len()? {
        return Err(InputCodecErrorV1::Capacity);
    }
    let mut reader = Reader(
        bytes
            .strip_prefix(DOMAIN)
            .ok_or(InputCodecErrorV1::Encoding)?,
    );
    let training = reader.rows(limits.training_rows, /*minimum_bytes*/ 63, |reader| {
        Ok(OutcomeTrainingSample {
            decision_id: reader.id()?,
            principal_lineage: reader.id()?,
            episode_lineage: reader.id()?,
            window_id: reader.id()?,
            action_id: reader.id()?,
            outcome: FixedQ32::from_raw(i64::from_be_bytes(reader.take()?)),
            observed_at: u64::from_be_bytes(reader.take()?),
            evidence_digest: Digest32::from_array(reader.take()?),
        })
    })?;
    let mut remaining = limits.action_cells;
    let targets = reader.rows(
        limits.evaluation_rows,
        /*minimum_bytes*/ 24,
        |reader| {
            let decision_id = reader.id()?;
            let principal_lineage = reader.id()?;
            let episode_lineage = reader.id()?;
            let window_id = reader.id()?;
            let decision_at = u64::from_be_bytes(reader.take()?);
            let actions = reader.rows(
                limits.actions_per_row.min(remaining),
                /*minimum_bytes*/ 3,
                Reader::id,
            )?;
            remaining -= actions.len();
            Ok(HeldOutTarget {
                decision_id,
                principal_lineage,
                episode_lineage,
                window_id,
                decision_at,
                actions,
            })
        },
    )?;
    let candidate_observations = decode_observations(&mut reader, limits)?;
    let baseline_observations = decode_observations(&mut reader, limits)?;
    let assignments = reader.rows(limits.evaluation_rows, /*minimum_bytes*/ 6, |reader| {
        Ok(ClusterAssignment {
            decision_id: reader.id()?,
            cluster_id: reader.id()?,
        })
    })?;
    let snapshot_ids = reader.rows(limits.snapshot_ids, /*minimum_bytes*/ 3, Reader::id)?;
    let future_window_ids = reader.rows(
        limits.future_window_ids,
        /*minimum_bytes*/ 3,
        Reader::id,
    )?;
    if !reader.0.is_empty() {
        return Err(InputCodecErrorV1::Encoding);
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

fn decode_observations(
    reader: &mut Reader<'_>,
    limits: InputCodecLimitsV1,
) -> Result<Vec<OpeRow>, InputCodecErrorV1> {
    let mut remaining = limits.action_cells;
    reader.rows(
        limits.evaluation_rows,
        /*minimum_bytes*/ 84,
        |reader| {
            let decision_id = reader.id()?;
            let chosen_action = reader.id()?;
            let complete_candidates = reader.flag()?;
            let actions = reader.rows(
                limits.actions_per_row.min(remaining),
                /*minimum_bytes*/ 27,
                |reader| {
                    Ok(OpeAction {
                        action_id: reader.id()?,
                        behavior_probability: ProbabilityQ32::from_raw(u64::from_be_bytes(
                            reader.take()?,
                        ))
                        .map_err(|_| InputCodecErrorV1::Encoding)?,
                        evaluation_probability: ProbabilityQ32::from_raw(u64::from_be_bytes(
                            reader.take()?,
                        ))
                        .map_err(|_| InputCodecErrorV1::Encoding)?,
                        predicted_outcome: FixedQ32::from_raw(i64::from_be_bytes(reader.take()?)),
                    })
                },
            )?;
            remaining -= actions.len();
            let finalized_outcome = if reader.flag()? {
                Some(FixedQ32::from_raw(i64::from_be_bytes(reader.take()?)))
            } else {
                None
            };
            Ok(OpeRow {
                decision_id,
                chosen_action,
                complete_candidates,
                actions,
                finalized_outcome,
                outcome_observed_at: u64::from_be_bytes(reader.take()?),
                outcome_evidence: Digest32::from_array(reader.take()?),
                outcome_model_evidence: Digest32::from_array(reader.take()?),
            })
        },
    )
}

struct Writer {
    bytes: Vec<u8>,
    limit: usize,
}

impl Writer {
    fn put(&mut self, bytes: &[u8]) -> Result<(), InputCodecErrorV1> {
        self.bytes
            .len()
            .checked_add(bytes.len())
            .filter(|length| *length <= self.limit)
            .ok_or(InputCodecErrorV1::Capacity)?;
        self.bytes
            .try_reserve(bytes.len())
            .map_err(|_| InputCodecErrorV1::Allocation)?;
        self.bytes.extend_from_slice(bytes);
        Ok(())
    }

    fn id(&mut self, id: &StableId) -> Result<(), InputCodecErrorV1> {
        let bytes = id.as_str().as_bytes();
        let count = u16::try_from(bytes.len()).map_err(|_| InputCodecErrorV1::Encoding)?;
        self.put(&count.to_be_bytes())?;
        self.put(bytes)
    }

    fn rows<T>(
        &mut self,
        rows: &[T],
        limit: usize,
        mut write: impl FnMut(&mut Self, &T) -> Result<(), InputCodecErrorV1>,
    ) -> Result<(), InputCodecErrorV1> {
        if rows.len() > limit {
            return Err(InputCodecErrorV1::Capacity);
        }
        let count = u32::try_from(rows.len()).map_err(|_| InputCodecErrorV1::Capacity)?;
        self.put(&count.to_be_bytes())?;
        for row in rows {
            write(self, row)?;
        }
        Ok(())
    }
}

struct Reader<'a>(&'a [u8]);

impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], InputCodecErrorV1> {
        let (head, tail) = self
            .0
            .split_at_checked(N)
            .ok_or(InputCodecErrorV1::Encoding)?;
        self.0 = tail;
        let mut bytes = [0; N];
        bytes.copy_from_slice(head);
        Ok(bytes)
    }

    fn id(&mut self) -> Result<StableId, InputCodecErrorV1> {
        let count = usize::from(u16::from_be_bytes(self.take()?));
        if !(1..=128).contains(&count) {
            return Err(InputCodecErrorV1::Encoding);
        }
        let (head, tail) = self
            .0
            .split_at_checked(count)
            .ok_or(InputCodecErrorV1::Encoding)?;
        self.0 = tail;
        let text = std::str::from_utf8(head).map_err(|_| InputCodecErrorV1::Encoding)?;
        StableId::new(text).map_err(|_| InputCodecErrorV1::Encoding)
    }

    fn flag(&mut self) -> Result<bool, InputCodecErrorV1> {
        match self.take::<1>()?[0] {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(InputCodecErrorV1::Encoding),
        }
    }

    fn rows<T>(
        &mut self,
        limit: usize,
        minimum_bytes: usize,
        mut read: impl FnMut(&mut Self) -> Result<T, InputCodecErrorV1>,
    ) -> Result<Vec<T>, InputCodecErrorV1> {
        let count = usize::try_from(u32::from_be_bytes(self.take()?))
            .map_err(|_| InputCodecErrorV1::Capacity)?;
        if count > limit {
            return Err(InputCodecErrorV1::Capacity);
        }
        // Check count against remaining bytes before reserving any decoded rows.
        if count > self.0.len() / minimum_bytes {
            return Err(InputCodecErrorV1::Encoding);
        }
        let mut rows = Vec::new();
        rows.try_reserve_exact(count)
            .map_err(|_| InputCodecErrorV1::Allocation)?;
        for _ in 0..count {
            rows.push(read(self)?);
        }
        Ok(rows)
    }
}
