//! A bounded private recovery record. It is never accepted as append authority.
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::SharedTerminalCreditJournalErrorV1 as Error;
use super::SharedTerminalCreditV1 as Intent;

type Result<T> = std::result::Result<T, Error>;
const DOMAIN: &str = "hepta.agentd.private-credit-attempt.v1";
pub(super) const LIMIT: usize = 256 * 1024;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Attempt {
    domain: String,
    operation: [u8; 32],
    ledger: [u8; 32],
    predecessor: [u8; 32],
    batch: String,
    episode: String,
    outcome: String,
    allocator: String,
    credentials: [u8; 32],
    signing_key_digest: [u8; 32],
    allocator_scope: [u8; 32],
    allocator_epoch: u64,
    authenticated: u64,
    valid_until: u64,
    value: i64,
    allocations: Vec<(String, i64)>,
    residual: i64,
    support: [u8; 32],
    finalized: bool,
    evidence: String,
    principal: String,
    role: String,
    trust: [u8; 32],
    scope: [u8; 32],
    objective: [u8; 32],
    epoch: u64,
    issued: u64,
    expires: u64,
    payload: [u8; 32],
    signature: Vec<u8>,
}

fn id(value: String) -> Result<StableId> {
    StableId::new(value).map_err(|_| Error::Malformed)
}

pub(super) fn encode(operation: Digest32, intent: &Intent) -> Result<Vec<u8>> {
    let batch = &intent.batch;
    let owner = &batch.allocator;
    let proof = &intent.evidence;
    if operation.is_zero()
        || intent.ledger_binding_digest.is_zero()
        || !(1..=256).contains(&batch.allocations.len())
        || proof.role != LearningEvidenceRoleV1::CreditAllocator
        || proof.principal_id != owner.principal_id
        || !batch.finalized
    {
        return Err(Error::Malformed);
    }
    let record = Attempt {
        domain: DOMAIN.to_owned(),
        operation: operation.into_array(),
        ledger: intent.ledger_binding_digest.into_array(),
        predecessor: intent.predecessor.into_array(),
        batch: batch.batch_id.to_string(),
        episode: batch.episode_id.to_string(),
        outcome: batch.outcome_id.to_string(),
        allocator: owner.principal_id.to_string(),
        credentials: owner.credential_chain_digest.into_array(),
        signing_key_digest: owner.signing_key_digest.into_array(),
        allocator_scope: owner.scope_digest.into_array(),
        allocator_epoch: owner.authority_epoch,
        authenticated: owner.authenticated_at,
        valid_until: owner.expires_at,
        value: batch.terminal_outcome.raw(),
        allocations: batch
            .allocations
            .iter()
            .map(|a| (a.target_id.to_string(), a.credit.raw()))
            .collect(),
        residual: batch.conservation_residual.raw(),
        support: batch.support_digest.into_array(),
        finalized: batch.finalized,
        evidence: proof.evidence_id.to_string(),
        principal: proof.principal_id.to_string(),
        role: "credit-allocator".to_owned(),
        trust: proof.trust_digest.into_array(),
        scope: proof.scope_digest.into_array(),
        objective: proof.objective_digest.into_array(),
        epoch: proof.authority_epoch,
        issued: proof.issued_at,
        expires: proof.expires_at,
        payload: proof.payload_digest.into_array(),
        signature: proof.signature.to_vec(),
    };
    let bytes = serde_json::to_vec(&record).map_err(|_| Error::Malformed)?;
    if bytes.len() > LIMIT {
        return Err(Error::Malformed);
    }
    Ok(bytes)
}

pub(super) fn decode(operation: Digest32, bytes: &[u8]) -> Result<Intent> {
    if bytes.len() > LIMIT {
        return Err(Error::Malformed);
    }
    let a: Attempt = serde_json::from_slice(bytes).map_err(|_| Error::Malformed)?;
    if a.domain != DOMAIN
        || a.role != "credit-allocator"
        || a.operation != operation.into_array()
        || !(1..=256).contains(&a.allocations.len())
    {
        return Err(Error::Malformed);
    }
    let allocator = AuthenticatedPrincipalV1 {
        principal_id: id(a.allocator)?,
        credential_chain_digest: Digest32::from_array(a.credentials),
        signing_key_digest: Digest32::from_array(a.signing_key_digest),
        scope_digest: Digest32::from_array(a.allocator_scope),
        authority_epoch: a.allocator_epoch,
        authenticated_at: a.authenticated,
        expires_at: a.valid_until,
    };
    let allocations = a
        .allocations
        .into_iter()
        .map(|(target, raw)| {
            Ok(CreditAllocationV1 {
                target_id: id(target)?,
                credit: FixedQ32::from_raw(raw),
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let batch = CreditAllocationBatchV1 {
        batch_id: id(a.batch)?,
        episode_id: id(a.episode)?,
        outcome_id: id(a.outcome)?,
        allocator,
        terminal_outcome: FixedQ32::from_raw(a.value),
        allocations,
        conservation_residual: FixedQ32::from_raw(a.residual),
        support_digest: Digest32::from_array(a.support),
        finalized: a.finalized,
    };
    let evidence = SignedLearningEvidenceV1 {
        evidence_id: id(a.evidence)?,
        principal_id: id(a.principal)?,
        role: LearningEvidenceRoleV1::CreditAllocator,
        trust_digest: Digest32::from_array(a.trust),
        scope_digest: Digest32::from_array(a.scope),
        objective_digest: Digest32::from_array(a.objective),
        authority_epoch: a.epoch,
        issued_at: a.issued,
        expires_at: a.expires,
        payload_digest: Digest32::from_array(a.payload),
        signature: a.signature.try_into().map_err(|_| Error::Malformed)?,
    };
    let intent = Intent {
        ledger_binding_digest: Digest32::from_array(a.ledger),
        predecessor: Digest32::from_array(a.predecessor),
        batch,
        evidence,
    };
    if encode(operation, &intent)? != bytes {
        return Err(Error::Malformed);
    }
    Ok(intent)
}
