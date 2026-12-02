use crate::checked_ratio::require;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use crate::input::validate_policy;
use crate::input::validate_shared;
use crate::input::validate_shared_action_intersections;
use crate::input::PolicyInput;
use crate::input::SharedDag;
use std::cmp::Ordering;

#[derive(Clone, Debug)]
pub struct RowEnvelope {
    pub index: usize,
    pub residual: R,
    pub local_bound: R,
    pub total_error: R,
}
#[derive(Clone, Debug)]
pub struct Envelope {
    /// Rows are in the declared topological order on successful return.
    pub rows: Vec<RowEnvelope>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Decision {
    StrictlyPositive,
    NonInferior,
    Inconclusive,
}

#[derive(Clone, Debug)]
pub struct Certificate {
    pub initial_index: usize,
    pub candidate: Envelope,
    pub keep: Envelope,
    pub stored_difference: R,
    pub lower_bound: R,
    pub decision: Decision,
    /// The implementation does not estimate or authenticate external bounds.
    pub external_model_premises_verified: bool,
    pub production_authorization: bool,
}
#[derive(Clone, Debug, Default)]
pub struct Work {
    pub binary64_import_attempts: usize,
    pub nominal_products_attempted: usize,
    pub error_products_attempted: usize,
    pub upper_products_attempted: usize,
    pub completed_rows: usize,
}
#[derive(Clone, Debug)]
pub struct Progress {
    pub stage: &'static str,
    /// Completed rows only, in reverse-topological completion order.
    pub candidate_rows: Vec<RowEnvelope>,
    pub keep_rows: Vec<RowEnvelope>,
    pub work: Work,
    pub returned_certificate: bool,
}
impl Default for Progress {
    fn default() -> Self {
        Self {
            stage: "NOT_STARTED",
            candidate_rows: Vec::new(),
            keep_rows: Vec::new(),
            work: Work::default(),
            returned_certificate: false,
        }
    }
}
fn absolute(x: R) -> Check<R> {
    if x.nonnegative() {
        Ok(x)
    } else {
        x.neg()
    }
}

fn envelope(
    p: &PolicyInput,
    v: &[R],
    candidate: bool,
    budget: &dyn Fn() -> Check<()>,
    progress: &mut Progress,
) -> Check<Envelope> {
    let n = v.len();
    let mut errors = vec![R::ZERO; n];
    let mut rows = Vec::with_capacity(n);
    for i in (0..n).rev() {
        budget()?;
        let mut eta = p.reward_hat[i].sub(v[i])?;
        let mut ev = R::ZERO;
        for j in i + 1..n {
            budget()?;
            progress.work.nominal_products_attempted += 1;
            eta = eta.add(p.transition_hat[i][j].mul(v[j])?)?;
            progress.work.error_products_attempted += 1;
            ev = ev.add(p.transition_error[i][j].mul(absolute(v[j])?)?)?;
        }
        let local = p.reward_error[i].add(ev)?.add(absolute(eta)?)?;
        let mut error = local;
        for j in i + 1..n {
            budget()?;
            progress.work.upper_products_attempted += 1;
            error = error.add(p.transition_upper[i][j].mul(errors[j])?)?;
        }
        require(error.nonnegative(), "INTERNAL_NEGATIVE_ENVELOPE")?;
        errors[i] = error;
        let row = RowEnvelope {
            index: i,
            residual: eta,
            local_bound: local,
            total_error: error,
        };
        rows.push(row.clone());
        if candidate {
            progress.candidate_rows.push(row);
        } else {
            progress.keep_rows.push(row);
        }
        progress.work.completed_rows += 1;
    }
    rows.reverse();
    Ok(Envelope { rows })
}

/// Produce only a conditional mathematical certificate. A negative lower bound
/// is inconclusive, not proof of regression. Missing premises or arithmetic
/// failure return Err and leave completed progress rows available to the caller.
/// Progress must be fresh; an already used record cannot hide a prior attempt.
pub fn certify(
    dag: &SharedDag,
    candidate: &PolicyInput,
    keep: &PolicyInput,
    budget: &dyn Fn() -> Check<()>,
    progress: &mut Progress,
) -> Check<Certificate> {
    require(
        progress.stage == "NOT_STARTED"
            && progress.candidate_rows.is_empty()
            && progress.keep_rows.is_empty()
            && !progress.returned_certificate
            && progress.work.completed_rows == 0
            && progress.work.binary64_import_attempts == 0
            && progress.work.nominal_products_attempted == 0
            && progress.work.error_products_attempted == 0
            && progress.work.upper_products_attempted == 0,
        "PROGRESS_MUST_BE_FRESH",
    )?;
    progress.stage = "ADMISSION";
    let n = validate_shared(dag, budget)?;
    let candidate_v = validate_policy(
        dag,
        candidate,
        n,
        budget,
        &mut progress.work.binary64_import_attempts,
    )?;
    let keep_v = validate_policy(
        dag,
        keep,
        n,
        budget,
        &mut progress.work.binary64_import_attempts,
    )?;
    validate_shared_action_intersections(candidate, keep, n, budget)?;
    progress.stage = "CANDIDATE_ENVELOPE";
    let candidate_e = envelope(candidate, &candidate_v, true, budget, progress)?;
    progress.stage = "KEEP_ENVELOPE";
    let keep_e = envelope(keep, &keep_v, false, budget, progress)?;
    progress.stage = "FINAL_COMPARISON";
    budget()?;
    let root = dag.initial_index;
    let g = candidate_v[root].sub(keep_v[root])?;
    let lower = g
        .sub(candidate_e.rows[root].total_error)?
        .sub(keep_e.rows[root].total_error)?;
    let decision = match lower.cmp(R::ZERO)? {
        Ordering::Greater => Decision::StrictlyPositive,
        Ordering::Equal => Decision::NonInferior,
        Ordering::Less => Decision::Inconclusive,
    };
    let certificate = Certificate {
        initial_index: root,
        candidate: candidate_e,
        keep: keep_e,
        stored_difference: g,
        lower_bound: lower,
        decision,
        external_model_premises_verified: false,
        production_authorization: false,
    };
    // A final budget error retains rows but never marks the certificate returned.
    budget()?;
    progress.stage = "RETURNED";
    progress.returned_certificate = true;
    Ok(certificate)
}
