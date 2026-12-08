//! Complete prior checkpoint use inside the same actual Dataset/Memory scope
//! and signed Artifact CURRENT. Neither a hash nor caller checkpoint can enter.
use super::super::artifact::ImportedCountArtifactMaterialV1;
use super::super::update::CapturedImportedCountAttemptV1;
use super::super::update::ImportedCountAttemptV1;
use super::super::update::PreparedCountDispatchV1;
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::current_artifact_replay_source::CurrentArtifactReplayCostV1;
use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;

pub(crate) struct ImportedCountPriorEntryV1<'a> {
    payload: &'a [u8],
    dataset: Digest32,
    current: &'a dyn Fn() -> ImportResult<()>,
}
impl ImportedCountPriorEntryV1<'_> {
    pub(crate) fn payload(&self) -> &[u8] {
        self.payload
    }
    pub(crate) fn dataset_digest(&self) -> Digest32 {
        self.dataset
    }
    pub(crate) fn check_current(&self) -> ImportResult<()> {
        (self.current)()
    }
}

pub(crate) struct ImportedCountPriorOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) prior_postcheck: ImportResult<()>,
    pub(crate) artifact_postcheck: ImportResult<()>,
    pub(crate) provenance_postcheck: ImportResult<()>,
    pub(crate) memory_postcheck: ImportResult<()>,
    pub(crate) cost: ImportedCountPriorCostV1,
}

// Nested timings overlap: prior includes Dataset and Artifact work; totals
// describe actual elapsed spans and must not be added as independent costs.
#[derive(Debug, Default, serde::Serialize)]
pub(crate) struct ImportedCountPriorCostV1 {
    pub(crate) full_dataset_admission_nanos: u128,
    pub(crate) dataset_current_calls: u64,
    pub(crate) dataset_current_nanos: u128,
    pub(crate) prior_current_calls: u64,
    pub(crate) prior_current_nanos: u128,
    pub(crate) callback_nanos: u128,
    pub(crate) full_scope_nanos: u128,
    pub(crate) artifact: Option<CurrentArtifactReplayCostV1>,
}

fn actual_prior_current(
    entry: &CurrentArtifactReplayEntryV1<'_>,
    owner: &LearningArtifactOwnerService,
    material: &ImportedCountArtifactMaterialV1,
    dataset: Digest32,
) -> ImportResult<()> {
    // This call first reads actual signed CURRENT, then checks that same opaque
    // view against the sole owner before the candidate consumes it. It is not
    // a cached observation or a caller-written storage/trust digest comparison.
    let observed = entry.current_observation_for_owner(owner)?;
    let now = observed.observed_at().0 / 1000;
    let full = owner
        .withdrawal_registry()
        .admit_manifest(material.manifest().clone(), now)?;
    let m = &full.manifest;
    if m.source_dataset_digests != vec![dataset] {
        return Err(
            "this restored-count profile requires the exact original imported Dataset".into(),
        );
    }
    let expected = ArtifactManifest {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        predecessor_id: m.predecessor_ids.first().cloned(),
        content_digest: m.bytes_digest,
        objective_digest: m.objective_class_digest,
        support_digest: full.manifest_digest,
        producer_id: m.producer_id.clone(),
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
    };
    // RevalidatingCandidate already required the same exact manifest and its
    // eligibility in the newly read registry before returning observed above.
    if entry.spec().manifest != expected {
        return Err("cold prior does not bind the full actual imported-count manifest".into());
    }
    Ok(())
}

impl ImportedObservationOwnerV1 {
    pub(crate) async fn with_current_count_prior<T>(
        &self,
        dataset: &ImportedObservationDatasetV1,
        source: &mut CurrentArtifactReplaySourceV1,
        owner: &LearningArtifactOwnerService,
        material: &ImportedCountArtifactMaterialV1,
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(
            &ImportedObservationDatasetEntryV1<'_>,
            &ImportedCountPriorEntryV1<'_>,
        ) -> T,
    ) -> ImportResult<ImportedCountPriorOutcomeV1<T>> {
        let p = &dataset.proposal;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = &p.purpose
        else {
            return Err("actual imported Replay purpose required".into());
        };
        let started = std::time::Instant::now();
        let cost = std::cell::RefCell::new(ImportedCountPriorCostV1::default());
        let result = self
            .memory
            .with_current_replay_sources_v1(
                &p.consumer,
                &p.purpose,
                &p.uses,
                budget,
                |live| -> ImportResult<_> {
                    let admitting = std::time::Instant::now();
                    let verified = self.validate_dataset(live, dataset);
                    cost.borrow_mut().full_dataset_admission_nanos = admitting.elapsed().as_nanos();
                    let verified = verified?;
                    let current = || {
                        let started = std::time::Instant::now();
                        let result = self.revalidate_dataset_scope(live, &verified);
                        let mut c = cost.borrow_mut();
                        c.dataset_current_calls += 1;
                        c.dataset_current_nanos += started.elapsed().as_nanos();
                        result
                    };
                    let input = ImportedObservationDatasetEntryV1 {
                        sources: &verified.material.sources,
                        dataset: dataset.digest(),
                        parameter_scope,
                        current: &current,
                    };
                    input.check_current()?;
                    let artifact =
                        source.with_current_source(live, |entry| -> ImportResult<_> {
                            let check = || -> ImportResult<()> {
                                let started = std::time::Instant::now();
                                let result = (|| {
                                    input.check_current()?;
                                    actual_prior_current(entry, owner, material, dataset.digest())
                                })();
                                let mut c = cost.borrow_mut();
                                c.prior_current_calls += 1;
                                c.prior_current_nanos += started.elapsed().as_nanos();
                                result
                            };
                            check()?;
                            let prior = ImportedCountPriorEntryV1 {
                                payload: entry.payload(),
                                dataset: dataset.digest(),
                                current: &check,
                            };
                            let consuming = std::time::Instant::now();
                            let outcome = consume(&input, &prior);
                            cost.borrow_mut().callback_nanos = consuming.elapsed().as_nanos();
                            Ok((outcome, prior.check_current()))
                        })?;
                    cost.borrow_mut().artifact = Some(artifact.cost);
                    let (outcome, prior_postcheck) = artifact.outcome?;
                    Ok((
                        outcome,
                        prior_postcheck,
                        artifact.source_postcheck.map_err(Into::into),
                        input.check_current(),
                    ))
                },
            )
            .await;
        cost.borrow_mut().full_scope_nanos = started.elapsed().as_nanos();
        let cost = cost.into_inner();
        let result = result.map_err(|error| {
            format!("original count-prior scope refused: {error}; actual_elapsed_cost={cost:?}")
        })?;
        let (outcome, prior_postcheck, artifact_postcheck, provenance_postcheck) =
            result.outcome.map_err(|error| {
                format!(
                    "original count-prior admission refused: {error}; actual_elapsed_cost={cost:?}"
                )
            })?;
        Ok(ImportedCountPriorOutcomeV1 {
            outcome,
            prior_postcheck,
            artifact_postcheck,
            provenance_postcheck,
            memory_postcheck: result.source_postcheck.map_err(Into::into),
            cost,
        })
    }

