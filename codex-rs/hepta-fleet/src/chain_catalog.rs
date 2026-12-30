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
        Self::from_reviewed_release_claim_v1(CATALOG, context, claim_bytes, entry, budget)
    }

    fn from_reviewed_release_claim_v1(
        catalog: &str,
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
            || entry.size_bytes != catalog.len() as u64
        {
            return Err(CatalogContentErrorV1::Context);
        }
        verify_release_artifact_v1(&claim, budget, entry, &mut Cursor::new(catalog.as_bytes()))?;
        Ok(Self::from_reviewed_json(catalog)?)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;
    use trnm_protocol::content_commitment::ContentKind;
    use trnm_protocol::crypto_profile::CryptoProfile;
    use trnm_protocol::crypto_profile::ProfileBinding;
    use trnm_protocol::crypto_profile::ProfileScope;
    use trnm_release_bundle::Digest32V0;

    const REVIEWED_A09_CATALOG: &str =
        include_str!("../tests/fixtures/chain_catalog/modules-a09f6a41.json.txt");

    // Exact bytes of the prior local B02 observation, kept outside the
    // producer invocation. No claim or signing credential is created here.
    const OBSERVED: &[u8; 213] = &[
        67, 67, 72, 49, 165, 136, 225, 94, 52, 2, 232, 139, 86, 69, 255, 211, 177, 15, 185, 186,
        64, 215, 74, 104, 85, 243, 95, 221, 34, 165, 188, 131, 251, 51, 153, 81, 219, 124, 235,
        148, 140, 110, 102, 177, 205, 126, 199, 170, 175, 58, 2, 156, 53, 236, 89, 58, 253, 27,
        233, 207, 239, 3, 48, 198, 41, 186, 2, 222, 2, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
        7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
        7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0,
        0, 0, 0, 235, 123, 191, 204, 246, 53, 88, 31, 93, 155, 153, 247, 15, 226, 141, 6, 68, 253,
        68, 89, 122, 71, 199, 1, 231, 109, 142, 195, 133, 16, 174, 244, 255, 54, 36, 221, 180, 155,
        25, 224, 233, 253, 84, 100, 57, 82, 117, 182, 241, 99, 248, 194, 249, 117, 228, 172, 65,
        194, 6, 186, 131, 244, 16, 251, 208, 29,
    ];

    #[test]
    fn fleet_loads_the_previously_observed_chain_catalog() -> Result<(), Box<dyn std::error::Error>>
    {
        let profile = CryptoProfile::CandidateMlDsa65V1.bind(ProfileBinding {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            protocol_version: 1,
            scope: ProfileScope::WholeSystemCandidate,
            activation_height: 0,
            retirement_height: None,
        })?;
        let context = ContentContextV1::new(
            &profile,
            ContentKind::ReleaseArtifact,
            [7; 64],
            /*generation*/ 1,
        )?;
        let source = b"a09f6a410113eea200c5d4651d1c61d8dc7e0fea";
        let entry = ArtifactEntryV0 {
            logical_name: NAME.to_vec(),
            media_type: b"application/json".to_vec(),
            size_bytes: 60_117,
            content_digest: Digest32V0([
                190, 16, 238, 86, 154, 10, 18, 201, 70, 49, 224, 213, 242, 94, 94, 230, 39, 179,
                55, 54, 158, 139, 204, 245, 183, 95, 35, 108, 152, 212, 68, 165,
            ]),
            executable: false,
            platform_digest: Digest32V0::hash(b"b02.dev.platform", &[b"portable-json"]),
            source_path_digest: Digest32V0::hash(b"b02.dev.source", &[source.as_slice(), NAME]),
        };
        let mut budget = ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ 60_284)?;
        let catalog = RuntimeModuleCatalogV1::from_reviewed_release_claim_v1(
            REVIEWED_A09_CATALOG,
            &context,
            OBSERVED,
            &entry,
            &mut budget,
        )?;
        assert_eq!(
            (budget.reads_reserved(), budget.bytes_reserved()),
            (1, 60_284)
        );
        let baseline = RuntimeModuleCatalogV1::from_reviewed_json(REVIEWED_A09_CATALOG)?;
        assert_eq!(catalog.digest(), baseline.digest());
        assert_eq!(
            catalog.digest(),
            "be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5"
        );
        assert!(catalog.module_ids().eq(baseline.module_ids()));
        let mut edges = 0;
        let mut domains = 0;
        for id in catalog.module_ids() {
            let row = catalog.module(id).ok_or("missing verified catalog row")?;
            assert_eq!(Some(row), baseline.module(id));
            edges += row.dependencies.len();
            domains += row.authoritative_domains.len();
        }
        assert_eq!((catalog.len(), edges, domains), (40, 94, 47));
        Ok(())
    }
    fn independent_context(
        generation: u64,
    ) -> Result<ContentContextV1, Box<dyn std::error::Error>> {
        let profile = CryptoProfile::CandidateMlDsa65V1.bind(ProfileBinding {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            protocol_version: 1,
            scope: ProfileScope::WholeSystemCandidate,
            activation_height: 0,
            retirement_height: None,
        })?;
        Ok(ContentContextV1::new(
            &profile,
            ContentKind::ReleaseArtifact,
            [7; 64],
            generation,
        )?)
    }

    fn entry_for(catalog: &str, source: &[u8]) -> ArtifactEntryV0 {
        use sha2::Digest as _;
        ArtifactEntryV0 {
            logical_name: NAME.to_vec(),
            media_type: b"application/json".to_vec(),
            size_bytes: catalog.len() as u64,
            content_digest: Digest32V0(sha2::Sha256::digest(catalog.as_bytes()).into()),
            executable: false,
            platform_digest: Digest32V0::hash(b"b02.dev.platform", &[b"portable-json"]),
            source_path_digest: Digest32V0::hash(b"b02.dev.source", &[source, NAME]),
        }
    }

    fn observe_current_claim(
        context: &ContentContextV1,
        entry: &ArtifactEntryV0,
    ) -> Result<ContentClaimV1, Box<dyn std::error::Error>> {
        // This test observation exercises the pinned library's complete read.
        // It is not a publisher signature or production authorization.
        let mut producer_budget =
            ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
        let observed = trnm_release_bundle::content_v1::observe_release_artifact_v1(
            context,
            &mut producer_budget,
            entry,
            &mut Cursor::new(CATALOG.as_bytes()),
        )?;
        assert_eq!(
            (
                producer_budget.reads_reserved(),
                producer_budget.bytes_reserved()
            ),
            (1, observed.claim().content_len() + 1),
        );
        Ok(observed.claim().clone())
    }

    #[test]
    fn fleet_verifies_current_catalog_and_consumes_the_existing_budget()
    -> Result<(), Box<dyn std::error::Error>> {
        let context = independent_context(/*generation*/ 1)?;
        let entry = entry_for(CATALOG, b"fleet-current-catalog-test");
        let claim = observe_current_claim(&context, &entry)?;
        let reserved = claim
            .content_len()
            .checked_add(1)
            .ok_or("reservation overflow")?;
        let mut budget = ContentReadBudget::new(/*max_reads*/ 1, reserved)?;
        let catalog = RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
            &context,
            &claim.encode(),
            &entry,
            &mut budget,
        )?;
        let baseline = RuntimeModuleCatalogV1::canonical()?;
        assert_eq!(catalog.digest(), baseline.digest());
        assert!(catalog.module_ids().eq(baseline.module_ids()));
        for id in baseline.module_ids() {
            assert_eq!(catalog.module(id), baseline.module(id));
        }
        assert_eq!(
            (budget.reads_reserved(), budget.bytes_reserved()),
            (1, reserved)
        );
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &context,
                &claim.encode(),
                &entry,
                &mut budget,
            ),
            Err(CatalogContentErrorV1::Artifact(
                ReleaseContentError::Content(ContentCommitmentError::Budget,)
            )),
        ));
        assert!(budget.exhausted());
        Ok(())
    }

    #[test]
    fn fleet_does_not_accept_the_old_catalog_claim_for_the_current_catalog()
    -> Result<(), Box<dyn std::error::Error>> {
        let context = independent_context(/*generation*/ 1)?;
        let old_entry = entry_for(
            REVIEWED_A09_CATALOG,
            b"a09f6a410113eea200c5d4651d1c61d8dc7e0fea",
        );
        assert_ne!(old_entry.size_bytes, CATALOG.len() as u64);
        let mut before_read =
            ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &context,
                OBSERVED,
                &old_entry,
                &mut before_read,
            ),
            Err(CatalogContentErrorV1::Context),
        ));
        assert_eq!(
            (before_read.reads_reserved(), before_read.bytes_reserved()),
            (0, 0)
        );

        let current_entry = entry_for(CATALOG, b"fleet-current-catalog-test");
        let current_claim = observe_current_claim(&context, &current_entry)?;
        let mut after_read =
            ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &context,
                OBSERVED,
                &current_entry,
                &mut after_read,
            ),
            Err(CatalogContentErrorV1::Artifact(
                ReleaseContentError::Content(ContentCommitmentError::Mismatch,)
            )),
        ));
        assert_eq!(
            (after_read.reads_reserved(), after_read.bytes_reserved()),
            (1, current_claim.content_len() + 1),
        );
        Ok(())
    }

    #[test]
    fn fleet_preserves_decode_context_and_complete_content_rejection_order()
    -> Result<(), Box<dyn std::error::Error>> {
        let context = independent_context(/*generation*/ 1)?;
        let other_context = independent_context(/*generation*/ 2)?;
        let entry = entry_for(CATALOG, b"fleet-current-catalog-test");
        let claim = observe_current_claim(&context, &entry)?;
        let encoded = claim.encode();
        let mut budget = ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &other_context,
                &encoded[..encoded.len() - 1],
                &entry,
                &mut budget,
            ),
            Err(CatalogContentErrorV1::Claim(
                ContentCommitmentError::Encoding
            )),
        ));
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &other_context,
                &encoded,
                &entry,
                &mut budget,
            ),
            Err(CatalogContentErrorV1::Context),
        ));
        let mut wrong_metadata = vec![entry.clone(); 4];
        wrong_metadata[0].logical_name.push(b'x');
        wrong_metadata[1].media_type.push(b'x');
        wrong_metadata[2].executable = true;
        wrong_metadata[3].size_bytes += 1;
        for changed in wrong_metadata {
            assert!(matches!(
                RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                    &context,
                    &encoded,
                    &changed,
                    &mut budget,
                ),
                Err(CatalogContentErrorV1::Context),
            ));
        }
        assert_eq!((budget.reads_reserved(), budget.bytes_reserved()), (0, 0));

        let mut changed_aliases = vec![entry.clone(); 2];
        changed_aliases[0].platform_digest.0[0] ^= 1;
        changed_aliases[1].source_path_digest.0[0] ^= 1;
        for changed in changed_aliases {
            let mut charged =
                ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
            assert!(matches!(
                RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                    &context,
                    &encoded,
                    &changed,
                    &mut charged,
                ),
                Err(CatalogContentErrorV1::Artifact(
                    ReleaseContentError::Content(ContentCommitmentError::Mismatch,)
                )),
            ));
            assert_eq!(
                (charged.reads_reserved(), charged.bytes_reserved()),
                (1, claim.content_len() + 1),
            );
        }
        let mut corrupted_claim = encoded;
        let last = corrupted_claim.len() - 1;
        corrupted_claim[last] ^= 1;
        let mut charged =
            ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ u64::MAX)?;
        assert!(matches!(
            RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
                &context,
                &corrupted_claim,
                &entry,
                &mut charged,
            ),
            Err(CatalogContentErrorV1::Artifact(
                ReleaseContentError::Content(ContentCommitmentError::Mismatch,)
            )),
        ));
        assert_eq!(
            (charged.reads_reserved(), charged.bytes_reserved()),
            (1, claim.content_len() + 1),
        );
        Ok(())
    }
}
