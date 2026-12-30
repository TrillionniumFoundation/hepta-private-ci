use super::*;
use trnm_protocol::content_commitment::ContentKind;
use trnm_protocol::crypto_profile::CryptoProfile;
use trnm_protocol::crypto_profile::ProfileBinding;
use trnm_protocol::crypto_profile::ProfileScope;
use trnm_release_bundle::Digest32V0;

// Exact bytes of the prior local B02 observation, kept outside the
// producer invocation. No claim or signing credential is created here.
const OBSERVED: &[u8; 213] = &[
    67, 67, 72, 49, 165, 136, 225, 94, 52, 2, 232, 139, 86, 69, 255, 211, 177, 15, 185, 186, 64,
    215, 74, 104, 85, 243, 95, 221, 34, 165, 188, 131, 251, 51, 153, 81, 219, 124, 235, 148, 140,
    110, 102, 177, 205, 126, 199, 170, 175, 58, 2, 156, 53, 236, 89, 58, 253, 27, 233, 207, 239, 3,
    48, 198, 41, 186, 2, 222, 2, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 235, 123, 191, 204,
    246, 53, 88, 31, 93, 155, 153, 247, 15, 226, 141, 6, 68, 253, 68, 89, 122, 71, 199, 1, 231,
    109, 142, 195, 133, 16, 174, 244, 255, 54, 36, 221, 180, 155, 25, 224, 233, 253, 84, 100, 57,
    82, 117, 182, 241, 99, 248, 194, 249, 117, 228, 172, 65, 194, 6, 186, 131, 244, 16, 251, 208,
    29,
];

#[test]
fn fleet_loads_the_previously_observed_chain_catalog() -> Result<(), Box<dyn std::error::Error>> {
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
            190, 16, 238, 86, 154, 10, 18, 201, 70, 49, 224, 213, 242, 94, 94, 230, 39, 179, 55,
            54, 158, 139, 204, 245, 183, 95, 35, 108, 152, 212, 68, 165,
        ]),
        executable: false,
        platform_digest: Digest32V0::hash(b"b02.dev.platform", &[b"portable-json"]),
        source_path_digest: Digest32V0::hash(b"b02.dev.source", &[source.as_slice(), NAME]),
    };
    let mut budget = ContentReadBudget::new(/*max_reads*/ 1, /*max_bytes*/ 60_284)?;
    let catalog = RuntimeModuleCatalogV1::canonical_with_release_claim_v1(
        &context,
        OBSERVED,
        &entry,
        &mut budget,
    )
    .map_err(|error| {
        format!(
            "{error:?}; context_matches={:?}; selected_profile={}; logical_name_matches={}; media_type_matches={}; executable={}; declared_bytes={}; embedded_bytes={}",
            ContentClaimV1::decode(OBSERVED).map(|claim| claim.context() == &context),
            context.profile_id().to_hex(),
            entry.logical_name.as_slice() == NAME,
            entry.media_type.as_slice() == b"application/json",
            entry.executable,
            entry.size_bytes,
            CATALOG.len(),
        )
    })?;
    assert_eq!(
        (budget.reads_reserved(), budget.bytes_reserved()),
        (1, 60_284)
    );
    let baseline = RuntimeModuleCatalogV1::canonical()?;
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
