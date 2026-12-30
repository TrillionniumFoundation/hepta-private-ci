//! Read-only issuer snapshots from the actual current owner registry.

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AuthBusAuthorityError;
use crate::AuthBusReadPort;
use crate::IssuerPurpose;
use crate::VerifiedIssuerHandle;

impl AuthBusReadPort<'_> {
    /// Resolve current durable state while retaining the existing writer lease
    /// checks. A caller-provided record cannot construct a verified handle.
    pub async fn verified_message_issuer(
        &self,
        issuer_id: &StableId,
        key_epoch: Generation,
    ) -> Result<VerifiedIssuerHandle, AuthBusAuthorityError> {
        let record = self
            .issuer_record(IssuerPurpose::Message, issuer_id, key_epoch)
            .await?;
        VerifiedIssuerHandle::from_record(&record)
    }
}
