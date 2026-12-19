//! Consumer half: receive actual read-only files from the pinned Root owner.

use codex_hepta_types::StableId;
use std::io::Seek;

use super::ArtifactOwnerReadErrorV1 as Error;
use super::ArtifactOwnerVerifierV1;
use super::ArtifactRootReadClientV1;
use super::RootArtifactCurrentReadV1;
use super::wire;
use super::wire::ProvenanceRow;
use super::wire::ReadHeader;
use super::wire::ReadRequest;
use super::wire::Ready;

impl ArtifactRootReadClientV1 {
    /// Refresh from the physical owner, then independently verify the actual
    /// snapshot file and signed head. The caller supplies its existing clock.
    pub fn read_current(
        mut self,
        verifier: &ArtifactOwnerVerifierV1,
        clock: &mut impl FnMut() -> Option<u64>,
    ) -> Result<RootArtifactCurrentReadV1, Error> {
        let mut last = clock().ok_or(Error::ClockUnavailable)?;
        if verifier.trust_digest() != self.policy.owner_trust_digest {
            return Err(Error::PeerDenied);
        }
        let header: ReadHeader =
            wire::decode(&self.connection.request(&ReadRequest::Current {
                binding: self.policy.storage_binding.to_string(),
                trust: self.policy.owner_trust_digest.to_string(),
            })?)?;
        let count = header.rows()?;
        let mut rows = Vec::with_capacity(count);
        for index in 0..count {
            let row: ProvenanceRow = wire::decode(
                &self
                    .connection
                    .request(&ReadRequest::Provenance { index })?,
            )?;
            row.validate_shape()?;
            rows.push(row);
        }
        let header_digest = header.digest()?;
        let ready: Ready = wire::decode(&self.connection.request(&ReadRequest::Finish {
            header_digest: header_digest.clone(),
        })?)?;
        if ready.header_digest != header_digest {
            return Err(Error::InvalidProtocol);
        }
        let (file, view) = self.connection.receive_file(|file| {
            let now = checked_time(clock, &mut last)?;
            let view = header.verify(
                verifier,
                file.try_clone()?,
                rows,
                self.policy.storage_binding,
                now,
            )?;
            file.rewind()?;
            view.revalidate_at(checked_time(clock, &mut last)?)?;
            Ok(view)
        })?;
        Ok(RootArtifactCurrentReadV1 {
            file,
            view,
            policy: self.policy,
            header,
            last_observed_at: last,
        })
    }

    /// Acquire one exact eligible payload against a previously refreshed view.
    /// A new Root session must rediscover the same CURRENT/provenance; changes
    /// reject the acquisition rather than silently selecting a replacement.
    /// Every observed time advances this opaque value's floor before subsequent
    /// checks or I/O, including observations in calls that eventually fail.
    pub fn read_payload(
        mut self,
        current: &mut RootArtifactCurrentReadV1,
        artifact: &StableId,
        clock: &mut impl FnMut() -> Option<u64>,
    ) -> Result<std::fs::File, Error> {
        let now = checked_time(clock, &mut current.last_observed_at)?;
        if self.policy != current.policy || !self.policy.payload_allowlist.contains(artifact) {
            return Err(Error::PeerDenied);
        }
        current.view.revalidate_at(now)?;
        if current.view.eligible_manifest(artifact).is_none() {
            return Err(Error::Owner(
                super::super::ArtifactOwnerHostError::ProvenanceMismatch,
            ));
        }
        let actual: ReadHeader =
            wire::decode(&self.connection.request(&ReadRequest::Payload {
                expected: current.header.clone(),
                artifact: artifact.to_string(),
            })?)?;
        if actual != current.header {
            return Err(Error::InvalidProtocol);
        }
        let header_digest = current.header.digest()?;
        let ready: Ready = wire::decode(&self.connection.request(&ReadRequest::Finish {
            header_digest: header_digest.clone(),
        })?)?;
        if ready.header_digest != header_digest {
            return Err(Error::InvalidProtocol);
        }
        let (file, ()) = self.connection.receive_file(|file| {
            let now = checked_time(clock, &mut current.last_observed_at)?;
            current.view.revalidate_at(now)?;
            crate::read_candidate_payload(file.try_clone()?, current.view.registry(), artifact)
                .map_err(super::super::ArtifactOwnerHostError::from)?;
            file.rewind()?;
            let now = checked_time(clock, &mut current.last_observed_at)?;
            current.view.revalidate_at(now)?;
            Ok(())
        })?;
        Ok(file)
    }
}

fn checked_time(clock: &mut impl FnMut() -> Option<u64>, last: &mut u64) -> Result<u64, Error> {
    let now = clock().ok_or(Error::ClockUnavailable)?;
    if now < *last {
        return Err(Error::NonMonotonicTime);
    }
    *last = now;
    Ok(now)
}
