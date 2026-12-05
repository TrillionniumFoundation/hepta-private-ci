/// One owner that executes the strict ordered split state machine.
#[derive(Debug)]
pub struct CellSplitExecutionOwnerV1 {
    plan: CellSplitPlanV1,
    plan_digest: Digest32,
    ledger: CellSplitLedgerV1,
    phase: CellSplitPhaseV1,
    last_receipt_digest: Digest32,
    migration_receipt_digest: Option<Digest32>,
    last_migration: Option<CellSplitMigrationReceiptV1>,
    last_route: Option<CellSplitRouteCutoverReceiptV1>,
}

impl CellSplitExecutionOwnerV1 {
    /// Create and persist a new split intent. No external effect occurs here.
    pub fn create(
        ledger_path: impl AsRef<Path>,
        plan: CellSplitPlanV1,
    ) -> Result<Self, CellSplitExecutionErrorV1> {
        require_fixture_execution()?;
        let plan_digest = plan.validate()?;
        let ledger = CellSplitLedgerV1::create(ledger_path, plan.clone())?;
        Ok(Self {
            plan,
            plan_digest,
            ledger,
            phase: CellSplitPhaseV1::Prepared,
            last_receipt_digest: plan_digest,
            migration_receipt_digest: None,
            last_migration: None,
            last_route: None,
        })
    }

    /// Recover the exact owner state. The final ledger frame is the only
    /// source of phase truth; callers must replay unfinished callbacks.
    pub fn recover(
        ledger_path: impl AsRef<Path>,
        plan: CellSplitPlanV1,
    ) -> Result<Self, CellSplitExecutionErrorV1> {
        let plan_digest = plan.validate()?;
        let ledger = CellSplitLedgerV1::recover(ledger_path, plan.clone())?;
        let phase = ledger.latest_phase();
        let last_receipt_digest = ledger.last_receipt_digest();
        let migration_receipt_digest = ledger.migration_receipt_digest();
        Ok(Self {
            plan,
            plan_digest,
            ledger,
            phase,
            last_receipt_digest,
            migration_receipt_digest,
            last_migration: None,
            last_route: None,
        })
    }

    pub fn phase(&self) -> CellSplitPhaseV1 {
        self.phase
    }

    pub fn plan(&self) -> &CellSplitPlanV1 {
        &self.plan
    }

    pub fn plan_digest(&self) -> Digest32 {
        self.plan_digest
    }

    pub fn ledger_head_digest(&self) -> Digest32 {
        self.ledger.head_digest()
    }

    /// Digest of the receipt that produced the current durable phase.  This
    /// lets an external recovery coordinator locate the concrete receipt to
    /// replay without treating the digest itself as an operation receipt.
    pub fn last_receipt_digest(&self) -> Digest32 {
        self.last_receipt_digest
    }

    /// Digest of the durable migration receipt, when migration has committed.
    pub fn migration_receipt_digest(&self) -> Option<Digest32> {
        self.migration_receipt_digest
    }

