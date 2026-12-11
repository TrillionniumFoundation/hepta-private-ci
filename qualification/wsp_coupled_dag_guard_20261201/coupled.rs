//! Proposed same-physical-action refinement. The original guard runs first.
//! Declarations about a real common physical model remain external premises.
use crate::checked_ratio::require;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use crate::guard::Certificate as OriginalCertificate;
use crate::guard::Decision;
use crate::guard::{self};
use crate::input::from_binary64_bits;
use crate::input::PolicyInput;
use crate::input::SavedValues;
use crate::input::SharedDag;
use std::cmp::Ordering;

/// Caller declarations, not empirical assertions proved by this module.
/// Matching integer action identifiers alone does not establish these facts.
#[derive(Clone, Debug)]
pub struct PhysicalSharedActionPremises {
    pub common_state_action_reward_including_fees: bool,
    pub common_state_action_transition_row: bool,
    pub common_physical_successor_coordinates: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Interval {
    pub lower: R,
    pub upper: R,
}

#[derive(Clone, Debug)]
pub struct DifferenceRow {
    pub index: usize,
    pub same_declared_action: bool,
    pub stored_difference: R,
    pub original: Interval,
    pub propagated: Option<Interval>,
    pub refined: Interval,
}

/// Only completed logical operations are retained here, not every intermediate
/// integer multiplication inside R. A missing value was not observed complete.
#[derive(Clone, Copy, Debug)]
pub struct PartialRow {
    pub index: usize,
    pub same_declared_action: bool,
    pub stored_difference: Option<R>,
    pub original_lower: Option<R>,
    pub original_upper: Option<R>,
    pub attempted_successor: Option<usize>,
    pub observed_sums: Interval,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct Work {
    pub original_guard_calls_attempted: usize,
    pub additional_passes_attempted: usize,
    pub saved_exact_values_read: usize,
    pub saved_binary64_import_attempts: usize,
    pub rows_attempted: usize,
    pub differences_attempted: usize,
    pub original_lowers_attempted: usize,
    pub original_uppers_attempted: usize,
    pub shared_rows_attempted: usize,
    pub different_action_rows_retained: usize,
    pub common_transition_entries_attempted: usize,
    pub lower_products_attempted: usize,
    pub upper_products_attempted: usize,
    pub lower_uses_upper_endpoint: usize,
    pub upper_uses_lower_endpoint: usize,
    pub intersections_attempted: usize,
    pub completed_rows: usize,
}

/// Private fields prevent a callback or caller from replacing the internally
/// verified inputs/envelopes through this record. A new Default is a new caller
/// attempt; durable execution identity remains the outer owner's responsibility.
#[derive(Clone, Debug)]
pub struct Progress {
    stage: &'static str,
    original_progress: guard::Progress,
    original_certificate: Option<OriginalCertificate>,
    original_completed: bool,
    current_row_index: Option<usize>,
    partial_row: Option<PartialRow>,
    completed_rows: Vec<DifferenceRow>,
    work: Work,
    returned_coupled_certificate: bool,
}
impl Default for Progress {
    fn default() -> Self {
        Self {
            stage: "NOT_STARTED",
            original_progress: guard::Progress::default(),
            original_certificate: None,
            original_completed: false,
            current_row_index: None,
            partial_row: None,
            completed_rows: Vec::new(),
            work: Work::default(),
            returned_coupled_certificate: false,
        }
    }
}
impl Progress {
    pub fn stage(&self) -> &'static str {
        self.stage
    }
    pub fn original_progress(&self) -> &guard::Progress {
        &self.original_progress
    }
    pub fn original_certificate(&self) -> Option<&OriginalCertificate> {
        self.original_certificate.as_ref()
    }
    pub fn original_completed(&self) -> bool {
        self.original_completed
    }
    pub fn current_row_index(&self) -> Option<usize> {
        self.current_row_index
    }
    pub fn partial_row(&self) -> Option<&PartialRow> {
        self.partial_row.as_ref()
    }
    pub fn completed_rows(&self) -> &[DifferenceRow] {
        &self.completed_rows
    }
    pub fn work(&self) -> &Work {
        &self.work
    }
    pub fn returned_coupled_certificate(&self) -> bool {
        self.returned_coupled_certificate
    }
    fn fresh(&self) -> bool {
        self.stage == "NOT_STARTED"
            && self.original_progress.stage == "NOT_STARTED"
            && self.original_certificate.is_none()
            && !self.original_completed
            && self.current_row_index.is_none()
            && self.partial_row.is_none()
            && self.completed_rows.is_empty()
            && self.work == Work::default()
            && !self.returned_coupled_certificate
    }
}

#[derive(Clone, Debug)]
pub struct CoupledCertificate {
    pub initial_index: usize,
    pub original: OriginalCertificate,
    /// Successful rows in the common forward topological order.
    pub rows: Vec<DifferenceRow>,
    pub lower_bound: R,
    pub upper_bound: R,
    pub decision: Decision,
    pub physical_shared_action_semantics_verified: bool,
    pub external_model_premises_verified: bool,
    pub production_authorization: bool,
}

/// This type and its constructor are private. It is never received from a
/// caller or reconstructed from a caller-constructible Certificate. Immutable
/// input borrows last for the whole new pass; only this original invocation
/// supplies its completed envelopes.
struct VerifiedPair<'a> {
    dag: &'a SharedDag,
    candidate: &'a PolicyInput,
    keep: &'a PolicyInput,
    original: OriginalCertificate,
}
impl<'a> VerifiedPair<'a> {
    fn construct(
        dag: &'a SharedDag,
        candidate: &'a PolicyInput,
        keep: &'a PolicyInput,
        premises: &PhysicalSharedActionPremises,
        budget: &dyn Fn(&'static str) -> Check<()>,
        progress: &mut Progress,
    ) -> Check<Self> {
        progress.stage = "ORIGINAL_GUARD";
        progress.work.original_guard_calls_attempted += 1;
        let old_budget = || budget("ORIGINAL_GUARD");
        let original = guard::certify(
            dag,
            candidate,
            keep,
            &old_budget,
            &mut progress.original_progress,
        )?;
        // A new-pass error never erases this already returned old certificate.
        progress.original_certificate = Some(original.clone());
        progress.original_completed = true;
        progress.stage = "COUPLING_PREMISES";
        budget("COUPLING_PREMISES")?;
        require(
            premises.common_state_action_reward_including_fees,
            "MISSING_PHYSICAL_SHARED_REWARD_AND_FEE_DECLARATION",
        )?;
        require(
            premises.common_state_action_transition_row,
            "MISSING_PHYSICAL_SHARED_TRANSITION_DECLARATION",
        )?;
        require(
            premises.common_physical_successor_coordinates,
            "MISSING_COMMON_PHYSICAL_SUCCESSOR_COORDINATES",
        )?;
        Ok(Self {
            dag,
            candidate,
            keep,
            original,
        })
    }

    fn saved_value(&self, candidate: bool, index: usize, progress: &mut Progress) -> Check<R> {
        let saved = if candidate {
            &self.candidate.saved
        } else {
            &self.keep.saved
        };
        match saved {
            SavedValues::ExactRationals(values) => {
                progress.work.saved_exact_values_read += 1;
                values
                    .get(index)
                    .copied()
                    .ok_or_else(|| "INTERNAL_SAVED_SHAPE".to_owned())
            }
            SavedValues::Binary64Words(words) => {
                progress.work.saved_binary64_import_attempts += 1;
                let word = words
                    .get(index)
                    .ok_or_else(|| "INTERNAL_SAVED_SHAPE".to_owned())?;
                from_binary64_bits(*word)
            }
        }
    }
}

fn minimum(a: R, b: R) -> Check<R> {
    Ok(if a.cmp(b)? == Ordering::Greater { b } else { a })
}
fn maximum(a: R, b: R) -> Check<R> {
    Ok(if a.cmp(b)? == Ordering::Less { b } else { a })
}
fn common_transition(pair: &VerifiedPair<'_>, i: usize, j: usize) -> Check<Interval> {
    let e = pair.candidate;
    let k = pair.keep;
    let lower = maximum(
        R::ZERO,
        maximum(
            e.transition_hat[i][j].sub(e.transition_error[i][j])?,
            k.transition_hat[i][j].sub(k.transition_error[i][j])?,
        )?,
    )?;
    let upper = minimum(
        minimum(
            e.transition_upper[i][j],
            e.transition_hat[i][j].add(e.transition_error[i][j])?,
        )?,
        minimum(
            k.transition_upper[i][j],
            k.transition_hat[i][j].add(k.transition_error[i][j])?,
        )?,
    )?;
    require(
        lower.cmp(upper)? != Ordering::Greater,
        "INTERNAL_DISJOINT_COMMON_TRANSITION",
    )?;
    Ok(Interval { lower, upper })
}

/// Runs the original residual-aware guard once, then only the minimal
/// same-action difference pass. Different actions keep their old interval.
/// No external old Certificate or error vector is accepted.
///
/// The stage-labelled budget must cover the entire call, including ORIGINAL_GUARD.
/// Labels permit a caller to retain truthful phase costs; they are not permission
/// to reset an overall budget. A failed new pass returns Err with old completion
/// and completed new rows retained separately. No policy or input is modified.
pub fn certify_coupled(
    dag: &SharedDag,
    candidate: &PolicyInput,
    keep: &PolicyInput,
    premises: &PhysicalSharedActionPremises,
    budget: &dyn Fn(&'static str) -> Check<()>,
    progress: &mut Progress,
) -> Check<CoupledCertificate> {
    require(progress.fresh(), "COUPLED_PROGRESS_MUST_BE_FRESH")?;
    let pair = VerifiedPair::construct(dag, candidate, keep, premises, budget, progress)?;
    let n = pair.dag.state_ids.len();
    let mut intervals: Vec<Option<Interval>> = vec![None; n];
    progress.work.additional_passes_attempted += 1;
    for i in (0..n).rev() {
        progress.stage = "COUPLED_ROW";
        progress.current_row_index = Some(i);
        progress.work.rows_attempted += 1;
        budget("COUPLED_ROW")?;
        let same = pair.candidate.actions[i] == pair.keep.actions[i];
        let mut partial = PartialRow {
            index: i,
            same_declared_action: same,
            stored_difference: None,
            original_lower: None,
            original_upper: None,
            attempted_successor: None,
            observed_sums: Interval {
                lower: R::ZERO,
                upper: R::ZERO,
            },
        };
        progress.partial_row = Some(partial);
        progress.stage = "SAVED_VALUES";
        budget("SAVED_VALUES")?;
        let ve = pair.saved_value(true, i, progress)?;
        let vk = pair.saved_value(false, i, progress)?;
        progress.stage = "BASE_DIFFERENCE";
        progress.work.differences_attempted += 1;
        let g = ve.sub(vk)?;
        partial.stored_difference = Some(g);
        progress.partial_row = Some(partial);
        let ee = pair.original.candidate.rows[i].total_error;
        let ek = pair.original.keep.rows[i].total_error;
        progress.stage = "BASE_LOWER";
        progress.work.original_lowers_attempted += 1;
        let lo0 = g.sub(ee)?.sub(ek)?;
        partial.original_lower = Some(lo0);
        progress.partial_row = Some(partial);
        progress.stage = "BASE_UPPER";
        progress.work.original_uppers_attempted += 1;
        let hi0 = g.add(ee)?.add(ek)?;
        partial.original_upper = Some(hi0);
        progress.partial_row = Some(partial);
        require(
            lo0.cmp(hi0)? != Ordering::Greater,
            "INTERNAL_OLD_INTERVAL_ORDER",
        )?;
        let original = Interval {
            lower: lo0,
            upper: hi0,
        };

        let (propagated, refined) = if !same {
            progress.work.different_action_rows_retained += 1;
            (None, original)
        } else {
            progress.work.shared_rows_attempted += 1;
            for j in i + 1..n {
                progress.stage = "COUPLED_EDGE";
                partial.attempted_successor = Some(j);
                progress.partial_row = Some(partial);
                budget("COUPLED_EDGE")?;
                progress.work.common_transition_entries_attempted += 1;
                let p = common_transition(&pair, i, j)?;
                let child =
                    intervals[j].ok_or_else(|| "INTERNAL_INCOMPLETE_CHILD_INTERVAL".to_owned())?;
                let lp = if child.lower.nonnegative() {
                    p.lower
                } else {
                    progress.work.lower_uses_upper_endpoint += 1;
                    p.upper
                };
                let up = if child.upper.nonnegative() {
                    p.upper
                } else {
                    progress.work.upper_uses_lower_endpoint += 1;
                    p.lower
                };
                progress.stage = "LOWER_PRODUCT";
                progress.work.lower_products_attempted += 1;
                let term_lo = lp.mul(child.lower)?;
                progress.stage = "LOWER_SUM";
                partial.observed_sums.lower = partial.observed_sums.lower.add(term_lo)?;
                progress.partial_row = Some(partial);
                progress.stage = "UPPER_PRODUCT";
                progress.work.upper_products_attempted += 1;
                let term_hi = up.mul(child.upper)?;
                progress.stage = "UPPER_SUM";
                partial.observed_sums.upper = partial.observed_sums.upper.add(term_hi)?;
                progress.partial_row = Some(partial);
            }
            progress.stage = "INTERSECTION";
            progress.work.intersections_attempted += 1;
            let interval = Interval {
                lower: maximum(original.lower, partial.observed_sums.lower)?,
                upper: minimum(original.upper, partial.observed_sums.upper)?,
            };
            require(
                interval.lower.cmp(interval.upper)? != Ordering::Greater,
                "EMPTY_COUPLED_INTERSECTION",
            )?;
            (Some(partial.observed_sums), interval)
        };
        intervals[i] = Some(refined);
        progress.completed_rows.push(DifferenceRow {
            index: i,
            same_declared_action: same,
            stored_difference: g,
            original,
            propagated,
            refined,
        });
        progress.work.completed_rows += 1;
        progress.partial_row = None;
    }
    progress.current_row_index = None;
    progress.stage = "COUPLED_FINAL";
    budget("COUPLED_FINAL")?;
    let root = pair.dag.initial_index;
    let mut rows = progress.completed_rows.clone();
    rows.reverse();
    require(
        rows[root].original.lower == pair.original.lower_bound
            && rows[root].stored_difference == pair.original.stored_difference,
        "OLD_ROOT_RECONCILIATION",
    )?;
    let root_interval =
        intervals[root].ok_or_else(|| "INTERNAL_MISSING_ROOT_INTERVAL".to_owned())?;
    let decision = match root_interval.lower.cmp(R::ZERO)? {
        Ordering::Greater => Decision::StrictlyPositive,
        Ordering::Equal => Decision::NonInferior,
        Ordering::Less => Decision::Inconclusive,
    };
    let certificate = CoupledCertificate {
        initial_index: root,
        original: pair.original.clone(),
        rows,
        lower_bound: root_interval.lower,
        upper_bound: root_interval.upper,
        decision,
        physical_shared_action_semantics_verified: false,
        external_model_premises_verified: false,
        production_authorization: false,
    };
    progress.stage = "COUPLED_RETURN";
    budget("COUPLED_RETURN")?;
    progress.returned_coupled_certificate = true;
    progress.stage = "RETURNED";
    Ok(certificate)
}
