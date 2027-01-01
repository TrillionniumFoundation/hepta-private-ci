mod conservation_tests {
    //! Actual native owner, ledger and witness; distinct synthetic test credentials.
    //! These fixtures qualify wiring, not an independently observed external task.

    use std::future::Future;
    use std::task::Context;
    use std::task::Waker;
    use std::time::Duration;

    use codex_hepta_learning_ledger::AppendDisposition;
    use codex_hepta_learning_ledger::AppendReceipt;
    use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
    use codex_hepta_learning_ledger::CausalV2Error;
    use codex_hepta_learning_ledger::CreditAllocationBatchV1;
    use codex_hepta_learning_ledger::CreditAllocationV1;
    use codex_hepta_learning_ledger::HistoricalAppendStateV1;
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::OutcomeTerminalityV1;
    use codex_hepta_learning_ledger::OutcomeWatermarkV1;
    use codex_hepta_learning_ledger::ProductionLedgerError;
    use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
    use codex_hepta_learning_ledger::decision_signing_payload_v2;
    use codex_hepta_learning_ledger::finalize_credit_batch;
    use codex_hepta_learning_ledger::outcome_signing_payload_v2;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;

    use crate::SharedTerminalRuntimeErrorV1 as Error;
    use crate::SharedTerminalRuntimeReplyV1 as Reply;
    use crate::SharedTerminalRuntimeRequestV1 as Request;

    use super::super::support::Fixture;
    use super::super::support::WitnessMode;
    use super::super::support::decision;
    use super::super::support::digest;
    use super::super::support::id;

    async fn episode(fixture: &Fixture) -> (CreditAllocationBatchV1, Digest32) {
        let decision = decision("native-credit");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision).expect("Decision payload"),
        );
        let Reply::Append(decided) = fixture
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision.clone()),
                evidence: Box::new(evidence),
            })
            .await
            .expect("original Decision")
        else {
            panic!("expected Decision receipt")
        };
        let now = fixture.signing.now;
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("native-credit.outcome-record"),
            outcome_id: id("native-credit.outcome"),
            episode_id: decision.episode_id.clone(),
            observer: fixture.signing.principals[1].clone(),
            observed_at: Some(now - 20),
            value: Some(FixedQ32::ONE),
            unit_profile_digest: digest("native-reward-units"),
            support_digest: digest("native-observation-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now - 10,
                expected_delay_profile_digest: digest("native-delay-profile"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(now - 5),
            },
        };
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        );
        let Reply::Append(observed) = fixture
            .handle
            .call(Request::Outcome {
                predecessor: decided.chain_digest,
                outcome: Box::new(outcome.clone()),
                evidence: Box::new(evidence),
            })
            .await
            .expect("distinct Observer")
        else {
            panic!("expected Outcome receipt")
        };
        (
            CreditAllocationBatchV1 {
                batch_id: id("native-credit.batch"),
                episode_id: decision.episode_id,
                outcome_id: outcome.outcome_id,
                allocator: fixture.signing.principals[3].clone(),
                terminal_outcome: FixedQ32::ONE,
                allocations: vec![CreditAllocationV1 {
                    target_id: id("native-artifact"),
                    credit: FixedQ32::ONE,
                }],
                conservation_residual: FixedQ32::ZERO,
                support_digest: digest("native-credit-support"),
                finalized: true,
            },
            observed.chain_digest,
        )
    }

    fn credit_payload(batch: &CreditAllocationBatchV1, now: u64) -> Vec<u8> {
        let finalized = finalize_credit_batch(batch.clone(), now).expect("conserved batch");
        credit_batch_signing_payload_v2(batch, finalized.batch_digest)
    }

    #[tokio::test]
    async fn native_credit_uses_one_writer_and_preserves_conservation_role_and_replay_checks() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        let payload = credit_payload(&batch, fixture.signing.now);
        let evidence = fixture
            .signing
            .sign(LearningEvidenceRoleV1::CreditAllocator, &payload);
        let mut broken = batch.clone();
        broken.conservation_residual = FixedQ32::ONE;
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(broken),
                    evidence: Box::new(evidence.clone()),
                })
                .await,
            Err(Error::Ledger(ProductionLedgerError::Causal(
                CausalV2Error::CreditConservation
            )))
        ));
        let observer = fixture
            .signing
            .sign(LearningEvidenceRoleV1::Observer, &payload);
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(observer),
                })
                .await,
            Err(Error::Ledger(ProductionLedgerError::Evidence(_)))
        ));
        let Reply::Append(receipt) = fixture
            .handle
            .call(Request::Credit {
                predecessor,
                batch: Box::new(batch.clone()),
                evidence: Box::new(evidence.clone()),
            })
            .await
            .expect("independent allocator commit")
        else {
            panic!("expected Credit receipt")
        };
        let Reply::Append(repeated) = fixture
            .handle
            .call(Request::Credit {
                predecessor,
                batch: Box::new(batch),
                evidence: Box::new(evidence),
            })
            .await
            .expect("exact native replay")
        else {
            panic!("expected repeated receipt")
        };
        let mut expected = *receipt;
        expected.disposition = AppendDisposition::IdempotentReplay;
        assert_eq!(*repeated, expected);
        let Reply::Snapshot(native) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("readback")
        else {
            panic!("expected snapshot")
        };
        let same = fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("same owner")
            .expect("snapshot");
        assert_eq!(*native, same);
        assert_eq!(same.records().len(), 3);
        assert_eq!(same.head_digest, expected.chain_digest);
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }

    #[tokio::test]
    async fn native_credit_lost_reply_reconciles_exact_expired_intent_without_writes() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        let expires_at = crate::authbus_ingress::now_ms().expect("clock") + 1_000;
        let evidence = fixture.signing.sign_until(
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_payload(&batch, fixture.signing.now),
            expires_at,
        );
        let mut lost = Box::pin(fixture.handle.call(Request::Credit {
            predecessor,
            batch: Box::new(batch.clone()),
            evidence: Box::new(evidence.clone()),
        }));
        assert!(
            lost.as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        drop(lost);
        let before = tokio::time::timeout(Duration::from_secs(3), async {
            loop {
                match fixture.handle.call(Request::Snapshot).await {
                    Err(Error::Busy) => tokio::task::yield_now().await,
                    Ok(Reply::Snapshot(snapshot)) => break snapshot,
                    _ => panic!("snapshot failed"),
                }
            }
        })
        .await
        .expect("admitted Credit survives lost reply");
        assert_eq!(before.records().len(), 3);
        let record = &before.records()[2];
        let expected = AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: record.sequence,
            event_digest: record.event_digest,
            chain_digest: record.chain_digest,
        };
        let owner_bytes = || {
            fixture
                .learning
                .with_writer(
                    codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification,
                )
                .expect("same original learning writer")
                .expect("complete original durable bytes")
        };
        let durable_before = owner_bytes();
        tokio::time::timeout(Duration::from_secs(3), async {
            while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
                tokio::time::sleep(Duration::from_millis(5)).await;
            }
        })
        .await
        .expect("original evidence expires");
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(evidence.clone()),
                })
                .await,
            Err(Error::Ledger(_))
        ));
        let Reply::HistoricalAppend(Some(history)) = fixture
            .handle
            .call(Request::HistoricalCredit {
                predecessor,
                batch: Box::new(batch.clone()),
                evidence: Box::new(evidence.clone()),
            })
            .await
            .expect("historical reconciliation")
        else {
            panic!("expected historical receipt")
        };
        assert_eq!(history.append, expected);
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(history.witness.anchor.chain_digest, expected.chain_digest);
        for wrong_predecessor in [Digest32::ZERO, digest("different-predecessor")] {
            assert!(
                fixture
                    .handle
                    .call(Request::HistoricalCredit {
                        predecessor: wrong_predecessor,
                        batch: Box::new(batch.clone()),
                        evidence: Box::new(evidence.clone()),
                    })
                    .await
                    .is_err()
            );
        }
        let mut forged = evidence.clone();
        forged.signature[0] ^= 1;
        assert!(
            fixture
                .handle
                .call(Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(forged),
                })
                .await
                .is_err()
        );
        let mut absent = batch;
        absent.batch_id = id("never-committed-credit");
        assert!(matches!(
            fixture
                .handle
                .call(Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(absent),
                    evidence: Box::new(evidence),
                })
                .await
                .expect("absence query"),
            Reply::HistoricalAppend(None)
        ));
        let Reply::Snapshot(after) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("readback")
        else {
            panic!("expected snapshot")
        };
        assert_eq!(after, before);
        assert_eq!(owner_bytes(), durable_before);
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }

    #[tokio::test]
    async fn native_credit_bounds_are_checked_before_queue_admission() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_payload(&batch, fixture.signing.now),
        );
        for count in [0, 257] {
            let mut invalid = batch.clone();
            invalid
                .allocations
                .resize(count, batch.allocations[0].clone());
            for request in [
                Request::Credit {
                    predecessor,
                    batch: Box::new(invalid.clone()),
                    evidence: Box::new(evidence.clone()),
                },
                Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(invalid),
                    evidence: Box::new(evidence.clone()),
                },
            ] {
                assert!(matches!(
                    fixture.handle.call(request).await,
                    Err(Error::Binding("credit allocation bounds"))
                ));
            }
        }
    }
}
