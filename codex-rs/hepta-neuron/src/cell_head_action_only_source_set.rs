//! Explicit multi-source algebra, preserving every original source context.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::time::Instant;

use super::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
use super::CellHeadActionOnlyStatisticsV1;
use super::CellHeadEvaluationV1;
use super::CellHeadFitReceiptV1;
use super::CellHeadFitSampleV1;
use super::CellHeadFitV1;
use super::CellHeadRidgeError;
use super::CellHeadRidgePlanV1;
use super::CellHeadV1;
use super::RowIdentity;
use super::TargetChannels;
use super::core::MomentView;
use super::core::StatisticsObjective;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellHeadArtifactV1;
use crate::CellScopeV1;
use codex_hepta_types::Digest32;

pub const CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1: &str =
    "cell-head-action-only-onehot-source-set-i128-f64-q24-v1";
const MAX_SOURCES: usize = 16;
const MAX_ROWS: usize = 256;

/// Unit-weight SUM-ridge over at most 16 declared source contexts and 256 rows.
/// Every contribution retains its original source scope. The common parent,
/// feature ABI, consumer scope, route, action semantics and target recipe must
/// match exactly. No source identity, consent, independence or label truth is
/// authenticated here. Re-identifying one event cannot be detected from hashes.
///
/// This separate profile never relaxes single-source merge or reuses its
/// qualification. Construction/aggregation costs precede the fit budget. No
/// wire format, durable owner, source admission or runtime adoption is provided.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlySourceSetV1 {
    sources: Vec<CellHeadActionOnlyStatisticsV1>,
    rows: Vec<RowIdentity>,
    gram_q48: Vec<i128>,
    rhs_q48: Vec<i128>,
    context_digest: Digest32,
}

