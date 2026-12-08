//! Frozen dispatch plans for the shared-feature reference data plane.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::DataPlaneError;
use super::FeatureSnapshotV1;
use super::MAX_MICROBATCH_REQUESTS_V1;
use super::append_stable_id;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadExecutionRequestV1 {
    pub request_id: StableId,
    pub model_id: StableId,
    pub generation: Generation,
    pub snapshot: FeatureSnapshotV1,
}

/// A frozen unit of work handed from the microbatch planner to a worker.
///
/// The planner owns the exact request values (including the immutable feature
/// snapshot).  A worker therefore cannot accidentally execute a different
/// request set under an old plan digest.  Cloning a request does not clone the
/// feature vector because [`FeatureSnapshotV1`] stores it in an `Arc`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MicrobatchPlanV1 {
    worker_id: StableId,
    generation: Generation,
    planned_at_micros: u64,
    deadline_micros: u64,
    requests: Vec<HeadExecutionRequestV1>,
    plan_digest: Digest32,
}

impl MicrobatchPlanV1 {
    /// Build a plan for one shared-feature batch.  Every item must refer to
    /// the same immutable snapshot and generation; heads and model IDs may
    /// differ.  This is the boundary that turns a callable planner into a
    /// worker-consumable, replay-stable artifact.
    pub fn new(
        worker_id: StableId,
        generation: Generation,
        planned_at_micros: u64,
        deadline_micros: u64,
        requests: Vec<HeadExecutionRequestV1>,
    ) -> Result<Self, DataPlaneError> {
        if worker_id.as_str().is_empty()
            || planned_at_micros >= deadline_micros
            || requests.is_empty()
            || requests.len() > MAX_MICROBATCH_REQUESTS_V1
        {
            return Err(DataPlaneError::InvalidMicrobatchPlan);
        }
        let first = requests
            .first()
            .ok_or(DataPlaneError::InvalidMicrobatchPlan)?;
        let snapshot_digest = first.snapshot.semantic_digest();
        let mut seen = BTreeSet::new();
        for request in &requests {
            if request.generation != generation
                || request.snapshot.encoder_generation != generation
                || request.snapshot.semantic_digest() != snapshot_digest
                || !seen.insert(request.request_id.clone())
            {
                return Err(DataPlaneError::InvalidMicrobatchPlan);
            }
        }
        let plan_digest = digest_microbatch_plan(
            &worker_id,
            generation,
            planned_at_micros,
            deadline_micros,
            &requests,
        );
        Ok(Self {
            worker_id,
            generation,
            planned_at_micros,
            deadline_micros,
            requests,
            plan_digest,
        })
    }

    #[must_use]
    pub fn worker_id(&self) -> &StableId {
        &self.worker_id
    }

    #[must_use]
    pub const fn generation(&self) -> Generation {
        self.generation
    }

    #[must_use]
    pub const fn planned_at_micros(&self) -> u64 {
        self.planned_at_micros
    }

    #[must_use]
    pub const fn deadline_micros(&self) -> u64 {
        self.deadline_micros
    }

    #[must_use]
    pub fn requests(&self) -> &[HeadExecutionRequestV1] {
        &self.requests
    }

    #[must_use]
    pub const fn plan_digest(&self) -> Digest32 {
        self.plan_digest
    }

    /// Recompute and validate the frozen identity before the worker crosses
    /// into the backend.  This catches any accidental in-memory mutation in
    /// callers that retain a plan across a retry.
    pub fn validate(&self, now_micros: u64) -> Result<(), DataPlaneError> {
        if now_micros >= self.deadline_micros
            || self.requests.is_empty()
            || self.requests.len() > MAX_MICROBATCH_REQUESTS_V1
            || self.plan_digest
                != digest_microbatch_plan(
                    &self.worker_id,
                    self.generation,
                    self.planned_at_micros,
                    self.deadline_micros,
                    &self.requests,
                )
        {
            return Err(DataPlaneError::InvalidMicrobatchPlan);
        }
        Ok(())
    }
}

/// Plan a bounded shared-feature batch.  This function intentionally returns
/// a frozen plan rather than executing any model work.
pub fn plan_microbatch_v1(
    worker_id: StableId,
    generation: Generation,
    planned_at_micros: u64,
    deadline_micros: u64,
    requests: Vec<HeadExecutionRequestV1>,
) -> Result<MicrobatchPlanV1, DataPlaneError> {
    MicrobatchPlanV1::new(
        worker_id,
        generation,
        planned_at_micros,
        deadline_micros,
        requests,
    )
}

fn digest_microbatch_plan(
    worker_id: &StableId,
    generation: Generation,
    planned_at_micros: u64,
    deadline_micros: u64,
    requests: &[HeadExecutionRequestV1],
) -> Digest32 {
    let mut bytes = b"hepta.neuron.microbatch-plan.v1\0".to_vec();
    append_stable_id(&mut bytes, worker_id);
    bytes.extend_from_slice(&generation.get().to_be_bytes());
    bytes.extend_from_slice(&planned_at_micros.to_be_bytes());
    bytes.extend_from_slice(&deadline_micros.to_be_bytes());
    bytes.extend_from_slice(&(requests.len() as u64).to_be_bytes());
    for request in requests {
        append_stable_id(&mut bytes, &request.request_id);
        append_stable_id(&mut bytes, &request.model_id);
        bytes.extend_from_slice(&request.generation.get().to_be_bytes());
        bytes.extend_from_slice(request.snapshot.semantic_digest().as_array());
    }
    Digest32::of_bytes(&bytes)
}
