//! HIA owns the two production lease-head choices; original SQLx owns effects.
//!
//! This module neither retires the shared pool nor grants authority. The full
//! original head remains in Rust and is passed unchanged to the original CAS.
use super::*;
use crate::LocalLeaseHeadInspection;
use codex_utils_hia_native::NativeAbiError;

#[path = "production_lease_head_codec.rs"]
mod codec;
use codec::Action;
use codec::Phase;
use codec::decide;
use codec::native_error;

pub(super) async fn open<V>(
    store: CognitiveStore,
    authority: ProductionAuthorityLease,
    verifier: &V,
    lease_id: impl Into<String>,
    generation: u64,
) -> Result<ProductionDurableWriter, ProductionWriterError>
where
    V: ProductionAuthorityVerifier + ?Sized,
{
    open_with(
        store,
        authority,
        verifier,
        lease_id,
        generation,
        codex_utils_hia_native::production_lease_head,
    )
    .await
}

async fn open_with<V>(
    store: CognitiveStore,
    authority: ProductionAuthorityLease,
    verifier: &V,
    lease_id: impl Into<String>,
    generation: u64,
    mut call: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<ProductionDurableWriter, ProductionWriterError>
where
    V: ProductionAuthorityVerifier + ?Sized,
{
    let lease_id = lease_id.into();
    validate_text(&lease_id, "production lease id", /*max_bytes*/ 512)?;
    verifier
        .verify(&authority, store.owner_agent_id())
        .map_err(ProductionWriterError::AuthorityRejected)?;
    authority.validate_for_agent(store.owner_agent_id())?;
    verify_durable_store(&store).await?;
    let fencing_token = authority.fencing_token_digest()?.as_str().to_string();
    let binding = (
        authority.authority_epoch,
        authority.owner_epoch,
        authority.lease_expires_at_unix_seconds,
    );

    // Preserve the more specific stale-grant error for an active lease,
    // then acquire the lifetime writer lock before making any mutating
    // lease decision.  The second inspection closes the small race
    // between the preflight read and lock acquisition.
    let inspection = store.inspect_local_lease_head(&lease_id).await?;
    decide(
        Phase::Preflight,
        &inspection,
        generation,
        &fencing_token,
        binding,
        &mut call,
    )?;
    let writer_lock = DurableWriterLock::acquire(&store, &lease_id)?;
    let inspection = store.inspect_local_lease_head(&lease_id).await?;
    let action = decide(
        Phase::Locked,
        &inspection,
        generation,
        &fencing_token,
        binding,
        &mut call,
    )?;
    let lease = apply_decision(
        &store,
        &lease_id,
        generation,
        fencing_token,
        binding,
        inspection,
        action,
    )
    .await?;
    Ok(ProductionDurableWriter {
        store,
        authority,
        lease,
        lease_id: Arc::from(lease_id),
        live_verifier: None,
        episodic_imports: Arc::new(tokio::sync::Semaphore::new(/*permits*/ 1)),
        lifecycle: Arc::new(writer_lifecycle::WriterLifecycle::default()),
        _writer_lock: writer_lock,
    })
}

async fn apply_decision(
    store: &CognitiveStore,
    lease_id: &str,
    generation: u64,
    fencing_token: String,
    binding: (u64, u64, u64),
    inspection: LocalLeaseHeadInspection,
    action: Action,
) -> Result<LocalLeaseOutbox, ProductionWriterError> {
    match action {
        Action::Acquire => Ok(store
            .acquire_host_bound_lease(
                lease_id,
                binding.0,
                binding.1,
                generation,
                fencing_token,
                binding.2,
            )
            .await?
            .into_handle()),
        Action::Reopen => {
            let head = inspection
                .head
                .ok_or_else(|| native_error("reopen omitted its head"))?;
            Ok(store
                .reopen_host_bound_lease(head, binding.0, binding.1, binding.2)
                .await?)
        }
        Action::ExpireThenAcquire => {
            let head = inspection
                .head
                .ok_or_else(|| native_error("takeover omitted its head"))?;
            let previous_authority_epoch = head
                .authority_epoch
                .ok_or_else(|| native_error("takeover omitted the previous authority epoch"))?;
            let previous_owner_epoch = head
                .owner_epoch
                .ok_or_else(|| native_error("takeover omitted the previous owner epoch"))?;
            let previous_expiry = head
                .lease_expires_at_unix_seconds
                .ok_or_else(|| native_error("takeover omitted the previous expiry"))?;
            let expired = store
                .reopen_host_bound_lease(
                    head,
                    previous_authority_epoch,
                    previous_owner_epoch,
                    previous_expiry,
                )
                .await?
                .expire_lease()
                .await?;
            Ok(store
                .acquire_host_bound_lease_after_head(
                    lease_id,
                    expired,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle())
        }
        Action::AcquireAfter => {
            let head = inspection
                .head
                .ok_or_else(|| native_error("successor omitted its head"))?;
            Ok(store
                .acquire_host_bound_lease_after_head(
                    lease_id,
                    head,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle())
        }
        Action::Proceed => Err(native_error("preflight reply used after writer locking")),
    }
}

#[cfg(test)]
#[path = "production_lease_head_tests.rs"]
mod tests;
