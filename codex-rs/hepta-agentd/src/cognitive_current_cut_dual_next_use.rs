//! Fresh exact next-use authority, real cold payload and original source owners.
//! Numerical values grant no final effect, further training, or settlement right.
use super::*;
use crate::CellHeadDualNextUseJournalV1;
use crate::PublishedCellHeadDualArtifactV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_neuron::CellHeadDualActionAttemptV1;
use codex_hepta_neuron::CellHeadDualActionPortV1;
use codex_hepta_neuron::CellHeadDualActionRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;

pub struct CellHeadDualNextUseLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadDualNextUseLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> PResult<Self> {
        if revision == 0 {
            return Err(PError::Binding("next-use revision"));
        }
        Ok(Self { lease_id, revision })
    }
}

/// Every selected input, candidate and source commitment belongs to this one
/// lease purpose. A publication or ModelUpdate lease cannot satisfy it.
pub fn cell_head_dual_next_use_binding_v1(
    published: &PublishedCellHeadDualArtifactV1,
    request: &CellHeadDualActionRequestV1,
) -> PResult<AuthorityLeaseBinding> {
    let request = request.digest_for(published.binding())?;
    let scope = serde_json::to_vec(&(
        "hepta.cell-head.strict-dual-next-use.scope.v1",
        &published.source,
        published.manifest.manifest_digest.into_array(),
        published.receipt.registry_head_digest.into_array(),
        request.into_array(),
    ))
    .map_err(|_| PError::Binding("next-use binding encoding"))?;
    Ok(AuthorityLeaseBinding {
        principal_id: published.source.owner.principal.clone(),
        operation_class: "cell.head.use.strict-dual-source.signed-identity.v1".into(),
        destination_id: "hepta.neuron.cell-head-dual-next-use".into(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        payload_sha256: request.into_array(),
    })
}

pub struct CellHeadDualNextUseMaterialV1<'a, W: AnchorWitnessStore> {
    pub published: &'a PublishedCellHeadDualArtifactV1,
    pub artifact_owner: &'a LearningArtifactOwnerService,
    pub snapshot: File,
    pub payload: File,
    pub request: &'a CellHeadDualActionRequestV1,
    pub journal: &'a mut CellHeadDualNextUseJournalV1<W>,
    pub clock: &'a dyn AuthorityClock,
}

/// Actual work remains visible on any later refusal. Inspect every check;
/// `consumer` alone is never a future execution capability.
pub struct CellHeadDualNextUseOutcomeV1<T> {
    pub attempt: CellHeadDualActionAttemptV1,
    pub storage: PResult<()>,
    pub source_postcheck: PResult<()>,
    pub artifact_postcheck: PResult<()>,
    pub purpose_postcheck: PResult<()>,
    pub consumer: Option<T>,
    pub after_consumer_source: PResult<()>,
    pub after_consumer_artifact: PResult<()>,
    pub after_consumer_purpose: PResult<()>,
    pub scope_exit: PResult<()>,
    pub load_elapsed_nanos: u128,
    pub total_elapsed_nanos: u128,
}