    /// Run one unfinished phase. The caller must provide the real artifact
    /// bytes and the domain owners; no callback is replaced by a bare digest.
    pub fn execute_next<M, R, F>(
        &mut self,
        cas: &FileCellSplitArtifactCasV1,
        artifact_bytes: &[u8],
        migration: &mut M,
        route: &mut R,
        fence: &mut F,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1>
    where
        M: CellSplitStateMigrationOwnerV1,
        R: CellSplitCnsRouteOwnerV1,
        F: CellSplitGenerationFenceOwnerV1,
    {
        require_fixture_execution()?;
        match self.phase {
            CellSplitPhaseV1::Prepared => {
                let receipt = cas.put(&self.plan, artifact_bytes)?;
                let receipt_digest = receipt.validate_for(&self.plan, artifact_bytes.len())?;
                self.advance(CellSplitPhaseV1::ArtifactDurable, receipt_digest)?;
            }
            CellSplitPhaseV1::ArtifactDurable => {
                let snapshot = migration.snapshot(&self.plan)?;
                let receipt_digest = snapshot.validate_for(&self.plan)?;
                self.advance(CellSplitPhaseV1::StateSnapshotted, receipt_digest)?;
            }
            CellSplitPhaseV1::StateSnapshotted => {
                let snapshot = migration.snapshot(&self.plan)?;
                self.resume_with_snapshot(migration, snapshot)?;
            }
            CellSplitPhaseV1::StateMigrated => {
                // Own the replayed receipt before appending any later frame.
                // `advance` mutably borrows the owner, so retaining an
                // `as_ref()` borrow across the route/fence appends is rejected
                // by the borrow checker and would make the recovery path
                // needlessly dependent on callback lifetimes.
                let migration = self.last_migration.clone().ok_or_else(|| {
                    CellSplitExecutionErrorV1::Callback {
                        stage: "state migration replay",
                        message: "recover requires replay_with_receipts".to_string(),
                    }
                })?;
                let route_receipt = route.cutover(&self.plan, &migration)?;
                let route_digest = route_receipt.validate_for(&self.plan)?;
                self.last_route = Some(route_receipt.clone());
                self.advance(CellSplitPhaseV1::RoutePublished, route_digest)?;
                let fence_receipt = fence.fence(&self.plan, &route_receipt)?;
                let fence_digest = fence_receipt.validate_for(&self.plan)?;
                self.advance(CellSplitPhaseV1::GenerationFenced, fence_digest)?;
                let commit_digest = Digest32::of_parts(&[
                    b"hepta.cell-split.ledger-commit.v1\0",
                    self.plan.operation_id.as_str().as_bytes(),
                    migration.digest().as_array(),
                    self.ledger.head_digest().as_array(),
                ]);
                self.advance(CellSplitPhaseV1::LedgerCommitted, commit_digest)?;
                let completion_digest = Digest32::of_parts(&[
                    b"hepta.cell-split.completed.v1\0",
                    self.ledger.head_digest().as_array(),
                ]);
                self.advance(CellSplitPhaseV1::Completed, completion_digest)?;
            }
            CellSplitPhaseV1::MigrationInFlight => {
                return Err(CellSplitExecutionErrorV1::MigrationReconciliationRequired);
            }
            CellSplitPhaseV1::RoutePublished
            | CellSplitPhaseV1::GenerationFenced
            | CellSplitPhaseV1::LedgerCommitted => {
                return Err(CellSplitExecutionErrorV1::Callback {
                    stage: "phase replay",
                    message: "recover requires replay_with_receipts".to_string(),
                });
            }
            CellSplitPhaseV1::Completed | CellSplitPhaseV1::Quarantined => {}
        }
        Ok(self.phase)
    }

    /// Execute the next phase using the artifact already committed to CAS.
    /// This is the restart-safe form of [`Self::execute_next`] for a
    /// coordinator that does not retain the candidate bytes across a process
    /// boundary.
    pub fn execute_next_from_cas<M, R, F>(
        &mut self,
        cas: &FileCellSplitArtifactCasV1,
        migration: &mut M,
        route: &mut R,
        fence: &mut F,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1>
    where
        M: CellSplitStateMigrationOwnerV1,
        R: CellSplitCnsRouteOwnerV1,
        F: CellSplitGenerationFenceOwnerV1,
    {
        if self.phase == CellSplitPhaseV1::Prepared {
            let artifact_bytes = cas.get(&self.plan)?;
            return self.execute_next(cas, &artifact_bytes, migration, route, fence);
        }
        self.execute_next(cas, &[], migration, route, fence)
    }

    /// Continue a recovered owner from a durable snapshot receipt.  A
    /// snapshot is an operation receipt, rather than a caller-supplied digest:
    /// the owner validates its bytes, schema, generation and operation binding
    /// before allowing the migration callback to run.  This is the recovery
    /// path for a process that stopped after `StateSnapshotted` and therefore
    /// cannot safely invent a new snapshot by merely reusing its digest.
    pub fn resume_with_snapshot<M>(
        &mut self,
        migration: &mut M,
        snapshot: CellSplitSnapshotReceiptV1,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1>
    where
        M: CellSplitStateMigrationOwnerV1,
    {
        require_fixture_execution()?;
        if self.phase != CellSplitPhaseV1::StateSnapshotted {
            return Err(CellSplitExecutionErrorV1::InvalidTransition {
                from: self.phase,
                to: CellSplitPhaseV1::StateMigrated,
            });
        }
        let snapshot_digest = snapshot.validate_for(&self.plan)?;
        if snapshot_digest != self.last_receipt_digest {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "replayed state snapshot",
            ));
        }
        // The native effect may commit even if its reply is lost. Persist
        // the intent BEFORE the callback. On recovery require native readback.
        self.advance(
            CellSplitPhaseV1::MigrationInFlight,
            migration_intent_digest(self.plan_digest, snapshot_digest),
        )?;
        let receipt = match migration.migrate(&self.plan, &snapshot) {
            Ok(receipt) => receipt,
            Err(error) => {
                return self.quarantine_after_migration_failure(migration, &snapshot, error);
            }
        };
        let receipt_digest = match receipt.validate_for(&self.plan, &snapshot) {
            Ok(receipt_digest) => receipt_digest,
            Err(error) => {
                return self.quarantine_after_migration_failure(migration, &snapshot, error);
            }
        };
        self.last_migration = Some(receipt);
        self.advance(CellSplitPhaseV1::StateMigrated, receipt_digest)?;
        Ok(self.phase)
    }

    fn quarantine_after_migration_failure<M>(
        &mut self,
        migration: &mut M,
        snapshot: &CellSplitSnapshotReceiptV1,
        error: CellSplitExecutionErrorV1,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1>
    where
        M: CellSplitStateMigrationOwnerV1,
    {
        // A failed/malformed rollback is NOT evidence of rollback. Leave
        // the fsynced MigrationInFlight intent unresolved and non-executable.
        let rollback = migration
            .rollback(&self.plan, snapshot)
            .map_err(|_| CellSplitExecutionErrorV1::MigrationReconciliationRequired)?;
        let rollback_digest = rollback
            .validate_for(&self.plan, snapshot)
            .map_err(|_| CellSplitExecutionErrorV1::MigrationReconciliationRequired)?;
        self.advance(CellSplitPhaseV1::Quarantined, rollback_digest)?;
        Err(error)
    }

    /// Reconcile the original native migration using an independently held
    /// state-owner readback without issuing a second migration Execute.
    /// This reference API does not verify production signatures or enable split.
    pub fn reconcile_migration_with_receipt(
        &mut self,
        snapshot: &CellSplitSnapshotReceiptV1,
        migration: &CellSplitMigrationReceiptV1,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1> {
        require_fixture_execution()?;
        if self.phase != CellSplitPhaseV1::MigrationInFlight {
            return Err(CellSplitExecutionErrorV1::InvalidTransition {
                from: self.phase,
                to: CellSplitPhaseV1::StateMigrated,
            });
        }
        let snapshot_digest = snapshot.validate_for(&self.plan)?;
        if self.last_receipt_digest != migration_intent_digest(self.plan_digest, snapshot_digest) {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "migration intent snapshot",
            ));
        }
        let receipt_digest = migration.validate_for(&self.plan, snapshot)?;
        self.advance(CellSplitPhaseV1::StateMigrated, receipt_digest)?;
        self.last_migration = Some(migration.clone());
        Ok(self.phase)
    }

    /// Require a durable native rollback receipt to reconcile a pending
    /// migration as quarantined. A snapshot digest cannot substitute.
    pub fn reconcile_rollback_with_receipt(
        &mut self,
        snapshot: &CellSplitSnapshotReceiptV1,
        rollback: &CellSplitRollbackReceiptV1,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1> {
        require_fixture_execution()?;
        if self.phase != CellSplitPhaseV1::MigrationInFlight {
            return Err(CellSplitExecutionErrorV1::InvalidTransition {
                from: self.phase,
                to: CellSplitPhaseV1::Quarantined,
            });
        }
        let snapshot_digest = snapshot.validate_for(&self.plan)?;
        if self.last_receipt_digest != migration_intent_digest(self.plan_digest, snapshot_digest) {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "migration intent snapshot",
            ));
        }
        let receipt_digest = rollback.validate_for(&self.plan, snapshot)?;
        self.advance(CellSplitPhaseV1::Quarantined, receipt_digest)?;
        Ok(self.phase)
    }

