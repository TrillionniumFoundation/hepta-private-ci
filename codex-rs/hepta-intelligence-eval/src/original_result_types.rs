//! Non-authorizing identities for the opt-in original-result owner.
use std::error::Error as StdError;
use std::fmt;
use std::io;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::TemporalComparisonInputsV1;
use crate::original_inputs_codec::CodecError;

pub(crate) fn profile_digest() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.product-original-result.file-inputs.v1:32MiB:4096:100000:16384:128:262144",
    )
}

/// Host declarations identify the provider/configuration; they do not attest
/// that implementation, source independence, current grants or result validity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductOriginalResultPolicyV1 {
    provider_owner: StableId,
    execution_policy_digest: Digest32,
    adapter_profile_digest: Digest32,
}

impl ProductOriginalResultPolicyV1 {
    pub fn new(
        provider_owner: StableId,
        execution_policy_digest: Digest32,
        adapter_profile_digest: Digest32,
    ) -> Result<Self, ProductOriginalResultErrorV1> {
        if execution_policy_digest.is_zero() || adapter_profile_digest.is_zero() {
            return Err(ProductOriginalResultErrorV1::Binding);
        }
        Ok(Self {
            provider_owner,
            execution_policy_digest,
            adapter_profile_digest,
        })
    }

    pub(crate) fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.product-original-result.policy.v1".to_vec();
        let id = self.provider_owner.as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u16).to_be_bytes());
        bytes.extend_from_slice(id);
        bytes.extend_from_slice(self.execution_policy_digest.as_array());
        bytes.extend_from_slice(self.adapter_profile_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

/// Constructed by the actual runner from validated complete frozen plans and
/// its holdout namespace. Moving this value conveys no consumption authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductOriginalResultBindingV1 {
    pub(crate) namespace: Digest32,
    pub(crate) request: Digest32,
}

impl ProductOriginalResultBindingV1 {
    pub(crate) fn new(
        namespace: Digest32,
        request: Digest32,
    ) -> Result<Self, ProductOriginalResultErrorV1> {
        if namespace.is_zero() || request.is_zero() {
            return Err(ProductOriginalResultErrorV1::Binding);
        }
        Ok(Self { namespace, request })
    }

    #[must_use]
    pub const fn request_digest(&self) -> Digest32 {
        self.request
    }

    #[must_use]
    pub const fn namespace(&self) -> Digest32 {
        self.namespace
    }
}

/// Retain independently if rollback detection beyond the current file is needed.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductOriginalResultAnchorV1 {
    pub request_digest: Digest32,
    pub claim_digest: Option<Digest32>,
    pub result_digest: Option<Digest32>,
}

/// References to the original Recorded consumption, not an IdempotentReplay.
/// The complete original plan/use receipt remains in the authoritative journal.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductOriginalConsumptionV1 {
    pub sequence: u64,
    pub record_digest: Digest32,
    pub use_digest: Digest32,
    pub issue_generation: u64,
    pub issue_state_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductOriginalResultIdentityV1 {
    pub request_digest: Digest32,
    pub claim_digest: Digest32,
    pub result_digest: Digest32,
    pub inputs_digest: Digest32,
    pub encoded_inputs_bytes: u64,
    pub consumption: ProductOriginalConsumptionV1,
    pub authority: AuthorityPosture,
}

/// Original decoded inputs only. No estimator or provider is invoked to read it.
#[derive(Clone, Debug)]
pub struct ProductOriginalReadbackV1 {
    pub identity: ProductOriginalResultIdentityV1,
    pub inputs: TemporalComparisonInputsV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductOriginalResultErrorV1 {
    Binding,
    NotRegular,
    Busy,
    AlreadyInitialized,
    Corrupt,
    Rollback,
    Capacity,
    Pending,
    Poisoned,
    Indeterminate,
    Io(io::ErrorKind),
}

impl fmt::Display for ProductOriginalResultErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductOriginalResultErrorV1 {}

impl From<CodecError> for ProductOriginalResultErrorV1 {
    fn from(value: CodecError) -> Self {
        match value {
            CodecError::Limit => Self::Capacity,
            CodecError::Malformed => Self::Corrupt,
        }
    }
}

pub(crate) fn io_error(error: io::Error) -> ProductOriginalResultErrorV1 {
    ProductOriginalResultErrorV1::Io(error.kind())
}
