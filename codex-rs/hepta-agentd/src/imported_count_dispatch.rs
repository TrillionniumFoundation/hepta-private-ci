//! Shared admission/transport boundary for initial and Artifact-restored counts.
//! The precreated worker is consumed only inside the actual live source scope.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use crate::event_memory_process::PreparedEventMemoryWorkerV1;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_contracts::authority_lease::dispatch_authority_lease_with_witness;

pub(crate) struct PreparedCountDispatchV1<'a> {
    worker: PreparedEventMemoryWorkerV1<'a>,
    request: ImportedCountRequestV1,
    attempt: ImportedCountAttemptV1,
    verifier: AuthorityLeaseVerifier,
    lease: AuthorityLease,
    binding: AuthorityLeaseBinding,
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
        if !attempt.directory.is_absolute()
            || !(30_000..=60_000).contains(&attempt.lease_lifetime_ms)
            || u128::from(attempt.replay_budget.maximum_elapsed_micros)
                <= config.maximum_elapsed.as_micros()
            || model_admin.read_lease(&attempt.model_lease_id)?.is_some()
            || request.dataset_digest() != dataset.digest()
        {
            return Err("unused bounded native count update attempt required".into());
        }
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&attempt.directory)?;
        File::open(
            attempt
                .directory
                .parent()
                .ok_or("count attempt parent missing")?,
        )?
        .sync_all()?;
        let intent = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.imported-count-update-intent.v1","transaction_id":attempt.transaction_id.as_str(),
            "dataset_sha256":dataset.digest().to_string(),"request_sha256":request.digest().to_string(),"request_bytes":request.bytes().len(),
            "parameter_scope":request.parameter_scope(),"model_owner":model_admin.owner_id(),"model_lease_id":attempt.model_lease_id,
            "native_execution_custody_of_external_sources":false,"native_dataset_v3":false,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}),
        )?;
        for (name, bytes) in [
            ("INTENT.json", intent.as_slice()),
            ("REQUEST-PREVIEW.json", request.bytes()),
        ] {
            crate::cell_semantic_process::write_new(&attempt.directory.join(name), bytes)?;
        }
        crate::cell_semantic_process::write_new(
            &attempt.directory.join("DATASET.json"),
            &dataset.original_descriptor()?,
        )?;
        File::open(&attempt.directory)?.sync_all()?;
        let binding = AuthorityLeaseBinding {
            principal_id: owner.memory.owner_agent_id().to_string(),
            operation_class: "cell.imported-event-count.update.v1".into(),
            destination_id: "hepta.agentd.imported-count-research-candidate.v1".into(),
            scope_sha256: Digest32::of_bytes(&serde_json::to_vec(&serde_json::json!([
                "hepta.imported-count-model-update-scope.v1",
                request.parameter_scope(),
                dataset.digest().to_string()
            ]))?)
            .into_array(),
            payload_sha256: request.digest().into_array(),
        };
        let issued = owner.memory.authority.current_unix_milliseconds()?;
        let lease = AuthorityLease {
            schema_version: 1,
            lease_id: attempt.model_lease_id.clone(),
            authority_epoch: model_admin.frontier()?.authority_epoch,
            revision: 1,
            binding: binding.clone(),
            issued_at_unix_ms: issued,
            expires_at_unix_ms: issued
                .checked_add(attempt.lease_lifetime_ms)
                .ok_or("count ModelUpdate expiry overflow")?,
        };
        model_admin.put_lease(lease.clone(), 0)?;
        crate::cell_semantic_process::write_new(
            &attempt.directory.join("MODEL-LEASE.json"),
            &serde_json::to_vec(&lease)?,
        )?;
        File::open(&attempt.directory)?.sync_all()?;
        let worker =
            PreparedEventMemoryWorkerV1::prepare(config, &attempt.directory.join("worker"))?;
        Ok(Self {
            worker,
            request,
            attempt,
            verifier: model_admin.verifier(),
            lease,
            binding,
            started,
        })
    }

    pub(crate) fn submit(
        self,
        actual: ImportedCountRequestV1,
        source_current: impl Fn() -> ImportResult<()>,
    ) -> ImportResult<CountDispatchOutcomeV1> {
        let Self {
            worker,
            request,
            attempt,
            verifier,
            lease,
            binding,
            started,
        } = self;
        if actual.bytes() != request.bytes() || actual.dataset_digest() != request.dataset_digest()
        {
            return Err("actual live request changed from its exact ModelUpdate grant".into());
        }
        let check = || -> ImportResult<()> {
            source_current()?;
            verifier.verify_use(&attempt.model_lease_id, 1, &binding)?;
            Ok(())
        };
        check()?;
        let token = verifier.verify_use(&attempt.model_lease_id, 1, &binding)?;
        let (admitted, _) = dispatch_authority_lease_with_witness(
            &verifier,
            token,
            &binding,
            |witness| -> ImportResult<Vec<u8>> {
                let admitted = serde_json::to_vec(
                    &serde_json::json!({"schema":"hepta.imported-count-update-admitted.v1",
                "request_sha256":request.digest().to_string(),"dataset_sha256":request.dataset_digest().to_string(),
                "model_lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&lease)?).to_string(),"verified_dispatch_witness":witness,
                "unknown_until_original_terminal":true,"adoption_status":"NO_ADOPTION"}),
                )?;
                crate::cell_semantic_process::write_new(
                    &attempt.directory.join("ADMITTED.json"),
                    &admitted,
                )?;
                File::open(&attempt.directory)?.sync_all()?;
                Ok(admitted)
            },
        )?;
        let admitted = admitted?;
        // No registry revocation mutex is held during pipe I/O or child waiting.
        let process = worker.submit(actual.bytes(), &check);
        let model_postcheck = verifier
            .verify_use(&attempt.model_lease_id, 1, &binding)
            .map(|_| ())
            .map_err(Into::into);
        Ok(CountDispatchOutcomeV1 {
            process,
            model_postcheck,
            lease,
            request,
            directory: attempt.directory,
            admitted,
            started,
        })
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
