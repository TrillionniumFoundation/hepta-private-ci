//! HIA owns canonical domains, field order, tags, lengths and big-endian bytes.
//! Rust transports original typed fields and hashes only strictly admitted output.

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::ProposalDigestInput;
use crate::PromptCandidate;
use crate::local_shadow::LocalHardConstraint;
use crate::local_shadow::LocalPairInteraction;
use crate::local_shadow::LocalShadowInput;
use crate::local_shadow::LocalShadowSelection;

#[path = "local_shadow_encoding_inverse.rs"]
mod inverse;
#[path = "local_shadow_encoding_transport.rs"]
mod transport;

use transport::BoundaryError;
use transport::Frame;
use transport::Operation;
use transport::ROWS_PER_CALL;

enum Segment<'a> {
    CandidateHeader {
        input: &'a LocalShadowInput,
        total_candidate_count: u32,
    },
    CandidateRows {
        total: u64,
        cursor: u64,
        rows: &'a [PromptCandidate],
    },
    InteractionHeader {
        total: u64,
    },
    InteractionRows {
        total: u64,
        cursor: u64,
        rows: &'a [LocalPairInteraction],
    },
    ConstraintHeader {
        total: u64,
    },
    ConstraintRows {
        total: u64,
        cursor: u64,
        rows: &'a [LocalHardConstraint],
    },
    ProposalHeader {
        parts: &'a ProposalDigestInput<'a>,
    },
    SelectionRows {
        total: u64,
        cursor: u64,
        rows: &'a [LocalShadowSelection],
    },
    ProposalFooter {
        parts: &'a ProposalDigestInput<'a>,
    },
}

pub(super) fn digest_candidate_input(
    input: &LocalShadowInput,
    total_candidate_count: u32,
) -> Digest32 {
    digest_with(|digest| {
        append(
            digest,
            Segment::CandidateHeader {
                input,
                total_candidate_count,
            },
        )?;
        append_rows(digest, &input.factor_candidates, |total, cursor, rows| {
            Segment::CandidateRows {
                total,
                cursor,
                rows,
            }
        })
    })
}

pub(super) fn digest_interactions(interactions: &[LocalPairInteraction]) -> Digest32 {
    digest_with(|digest| {
        append(
            digest,
            Segment::InteractionHeader {
                total: wide_length(interactions.len())?,
            },
        )?;
        append_rows(digest, interactions, |total, cursor, rows| {
            Segment::InteractionRows {
                total,
                cursor,
                rows,
            }
        })
    })
}

pub(super) fn digest_hard_constraints(constraints: &[LocalHardConstraint]) -> Digest32 {
    digest_with(|digest| {
        append(
            digest,
            Segment::ConstraintHeader {
                total: wide_length(constraints.len())?,
            },
        )?;
        append_rows(digest, constraints, |total, cursor, rows| {
            Segment::ConstraintRows {
                total,
                cursor,
                rows,
            }
        })
    })
}

pub(super) fn digest_proposal(parts: ProposalDigestInput<'_>) -> Digest32 {
    digest_with(|digest| {
        append(digest, Segment::ProposalHeader { parts: &parts })?;
        append_rows(digest, parts.selections, |total, cursor, rows| {
            Segment::SelectionRows {
                total,
                cursor,
                rows,
            }
        })?;
        append(digest, Segment::ProposalFooter { parts: &parts })
    })
}

fn digest_with(update: impl FnOnce(&mut Digest32Builder) -> Result<(), BoundaryError>) -> Digest32 {
    let mut digest = Digest32Builder::default();
    match update(&mut digest) {
        Ok(()) => digest.finish(),
        Err(error) => panic!("HIA local-shadow canonical encoding rejected: {error:?}"),
    }
}

fn append(digest: &mut Digest32Builder, segment: Segment<'_>) -> Result<(), BoundaryError> {
    let payload = segment.frame()?.encode(
        codex_utils_hia_native::prompt_local_shadow_encoding,
        |payload| segment.admit_payload(payload),
    )?;
    digest.update(&payload);
    Ok(())
}

fn append_rows<'a, T>(
    digest: &mut Digest32Builder,
    rows: &'a [T],
    make_segment: impl Fn(u64, u64, &'a [T]) -> Segment<'a>,
) -> Result<(), BoundaryError> {
    let total = wide_length(rows.len())?;
    let mut cursor = 0_u64;
    for chunk in rows.chunks(ROWS_PER_CALL) {
        append(digest, make_segment(total, cursor, chunk))?;
        cursor = cursor
            .checked_add(wide_length(chunk.len())?)
            .ok_or(BoundaryError::Framing)?;
    }
    if cursor != total {
        return Err(BoundaryError::Framing);
    }
    Ok(())
}

fn wide_length(length: usize) -> Result<u64, BoundaryError> {
    u64::try_from(length).map_err(|_| BoundaryError::Framing)
}

