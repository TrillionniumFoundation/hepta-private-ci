use std::fs::DirBuilder;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types as types;
use pretty_assertions::assert_eq;

use crate::CellStateBatchReceiptV1;
use crate::CellStateMigrationPhaseV1;
use crate::CellStateMigrationV1;
use crate::CellStateSplitPlanV1;
use crate::JournalAnchor;
use crate::SparseCheckpoint;
use crate::SparseConfig;
use crate::SparseTick;
use crate::canonical_partition_digest_v1;
use crate::sparse_tick;

struct FixtureDir(PathBuf);

impl FixtureDir {
    fn new() -> Self {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "hepta-cell-migration-{}-{nonce}",
            std::process::id()
        ));
        DirBuilder::new()
            .mode(0o700)
            .create(&path)
            .expect("exclusive private test directory");
        Self(path)
    }
}

impl Drop for FixtureDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn id(value: &str) -> types::StableId {
    types::StableId::new(value).expect("valid test id")
}

fn digest(seed: u8) -> types::Digest32 {
    types::Digest32::from_array([seed; 32])
}

fn transform(seed: u8, kind: types::CellStateTransformKindV1) -> types::CellStateTransformV1 {
    types::CellStateTransformV1 {
        kind,
        source_schema_digest: digest(seed),
        target_schema_digest: digest(seed + 1),
        mapping_digest: match kind {
            types::CellStateTransformKindV1::Partition
            | types::CellStateTransformKindV1::Custom => digest(seed + 2),
            types::CellStateTransformKindV1::Copy | types::CellStateTransformKindV1::Reset => {
                types::Digest32::ZERO
            }
        },
    }
}