impl HostCurrentCutMemoryV1 {
    /// One absolute original Current deadline covers lock, cold I/O, the
    /// admitted numerical call, independent postchecks and callback.
    pub async fn with_dual_next_use<W: AnchorWitnessStore, T>(
        &self,
        replay: CellHeadDualCurrentReplayRequestV1<'_>,
        lease: &CellHeadDualNextUseLeaseV1,
        material: CellHeadDualNextUseMaterialV1<'_, W>,
        consume: impl FnOnce(&CellHeadDualActionAttemptV1) -> T,
    ) -> Result<CellHeadDualCurrentReplayOutcomeV1<PResult<CellHeadDualNextUseOutcomeV1<T>>>> {
        let started = Instant::now();
        if !(1..=30_000_000).contains(&replay.budget.maximum_elapsed_micros) {
            return Err(E::Invalid("next-use absolute deadline"));
        }
        let deadline = started + Duration::from_micros(replay.budget.maximum_elapsed_micros);
        if material.published.source.owner != self.dual_publication_owner()? {
            return Err(E::Invalid("next-use original Current owner/custody"));
        }
        let binding = cell_head_dual_next_use_binding_v1(material.published, material.request)
            .map_err(|e| E::Authority(e.to_string()))?;
        let verifier = self.authority.original_registry_verifier();
        self.with_dual_replay_until(replay, deadline, |source| {
            let entered = || -> PResult<_> {
                if source.publication_origin()? != material.published.source.sources
                    || verifier.owner_id() != material.published.source.owner.registry_owner
                {
                    return Err(PError::Binding("next-use exact original source policies"));
                }
                let check_purpose = || -> PResult<()> {
                    let token = verifier
                        .verify_use(lease.lease_id.as_str(), lease.revision, &binding)
                        .map_err(|e| PError::Authority(e.to_string()))?;
                    verifier
                        .with_verified_use(token, &binding, || ())
                        .map_err(|e| PError::Authority(e.to_string()))
                };
                let check_artifact = || -> PResult<()> {
                    let now = material.clock.now_unix_ms()? / 1000;
                    let current = material.artifact_owner.current_registry_view(now)?;
                    material
                        .published
                        .require_current(material.artifact_owner, &current, now)
                };
                source.check_current()?;
                check_purpose()?;
                check_artifact()?;
                let token = verifier
                    .verify_use(lease.lease_id.as_str(), lease.revision, &binding)
                    .map_err(|e| PError::Authority(e.to_string()))?;
                let mut captured = None;
                let scope_exit = verifier
                    .with_verified_use(token, &binding, || {
                        captured = Some((|| -> PResult<_> {
                            let loading = Instant::now();
                            let mut model = material.published.load_current_model(
                                material.artifact_owner,
                                material.snapshot,
                                material.payload,
                                material.clock,
                            )?;
                            let load_elapsed_nanos = loading.elapsed().as_nanos();
                            source.check_current()?;
                            check_purpose()?;
                            check_artifact()?;
                            material.journal.admit(
                                Digest32::from_array(binding.scope_sha256),
                                material.request.digest_for(material.published.binding())?,
                            )?;
                            // A refusal here retains the admitted-unknown fence.
                            source.check_current()?;
                            check_purpose()?;
                            check_artifact()?;
                            let attempt = model.execute(material.request);
                            let storage = material.journal.record(&attempt);
                            let source_postcheck = source.check_current().map_err(PError::from);
                            let artifact_postcheck = check_artifact();
                            let purpose_postcheck = check_purpose();
                            let consumer = if storage.is_ok()
                                && attempt.outcome.is_ok()
                                && source_postcheck.is_ok()
                                && artifact_postcheck.is_ok()
                                && purpose_postcheck.is_ok()
                            {
                                Some(consume(&attempt))
                            } else {
                                None
                            };
                            let after_consumer_source =
                                source.check_current().map_err(PError::from);
                            let after_consumer_artifact = check_artifact();
                            let after_consumer_purpose = check_purpose();
                            Ok(CellHeadDualNextUseOutcomeV1 {
                                attempt,
                                storage,
                                source_postcheck,
                                artifact_postcheck,
                                purpose_postcheck,
                                consumer,
                                after_consumer_source,
                                after_consumer_artifact,
                                after_consumer_purpose,
                                scope_exit: Err(PError::Binding("next-use wrapper not returned")),
                                load_elapsed_nanos,
                                total_elapsed_nanos: started.elapsed().as_nanos(),
                            })
                        })());
                    })
                    .map_err(|e| PError::Authority(e.to_string()));
                let mut value =
                    captured.ok_or(PError::Binding("next-use purpose did not enter"))??;
                value.scope_exit = scope_exit;
                value.total_elapsed_nanos = started.elapsed().as_nanos();
                Ok(value)
            };
            Ok(entered())
        })
        .await
    }
}
