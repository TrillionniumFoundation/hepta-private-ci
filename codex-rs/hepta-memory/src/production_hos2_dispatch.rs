//! Isolated HOS2 dispatch; generic destinations retain the current writer path.

use super::*;

impl ProductionDurableWriter {
    pub(super) async fn dispatch_hos2_final_use_target<
        T: FinalUseProductionOutboxTarget + ?Sized,
    >(
        &self,
        final_use: &FinalUseAuthority,
        target: &T,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        let mut owner = self._writer_lock.hos2_uses.dispatch().await?;
        let result = self
            .dispatch_hos2_final_use_target_with_owner(
                final_use,
                target,
                signed,
                expected,
                receipt,
                Some(&mut owner),
            )
            .await;
        owner.complete();
        result
    }

    async fn dispatch_hos2_final_use_target_with_owner<
        T: FinalUseProductionOutboxTarget + ?Sized,
    >(
        &self,
        final_use: &FinalUseAuthority,
        target: &T,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
        mut hos2_owner: Option<&mut Hos2OwnerUse<'_>>,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        self.validate_queued_receipt(&receipt)?;
        let target_entry = target.protected_entry();
        if self.store.commit_gate.is_managed() {
            target_entry.require_compatible(
                &self.store,
                target.destination_id(),
                &receipt.topic,
            )?;
        }
        let durable_operation = self
            .lease
            .verify_operation_dispatch_binding(&receipt.occurrence_key, target.destination_id())
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let request = ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id.clone(),
            occurrence_key: receipt.occurrence_key.clone(),
            topic: receipt.topic.clone(),
            payload_json: receipt.payload_json.clone(),
            payload_sha256: receipt.payload_sha256.clone(),
            idempotency_key: receipt.occurrence_key.clone(),
            operation_scope_sha256: durable_operation.scope_sha256.clone(),
            operation_subject_id: durable_operation.subject_id.clone(),
            operation_destination_id: durable_operation.destination_id.clone(),
            operation_semantic_sha256: durable_operation.operation_semantic_sha256.clone(),
            operation_policy_generation: durable_operation.policy_generation,
            expected_predecessor_sha256: durable_operation.expected_predecessor_sha256.clone(),
            operation_digest: operation_digest(&self.authority, &receipt, &durable_operation),
        };
        verify_final_use_dispatch_binding(
            self.store.owner_agent_id(),
            target.destination_id(),
            &durable_operation.scope_sha256,
            &request,
            expected,
        )?;

        // A pre-boundary proof can authorize only the same original HOS2
        // request under this exact owner fence. A new claim atomically consumes
        // that proof; ordinary unknown operations still use the one-shot gate.
        let reauthorized = if request.topic == crate::HOS2_INSTALL_TOPIC_V1
            && receipt.inherited_from_generation.is_none()
        {
            operation_claims::claim_reauthorization(
                &self.store,
                &self.reauthorization_binding(&request),
                &receipt,
                signed.grant.nonce,
                now_unix_ms()?,
                PRODUCTION_DISPATCH_CLAIM_LEASE_MS,
            )
            .await?
        } else {
            None
        };
        let owner_claim = match reauthorized.as_ref() {
            Some(reauthorized) => reauthorized.claim.clone(),
            None => {
                // Only an exact current internal proof can bypass Queued.
                // The proof branch verifies this same immutable receipt
                // before consuming it. Every ordinary, proof-less or raced
                // unknown request still meets the original one-shot gate.
                if receipt.inherited_from_generation.is_none() {
                    self.lease
                        .verify_queued_receipt_binding(
                            &receipt.occurrence_key,
                            &receipt.event_id,
                            &receipt.outbox_id,
                            &receipt.topic,
                            &receipt.payload_json,
                            &receipt.payload_sha256,
                        )
                        .await
                        .map_err(|error| match error {
                            LocalLeaseOutboxError::StaleFence(_)
                            | LocalLeaseOutboxError::IllegalTransition(_)
                            | LocalLeaseOutboxError::CasConflict(_) => {
                                ProductionWriterError::StaleReceipt
                            }
                            other => ProductionWriterError::Local(other),
                        })?;
                }
                self.claim_dispatch_lease(&receipt, PRODUCTION_DISPATCH_CLAIM_LEASE_MS)
                    .await?
            }
        };
        let is_reauthorization = reauthorized.is_some();
        #[cfg(all(test, unix))]
        if is_reauthorization {
            hos2_tests::checkpoint("new-claimed")
                .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        }

