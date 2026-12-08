//! Coordinator operations.

use super::*;

impl VerifiedCompactionSelectionV2 {
    #[must_use]
    pub fn owner_id(&self) -> &str {
        &self.owner_id
    }

    #[must_use]
    pub fn scope_id(&self) -> &str {
        &self.scope_id
    }

    #[must_use]
    pub fn purpose_id(&self) -> &str {
        &self.purpose_id
    }

    #[must_use]
    pub fn generation(&self) -> u64 {
        self.generation
    }

    #[must_use]
    pub fn checkpoint_digest(&self) -> Digest32 {
        self.checkpoint_digest
    }

    #[must_use]
    pub fn publication_digest(&self) -> Digest32 {
        self.publication_digest
    }

    #[must_use]
    pub fn fell_back_from_revoked_head(&self) -> bool {
        self.fell_back_from_revoked_head
    }

    #[must_use]
    pub fn metrics(&self) -> CompactionReopenMetricsV2 {
        self.metrics
    }

    #[must_use]
    pub fn publication(&self) -> &VerifiedCompactionPublicationV1 {
        &self.publication
    }
}

impl MemoryCheckpointCoordinatorV2 {
    pub(crate) async fn open_with_manifest_chain(
        database_url: &str,
        owner_id: &str,
        pinned_root_key: [u8; 32],
        manifest_chain: &[Vec<u8>],
        now_unix_seconds: u64,
        write_fence: OwnerWriteFenceV2,
    ) -> Result<Self, CompactionCoordinatorErrorV2> {
        if manifest_chain.is_empty() {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "at least one signed trust manifest is required",
            ));
        }
        let mut registries = BTreeMap::new();
        let mut previous: Option<VerifiedCompactionTrustRegistryV1> = None;
        for manifest in manifest_chain {
            let registry = VerifiedCompactionTrustRegistryV1::verify(pinned_root_key, manifest)?;
            if registry.owner_id().as_str() != owner_id {
                return Err(CompactionCoordinatorErrorV2::Invalid(
                    "trust manifest owner differs from the durable owner",
                ));
            }
            if let Some(prior) = &previous {
                registry.validate_successor_of(prior)?;
            } else if registry.manifest().sequence != 1
                || registry.manifest().predecessor_manifest_digest.is_some()
            {
                return Err(CompactionCoordinatorErrorV2::Invalid(
                    "manifest chain must begin with the root generation",
                ));
            }
            registries.insert(registry.manifest_digest().to_string(), registry.clone());
            previous = Some(registry);
        }
        let active = previous.ok_or(CompactionCoordinatorErrorV2::Invalid(
            "signed trust manifest chain is empty",
        ))?;
        active.validate_current_at(now_unix_seconds)?;
        let active_registry_digest = active.manifest_digest();
        let store = DurableCompactionStoreV1::open(
            database_url,
            owner_id,
            write_fence,
            active_registry_digest,
            now_unix_seconds,
        )
        .await?;
        Ok(Self {
            store,
            pinned_root_key,
            registries,
            active_registry_digest,
        })
    }

    #[must_use]
    pub fn owner_id(&self) -> &str {
        self.store.owner_id()
    }

    #[must_use]
    pub fn active_registry_digest(&self) -> Digest32 {
        self.active_registry_digest
    }

    pub fn install_successor_manifest(
        &mut self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        let current = self.active_registry()?;
        let successor =
            VerifiedCompactionTrustRegistryV1::verify(self.pinned_root_key, manifest_bytes)?;
        successor.validate_successor_of(current)?;
        successor.validate_current_at(now_unix_seconds)?;
        let digest = successor.manifest_digest();
        self.store.set_active_manifest(digest);
        self.registries.insert(digest.to_string(), successor);
        self.active_registry_digest = digest;
        Ok(digest)
    }

    pub async fn publish_verified_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        let registry = self.active_registry()?;
        registry.validate_current_at(now_unix_seconds)?;
        if publication.owner_id() != registry.owner_id()
            || publication.root_key_digest() != registry.root_key_digest()
            || publication.registry_digest() != registry.manifest_digest()
        {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "publication owner, root or active manifest substitution",
            ));
        }
        publication.readmit_current_trust(registry, now_unix_seconds)?;
        if retain_source_until_unix_seconds < publication.accepted_at_unix_seconds() {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "source-retention deadline precedes publication acceptance",
            ));
        }

        let selector = principal_for(
            registry,
            publication.nonce_bindings(),
            CompactionTrustRoleV1::RetentionSelector,
        )?;
        let generator = principal_for(
            registry,
            publication.nonce_bindings(),
            CompactionTrustRoleV1::SemanticGenerator,
        )?;
        let tokenizer = principal_for(
            registry,
            publication.nonce_bindings(),
            CompactionTrustRoleV1::Tokenizer,
        )?;
        let evaluator = principal_for(
            registry,
            publication.nonce_bindings(),
            CompactionTrustRoleV1::Evaluator,
        )?;
        let selection_binding = binding_for(
            publication.nonce_bindings(),
            CompactionTrustRoleV1::RetentionSelector,
        )?;
        let generation_binding = binding_for(
            publication.nonce_bindings(),
            CompactionTrustRoleV1::SemanticGenerator,
        )?;

        let durable_archive = compact_archive(publication.archive(), publication)?;
        let candidate_digest = publication.candidate().candidate_digest();
        let evaluation_digest = publication.proof().evaluation_receipt_digest;
        let checkpoint_digest = publication.candidate().checkpoint().checkpoint_digest;
        let images = CompactionArtifactImagesV1 {
            candidate_image: candidate_digest.to_string().into_bytes(),
            evaluation_image: evaluation_digest.to_string().into_bytes(),
            proof_image: durable_archive.clone(),
            checkpoint_image: checkpoint_digest.to_string().into_bytes(),
        };
        let bundle = DurableCompactionBundleV1::from_verified(
            self.owner_id(),
            idempotency_key,
            publication.candidate(),
            publication.proof().clone(),
            &evaluator.subject_id,
            selection_binding.receipt_digest,
            generation_binding.receipt_digest,
            DurableCompactionTrustSetV1 {
                selector: selector.enrollment.clone(),
                generator: generator.enrollment.clone(),
                tokenizer: tokenizer.enrollment.clone(),
                evaluator: evaluator.enrollment.clone(),
            },
            images,
            retain_source_until_unix_seconds,
        )?;

        let started = Instant::now();
        let receipt = self.store.publish(&bundle, now_unix_seconds).await?;
        let publish_latency_micros = saturating_micros(started.elapsed().as_micros());
        let payload_bytes = u64::try_from(publication.candidate().semantic_payload().payload.len())
            .unwrap_or(u64::MAX);
        let archive_bytes = u64::try_from(durable_archive.len()).unwrap_or(u64::MAX);
        Ok(wrap_receipt(
            receipt,
            CompactionPublicationMetricsV2 {
                payload_bytes,
                durable_archive_bytes: archive_bytes,
                observed_clone_bytes: payload_bytes.saturating_add(archive_bytes),
                observed_content_hashes: 5,
                publish_latency_micros,
            },
        ))
    }

    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.store.verify_integrity().await?;
        self.store.reconcile_claims(now_unix_seconds).await?;
        let Some(selection) = self.store.select_current(scope_id, purpose_id).await? else {
            return Ok(None);
        };
        let started = Instant::now();
        let archive = expand_archive(&selection.proof_image, &selection.payload)?;
        let archive_registry_digest = registry_digest_from_compact_archive(&selection.proof_image)?;
        let historical_registry = self
            .registries
            .get(&archive_registry_digest.to_string())
            .ok_or(CompactionCoordinatorErrorV2::Corrupt(
                "historical signed manifest was not supplied at reopen",
            ))?;
        let publication = VerifiedCompactionPublicationV1::reopen(
            &archive,
            &selection.payload,
            historical_registry,
        )?;
        publication.readmit_current_trust(self.active_registry()?, now_unix_seconds)?;

        let checkpoint = publication.candidate().checkpoint();
        if publication.owner_id().as_str() != selection.owner_id
            || checkpoint.source_snapshot.vector.scope_id.as_str() != selection.scope_id
            || checkpoint.source_snapshot.vector.purpose_id.as_str() != selection.purpose_id
            || checkpoint.generation.get() != selection.generation
            || checkpoint.checkpoint_digest != selection.checkpoint_digest
            || checkpoint.predecessor_digest != selection.predecessor_checkpoint_digest
            || checkpoint.source_snapshot.vector_digest != selection.source_snapshot_digest
            || checkpoint.source_memory_snapshot_digest != selection.source_memory_snapshot_digest
            || publication.candidate().candidate_digest() != selection.candidate_digest
            || checkpoint.payload_digest != selection.payload_digest
            || publication.proof().proof.proof_digest != selection.proof_digest
        {
            return Err(CompactionCoordinatorErrorV2::Corrupt(
                "reopened publication differs from durable checkpoint metadata",
            ));
        }

        let metrics = CompactionReopenMetricsV2 {
            payload_bytes: u64::try_from(selection.payload.len()).unwrap_or(u64::MAX),
            durable_archive_bytes: u64::try_from(selection.proof_image.len()).unwrap_or(u64::MAX),
            observed_content_hashes: 4,
            reopen_latency_micros: saturating_micros(started.elapsed().as_micros()),
        };
        Ok(Some(VerifiedCompactionSelectionV2 {
            owner_id: selection.owner_id,
            scope_id: selection.scope_id,
            purpose_id: selection.purpose_id,
            generation: selection.generation,
            checkpoint_digest: selection.checkpoint_digest,
            publication_digest: selection.publication_digest,
            fell_back_from_revoked_head: selection.fell_back_from_revoked_head,
            metrics,
            publication,
        }))
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        Ok(self
            .store
            .revoke_checkpoint(checkpoint_digest, reason_digest, revoked_at_unix_seconds)
            .await?)
    }

    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, CompactionCoordinatorErrorV2> {
        Ok(self
            .store
            .claim_next_outbox(now_unix_seconds, claim_token)
            .await?)
    }

    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        Ok(self
            .store
            .complete_outbox(event, delivered_at_unix_seconds)
            .await?)
    }

    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, CompactionCoordinatorErrorV2> {
        Ok(self.store.reconcile_claims(retry_at_unix_seconds).await?)
    }

    pub async fn verify_integrity(&self) -> Result<(), CompactionCoordinatorErrorV2> {
        Ok(self.store.verify_integrity().await?)
    }

    pub(super) fn active_registry(
        &self,
    ) -> Result<&VerifiedCompactionTrustRegistryV1, CompactionCoordinatorErrorV2> {
        self.registries
            .get(&self.active_registry_digest.to_string())
            .ok_or(CompactionCoordinatorErrorV2::Corrupt(
                "active signed trust manifest is absent",
            ))
    }
}
