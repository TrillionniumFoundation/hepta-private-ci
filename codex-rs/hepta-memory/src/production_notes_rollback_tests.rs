//! Generic cancellation cannot replace the original Notes observation protocol.
use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn unknown_notes_effects_reject_generic_rollback_before_and_after_reopen() -> TestResult {
    for topic in [crate::NOTES_REPLACE_TOPIC_V1, crate::NOTES_FENCE_TOPIC_V1] {
        let temp = tempfile::tempdir()?;
        let fleet_path = temp.path().join("fleet");
        #[cfg(not(windows))]
        std::fs::create_dir(&fleet_path)?;
        #[cfg(windows)]
        crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d18")?;
        let layout = fleet.layout().agent(&owner);
        let store = CognitiveStore::open(&layout).await?;
        let authority = source(&owner, 1)?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority.clone(),
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        let original = prepare(&writer, payload, &identity).await?;
        let operation = if topic == crate::NOTES_REPLACE_TOPIC_V1 {
            original.clone()
        } else {
            let cancellation = writer
                .prepare_notes_cancellation(&original, "unknown-fence")
                .await?;
            writer
                .mark_indeterminate(&cancellation.occurrence_key, "fixture lost fence response")
                .await?;
            cancellation.occurrence_key
        };
        let retained = writer
            .retained_operation(&operation)
            .await?
            .ok_or("retained operation")?;
        assert_eq!(retained.topic, topic);
        let cut = writer.recovery_anchor().await?;
        assert!(matches!(
            writer.rollback_occurrence(&operation, "cancel without application evidence").await,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::AccessDenied(reason)))
                if reason == "unknown external effects require observation before cancellation"
        ));
        assert!(matches!(
            writer.lease.revoke(&operation, "same generic alias").await,
            Err(LocalLeaseOutboxError::AccessDenied(reason))
                if reason == "unknown external effects require observation before cancellation"
        ));
        assert_eq!(
            writer.status(&operation).await?,
            LocalOutcomeState::Indeterminate
        );
        assert_eq!(
            writer.retained_notes_terminal_receipt(&operation).await?,
            None
        );
        assert_eq!(writer.recovery_anchor().await?, cut);
        drop(writer);
        store.close().await;

        let reopened_store = CognitiveStore::open(&layout).await?;
        let reopened = ProductionDurableWriter::open_with_live_verifier(
            reopened_store.clone(),
            authority,
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        assert!(matches!(
            reopened.rollback_occurrence(&operation, "reopen is not evidence").await,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::AccessDenied(reason)))
                if reason == "unknown external effects require observation before cancellation"
        ));
        let replay = reopened
            .retained_operation(&operation)
            .await?
            .ok_or("retained after reopen")?;
        assert_eq!(
            (&replay.topic, &replay.payload_json),
            (&retained.topic, &retained.payload_json)
        );
        assert_eq!(replay.state, LocalOutcomeState::Indeterminate);
        assert_eq!(reopened.recovery_anchor().await?, cut);
        assert_eq!(
            reopened.retained_notes_terminal_receipt(&operation).await?,
            None
        );
        if topic == crate::NOTES_REPLACE_TOPIC_V1 {
            target.lose_first_ack.store(false, Ordering::SeqCst);
            assert_eq!(reopened.reconcile_target_batch(&target, 1).await?, 1);
            assert_eq!(
                reopened.status(&operation).await?,
                LocalOutcomeState::Committed
            );
            assert_eq!(
                reopened.retained_notes_terminal_receipt(&operation).await?,
                Some(target.receipt.clone())
            );
            assert_eq!(target.observations.load(Ordering::SeqCst), 1);
            assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
        } else {
            // This unknown cancellation still needs its typed fence receipt.
            // The original operation also remains unresolved.
            assert_eq!(
                reopened.status(&original).await?,
                LocalOutcomeState::Indeterminate
            );
            assert_eq!(target.observations.load(Ordering::SeqCst), 0);
            assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
        }
        drop(reopened);
        reopened_store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn queued_notes_replace_and_fence_keep_local_cancellation_available() -> TestResult {
    for topic in [crate::NOTES_REPLACE_TOPIC_V1, crate::NOTES_FENCE_TOPIC_V1] {
        let temp = tempfile::tempdir()?;
        let fleet_path = temp.path().join("fleet");
        #[cfg(not(windows))]
        std::fs::create_dir(&fleet_path)?;
        #[cfg(windows)]
        crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d18")?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            source(&owner, 1)?,
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        let queued = if topic == crate::NOTES_REPLACE_TOPIC_V1 {
            let intent = notes_operation_intent(
                &identity,
                &payload,
                StableId::new(owner.as_str())?,
                Generation::new(1)?,
            )?;
            writer.prepare_operation(intent, topic, payload).await?
        } else {
            let original = prepare(&writer, payload, &identity).await?;
            writer
                .prepare_notes_cancellation(&original, "queued-fence")
                .await?
        };
        assert_eq!(
            writer.status(&queued.occurrence_key).await?,
            LocalOutcomeState::Queued
        );
        let cancelled = writer
            .rollback_occurrence(&queued.occurrence_key, "cancel before entry")
            .await?;
        assert_eq!(cancelled.state, LocalOutcomeState::RolledBack);
        assert!(!cancelled.external_effect);
        assert_eq!(
            writer.status(&queued.occurrence_key).await?,
            LocalOutcomeState::RolledBack
        );
        assert_eq!(
            writer
                .retained_notes_terminal_receipt(&queued.occurrence_key)
                .await?,
            None
        );
        assert_eq!(target.observations.load(Ordering::SeqCst), 0);
        assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
        drop(writer);
        store.close().await;
    }
    Ok(())
}
