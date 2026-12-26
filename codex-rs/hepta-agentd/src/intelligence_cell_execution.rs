//! Managed asynchronous owner work inside the existing bounded blocking worker.

use super::failure;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use std::future::Future;
use std::marker::PhantomData;
use std::rc::Rc;
use std::thread::ThreadId;
use std::time::Duration;
use std::time::Instant;

/// Single-use, thread-bound context minted only by the canonical worker holding
/// its semaphore permit. It does not grant Circuit/source/FinalUse authority.
pub struct AgentdCellStageExecutionV1 {
    runtime: tokio::runtime::Handle,
    deadline: Instant,
    thread: ThreadId,
    _not_send: PhantomData<Rc<()>>,
}

impl AgentdCellStageExecutionV1 {
    pub(crate) fn new(
        runtime: tokio::runtime::Handle,
        overall_deadline: Instant,
        input: &CanonicalPortInputV1,
    ) -> Result<Self, CanonicalPortFailureV1> {
        let now = Instant::now();
        let stage_deadline = now
            .checked_add(Duration::from_micros(input.budget_micros))
            .ok_or_else(|| {
                failure(
                    "Cell execution deadline",
                    CanonicalPortFailureClassV1::TimedOut,
                )
            })?;
        let deadline = overall_deadline.min(stage_deadline);
        if now >= deadline {
            return Err(failure(
                "Cell execution deadline",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        Ok(Self {
            runtime,
            deadline,
            thread: std::thread::current().id(),
            _not_send: PhantomData,
        })
    }

    /// Drive the original owner to its terminal/readback conclusion. There is
    /// deliberately no inner timeout that drops its future. The outer request
    /// may time out while the blocking worker still owns the original permit.
    /// A late result is rejected only after the owner has actually returned.
    pub fn drive<F, T>(self, work: F) -> Result<T, CanonicalPortFailureV1>
    where
        F: Future<Output = Result<T, CanonicalPortFailureV1>>,
    {
        if self.thread != std::thread::current().id()
            || self.runtime.runtime_flavor() != tokio::runtime::RuntimeFlavor::MultiThread
        {
            return Err(failure(
                "Cell managed worker context",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        if Instant::now() >= self.deadline {
            return Err(failure(
                "Cell execution deadline",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        let output = self.runtime.block_on(work)?;
        if Instant::now() >= self.deadline {
            return Err(failure(
                "late Cell owner result",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        Ok(output)
    }
}
