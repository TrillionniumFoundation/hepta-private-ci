//! Fixed 9a0eed lease decisions, with the private test name and source owner fields.
use super::super::*;

impl ProductionDurableWriter {
    pub(super) async fn open_original<V>(
        store: CognitiveStore,
        authority: ProductionAuthorityLease,
        verifier: &V,
        lease_id: impl Into<String>,
        generation: u64,
    ) -> Result<Self, ProductionWriterError>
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
        if let (LocalLeaseHeadDisposition::Active, Some(head)) =
            (inspection.disposition, inspection.head.as_ref())
            && (head.generation != generation
                || head.fencing_token != authority.fencing_token_digest()?.as_str()
                || head.authority_epoch != Some(binding.0)
                || head.owner_epoch != Some(binding.1)
                || head.lease_expires_at_unix_seconds != Some(binding.2))
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        let writer_lock = DurableWriterLock::acquire(&store, &lease_id)?;
        let inspection = store.inspect_local_lease_head(&lease_id).await?;
        let lease = match (inspection.disposition, inspection.head) {
            (LocalLeaseHeadDisposition::Missing, None) => store
                .acquire_host_bound_lease(
                    &lease_id,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle(),
            (LocalLeaseHeadDisposition::Active, Some(head)) => {
                if head.generation != generation
                    || head.fencing_token != authority.fencing_token_digest()?.as_str()
                    || head.authority_epoch != Some(binding.0)
                    || head.owner_epoch != Some(binding.1)
                    || head.lease_expires_at_unix_seconds != Some(binding.2)
                {
                    return Err(ProductionWriterError::StaleReceipt);
                }
                store
                    .reopen_host_bound_lease(head, binding.0, binding.1, binding.2)
                    .await?
            }
            (LocalLeaseHeadDisposition::ExpiredActive, Some(head)) => {
                // The new authority has already been independently verified
                // and is live. Close the exact expired predecessor first,
                // preserving its unresolved occurrences, then acquire the
                // successor generation through the append-only head CAS.
                // No outbox row is dispatched during takeover.
                let previous_authority_epoch = head
                    .authority_epoch
                    .ok_or(ProductionWriterError::StaleReceipt)?;
                let previous_owner_epoch = head
                    .owner_epoch
                    .ok_or(ProductionWriterError::StaleReceipt)?;
                let previous_expiry = head
                    .lease_expires_at_unix_seconds
                    .ok_or(ProductionWriterError::StaleReceipt)?;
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
                store
                    .acquire_host_bound_lease_after_head(
                        &lease_id,
                        expired,
                        binding.0,
                        binding.1,
                        generation,
                        fencing_token,
                        binding.2,
                    )
                    .await?
                    .into_handle()
            }
            (
                LocalLeaseHeadDisposition::Released | LocalLeaseHeadDisposition::RolledBack,
                Some(head),
            ) => store
                .acquire_host_bound_lease_after_head(
                    &lease_id,
                    head,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle(),
            (LocalLeaseHeadDisposition::Missing, Some(_)) => {
                return Err(ProductionWriterError::StaleReceipt);
            }
            (_, None) => return Err(ProductionWriterError::StaleReceipt),
        };
        Ok(Self {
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
}
