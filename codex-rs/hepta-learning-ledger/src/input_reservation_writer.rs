//! Signed admission of a reservation through the original writer and witness.
//!
//! Freshness here means a new ledger append acknowledged by that witness. It
//! proves neither fresh RunStart publication nor worker entry. Agentd must bind
//! those separate owner facts before using a reservation for execution.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LedgerWriter;
use super::ProductionLedgerError;
use super::require_role;
use super::signed_evidence_digest;
use super::validate_witness_state;
use crate::AppendDisposition;
use crate::AppendReceipt;
use crate::AuthenticatedInputReservationRecordV1;
use crate::InputReservationContextV1;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::LedgerWitnessFrontier;
use crate::SignedLearningEvidenceV1;

/// Bounded claims for the current Generator to sign. The writer authenticates
/// its own binding and signer; external capture/RunStart claims require their
/// actual owners. The two authority epochs belong to separate owners.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductionInputReservationV1 {
    pub record_id: StableId,
    pub episode_id: StableId,
    pub context: InputReservationContextV1,
    pub expected_trust_distribution_digest: Digest32,
    pub expected_trust_generation: u64,
}

/// Exact retries retain historical identity and never reconstruct fresh state,
/// including a retry that acknowledges a previously unwitnessed final event.
#[derive(Debug)]
pub enum InputReservationAppendOutcomeV1 {
    Fresh(FreshAcknowledgedInputReservationV1),
    Historical(AppendReceipt),
}

/// Only the original writer's successful new-append branch constructs this.
/// It is deliberately not Clone, serializable or constructible from receipts.
/// This owner-local fact grants no worker, training, adoption or model-use right.
#[derive(Debug)]
#[must_use]
pub struct FreshAcknowledgedInputReservationV1 {
    record: Box<AuthenticatedInputReservationRecordV1>,
    append: AppendReceipt,
    witness: LedgerWitnessFrontier,
}

impl FreshAcknowledgedInputReservationV1 {
    pub fn record(&self) -> &AuthenticatedInputReservationRecordV1 {
        &self.record
    }

    pub fn append(&self) -> &AppendReceipt {
        &self.append
    }

    pub fn witness(&self) -> LedgerWitnessFrontier {
        self.witness
    }
}

/// Independent signing domain for every input commitment and the exact active
/// trust distribution. Signer identity comes from SignedLearningEvidenceV1;
/// clients cannot supply the authenticated record's Generator metadata.
pub fn input_reservation_signing_payload_v1(
    request: &ProductionInputReservationV1,
) -> Result<Vec<u8>, ProductionLedgerError> {
    request.context.validate_structure()?;
    if request.expected_trust_distribution_digest.is_zero()
        || request.expected_trust_generation == 0
    {
        return Err(ProductionLedgerError::Binding(
            "input reservation trust identity",
        ));
    }
    let mut bytes = b"hepta.learning-ledger.production-input-reservation.v1".to_vec();
    for id in [&request.record_id, &request.episode_id] {
        let text = id.as_str().as_bytes();
        bytes.extend_from_slice(&(text.len() as u32).to_be_bytes());
        bytes.extend_from_slice(text);
    }
    crate::input_reservation::encode_context(&mut bytes, &request.context);
    bytes.extend_from_slice(request.expected_trust_distribution_digest.as_array());
    bytes.extend_from_slice(&request.expected_trust_generation.to_be_bytes());
    Ok(bytes)
}

impl LedgerWriter {
    /// Verify current Generator evidence, append through the owned backend and
    /// sync the independent witness. Only this call's Appended result can be
    /// Fresh; errors, historical queries and exact retries cannot mint it.
    ///
    /// `now` is the host's current clock for admission, not permission to defer
    /// worker entry. External source facts and later entry require separate
    /// current owner checks. No worker callback is exposed by this method.
    pub fn append_input_reservation_v1(
        &mut self,
        request: ProductionInputReservationV1,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<InputReservationAppendOutcomeV1, ProductionLedgerError> {
        let payload = input_reservation_signing_payload_v1(&request)?;
        if request.context.ledger_binding != self.backend.binding()
            || request.context.objective_digest != self.trust.verifier().objective_digest()
            || request.expected_trust_distribution_digest != self.trust.distribution_digest()
            || request.expected_trust_generation != self.trust.generation()
        {
            return Err(ProductionLedgerError::Binding(
                "input reservation owner or trust",
            ));
        }
        let verified = self.verify_current_evidence(
            LearningEvidenceRoleV1::Generator,
            evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Generator)?;
        let principal = verified.principal();
        let predecessor = request.context.predecessor_chain_digest;
        let record = AuthenticatedInputReservationRecordV1 {
            record_id: request.record_id,
            episode_id: request.episode_id,
            context: request.context,
            generator_id: principal.principal_id.clone(),
            generator_controller_id: verified.controller_id().clone(),
            generator_credential_chain_digest: principal.credential_chain_digest,
            generator_signing_key_digest: principal.signing_key_digest,
            generator_scope_digest: principal.scope_digest,
            generator_authority_epoch: principal.authority_epoch,
            trust_distribution_digest: self.trust.distribution_digest(),
            trust_generation: self.trust.generation(),
            authentication_digest: signed_evidence_digest(evidence),
        };
        let before = self.backend.frontier()?;
        let before_witness = self.witness.frontier()?;
        let before_lag =
            validate_witness_state(self.backend.core()?.records(), before, before_witness)?;
        let append = self.commit(
            predecessor,
            LedgerEvent::AuthenticatedInputReservationV1(record.clone()),
        )?;
        if append.disposition == AppendDisposition::IdempotentReplay {
            return Ok(InputReservationAppendOutcomeV1::Historical(append));
        }
        let after = self.backend.frontier()?;
        let witness = self.witness.frontier()?;
        // Use the existing topology-aware validator above: an empty segmented
        // ledger at segment zero may have a pristine witness with no segment.
        if before_lag != 0
            || predecessor != before.anchor.chain_digest
            || before.anchor.sequence.checked_add(/*rhs*/ 1) != Some(append.sequence.get())
            || after != witness
            || witness.anchor.sequence != append.sequence.get()
            || witness.anchor.chain_digest != append.chain_digest
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(InputReservationAppendOutcomeV1::Fresh(
            FreshAcknowledgedInputReservationV1 {
                record: Box::new(record),
                append,
                witness,
            },
        ))
    }
}
