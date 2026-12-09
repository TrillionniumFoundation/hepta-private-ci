//! Execution evidence is an owner observation in the current anchored store.
//! This adapter preserves its WAL, pinned checkpoint, quotas and revocations.
//! Archived observations never replace live verification by the owner ports.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;

use crate::PlannerStoreError;
use crate::PlannerStoreV1;
use crate::PlannerStoredRecordKindV1;

const PREFIX: &[u8] = b"hepta.control.execution-evidence.v1\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum PlannerBodyKindV1 {
    Decision,
    AuthorityRequest,
    AuthorityGrant,
    AuthorityGrantV2,
    TerminalReceipt,
    Reconciliation,
}

impl PlannerBodyKindV1 {
    fn tag(self) -> u8 {
        match self {
            Self::Decision => 1,
            Self::AuthorityRequest => 2,
            Self::AuthorityGrant => 3,
            Self::TerminalReceipt => 4,
            Self::Reconciliation => 5,
            Self::AuthorityGrantV2 => 6,
        }
    }

    pub(super) fn is_grant(self) -> bool {
        matches!(self, Self::AuthorityGrant | Self::AuthorityGrantV2)
    }

    fn accepts_parent(self, parent: Self) -> bool {
        match self {
            Self::Decision => false,
            Self::AuthorityRequest => parent == Self::Decision,
            Self::AuthorityGrant | Self::AuthorityGrantV2 => parent == Self::AuthorityRequest,
            Self::TerminalReceipt => {
                parent == Self::AuthorityRequest || parent.is_grant()
            }
            Self::Reconciliation => {
                matches!(parent, Self::AuthorityRequest | Self::TerminalReceipt) || parent.is_grant()
            }
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct StoredExecutionBody {
    kind: PlannerBodyKindV1,
    semantic_digest: Digest32,
    decision: Digest32,
    parent_digest: Option<Digest32>,
    bytes: Vec<u8>,
}

impl StoredExecutionBody {
    pub(super) fn kind(&self) -> PlannerBodyKindV1 {
        self.kind
    }

    pub(super) fn semantic_digest(&self) -> Digest32 {
        self.semantic_digest
    }

    pub(super) fn parent_digest(&self) -> Option<Digest32> {
        self.parent_digest
    }

    pub(super) fn bytes(&self) -> &[u8] {
        &self.bytes
    }
}

/// Private compatibility operations for the execution coordinator. Every read
/// checks the current pinned anchor; writes use the existing durable append API.
pub(super) trait ExecutionEvidenceStore {
    fn body(&mut self, digest: Digest32) -> Result<Option<StoredExecutionBody>, PlannerStoreError>;
    fn evidence_bodies(
        &mut self,
    ) -> Result<
        std::collections::btree_map::IntoValues<Digest32, StoredExecutionBody>,
        PlannerStoreError,
    >;
    fn record_evidence(
        &mut self,
        kind: PlannerBodyKindV1,
        digest: Digest32,
        parent: Digest32,
        bytes: &[u8],
    ) -> Result<(), PlannerStoreError>;
}

impl ExecutionEvidenceStore for PlannerStoreV1 {
    fn body(&mut self, digest: Digest32) -> Result<Option<StoredExecutionBody>, PlannerStoreError> {
        Ok(self
            .evidence_bodies()?
            .find(|body| body.semantic_digest == digest))
    }

    fn evidence_bodies(
        &mut self,
    ) -> Result<
        std::collections::btree_map::IntoValues<Digest32, StoredExecutionBody>,
        PlannerStoreError,
    > {
        let mut bodies: BTreeMap<Digest32, StoredExecutionBody> = BTreeMap::new();
        for record in self.current_records()? {
            if record.kind() == PlannerStoredRecordKindV1::Decision {
                // Different archival envelopes may describe the same sealed
                // receipt. The store has already validated each envelope.
                if let Some(existing) = bodies.get(&record.target())
                    && existing.kind != PlannerBodyKindV1::Decision
                {
                    return Err(PlannerStoreError::IdentityConflict);
                }
                bodies
                    .entry(record.target())
                    .or_insert_with(|| StoredExecutionBody {
                        kind: PlannerBodyKindV1::Decision,
                        semantic_digest: record.target(),
                        decision: record.target(),
                        parent_digest: None,
                        bytes: record.body().to_vec(),
                    });
                continue;
            }
            if record.kind() != PlannerStoredRecordKindV1::OwnerObservation
                || !record.body().starts_with(PREFIX)
            {
                continue;
            }
            let rest = &record.body()[PREFIX.len()..];
            if rest.len() <= 65 {
                return Err(PlannerStoreError::Corrupt);
            }
            let kind = match rest[0] {
                2 => PlannerBodyKindV1::AuthorityRequest,
                3 => PlannerBodyKindV1::AuthorityGrant,
                4 => PlannerBodyKindV1::TerminalReceipt,
                5 => PlannerBodyKindV1::Reconciliation,
                6 => PlannerBodyKindV1::AuthorityGrantV2,
                _ => return Err(PlannerStoreError::Corrupt),
            };
            let digest = Digest32::from_array(
                rest[1..33]
                    .try_into()
                    .map_err(|_| PlannerStoreError::Corrupt)?,
            );
            let parent = Digest32::from_array(
                rest[33..65]
                    .try_into()
                    .map_err(|_| PlannerStoreError::Corrupt)?,
            );
            let previous = bodies
                .get(&parent)
                .ok_or(PlannerStoreError::InvalidTransition)?;
            if digest.is_zero()
                || evidence_identity(digest) != record.identity()
                || !kind.accepts_parent(previous.kind)
                || previous.decision != record.target()
            {
                return Err(PlannerStoreError::InvalidTransition);
            }
            let body = StoredExecutionBody {
                kind,
                semantic_digest: digest,
                decision: record.target(),
                parent_digest: Some(parent),
                bytes: rest[65..].to_vec(),
            };
            if bodies.insert(digest, body).is_some() {
                return Err(PlannerStoreError::IdentityConflict);
            }
        }
        Ok(bodies.into_values())
    }

    fn record_evidence(
        &mut self,
        kind: PlannerBodyKindV1,
        digest: Digest32,
        parent: Digest32,
        bytes: &[u8],
    ) -> Result<(), PlannerStoreError> {
        if digest.is_zero() || bytes.is_empty() {
            return Err(PlannerStoreError::Corrupt);
        }
        let previous = self
            .body(parent)?
            .ok_or(PlannerStoreError::InvalidTransition)?;
        if !kind.accepts_parent(previous.kind) {
            return Err(PlannerStoreError::InvalidTransition);
        }
        if let Some(existing) = self.body(digest)?
            && (existing.kind != kind
                || existing.parent_digest != Some(parent)
                || existing.decision != previous.decision
                || existing.bytes != bytes)
        {
            return Err(PlannerStoreError::IdentityConflict);
        }
        let size = PREFIX
            .len()
            .checked_add(65)
            .and_then(|n| n.checked_add(bytes.len()))
            .ok_or(PlannerStoreError::LimitExceeded)?;
        if size > crate::MAX_PLANNER_ENVELOPE_BYTES {
            return Err(PlannerStoreError::LimitExceeded);
        }
        let mut body = Vec::with_capacity(size);
        body.extend_from_slice(PREFIX);
        body.push(kind.tag());
        body.extend_from_slice(digest.as_array());
        body.extend_from_slice(parent.as_array());
        body.extend_from_slice(bytes);
        self.record_owner_observation(evidence_identity(digest), previous.decision, &body)?;
        Ok(())
    }
}

fn evidence_identity(digest: Digest32) -> Digest32 {
    let mut bytes = b"hepta.control.execution-record-identity.v1\0".to_vec();
    bytes.extend_from_slice(digest.as_array());
    Digest32::of_bytes(&bytes)
}
