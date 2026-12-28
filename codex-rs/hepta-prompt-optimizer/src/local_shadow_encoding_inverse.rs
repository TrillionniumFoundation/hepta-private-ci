//! Typed inverse checks: successful framing alone cannot admit altered fields.

use super::Segment;
use super::transport::BoundaryError;
use super::transport::Reader;
use super::wide_length;
use crate::local_shadow::LocalHardConstraint;

impl Segment<'_> {
    pub(super) fn admit_payload(&self, payload: &[u8]) -> Result<(), BoundaryError> {
        let mut reader = Reader::new(payload);
        match self {
            Self::CandidateHeader {
                input,
                total_candidate_count,
            } => {
                reader.bytes(b"hepta.prompt-optimizer.local-shadow-candidates.v2")?;
                reader.u32(*total_candidate_count)?;
                reader.byte(/*expected*/ 0)?;
                reader.id(&input.no_intervention.arm_id)?;
                reader.bytes(input.no_intervention.registry_digest.as_array())?;
                reader.bytes(input.no_intervention.support_reference_digest.as_array())?;
                reader.saturated_count(wide_length(input.factor_candidates.len())?)?;
            }
            Self::CandidateRows { rows, .. } => {
                for row in *rows {
                    reader.byte(/*expected*/ 1)?;
                    reader.id(&row.candidate_id)?;
                    reader.id(&row.factor_id)?;
                    reader.id(&row.realization_id)?;
                    reader.byte(u8::from(row.admitted))?;
                    reader.byte(u8::from(row.legal))?;
                    reader.i64(row.expected_gain.raw())?;
                    reader.u64(row.cost)?;
                    reader.bytes(row.registry_digest.as_array())?;
                    reader.bytes(row.support_digest.as_array())?;
                }
            }
            Self::InteractionHeader { total } => {
                reader.bytes(b"hepta.prompt-optimizer.local-shadow-interactions.v2")?;
                reader.saturated_count(*total)?;
            }
            Self::InteractionRows { rows, .. } => {
                for row in *rows {
                    reader.id(&row.left_candidate_id)?;
                    reader.id(&row.right_candidate_id)?;
                    reader.i64(row.caller_supplied_marginal_gain.raw())?;
                    reader.bytes(row.support_reference_digest.as_array())?;
                }
            }
            Self::ConstraintHeader { total } => {
                reader.bytes(b"hepta.prompt-optimizer.local-shadow-hard-constraints.v2")?;
                reader.saturated_count(*total)?;
            }
            Self::ConstraintRows { rows, .. } => {
                for row in *rows {
                    match row {
                        LocalHardConstraint::Conflict {
                            left_candidate_id,
                            right_candidate_id,
                            support_reference_digest,
                        } => {
                            reader.byte(/*expected*/ 0)?;
                            reader.id(left_candidate_id)?;
                            reader.id(right_candidate_id)?;
                            reader.bytes(support_reference_digest.as_array())?;
                        }
                        LocalHardConstraint::Requires {
                            candidate_id,
                            prerequisite_candidate_id,
                            support_reference_digest,
                        } => {
                            reader.byte(/*expected*/ 1)?;
                            reader.id(candidate_id)?;
                            reader.id(prerequisite_candidate_id)?;
                            reader.bytes(support_reference_digest.as_array())?;
                        }
                    }
                }
            }
            Self::ProposalHeader { parts } => {
                reader.bytes(b"hepta.prompt-optimizer.local-shadow-proposal.v2")?;
                reader.id(&parts.input.decision_id)?;
                reader.bytes(parts.input.objective_digest.as_array())?;
                reader.bytes(parts.input.state_digest.as_array())?;
                reader.bytes(parts.input.registry_snapshot_digest.as_array())?;
                reader.u64(parts.input.token_budget)?;
                reader
                    .u64(u64::try_from(parts.input.maximum_selected_factors).unwrap_or(u64::MAX))?;
                reader.id(&parts.input.no_intervention.arm_id)?;
                reader.u32(parts.total_candidate_count)?;
                reader.byte(/*expected*/ 0)?;
                reader.bytes(parts.candidate_input_digest.as_array())?;
                reader.bytes(parts.interaction_graph_digest.as_array())?;
                reader.bytes(parts.hard_constraint_digest.as_array())?;
                reader.byte(/*expected*/ 0)?;
                reader.byte(/*expected*/ 0)?;
                reader.saturated_count(wide_length(parts.selections.len())?)?;
            }
            Self::SelectionRows { rows, .. } => {
                for row in *rows {
                    reader.id(&row.candidate_id)?;
                    reader.id(&row.factor_id)?;
                }
            }
            Self::ProposalFooter { parts } => {
                reader.u64(parts.total_token_cost)?;
                reader.u64(parts.unspent_token_budget)?;
                reader.i64(parts.total_caller_supplied_gain.raw())?;
                reader.byte(/*expected*/ 0)?;
            }
        }
        reader.finish()
    }
}
