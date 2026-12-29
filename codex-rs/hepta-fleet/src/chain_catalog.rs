//! Read a reviewed Fleet catalog after checking its complete release content.
//! The caller supplies independent context and claim pins. This does not
//! authenticate the publisher, grant an effect or select a runtime release.

use std::io::Cursor;

use trnm_protocol::content_commitment::ContentClaimV1;
use trnm_protocol::content_commitment::ContentCommitmentError;
use trnm_protocol::content_commitment::ContentContextV1;
use trnm_protocol::content_commitment::ContentReadBudget;
use trnm_release_bundle::ArtifactEntryV0;
use trnm_release_bundle::content_v1::ReleaseContentError;
use trnm_release_bundle::content_v1::verify_release_artifact_v1;

use crate::RuntimeModuleCatalogErrorV1;
use crate::RuntimeModuleCatalogV1;

const NAME: &[u8] = b"docs/modules/MODULES.json";
const CATALOG: &str = include_str!("../../../docs/modules/MODULES.json");

#[derive(Debug, thiserror::Error)]
pub enum CatalogContentErrorV1 {
    #[error("expected the reviewed Fleet catalog and caller-selected context")]
    Context,
    #[error("could not decode the content claim")]
    Claim(#[from] ContentCommitmentError),
    #[error("could not verify the catalog bytes")]
    Artifact(#[from] ReleaseContentError),
    #[error("could not load the reviewed catalog")]
    Catalog(#[from] RuntimeModuleCatalogErrorV1),
}

impl RuntimeModuleCatalogV1 {
    /// Check the compiled catalog against an independently supplied content
    /// claim, consuming the caller's existing budget before parsing the bytes.
    /// This read-only operation does not authorize deployment or execution.
    pub fn canonical_with_release_claim_v1(
        context: &ContentContextV1,
        claim_bytes: &[u8],
        entry: &ArtifactEntryV0,
        budget: &mut ContentReadBudget,
    ) -> Result<Self, CatalogContentErrorV1> {
        let claim = ContentClaimV1::decode(claim_bytes)?;
        if claim.context() != context
            || entry.logical_name.as_slice() != NAME
            || entry.media_type.as_slice() != b"application/json"
            || entry.executable
            || entry.size_bytes != CATALOG.len() as u64
        {
            return Err(CatalogContentErrorV1::Context);
        }
        verify_release_artifact_v1(&claim, budget, entry, &mut Cursor::new(CATALOG.as_bytes()))?;
        Ok(Self::from_reviewed_json(CATALOG)?)
    }
}

#[cfg(test)]
#[path = "chain_catalog_tests.rs"]
mod tests;
