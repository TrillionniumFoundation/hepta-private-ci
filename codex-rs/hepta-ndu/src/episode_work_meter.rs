//! Internal meter seam. Legacy callers retain their original cumulative-counter
//! semantics. Opt-in episode callers add explicit increments to private state.

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;

use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodePredictionAccountingV2;
use crate::episode_work::EpisodeWorkFailureV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum WorkMeterError {
    Control(WorkControlError),
    Arithmetic,
    Episode(EpisodeWorkFailureV1),
}

pub(crate) trait WorkMeter {
    fn prediction_accounting(&self) -> EpisodePredictionAccountingV2 {
        EpisodePredictionAccountingV2::MaximumCloneV1
    }

    fn charge(&mut self, report: &mut u64, units: u64) -> Result<(), WorkMeterError>;
    fn checkpoint(&mut self, report: u64) -> Result<(), WorkMeterError>;
}

pub(crate) struct LocalWorkMeter<'a> {
    control: &'a WorkControlV1,
}

impl<'a> LocalWorkMeter<'a> {
    pub(crate) fn new(control: &'a WorkControlV1) -> Self {
        Self { control }
    }
}

impl WorkMeter for LocalWorkMeter<'_> {
    fn charge(&mut self, report: &mut u64, units: u64) -> Result<(), WorkMeterError> {
        let next = report
            .checked_add(units)
            .ok_or(WorkMeterError::Arithmetic)?;
        self.control
            .checkpoint(next)
            .map_err(WorkMeterError::Control)?;
        *report = next;
        Ok(())
    }

    fn checkpoint(&mut self, report: u64) -> Result<(), WorkMeterError> {
        self.control
            .checkpoint(report)
            .map_err(WorkMeterError::Control)
    }
}

/// An exclusive borrow of one non-Clone counter. The offset is chosen only by
/// trusted wrappers at a fresh operation boundary. It permits a legacy per-menu
/// report to start at zero WITHOUT resetting the counter or the episode.
pub(crate) struct EpisodeWorkMeter<'a> {
    counter: &'a mut EpisodeCounter,
    offset: u64,
}

impl<'a> EpisodeWorkMeter<'a> {
    pub(crate) fn new(
        counter: &'a mut EpisodeCounter,
        initial_report: u64,
    ) -> Result<Self, WorkMeterError> {
        let Some(offset) = counter.spent().checked_sub(initial_report) else {
            return Err(WorkMeterError::Episode(
                counter.reject(EpisodeWorkFailureV1::CounterBinding),
            ));
        };
        counter.checkpoint().map_err(WorkMeterError::Episode)?;
        Ok(Self { counter, offset })
    }

    fn matches(&self, report: u64) -> Result<(), WorkMeterError> {
        if self.offset.checked_add(report) != Some(self.counter.spent()) {
            return Err(WorkMeterError::Episode(
                self.counter.reject(EpisodeWorkFailureV1::CounterBinding),
            ));
        }
        Ok(())
    }
}

impl WorkMeter for EpisodeWorkMeter<'_> {
    fn prediction_accounting(&self) -> EpisodePredictionAccountingV2 {
        self.counter.account().prediction_accounting()
    }

    fn charge(&mut self, report: &mut u64, units: u64) -> Result<(), WorkMeterError> {
        self.matches(*report)?;
        let Some(next) = report.checked_add(units) else {
            return Err(WorkMeterError::Episode(
                self.counter.reject(EpisodeWorkFailureV1::Arithmetic),
            ));
        };
        self.counter
            .charge(units)
            .map_err(WorkMeterError::Episode)?;
        *report = next;
        Ok(())
    }

    fn checkpoint(&mut self, report: u64) -> Result<(), WorkMeterError> {
        self.matches(report)?;
        self.counter.checkpoint().map_err(WorkMeterError::Episode)
    }
}
