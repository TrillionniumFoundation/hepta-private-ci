//! Fresh, complete schema-2 authority reads for the seven-owner product path.
//!
//! Every invocation opens and verifies the source again. The durable witness is
//! supplied by the host; neither a request nor the manifest can choose its floor.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Arc;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence::CanonicalFreshnessOracleV1;
use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use serde::Serialize;

use crate::intelligence_authority_rollback::IntelligenceAuthorityRollbackGuardV1;

const MAX_AUTHORITY_FILE_BYTES: usize = 64 * 1024;
const MAX_AUTHORITY_TTL_MS: u64 = 24 * 60 * 60 * 1_000;
const OWNER_IDS: [&str; 7] = [
    "objective.compiler",
    "utility.ndu",
    "neuron.runtime",
    "prompt.optimizer",
    "intuition.policy",
    "context.compiler",
    "learning.eval",
];

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct IntelligenceAuthorityOwnerFileV1 {
    pub owner_id: String,
    pub generation: u64,
    pub implementation_digest: String,
    pub key_digest: String,
    pub key_epoch: u64,
}

/// The wire schema is 2. The existing Rust name is retained for callers; schema 1
/// is not silently upgraded or admitted without expiry and a trusted key epoch.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct IntelligenceAuthorityFileV1 {
    pub schema_version: u32,
    pub authority_epoch: u64,
    pub not_before_ms: u64,
    pub expires_at_ms: u64,
    pub revocation_frontier_digest: String,
    pub owners: Vec<IntelligenceAuthorityOwnerFileV1>,
    pub signer_id: String,
    pub signer_key_epoch: u64,
    pub signature: Vec<u8>,
}

/// Trusted host configuration, independent of request and manifest contents.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IntelligenceAuthorityVerifierV1 {
    pub signer_id: String,
    pub signer_key_epoch: u64,
    pub verifying_key: [u8; 32],
}

pub(crate) struct FileBackedFreshnessOracleV1 {
    path: PathBuf,
    verifier: IntelligenceAuthorityVerifierV1,
    rollback: Arc<IntelligenceAuthorityRollbackGuardV1>,
    telemetry: Option<Arc<crate::AgentdIntelligenceTelemetryV1>>,
}

impl FileBackedFreshnessOracleV1 {
    pub(crate) fn new(
        path: PathBuf,
        verifier: IntelligenceAuthorityVerifierV1,
        rollback: Arc<IntelligenceAuthorityRollbackGuardV1>,
    ) -> Self {
        Self {
            path,
            verifier,
            rollback,
            telemetry: None,
        }
    }

    pub(crate) fn with_telemetry(
        mut self,
        telemetry: Arc<crate::AgentdIntelligenceTelemetryV1>,
    ) -> Self {
        self.telemetry = Some(telemetry);
        self
    }

    fn read(
        &self,
        requested: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        let started = Instant::now();
        let unavailable = || CanonicalIntelligenceError::FreshnessUnavailable(requested.clone());
        let bytes =
            crate::intelligence_authority_files::read_bounded(&self.path, MAX_AUTHORITY_FILE_BYTES)
                .map_err(|_| unavailable())?;
        let file: IntelligenceAuthorityFileV1 =
            serde_json::from_slice(&bytes).map_err(|_| unavailable())?;
        verify_authority_file(&file, &self.verifier).map_err(|_| unavailable())?;
        let now = wall_clock_ms().ok_or_else(unavailable)?;
        let mut owners = validate_complete_file(&file, now).map_err(|_| unavailable())?;
        let owner = owners.remove(requested).ok_or_else(unavailable)?;
        // Only the complete, authenticated, time-valid manifest may advance the
        // host's witness. Parsing an unrequested invalid owner cannot poison it.
        let manifest_digest =
            intelligence_authority_manifest_digest_v1(&file).map_err(|_| unavailable())?;
        self.rollback
            .admit(file.authority_epoch, manifest_digest)
            .map_err(|_| unavailable())?;
        // Signature and durable I/O may have crossed the validity boundary.
        let observed_at_ms = wall_clock_ms().ok_or_else(unavailable)?;
        validate_time(&file, observed_at_ms).map_err(|_| unavailable())?;
        if let Some(telemetry) = &self.telemetry {
            telemetry.record_authority_manifest(
                file.authority_epoch,
                observed_at_ms,
                u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX),
            );
        }
        Ok(owner)
    }
}

