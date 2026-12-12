//! Default-off support for cross-crate tests using a real retirement proof.

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::IssuerPurpose;
use crate::IssuerRetirement;
use crate::IssuerSpec;
use crate::authority_store::storage;

/// Enroll, revoke and retire one message issuer in a fresh, private test store.
///
/// The caller cannot choose a database path or access the raw authority store.
/// The returned proof comes from the ordinary durable retirement transaction,
/// and the pool is closed before the temporary directory is removed. Enabling
/// this explicit qualification feature is intended only for test builds.
pub async fn retire_message_issuer_in_isolated_store(
    spec: IssuerSpec,
) -> Result<IssuerRetirement, AuthBusAuthorityError> {
    let root = tempfile::tempdir().map_err(storage)?;
    let authority = AuthBusAuthorityStore::open(&root.path().join("authority.sqlite")).await?;
    let issuer_id = spec.issuer_id.clone();
    let key_epoch = spec.key_epoch;
    let retirement = async {
        authority
            .enroll_issuer(IssuerPurpose::Message, spec)
            .await?;
        authority
            .revoke_issuer(
                IssuerPurpose::Message,
                &issuer_id,
                key_epoch,
                /*expected_revision*/ 1,
            )
            .await?;
        authority
            .retire_issuer_epoch(
                IssuerPurpose::Message,
                &issuer_id,
                key_epoch,
                /*expected_revision*/ 2,
            )
            .await
    }
    .await;
    authority.pool.close().await;
    let cleanup = root.close().map_err(storage);
    let retirement = retirement?;
    cleanup?;
    Ok(retirement)
}
