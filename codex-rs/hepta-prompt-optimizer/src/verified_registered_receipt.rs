//! New V3 domains leave all existing V1 and V2 digests byte-for-byte intact.
//! These are proposal consistency checks, never substitutes for signatures.

use super::*;
use crate::canonical::PromptDecisionBoundaryV1;

impl RegisteredPromptPortfolioReceiptV3 {
    /// Compute the complete proposal checksum without minting a sealed context.
    #[must_use]
    pub fn compute_receipt_digest(&self, value: &SelectedPromptPortfolioV1) -> Digest32 {
        let mut bytes = b"hepta.prompt-optimizer.registered-portfolio.v3".to_vec();
        push_id(&mut bytes, &value.receipt.portfolio_id);
        for digest in [
            self.registry_digest,
            self.registry_snapshot_digest,
            self.candidate_receipt_digest,
            self.owner_source_digest,
            self.owner_interaction_digest,
            value.receipt.receipt_digest,
            value.receipt.candidate_set_digest,
            value.receipt.interaction_digest,
            value.pricing_set_digest,
            value.graph_generation_digest,
            value.objective_digest,
            value.state_digest,
            value.model_tuple.digest(),
            value.model_tuple_digest,
            value.generation_vector_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        push_len(&mut bytes, value.receipt.factor_ids.len());
        for factor_id in &value.receipt.factor_ids {
            push_id(&mut bytes, factor_id);
        }
        bytes.extend_from_slice(&value.receipt.expected_utility_q32.raw().to_be_bytes());
        bytes.extend_from_slice(&value.receipt.total_token_upper_bound.to_be_bytes());
        bytes.extend_from_slice(&value.receipt.valid_until_unix_ms.to_be_bytes());
        push_len(&mut bytes, value.selected.len());
        for selected in &value.selected {
            push_id(&mut bytes, &selected.factor_id);
            bytes.extend_from_slice(selected.realization.digest().as_array());
            bytes.extend_from_slice(selected.binding_digest.as_array());
        }
        bytes.push(match value.selection_method {
            PromptSelectionMethodV1::GreedyPrerequisiteBundleV1 => 0,
        });
        bytes.push(match value.optimality {
            PromptOptimalityDisclosureV1::HeuristicNoCertificate => 0,
        });
        Digest32::of_bytes(&bytes)
    }
}

pub(super) fn owner_interaction_digest(owner: Digest32, interaction: Digest32) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.registered-interactions.v3".to_vec();
    bytes.extend_from_slice(owner.as_array());
    bytes.extend_from_slice(interaction.as_array());
    Digest32::of_bytes(&bytes)
}

pub(super) fn validate_selected_owner(
    value: &SelectedPromptPortfolioV1,
    receipt: &RegisteredPromptPortfolioReceiptV3,
    context: &RegisteredPromptPortfolioContextV3,
) -> Result<(), VerifiedPromptErrorV2> {
    if receipt.authority.grants_any() {
        return Err(VerifiedPromptErrorV2::AuthorityEscalation);
    }
    if receipt != &context.receipt
        || receipt.receipt_digest != receipt.compute_receipt_digest(value)
        || receipt.registry_digest != context.source.factor_graph.registry_snapshot_digest()
        || receipt.registry_snapshot_digest != context.source.snapshot_digest
        || receipt.registry_snapshot_digest != context.verified.registry_snapshot_digest()
        || receipt.candidate_receipt_digest != context.source.candidate_receipt_digest
        || receipt.owner_source_digest != context.source.factor_graph.source_digest()
        || receipt.owner_interaction_digest
            != owner_interaction_digest(
                receipt.owner_source_digest,
                value.receipt.interaction_digest,
            )
    {
        return Err(VerifiedPromptErrorV2::DigestMismatch(
            "registered owner proposal",
        ));
    }
    Ok(())
}

impl RegisteredPromptExerciseDecisionV3 {
    /// Bind the V3 owner proposal and every original decision input/output field.
    #[must_use]
    pub fn compute_receipt_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-optimizer.registered-exercise.v3".to_vec();
        bytes.extend_from_slice(self.portfolio_receipt_digest.as_array());
        let value = &self.value;
        push_id(&mut bytes, &value.factor_or_portfolio_id);
        bytes.push(match value.decision_boundary {
            PromptDecisionBoundaryV1::RequestAccepted => 0,
            PromptDecisionBoundaryV1::ObjectiveCompiled => 1,
            PromptDecisionBoundaryV1::BeforePlanning => 2,
            PromptDecisionBoundaryV1::BeforeCandidateGeneration => 3,
            PromptDecisionBoundaryV1::BeforeModelOrToolDispatch => 4,
            PromptDecisionBoundaryV1::AfterObservation => 5,
            PromptDecisionBoundaryV1::AfterFailureOrUncertaintySpike => 6,
            PromptDecisionBoundaryV1::BeforeIrreversibleMutation => 7,
            PromptDecisionBoundaryV1::BeforeVerification => 8,
            PromptDecisionBoundaryV1::BeforeFinalResponse => 9,
            PromptDecisionBoundaryV1::BeforeCompactOrHandoff => 10,
        });
        bytes.extend_from_slice(&value.exercise_now_value_q32.raw().to_be_bytes());
        bytes.extend_from_slice(&value.wait_value_q32.raw().to_be_bytes());
        bytes.push(match value.decision {
            PromptExerciseActionV1::Exercise => 0,
            PromptExerciseActionV1::Wait => 1,
            PromptExerciseActionV1::RejectStale => 2,
            PromptExerciseActionV1::NoIntervention => 3,
        });
        bytes.extend_from_slice(value.policy_digest.as_array());
        bytes.extend_from_slice(value.receipt_digest.as_array());
        bytes.push(u8::from(value.authority.grants_any()));
        Digest32::of_bytes(&bytes)
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    push_len(bytes, value.as_str().len());
    bytes.extend_from_slice(value.as_str().as_bytes());
}
