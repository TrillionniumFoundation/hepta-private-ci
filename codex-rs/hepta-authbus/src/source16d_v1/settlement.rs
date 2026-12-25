use crate::source16d_v1::AuthBusAlgorithm;
use crate::source16d_v1::AuthBusSignature;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::source16d_v1::AuthBusAuthorityError;
use crate::source16d_v1::push_id;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SettlementStatus {
    Completed,
    Rejected,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SettlementEvidenceClaims {
    pub issuer_id: StableId,
    pub key_epoch: Generation,
    pub reservation_id: StableId,
    pub operation_id: StableId,
    pub status: SettlementStatus,
    pub observed_cost: u64,
    pub terminal_evidence_digest: Digest32,
    pub observed_at_ms: u64,
    pub expires_at_ms: u64,
}

impl SettlementEvidenceClaims {
    pub fn signing_bytes(&self) -> Vec<u8> {
        self.signing_bytes_for(AuthBusAlgorithm::Ed25519V1)
    }

    pub fn signing_bytes_for(&self, algorithm: AuthBusAlgorithm) -> Vec<u8> {
        let mut bytes = match algorithm {
            AuthBusAlgorithm::Ed25519V1 => b"hepta.authbus.settlement-evidence.v1\0".as_slice(),
            AuthBusAlgorithm::MlDsa65V2 => b"hepta.authbus.settlement-evidence.pq.v2\0".as_slice(),
        }
        .to_vec();
        push_id(&mut bytes, &self.issuer_id);
        bytes.extend_from_slice(&self.key_epoch.get().to_be_bytes());
        push_id(&mut bytes, &self.reservation_id);
        push_id(&mut bytes, &self.operation_id);
        bytes.push(match self.status {
            SettlementStatus::Completed => 1,
            SettlementStatus::Rejected => 2,
        });
        bytes.extend_from_slice(&self.observed_cost.to_be_bytes());
        bytes.extend_from_slice(self.terminal_evidence_digest.as_array());
        bytes.extend_from_slice(&self.observed_at_ms.to_be_bytes());
        bytes.extend_from_slice(&self.expires_at_ms.to_be_bytes());
        bytes
    }
}

pub struct SignedSettlementEvidence {
    pub claims: SettlementEvidenceClaims,
    pub signature: AuthBusSignature,
}

pub(crate) struct AuthenticatedSettlementEvidence {
    claims: SettlementEvidenceClaims,
    evidence_digest: Digest32,
}

impl SignedSettlementEvidence {
    pub(crate) fn receipt_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.authbus.settlement-receipt.v1\0".to_vec();
        bytes.extend_from_slice(&self.claims.signing_bytes_for(self.signature.algorithm()));
        bytes.extend_from_slice(&self.signature);
        Digest32::of_bytes(&bytes)
    }

    pub(crate) fn authenticate(
        &self,
        issuer: &crate::source16d_v1::IssuerRecord,
        reservation_id: &StableId,
        operation_id: &StableId,
        now_ms: u64,
    ) -> Result<AuthenticatedSettlementEvidence, AuthBusAuthorityError> {
        if issuer.purpose != crate::source16d_v1::IssuerPurpose::Settlement
            || self.claims.issuer_id != issuer.issuer_id
            || self.claims.key_epoch != issuer.key_epoch
        {
            return Err(AuthBusAuthorityError::SettlementIssuerMismatch);
        }
        if &self.claims.reservation_id != reservation_id
            || &self.claims.operation_id != operation_id
        {
            return Err(AuthBusAuthorityError::SettlementEvidenceMismatch);
        }
        if issuer.state != crate::source16d_v1::IssuerLifecycleState::Active {
            return Err(AuthBusAuthorityError::SettlementIssuerRevoked);
        }
        if self.claims.terminal_evidence_digest.is_zero()
            || self.claims.observed_at_ms == 0
            || self.claims.observed_at_ms > now_ms
            || now_ms >= self.claims.expires_at_ms
            || (self.claims.status == SettlementStatus::Rejected && self.claims.observed_cost != 0)
        {
            return Err(AuthBusAuthorityError::InvalidSettlementEvidence);
        }
        issuer
            .verifying_key
            .verify(
                &self
                    .claims
                    .signing_bytes_for(issuer.verifying_key.algorithm()),
                &self.signature,
            )
            .map_err(|_| AuthBusAuthorityError::InvalidSettlementSignature)?;
        Ok(AuthenticatedSettlementEvidence {
            claims: self.claims.clone(),
            evidence_digest: self.receipt_digest(),
        })
    }
}

impl AuthenticatedSettlementEvidence {
    pub(crate) fn claims(&self) -> &SettlementEvidenceClaims {
        &self.claims
    }

    pub(crate) fn evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Settlement {
    pub reservation_id: StableId,
    pub operation_id: StableId,
    pub state: crate::source16d_v1::ReservationState,
    pub reserved_amount: u64,
    pub observed_cost: u64,
    pub terminal_evidence_digest: Digest32,
    pub settlement_digest: Digest32,
    pub reservation_revision: u64,
    pub authority: AuthorityPosture,
}
