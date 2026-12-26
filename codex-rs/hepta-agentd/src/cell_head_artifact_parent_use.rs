//! Explicit fresh source ParentUse for an already observed published CellHead.
//! The historical Published value is retained in this first narrow profile;
//! this is not full-process recovery after original Replay expiry.

use super::*;
use crate::CellHeadParentUseEntryV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_memory::SharedReplayOriginV1;
use codex_hepta_types::AuthorityPosture;
use serde::Deserialize;
use serde::Serialize;
use std::time::Instant;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadParentUsePublicationIdentityV1 {
    artifact_digest: [u8; 32],
    binding_digest: [u8; 32],
    completed_use_digest: [u8; 32],
    publication_digest: [u8; 32],
}

impl CellHeadParentUsePublicationIdentityV1 {
    pub(crate) fn matches_completion(
        &self,
        artifact: Digest32,
        binding: Digest32,
        usage: Digest32,
    ) -> bool {
        self.artifact_digest == artifact.into_array()
            && self.binding_digest == binding.into_array()
            && self.completed_use_digest == usage.into_array()
    }
}

/// Privately produced only after actual strict completion + current source
/// Replay + actual Artifact acknowledgement/ancestry checks. Not deserializable.
pub struct CellHeadParentUsePublicationOriginV1 {
    pub(crate) identity: CellHeadParentUsePublicationIdentityV1,
    pub(crate) sources: SharedReplayOriginV1,
}

pub(super) fn identity(
    published: &PublishedCellHeadArtifactV1,
) -> Result<CellHeadParentUsePublicationIdentityV1, Error> {
    if published.manifest.authority != AuthorityPosture::DENY_ALL
        || published.receipt.authority != AuthorityPosture::DENY_ALL
        || published
            .candidate
            .pins
            .predecessor_closure
            .iter()
            .any(|m| m.authority != AuthorityPosture::DENY_ALL)
    {
        return Err(Error::Binding(
            "ParentUse origin cannot acquire execution authority",
        ));
    }
    let receipt = &published.receipt;
    let ancestors: Vec<_> = published
        .candidate
        .pins
        .predecessor_closure
        .iter()
        .map(|m| {
            (
                m.manifest.artifact_id.as_str(),
                m.manifest_digest.into_array(),
            )
        })
        .collect();
    let bytes = serde_json::to_vec(&(
        "hepta.cell-head.derived-parent-use.publication-origin.v1",
        published.manifest.manifest_digest.into_array(),
        receipt.operation_id.as_str(),
        [
            receipt.admission_digest.into_array(),
            receipt.registry_head_digest.into_array(),
            receipt.witness_digest.into_array(),
            receipt.state_digest.into_array(),
        ],
        receipt.acknowledged_at,
        [
            published.storage_binding.into_array(),
            published.trust_digest.into_array(),
        ],
        ancestors,
        published.candidate.producer_id.as_str(),
    ))
    .map_err(|_| Error::Binding("ParentUse publication identity encoding"))?;
    Ok(CellHeadParentUsePublicationIdentityV1 {
        artifact_digest: published
            .candidate
            .binding
            .spec
            .artifact_digest
            .into_array(),
        binding_digest: published.candidate.binding.binding_digest.into_array(),
        completed_use_digest: published.candidate.use_digest.into_array(),
        publication_digest: Digest32::of_bytes(&bytes).into_array(),
    })
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentUseAdmissionV1 {
    pub parent: CellHeadShadowAdmissionV1,
    pub origin_digest: Digest32,
    pub current_parent_use_lease_digest: Digest32,
    pub successor_work_digest: Digest32,
}

#[derive(Debug)]
pub struct CellHeadDerivedParentAttemptV1<T> {
    pub admission: CellHeadParentUseAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

impl CellHeadPublishedShadowV1 {
    /// Observe original source and actual publication while original rights are
    /// live. No numerical callback, issuer mutation or lease is created here.
    pub fn observe_parent_use_origin<W: AnchorWitnessStore>(
        &mut self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        required_current_head: Digest32,
    ) -> Result<CellHeadParentUsePublicationOriginV1, Error> {
        if required_current_head.is_zero() {
            return Err(Error::Binding("ParentUse origin exact CURRENT pin"));
        }
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.published.candidate.require_source(source)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != required_current_head {
            return Err(Error::Binding("ParentUse origin CURRENT changed"));
        }
        cache.with_current(current, now, |bytes| {
            if bytes != self.published.candidate.payload {
                return Err(Error::Binding("ParentUse original payload differs"));
            }
            Ok::<_, Error>(())
        })??;
        let sources = source.replay.parent_use_origin()?;
        let identity = identity(&self.published)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != required_current_head {
            return Err(Error::Binding("ParentUse origin final CURRENT changed"));
        }
        cache.with_current(current, now, |_| ())?;
        source.replay.check_current()?;
        self.cache = Some(cache);
        Ok(CellHeadParentUsePublicationOriginV1 { identity, sources })
    }

    /// Consume a distinct actual source ParentUse, not the expired original
    /// Replay. Every Artifact and ancestor guard remains the existing owner
    /// contract; this cannot revive an expired manifest or issuer.
    pub fn with_derived_parent<T>(
        &mut self,
        source: &CellHeadParentUseEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadParentUseAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadDerivedParentAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.published.candidate;
        if request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
        {
            return Err(Error::Binding("derived parent bytes or interpretation"));
        }
        source.require_publication(&identity(&self.published)?, request.successor_work_digest)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("derived parent exact CURRENT pin"));
        }
        let admission = CellHeadParentUseAdmissionV1 {
            parent: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.derived-parent-read.v1",
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.successor_work_digest.as_array(),
                    source.lease_digest().as_array(),
                ]),
                source_use_digest: candidate.use_digest,
                registry_head_digest: current.receipt().head_digest,
                registry_witness_digest: current.witness_digest(),
                artifact_owner_trust_digest: current.trust_digest(),
            },
            origin_digest: source.origin_digest()?,
            current_parent_use_lease_digest: source.lease_digest(),
            successor_work_digest: request.successor_work_digest,
        };
        cache.with_current(current, now, |_| ())?;
        persist_admission(&admission)?;
        source.check_current()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head()
            || current.witness_digest() != admission.parent.registry_witness_digest
        {
            return Err(Error::Binding(
                "derived parent CURRENT changed during admission",
            ));
        }
        let next = self
            .attempted_parent_reads
            .checked_add(1)
            .ok_or(Error::Binding("derived parent callback counter exhausted"))?;
        let outcome = cache.with_current(current, now, |bytes| {
            source.check_current()?;
            if bytes != candidate.payload {
                return Err(Error::Binding("derived parent payload differs"));
            }
            self.attempted_parent_reads = next;
            Ok::<_, Error>(consume(CurrentCellHeadParentV1 {
                artifact: &candidate.artifact,
                binding: &candidate.binding,
            }))
        })??;
        let source_postcheck = source.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            if current.receipt().head_digest != source.current_head() {
                return Err(Error::Binding("derived parent final CURRENT changed"));
            }
            cache.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.cache = Some(cache);
        }
        Ok(CellHeadDerivedParentAttemptV1 {
            admission,
            outcome,
            source_postcheck,
            artifact_postcheck,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
            candidate_adopted: false,
        })
    }
}
