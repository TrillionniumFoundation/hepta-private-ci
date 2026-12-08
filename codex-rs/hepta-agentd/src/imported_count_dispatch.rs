//! Typed count wrapper around the shared original ModelUpdate/worker boundary.
//! Precreated workers are consumed only inside the actual live source scope.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use crate::event_memory_process::PreparedEventMemoryWorkerV1;
use crate::learning_model_dispatch::{PreparedLearningModelV1, RegisteredLearningUpdateV1};
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;

pub(crate) struct PreparedCountDispatchV1<'a> {
    worker: PreparedEventMemoryWorkerV1<'a>,
    request: ImportedCountRequestV1,
    attempt: ImportedCountAttemptV1,
    model: PreparedLearningModelV1,
    started: std::time::Instant,
}

pub(crate) struct CountDispatchOutcomeV1 {
    process: ImportResult<CapturedEventMemoryUpdateV1>,
    model_postcheck: ImportResult<()>,
    lease: AuthorityLease,
    request: ImportedCountRequestV1,
    directory: PathBuf,
    admitted: Vec<u8>,
    started: std::time::Instant,
}

impl<'a> PreparedCountDispatchV1<'a> {
    pub(crate) fn prepare(
        owner: &ImportedObservationOwnerV1,
        request: ImportedCountRequestV1,
        dataset: &ImportedObservationDatasetV1,
        config: &'a EventMemoryProcessConfigV1,
        model_admin: &AuthorityLeaseRegistry,
        attempt: ImportedCountAttemptV1,
        started: std::time::Instant,
    ) -> ImportResult<Self> {
        let model = PreparedLearningModelV1::prepare(
            RegisteredLearningUpdateV1::counts(&request, dataset)?,
            owner.memory.owner_agent_id().as_str(),
            || Ok(owner.memory.authority.current_unix_milliseconds()?),
            model_admin, &attempt, config.maximum_elapsed,
        )?;
        let worker = PreparedEventMemoryWorkerV1::prepare(config, &attempt.directory.join("worker"))?;
        Ok(Self { worker, request, attempt, model, started })
    }

    pub(crate) fn submit(
        self,
        actual: ImportedCountRequestV1,
        source_current: impl Fn() -> ImportResult<()>,
    ) -> ImportResult<CountDispatchOutcomeV1> {
        let Self { worker, request, attempt, model, started } = self;
        if actual.bytes() != request.bytes() || actual.dataset_digest() != request.dataset_digest() {
            return Err("actual live request changed from its exact ModelUpdate grant".into());
        }
        let admitted = model.admit(&source_current)?;
        // No registry revocation mutex is held during pipe I/O or child waiting.
        let process = worker.submit(actual.bytes(), || model.check(&source_current));
        let model_postcheck = model.verify();
        Ok(CountDispatchOutcomeV1 { process, model_postcheck, lease:model.lease().clone(),
            request, directory:attempt.directory, admitted, started })
    }
}

impl CountDispatchOutcomeV1 {
    pub(crate) fn finish(
        self,
        provenance_postcheck: ImportResult<()>,
        memory_postcheck: ImportResult<()>,
    ) -> CapturedImportedCountAttemptV1 {
        let process_digest = self.process.as_ref().ok().map(super::process_digest);
        CapturedImportedCountAttemptV1 {
            process: self.process,
            model_postcheck: self.model_postcheck,
            provenance_postcheck,
            memory_postcheck,
            dataset_digest: self.request.dataset_digest(),
            request_digest: self.request.digest(),
            actual_elapsed_nanos: self.started.elapsed().as_nanos(),
            lease: self.lease,
            directory: self.directory,
            parameter_scope: self.request.parameter_scope().into(),
            admitted: self.admitted,
            process_digest,
        }
    }
}