        // Now make the ambiguous external boundary durable. A crash from this
        // point onward reopens as Indeterminate and must reconcile; the
        // per-operation claim is no longer allowed to authorize a resend.
        let inherited_from_generation = receipt.inherited_from_generation;
        let dispatch_claim_event_id = if let Some(reauthorized) = reauthorized {
            reauthorized.dispatch_event_id
        } else {
            match inherited_from_generation {
                Some(source_generation) => {
                    self.lease
                        .claim_inherited_dispatch(
                            &receipt.occurrence_key,
                            &receipt.event_id,
                            &receipt.outbox_id,
                            source_generation,
                            &receipt.topic,
                            &receipt.payload_json,
                            &receipt.payload_sha256,
                            &self.authority.grant_digest,
                            &request.operation_digest,
                        )
                        .await
                }
                None => {
                    self.lease
                        .claim_dispatch(
                            &receipt.occurrence_key,
                            &self.authority.grant_digest,
                            &request.operation_digest,
                        )
                        .await
                }
            }
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?
            .event_id
        };
        let entered_claim = if is_reauthorization {
            operation_claims::enter_reauthorization(
                &self.store,
                &self.reauthorization_binding(&request),
                &owner_claim,
                &dispatch_claim_event_id,
                now_unix_ms()?,
            )
            .await?
        } else {
            operation_claims::mark_entered(&self.store, &owner_claim, now_unix_ms()?).await?
        };

        #[cfg(all(test, unix))]
        if is_reauthorization {
            hos2_tests::checkpoint("new-entered")
                .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        }

        let bound_entry = self
            .begin_bound_effect_entry(&entered_claim, &request, &dispatch_claim_event_id)
            .await?;