    /// The frozen implementation receives actual cold Artifact bytes. This
    /// profile replays the same full Dataset idempotently; it claims no new task.
    pub(crate) async fn update_restored_counts(
        &self,
        dataset: &ImportedObservationDatasetV1,
        source: &mut CurrentArtifactReplaySourceV1,
        owner: &LearningArtifactOwnerService,
        material: &ImportedCountArtifactMaterialV1,
        config: &EventMemoryProcessConfigV1,
        identity: &Value,
        mode: ImportedCountModeV1,
        order: &[String],
        model_admin: &AuthorityLeaseRegistry,
        attempt: ImportedCountAttemptV1,
    ) -> ImportResult<ImportedCountPriorOutcomeV1<ImportResult<CapturedImportedCountAttemptV1>>>
    {
        let started = std::time::Instant::now();
        let transaction_id = attempt.transaction_id.clone();
        let budget = attempt.replay_budget;
        let preview = self
            .with_current_count_prior(dataset, source, owner, material, budget, |entry, prior| {
                entry
                    .assemble_initial_count_request(transaction_id.clone(), identity, mode, order)?
                    .with_prior_in_checked_scope(prior)
            })
            .await?;
        // The original preview has no child or effect. Preserve its measured
        // scope separately before preparing the new create-only effect attempt.
        let preview_cost = serde_json::to_vec(&preview.cost)?;
        for (name, checked) in [
            ("prior", &preview.prior_postcheck),
            ("Artifact", &preview.artifact_postcheck),
            ("Dataset", &preview.provenance_postcheck),
            ("Memory", &preview.memory_postcheck),
        ] {
            checked.as_ref().map_err(|error| {
                format!(
                    "original {name} preview postcheck refused: {error}; actual_elapsed_cost={:?}",
                    preview.cost
                )
            })?;
        }
        let request = preview.outcome.map_err(|error| {
            format!(
                "original prior preview callback refused: {error}; actual_elapsed_cost={:?}",
                preview.cost
            )
        })?;
        let directory = attempt.directory.clone();
        let prepared = PreparedCountDispatchV1::prepare(
            self,
            request,
            dataset,
            config,
            model_admin,
            attempt,
            started,
        )?;
        crate::cell_semantic_process::write_new(
            &directory.join("PRIOR-PREVIEW-COST.json"),
            &preview_cost,
        )?;
        let result = self
            .with_current_count_prior(
                dataset,
                source,
                owner,
                material,
                budget,
                |entry, prior| -> ImportResult<_> {
                    let request = entry
                        .assemble_initial_count_request(transaction_id, identity, mode, order)?
                        .with_prior_in_checked_scope(prior)?;
                    prepared.submit(request, || prior.check_current())
                },
            )
            .await?;
        let cost_written: ImportResult<()> = (|| {
            crate::cell_semantic_process::write_new(
                &directory.join("PRIOR-ACTUAL-COST.json"),
                &serde_json::to_vec(&result.cost)?,
            )?;
            Ok(())
        })();
        // Every actual result remains present even if any source postcheck
        // failed. The outer four results are the original combined scope gates.
        let captured_provenance: ImportResult<()> = (|| {
            cost_written?;
            for (name, check) in [
                ("prior", &result.prior_postcheck),
                ("Artifact", &result.artifact_postcheck),
                ("Dataset", &result.provenance_postcheck),
            ] {
                if let Err(error) = check {
                    return Err(format!("original {name} source postcheck failed: {error}").into());
                }
            }
            Ok(())
        })();
        let captured_memory: ImportResult<()> = result
            .memory_postcheck
            .as_ref()
            .map(|_| ())
            .map_err(|error| format!("original Memory postcheck failed: {error}").into());
        Ok(ImportedCountPriorOutcomeV1 {
            outcome: result
                .outcome
                .map(|done| done.finish(captured_provenance, captured_memory)),
            prior_postcheck: result.prior_postcheck,
            artifact_postcheck: result.artifact_postcheck,
            provenance_postcheck: result.provenance_postcheck,
            memory_postcheck: result.memory_postcheck,
            cost: result.cost,
        })
    }
}
