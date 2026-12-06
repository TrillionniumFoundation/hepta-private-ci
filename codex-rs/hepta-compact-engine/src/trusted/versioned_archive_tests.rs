use super::*;
use crate::trusted::archive_codec::Decoder;
use crate::trusted::archive_codec::Encoder;
use crate::trusted::archive_codec::Wire;

const ARCHIVE_DOMAIN: &[u8] = b"hepta.compaction.publication-archive.v1\0";

// Original branch policy encoding, before the additive V3 namespace. Keep this
// encoder independent of the new production domain and digest implementation.
fn original_policy_digest(policy: &CompactionPolicyV3) -> Digest32 {
    let mut bytes = b"hepta.compaction-policy.v2".to_vec();
    let identifier = policy.policy_id.as_str().as_bytes();
    bytes.extend_from_slice(&(identifier.len() as u64).to_be_bytes());
    bytes.extend_from_slice(identifier);
    for digest in [
        policy.algorithm_digest,
        policy.compatibility_digest,
        policy.tokenizer_digest,
        policy.tokenizer_implementation_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for count in [
        u64::from(policy.maximum_retained_records),
        policy.maximum_retained_bytes,
        policy.maximum_retained_tokens,
        policy.maximum_payload_bytes,
        policy.maximum_payload_tokens,
    ] {
        bytes.extend_from_slice(&count.to_be_bytes());
    }
    let mut protected = policy.protected_record_ids.iter().collect::<Vec<_>>();
    protected.sort();
    bytes.extend_from_slice(&(protected.len() as u64).to_be_bytes());
    for record in protected {
        let identifier = record.as_str().as_bytes();
        bytes.extend_from_slice(&(identifier.len() as u64).to_be_bytes());
        bytes.extend_from_slice(identifier);
    }
    Digest32::of_bytes(&bytes)
}

#[test]
fn signed_original_policy_receipt_cannot_enter_versioned_publication_or_replay()
-> Result<(), CompactionAdmissionErrorV1> {
    let owner = id("agent:versioned:owner");
    let fixture = ProductTrustFixture::new(&owner);
    let publication = sealed_publication(&fixture, &["memory:versioned"], 1, 1, None, "versioned");
    let payload = &publication.candidate().semantic_payload().payload;
    let reopened =
        VerifiedCompactionPublicationV1::reopen(publication.archive(), payload, &fixture.registry)?;
    assert_eq!(reopened.archive(), publication.archive());
    assert_eq!(reopened.proof().proof, publication.proof().proof);
    assert_eq!(
        reopened
            .proof()
            .witness
            .verify_proof(&reopened.proof().proof),
        Ok(())
    );

    // Read the exact persisted request. The only changed obligation is a valid
    // tokenizer signature that binds the source branch's V2 policy domain.
    let mut input = Decoder::new(publication.archive(), ARCHIVE_DOMAIN)?;
    let version = u32::read(&mut input)?;
    let archived_owner = StableId::read(&mut input)?;
    let root = Digest32::read(&mut input)?;
    let manifest = Digest32::read(&mut input)?;
    let accepted_at = u64::read(&mut input)?;
    let mut request = CompactionPublicationRequestV1::read(&mut input)?;
    let request_digest = Digest32::read(&mut input)?;
    let candidate = Digest32::read(&mut input)?;
    let checkpoint = Digest32::read(&mut input)?;
    let proof = Digest32::read(&mut input)?;
    input.finish()?;
    assert_ne!(
        original_policy_digest(&request.evidence.policy),
        request.evidence.policy.digest()
    );
    let foreign = original_policy_digest(&request.evidence.policy);
    let receipt = &mut request.evidence.token_accounting_receipt;
    receipt.policy_digest = foreign;
    receipt.signature = fixture
        .tokenizer_key
        .sign(&receipt.signing_bytes()?)
        .to_bytes();
    request.evidence.semantic_payload.payload = payload.clone();
    let rejection =
        VerifiedCompactionPublicationV1::verify(request.clone(), &fixture.registry, accepted_at);
    assert!(matches!(
        rejection,
        Err(CompactionAdmissionErrorV1::Invalid(
            "token batch subject substitution"
        ))
    ));

    // Re-encode the foreign-domain request into a well-formed archive so replay
    // must reject its signed obligation before any outer digest comparison.
    let mut output = Encoder::new(ARCHIVE_DOMAIN)?;
    version.write(&mut output)?;
    archived_owner.write(&mut output)?;
    root.write(&mut output)?;
    manifest.write(&mut output)?;
    accepted_at.write(&mut output)?;
    request.write(&mut output)?;
    request_digest.write(&mut output)?;
    candidate.write(&mut output)?;
    checkpoint.write(&mut output)?;
    proof.write(&mut output)?;
    assert!(matches!(
        VerifiedCompactionPublicationV1::reopen(&output.finish(), payload, &fixture.registry),
        Err(CompactionAdmissionErrorV1::Invalid(
            "token batch subject substitution"
        ))
    ));
    Ok(())
}
