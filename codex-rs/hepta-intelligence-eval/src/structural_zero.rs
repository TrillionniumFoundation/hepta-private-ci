//! A distinct DR nuisance contract for complete, frozen policy pairs.
//!
//! Only an action with mu = pi_baseline = pi_candidate = 0 is structurally
//! absent. Every other action still uses the original TRAIN-only fitted model.
//! Source digests and supplied lineage require independent owner authentication;
//! this numerical contract does not establish provenance or grant authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::HeldOutTarget;
use crate::OutcomeTrainingSample;
use crate::TemporalFoldError;
use crate::TemporalFoldPlan;
use crate::TemporalFoldReceipt;
use crate::push_id;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DoublyRobustActionMassV1 {
    pub action_id: StableId,
    pub behavior: ProbabilityQ32,
    pub baseline: ProbabilityQ32,
    pub candidate: ProbabilityQ32,
}

/// Label-free projection of the complete original decision and frozen policies.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DoublyRobustPolicySourceV1 {
    pub decision_id: StableId,
    pub original_source_digest: Digest32,
    pub complete_candidates: bool,
    pub actions: Vec<DoublyRobustActionMassV1>,
}

/// Frozen structural-zero route; this is not a DatasetIndependent IPS model.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DoublyRobustStructuralZeroV1 {
    sources: BTreeMap<StableId, DoublyRobustPolicySourceV1>,
    digest: Digest32,
}

impl DoublyRobustStructuralZeroV1 {
    pub(crate) fn bind_observations(
        &self,
        side: crate::EvaluationPolicySideV1,
        observations: &[crate::OpeRow],
    ) -> Result<(), TemporalFoldError> {
        if observations.len() != self.sources.len() {
            return Err(TemporalFoldError::StructuralZeroSource);
        }
        let mut seen = BTreeSet::new();
        for row in observations {
            let source = self
                .sources
                .get(&row.decision_id)
                .ok_or(TemporalFoldError::StructuralZeroSource)?;
            if !row.complete_candidates
                || !seen.insert(&row.decision_id)
                || row.actions.len() != source.actions.len()
            {
                return Err(TemporalFoldError::StructuralZeroSource);
            }
            let mut actions: Vec<_> = row.actions.iter().collect();
            actions.sort_by(|a, b| a.action_id.cmp(&b.action_id));
            for (actual, frozen) in actions.into_iter().zip(&source.actions) {
                let pi = match side {
                    crate::EvaluationPolicySideV1::Baseline => frozen.baseline,
                    crate::EvaluationPolicySideV1::Candidate => frozen.candidate,
                };
                if actual.action_id != frozen.action_id
                    || actual.behavior_probability != frozen.behavior
                    || actual.evaluation_probability != pi
                {
                    return Err(TemporalFoldError::StructuralZeroSource);
                }
            }
        }
        Ok(())
    }

    pub fn freeze(sources: &[DoublyRobustPolicySourceV1]) -> Result<Self, TemporalFoldError> {
        if sources.is_empty() || sources.len() > 16_384 {
            return Err(TemporalFoldError::StructuralZeroSource);
        }
        let mut ordered = BTreeMap::new();
        let mut cells = 0_usize;
        for source in sources {
            if !source.complete_candidates
                || source.original_source_digest.is_zero()
                || source.actions.is_empty()
                || source.actions.len() > 128
            {
                return Err(TemporalFoldError::StructuralZeroSource);
            }
            cells = cells
                .checked_add(source.actions.len())
                .filter(|count| *count <= 262_144)
                .ok_or(TemporalFoldError::RowLimit)?;
            let mut source = source.clone();
            source.actions.sort_by(|a, b| a.action_id.cmp(&b.action_id));
            let mut seen = BTreeSet::new();
            let mut sums = [0_u128; 3];
            for action in &source.actions {
                if !seen.insert(&action.action_id)
                    || (action.behavior == ProbabilityQ32::ZERO
                        && (action.baseline != ProbabilityQ32::ZERO
                            || action.candidate != ProbabilityQ32::ZERO))
                {
                    return Err(TemporalFoldError::StructuralZeroSource);
                }
                for (sum, p) in
                    sums.iter_mut()
                        .zip([action.behavior, action.baseline, action.candidate])
                {
                    *sum += u128::from(p.raw());
                }
            }
            if sums != [1_u128 << 32; 3]
                || ordered.insert(source.decision_id.clone(), source).is_some()
            {
                return Err(TemporalFoldError::StructuralZeroSource);
            }
        }
        let mut bytes = b"hepta.ope.DoublyRobustStructuralZeroV1.source.v1".to_vec();
        for source in ordered.values() {
            push_id(&mut bytes, &source.decision_id);
            bytes.extend_from_slice(source.original_source_digest.as_array());
            bytes.extend_from_slice(&(source.actions.len() as u64).to_be_bytes());
            for action in &source.actions {
                push_id(&mut bytes, &action.action_id);
                for p in [action.behavior, action.baseline, action.candidate] {
                    bytes.extend_from_slice(&p.raw().to_be_bytes());
                }
            }
        }
        Ok(Self {
            sources: ordered,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn source_digest(&self) -> Digest32 {
        self.digest
    }

    /// Revalidate the current complete source before fitting. Changing either
    /// policy, its behavior support, or its original source invalidates the seal.
    pub fn fit(
        &self,
        plan: &TemporalFoldPlan,
        training: &[OutcomeTrainingSample],
        targets: &[HeldOutTarget],
        current_sources: &[DoublyRobustPolicySourceV1],
    ) -> Result<TemporalFoldReceipt, TemporalFoldError> {
        if Self::freeze(current_sources)? != *self || targets.len() != self.sources.len() {
            return Err(TemporalFoldError::StructuralZeroSource);
        }
        let mut seen = BTreeSet::new();
        for target in targets {
            let source = self
                .sources
                .get(&target.decision_id)
                .ok_or(TemporalFoldError::StructuralZeroSource)?;
            let actions: BTreeSet<_> = target.actions.iter().collect();
            if !seen.insert(&target.decision_id)
                || actions.len() != target.actions.len()
                || actions != source.actions.iter().map(|a| &a.action_id).collect()
            {
                return Err(TemporalFoldError::StructuralZeroSource);
            }
        }
        crate::temporal_fold::fit_temporal_fold_inner(plan, training, targets, Some(self))
    }

    pub(crate) fn is_zero(&self, decision: &StableId, action: &StableId) -> bool {
        self.sources.get(decision).is_some_and(|source| {
            source.actions.iter().any(|a| {
                &a.action_id == action
                    && a.behavior == ProbabilityQ32::ZERO
                    && a.baseline == ProbabilityQ32::ZERO
                    && a.candidate == ProbabilityQ32::ZERO
            })
        })
    }
}

#[cfg(test)]
#[path = "structural_zero_tests.rs"]
mod tests;