        // Then consume the single-use grant and revalidate it immediately at
        // target entry. If either check fails before the adapter is entered we
        // know no external effect happened. HOS2 retains an internal proof
        // for fresh authorization of the same K/D; other destinations retain
        // their existing terminal Rejected behavior.
        let token = match final_use.claim(signed, expected) {
            Ok(token) => token,
            Err(error) => {
                if let Some(entry) = bound_entry {
                    entry.release().await?;
                }
                if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                    && inherited_from_generation.is_none()
                {
                    let proof = PreBoundaryRejected::at_rejected_entry(
                        self.reauthorization_binding(&request),
                        entered_claim,
                        dispatch_claim_event_id,
                        operation_claims::RejectionStage::Claim,
                        signed.grant.nonce,
                    );
                    // If this transaction fails, no proof exists: preserve the
                    // original Indeterminate state and never infer non-entry.
                    #[cfg(all(test, unix))]
                    hos2_tests::checkpoint("before-proof")
                        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
                    operation_claims::record_rejection(&self.store, proof, now_unix_ms()?).await?;
                    #[cfg(all(test, unix))]
                    hos2_tests::checkpoint("after-proof")
                        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
                    return Err(ProductionWriterError::FinalUse(error));
                }
                if self
                    .settle_pre_dispatch_rejection(
                        &request,
                        &dispatch_claim_event_id,
                        inherited_from_generation.is_some(),
                        format!("final-use claim rejected: {error}"),
                    )
                    .await
                    .is_ok()
                {
                    let _ = operation_claims::mark_settled(
                        &self.store,
                        &entered_claim,
                        now_unix_ms().unwrap_or(1),
                    )
                    .await;
                }
                return Err(ProductionWriterError::FinalUse(error));
            }
        };
        let future = match final_use.with_verified_use(token, expected, || {
            if bound_entry.is_some() {
                self.effect_entry_live_check(&entered_claim)?;
            }
            if let Some(hos2) = target_entry.internal_hos2() {
                Ok(hos2.dispatch_with_policy(request.clone()))
            } else if bound_entry.is_some() {
                target_entry.dispatch_sync(request.clone()).map(Ok)
            } else {
                Ok(Ok(target.dispatch(request.clone())))
            }
        }) {
            Ok(Ok(Ok(future))) => future,
            Ok(Ok(Err(refusal))) => {
                let reason = refusal.into_reason();
                if let Some(entry) = bound_entry {
                    entry.release().await?;
                }
                if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                    && inherited_from_generation.is_none()
                {
                    // Only the concrete HOS2 policy path produces this value,
                    // before calling install. Do not infer it from a transport,
                    // original-owner or generic target error.
                    let proof = PreBoundaryRejected::at_rejected_entry(
                        self.reauthorization_binding(&request),
                        entered_claim,
                        dispatch_claim_event_id,
                        operation_claims::RejectionStage::Entry,
                        signed.grant.nonce,
                    );
                    operation_claims::record_rejection(&self.store, proof, now_unix_ms()?).await?;
                } else {
                    self.settle_pre_dispatch_rejection(
                        &request,
                        &dispatch_claim_event_id,
                        inherited_from_generation.is_some(),
                        reason.clone(),
                    )
                    .await?;
                    let _ = operation_claims::mark_settled(
                        &self.store,
                        &entered_claim,
                        now_unix_ms().unwrap_or(1),
                    )
                    .await;
                }
                return Err(ProductionWriterError::Invalid(format!(
                    "HOS2 policy refused before native install: {reason}"
                )));
            }
            // A failed original-owner/claim check is not a FinalUse rejection
            // proof. Keep the durable entry Indeterminate and fence on drop.
            Ok(Err(error)) => return Err(error),
            Err(error) => {
                if let Some(entry) = bound_entry {
                    entry.release().await?;
                }
                if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                    && inherited_from_generation.is_none()
                {
                    let proof = PreBoundaryRejected::at_rejected_entry(
                        self.reauthorization_binding(&request),
                        entered_claim,
                        dispatch_claim_event_id,
                        operation_claims::RejectionStage::Entry,
                        signed.grant.nonce,
                    );
                    // If this transaction fails, no proof exists: preserve the
                    // original Indeterminate state and never infer non-entry.
                    #[cfg(all(test, unix))]
                    hos2_tests::checkpoint("before-proof")
                        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
                    operation_claims::record_rejection(&self.store, proof, now_unix_ms()?).await?;
                    #[cfg(all(test, unix))]
                    hos2_tests::checkpoint("after-proof")
                        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
                    return Err(ProductionWriterError::FinalUse(error));
                }
                if self
                    .settle_pre_dispatch_rejection(
                        &request,
                        &dispatch_claim_event_id,
                        inherited_from_generation.is_some(),
                        format!("final-use entry rejected: {error}"),
                    )
                    .await
                    .is_ok()
                {
                    let _ = operation_claims::mark_settled(
                        &self.store,
                        &entered_claim,
                        now_unix_ms().unwrap_or(1),
                    )
                    .await;
                }
                return Err(ProductionWriterError::FinalUse(error));
            }
        };
        if let Some(entry) = bound_entry {
            entry.release().await?;
        }
        let outcome = future.await;
        let observed_contradiction = matches!(
            &outcome,
            ProductionTargetOutcome::Hos2ProtocolConflict { .. }
        );
        if observed_contradiction && let Some(owner) = hos2_owner.as_deref_mut() {
            owner.contradiction_observed();
        }
        let settled = if inherited_from_generation.is_some() {
            self.settle_inherited_dispatch_outcome(request, dispatch_claim_event_id, outcome)
                .await
        } else {
            self.settle_dispatch_outcome(
                request,
                &receipt.occurrence_key,
                dispatch_claim_event_id,
                outcome,
            )
            .await
        };
        if observed_contradiction
            && settled.is_ok()
            && let Some(owner) = hos2_owner
        {
            owner.contradiction_recorded();
        }
        if let Ok(dispatch_receipt) = settled.as_ref()
            && dispatch_receipt.target_disposition != ProductionTargetDisposition::Indeterminate
        {
            // Local terminality is already durable at this point, so failure
            // to append the secondary claim-settled marker must not erase a
            // real destination result or make the operation retryable.
            let _ = operation_claims::mark_settled(
                &self.store,
                &entered_claim,
                now_unix_ms().unwrap_or(1),
            )
            .await;
        }
        if let Ok(receipt) = &settled
            && receipt.request.topic == crate::NOTES_REPLACE_TOPIC_V1
            && receipt.state == LocalOutcomeState::Committed
        {
            let _ = self
                .retire_notes_receipt(target, &receipt.request.occurrence_key)
                .await;
        }
        settled
    }
}
