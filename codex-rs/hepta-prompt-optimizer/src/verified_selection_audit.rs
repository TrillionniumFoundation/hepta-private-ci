//! The source branch's directed pruning and bounded selection policy.
//!
//! This opt-in V3 entry retains current owner admission and leaves the default
//! canonical selector unchanged. The bounded solver is the existing source implementation.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_kg::KnowledgeGenerationV2;
use codex_hepta_kg::KnowledgeRelationKindV2;
use codex_hepta_kg::KnowledgeRelationQueryV2;
use codex_hepta_kg::query_relations_external;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::canonical as raw;

use super::ContextBoundPromptPairUtilityEvidenceV3;
use super::PromptPortfolioVerificationContextV2;
use super::VerifiedPricedPromptCandidatesV2;
use super::VerifiedPromptErrorV2;
use super::admit_selection_evidence_v2;
use super::bind_context_pair_evidence_v3;
use super::selection_context;

#[path = "verified_source_solver.rs"]
mod solver;
#[path = "verified_selection_audit_support.rs"]
mod support;
include!("verified_selection_audit_types.rs");

use solver::SolverModel;
use solver::apply_solver_outcome;
use support::build_candidate_decisions;
use support::pair_key;
use support::portfolio_audit_digest;
use support::selected_verification_digest;
use support::source_selected_context_digest;
use support::validate_constraint_graph;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedAuditedPromptPortfolioV3 {
    value: raw::SelectedPromptPortfolioV1,
    context: PromptPortfolioVerificationContextV2,
    audit: PromptPortfolioAuditV2,
    verification_digest: Digest32,
}

impl VerifiedAuditedPromptPortfolioV3 {
    /// Transport view with explicit V3 source-policy disclosure. It is not a
    /// default V2 sealed selection and cannot be reopened with its V3 context.
    #[must_use]
    pub fn canonical(&self) -> &raw::SelectedPromptPortfolioV1 {
        &self.value
    }

    pub(super) fn context(&self) -> &PromptPortfolioVerificationContextV2 {
        &self.context
    }

    #[must_use]
    pub fn audit(&self) -> &PromptPortfolioAuditV2 {
        &self.audit
    }

    #[must_use]
    pub const fn verification_digest(&self) -> Digest32 {
        self.verification_digest
    }

    pub fn validate_seal(&self) -> Result<(), VerifiedPromptErrorV2> {
        super::validate_selected_with_disclosure(
            &self.value,
            &self.context,
            raw::PromptSelectionMethodV1::AuditedSourcePolicyV3,
            raw::PromptOptimalityDisclosureV1::AuditedSourcePolicyV3,
            || source_selected_context_digest(&self.value, self.audit.audit_digest),
        )?;
        if self.audit.audit_digest
            != portfolio_audit_digest(&self.audit, self.canonical().receipt.receipt_digest)
            || self.verification_digest
                != selected_verification_digest(&self.value, &self.context, self.audit.audit_digest)
        {
            return Err(VerifiedPromptErrorV2::DigestMismatch(
                "audited portfolio seal",
            ));
        }
        Ok(())
    }
}

