//! Host-selected, root-signed learning trust for process reconstruction.

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::AgentdError;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ProcessTrustV1 {
    root: RootV1,
    distribution: DistributionV1,
    required_distribution_digest: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RootV1 {
    root_id: String,
    scope_digest: String,
    verifying_key_hex: String,
    valid_from: u64,
    expires_at: u64,
    revoked_at: Option<u64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct DistributionV1 {
    distribution_id: String,
    generation: u64,
    effective_at: u64,
    scope_digest: String,
    objective_digest: String,
    authority_epoch: u64,
    signers: Vec<SignerV1>,
    root_id: String,
    issued_at: u64,
    expires_at: u64,
    signature_hex: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SignerV1 {
    principal_id: String,
    credential_chain_digest: String,
    signing_key_digest: String,
    scope_digest: String,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
    controller_id: String,
    verifying_key_hex: String,
    roles: Vec<RoleV1>,
    revoked_at: Option<u64>,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
enum RoleV1 {
    Generator,
    Observer,
    Evaluator,
    CreditAllocator,
    UnlearningAuthority,
    Selector,
}

impl ProcessTrustV1 {
    pub(super) fn activate(self, now: u64) -> Result<ActivatedLearningTrustV1, AgentdError> {
        let root = LearningTrustRootV1 {
            root_id: id(self.root.root_id)?,
            scope_digest: digest(&self.root.scope_digest)?,
            verifying_key: hex_array(&self.root.verifying_key_hex)?,
            valid_from: self.root.valid_from,
            expires_at: self.root.expires_at,
            revoked_at: self.root.revoked_at,
        };
        let value = self.distribution;
        let signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id(value.distribution_id)?,
                generation: value.generation,
                effective_at: value.effective_at,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: digest(&value.scope_digest)?,
                    objective_digest: digest(&value.objective_digest)?,
                    authority_epoch: value.authority_epoch,
                    signers: value
                        .signers
                        .into_iter()
                        .map(signer)
                        .collect::<Result<_, _>>()?,
                },
            },
            root_id: id(value.root_id)?,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            signature: hex_array(&value.signature_hex)?,
        };
        // The exact retained distribution is pinned by the host descriptor.
        // No bare signer list, fresh trust or invented predecessor is accepted.
        let active = activate_learning_trust(&root, signed, /*previous*/ None, now)
            .map_err(|error| invalid(format!("intuition trust activation: {error}")))?;
        let required = digest(&self.required_distribution_digest)?;
        if required.is_zero() || active.distribution_digest() != required {
            return Err(invalid(
                "intuition trust distribution differs from host pin",
            ));
        }
        Ok(active)
    }
}

fn signer(value: SignerV1) -> Result<TrustedLearningSignerV1, AgentdError> {
    Ok(TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(value.principal_id)?,
            credential_chain_digest: digest(&value.credential_chain_digest)?,
            signing_key_digest: digest(&value.signing_key_digest)?,
            scope_digest: digest(&value.scope_digest)?,
            authority_epoch: value.authority_epoch,
            authenticated_at: value.authenticated_at,
            expires_at: value.expires_at,
        },
        controller_id: id(value.controller_id)?,
        verifying_key: hex_array(&value.verifying_key_hex)?,
        roles: value
            .roles
            .into_iter()
            .map(|role| match role {
                RoleV1::Generator => LearningEvidenceRoleV1::Generator,
                RoleV1::Observer => LearningEvidenceRoleV1::Observer,
                RoleV1::Evaluator => LearningEvidenceRoleV1::Evaluator,
                RoleV1::CreditAllocator => LearningEvidenceRoleV1::CreditAllocator,
                RoleV1::UnlearningAuthority => LearningEvidenceRoleV1::UnlearningAuthority,
                RoleV1::Selector => LearningEvidenceRoleV1::Selector,
            })
            .collect(),
        revoked_at: value.revoked_at,
    })
}

pub(super) fn digest(value: &str) -> Result<Digest32, AgentdError> {
    value
        .parse()
        .map_err(|error| invalid(format!("intuition bootstrap digest: {error}")))
}

fn id(value: String) -> Result<StableId, AgentdError> {
    StableId::new(value).map_err(|error| invalid(format!("intuition bootstrap ID: {error}")))
}

fn hex_array<const N: usize>(value: &str) -> Result<[u8; N], AgentdError> {
    if value.len() != N * 2 || !value.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err(invalid("intuition bootstrap hex length or encoding"));
    }
    let mut result = [0; N];
    for (slot, pair) in result
        .iter_mut()
        .zip(value.as_bytes().chunks_exact(/*chunk_size*/ 2))
    {
        let pair = std::str::from_utf8(pair).map_err(|_| invalid("intuition bootstrap hex"))?;
        *slot = u8::from_str_radix(pair, /*radix*/ 16)
            .map_err(|_| invalid("intuition bootstrap hex"))?;
    }
    Ok(result)
}

pub(super) fn invalid(message: impl Into<String>) -> AgentdError {
    AgentdError::Invalid(message.into())
}