impl CanonicalFreshnessOracleV1 for FileBackedFreshnessOracleV1 {
    fn current(
        &mut self,
        owner_id: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        self.read(owner_id)
    }
}

/// Canonical signed bytes, also used by host provisioning to supply the exact
/// signature message. Use the manifest digest for the host floor checkpoint.
pub fn intelligence_authority_signing_payload_v2(
    file: &IntelligenceAuthorityFileV1,
) -> Result<Vec<u8>, serde_json::Error> {
    serde_json::to_vec(&(
        "hepta.agentd.intelligence-authority.v2",
        file.schema_version,
        file.authority_epoch,
        file.not_before_ms,
        file.expires_at_ms,
        &file.revocation_frontier_digest,
        &file.owners,
        &file.signer_id,
        file.signer_key_epoch,
    ))
}

fn verify_authority_file(
    file: &IntelligenceAuthorityFileV1,
    verifier: &IntelligenceAuthorityVerifierV1,
) -> Result<(), ()> {
    if file.schema_version != 2
        || file.authority_epoch == 0
        || verifier.signer_key_epoch == 0
        || file.signer_key_epoch != verifier.signer_key_epoch
        || file.signer_id != verifier.signer_id
        || file.signature.len() != 64
    {
        return Err(());
    }
    let verifying_key = VerifyingKey::from_bytes(&verifier.verifying_key).map_err(|_| ())?;
    let signature_bytes: [u8; 64] = file.signature.as_slice().try_into().map_err(|_| ())?;
    let payload = intelligence_authority_signing_payload_v2(file).map_err(|_| ())?;
    verifying_key
        .verify_strict(&payload, &Signature::from_bytes(&signature_bytes))
        .map_err(|_| ())?;
    Ok(())
}

/// Identity of the exact signed schema-2 manifest. This is not signature
/// verification or authority admission. Host provisioning authenticates its input.
pub fn intelligence_authority_manifest_digest_v1(
    file: &IntelligenceAuthorityFileV1,
) -> Result<Digest32, serde_json::Error> {
    let mut bytes = b"hepta.agentd.intelligence-authority-manifest.v2\0".to_vec();
    bytes.extend_from_slice(&intelligence_authority_signing_payload_v2(file)?);
    bytes.extend_from_slice(&file.signature);
    Ok(Digest32::of_bytes(&bytes))
}

fn validate_complete_file(
    file: &IntelligenceAuthorityFileV1,
    now: u64,
) -> Result<BTreeMap<StableId, CurrentOwnerStateV1>, ()> {
    validate_time(file, now)?;
    if file.owners.len() != OWNER_IDS.len() {
        return Err(());
    }
    let frontier = Digest32::from_str(&file.revocation_frontier_digest).map_err(|_| ())?;
    if frontier.is_zero() {
        return Err(());
    }
    let mut owners = BTreeMap::new();
    for owner in &file.owners {
        if !OWNER_IDS.contains(&owner.owner_id.as_str()) {
            return Err(());
        }
        let owner_id = StableId::new(owner.owner_id.clone()).map_err(|_| ())?;
        let generation = Generation::new(owner.generation).map_err(|_| ())?;
        let implementation_digest =
            Digest32::from_str(&owner.implementation_digest).map_err(|_| ())?;
        let key_digest = Digest32::from_str(&owner.key_digest).map_err(|_| ())?;
        if implementation_digest.is_zero() || key_digest.is_zero() || owner.key_epoch == 0 {
            return Err(());
        }
        let current = CurrentOwnerStateV1 {
            owner_id: owner_id.clone(),
            generation,
            implementation_digest,
            key_digest,
            key_epoch: owner.key_epoch,
            authority_epoch: file.authority_epoch,
            revocation_frontier_digest: frontier,
        };
        if owners.insert(owner_id, current).is_some() {
            return Err(());
        }
    }
    Ok(owners)
}

fn validate_time(file: &IntelligenceAuthorityFileV1, now: u64) -> Result<(), ()> {
    let ttl = file
        .expires_at_ms
        .checked_sub(file.not_before_ms)
        .ok_or(())?;
    if file.not_before_ms == 0
        || ttl == 0
        || ttl > MAX_AUTHORITY_TTL_MS
        || now < file.not_before_ms
        || now >= file.expires_at_ms
    {
        return Err(());
    }
    Ok(())
}

fn wall_clock_ms() -> Option<u64> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .ok()
        .and_then(|duration| u64::try_from(duration.as_millis()).ok())
}

#[cfg(test)]
#[path = "intelligence_authority_tests.rs"]
mod tests;
