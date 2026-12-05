    #[test]
    fn recovery_rejects_a_validly_hashed_but_out_of_order_phase() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let plan = plan(b"candidate-artifact");
        let path = directory.path().join("split.ledger");
        let ledger = CellSplitLedgerV1::create(&path, plan.clone())
            .unwrap_or_else(|error| panic!("create: {error:?}"));
        drop(ledger);
        let plan_digest = plan
            .validate()
            .unwrap_or_else(|error| panic!("plan: {error:?}"));
        let mut record = LedgerRecordV1 {
            sequence: 1,
            operation_id: plan.operation_id.clone(),
            plan_digest,
            phase: CellSplitPhaseV1::Completed,
            receipt_digest: digest(b"receipt"),
            previous_record_digest: Digest32::ZERO,
            record_digest: Digest32::ZERO,
        };
        record.record_digest = record_digest(&record);
        let encoded = serde_json::to_vec(&PersistedLedgerRecordV1::from(&record))
            .unwrap_or_else(|error| panic!("encode: {error}"));
        let mut file = OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap_or_else(|error| panic!("open: {error}"));
        file.write_all(&encoded)
            .and_then(|()| file.write_all(b"\n"))
            .unwrap_or_else(|error| panic!("append: {error}"));
        drop(file);
        assert!(matches!(
            CellSplitLedgerV1::recover(&path, plan),
            Err(CellSplitExecutionErrorV1::CorruptJournal)
        ));
    }

    #[test]
    fn torn_tail_is_truncated_but_bad_complete_record_is_rejected() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let path = directory.path().join("split.ledger");
        let mut ledger = CellSplitLedgerV1::create(&path, plan.clone())
            .unwrap_or_else(|error| panic!("create: {error:?}"));
        ledger
            .append(CellSplitPhaseV1::ArtifactDurable, digest(b"cas-receipt"))
            .unwrap_or_else(|error| panic!("append: {error:?}"));
        drop(ledger);
        let mut file = OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap_or_else(|error| panic!("open: {error}"));
        file.write_all(b"{\"truncated\":true}")
            .unwrap_or_else(|error| panic!("tail: {error}"));
        drop(file);
        let recovered = CellSplitLedgerV1::recover(&path, plan.clone())
            .unwrap_or_else(|error| panic!("recover: {error:?}"));
        assert_eq!(recovered.sequence(), 1);
        drop(recovered);
        let mut file = OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap_or_else(|error| panic!("open: {error}"));
        file.write_all(b"{}\n")
            .unwrap_or_else(|error| panic!("record: {error}"));
        drop(file);
        assert!(matches!(
            CellSplitLedgerV1::recover(&path, plan),
            Err(CellSplitExecutionErrorV1::CorruptJournal)
        ));
    }

    #[derive(Clone, Copy, Debug)]
    enum RollbackMode {
        Unavailable,
        Malformed,
        Verified,
    }

    #[derive(Debug)]
    struct LostMigrationReply {
        inner: Migration,
        rollback_mode: RollbackMode,
    }

    impl CellSplitStateMigrationOwnerV1 for LostMigrationReply {
        fn snapshot(
            &mut self,
            plan: &CellSplitPlanV1,
        ) -> Result<CellSplitSnapshotReceiptV1, CellSplitExecutionErrorV1> {
            self.inner.snapshot(plan)
        }

        fn migrate(
            &mut self,
            _plan: &CellSplitPlanV1,
            _snapshot: &CellSplitSnapshotReceiptV1,
        ) -> Result<CellSplitMigrationReceiptV1, CellSplitExecutionErrorV1> {
            // The native owner may have committed before the response was lost.
            self.inner.migrations.fetch_add(1, Ordering::SeqCst);
            Err(CellSplitExecutionErrorV1::Callback {
                stage: "migration",
                message: "original native effect may have committed".to_string(),
            })
        }

        fn rollback(
            &mut self,
            plan: &CellSplitPlanV1,
            snapshot: &CellSplitSnapshotReceiptV1,
        ) -> Result<CellSplitRollbackReceiptV1, CellSplitExecutionErrorV1> {
            if matches!(self.rollback_mode, RollbackMode::Unavailable) {
                self.inner.rollbacks.fetch_add(1, Ordering::SeqCst);
                return Err(CellSplitExecutionErrorV1::Callback {
                    stage: "rollback",
                    message: "durable rollback readback unavailable".to_string(),
                });
            }
            let mut receipt = self.inner.rollback(plan, snapshot)?;
            if matches!(self.rollback_mode, RollbackMode::Malformed) {
                receipt.verified = false;
            }
            Ok(receipt)
        }
    }

    fn lost_reply_owner(mode: RollbackMode) -> LostMigrationReply {
        LostMigrationReply {
            inner: Migration {
                snapshots: AtomicUsize::new(0),
                migrations: AtomicUsize::new(0),
                rollbacks: AtomicUsize::new(0),
            },
            rollback_mode: mode,
        }
    }

    fn native_snapshot(plan: &CellSplitPlanV1) -> CellSplitSnapshotReceiptV1 {
        let bytes = b"real-child-state".to_vec();
        CellSplitSnapshotReceiptV1 {
            operation_id: plan.operation_id.clone(),
            source_generation: plan.source_generation,
            schema_digest: plan.state_schema_digest,
            snapshot_digest: digest(&bytes),
            bytes,
            authority: AuthorityPosture::DENY_ALL,
        }
    }

