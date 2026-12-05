/// Domain owner for child-state snapshot and migration.
pub trait CellSplitStateMigrationOwnerV1 {
    fn snapshot(
        &mut self,
        plan: &CellSplitPlanV1,
    ) -> Result<CellSplitSnapshotReceiptV1, CellSplitExecutionErrorV1>;

    fn migrate(
        &mut self,
        plan: &CellSplitPlanV1,
        snapshot: &CellSplitSnapshotReceiptV1,
    ) -> Result<CellSplitMigrationReceiptV1, CellSplitExecutionErrorV1>;

    fn rollback(
        &mut self,
        plan: &CellSplitPlanV1,
        snapshot: &CellSplitSnapshotReceiptV1,
    ) -> Result<CellSplitRollbackReceiptV1, CellSplitExecutionErrorV1>;
}

/// CNS route owner. The callback must return only after the successor route is
/// durably published and the predecessor route is no longer admitted.
pub trait CellSplitCnsRouteOwnerV1 {
    fn cutover(
        &mut self,
        plan: &CellSplitPlanV1,
        migration: &CellSplitMigrationReceiptV1,
    ) -> Result<CellSplitRouteCutoverReceiptV1, CellSplitExecutionErrorV1>;
}

/// Supervisor-owned generation fence. This is intentionally separate from the
/// CNS callback so a route publication cannot stand in for writer admission.
pub trait CellSplitGenerationFenceOwnerV1 {
    fn fence(
        &mut self,
        plan: &CellSplitPlanV1,
        route: &CellSplitRouteCutoverReceiptV1,
    ) -> Result<CellSplitGenerationFenceReceiptV1, CellSplitExecutionErrorV1>;
}

