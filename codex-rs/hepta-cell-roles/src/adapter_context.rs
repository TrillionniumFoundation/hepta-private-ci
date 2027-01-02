use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error as StdError;
use std::fmt;

pub const CELL_ROLE_ADAPTER_SCHEMA_V1: &str = "hepta.cell-role-adapter.v1";

/// Common bindings supplied by the circuit owner for one role invocation.
///
/// The owner supplies resource and evidence receipts because those facts are
/// outside a pure adapter.  This prevents an adapter from manufacturing host
/// measurements or learning-ledger witnesses.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellAdapterContextV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub scope_digest: Digest32,
    pub role: CellRoleV1,
    pub capability_digest: Digest32,
    pub input_frontier_digest: Digest32,
    pub state_predecessor_digest: Digest32,
    pub resource_receipt_digest: Digest32,
    pub evidence_digest: Digest32,
}

impl CellAdapterContextV1 {
    pub fn validate(&self, expected_role: CellRoleV1) -> Result<(), CellRoleAdapterErrorV1> {
        if self.cell_id.as_str().is_empty() {
            return Err(CellRoleAdapterErrorV1::EmptyId("cell"));
        }
        if self.role != expected_role {
            return Err(CellRoleAdapterErrorV1::RoleMismatch {
                expected: expected_role,
                actual: self.role,
            });
        }
        for (label, digest) in [
            ("scope", self.scope_digest),
            ("capability", self.capability_digest),
            ("input frontier", self.input_frontier_digest),
            ("state predecessor", self.state_predecessor_digest),
            ("resource receipt", self.resource_receipt_digest),
            ("evidence", self.evidence_digest),
        ] {
            if digest.is_zero() {
                return Err(CellRoleAdapterErrorV1::EmptyDigest(label));
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellRoleAdapterErrorV1 {
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    InvalidPrediction(&'static str),
    RoleMismatch {
        expected: CellRoleV1,
        actual: CellRoleV1,
    },
    Contract(CellRoleContractErrorV1),
}

impl fmt::Display for CellRoleAdapterErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellRoleAdapterErrorV1 {}

impl From<CellRoleContractErrorV1> for CellRoleAdapterErrorV1 {
    fn from(error: CellRoleContractErrorV1) -> Self {
        Self::Contract(error)
    }
}

/// Every role adapter returns the same immutable step receipt.  The typed
/// result beside it remains role-specific and is never an authority grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleStepV1<T> {
    pub result: T,
    pub receipt: CellStepReceiptV1,
}

pub(crate) fn step_receipt(
    context: &CellAdapterContextV1,
    role: CellRoleV1,
    state_successor_digest: Digest32,
    output_digest: Digest32,
    uncertainty_ppm: u32,
    ood_ppm: u32,
    status: CellStepStatusV1,
) -> Result<CellStepReceiptV1, CellRoleAdapterErrorV1> {
    // Adapters are projection-only.  They do not own a checkpoint commit, so
    // a role output must not be presented as a newly committed state.  The
    // circuit owner advances this frontier only after its real state owner
    // commits and supplies the next context on a subsequent step.
    context.validate(role)?;
    if state_successor_digest.is_zero() {
        return Err(CellRoleAdapterErrorV1::EmptyDigest("state successor"));
    }
    if output_digest.is_zero() {
        return Err(CellRoleAdapterErrorV1::EmptyDigest("output"));
    }
    let receipt = CellStepReceiptV1 {
        cell_id: context.cell_id.clone(),
        generation: context.generation,
        scope_digest: context.scope_digest,
        role,
        capability_digest: context.capability_digest,
        input_frontier_digest: context.input_frontier_digest,
        state_predecessor_digest: context.state_predecessor_digest,
        state_successor_digest,
        output_digest,
        uncertainty_ppm,
        ood_ppm,
        resource_receipt_digest: context.resource_receipt_digest,
        evidence_digest: context.evidence_digest,
        status,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.validate()?;
    Ok(receipt)
}

pub(super) fn digest_bytes(domain: &[u8], fields: &[&[u8]]) -> Digest32 {
    let mut bytes = domain.to_vec();
    for field in fields {
        bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
        bytes.extend_from_slice(field);
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn digest_u64s(domain: &[u8], values: &[u64]) -> Digest32 {
    let mut bytes = domain.to_vec();
    for value in values {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn append_field(bytes: &mut Vec<u8>, field: &[u8]) {
    bytes.extend_from_slice(&(field.len() as u64).to_be_bytes());
    bytes.extend_from_slice(field);
}

pub(super) fn append_digest_field(bytes: &mut Vec<u8>, digest: Digest32) {
    append_field(bytes, digest.as_array());
}
