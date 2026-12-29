//! Connect the actual immutable native Head to the completed graph's SAME
//! private work account. The numeric seed remains a caller claim; there is no
//! invented terminal-assessor/law VJP, Encoder execution, or adoption authority.

#[path = "riccati_feature_layout_pullback.rs"]
mod feature_layout;
pub use feature_layout::RiccatiFeatureLayoutPullbackErrorV1;
pub use feature_layout::RiccatiFeatureLayoutPullbackProgressV1;

use super::EpisodeRiccatiGraphV1;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use codex_hepta_neuron::LoadedTaskHeadV1;
use codex_hepta_neuron::TASK_HEAD_PULLBACK_METADATA_UNITS_V1;
use codex_hepta_neuron::TaskFeatureIdentityV1;
use codex_hepta_neuron::TaskHeadPullbackErrorV1;
use codex_hepta_neuron::TaskHeadPullbackProgressV1;
use codex_hepta_neuron::TaskHeadPullbackSeedV1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiccatiTaskHeadPullbackErrorV1 {
    ReusedAttempt,
    IncompleteGraph,
    Binding,
    Unwound,
    Numeric(TaskHeadPullbackErrorV1),
    Work(EpisodeWorkFailureV1),
}
impl fmt::Display for RiccatiTaskHeadPullbackErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiTaskHeadPullbackErrorV1 {}

/// Only this outer completed() includes the same-account final checkpoint.
/// A completed numeric mechanism in an outer failed attempt is retained evidence,
/// not admission to use the pullback or to change a model or a utility parameter.
#[derive(Debug, Default)]
pub struct RiccatiTaskHeadPullbackProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    graph_digest: Option<Digest32>,
    numeric: TaskHeadPullbackProgressV1,
    account: Option<EpisodeWorkAccountV1>,
    counter_identity: Option<u64>,
    layout_started: bool,
    charged_work_units: u64,
    first_error: Option<RiccatiTaskHeadPullbackErrorV1>,
}
impl RiccatiTaskHeadPullbackProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn graph_digest(&self) -> Option<Digest32> {
        self.graph_digest
    }
    pub fn numeric_progress(&self) -> &TaskHeadPullbackProgressV1 {
        &self.numeric
    }
    pub fn charged_work_units(&self) -> u64 {
        self.charged_work_units
    }
    /// A caught unwind retains the admitted work and numeric prefix. A prior
    /// recorded error takes precedence over this incomplete-attempt marker.
    pub fn first_error(&self) -> Option<RiccatiTaskHeadPullbackErrorV1> {
        self.first_error.or(self
            .in_flight
            .then_some(RiccatiTaskHeadPullbackErrorV1::Unwound))
    }
}

struct AttemptGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for AttemptGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound task Head pullback"));
        }
    }
}

impl EpisodeRiccatiGraphV1 {
    /// One actual predict and a bitwise replay, then an opt-in anchored real
    /// pullback. The private completed primal and account identity are checked;
    /// neither one proves the caller supplied the correct terminal/law seed.
    pub fn continuous_native_task_head_pullback(
        &mut self,
        head: &LoadedTaskHeadV1,
        features: &[f32],
        identity: &TaskFeatureIdentityV1,
        present_mask: u8,
        seed: &TaskHeadPullbackSeedV1,
        output: &mut RiccatiTaskHeadPullbackProgressV1,
    ) -> Result<(), RiccatiTaskHeadPullbackErrorV1> {
        use RiccatiTaskHeadPullbackErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let initial = self.counter.spent();
        let mut guard = AttemptGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = (|| {
            self.counter.charge(1).map_err(Failure::Work)?;
            output.charged_work_units = self.counter.spent() - initial;
            if !self.progress.completed || self.progress.first_error.is_some() {
                return Err(Failure::IncompleteGraph);
            }
            let digest = self.progress.graph_digest.ok_or(Failure::Binding)?;
            // Prepay before manifest copies, feature/seed hashes, weight scans,
            // allocations or either numerical forward. The Head owns the shape.
            self.counter
                .charge(TASK_HEAD_PULLBACK_METADATA_UNITS_V1)
                .map_err(Failure::Work)?;
            output.charged_work_units = self.counter.spent() - initial;
            let reservation = head.continuous_pullback_vector_units_v1();
            self.counter.charge(reservation).map_err(Failure::Work)?;
            output.charged_work_units = self.counter.spent() - initial;
            output.graph_digest = Some(digest);
            let mut work_failure = None;
            let numeric_result = {
                let counter = &self.counter;
                let mut checkpoint = || match counter.checkpoint() {
                    Ok(()) => true,
                    Err(error) => {
                        work_failure.get_or_insert(error);
                        false
                    }
                };
                head.continuous_pullback_v1(
                    features,
                    identity,
                    present_mask,
                    seed,
                    &mut output.numeric,
                    &mut checkpoint,
                )
            };
            if let Some(error) = work_failure {
                return Err(Failure::Work(error));
            }
            numeric_result.map_err(Failure::Numeric)?;
            self.counter.checkpoint().map_err(Failure::Work)
        })();
        guard.returned = true;
        output.in_flight = false;
        output.charged_work_units = self.counter.spent() - initial;
        match result {
            Ok(()) => {
                output.account = Some(self.counter.account().clone());
                output.counter_identity = Some(self.counter.identity());
                output.completed = true;
                Ok(())
            }
            Err(error) => {
                output.first_error = Some(error);
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("task Head pullback"));
                Err(error)
            }
        }
    }
}
