//! Normal owner publication and typed final-use clock integration.
//! Uses only the existing private owner fixture and an eight-byte value.

use super::*;

use std::cell::Cell;
use std::cell::RefCell;
use std::fs::File;

use pretty_assertions::assert_eq;

use crate::ArtifactSelectionTrustV1;
use crate::ArtifactSelectionVerifierV1;
use crate::OwnerCandidateContextV5;
use crate::OwnerTypedSelectedCandidateV5;
use crate::SignedArtifactSelectionV1;
use crate::TrustedArtifactSelectorV1;
use crate::VerifiedArtifactSelectionV1;
use crate::VerifiedCurrentRegistryViewV1;

fn parameter_request(
    service: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let operation_id = id("typed-owner-operation");
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        manifest,
        now,
    )
    .fixture("parameter admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        now,
    )
    .fixture("parameter publication preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, now)
        .fixture("parameter registration preview");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("owner withdrawal scope"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(/*value*/ 1).fixture("first registry generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            issued_at: now,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

fn parameter_selection(
    current: &VerifiedCurrentRegistryViewV1,
    owner_trust: &ArtifactOwnerTrustV1,
    now: u64,
) -> VerifiedArtifactSelectionV1 {
    let selector_key = SigningKey::from_bytes(&[72u8; 32]);
    let compact = current
        .registry()
        .manifest(&id("candidate"))
        .fixture("published parameter record");
    let mut signed = SignedArtifactSelectionV1 {
        selection_id: id("typed-owner-selection"),
        artifact_id: compact.artifact_id.clone(),
        registry_id: owner_trust.registry_id.clone(),
        withdrawal_scope_digest: owner_trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: compact.kind,
        artifact_generation: compact.generation,
        predecessor_id: compact.predecessor_id.clone(),
        content_digest: compact.content_digest,
        objective_digest: compact.objective_digest,
        support_digest: compact.support_digest,
        compatibility_digest: compact.compatibility_digest,
        encoded_size_bytes: compact.encoded_size_bytes,
        selector_id: id("typed-owner-selector"),
        selector_credential_digest: digest("typed-owner-selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: now,
        expires_at: 900,
        signature: [0; 64],
    };
    signed.signature = selector_key.sign(&signed.signing_bytes()).to_bytes();
    let verifier = ArtifactSelectionVerifierV1::new(
        ArtifactSelectionTrustV1 {
            registry_id: owner_trust.registry_id.clone(),
            withdrawal_scope_digest: owner_trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("typed-owner-selector"),
                verifying_key: selector_key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at: None,
            }],
        },
        owner_trust,
    )
    .fixture("independent selector verifier");
    verifier
        .verify(&signed, current, now)
        .fixture("verified parameter selection")
}

#[test]
fn published_parameters_use_fresh_owner_clock_and_close_on_clock_failure() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let owner_trust = config.trust.clone();
    let initial_now = config.now;
    let mut service = LearningArtifactOwnerService::open(config).fixture("open owner");
    let floor_path = directory.path().join("writer").join("withdrawal-floor-v1");
    let durable_floor = fs::read(&floor_path).fixture("persisted withdrawal floor");
    let payload = 42u64.to_be_bytes();
    let mut full = manifest();
    full.kind = ArtifactKind::Parameters;
    full.bytes_digest = Digest32::of_bytes(&payload);
    full.encoded_size_bytes = payload.len() as u64;
    full.compatibility_digest = digest("typed-owner-u64");
    let request = parameter_request(&service, full.clone(), payload.to_vec(), initial_now);

    let now = Cell::new(initial_now);
    let samples = RefCell::new(Vec::new());
    let mut clock = || -> Result<u64, LearningArtifactOwnerServiceError> {
        let next = now
            .get()
            .checked_add(/*rhs*/ 1)
            .ok_or(LearningArtifactOwnerServiceError::ClockUnavailable)?;
        now.set(next);
        samples.borrow_mut().push(next);
        Ok(next)
    };
    let publication = service
        .publish(request)
        .fixture("publish parameters through real owner");
    let published_at = now.get();
    assert_eq!(publication.acknowledged_at, published_at);
    let current = service
        .current_registry_view(published_at)
        .fixture("read authenticated owner CURRENT");
    let snapshot = current.receipt();
    assert_eq!(snapshot.head_digest, publication.registry_head_digest);
    assert_eq!(current.witness_digest(), publication.witness_digest);
    let expected_compact = current
        .registry()
        .manifest(&full.artifact_id)
        .fixture("actual published compact manifest")
        .clone();
    assert_eq!(expected_compact.kind, ArtifactKind::Parameters);
    let selection = parameter_selection(&current, &owner_trust, published_at);
    assert!(!selection.authority().grants_any());

    // Open the immutable files written by publication, without fabricating a
    // registry snapshot or bypassing signed CURRENT/selection verification.
    let snapshot_file = File::open(directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        snapshot.head_digest, snapshot.file_digest
    )))
    .fixture("open actual registry snapshot");
    let payload_file = File::open(
        directory
            .path()
            .join("payloads")
            .join(format!("{}-{}.bin", full.artifact_id, full.bytes_digest)),
    )
    .fixture("open actual published payload");
    let decoded_at = Cell::new(/*value*/ 0u64);
    let decoder_calls = Cell::new(/*value*/ 0usize);
    let mut typed = OwnerTypedSelectedCandidateV5::load(
        snapshot_file,
        payload_file,
        selection,
        OwnerCandidateContextV5 {
            owner: &service,
            manifest: &full,
            now: published_at,
            clock: &mut clock,
        },
        full.compatibility_digest,
        |bytes, compact| -> Result<u64, std::io::Error> {
            assert_eq!(compact, &expected_compact);
            assert_eq!(bytes, payload.as_slice());
            decoded_at.set(now.get());
            decoder_calls.set(decoder_calls.get() + 1);
            let encoded: [u8; 8] = bytes
                .try_into()
                .map_err(|_| std::io::Error::from(std::io::ErrorKind::InvalidData))?;
            Ok(u64::from_be_bytes(encoded))
        },
    )
    .fixture("load typed parameters through owner wrapper");
    let loaded_at = now.get();
    assert!(decoded_at.get() > published_at);
    assert!(loaded_at > decoded_at.get());
    assert_eq!(typed.spec().manifest, expected_compact);

    let samples_before_use = samples.borrow().len();
    let consumed_at = Cell::new(/*value*/ 0u64);
    let value = typed
        .with_owner(&service, loaded_at, &mut clock, |value| {
            consumed_at.set(now.get());
            *value
        })
        .fixture("bounded final use through current owner");
    assert_eq!(value, 42);
    assert_eq!(decoder_calls.get(), 1);
    assert!(consumed_at.get() > loaded_at);
    {
        let observed = samples.borrow();
        let use_samples = &observed[samples_before_use..];
        assert!(use_samples.len() >= 2);
        assert_eq!(use_samples.last().copied(), Some(consumed_at.get()));
        assert!(observed.windows(/*size*/ 2).all(|pair| pair[0] < pair[1]));
    }
    assert_eq!(
        service
            .current_registry_view(now.get())
            .fixture("final authenticated CURRENT")
            .receipt(),
        snapshot
    );
    assert_eq!(
        fs::read(&floor_path).fixture("unchanged persisted withdrawal floor"),
        durable_floor
    );
    let status = service.status(now.get());
    assert!(status.ready);
    assert_eq!(status.successful_requests, 1);
    assert_eq!(status.rejected_requests, 0);
    assert!(status.recovery_required.is_none());

    let consumed_after_failure = Cell::new(/*value*/ false);
    let mut failed_clock = || Err(LearningArtifactOwnerServiceError::ClockUnavailable);
    assert!(matches!(
        typed.with_owner(&service, now.get(), &mut failed_clock, |_| {
            consumed_after_failure.set(true);
        }),
        Err(crate::OwnerTypedCandidateErrorV5::Owner(
            LearningArtifactOwnerServiceError::ClockUnavailable
        ))
    ));
    assert!(matches!(
        typed.with_owner(&service, now.get(), &mut clock, |_| {
            consumed_after_failure.set(true);
        }),
        Err(crate::OwnerTypedCandidateErrorV5::Typed(
            crate::TypedCandidateErrorV5::Current(crate::PinnedCandidateLoadError::Unavailable)
        ))
    ));
    assert!(!consumed_after_failure.get());
}
