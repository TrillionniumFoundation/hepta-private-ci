use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::super::PromptPortfolioVerificationContextV2;
use super::super::VerifiedPricedPromptCandidatesV2;
use super::super::VerifiedPromptErrorV2 as CanonicalPromptError;
use super::PromptCandidateDecisionV1;
use super::PromptCandidateDispositionV1;
use super::PromptPortfolioAuditV2;
use super::PromptPortfolioKindV1;
use super::PromptSolverMethodV2;
use super::PromptSolverTerminationV1;
use crate::canonical as raw;

pub(super) fn validate_constraint_graph(
    known: &BTreeSet<StableId>,
    requires: &BTreeMap<StableId, BTreeSet<StableId>>,
    conflicts: &BTreeSet<(StableId, StableId)>,
    pruned: &BTreeSet<StableId>,
) -> Result<(), CanonicalPromptError> {
    fn visit(
        node: &StableId,
        requires: &BTreeMap<StableId, BTreeSet<StableId>>,
        visiting: &mut BTreeSet<StableId>,
        done: &mut BTreeSet<StableId>,
    ) -> Result<(), CanonicalPromptError> {
        if done.contains(node) {
            return Ok(());
        }
        if !visiting.insert(node.clone()) {
            return Err(CanonicalPromptError::Corrupt(format!(
                "requires cycle at {node}"
            )));
        }
        if let Some(children) = requires.get(node) {
            for child in children {
                visit(child, requires, visiting, done)?;
            }
        }
        visiting.remove(node);
        done.insert(node.clone());
        Ok(())
    }

    for factor in known {
        if pruned.contains(factor) {
            continue;
        }
        let mut visiting = BTreeSet::new();
        let mut closure = BTreeSet::new();
        visit(factor, requires, &mut visiting, &mut closure)?;
        if let Some(missing) = closure
            .iter()
            .find(|id| !known.contains(*id) || pruned.contains(*id))
        {
            return Err(CanonicalPromptError::Corrupt(format!(
                "{factor} requires unavailable {missing}"
            )));
        }
        if conflicts
            .iter()
            .any(|(left, right)| closure.contains(left) && closure.contains(right))
        {
            return Err(CanonicalPromptError::Corrupt(format!(
                "conflict inside prerequisite closure for {factor}"
            )));
        }
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
pub(super) fn build_candidate_decisions(
    priced: &VerifiedPricedPromptCandidatesV2,
    selected: &[StableId],
    dominated: &BTreeSet<StableId>,
    superseded: &BTreeSet<StableId>,
    conflicts: &BTreeSet<(StableId, StableId)>,
    requires: &BTreeMap<StableId, BTreeSet<StableId>>,
    maximum_selected: usize,
    token_budget: u64,
) -> Vec<PromptCandidateDecisionV1> {
    let priced = priced.canonical();
    let selected_set = selected.iter().cloned().collect::<BTreeSet<_>>();
    priced
        .rows
        .iter()
        .map(|row| {
            let disposition = if selected_set.contains(&row.binding.factor_id) {
                PromptCandidateDispositionV1::Selected
            } else if dominated.contains(&row.binding.factor_id) {
                PromptCandidateDispositionV1::Dominated
            } else if superseded.contains(&row.binding.factor_id) {
                PromptCandidateDispositionV1::Superseded
            } else if requires
                .get(&row.binding.factor_id)
                .is_some_and(|required| required.iter().any(|id| !selected_set.contains(id)))
            {
                PromptCandidateDispositionV1::PrerequisiteUnavailable
            } else if conflicts.iter().any(|(left, right)| {
                (&row.binding.factor_id == left && selected_set.contains(right))
                    || (&row.binding.factor_id == right && selected_set.contains(left))
            }) {
                PromptCandidateDispositionV1::HardConflict
            } else if row.net_utility_q32 <= FixedQ32::ZERO {
                PromptCandidateDispositionV1::NonPositiveMarginal
            } else if u64::from(row.pricing.token_cost) > token_budget {
                PromptCandidateDispositionV1::OverTokenBudget
            } else if selected.len() >= maximum_selected {
                PromptCandidateDispositionV1::SelectionLimit
            } else {
                PromptCandidateDispositionV1::HeuristicExcluded
            };
            PromptCandidateDecisionV1 {
                factor_id: row.binding.factor_id.clone(),
                disposition,
            }
        })
        .collect()
}

pub(super) fn pair_key(left: &StableId, right: &StableId) -> (StableId, StableId) {
    if left <= right {
        (left.clone(), right.clone())
    } else {
        (right.clone(), left.clone())
    }
}

pub(super) fn portfolio_audit_digest(
    audit: &PromptPortfolioAuditV2,
    portfolio_receipt_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.portfolio-audit.v2".to_vec();
    bytes.extend_from_slice(portfolio_receipt_digest.as_array());
    bytes.push(match audit.portfolio_kind {
        PromptPortfolioKindV1::Intervention => 0,
        PromptPortfolioKindV1::NoIntervention => 1,
    });
    for decision in &audit.candidate_decisions {
        push_id(&mut bytes, &decision.factor_id);
        bytes.push(match decision.disposition {
            PromptCandidateDispositionV1::Selected => 0,
            PromptCandidateDispositionV1::Dominated => 1,
            PromptCandidateDispositionV1::Superseded => 2,
            PromptCandidateDispositionV1::UnavailablePricing => 3,
            PromptCandidateDispositionV1::NonPositiveMarginal => 4,
            PromptCandidateDispositionV1::OverTokenBudget => 5,
            PromptCandidateDispositionV1::SelectionLimit => 6,
            PromptCandidateDispositionV1::HardConflict => 7,
            PromptCandidateDispositionV1::PrerequisiteUnavailable => 8,
            PromptCandidateDispositionV1::HeuristicExcluded => 9,
        });
    }
    bytes.extend_from_slice(&audit.graph_generation.to_be_bytes());
    for digest in [
        audit.graph_generation_digest,
        audit.graph_source_snapshot_digest,
        audit.graph_profile_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        audit.evidence_age_millis,
        audit.evidence_valid_until_unix_ms,
        audit.graph_valid_until_unix_ms,
        u64::from(audit.solver_rounds),
        u64::from(audit.solver_evaluations),
        u64::from(audit.total_token_upper_bound),
        audit.token_budget,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in [
        audit.incumbent_utility_q32,
        audit.upper_bound_utility_q32,
        audit.optimality_gap_q32,
    ] {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    bytes.push(match audit.solver_method {
        PromptSolverMethodV2::ExactOracleEnumerationV1 => 0,
        PromptSolverMethodV2::GreedyWithOneTwoSwapV1 => 1,
    });
    bytes.push(match audit.termination {
        PromptSolverTerminationV1::ExactSearchComplete => 0,
        PromptSolverTerminationV1::NoImprovingMove => 1,
        PromptSolverTerminationV1::EvaluationBudgetExhausted => 2,
        PromptSolverTerminationV1::SelectionLimit => 3,
        PromptSolverTerminationV1::NoPositivePortfolio => 4,
    });
    Digest32::of_bytes(&bytes)
}

pub(super) fn source_selected_context_digest(
    portfolio: &raw::SelectedPromptPortfolioV1,
    audit_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.source-selected-context.v3".to_vec();
    bytes.extend_from_slice(super::super::selected_portfolio_digest(portfolio).as_array());
    bytes.extend_from_slice(audit_digest.as_array());
    Digest32::of_bytes(&bytes)
}

pub(super) fn selected_verification_digest(
    portfolio: &raw::SelectedPromptPortfolioV1,
    context: &PromptPortfolioVerificationContextV2,
    audit_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.verified-audited-portfolio.v3".to_vec();
    for digest in [
        portfolio.receipt.receipt_digest,
        audit_digest,
        context.selected_portfolio_digest,
        context.candidate_set_digest,
        context.pricing_set_digest,
        context.registry_snapshot_digest,
        context.generation_vector_digest,
        context.model_tuple_digest,
        context.graph_generation_digest,
        context.objective_digest,
        context.state_digest,
        context.scope_digest,
        context.trust_digest,
        context.evidence_lineage_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&context.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&context.valid_until_unix_ms.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let value = value.as_str().as_bytes();
    super::super::push_len(bytes, value.len());
    bytes.extend_from_slice(value);
}