    /// Advance the route, fence and terminal ledger phases from concrete
    /// receipts retained by the caller after a process restart.
    pub fn advance_with_receipts<R, F>(
        &mut self,
        migration: &CellSplitMigrationReceiptV1,
        route: &mut R,
        fence: &mut F,
    ) -> Result<CellSplitPhaseV1, CellSplitExecutionErrorV1>
    where
        R: CellSplitCnsRouteOwnerV1,
        F: CellSplitGenerationFenceOwnerV1,
    {
        require_fixture_execution()?;
        let migration_digest = migration.validate_for_replayed(&self.plan)?;
        if self.phase == CellSplitPhaseV1::MigrationInFlight {
            return Err(CellSplitExecutionErrorV1::MigrationReconciliationRequired);
        }
        if self.phase == CellSplitPhaseV1::StateSnapshotted {
            return Err(CellSplitExecutionErrorV1::InvalidTransition {
                from: self.phase,
                to: CellSplitPhaseV1::RoutePublished,
            });
        }
        if let Some(expected) = self.migration_receipt_digest {
            if expected != migration_digest {
                return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                    "replayed state migration",
                ));
            }
        }
        if self.phase == CellSplitPhaseV1::StateMigrated {
            self.last_migration = Some(migration.clone());
            let route_receipt = route.cutover(&self.plan, migration)?;
            let route_digest = route_receipt.validate_for(&self.plan)?;
            self.last_route = Some(route_receipt);
            self.advance(CellSplitPhaseV1::RoutePublished, route_digest)?;
        }
        if self.phase == CellSplitPhaseV1::RoutePublished {
            let route_receipt = match self.last_route.as_ref() {
                Some(receipt) => receipt.clone(),
                None => {
                    let receipt = route.cutover(&self.plan, migration)?;
                    let route_digest = receipt.validate_for(&self.plan)?;
                    if route_digest != self.last_receipt_digest {
                        return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                            "replayed CNS route",
                        ));
                    }
                    self.last_route = Some(receipt.clone());
                    receipt
                }
            };
            let fence_receipt = fence.fence(&self.plan, &route_receipt)?;
            let fence_digest = fence_receipt.validate_for(&self.plan)?;
            self.advance(CellSplitPhaseV1::GenerationFenced, fence_digest)?;
        }
        if self.phase == CellSplitPhaseV1::GenerationFenced {
            let commit_digest = Digest32::of_parts(&[
                b"hepta.cell-split.ledger-commit.v1\0",
                self.plan.operation_id.as_str().as_bytes(),
                migration_digest.as_array(),
                self.ledger.head_digest().as_array(),
            ]);
            self.advance(CellSplitPhaseV1::LedgerCommitted, commit_digest)?;
        }
        if self.phase == CellSplitPhaseV1::LedgerCommitted {
            let completion_digest = Digest32::of_parts(&[
                b"hepta.cell-split.completed.v1\0",
                self.ledger.head_digest().as_array(),
            ]);
            self.advance(CellSplitPhaseV1::Completed, completion_digest)?;
        }
        Ok(self.phase)
    }

    fn advance(
        &mut self,
        phase: CellSplitPhaseV1,
        receipt_digest: Digest32,
    ) -> Result<CellSplitLedgerReceiptV1, CellSplitExecutionErrorV1> {
        let receipt = self.ledger.append(phase, receipt_digest)?;
        self.phase = phase;
        self.last_receipt_digest = receipt_digest;
        if phase == CellSplitPhaseV1::StateMigrated {
            self.migration_receipt_digest = Some(receipt_digest);
        }
        Ok(receipt)
    }
}

impl CellSplitMigrationReceiptV1 {
    fn validate_for_replayed(
        &self,
        plan: &CellSplitPlanV1,
    ) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.source_generation != plan.source_generation
            || self.child_generation != plan.child_generation
            || self.snapshot_digest.is_zero()
            || self.state_partition_digest != plan.state_partition_digest
            || self.verification_digest != plan.migration_verification_digest
            || self.child_state_digest.is_zero()
            || !self.committed
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "replayed state migration",
            ));
        }
        Ok(self.digest())
    }
}

