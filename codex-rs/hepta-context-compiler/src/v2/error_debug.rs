//! Preserve error shape while keeping rejected item identifiers out of diagnostics.

use std::fmt;

use super::ContextCompilerV2Error;

impl fmt::Debug for ContextCompilerV2Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyDigest(value) => formatter.debug_tuple("EmptyDigest").field(value).finish(),
            Self::DigestMismatch(value) => formatter
                .debug_tuple("DigestMismatch")
                .field(value)
                .finish(),
            Self::CandidateLimitExceeded => formatter.write_str("CandidateLimitExceeded"),
            Self::GroupLimitExceeded => formatter.write_str("GroupLimitExceeded"),
            Self::InvalidModelContextLimit => formatter.write_str("InvalidModelContextLimit"),
            Self::InvalidTokenBudget => formatter.write_str("InvalidTokenBudget"),
            Self::InvalidTokenCount(value) => formatter
                .debug_tuple("InvalidTokenCount")
                .field(value)
                .finish(),
            Self::CandidateContentTooLarge(value) => formatter
                .debug_tuple("CandidateContentTooLarge")
                .field(value)
                .finish(),
            Self::InvalidSerializedTokenCount => formatter.write_str("InvalidSerializedTokenCount"),
            Self::DuplicateCandidate(value) => formatter
                .debug_tuple("DuplicateCandidate")
                .field(value)
                .finish(),
            Self::DuplicateMandatoryGroup(value) => formatter
                .debug_tuple("DuplicateMandatoryGroup")
                .field(value)
                .finish(),
            Self::EmptyMandatoryGroup(value) => formatter
                .debug_tuple("EmptyMandatoryGroup")
                .field(value)
                .finish(),
            Self::DuplicateMandatoryItem(value) => formatter
                .debug_tuple("DuplicateMandatoryItem")
                .field(value)
                .finish(),
            Self::UnknownMandatoryItem(value) => formatter
                .debug_tuple("UnknownMandatoryItem")
                .field(value)
                .finish(),
            Self::GenerationVectorMismatch(value) => formatter
                .debug_tuple("GenerationVectorMismatch")
                .field(value)
                .finish(),
            Self::TokenizationItemMismatch(value) => formatter
                .debug_tuple("TokenizationItemMismatch")
                .field(value)
                .finish(),
            Self::TokenizerMismatch(value) => formatter
                .debug_tuple("TokenizerMismatch")
                .field(value)
                .finish(),
            Self::TokenizerProfileMismatch => formatter.write_str("TokenizerProfileMismatch"),
            Self::Tokenizer(value) => formatter.debug_tuple("Tokenizer").field(value).finish(),
            Self::ValueOutOfRange(value) => formatter
                .debug_tuple("ValueOutOfRange")
                .field(value)
                .finish(),
            // The typed payload remains available to the caller; diagnostic output is redacted.
            Self::SecretRejected(_) => formatter.write_str("SecretRejected([REDACTED])"),
            Self::InvalidAdmissionTime(value) => formatter
                .debug_tuple("InvalidAdmissionTime")
                .field(value)
                .finish(),
            Self::InvalidAdmissionSnapshotTime => {
                formatter.write_str("InvalidAdmissionSnapshotTime")
            }
            Self::DuplicateRevocation(value) => formatter
                .debug_tuple("DuplicateRevocation")
                .field(value)
                .finish(),
            Self::NonCanonicalRevocationList => formatter.write_str("NonCanonicalRevocationList"),
            Self::RevocationLimitExceeded => formatter.write_str("RevocationLimitExceeded"),
            Self::IncompleteRevocationSnapshot => {
                formatter.write_str("IncompleteRevocationSnapshot")
            }
            Self::UnexpectedSnapshotPredecessor => {
                formatter.write_str("UnexpectedSnapshotPredecessor")
            }
            Self::SnapshotPredecessorMismatch => formatter.write_str("SnapshotPredecessorMismatch"),
            Self::SnapshotDomainMismatch => formatter.write_str("SnapshotDomainMismatch"),
            Self::RevocationFrontierMismatch => formatter.write_str("RevocationFrontierMismatch"),
            Self::RevocationResurrection(value) => formatter
                .debug_tuple("RevocationResurrection")
                .field(value)
                .finish(),
            Self::AdmissionRecordUnverified(value) => formatter
                .debug_tuple("AdmissionRecordUnverified")
                .field(value)
                .finish(),
            Self::AdmissionSnapshotUnverified => formatter.write_str("AdmissionSnapshotUnverified"),
            Self::AdmissionNotYetValid(value) => formatter
                .debug_tuple("AdmissionNotYetValid")
                .field(value)
                .finish(),
            Self::AdmissionExpired(value) => formatter
                .debug_tuple("AdmissionExpired")
                .field(value)
                .finish(),
            Self::AdmissionRevoked(value) => formatter
                .debug_tuple("AdmissionRevoked")
                .field(value)
                .finish(),
            Self::AdmissionBindingMismatch(value) => formatter
                .debug_tuple("AdmissionBindingMismatch")
                .field(value)
                .finish(),
            Self::AdmissionVerifierMismatch(value) => formatter
                .debug_tuple("AdmissionVerifierMismatch")
                .field(value)
                .finish(),
            Self::AdmissionSnapshotDomainMismatch(value) => formatter
                .debug_tuple("AdmissionSnapshotDomainMismatch")
                .field(value)
                .finish(),
            Self::StaleAdmissionSnapshot => formatter.write_str("StaleAdmissionSnapshot"),
            Self::MandatoryReferenceLimitExceeded => {
                formatter.write_str("MandatoryReferenceLimitExceeded")
            }
            Self::InsufficientMandatoryBudget {
                required_tokens,
                token_budget,
            } => formatter
                .debug_struct("InsufficientMandatoryBudget")
                .field("required_tokens", required_tokens)
                .field("token_budget", token_budget)
                .finish(),
            Self::TokenBudgetExceeded => formatter.write_str("TokenBudgetExceeded"),
            Self::SelectedSetMismatch => formatter.write_str("SelectedSetMismatch"),
            Self::SelectedTokenCountMismatch => formatter.write_str("SelectedTokenCountMismatch"),
            Self::ModelProfileMismatch => formatter.write_str("ModelProfileMismatch"),
            Self::SerializerProfileMismatch => formatter.write_str("SerializerProfileMismatch"),
            Self::RealizationSetMismatch => formatter.write_str("RealizationSetMismatch"),
            Self::DuplicateRealization(value) => formatter
                .debug_tuple("DuplicateRealization")
                .field(value)
                .finish(),
            Self::RealizedRoleMismatch(value) => formatter
                .debug_tuple("RealizedRoleMismatch")
                .field(value)
                .finish(),
            Self::RealizedContentMismatch(value) => formatter
                .debug_tuple("RealizedContentMismatch")
                .field(value)
                .finish(),
            Self::RealizedContentTooLarge(value) => formatter
                .debug_tuple("RealizedContentTooLarge")
                .field(value)
                .finish(),
            Self::RealizationBytesExceeded => formatter.write_str("RealizationBytesExceeded"),
            Self::EmptySerializedPayload => formatter.write_str("EmptySerializedPayload"),
            Self::SerializedPayloadTooLarge => formatter.write_str("SerializedPayloadTooLarge"),
            Self::SerializedTokenBudgetExceeded {
                serialized_tokens,
                token_budget,
            } => formatter
                .debug_struct("SerializedTokenBudgetExceeded")
                .field("serialized_tokens", serialized_tokens)
                .field("token_budget", token_budget)
                .finish(),
            Self::SerializationMismatch => formatter.write_str("SerializationMismatch"),
            Self::AttachmentMismatch => formatter.write_str("AttachmentMismatch"),
            Self::DeliveryMismatch => formatter.write_str("DeliveryMismatch"),
            Self::DeliveryEvidenceEncodingFailed => {
                formatter.write_str("DeliveryEvidenceEncodingFailed")
            }
            Self::MissingProviderInputBinding => formatter.write_str("MissingProviderInputBinding"),
            Self::MissingProviderInputWitness => formatter.write_str("MissingProviderInputWitness"),
            Self::ProviderModelProfileMismatch => {
                formatter.write_str("ProviderModelProfileMismatch")
            }
            Self::ProviderReceiptInvalid(value) => formatter
                .debug_tuple("ProviderReceiptInvalid")
                .field(value)
                .finish(),
            Self::ProviderEvidenceInvalid(value) => formatter
                .debug_tuple("ProviderEvidenceInvalid")
                .field(value)
                .finish(),
            Self::MissingTerminalObservation => formatter.write_str("MissingTerminalObservation"),
            Self::InvalidDeliveryDisposition => formatter.write_str("InvalidDeliveryDisposition"),
            Self::InvalidObservationTime => formatter.write_str("InvalidObservationTime"),
            Self::AuthorityGranted => formatter.write_str("AuthorityGranted"),
            Self::NativeBoundary(value) => formatter
                .debug_tuple("NativeBoundary")
                .field(value)
                .finish(),
            Self::Arithmetic => formatter.write_str("Arithmetic"),
        }
    }
}

#[cfg(test)]
#[path = "error_debug_tests.rs"]
mod tests;
