//! Private V2 input/attempt journal with one atomic successful-result record.
//! The caller binds the actual holdout namespace, plans, codec and limits into `job`.
//! Recovery proves a minimum prefix; the caller must enforce its independently
//! witnessed exact final anchor before using a result or starting further work.

use codex_hepta_types::Digest32;

use crate::product_input_journal::ProductComputeAttemptV1;
use crate::product_input_journal::ProductComputeFinishV1;
use crate::product_input_journal::ProductComputeOutcomeV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_input_journal::ProductInputJournalErrorV1;
use crate::product_input_journal::ProductInputJournalStateV1;
use crate::product_input_journal::ProductInputJournalStatusV1;

#[path = "product_evaluation_journal_v2_io.rs"]
mod storage;
#[path = "product_evaluation_journal_v2_types.rs"]
mod types;
pub(crate) use types::ProductEvaluationJournalLimitsV2;
use types::ResultHeader;
pub(crate) use types::StoredInputOriginV2;
pub(crate) use types::StoredProductResultRefV2;
use types::StoredResult;

use storage::BEGIN_BYTES;
use storage::FINISH_BYTES;
use storage::HeldFile;
use storage::RESULT_EXTRA_BYTES;

type JournalResult<T> = Result<T, ProductInputJournalErrorV1>;
use ProductInputJournalErrorV1 as JournalError;

enum Record {
    Release(Digest32),
    Inputs(Vec<u8>),
    Begin(u32),
    Finish(u32, ProductComputeFinishV1),
    Result(ResultHeader, Vec<u8>),
}

pub(crate) struct FileProductEvaluationJournalV2 {
    file: HeldFile,
    limits: ProductEvaluationJournalLimitsV2,
    capacity: u64,
    length: u64,
    anchor: ProductInputJournalAnchorV1,
    consumption: Option<Digest32>,
    inputs: Option<Vec<u8>>,
    raw_inputs: Option<Digest32>,
    attempts: Vec<ProductComputeAttemptV1>,
    result: Option<StoredResult>,
    poisoned: bool,
}

impl FileProductEvaluationJournalV2 {
    pub(crate) fn anchor(&self) -> ProductInputJournalAnchorV1 {
        self.anchor
    }

    pub(crate) fn status(&self) -> ProductInputJournalStateV1 {
        use ProductInputJournalStatusV1 as Status;
        let status = match self.attempts.last() {
            Some(attempt) if attempt.finished.is_some() => Status::ComputeFinished {
                attempt_id: attempt.id,
            },
            Some(attempt) => Status::Computing {
                attempt_id: attempt.id,
            },
            None if self.inputs.is_some() => Status::InputsDurable,
            None if self.consumption.is_some() => Status::ReleaseStarted,
            None => Status::Prepared,
        };
        ProductInputJournalStateV1 {
            status,
            started_attempts: self.attempts.len() as u32,
            poisoned: self.poisoned,
        }
    }

    pub(crate) fn attempts(&self) -> &[ProductComputeAttemptV1] {
        &self.attempts
    }

    pub(crate) fn consumption_digest(&self) -> Option<Digest32> {
        self.consumption
    }

    pub(crate) fn input_bytes(&self) -> Option<&[u8]> {
        self.inputs.as_deref()
    }

    pub(crate) fn raw_inputs_digest(&self) -> Option<Digest32> {
        self.raw_inputs
    }

