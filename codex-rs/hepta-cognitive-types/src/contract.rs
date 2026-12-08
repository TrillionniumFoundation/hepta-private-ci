//! Shared validation, error-code and canonical-text policy primitives.
//!
//! These values are deliberately authority-free. `Validated<T>` proves only
//! that the wrapped value passed its type-local structural validator; it does
//! not authenticate a producer, grant a writer, or establish runtime freshness.

use std::fmt;
use std::ops::Deref;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::wire::CognitiveContractV1;
use crate::wire::CognitiveWireError;
use crate::wire::encode_payload_canonical_v1;
use crate::wire::encode_wire_v1;

pub const CANONICAL_JSON_V1_ID: &str =
    "canonical-json/sorted-keys/utf8/integer-only/no-whitespace/v1";
pub const UNICODE_POLICY_V1_ID: &str = "preserve-code-points/no-normalization/v1";
pub const DIGEST_ALGORITHM_V1_ID: &str = "sha-256/v1";

/// Frozen canonicalization profile used by cognitive contract Wire V1.
pub const CANONICALIZATION_ALGORITHM_V1: &str =
    "canonical-json-utf8-sorted-keys-integer-only-preserve-unicode-v1";

/// Wire V1 preserves the exact Unicode scalar sequence supplied by the caller.
///
/// In particular, Wire V1 never rewrites NFC to NFD or NFD to NFC. Producers
/// that own identifier grammars may impose a stronger profile before creating
/// a contract value, but the generic cognitive codec does not silently change
/// text and therefore cannot make two byte-distinct identifiers compare equal.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum UnicodeNormalizationPolicyV1 {
    PreserveCodePoints,
}

pub const UNICODE_NORMALIZATION_POLICY_V1: UnicodeNormalizationPolicyV1 =
    UnicodeNormalizationPolicyV1::PreserveCodePoints;

/// Stable, machine-readable validation categories shared across contract
/// families. New variants may be appended, but the meaning of an existing
/// variant must never change in place.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ContractErrorCodeV1 {
    EmptyCollection,
    ZeroValue,
    EmptyDigest,
    InvalidValue,
    MissingValue,
    DuplicateIdentity,
    DigestMismatch,
    StateConflict,
    AuthorityGranted,
    LimitExceeded,
    NonCanonicalEncoding,
    SchemaMismatch,
    VersionMismatch,
    ContractMismatch,
    BindingMismatch,
}

/// Stable error code plus the canonical field path that failed validation.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ContractViolationV1 {
    pub code: ContractErrorCodeV1,
    pub field_path: String,
    pub message: String,
}

impl ContractViolationV1 {
    #[must_use]
    pub fn new(
        code: ContractErrorCodeV1,
        field_path: impl Into<String>,
        message: impl Into<String>,
    ) -> Self {
        Self {
            code,
            field_path: field_path.into(),
            message: message.into(),
        }
    }
}

impl fmt::Display for ContractViolationV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "{:?} at {}: {}",
            self.code, self.field_path, self.message
        )
    }
}

impl std::error::Error for ContractViolationV1 {}

/// Type-local structural validation used to create `Validated<T>`.
pub trait ValidateContractV1 {
    type Error;

    fn validate_contract_v1(&self) -> Result<(), Self::Error>;
}

/// A value that has passed its complete type-local structural validator.
///
/// Construction is checked; callers cannot obtain a `Validated<T>` through a
/// public unchecked constructor. Contextual checks (for example, selector
/// membership in an asset manifest) remain explicit and must be performed by
/// the owner of that context.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Validated<T>(T);

impl<T> Validated<T>
where
    T: ValidateContractV1,
{
    pub fn new(value: T) -> Result<Self, T::Error> {
        value.validate_contract_v1()?;
        Ok(Self(value))
    }
}

impl<T> Validated<T> {
    #[must_use]
    pub const fn as_inner(&self) -> &T {
        &self.0
    }

    #[must_use]
    pub fn into_inner(self) -> T {
        self.0
    }
}

impl<T> AsRef<T> for Validated<T> {
    fn as_ref(&self) -> &T {
        self.as_inner()
    }
}

impl<T: CognitiveContractV1> Validated<T> {
    pub fn from_cognitive_contract(value: T) -> Result<Self, CognitiveWireError> {
        value
            .validate_contract()
            .map_err(CognitiveWireError::Contract)?;
        Ok(Self(value))
    }

    pub fn encode_wire_v1(&self) -> Result<Vec<u8>, CognitiveWireError> {
        encode_wire_v1(&self.0)
    }

    pub fn domain_bound_digest_v1(&self) -> Result<Digest32, CognitiveWireError> {
        canonical_contract_digest_domain_bound_v1(&self.0)
    }
}

impl<T> Deref for Validated<T> {
    type Target = T;

    fn deref(&self) -> &Self::Target {
        self.as_inner()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ContractDigestDomainV1 {
    pub schema_id: &'static str,
    pub schema_version: u32,
    pub contract_id: &'static str,
    pub canonicalization_id: &'static str,
    pub unicode_policy_id: &'static str,
    pub digest_algorithm_id: &'static str,
}

impl ContractDigestDomainV1 {
    #[must_use]
    pub fn digest(self, canonical_payload: &[u8]) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.cognitive.contract-domain.v1\0",
            self.schema_id.as_bytes(),
            b"\0",
            &self.schema_version.to_be_bytes(),
            b"\0",
            self.contract_id.as_bytes(),
            b"\0",
            self.canonicalization_id.as_bytes(),
            b"\0",
            self.unicode_policy_id.as_bytes(),
            b"\0",
            self.digest_algorithm_id.as_bytes(),
            b"\0",
            canonical_payload,
        ])
    }
}

/// Domain-bound digest for every canonical cognitive contract.
///
/// Unlike the legacy compatibility digest, this profile commits to the schema
/// id, schema version, contract id, canonicalization profile, Unicode policy
/// and digest algorithm. The existing V1 digest remains unchanged for callers
/// that need byte-for-byte compatibility.
pub fn canonical_contract_digest_domain_bound_v1<T: CognitiveContractV1>(
    value: &T,
) -> Result<Digest32, CognitiveWireError> {
    let payload = encode_payload_canonical_v1(value)?;
    Ok(ContractDigestDomainV1 {
        schema_id: T::SCHEMA_ID,
        schema_version: crate::wire::COGNITIVE_WIRE_VERSION_V1,
        contract_id: T::CONTRACT_ID,
        canonicalization_id: CANONICAL_JSON_V1_ID,
        unicode_policy_id: UNICODE_POLICY_V1_ID,
        digest_algorithm_id: DIGEST_ALGORITHM_V1_ID,
    }
    .digest(&payload))
}
