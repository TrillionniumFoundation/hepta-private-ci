//! Exclusive same-account ownership; reports cannot restart either operation.

use super::*;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkSnapshotV1;

const REJECTION: EpisodeWorkFailureV1 =
    EpisodeWorkFailureV1::Consumer("public trace operation failed");

#[derive(Debug)]
pub struct EpisodePublicTraceV1 {
    counter: EpisodeCounter,
    charged: u64,
    first_error: Option<PublicTraceErrorV1>,
    in_flight: bool,
    prepare_started: bool,
    solve_started: bool,
    pub(super) preparation: PublicTracePreparationV1,
    pub(super) attempts: Vec<PublicTraceValuationAttemptV1>,
    pub(super) values: Vec<Option<RiccatiIntervalV1>>,
    pub(super) receipt: Option<PublicTraceValuationReceiptV1>,
}

struct OperationGuard<'a> {
    owner: &'a mut EpisodePublicTraceV1,
    returned: bool,
}
impl Drop for OperationGuard<'_> {
    fn drop(&mut self) {
        if !self.returned {
            self.owner.in_flight = false;
            self.owner.fail(PublicTraceErrorV1::Unwound);
        }
    }
}

impl EpisodePublicTraceV1 {
    pub fn new(account: &EpisodeWorkAccountV1) -> Result<Self, PublicTraceErrorV1> {
        let counter = account.counter().map_err(PublicTraceErrorV1::Work)?;
        Ok(Self {
            charged: counter.spent(),
            counter,
            first_error: None,
            in_flight: false,
            prepare_started: false,
            solve_started: false,
            preparation: PublicTracePreparationV1::empty(),
            attempts: Vec::new(),
            values: Vec::new(),
            receipt: None,
        })
    }

    pub fn charged_work_units(&self) -> u64 {
        self.charged
    }
    pub fn local_spent_units(&self) -> u64 {
        self.counter.spent()
    }
    pub fn work_snapshot(&self) -> EpisodeWorkSnapshotV1 {
        self.counter.account().snapshot()
    }
    pub fn first_error(&self) -> Option<PublicTraceErrorV1> {
        self.first_error.or_else(|| {
            self.counter
                .account()
                .snapshot()
                .first_failure
                .map(PublicTraceErrorV1::Work)
        })
    }
    pub fn in_flight(&self) -> bool {
        self.in_flight
    }
    pub fn preparation(&self) -> &PublicTracePreparationV1 {
        &self.preparation
    }
    pub fn valuation_attempts(&self) -> &[PublicTraceValuationAttemptV1] {
        &self.attempts
    }
    pub fn retained_receipt(&self) -> Option<&PublicTraceValuationReceiptV1> {
        self.receipt.as_ref()
    }

    pub fn prepare(
        &mut self,
        input: &PublicTraceSourceInputV1,
    ) -> Result<&PublicTracePreparationV1, PublicTraceErrorV1> {
        self.operation(|owner| {
            if owner.prepare_started {
                return Err(PublicTraceErrorV1::AlreadyPrepared);
            }
            owner.prepare_started = true;
            prepare::prepare(owner, input)
        })?;
        Ok(&self.preparation)
    }

    pub fn evaluate(&mut self) -> Result<&PublicTraceValuationReceiptV1, PublicTraceErrorV1> {
        self.operation(|owner| {
            if !owner.preparation.complete {
                return Err(PublicTraceErrorV1::NotPrepared);
            }
            if owner.solve_started {
                return Err(PublicTraceErrorV1::ValuationAlreadyStarted);
            }
            owner.solve_started = true;
            solve::evaluate(owner)
        })?;
        self.receipt.as_ref().ok_or(PublicTraceErrorV1::Incomplete)
    }

    pub(super) fn charge(&mut self, units: u64) -> Result<(), PublicTraceErrorV1> {
        if let Some(error) = self.first_error() {
            self.first_error = Some(error);
            return Err(error);
        }
        match self.counter.charge(units) {
            Ok(()) => {
                self.charged = self.counter.spent();
                Ok(())
            }
            Err(error) => {
                let error = PublicTraceErrorV1::Work(error);
                self.first_error = Some(error);
                Err(error)
            }
        }
    }

    fn fail(&mut self, error: PublicTraceErrorV1) -> PublicTraceErrorV1 {
        if let Some(first) = self.first_error {
            return first;
        }
        let earlier = self.counter.account().snapshot().first_failure;
        let failure = self.counter.reject(REJECTION);
        let first = match earlier {
            Some(first) => PublicTraceErrorV1::Work(first),
            None if failure != REJECTION => PublicTraceErrorV1::Work(failure),
            None => error,
        };
        self.first_error = Some(first);
        first
    }

    pub(super) fn operation(
        &mut self,
        body: impl FnOnce(&mut Self) -> Result<(), PublicTraceErrorV1>,
    ) -> Result<(), PublicTraceErrorV1> {
        if let Some(error) = self.first_error() {
            self.first_error = Some(error);
            return Err(error);
        }
        self.in_flight = true;
        let mut guard = OperationGuard {
            owner: self,
            returned: false,
        };
        let result = (|| {
            guard.owner.charge(0)?;
            body(guard.owner)?;
            guard.owner.charge(0)
        })();
        let result = result.map_err(|error| guard.owner.fail(error));
        guard.owner.in_flight = false;
        guard.returned = true;
        result
    }
}