impl CellHeadActionOnlySourceSetV1 {
    /// Accept only privately constructed original contributions, never arbitrary
    /// matrices or persisted feature vectors. Validate all borrowed identities
    /// and bounds before cloning any contribution or allocating aggregate moments.
    /// Shards from the same source are normalized using the original strict merge.
    pub fn from_contributions(
        contributions: &[CellHeadActionOnlyStatisticsV1],
    ) -> Result<Self, CellHeadRidgeError> {
        if contributions.is_empty() || contributions.len() > MAX_ROWS {
            return Err(CellHeadRidgeError::Samples);
        }
        let first = &contributions[0];
        let mut contexts = BTreeSet::new();
        let mut ids = BTreeSet::new();
        for contribution in contributions {
            if first.parent != contribution.parent
                || first.binding != contribution.binding
                || first.head_scope != contribution.head_scope
                || first.supervision.route_policy_digest
                    != contribution.supervision.route_policy_digest
                || first.supervision.action_semantics_digest
                    != contribution.supervision.action_semantics_digest
                || first.supervision.target_recipe_digest
                    != contribution.supervision.target_recipe_digest
            {
                return Err(CellHeadRidgeError::Binding);
            }
            contexts.insert(contribution.context_digest.into_array());
            if contexts.len() > MAX_SOURCES
                || contribution.rows.len() > MAX_ROWS - ids.len()
                || contribution
                    .rows
                    .iter()
                    .any(|row| !ids.insert(row.row_id.into_array()))
            {
                return Err(CellHeadRidgeError::Samples);
            }
        }
        let mut ordered: Vec<_> = contributions.iter().collect();
        ordered.sort_by_key(|source| source.context_digest.into_array());
        let mut sources: Vec<CellHeadActionOnlyStatisticsV1> = Vec::new();
        for contribution in ordered {
            if let Some(last) = sources.last_mut()
                && last.context_digest == contribution.context_digest
            {
                last.merge(contribution)?;
            } else {
                sources.push(contribution.clone());
            }
        }
        let mut source_bytes = Vec::with_capacity(8 + sources.len() * 64);
        source_bytes.extend_from_slice(&(sources.len() as u64).to_be_bytes());
        for source in &sources {
            source_bytes.extend_from_slice(source.context_digest.as_array());
            source_bytes.extend_from_slice(source.digest().as_array());
        }
        let context_digest = Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1.as_bytes(),
            &source_bytes,
        ]);
        let mut result = Self {
            rows: sources[0].rows.clone(),
            gram_q48: sources[0].gram_q48.clone(),
            rhs_q48: sources[0].rhs_q48.clone(),
            sources,
            context_digest,
        };
        // Only this explicit profile combines source contexts. Original source
        // objects and their own context/digest remain unchanged in `sources`.
        for source in &result.sources[1..] {
            let data = result.moments().merge(MomentView {
                objective: StatisticsObjective::SourceSetOneHot { context_digest },
                ..source.moments()
            })?;
            result.rows = data.rows;
            result.gram_q48 = data.gram_q48;
            result.rhs_q48 = data.rhs_q48;
        }
        Ok(result)
    }

    /// Canonical source scopes and original declared interpretations. Different
    /// runs/principals remain distinct; no source is relabeled as the consumer.
    pub fn source_contexts(&self) -> impl ExactSizeIterator<Item = &CellActionHeadTrainingSpecV1> {
        self.sources.iter().map(|source| &source.supervision)
    }

    /// Exact normalized source contributions, retaining their full private row
    /// ownership and original content commitments for independent host readback.
    pub fn contributions(&self) -> &[CellHeadActionOnlyStatisticsV1] {
        &self.sources
    }

    /// Private normalized membership for descriptive row export, not authority.
    pub(crate) fn row_contexts(&self) -> BTreeMap<Digest32, Digest32> {
        self.sources
            .iter()
            .flat_map(|source| {
                source
                    .rows
                    .iter()
                    .map(move |row| (row.row_id, source.context_digest))
            })
            .collect()
    }

    /// Descriptive export from the complete actual normalized private object.
    /// Consumers must cold-validate these values; no inverse constructor exists.
    pub(crate) fn observations(
        &self,
    ) -> crate::cell_head_source_set_observations::SourceSetObservation {
        use crate::cell_head_source_set_observations::SourceObservation;
        use crate::cell_head_source_set_observations::SourceSetObservation;
        use crate::cell_head_source_set_observations::source_spec;
        let rows = |values: &[RowIdentity]| {
            values
                .iter()
                .map(|row| {
                    (
                        row.row_id.into_array(),
                        row.input_digest.into_array(),
                        row.content_digest.into_array(),
                    )
                })
                .collect()
        };
        SourceSetObservation {
            profile: CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1.to_owned(),
            context: self.context_digest.into_array(),
            digest: self.digest().into_array(),
            sources: self
                .sources
                .iter()
                .map(|source| SourceObservation {
                    context: source.context_digest.into_array(),
                    digest: source.digest().into_array(),
                    supervision: source_spec(&source.supervision),
                    rows: rows(&source.rows),
                    gram_q48: source.gram_q48.clone(),
                    rhs_q48: source.rhs_q48.clone(),
                })
                .collect(),
            rows: rows(&self.rows),
            gram_q48: self.gram_q48.clone(),
            rhs_q48: self.rhs_q48.clone(),
        }
    }

    /// Remove an exact subset from its original source context. Full source
    /// removal also removes that context; removing the final source returns
    /// None. The remaining source commitments and moments are canonically
    /// rebuilt, so subtraction order cannot relabel or retain withdrawn rows.
    /// Unknown contexts, changed row content and repeated removal are rejected
    /// before cloning the retained source set. Neither input is mutated.
    /// This is numerical withdrawal only: the host must authenticate authority,
    /// persist the new lineage and invalidate any affected published artifacts.
    /// The fixed parent prior and encoder are unchanged and can still contain
    /// earlier influence from that source; this does not establish unlearning.
    pub fn subtract(
        &self,
        contribution: &CellHeadActionOnlyStatisticsV1,
    ) -> Result<Option<Self>, CellHeadRidgeError> {
        let index = self
            .sources
            .binary_search_by_key(&contribution.context_digest.into_array(), |source| {
                source.context_digest.into_array()
            })
            .map_err(|_| CellHeadRidgeError::Binding)?;
        let remainder = self.sources[index].subtract(contribution)?;
        let mut sources = self.sources.clone();
        if let Some(remainder) = remainder {
            sources[index] = remainder;
        } else {
            sources.remove(index);
        }
        if sources.is_empty() {
            Ok(None)
        } else {
            Self::from_contributions(&sources).map(Some)
        }
    }

    pub fn context_digest(&self) -> Digest32 {
        self.context_digest
    }

    pub fn digest(&self) -> Digest32 {
        self.moments().digest()
    }

    /// Check the complete original union, preserving the privately constructed
    /// row-to-source assignment committed by this set. A new assignment is a
    /// different context even when its aggregate moments happen to be equal.
    /// This validates content only; the host must admit every original source.
    pub(crate) fn validate_update_inputs(
        &self,
        binding: &CellActionHeadBindingV1,
        head_scope: &CellScopeV1,
        parent: &CellHeadArtifactV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<(), CellHeadRidgeError> {
        let first = &self.sources[0];
        if first.parent != *parent.head()
            || first.binding != *binding
            || first.head_scope != *head_scope
        {
            return Err(CellHeadRidgeError::Binding);
        }
        crate::cell_head_ridge::validate_samples_for_targets(
            parent.head(),
            samples,
            TargetChannels::ActionOnlyOneHot,
        )?;
        let mut rows: Vec<_> = samples
            .iter()
            .map(|sample| {
                RowIdentity::from_sample(sample, CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1)
            })
            .collect();
        rows.sort_by_key(|row| row.row_id.into_array());
        if self.rows != rows {
            return Err(CellHeadRidgeError::Samples);
        }
        Ok(())
    }

    /// Solve the union objective, adding the common parent's prior once. Value,
    /// uncertainty and threshold parameters stay frozen. Numerical equivalence
    /// to pooled data is not evidence of cross-user benefit or safe adoption.
    pub fn fit(
        &self,
        parent: &CellHeadV1,
        plan: &CellHeadRidgePlanV1,
    ) -> Result<CellHeadActionOnlySourceSetFitV1, CellHeadRidgeError> {
        Ok(CellHeadActionOnlySourceSetFitV1 {
            inner: self.moments().fit(parent, plan, Instant::now())?,
            context_digest: self.context_digest,
        })
    }

    fn moments(&self) -> MomentView<'_> {
        MomentView {
            parent: &self.sources[0].parent,
            rows: &self.rows,
            gram_q48: &self.gram_q48,
            rhs_q48: &self.rhs_q48,
            objective: StatisticsObjective::SourceSetOneHot {
                context_digest: self.context_digest,
            },
        }
    }
}

/// Separate source-set profile, never a single-source qualification receipt.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CellHeadActionOnlySourceSetFitReceiptV1<'a> {
    pub profile: &'static str,
    pub context_digest: Digest32,
    pub fit: &'a CellHeadFitReceiptV1,
}

#[derive(Clone, Debug)]
pub struct CellHeadActionOnlySourceSetFitV1 {
    inner: CellHeadFitV1,
    context_digest: Digest32,
}

impl CellHeadActionOnlySourceSetFitV1 {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.inner.artifact()
    }

    pub fn receipt(&self) -> CellHeadActionOnlySourceSetFitReceiptV1<'_> {
        CellHeadActionOnlySourceSetFitReceiptV1 {
            profile: CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1,
            context_digest: self.context_digest,
            fit: self.inner.receipt(),
        }
    }

    /// The original held-out evaluator excludes all source rows and inputs.
    /// Source-population independence is a separate host/evaluation requirement.
    pub fn evaluate_holdout(
        &self,
        head: &CellHeadV1,
        samples: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadEvaluationV1, CellHeadRidgeError> {
        self.inner
            .evaluate_for_targets(head, samples, TargetChannels::ActionOnlyOneHot)
    }
}
