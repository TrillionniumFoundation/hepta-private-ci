    use super::*;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use tempfile::TempDir;

    fn id(value: &str) -> StableId {
        StableId::new(value).unwrap_or_else(|error| panic!("id {value}: {error}"))
    }

    fn digest(value: &[u8]) -> Digest32 {
        Digest32::of_bytes(value)
    }

    fn plan(bytes: &[u8]) -> CellSplitPlanV1 {
        CellSplitPlanV1 {
            operation_id: id("split:op:1"),
            source_cell: id("cell:source"),
            child_cell: id("cell:child"),
            source_generation: Generation::new(1)
                .unwrap_or_else(|error| panic!("generation: {error}")),
            child_generation: Generation::new(2)
                .unwrap_or_else(|error| panic!("generation: {error}")),
            artifact_digest: digest(bytes),
            state_schema_digest: digest(b"schema"),
            state_partition_digest: digest(b"partition"),
            migration_verification_digest: digest(b"verification"),
            baseline_route_digest: digest(b"old-route"),
            candidate_route_digest: digest(b"new-route"),
            authority_epoch: 1,
        }
    }

    #[derive(Debug)]
    struct Migration {
        snapshots: AtomicUsize,
        migrations: AtomicUsize,
        rollbacks: AtomicUsize,
    }

    impl CellSplitStateMigrationOwnerV1 for Migration {
        fn snapshot(
            &mut self,
            plan: &CellSplitPlanV1,
        ) -> Result<CellSplitSnapshotReceiptV1, CellSplitExecutionErrorV1> {
            self.snapshots.fetch_add(1, Ordering::SeqCst);
            let bytes = b"real-child-state".to_vec();
            Ok(CellSplitSnapshotReceiptV1 {
                operation_id: plan.operation_id.clone(),
                source_generation: plan.source_generation,
                schema_digest: plan.state_schema_digest,
                snapshot_digest: digest(&bytes),
                bytes,
                authority: AuthorityPosture::DENY_ALL,
            })
        }

        fn migrate(
            &mut self,
            plan: &CellSplitPlanV1,
            snapshot: &CellSplitSnapshotReceiptV1,
        ) -> Result<CellSplitMigrationReceiptV1, CellSplitExecutionErrorV1> {
            self.migrations.fetch_add(1, Ordering::SeqCst);
            Ok(CellSplitMigrationReceiptV1 {
                operation_id: plan.operation_id.clone(),
                source_generation: plan.source_generation,
                child_generation: plan.child_generation,
                snapshot_digest: snapshot.snapshot_digest,
                state_partition_digest: plan.state_partition_digest,
                verification_digest: plan.migration_verification_digest,
                child_state_digest: digest(b"migrated-state"),
                committed: true,
                authority: AuthorityPosture::DENY_ALL,
            })
        }

        fn rollback(
            &mut self,
            plan: &CellSplitPlanV1,
            snapshot: &CellSplitSnapshotReceiptV1,
        ) -> Result<CellSplitRollbackReceiptV1, CellSplitExecutionErrorV1> {
            self.rollbacks.fetch_add(1, Ordering::SeqCst);
            Ok(CellSplitRollbackReceiptV1 {
                operation_id: plan.operation_id.clone(),
                source_generation: plan.source_generation,
                child_generation: plan.child_generation,
                snapshot_digest: snapshot.snapshot_digest,
                restored_state_digest: digest(b"rolled-back-state"),
                durable: true,
                verified: true,
                authority: AuthorityPosture::DENY_ALL,
            })
        }
    }

    #[derive(Debug, Default)]
    struct Route;
    impl CellSplitCnsRouteOwnerV1 for Route {
        fn cutover(
            &mut self,
            plan: &CellSplitPlanV1,
            _migration: &CellSplitMigrationReceiptV1,
        ) -> Result<CellSplitRouteCutoverReceiptV1, CellSplitExecutionErrorV1> {
            Ok(CellSplitRouteCutoverReceiptV1 {
                operation_id: plan.operation_id.clone(),
                source_generation: plan.source_generation,
                child_generation: plan.child_generation,
                predecessor_route_digest: plan.baseline_route_digest,
                published_route_digest: plan.candidate_route_digest,
                published: true,
                authority: AuthorityPosture::DENY_ALL,
            })
        }
    }

    #[derive(Debug, Default)]
    struct Fence;
    impl CellSplitGenerationFenceOwnerV1 for Fence {
        fn fence(
            &mut self,
            plan: &CellSplitPlanV1,
            _route: &CellSplitRouteCutoverReceiptV1,
        ) -> Result<CellSplitGenerationFenceReceiptV1, CellSplitExecutionErrorV1> {
            Ok(CellSplitGenerationFenceReceiptV1 {
                operation_id: plan.operation_id.clone(),
                predecessor_generation: plan.source_generation,
                fenced_generation: plan.child_generation,
                fence_digest: digest(b"fenced"),
                admitted: true,
                authority: AuthorityPosture::DENY_ALL,
            })
        }
    }

include!("cell_split_reference/lifecycle_tests.rs");
include!("cell_split_reference/journal_recovery_tests.rs");
include!("cell_split_reference/rollback_tests.rs");
include!("cell_split_reference/artifact_cas_race_tests.rs");
include!("cell_split_reference/journal_safety_tests.rs");
