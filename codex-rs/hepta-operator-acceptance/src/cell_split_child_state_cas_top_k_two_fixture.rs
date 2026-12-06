use std::fs;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_neuron::CellStateSplitPlanV1 as NeuronSplitPlan;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::canonical_partition_digest_v1;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_types::CellBundleBindingV1;
use codex_hepta_types::CellBundleInheritanceV1;
use codex_hepta_types::CellBundleModeV1;
use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellChildPortBindingV1;
use codex_hepta_types::CellChildV1;
use codex_hepta_types::CellInFlightPolicyV1;
use codex_hepta_types::CellParentDispositionV1;
use codex_hepta_types::CellParentRetirementPlanV1;
use codex_hepta_types::CellPortCompatibilityV1;
use codex_hepta_types::CellResourceDeltaV1;
use codex_hepta_types::CellRouteModeV1;
use codex_hepta_types::CellSplitEvaluationBindingV1;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::CellStateSplitPlanV1 as SemanticStatePlan;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::CellStateTransformV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::super::*;

const Q: i64 = 1 << 24;
fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn g(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}
fn transform(kind: CellStateTransformKindV1, mapping: Digest32) -> CellStateTransformV1 {
    CellStateTransformV1 {
        kind,
        source_schema_digest: digest("source-schema"),
        target_schema_digest: digest("target-schema"),
        mapping_digest: mapping,
    }
}

fn contract() -> CellSplitV1 {
    let children = vec!["a", "b"]
        .into_iter()
        .enumerate()
        .map(|(_index, suffix)| CellChildV1 {
            child_cell_id: id(&format!("cell.{suffix}")),
            child_generation: g(8),
            child_scope_digest: digest(&format!("scope-{suffix}")),
            lineage_digest: digest(&format!("lineage-{suffix}")),
            child_definition_digest: digest(&format!("definition-{suffix}")),
            child_bundle_digest: digest(&format!("bundle-{suffix}")),
            dataset_partition_digest: digest(&format!("dataset-{suffix}")),
            task_objective_digest: digest(&format!("task-{suffix}")),
            route_predicate_digest: digest(&format!("predicate-{suffix}")),
            fallback_route_digest: digest(&format!("fallback-{suffix}")),
            route_mode: CellRouteModeV1::Exclusive,
        })
        .collect::<Vec<_>>();
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: digest("base"),
            organ_adapter_digest: digest("organ-adapter"),
            cell_adapter_digest: digest(&format!("cell-adapter-{index}")),
            head_digest: digest(&format!("head-{index}")),
            compatibility_digest: digest(&format!("compat-{index}")),
        })
        .collect();
    let ports = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: digest(&format!("input-{index}")),
            output_port_digest: digest(&format!("output-{index}")),
            termination_port_digest: digest(&format!("terminal-{index}")),
            compatibility_digest: digest(&format!("port-compat-{index}")),
        })
        .collect();
    let partitions = vec![vec![0, 2, 4, 6, 8], vec![1, 3, 5, 7, 9]];
    let value = CellSplitV1 {
        split_id: id("split.integration"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        parent_cell_id: id("cell.parent"),
        organ_id: id("organ.decision"),
        parent_scope_digest: digest("parent-scope"),
        predecessor_generation: g(7),
        successor_generation: g(8),
        parent_definition_digest: digest("parent-definition"),
        parent_bundle_digest: digest("parent-bundle"),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: CellBundleModeV1::CloneMutable,
            head_mode: CellBundleModeV1::CloneMutable,
            compatibility_digest: digest("global-bundle-compat"),
            children: bundles,
        },
        state: SemanticStatePlan {
            recurrent: transform(
                CellStateTransformKindV1::Partition,
                canonical_partition_digest_v1(b"temporal", &partitions),
            ),
            eligibility: transform(
                CellStateTransformKindV1::Partition,
                canonical_partition_digest_v1(b"activation", &partitions),
            ),
            optimizer: transform(CellStateTransformKindV1::Reset, Digest32::ZERO),
            cache_policy: CellCachePolicyV1::Revalidate,
            in_flight_policy: CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest("state-evidence"),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: digest("parent-input"),
            parent_output_port_digest: digest("parent-output"),
            circuit_route_digest: digest("cns-route"),
            abi_digest: digest("abi"),
            children: ports,
        },
        resources: CellResourceDeltaV1 {
            inference_latency_micros: 100,
            training_steps: 200,
            communication_bytes: 300,
            migration_bytes: 400,
            evaluation_steps: 500,
            resident_bytes: 600,
            checkpoint_bytes: 700,
        },
        retirement: CellParentRetirementPlanV1 {
            disposition: CellParentDispositionV1::Retire,
            drain_watermark_digest: digest("drain"),
            tombstone_digest: digest("tombstone"),
            deletion_lineage_digest: digest("deletion-lineage"),
            rollback_digest: digest("rollback"),
        },
        evaluation: CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline"),
            evaluation_id: id("evaluation"),
            evaluator_id: id("evaluator"),
            evaluation_receipt_digest: digest("eval-receipt"),
            retention_receipt_digest: digest("retention"),
            negative_transfer_receipt_digest: digest("negative-transfer"),
            cost_receipt_digest: digest("cost"),
        },
        rollback_predecessor_digest: digest("predecessor"),
        evidence_digest: digest("split-evidence"),
    };
    value.validate().expect("valid typed split contract");
    value
}

