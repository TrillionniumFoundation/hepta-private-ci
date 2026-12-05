    #[test]
    fn file_cas_and_owner_complete_with_durable_receipts() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let cas = FileCellSplitArtifactCasV1::open(directory.path().join("cas"))
            .unwrap_or_else(|error| panic!("cas: {error:?}"));
        let ledger_path = directory.path().join("split.ledger");
        let mut owner = CellSplitExecutionOwnerV1::create(&ledger_path, plan.clone())
            .unwrap_or_else(|error| panic!("owner: {error:?}"));
        let mut migration = Migration {
            snapshots: AtomicUsize::new(0),
            migrations: AtomicUsize::new(0),
            rollbacks: AtomicUsize::new(0),
        };
        let mut route = Route;
        let mut fence = Fence;
        while !matches!(owner.phase(), CellSplitPhaseV1::Completed) {
            owner
                .execute_next(&cas, bytes, &mut migration, &mut route, &mut fence)
                .unwrap_or_else(|error| panic!("execute: {error:?}"));
        }
        assert_eq!(owner.phase(), CellSplitPhaseV1::Completed);
        assert!(owner.ledger_head_digest() != Digest32::ZERO);
        assert_eq!(migration.migrations.load(Ordering::SeqCst), 1);

        drop(owner);
        let recovered = CellSplitExecutionOwnerV1::recover(&ledger_path, plan)
            .unwrap_or_else(|error| panic!("recover: {error:?}"));
        assert_eq!(recovered.phase(), CellSplitPhaseV1::Completed);
    }

    #[test]
    fn recovery_binds_later_phases_to_persisted_migration_receipt() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let cas = FileCellSplitArtifactCasV1::open(directory.path().join("cas"))
            .unwrap_or_else(|error| panic!("cas: {error:?}"));
        let ledger_path = directory.path().join("split.ledger");
        let mut owner = CellSplitExecutionOwnerV1::create(&ledger_path, plan.clone())
            .unwrap_or_else(|error| panic!("owner: {error:?}"));
        let mut migration_owner = Migration {
            snapshots: AtomicUsize::new(0),
            migrations: AtomicUsize::new(0),
            rollbacks: AtomicUsize::new(0),
        };
        let mut route = Route;
        let mut fence = Fence;
        for _ in 0..3 {
            owner
                .execute_next(&cas, bytes, &mut migration_owner, &mut route, &mut fence)
                .unwrap_or_else(|error| panic!("execute: {error:?}"));
        }
        assert_eq!(owner.phase(), CellSplitPhaseV1::StateMigrated);
        drop(owner);

        let mut recovered = CellSplitExecutionOwnerV1::recover(&ledger_path, plan.clone())
            .unwrap_or_else(|error| panic!("recover: {error:?}"));
        let mut wrong = CellSplitMigrationReceiptV1 {
            operation_id: plan.operation_id.clone(),
            source_generation: plan.source_generation,
            child_generation: plan.child_generation,
            snapshot_digest: digest(b"real-child-state"),
            state_partition_digest: plan.state_partition_digest,
            verification_digest: plan.migration_verification_digest,
            child_state_digest: digest(b"different-state"),
            committed: true,
            authority: AuthorityPosture::DENY_ALL,
        };
        assert!(matches!(
            recovered.advance_with_receipts(&wrong, &mut route, &mut fence),
            Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "replayed state migration"
            ))
        ));
        wrong.child_state_digest = digest(b"migrated-state");
        assert_eq!(
            recovered
                .advance_with_receipts(&wrong, &mut route, &mut fence)
                .unwrap_or_else(|error| panic!("replay: {error:?}")),
            CellSplitPhaseV1::Completed
        );
    }

    #[test]
    fn recovered_snapshot_requires_the_concrete_receipt_before_migration() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let cas = FileCellSplitArtifactCasV1::open(directory.path().join("cas"))
            .unwrap_or_else(|error| panic!("cas: {error:?}"));
        let ledger_path = directory.path().join("split.ledger");
        let mut owner = CellSplitExecutionOwnerV1::create(&ledger_path, plan.clone())
            .unwrap_or_else(|error| panic!("owner: {error:?}"));
        let mut migration = Migration {
            snapshots: AtomicUsize::new(0),
            migrations: AtomicUsize::new(0),
            rollbacks: AtomicUsize::new(0),
        };
        let mut route = Route;
        let mut fence = Fence;
        owner
            .execute_next(&cas, bytes, &mut migration, &mut route, &mut fence)
            .unwrap_or_else(|error| panic!("artifact: {error:?}"));
        owner
            .execute_next(&cas, bytes, &mut migration, &mut route, &mut fence)
            .unwrap_or_else(|error| panic!("snapshot: {error:?}"));
        assert_eq!(owner.phase(), CellSplitPhaseV1::StateSnapshotted);

        // The snapshot is a concrete callback receipt retained by the state
        // owner. A restarted owner can resume migration without inventing a
        // fresh state snapshot from its digest alone.
        let snapshot_bytes = b"real-child-state".to_vec();
        let snapshot = CellSplitSnapshotReceiptV1 {
            operation_id: plan.operation_id.clone(),
            source_generation: plan.source_generation,
            schema_digest: plan.state_schema_digest,
            snapshot_digest: digest(&snapshot_bytes),
            bytes: snapshot_bytes,
            authority: AuthorityPosture::DENY_ALL,
        };
        drop(owner);
        let mut recovered = CellSplitExecutionOwnerV1::recover(&ledger_path, plan)
            .unwrap_or_else(|error| panic!("recover: {error:?}"));
        recovered
            .resume_with_snapshot(&mut migration, snapshot)
            .unwrap_or_else(|error| panic!("resume migration: {error:?}"));
        while !matches!(recovered.phase(), CellSplitPhaseV1::Completed) {
            recovered
                .execute_next(&cas, bytes, &mut migration, &mut route, &mut fence)
                .unwrap_or_else(|error| panic!("complete: {error:?}"));
        }
        assert_eq!(migration.migrations.load(Ordering::SeqCst), 1);
    }

    #[cfg(unix)]
    #[test]
    fn cas_rejects_existing_symlink_object() {
        use std::os::unix::fs::symlink;

        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let cas_root = directory.path().join("cas");
        let cas = FileCellSplitArtifactCasV1::open(&cas_root)
            .unwrap_or_else(|error| panic!("cas: {error:?}"));
        let outside = directory.path().join("outside");
        fs::write(&outside, bytes).unwrap_or_else(|error| panic!("outside: {error}"));
        symlink(&outside, cas_root.join(plan.artifact_digest.to_string()))
            .unwrap_or_else(|error| panic!("symlink: {error}"));
        assert!(matches!(
            cas.put(&plan, bytes),
            Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::InvalidData))
        ));
    }

    #[test]
    fn cas_recovers_a_torn_staging_object_before_publish() {
        let directory = TempDir::new().unwrap_or_else(|error| panic!("tempdir: {error}"));
        let bytes = b"candidate-artifact";
        let plan = plan(bytes);
        let cas_root = directory.path().join("cas");
        let cas = FileCellSplitArtifactCasV1::open(&cas_root)
            .unwrap_or_else(|error| panic!("cas: {error:?}"));
        let temporary = cas_root.join(format!(
            ".{}.{}.tmp",
            plan.artifact_digest, plan.operation_id
        ));
        fs::write(&temporary, b"torn-before-rename")
            .unwrap_or_else(|error| panic!("temporary: {error}"));
        cas.put(&plan, bytes)
            .unwrap_or_else(|error| panic!("put after torn staging: {error:?}"));
        assert_eq!(
            cas.get(&plan)
                .unwrap_or_else(|error| panic!("get: {error:?}")),
            bytes.to_vec()
        );
        assert!(!temporary.exists());
    }

