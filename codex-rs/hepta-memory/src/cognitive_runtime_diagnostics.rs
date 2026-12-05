//! Bounded, non-authoritative diagnostics bound to the prepared attachment.

use crate::CognitiveStoreError;
use crate::FederatedRetrievalBatch;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory_federation::FederatedCompletenessV2;
use codex_hepta_memory_federation::FederatedCoverageV2;
use codex_hepta_memory_federation::FederatedResultV2;
use codex_hepta_memory_federation::FederatedValidityV2;
use codex_hepta_memory_federation::FederationV2Error;
use serde::Serialize;

pub const MAX_FEDERATION_DIAGNOSTICS_V2: usize = 64;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FederationProductPhaseV2 {
    Discovery,
    QueryBuild,
    // Canonical errors do not always distinguish preflight from post-I/O.
    Authority,
    PostIoAuthority,
    Transport,
    Integrity,
    Aggregation,
    Cancellation,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FederationProductDispositionV2 {
    Partial,
    Failed,
    Cancelled,
    Truncated,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FederationProductFailureV2 {
    DiscoveryUnavailable,
    QueryBuildRejected,
    DeadlineOrCancelled,
    AuthorityRejected,
    IntegrityRejected,
    TransportUnavailable,
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
pub struct FederatedPeerDiagnosticV2 {
    pub peer_digest: String,
    pub phase: FederationProductPhaseV2,
    pub disposition: FederationProductDispositionV2,
    pub failure: Option<FederationProductFailureV2>,
    pub cancellation_receipt_digest: Option<String>,
}

#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct FederatedDiagnosticLedgerV2 {
    pub entries: Vec<FederatedPeerDiagnosticV2>,
    pub omitted_entries: u32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FederatedProductReadV2 {
    pub batch: FederatedRetrievalBatch,
    pub coverage: FederatedCoverageV2,
    pub diagnostics: FederatedDiagnosticLedgerV2,
}

impl FederatedDiagnosticLedgerV2 {
    pub(super) fn push(&mut self, entry: FederatedPeerDiagnosticV2) {
        self.entries.push(entry);
        self.entries.sort();
        if self.entries.len() > MAX_FEDERATION_DIAGNOSTICS_V2 {
            self.entries.pop();
            self.omitted_entries = self.omitted_entries.saturating_add(1);
        }
    }

    pub(super) fn failure(&mut self, peer: &str, failure: FederationProductFailureV2) {
        let phase = match failure {
            FederationProductFailureV2::DiscoveryUnavailable => FederationProductPhaseV2::Discovery,
            FederationProductFailureV2::QueryBuildRejected => FederationProductPhaseV2::QueryBuild,
            FederationProductFailureV2::DeadlineOrCancelled => {
                FederationProductPhaseV2::Cancellation
            }
            FederationProductFailureV2::AuthorityRejected => FederationProductPhaseV2::Authority,
            FederationProductFailureV2::IntegrityRejected => FederationProductPhaseV2::Integrity,
            FederationProductFailureV2::TransportUnavailable => FederationProductPhaseV2::Transport,
        };
        self.push(FederatedPeerDiagnosticV2 {
            peer_digest: peer_digest(peer),
            phase,
            disposition: if failure == FederationProductFailureV2::DeadlineOrCancelled {
                FederationProductDispositionV2::Cancelled
            } else {
                FederationProductDispositionV2::Failed
            },
            failure: Some(failure),
            cancellation_receipt_digest: None,
        });
    }

    pub(super) fn result(&mut self, peer: &str, result: &FederatedResultV2) {
        match result.validity {
            FederatedValidityV2::Valid
                if result.completeness == FederatedCompletenessV2::Partial =>
            {
                self.push(FederatedPeerDiagnosticV2 {
                    peer_digest: peer_digest(peer),
                    phase: FederationProductPhaseV2::Aggregation,
                    disposition: FederationProductDispositionV2::Partial,
                    failure: None,
                    cancellation_receipt_digest: None,
                });
            }
            FederatedValidityV2::Valid => {}
            FederatedValidityV2::Revoked | FederatedValidityV2::StaleGeneration => {
                self.push(FederatedPeerDiagnosticV2 {
                    peer_digest: peer_digest(peer),
                    phase: FederationProductPhaseV2::PostIoAuthority,
                    disposition: FederationProductDispositionV2::Failed,
                    failure: Some(FederationProductFailureV2::AuthorityRejected),
                    cancellation_receipt_digest: None,
                });
            }
            FederatedValidityV2::Indeterminate => {
                let failure = if result.coverage.failures.deadline_or_cancelled > 0 {
                    FederationProductFailureV2::DeadlineOrCancelled
                } else if result.coverage.failures.transport_unavailable > 0 {
                    FederationProductFailureV2::TransportUnavailable
                } else {
                    FederationProductFailureV2::IntegrityRejected
                };
                self.failure(peer, failure);
            }
        }
    }

    pub fn binding_sha256(&self) -> Result<Sha256Digest, CognitiveStoreError> {
        let digest_valid = |value: &str| {
            value.len() == 64
                && value
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        };
        if self.entries.len() > MAX_FEDERATION_DIAGNOSTICS_V2
            || self.entries.iter().any(|entry| {
                !digest_valid(&entry.peer_digest)
                    || entry
                        .cancellation_receipt_digest
                        .as_deref()
                        .is_some_and(|digest| !digest_valid(digest))
            })
        {
            return Err(CognitiveStoreError::Invalid(
                "memory federation diagnostics exceed their bounded digest-only contract"
                    .to_string(),
            ));
        }
        let mut canonical = self.clone();
        canonical.entries.sort();
        let bytes = serde_json::to_vec(&canonical).map_err(|_| {
            CognitiveStoreError::Corrupt(
                "memory federation diagnostics cannot be encoded".to_string(),
            )
        })?;
        Ok(Sha256Digest::for_bytes(&bytes))
    }
}

pub(super) fn peer_digest(value: &str) -> String {
    Sha256Digest::for_bytes(value.as_bytes())
        .as_str()
        .to_string()
}

pub(super) fn classify_product_failure(error: &FederationV2Error) -> FederationProductFailureV2 {
    match error {
        FederationV2Error::DeadlineExpired
        | FederationV2Error::AttemptCancelled
        | FederationV2Error::LeaseExpired
        | FederationV2Error::ResponseExpired => FederationProductFailureV2::DeadlineOrCancelled,
        FederationV2Error::LeaseRevoked
        | FederationV2Error::LeaseEpochMismatch
        | FederationV2Error::AuthorityObservationRegressed
        | FederationV2Error::AuthorityExpired
        | FederationV2Error::LeaseAuthorityHorizonExceeded
        | FederationV2Error::AuthorityNotCurrent(_)
        | FederationV2Error::AuthorityGranted
        | FederationV2Error::AuthorityRevalidationFailed => {
            FederationProductFailureV2::AuthorityRejected
        }
        FederationV2Error::TransportRejected => FederationProductFailureV2::TransportUnavailable,
        FederationV2Error::ZeroValue(_)
        | FederationV2Error::EmptyDigest(_)
        | FederationV2Error::InvalidMaximumResults
        | FederationV2Error::IdentityMismatch(_)
        | FederationV2Error::DigestMismatch(_)
        | FederationV2Error::MissingTerminalObservation
        | FederationV2Error::ResultLimitExceeded
        | FederationV2Error::DuplicateResultIdentity
        | FederationV2Error::InvalidCompleteness
        | FederationV2Error::InvalidCoverage
        | FederationV2Error::StaleEvidenceExposed => FederationProductFailureV2::IntegrityRejected,
    }
}

#[cfg(test)]
#[path = "cognitive_runtime_diagnostics_tests.rs"]
mod tests;
