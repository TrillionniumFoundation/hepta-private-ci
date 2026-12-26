//! Authenticated clock and signer bounds at the original candidate-use boundary.

use super::tests::digest;
use super::tests::id;
use super::tests::manifest;
use super::tests::signed_head;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use super::*;

use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

#[test]
fn authenticated_current_retains_original_clock_and_signer_bounds() {
    for (label, head_expiry, signer_expiry, revoked_at, consume_at) in [
        ("head expiry", 25, 10_000, None, 26),
        ("signer expiry", 1_000, 25, None, 26),
        ("known signer revocation", 1_000, 10_000, Some(25), 25),
        ("clock rewind", 1_000, 10_000, None, 19),
    ] {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope().digest();
        let mut trust = trust(&key, scope);
        trust.head_signers[0].expires_at = signer_expiry;
        trust.head_signers[0].revoked_at = revoked_at;
        let verifier = ArtifactOwnerVerifierV1::new(trust).fixture("original trust");
        let validated = crate::validate_artifact_manifest_v2(manifest(), /*now*/ 20)
            .fixture("validated source");
        let indexed = crate::published_manifest::project_published_manifest_v2(&validated);
        let mut registry = ArtifactRegistry::new();
        registry
            .append(ArtifactEvent::Register {
                event_id: id("register"),
                manifest: indexed.clone(),
            })
            .fixture("registered exact source");
        let receipt = write_registry_snapshot_beneath(
            directory.path(),
            "current.snapshot",
            &registry,
            digest("binding"),
        )
        .fixture("immutable registry");
        write_candidate_payload_beneath(
            directory.path(),
            "model.bin",
            &registry,
            &indexed.artifact_id,
            b"payload",
        )
        .fixture("immutable payload");
        let mut head = signed_head(&key, scope, receipt.head_digest);
        head.witness.expires_at = head_expiry;
        head.signature = key.sign(&head.signing_bytes()).to_bytes();
        let requirement = RegistryHeadRequirementV1 {
            registry_id: id("learning-artifacts"),
            minimum_generation: Generation::new(/*value*/ 1).fixture("generation"),
            expected_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            now: 20,
        };
        let view = || {
            verifier
                .verify_current_registry_view(
                    File::open(directory.path().join("current.snapshot")).fixture("registry fd"),
                    receipt,
                    &head,
                    &requirement,
                )
                .fixture("authentic opaque CURRENT")
        };
        let first = view();
        first
            .validity()
            .validate_at(/*now*/ 20)
            .fixture("issuance is valid");
        let validity = first.validity();
        let loaded = crate::load_pinned_candidate(
            File::open(directory.path().join("current.snapshot")).fixture("registry fd"),
            File::open(directory.path().join("model.bin")).fixture("payload fd"),
            crate::PinnedCandidateSpec {
                registry_receipt: receipt,
                manifest: indexed,
            },
        )
        .fixture("original payload");
        let mut candidate = crate::RevalidatingCandidate::new(loaded);
        assert_eq!(
            candidate.with_current(first, consume_at, |_| panic!(
                "invalid view consumed: {label}"
            )),
            Err::<(), _>(crate::PinnedCandidateLoadError::CurrentValidity),
            "{label}",
        );
        assert_eq!(
            validity.validate_at(consume_at),
            Err(crate::PinnedCandidateLoadError::CurrentValidity)
        );
        assert_eq!(
            candidate.with_current(view(), /*now*/ 20, |_| ()),
            Err(crate::PinnedCandidateLoadError::Unavailable),
            "old view must not revive the cache after {label}",
        );
    }
}