    pub(crate) fn result(&self) -> Option<StoredProductResultRefV2<'_>> {
        let result = self.result.as_ref()?;
        let header = result.header;
        Some(StoredProductResultRefV2 {
            attempt_id: header.attempt_id,
            execution_digest: header.execution_digest,
            measured_ns: header.measured_ns,
            origin: header.origin,
            raw_inputs_digest: header.raw_inputs_digest,
            bytes: &result.bytes,
        })
    }

    pub(crate) fn mark_release_started(&mut self, original_record: Digest32) -> JournalResult<()> {
        self.append(Record::Release(original_record))
    }

    pub(crate) fn retain_inputs(&mut self, bytes: Vec<u8>) -> JournalResult<()> {
        self.append(Record::Inputs(bytes))
    }

    pub(crate) fn begin_compute(&mut self) -> JournalResult<u32> {
        let id = self.attempts.len() as u32 + 1;
        self.append(Record::Begin(id))?;
        Ok(id)
    }

    pub(crate) fn finish_compute(
        &mut self,
        id: u32,
        outcome: ProductComputeOutcomeV1,
        measured_ns: u64,
    ) -> JournalResult<()> {
        self.append(Record::Finish(
            id,
            ProductComputeFinishV1 {
                outcome,
                measured_ns,
            },
        ))
    }

    pub(crate) fn finish_with_result(
        &mut self,
        id: u32,
        execution_digest: Digest32,
        measured_ns: u64,
        origin: StoredInputOriginV2,
        raw_inputs_digest: Digest32,
        bytes: Vec<u8>,
    ) -> JournalResult<()> {
        self.append(Record::Result(
            ResultHeader {
                attempt_id: id,
                execution_digest,
                measured_ns,
                origin,
                raw_inputs_digest,
            },
            bytes,
        ))
    }

    fn validate(&self, record: &Record) -> JournalResult<()> {
        match record {
            Record::Release(digest) => {
                if digest.is_zero() {
                    return Err(JournalError::InvalidBinding);
                }
                if self.consumption.is_some() {
                    return Err(JournalError::InvalidTransition);
                }
            }
            Record::Inputs(bytes) => {
                if self.consumption.is_none() || self.inputs.is_some() {
                    return Err(JournalError::InvalidTransition);
                }
                if bytes.len() > self.limits.max_input_bytes {
                    return Err(JournalError::Capacity);
                }
            }
            Record::Begin(id) => {
                if self.inputs.is_none() || *id != self.attempts.len() as u32 + 1 {
                    return Err(JournalError::InvalidTransition);
                }
                let result_reservation = if self.result.is_none() {
                    RESULT_EXTRA_BYTES + self.limits.max_result_bytes as u64
                } else {
                    0
                };
                if self.attempts.len() >= self.limits.max_attempts as usize
                    || self
                        .length
                        .checked_add(BEGIN_BYTES + FINISH_BYTES + result_reservation)
                        .is_none_or(|length| length > self.capacity)
                {
                    return Err(JournalError::Capacity);
                }
            }
            Record::Finish(id, finish) => {
                let (ProductComputeOutcomeV1::Success(digest)
                | ProductComputeOutcomeV1::Failure(digest)) = finish.outcome;
                self.validate_finish(*id, digest)?;
                if let ProductComputeOutcomeV1::Success(digest) = finish.outcome {
                    let result = self
                        .result
                        .as_ref()
                        .ok_or(JournalError::InvalidTransition)?;
                    if result.header.execution_digest != digest {
                        return Err(JournalError::InvalidBinding);
                    }
                }
            }
            Record::Result(header, bytes) => self.validate_result_header(*header, bytes.len())?,
        }
        Ok(())
    }

    fn validate_finish(&self, id: u32, digest: Digest32) -> JournalResult<()> {
        if !self
            .attempts
            .last()
            .is_some_and(|attempt| attempt.id == id && attempt.finished.is_none())
        {
            return Err(JournalError::InvalidTransition);
        }
        if digest.is_zero() {
            return Err(JournalError::InvalidBinding);
        }
        Ok(())
    }

    fn validate_result_header(
        &self,
        header: ResultHeader,
        result_bytes: usize,
    ) -> JournalResult<()> {
        if self.result.is_some() {
            return Err(JournalError::InvalidTransition);
        }
        self.validate_finish(header.attempt_id, header.execution_digest)?;
        if self.raw_inputs != Some(header.raw_inputs_digest) {
            return Err(JournalError::InvalidBinding);
        }
        if result_bytes == 0 || result_bytes > self.limits.max_result_bytes {
            return Err(JournalError::Capacity);
        }
        Ok(())
    }

    fn apply(&mut self, record: Record) {
        match record {
            Record::Release(digest) => self.consumption = Some(digest),
            Record::Inputs(bytes) => {
                self.raw_inputs = Some(Digest32::of_bytes(&bytes));
                self.inputs = Some(bytes);
            }
            Record::Begin(id) => self
                .attempts
                .push(ProductComputeAttemptV1 { id, finished: None }),
            Record::Finish(_, finish) => {
                if let Some(attempt) = self.attempts.last_mut() {
                    attempt.finished = Some(finish);
                }
            }
            Record::Result(header, bytes) => {
                if let Some(attempt) = self.attempts.last_mut() {
                    attempt.finished = Some(ProductComputeFinishV1 {
                        outcome: ProductComputeOutcomeV1::Success(header.execution_digest),
                        measured_ns: header.measured_ns,
                    });
                }
                self.result = Some(StoredResult { header, bytes });
            }
        }
    }
}

#[cfg(test)]
#[path = "product_evaluation_journal_v2_tests.rs"]
mod tests;
