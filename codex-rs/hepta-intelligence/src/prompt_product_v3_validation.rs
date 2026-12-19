//! Keep registry authority and compiler snapshot domains explicitly related.
use super::PreparedPromptDeliveryV3;
use super::PromptProductV3Error;
use super::PromptRegistryCompiledContextV3;
use super::RegistryAuthorityVerifier;
use super::context_snapshot;
use super::preparation_binding_digest;
use codex_hepta_context_compiler::verify_admission_snapshot_successor_v2;

pub(super) fn validate_prepared(
    compiled: &PromptRegistryCompiledContextV3,
    prepared: &PreparedPromptDeliveryV3,
) -> Result<(), PromptProductV3Error> {
    compiled.validate()?;
    prepared
        .authority_successor
        .validate(&compiled.authority_snapshot)
        .map_err(|error| PromptProductV3Error::Registry(error.to_string()))?;
    let verifier = RegistryAuthorityVerifier {
        authority: prepared.authority_successor.current(),
        expected_predecessor: Some(compiled.verified_snapshot.snapshot_digest()),
    };
    let expected = verify_admission_snapshot_successor_v2(
        context_snapshot(
            prepared.authority_successor.current(),
            Some(compiled.verified_snapshot.snapshot_digest()),
        )?,
        &compiled.verified_snapshot,
        &verifier,
    )
    .map_err(PromptProductV3Error::Context)?;
    prepared
        .preparation
        .validate_for(
            &compiled.attachment,
            &compiled.serialized_context,
            &compiled.model_profile,
        )
        .map_err(PromptProductV3Error::Context)?;
    if prepared.authority.grants_any()
        || prepared.verified_snapshot != expected
        || prepared.preparation.admission_snapshot_digest() != expected.snapshot_digest()
        || prepared.preparation_binding_digest
            != preparation_binding_digest(
                &prepared.preparation,
                prepared.authority_successor.lineage_digest(),
                compiled.source_binding_digest,
                compiled.tokenization_proof_digest,
            )
    {
        return Err(PromptProductV3Error::Integrity);
    }
    Ok(())
}
