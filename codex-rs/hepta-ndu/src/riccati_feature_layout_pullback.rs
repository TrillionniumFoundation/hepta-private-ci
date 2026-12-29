//! Same-owner, same-counter handoff from a completed native Head pullback.
//! No Head or Encoder is invoked, and no body tape is constructed.

use super::EpisodeRiccatiGraphV1;
use super::RiccatiTaskHeadPullbackProgressV1;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::episode_work_meter::EpisodeWorkMeter;
use crate::episode_work_meter::WorkMeter;
use crate::episode_work_meter::WorkMeterError;
use codex_hepta_neuron::TaskHeadPullbackErrorV1;
use codex_hepta_neuron::feature_layout::TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1;
use codex_hepta_neuron::feature_layout::TaskFeatureLayoutPullbackProgressV1;
use codex_hepta_neuron::feature_layout::TaskFeatureLayoutRequestV1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiccatiFeatureLayoutPullbackErrorV1 {
    ReusedAttempt,
    IncompleteHead,
    Binding,
    Unwound,
    Numeric(TaskHeadPullbackErrorV1),
    Work(EpisodeWorkFailureV1),
}
impl fmt::Display for RiccatiFeatureLayoutPullbackErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiFeatureLayoutPullbackErrorV1 {}

#[derive(Debug, Default)]
pub struct RiccatiFeatureLayoutPullbackProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    graph_digest: Option<Digest32>,
    numeric: TaskFeatureLayoutPullbackProgressV1,
    charged_work_units: u64,
    first_error: Option<RiccatiFeatureLayoutPullbackErrorV1>,
}

impl RiccatiFeatureLayoutPullbackProgressV1 {
    pub fn started(&self) -> bool {
        self.started
    }
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn graph_digest(&self) -> Option<Digest32> {
        self.graph_digest
    }
    pub fn numeric_progress(&self) -> &TaskFeatureLayoutPullbackProgressV1 {
        &self.numeric
    }
    pub fn charged_work_units(&self) -> u64 {
        self.charged_work_units
    }
    pub fn first_error(&self) -> Option<RiccatiFeatureLayoutPullbackErrorV1> {
        self.first_error.or(self
            .in_flight
            .then_some(RiccatiFeatureLayoutPullbackErrorV1::Unwound))
    }
}

struct AttemptGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for AttemptGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account.reject(EpisodeWorkFailureV1::Consumer(
                "unwound feature layout pullback",
            ));
        }
    }
}

fn meter_error(error: WorkMeterError) -> RiccatiFeatureLayoutPullbackErrorV1 {
    use EpisodeWorkFailureV1 as Work;
    RiccatiFeatureLayoutPullbackErrorV1::Work(match error {
        WorkMeterError::Control(error) => Work::Control(error),
        WorkMeterError::Arithmetic => Work::Arithmetic,
        WorkMeterError::Episode(error) => error,
    })
}

impl EpisodeRiccatiGraphV1 {
    /// Extend one accepted same-owner Head progress once. Rebinding its source
    /// rows/split through a second output is refused. This publishes no update.
    pub fn continuous_native_feature_layout_pullback(
        &mut self,
        head: &mut RiccatiTaskHeadPullbackProgressV1,
        request: &TaskFeatureLayoutRequestV1,
        output: &mut RiccatiFeatureLayoutPullbackProgressV1,
    ) -> Result<(), RiccatiFeatureLayoutPullbackErrorV1> {
        use RiccatiFeatureLayoutPullbackErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let initial = self.counter.spent();
        let owner_account = self.counter.account().clone();
        let owner_counter = self.counter.identity();
        let graph_complete = self.progress.completed
            && self.progress.first_error.is_none()
            && self.solution.is_some();
        let graph_digest = self.progress.graph_digest;
        let mut guard = AttemptGuard {
            account: owner_account.clone(),
            returned: false,
        };
        let result = (|| {
            let mut report = initial;
            let mut meter =
                EpisodeWorkMeter::new(&mut self.counter, report).map_err(meter_error)?;
            meter
                .charge(&mut report, /*units*/ 1)
                .map_err(meter_error)?;
            output.charged_work_units = report - initial;
            if !graph_complete || !head.completed || head.first_error().is_some() {
                return Err(Failure::IncompleteHead);
            }
            if graph_digest.is_none()
                || head.graph_digest != graph_digest
                || head
                    .account
                    .as_ref()
                    .is_none_or(|a| !a.same(&owner_account))
                || head.counter_identity != Some(owner_counter)
            {
                return Err(Failure::Binding);
            }
            if head.layout_started {
                return Err(Failure::ReusedAttempt);
            }
            head.layout_started = true;
            output.graph_digest = graph_digest;
            meter
                .charge(&mut report, TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1)
                .map_err(meter_error)?;
            output.charged_work_units = report - initial;
            meter.checkpoint(report).map_err(meter_error)?;
            #[cfg(test)]
            tests::after_checkpoint("precharge");

            let mut work_failure = None;
            let numeric_result =
                head.numeric
                    .feature_layout_pullback_v1(request, &mut output.numeric, &mut || match meter
                        .checkpoint(report)
                    {
                        Ok(()) => {
                            #[cfg(test)]
                            tests::after_checkpoint("numeric");
                            true
                        }
                        Err(error) => {
                            work_failure.get_or_insert(error);
                            false
                        }
                    });
            if let Some(error) = work_failure {
                return Err(meter_error(error));
            }
            numeric_result.map_err(Failure::Numeric)?;
            meter.checkpoint(report).map_err(meter_error)?;
            #[cfg(test)]
            tests::after_checkpoint("finished");
            Ok(())
        })();
        guard.returned = true;
        output.in_flight = false;
        output.charged_work_units = self.counter.spent() - initial;
        match result {
            Ok(()) => {
                output.completed = true;
                Ok(())
            }
            Err(error) => {
                output.first_error = Some(error);
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("feature layout pullback"));
                Err(error)
            }
        }
    }
}

#[cfg(test)]
#[path = "riccati_feature_layout_pullback_tests.rs"]
mod tests;