/// Select using the original source policy with current owner/evidence admission
/// and an independent V3 seal. Audit records grant no execution authority.
pub fn select_context_bound_portfolio_with_audit_v3(
    priced: &VerifiedPricedPromptCandidatesV2,
    graph: &KnowledgeGenerationV2,
    pair_evidence: Vec<ContextBoundPromptPairUtilityEvidenceV3>,
    verifier: &LearningEvidenceVerifierV1,
    request: raw::PromptPortfolioRequestV1,
    now_unix_ms: u64,
) -> Result<VerifiedAuditedPromptPortfolioV3, VerifiedPromptErrorV2> {
    let bound_rows = bind_context_pair_evidence_v3(priced, pair_evidence)?;
    let evidence_valid_until = bound_rows
        .iter()
        .fold(priced.valid_until_unix_ms(), |until, row| {
            until.min(row.evidence.evidence.expires_at)
        });
    let admission =
        admit_selection_evidence_v2(priced, graph, bound_rows, verifier, &request, now_unix_ms)?;
    let factor_ids = priced
        .canonical()
        .rows
        .iter()
        .map(|row| row.binding.factor_id.clone())
        .collect::<Vec<_>>();
    let (relation_result, _) = query_relations_external(
        graph,
        KnowledgeRelationQueryV2 {
            query_id: request.graph_query_id.clone(),
            generation_digest: graph.generation_digest,
            seed_node_ids: factor_ids.clone(),
            valid_at_unix_seconds: Some(
                i64::try_from(now_unix_ms / 1000)
                    .map_err(|_| raw::CanonicalPromptError::InvalidTime)?,
            ),
            relation_kinds: vec![
                KnowledgeRelationKindV2::PromptComplements,
                KnowledgeRelationKindV2::PromptSubstitutes,
                KnowledgeRelationKindV2::PromptConflicts,
                KnowledgeRelationKindV2::PromptRequires,
                KnowledgeRelationKindV2::PromptDominates,
                KnowledgeRelationKindV2::PromptRedundant,
                KnowledgeRelationKindV2::PromptSupersedes,
            ],
            maximum_edges: raw::MAX_CANONICAL_INTERACTION_EDGES,
        },
        /*maximum_support_work*/ None,
    )
    .map_err(|error| VerifiedPromptErrorV2::KnowledgeGraph(error.to_string()))?;
    if relation_result.omitted_count != 0 {
        return Err(VerifiedPromptErrorV2::Incomplete(format!(
            "knowledge relation projection omitted {} rows",
            relation_result.omitted_count,
        )));
    }
    let known = factor_ids.into_iter().collect::<BTreeSet<_>>();
    let mut requires = BTreeMap::<StableId, BTreeSet<StableId>>::new();
    let mut conflicts = BTreeSet::new();
    let mut dominated = BTreeSet::new();
    let mut superseded = BTreeSet::new();
    let mut numeric_edges = BTreeMap::new();
    for edge in &relation_result.edges {
        let left = &edge.identity.source_node_id;
        let right = &edge.identity.target_node_id;
        if !known.contains(left) || !known.contains(right) {
            if edge.identity.relation == KnowledgeRelationKindV2::PromptRequires
                && known.contains(left)
            {
                return Err(VerifiedPromptErrorV2::Corrupt(format!(
                    "required factor unavailable: {right}"
                )));
            }
            continue;
        }
        match edge.identity.relation {
            KnowledgeRelationKindV2::PromptRequires => {
                requires
                    .entry(left.clone())
                    .or_default()
                    .insert(right.clone());
            }
            KnowledgeRelationKindV2::PromptConflicts | KnowledgeRelationKindV2::PromptRedundant => {
                conflicts.insert(pair_key(left, right));
            }
            KnowledgeRelationKindV2::PromptDominates => {
                dominated.insert(right.clone());
            }
            KnowledgeRelationKindV2::PromptSupersedes => {
                superseded.insert(right.clone());
            }
            KnowledgeRelationKindV2::PromptComplements
            | KnowledgeRelationKindV2::PromptSubstitutes
                if numeric_edges
                    .insert(
                        pair_key(left, right),
                        (edge.validity_digest, edge.identity.relation.clone()),
                    )
                    .is_some() =>
            {
                return Err(VerifiedPromptErrorV2::Corrupt(
                    "duplicate numeric prompt relation".to_owned(),
                ));
            }
            _ => {}
        }
    }
    let pruned = dominated
        .union(&superseded)
        .cloned()
        .collect::<BTreeSet<_>>();
    validate_constraint_graph(&known, &requires, &conflicts, &pruned)?;
    let graph_valid_until = super::graph_valid_until(graph)?;
    let mut raw_pair_rows = Vec::new();
    let mut pair_values = BTreeMap::new();
    let mut seen_pairs = BTreeSet::new();
    for evidence in admission.raw_pair_rows {
        let key = pair_key(&evidence.left_factor_id, &evidence.right_factor_id);
        let Some((validity_digest, relation_kind)) = numeric_edges.get(&key) else {
            return Err(VerifiedPromptErrorV2::IdentityMismatch(
                "pair numeric relation",
            ));
        };
        if pruned.contains(&key.0) || pruned.contains(&key.1) {
            continue;
        }
        if !seen_pairs.insert(key.clone())
            || evidence.left_factor_id >= evidence.right_factor_id
            || evidence.edge_validity_digest != *validity_digest
            || (relation_kind == &KnowledgeRelationKindV2::PromptComplements
                && evidence.marginal_utility_q32 < FixedQ32::ZERO)
            || (relation_kind == &KnowledgeRelationKindV2::PromptSubstitutes
                && evidence.marginal_utility_q32 > FixedQ32::ZERO)
        {
            return Err(VerifiedPromptErrorV2::IdentityMismatch(
                "numeric pair evidence",
            ));
        }
        pair_values.insert(key, evidence.marginal_utility_q32.raw());
        raw_pair_rows.push(evidence);
    }
    for key in numeric_edges.keys() {
        if !pruned.contains(&key.0) && !pruned.contains(&key.1) && !seen_pairs.contains(key) {
            return Err(VerifiedPromptErrorV2::Incomplete(format!(
                "missing pair evidence for {}/{}",
                key.0, key.1,
            )));
        }
    }
    let mut filtered = priced.canonical().clone();
    filtered
        .rows
        .retain(|row| !pruned.contains(&row.binding.factor_id));
    let mut selected = raw::select_portfolio_v1(
        &filtered,
        graph,
        raw_pair_rows,
        verifier,
        request.clone(),
        now_unix_ms,
    )?;
    let model = SolverModel::build(
        &filtered,
        &requires,
        &conflicts,
        &pair_values,
        request.maximum_selected_factors,
        request.token_budget,
    )?;
    let seed = model.mask_for_ids(&selected.receipt.factor_ids)?;
    let outcome = model.solve(seed)?;
    apply_solver_outcome(&mut selected, &filtered, &outcome, graph.generation_digest)?;
    selected.selection_method = raw::PromptSelectionMethodV1::AuditedSourcePolicyV3;
    selected.optimality = raw::PromptOptimalityDisclosureV1::AuditedSourcePolicyV3;
    selected.receipt.valid_until_unix_ms = selected
        .receipt
        .valid_until_unix_ms
        .min(admission.valid_until_unix_ms);
    if selected.receipt.valid_until_unix_ms <= now_unix_ms {
        return Err(VerifiedPromptErrorV2::EvidenceExpired);
    }
    selected.receipt.receipt_digest = super::digest_portfolio_receipt(&selected);
    let decisions = build_candidate_decisions(
        priced,
        &selected.receipt.factor_ids,
        &dominated,
        &superseded,
        &conflicts,
        &requires,
        request.maximum_selected_factors,
        request.token_budget,
    );
    let mut audit = PromptPortfolioAuditV2 {
        portfolio_kind: if selected.receipt.factor_ids.is_empty() {
            PromptPortfolioKindV1::NoIntervention
        } else {
            PromptPortfolioKindV1::Intervention
        },
        candidate_decisions: decisions,
        graph_generation: graph.generation.get(),
        graph_generation_digest: graph.generation_digest,
        graph_source_snapshot_digest: graph.source_snapshot_digest,
        graph_profile_digest: graph.graph_profile_digest,
        evidence_age_millis: now_unix_ms.saturating_sub(priced.issued_at_unix_ms()),
        evidence_valid_until_unix_ms: evidence_valid_until,
        graph_valid_until_unix_ms: graph_valid_until,
        solver_method: outcome.method,
        solver_rounds: outcome.rounds,
        solver_evaluations: outcome.evaluations,
        incumbent_utility_q32: FixedQ32::from_raw(outcome.utility_raw),
        upper_bound_utility_q32: FixedQ32::from_raw(outcome.upper_bound_raw),
        optimality_gap_q32: FixedQ32::from_raw(
            outcome.upper_bound_raw.saturating_sub(outcome.utility_raw),
        ),
        total_token_upper_bound: selected.receipt.total_token_upper_bound,
        token_budget: request.token_budget,
        termination: outcome.termination,
        audit_digest: Digest32::ZERO,
    };
    audit.audit_digest = portfolio_audit_digest(&audit, selected.receipt.receipt_digest);
    let mut context = selection_context(
        &selected,
        priced,
        graph,
        admission.valid_until_unix_ms,
        admission.evidence_lineage_digest,
    );
    context.selected_portfolio_digest =
        source_selected_context_digest(&selected, audit.audit_digest);
    let result = VerifiedAuditedPromptPortfolioV3 {
        verification_digest: selected_verification_digest(&selected, &context, audit.audit_digest),
        value: selected,
        context,
        audit,
    };
    result.validate_seal()?;
    Ok(result)
}

#[cfg(test)]
#[path = "verified_selection_audit_tests.rs"]
mod tests;