fn contract() -> types::CellSplitV1 {
    let children = vec![
        types::CellChildV1 {
            child_cell_id: id("cell.a"),
            child_generation: types::Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 10),
            lineage_digest: digest(/*seed*/ 17),
            child_definition_digest: digest(/*seed*/ 11),
            child_bundle_digest: digest(/*seed*/ 12),
            dataset_partition_digest: digest(/*seed*/ 13),
            task_objective_digest: digest(/*seed*/ 14),
            route_predicate_digest: digest(/*seed*/ 15),
            fallback_route_digest: digest(/*seed*/ 16),
            route_mode: types::CellRouteModeV1::Exclusive,
        },
        types::CellChildV1 {
            child_cell_id: id("cell.b"),
            child_generation: types::Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 20),
            lineage_digest: digest(/*seed*/ 27),
            child_definition_digest: digest(/*seed*/ 21),
            child_bundle_digest: digest(/*seed*/ 22),
            dataset_partition_digest: digest(/*seed*/ 23),
            task_objective_digest: digest(/*seed*/ 24),
            route_predicate_digest: digest(/*seed*/ 25),
            fallback_route_digest: digest(/*seed*/ 26),
            route_mode: types::CellRouteModeV1::Exclusive,
        },
    ];
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| types::CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: digest(/*seed*/ 30),
            organ_adapter_digest: digest(/*seed*/ 40),
            cell_adapter_digest: digest(50 + index as u8),
            head_digest: digest(60 + index as u8),
            compatibility_digest: digest(70 + index as u8),
        })
        .collect();
    let ports = children
        .iter()
        .enumerate()
        .map(|(index, child)| types::CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: digest(80 + index as u8),
            output_port_digest: digest(90 + index as u8),
            termination_port_digest: digest(100 + index as u8),
            compatibility_digest: digest(110 + index as u8),
        })
        .collect();
    types::CellSplitV1 {
        split_id: id("split.1"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        parent_cell_id: id("cell.parent"),
        organ_id: id("organ.retrieval"),
        parent_scope_digest: digest(/*seed*/ 1),
        predecessor_generation: types::Generation::new(/*value*/ 7).expect("generation"),
        successor_generation: types::Generation::new(/*value*/ 8).expect("generation"),
        parent_definition_digest: digest(/*seed*/ 2),
        parent_bundle_digest: digest(/*seed*/ 3),
        children,
        inheritance: types::CellBundleInheritanceV1 {
            base_mode: types::CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: types::CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: types::CellBundleModeV1::CloneMutable,
            head_mode: types::CellBundleModeV1::CloneMutable,
            compatibility_digest: digest(/*seed*/ 4),
            children: bundles,
        },
        state: types::CellStateSplitPlanV1 {
            recurrent: transform(
                /*seed*/ 120,
                types::CellStateTransformKindV1::Partition,
            ),
            eligibility: transform(
                /*seed*/ 123,
                types::CellStateTransformKindV1::Partition,
            ),
            optimizer: transform(/*seed*/ 126, types::CellStateTransformKindV1::Reset),
            cache_policy: types::CellCachePolicyV1::Revalidate,
            in_flight_policy: types::CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest(/*seed*/ 129),
        },
        ports: types::CellPortCompatibilityV1 {
            parent_input_port_digest: digest(/*seed*/ 130),
            parent_output_port_digest: digest(/*seed*/ 131),
            circuit_route_digest: digest(/*seed*/ 132),
            abi_digest: digest(/*seed*/ 133),
            children: ports,
        },
        resources: types::CellResourceDeltaV1 {
            inference_latency_micros: 100,
            training_steps: 200,
            communication_bytes: 300,
            migration_bytes: 400,
            evaluation_steps: 500,
            resident_bytes: 600,
            checkpoint_bytes: 700,
        },
        retirement: types::CellParentRetirementPlanV1 {
            disposition: types::CellParentDispositionV1::Retire,
            drain_watermark_digest: digest(/*seed*/ 134),
            tombstone_digest: digest(/*seed*/ 135),
            deletion_lineage_digest: digest(/*seed*/ 136),
            rollback_digest: digest(/*seed*/ 137),
        },
        evaluation: types::CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline.no-change"),
            evaluation_id: id("evaluation.1"),
            evaluator_id: id("evaluator"),
            evaluation_receipt_digest: digest(/*seed*/ 138),
            retention_receipt_digest: digest(/*seed*/ 139),
            negative_transfer_receipt_digest: digest(/*seed*/ 140),
            cost_receipt_digest: digest(/*seed*/ 141),
        },
        rollback_predecessor_digest: digest(/*seed*/ 142),
        evidence_digest: digest(/*seed*/ 143),
    }
}