impl Segment<'_> {
    fn frame(&self) -> Result<Frame, BoundaryError> {
        match self {
            Self::CandidateHeader {
                input,
                total_candidate_count,
            } => {
                let mut frame = Frame::new(
                    Operation::CandidateHeader,
                    wide_length(input.factor_candidates.len())?,
                    /*cursor*/ 0,
                    /*count*/ 0,
                )?;
                frame.word(u64::from(*total_candidate_count));
                frame.id(&input.no_intervention.arm_id)?;
                frame.raw(input.no_intervention.registry_digest.as_array());
                frame.raw(input.no_intervention.support_reference_digest.as_array());
                Ok(frame)
            }
            Self::CandidateRows {
                total,
                cursor,
                rows,
            } => {
                let mut frame = Frame::new(Operation::CandidateRows, *total, *cursor, rows.len())?;
                for row in *rows {
                    frame.id(&row.candidate_id)?;
                    frame.id(&row.factor_id)?;
                    frame.id(&row.realization_id)?;
                    frame.word(u64::from(row.admitted));
                    frame.word(u64::from(row.legal));
                    frame.signed(row.expected_gain.raw());
                    frame.word(row.cost);
                    frame.raw(row.registry_digest.as_array());
                    frame.raw(row.support_digest.as_array());
                }
                Ok(frame)
            }
            Self::InteractionHeader { total } => Frame::new(
                Operation::InteractionHeader,
                *total,
                /*cursor*/ 0,
                /*count*/ 0,
            ),
            Self::InteractionRows {
                total,
                cursor,
                rows,
            } => {
                let mut frame =
                    Frame::new(Operation::InteractionRows, *total, *cursor, rows.len())?;
                for row in *rows {
                    frame.id(&row.left_candidate_id)?;
                    frame.id(&row.right_candidate_id)?;
                    frame.signed(row.caller_supplied_marginal_gain.raw());
                    frame.raw(row.support_reference_digest.as_array());
                }
                Ok(frame)
            }
            Self::ConstraintHeader { total } => Frame::new(
                Operation::ConstraintHeader,
                *total,
                /*cursor*/ 0,
                /*count*/ 0,
            ),
            Self::ConstraintRows {
                total,
                cursor,
                rows,
            } => {
                let mut frame = Frame::new(Operation::ConstraintRows, *total, *cursor, rows.len())?;
                for row in *rows {
                    match row {
                        LocalHardConstraint::Conflict {
                            left_candidate_id,
                            right_candidate_id,
                            support_reference_digest,
                        } => {
                            frame.word(/*value*/ 0);
                            frame.id(left_candidate_id)?;
                            frame.id(right_candidate_id)?;
                            frame.raw(support_reference_digest.as_array());
                        }
                        LocalHardConstraint::Requires {
                            candidate_id,
                            prerequisite_candidate_id,
                            support_reference_digest,
                        } => {
                            frame.word(/*value*/ 1);
                            frame.id(candidate_id)?;
                            frame.id(prerequisite_candidate_id)?;
                            frame.raw(support_reference_digest.as_array());
                        }
                    }
                }
                Ok(frame)
            }
            Self::ProposalHeader { parts } => {
                let mut frame = Frame::new(
                    Operation::ProposalHeader,
                    wide_length(parts.selections.len())?,
                    /*cursor*/ 0,
                    /*count*/ 0,
                )?;
                frame.id(&parts.input.decision_id)?;
                frame.raw(parts.input.objective_digest.as_array());
                frame.raw(parts.input.state_digest.as_array());
                frame.raw(parts.input.registry_snapshot_digest.as_array());
                frame.word(parts.input.token_budget);
                frame.word(u64::try_from(parts.input.maximum_selected_factors).unwrap_or(u64::MAX));
                frame.id(&parts.input.no_intervention.arm_id)?;
                frame.word(u64::from(parts.total_candidate_count));
                frame.raw(parts.candidate_input_digest.as_array());
                frame.raw(parts.interaction_graph_digest.as_array());
                frame.raw(parts.hard_constraint_digest.as_array());
                Ok(frame)
            }
            Self::SelectionRows {
                total,
                cursor,
                rows,
            } => {
                let mut frame = Frame::new(Operation::SelectionRows, *total, *cursor, rows.len())?;
                for row in *rows {
                    frame.id(&row.candidate_id)?;
                    frame.id(&row.factor_id)?;
                }
                Ok(frame)
            }
            Self::ProposalFooter { parts } => {
                let total = wide_length(parts.selections.len())?;
                let mut frame =
                    Frame::new(Operation::ProposalFooter, total, total, /*count*/ 0)?;
                frame.word(parts.total_token_cost);
                frame.word(parts.unspent_token_budget);
                frame.signed(parts.total_caller_supplied_gain.raw());
                Ok(frame)
            }
        }
    }
}

#[cfg(test)]
#[path = "local_shadow_encoding_tests.rs"]
mod tests;
