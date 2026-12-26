//! Bounded data on the already authenticated Root read channel.
//! These types are crate-private and cannot themselves issue a CURRENT view.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fs::File;
use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde::de::DeserializeOwned;

use super::super::decode_signed_head;
use super::super::encode_signed_head;
use super::super::parse_registry_receipt;
use super::ArtifactOwnerReadErrorV1 as Error;
use super::ArtifactOwnerVerifierV1;
use super::FRAME_BOUND;
use crate::ArtifactEvent;
use crate::RegistryHeadRequirementV1;
use crate::VerifiedCurrentRegistryViewV1;

const SCHEMA: &str = "hepta.artifact.root-read.v1";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ReadHeader {
    schema: String,
    receipt: String,
    signed_head: Vec<u8>,
    witness: String,
    trust: String,
    withdrawal_head: String,
    provenance_expires_at: Option<u64>,
    provenance_digest: String,
    rows: usize,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ProvenanceRow {
    index: usize,
    artifact: String,
    manifest_digest: String,
    datasets: Vec<String>,
    ineligible: bool,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "purpose", deny_unknown_fields)]
pub(crate) enum ReadRequest {
    Current {
        binding: String,
        trust: String,
    },
    Payload {
        expected: ReadHeader,
        artifact: String,
    },
    Provenance {
        index: usize,
    },
    Finish {
        header_digest: String,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Ready {
    pub(crate) header_digest: String,
}

impl ReadHeader {
    pub(crate) fn project(
        view: &VerifiedCurrentRegistryViewV1,
    ) -> Result<(Self, Vec<ProvenanceRow>), Error> {
        let provenance = view.complete_read_provenance()?;
        let mut rows = Vec::new();
        for record in view.registry().records() {
            let ArtifactEvent::Register { manifest, .. } = &record.event else {
                continue;
            };
            let datasets = provenance
                .datasets
                .get(&manifest.artifact_id)
                .ok_or(Error::InvalidProtocol)?;
            if datasets.len() > 64 {
                return Err(Error::Capacity);
            }
            rows.push(ProvenanceRow {
                index: rows.len(),
                artifact: manifest.artifact_id.to_string(),
                manifest_digest: manifest.support_digest.to_string(),
                datasets: datasets.iter().map(ToString::to_string).collect(),
                ineligible: provenance.ineligible.contains(&manifest.artifact_id),
            });
        }
        if rows.len() > crate::MAX_DURABLE_ARTIFACT_RECORDS {
            return Err(Error::Capacity);
        }
        let receipt = view.receipt();
        Ok((
            Self {
                schema: SCHEMA.to_owned(),
                receipt: format!(
                    "{},{},{},{},{}",
                    receipt.binding,
                    receipt.head_digest,
                    receipt.file_digest,
                    receipt.records,
                    receipt.encoded_bytes
                ),
                signed_head: encode_signed_head(view.signed_head()),
                witness: view.witness_digest().to_string(),
                trust: view.trust_digest().to_string(),
                withdrawal_head: provenance.withdrawal_head.to_string(),
                provenance_expires_at: provenance.expires_at,
                provenance_digest: provenance_digest(&rows)?,
                rows: rows.len(),
            },
            rows,
        ))
    }

    pub(crate) fn rows(&self) -> Result<usize, Error> {
        if self.schema != SCHEMA
            || self.rows > crate::MAX_DURABLE_ARTIFACT_RECORDS
            || self.signed_head.len() > super::super::MAX_SMALL_RECORD_BYTES
        {
            return Err(Error::InvalidProtocol);
        }
        Ok(self.rows)
    }

    pub(crate) fn digest(&self) -> Result<String, Error> {
        Ok(Digest32::of_bytes(&encode(self)?).to_string())
    }

    pub(crate) fn verify(
        &self,
        verifier: &ArtifactOwnerVerifierV1,
        snapshot: File,
        rows: Vec<ProvenanceRow>,
        binding: Digest32,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, Error> {
        if self.rows()? != rows.len()
            || self.trust != verifier.trust_digest().to_string()
            || self.provenance_digest != provenance_digest(&rows)?
        {
            return Err(Error::InvalidProtocol);
        }
        let receipt = parse_registry_receipt(&self.receipt)?.ok_or(Error::InvalidProtocol)?;
        if receipt.binding != binding || receipt.records > crate::MAX_DURABLE_ARTIFACT_RECORDS {
            return Err(Error::InvalidProtocol);
        }
        let signed = decode_signed_head(&self.signed_head)?;
        // The authenticated live Root endpoint already performed full physical
        // chain discovery and enforced its independently retained startup floor.
        // This leaf verifies the exact signature/snapshot, not a wire claim of
        // latestness detached from that endpoint.
        let requirement = RegistryHeadRequirementV1 {
            registry_id: verifier.trust.registry_id.clone(),
            minimum_generation: verifier.trust.minimum_registry_generation,
            expected_predecessor_head_digest: signed.witness.predecessor_head_digest,
            minimum_authority_epoch: verifier.trust.minimum_authority_epoch,
            now,
        };
        let mut view =
            verifier.verify_current_registry_view(snapshot, receipt, &signed, &requirement)?;
        if view.witness_digest().to_string() != self.witness {
            return Err(Error::InvalidProtocol);
        }
        let registered = view
            .registry()
            .records()
            .iter()
            .filter_map(|record| match &record.event {
                ArtifactEvent::Register { manifest, .. } => Some(manifest),
                ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_) => None,
            })
            .collect::<Vec<_>>();
        if registered.len() != rows.len() {
            return Err(Error::InvalidProtocol);
        }
        let mut datasets = BTreeMap::new();
        let mut ineligible = BTreeSet::new();
        for (index, (manifest, row)) in registered.into_iter().zip(rows).enumerate() {
            if row.index != index
                || row.artifact != manifest.artifact_id.as_str()
                || row.manifest_digest != manifest.support_digest.to_string()
                || row.datasets.len() > 64
            {
                return Err(Error::InvalidProtocol);
            }
            let mut sources = BTreeSet::new();
            for source in row.datasets {
                let digest = Digest32::from_str(&source).map_err(|_| Error::InvalidProtocol)?;
                if digest.is_zero() || !sources.insert(digest) {
                    return Err(Error::InvalidProtocol);
                }
            }
            if row.ineligible {
                ineligible.insert(manifest.artifact_id.clone());
            }
            if datasets
                .insert(manifest.artifact_id.clone(), sources)
                .is_some()
            {
                return Err(Error::InvalidProtocol);
            }
        }
        let withdrawal_head =
            Digest32::from_str(&self.withdrawal_head).map_err(|_| Error::InvalidProtocol)?;
        if withdrawal_head.is_zero() {
            return Err(Error::InvalidProtocol);
        }
        view.restrict_eligibility(ineligible);
        view.bind_source_datasets(datasets);
        view.bind_provenance_currentness(withdrawal_head, self.provenance_expires_at);
        view.revalidate_at(now)?;
        Ok(view)
    }
}

impl ProvenanceRow {
    pub(crate) fn validate_shape(&self) -> Result<(), Error> {
        parse_artifact(&self.artifact)?;
        Digest32::from_str(&self.manifest_digest).map_err(|_| Error::InvalidProtocol)?;
        if self.datasets.len() > 64 {
            return Err(Error::Capacity);
        }
        let mut seen = BTreeSet::new();
        for value in &self.datasets {
            let digest = Digest32::from_str(value).map_err(|_| Error::InvalidProtocol)?;
            if digest.is_zero() || !seen.insert(digest) {
                return Err(Error::InvalidProtocol);
            }
        }
        Ok(())
    }
}

fn provenance_digest(rows: &[ProvenanceRow]) -> Result<String, Error> {
    let mut hasher = Digest32Builder::default();
    // A transport consistency digest, never a replacement for a signed artifact,
    // admission, withdrawal head or the actual Root peer's physical discovery.
    hasher.update(b"HEPTA-ARTIFACT-READ-PROVENANCE-V1\0");
    for row in rows {
        row.validate_shape()?;
        let encoded = encode(row)?;
        let size = u32::try_from(encoded.len()).map_err(|_| Error::Capacity)?;
        hasher.update(&size.to_be_bytes());
        hasher.update(&encoded);
    }
    Ok(hasher.finish().to_string())
}

pub(crate) fn encode<T: Serialize>(value: &T) -> Result<Vec<u8>, Error> {
    let bytes = serde_json::to_vec(value).map_err(|_| Error::InvalidProtocol)?;
    if bytes.is_empty() || bytes.len() > FRAME_BOUND {
        return Err(Error::Capacity);
    }
    Ok(bytes)
}

pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<T, Error> {
    if bytes.is_empty() || bytes.len() > FRAME_BOUND {
        return Err(Error::Capacity);
    }
    serde_json::from_slice(bytes).map_err(|_| Error::InvalidProtocol)
}

pub(crate) fn parse_artifact(value: &str) -> Result<StableId, Error> {
    StableId::new(value.to_owned()).map_err(|_| Error::InvalidProtocol)
}