const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn config() -> SparseConfig {
    SparseConfig {
        model_digest: types::Digest32::of_bytes(b"cell-split-head"),
        normalization_digest: types::Digest32::of_bytes(b"cell-split-normalization"),
        generation: checked(types::Generation::new(/*value*/ 7)),
        width: 6,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: Vec::new(),
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}

fn checkpoint() -> SparseCheckpoint {
    let input = SparseTick {
        scope_digest: types::Digest32::of_bytes(b"parent-scope"),
        objective_digest: types::Digest32::of_bytes(b"cell-split-objective"),
        ndu_digest: types::Digest32::of_bytes(b"cell-split-ndu"),
        body_digest: types::Digest32::of_bytes(b"cell-split-body"),
        input_digest: types::Digest32::of_bytes(b"cell-split-input"),
        sequence: 1,
        monotonic_micros: 10,
        drive_q24: vec![Q, Q / 2, Q / 4, 0, 0, 0],
        prediction_q24: vec![0; 6],
    };
    checked(sparse_tick(&config(), &input, /*previous*/ None)).0
}

#[test]
fn pre_evaluation_migration_persists_and_acknowledges_all_children() {
    let checkpoint = checkpoint();
    let mut contract = contract();
    contract.parent_scope_digest = types::Digest32::of_bytes(b"parent-scope");
    contract.evaluation.evaluation_receipt_digest = types::Digest32::ZERO;
    contract.evaluation.retention_receipt_digest = types::Digest32::ZERO;
    contract.evaluation.negative_transfer_receipt_digest = types::Digest32::ZERO;
    contract.evaluation.cost_receipt_digest = types::Digest32::ZERO;
    let partitions = vec![vec![0, 2, 4], vec![1, 3, 5]];
    contract.state.recurrent.mapping_digest =
        canonical_partition_digest_v1(b"temporal", &partitions);
    contract.state.eligibility.mapping_digest =
        canonical_partition_digest_v1(b"activation", &partitions);
    contract
        .validate_plan()
        .expect("complete pre-evaluation plan");
    let plan = CellStateSplitPlanV1::from_pre_evaluation_contract(
        &contract,
        partitions.clone(),
        partitions,
    )
    .expect("bound projection before evaluation");
    let anchor = JournalAnchor {
        sequence: checkpoint.sequence(),
        checkpoint_digest: checkpoint.digest(),
    };
    let operation = id("normal-migration");
    let mut migration =
        CellStateMigrationV1::begin(operation.clone(), &contract, anchor, &checkpoint, &plan)
            .expect("begin acknowledged checkpoint migration");
    assert_eq!(migration.phase(), CellStateMigrationPhaseV1::Prepared);
    let directory = FixtureDir::new();
    let mut receipts = Vec::new();
    for (index, child) in migration.children().iter().enumerate() {
        let path = directory.0.join(format!("child-{index}.q24"));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)
            .expect("exclusive empty child file");
        file.seek(SeekFrom::Start(17))
            .expect("position empty handle");
        let receipt = migration
            .persist_child_state(&child.child_cell_id, file)
            .expect("persist exact projected child");
        let bytes = std::fs::read(&path).expect("read durable child");
        assert_eq!(bytes, CellStateMigrationV1::encode_child_state(child));
        assert_eq!(receipt.payload_digest, types::Digest32::of_bytes(&bytes));
        assert_eq!(receipt.encoded_size_bytes, bytes.len() as u64);
        assert_eq!(receipt.parent_anchor, anchor);
        receipts.push(receipt);
    }
    File::open(&directory.0)
        .expect("open owned directory")
        .sync_all()
        .expect("sync child directory");
    let receipt_digests = receipts
        .iter()
        .map(|receipt| receipt.receipt_digest)
        .collect();
    migration
        .record_payloads_durable(receipts)
        .expect("record all child payloads");
    assert_eq!(
        migration.phase(),
        CellStateMigrationPhaseV1::PayloadsDurable
    );
    // The external batch owner's witness is supplied; this test covers the
    // owner's receipt state machine, not an atomic filesystem transaction.
    let batch = CellStateBatchReceiptV1::new(
        operation,
        anchor,
        migration.fence_digest(),
        receipt_digests,
        types::Digest32::of_bytes(b"normal-host-batch-witness"),
    );
    let incomplete = CellStateBatchReceiptV1::new(
        batch.operation_id.clone(),
        batch.parent_anchor,
        batch.fence_digest,
        vec![batch.child_receipt_digests[0]],
        batch.commit_witness_digest,
    );
    assert_eq!(
        migration.commit_children(incomplete),
        Err(crate::CellStateMigrationErrorV1::BatchCommitMismatch)
    );
    assert_eq!(
        migration.phase(),
        CellStateMigrationPhaseV1::PayloadsDurable
    );
    migration
        .commit_children(batch)
        .expect("accept host batch witness");
    assert_eq!(
        migration.phase(),
        CellStateMigrationPhaseV1::ChildrenCommitted
    );
    let receipt = migration.acknowledge().expect("acknowledge all children");
    assert_eq!(migration.phase(), CellStateMigrationPhaseV1::Acknowledged);
    assert_eq!(receipt.parent_anchor, anchor);
    assert_eq!(receipt.child_state_digests.len(), 2);
    assert_eq!(
        receipt.split_digest,
        contract.evaluation_subject_digest().expect("subject")
    );
    assert!(migration.parent_retirement_is_fenced());
}