fn parent_checkpoint() -> codex_hepta_neuron::SparseCheckpoint {
    let configuration = SparseConfig {
        model_digest: digest("model"),
        normalization_digest: digest("normalization"),
        generation: g(7),
        width: 10,
        top_k: 2,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let input = SparseTick {
        scope_digest: digest("parent-scope"),
        objective_digest: digest("objective"),
        ndu_digest: digest("ndu"),
        body_digest: digest("body"),
        input_digest: digest("input"),
        sequence: 1,
        monotonic_micros: 100,
        drive_q24: vec![Q, Q / 2, Q / 4, 0, Q / 8, Q / 8, Q / 16, 0, 0, 0],
        prediction_q24: vec![0; 10],
    };
    // Production SparseConfig requires width >= 5 and Top-K <= width / 5.
    // Ten parent dimensions yield two five-dimensional runnable child states.
    // Match the real kernel invariant; do not weaken it for a small fixture.
    configuration.digest().expect("admitted parent mechanism");
    sparse_tick(&configuration, &input, None)
        .expect("parent state")
        .0
}

fn prepared() -> (CellStateMigrationV1, JournalAnchor) {
    let contract = contract();
    let checkpoint = parent_checkpoint();
    let anchor = JournalAnchor {
        sequence: checkpoint.sequence(),
        checkpoint_digest: checkpoint.digest(),
    };
    let plan = NeuronSplitPlan::from_contract(
        &contract,
        vec![vec![0, 2, 4, 6, 8], vec![1, 3, 5, 7, 9]],
        vec![vec![0, 2, 4, 6, 8], vec![1, 3, 5, 7, 9]],
    )
    .expect("typed projection plan");
    let migration = CellStateMigrationV1::begin(
        id("split.integration"),
        &contract,
        anchor,
        &checkpoint,
        &plan,
    )
    .expect("verified migration from parent");
    // Both children must remain valid candidates for the real Sparse
    // mechanism's minimum five-dimensional state; no parent index is lost.
    assert_eq!(migration.children().len(), 2);
    for child in migration.children() {
        assert_eq!(child.temporal_q24.len(), 5);
        assert_eq!(child.activation_q24.len(), 5);
        assert_eq!(child.eligibility_q24.len(), 5);
    }
    (migration, anchor)
}

fn execution_plan() -> CellSplitExecutionPlanV1 {
    CellSplitExecutionPlanV1 {
        split_id: "split.integration".into(),
        scope_digest: digest("parent-scope").to_string(),
        parent_generation: 7,
        child_generation: 8,
        parent_artifact_digest: sha256(b"real parent artifact"),
        child_artifact_digest: sha256(b"real child artifact"),
        ndu_snapshot_digest: "33".repeat(32),
        route_fence_digest: "44".repeat(32),
        owner_ids: [
            "artifact-cas-owner".into(),
            "migration-owner".into(),
            "cns-owner".into(),
            "supervisor-owner".into(),
        ],
    }
}

fn operation(plan: &CellSplitExecutionPlanV1) -> CellSplitExecutionIntentV1 {
    let plan_digest = sha256(&canonical_json(plan).expect("plan"));
    let predecessor = "55".repeat(32);
    let key = sha256(
        format!(
            "hepta.learning.cell-split.execution-owner.v1\0{plan_digest}\0{}\0{predecessor}",
            CellSplitExecutionStepV1::ChildStateMigration.index(),
        )
        .as_bytes(),
    );
    CellSplitExecutionIntentV1 {
        schema: "hepta.learning.cell-split.execution-owner.v1".into(),
        plan_digest,
        step: CellSplitExecutionStepV1::ChildStateMigration,
        owner_id: "migration-owner".into(),
        idempotency_key: key,
        previous_receipt_digest: predecessor,
    }
}

/// Fixture only: deployment must query the actual immutable CAS receipt,
/// signed NDU/Selector authority and parent journal witness, not these flags.
#[derive(Clone)]
struct ObservedAuthority {
    live: Arc<Mutex<JournalAnchor>>,
    cas_good: Arc<AtomicBool>,
    exact_cas_receipt: Arc<Mutex<String>>,
    final_use_good: Arc<AtomicBool>,
}

impl ObservedAuthority {
    fn new(anchor: JournalAnchor) -> Self {
        Self {
            live: Arc::new(Mutex::new(anchor)),
            cas_good: Arc::new(AtomicBool::new(true)),
            exact_cas_receipt: Arc::new(Mutex::new("55".repeat(32))),
            final_use_good: Arc::new(AtomicBool::new(true)),
        }
    }
}
impl CellSplitMigrationAuthorityPortV1 for ObservedAuthority {
    type Error = &'static str;
    fn current_parent_anchor(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
    ) -> Result<JournalAnchor, Self::Error> {
        Ok(*self.live.lock().expect("anchor"))
    }
    fn verify_committed_artifact(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
        previous: &str,
    ) -> Result<(), Self::Error> {
        let pinned = self.exact_cas_receipt.lock().expect("pinned CAS receipt");
        if self.cas_good.load(Ordering::Acquire) && previous == pinned.as_str() {
            Ok(())
        } else {
            Err("CAS predecessor no longer committed")
        }
    }
    fn verify_final_use(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
        _intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        if self.final_use_good.load(Ordering::Acquire) {
            Ok(())
        } else {
            Err("final use revoked")
        }
    }
}

fn private_root() -> tempfile::TempDir {
    let root = tempfile::tempdir().expect("root");
    use std::os::unix::fs::PermissionsExt as _;
    fs::set_permissions(root.path(), fs::Permissions::from_mode(0o700)).expect("private root");
    root
}

fn owner(
    root: &std::path::Path,
    migration: CellStateMigrationV1,
    auth: ObservedAuthority,
) -> CellSplitChildStateCasOwnerV1<ObservedAuthority> {
    CellSplitChildStateCasOwnerV1::open(root, execution_plan(), migration, auth)
        .expect("durable owner")
}

fn owner_try_reopen(
    root: &std::path::Path,
    migration: CellStateMigrationV1,
    auth: ObservedAuthority,
) -> Result<CellSplitChildStateCasOwnerV1<ObservedAuthority>, CellSplitChildStateCasErrorV1> {
    CellSplitChildStateCasOwnerV1::open(root, execution_plan(), migration, auth)
}
