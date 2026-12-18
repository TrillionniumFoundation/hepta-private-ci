//! Deterministic time-of-use controls around actual signed registry disk reads.
//! Only this private test injects elapsed time; product callers use native time.

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactOwnerHostError;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

use super::DenseCellHeadLoadErrorV1 as E;
use super::current_registry;
use crate as public_api;

#[allow(
    dead_code,
    reason = "shared actual-owner fixture also qualifies public integration APIs"
)]
#[path = "dense_cell_head_test_support.rs"]
mod support;
use support::*;

#[derive(Clone, Copy, Debug)]
enum Window {
    Source,
    ParentManifest,
    CandidateManifest,
    WriterLease,
    HeadSigner,
}

#[tokio::test]
async fn native_use_resamples_time_after_actual_current_io_before_numeric_entry() -> TestResult<()>
{
    for window in [
        Window::Source,
        Window::ParentManifest,
        Window::CandidateManifest,
        Window::WriterLease,
        Window::HeadSigner,
    ] {
        let mut source = Source::new().await?;
        let mut storage = Owner::new()?;
        let mut expiry = now() + 120_000;
        match window {
            Window::Source => {
                source.grant.expires_at_unix_seconds = (expiry / 1_000) as i64;
                source.current = source
                    .store
                    .grant_shared_experience(
                        &source.access,
                        &source.grant,
                        source.current.policy_revision(),
                    )
                    .await?;
                expiry = source.current.expires_at_unix_seconds() as u64 * 1_000;
            }
            Window::WriterLease => {
                storage.config.writer_lease.expires_at = expiry;
                storage.config.writer_lease.signature = storage
                    .key
                    .sign(&storage.config.writer_lease.signing_bytes())
                    .to_bytes();
            }
            Window::HeadSigner => storage.config.trust.head_signers[0].expires_at = expiry,
            Window::ParentManifest | Window::CandidateManifest => {}
        }
        let mut owner = storage.open()?;
        let candidate = candidate()?;
        let mut spec = specification(&source, &candidate)?;
        match window {
            Window::ParentManifest => {
                let old = validate_artifact_manifest_v2(spec.parent_manifest.clone(), now())?
                    .manifest_digest;
                spec.parent_manifest.expires_at = expiry;
                let new = validate_artifact_manifest_v2(spec.parent_manifest.clone(), now())?
                    .manifest_digest;
                spec.manifest
                    .lineage_digests
                    .retain(|digest| *digest != old);
                spec.manifest.lineage_digests.push(new);
            }
            Window::CandidateManifest => spec.manifest.expires_at = expiry,
            Window::Source | Window::WriterLease | Window::HeadSigner => {}
        }
        for (manifest, payload) in [
            (spec.parent_manifest.clone(), spec.parent.to_bytes()?),
            (spec.manifest.clone(), candidate.to_bytes()?),
        ] {
            storage.publish(&mut owner, manifest, payload)?;
        }
        let before_io = now();
        assert!(before_io < expiry);
        let parent = validate_artifact_manifest_v2(spec.parent_manifest, before_io)?;
        let manifest = validate_artifact_manifest_v2(spec.manifest, before_io)?;
        let input = batch(&candidate)?;
        // Old time held constant is the explicit distinguishing control: the
        // very same real files and signed receipts are still valid at this cut.
        let mut old_time_samples = 0;
        let valid = current_registry(&owner, &manifest, &parent, &source.current, || {
            old_time_samples += 1;
            Ok(before_io)
        })?;
        assert_eq!(old_time_samples, 2);
        let baseline = candidate.head().evaluate(&input)?;
        assert_eq!(valid.registry().snapshot(), owner.registry().snapshot());
        assert_eq!(baseline.action_logits_q24.as_ref(), &[Q, Q / 4]);

        let mut fresh_time_samples = 0;
        let mut numeric_entries = 0;
        let result = current_registry(&owner, &manifest, &parent, &source.current, || {
            fresh_time_samples += 1;
            Ok(if fresh_time_samples == 1 {
                before_io
            } else {
                expiry + 1
            })
        })
        .map(|_| {
            numeric_entries += 1;
            candidate.head().evaluate(&input)
        });
        assert_eq!((fresh_time_samples, numeric_entries), (2, 0), "{window:?}");
        match window {
            Window::Source => assert!(matches!(result, Err(E::Source(_)))),
            Window::ParentManifest | Window::CandidateManifest => {
                assert!(matches!(
                    result,
                    Err(E::Manifest(ArtifactClosureError::ManifestTimeWindow))
                ));
            }
            Window::WriterLease => assert!(matches!(
                result,
                Err(E::Binding("artifact owner unavailable"))
            )),
            Window::HeadSigner => assert!(matches!(
                result,
                Err(E::Owner(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::SignerRevoked
                )))
            )),
        }
    }
    Ok(())
}
