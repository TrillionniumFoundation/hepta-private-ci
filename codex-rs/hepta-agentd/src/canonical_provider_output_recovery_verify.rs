//! The configured writer verifies both signatures; persistence is not permission.
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;

use super::CanonicalProviderOutputCaptureBindingV1;
use super::Error;
use super::SignedCanonicalProviderOutputOutcomeV1;
use super::canonical_provider_output_outcome_relation_payload_v1;

pub(super) fn verify_observer_pair(
    writer: &LedgerWriter,
    binding: &CanonicalProviderOutputCaptureBindingV1,
    signed: &SignedCanonicalProviderOutputOutcomeV1,
    now: u64,
) -> Result<(), Error> {
    let relation = canonical_provider_output_outcome_relation_payload_v1(binding, &signed.outcome)?;
    let verifier = writer.verifier();
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &signed.outcome_evidence,
            &outcome_signing_payload_v2(&signed.outcome),
            now,
        )
        .map_err(codex_hepta_learning_ledger::ProductionLedgerError::from)?;
    let relation_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &signed.relation_evidence,
            &relation,
            now,
        )
        .map_err(codex_hepta_learning_ledger::ProductionLedgerError::from)?;
    if observer.principal() != relation_observer.principal()
        || observer.controller_id() != relation_observer.controller_id()
        || observer.principal() != &signed.outcome.observer
    {
        return Err(Error::Binding(
            "canonical output original independent Observer",
        ));
    }
    // Preserve the writer's original four independence checks before durable
    // intent publication too. Old Generator evidence is not renewed here.
    let snapshot = writer.snapshot()?;
    let original = snapshot
        .records()
        .iter()
        .find(|record| {
            matches!(&record.event, LedgerEvent::AuthenticatedDecisionV2(value)
            if value.record_id == binding.decision_record_id)
        })
        .ok_or(Error::Binding("original Generator Decision absent"))?;
    let LedgerEvent::AuthenticatedDecisionV2(generator) = &original.event else {
        return Err(Error::Binding("original Generator Decision type"));
    };
    let principal = observer.principal();
    if generator.generator_id == principal.principal_id
        || generator.generator_controller_id == *observer.controller_id()
        || generator.generator_credential_chain_digest == principal.credential_chain_digest
        || generator.generator_signing_key_digest == principal.signing_key_digest
    {
        return Err(Error::Binding("canonical Generator/Observer independence"));
    }
    Ok(())
}
