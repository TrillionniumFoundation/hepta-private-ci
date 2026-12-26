use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid test id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn transform(seed: u8, kind: CellStateTransformKindV1) -> CellStateTransformV1 {
    CellStateTransformV1 {
        kind,
        source_schema_digest: digest(seed),
        target_schema_digest: digest(seed + 1),
        mapping_digest: match kind {
            CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                digest(seed + 2)
            }
            CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => Digest32::ZERO,
        },
    }
}

pub(super) fn split() -> CellSplitV1 {
    let children = vec![
        CellChildV1 {
            child_cell_id: id("cell.a"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 10),
            lineage_digest: digest(/*seed*/ 17),
            child_definition_digest: digest(/*seed*/ 11),
            child_bundle_digest: digest(/*seed*/ 12),
            dataset_partition_digest: digest(/*seed*/ 13),
            task_objective_digest: digest(/*seed*/ 14),
            route_predicate_digest: digest(/*seed*/ 15),
            fallback_route_digest: digest(/*seed*/ 16),
            route_mode: CellRouteModeV1::Exclusive,
        },
        CellChildV1 {
            child_cell_id: id("cell.b"),
            child_generation: Generation::new(/*value*/ 8).expect("generation"),
            child_scope_digest: digest(/*seed*/ 20),
            lineage_digest: digest(/*seed*/ 27),
            child_definition_digest: digest(/*seed*/ 21),
            child_bundle_digest: digest(/*seed*/ 22),
            dataset_partition_digest: digest(/*seed*/ 23),
            task_objective_digest: digest(/*seed*/ 24),
            route_predicate_digest: digest(/*seed*/ 25),
            fallback_route_digest: digest(/*seed*/ 26),
            route_mode: CellRouteModeV1::Exclusive,
        },
    ];
    let bundles = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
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
        .map(|(index, child)| CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: digest(80 + index as u8),
            output_port_digest: digest(90 + index as u8),
            termination_port_digest: digest(100 + index as u8),
            compatibility_digest: digest(110 + index as u8),
        })
        .collect();
    CellSplitV1 {
        split_id: id("split.1"),
        proposer_id: id("proposer"),
        evaluator_id: id("evaluator"),
        parent_cell_id: id("cell.parent"),
        organ_id: id("organ.retrieval"),
        parent_scope_digest: digest(/*seed*/ 1),
        predecessor_generation: Generation::new(/*value*/ 7).expect("generation"),
        successor_generation: Generation::new(/*value*/ 8).expect("generation"),
        parent_definition_digest: digest(/*seed*/ 2),
        parent_bundle_digest: digest(/*seed*/ 3),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::SharedImmutable,
            cell_adapter_mode: CellBundleModeV1::CloneMutable,
            head_mode: CellBundleModeV1::CloneMutable,
            compatibility_digest: digest(/*seed*/ 4),
            children: bundles,
        },
        state: CellStateSplitPlanV1 {
            recurrent: transform(/*seed*/ 120, CellStateTransformKindV1::Partition),
            eligibility: transform(/*seed*/ 123, CellStateTransformKindV1::Partition),
            optimizer: transform(/*seed*/ 126, CellStateTransformKindV1::Reset),
            cache_policy: CellCachePolicyV1::Revalidate,
            in_flight_policy: CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest(/*seed*/ 129),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: digest(/*seed*/ 130),
            parent_output_port_digest: digest(/*seed*/ 131),
            circuit_route_digest: digest(/*seed*/ 132),
            abi_digest: digest(/*seed*/ 133),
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
            drain_watermark_digest: digest(/*seed*/ 134),
            tombstone_digest: digest(/*seed*/ 135),
            deletion_lineage_digest: digest(/*seed*/ 136),
            rollback_digest: digest(/*seed*/ 137),
        },
        evaluation: CellSplitEvaluationBindingV1 {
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

#[test]
fn complete_split_validates_and_has_stable_digest() {
    let value = split();
    value.validate().expect("valid split");
    assert_eq!(value.content_digest(), value.content_digest());
}

#[test]
fn split_requires_two_children_and_exact_successor() {
    let mut value = split();
    value.children.pop();
    value.inheritance.children.pop();
    value.ports.children.pop();
    assert_eq!(value.validate(), Err(CellSplitContractErrorV1::ChildCount));

    let mut value = split();
    value.successor_generation = Generation::new(/*value*/ 9).expect("generation");
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::GenerationNotExactSuccessor)
    );
}

#[test]
fn split_rejects_unbound_state_mapping_and_overlapping_routes() {
    let mut value = split();
    value.state.recurrent.mapping_digest = Digest32::ZERO;
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::EmptyDigest("recurrent state"))
    );

    let mut value = split();
    value.children[1].route_predicate_digest = value.children[0].route_predicate_digest;
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::InvalidRoutePartition)
    );
}

#[test]
fn child_generation_and_lineage_are_required() {
    let mut value = split();
    value.children[0].child_generation = Generation::new(/*value*/ 9).expect("generation");
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::ChildGenerationMismatch)
    );

    let mut value = split();
    value.children[0].lineage_digest = Digest32::ZERO;
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::EmptyDigest("child lineage"))
    );
}

#[test]
fn evaluation_subject_excludes_final_receipts() {
    let value = split();
    let subject = value.evaluation_subject_digest().expect("subject digest");
    let content = value.content_digest().expect("content digest");
    assert_ne!(subject, content);

    let mut changed = value;
    changed.evaluation.evaluation_receipt_digest = digest(/*seed*/ 201);
    changed.evaluation.retention_receipt_digest = digest(/*seed*/ 202);
    changed.evaluation.negative_transfer_receipt_digest = digest(/*seed*/ 203);
    changed.evaluation.cost_receipt_digest = digest(/*seed*/ 204);
    assert_eq!(
        subject,
        changed.evaluation_subject_digest().expect("subject digest")
    );
    assert_ne!(content, changed.content_digest().expect("content digest"));
}

#[test]
fn split_digest_binds_child_bundle_and_route_semantics() {
    let value = split();
    let original = value.content_digest().expect("digest");
    let mut changed = value;
    changed.children[0].child_bundle_digest = digest(/*seed*/ 200);
    assert_ne!(original, changed.content_digest().expect("digest"));
}

#[test]
fn proposer_and_evaluator_must_be_distinct() {
    let mut value = split();
    value.evaluator_id = value.proposer_id.clone();
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::EvaluatorEqualsProposer)
    );
}

#[test]
fn shared_components_must_have_one_digest_and_partitions_must_be_unique() {
    let mut value = split();
    value.inheritance.children[1].base_digest = digest(/*seed*/ 201);
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch("base"))
    );

    let mut value = split();
    value.children[1].dataset_partition_digest = value.children[0].dataset_partition_digest;
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InvalidRoutePartition)
    );
}

#[test]
fn shared_cell_adapter_and_head_validate_when_siblings_match() {
    let mut value = split();
    value.inheritance.cell_adapter_mode = CellBundleModeV1::SharedImmutable;
    value.inheritance.head_mode = CellBundleModeV1::SharedImmutable;
    value.inheritance.children[1].cell_adapter_digest =
        value.inheritance.children[0].cell_adapter_digest;
    value.inheritance.children[1].head_digest = value.inheritance.children[0].head_digest;

    value.validate_plan().expect("valid shared plan");
    value.validate().expect("valid shared split");
}

#[test]
fn shared_cell_adapter_requires_one_child_digest() {
    let mut value = split();
    value.inheritance.cell_adapter_mode = CellBundleModeV1::SharedImmutable;

    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch(
            "cell adapter"
        ))
    );
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch(
            "cell adapter"
        ))
    );
}

#[test]
fn shared_head_requires_one_child_digest() {
    let mut value = split();
    value.inheritance.head_mode = CellBundleModeV1::SharedImmutable;

    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch("head"))
    );
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch("head"))
    );
}

#[test]
fn shared_organ_adapter_requires_one_child_digest() {
    let mut value = split();
    value.inheritance.children[1].organ_adapter_digest = digest(/*seed*/ 41);

    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch(
            "organ adapter"
        ))
    );
    assert_eq!(
        value.validate(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch(
            "organ adapter"
        ))
    );
}

#[test]
fn non_shared_cell_adapter_and_head_keep_distinct_digests() {
    for mode in [
        CellBundleModeV1::CloneMutable,
        CellBundleModeV1::Reset,
        CellBundleModeV1::Distill,
    ] {
        let mut value = split();
        value.inheritance.cell_adapter_mode = mode;
        value.inheritance.head_mode = mode;
        assert_ne!(
            value.inheritance.children[0].cell_adapter_digest,
            value.inheritance.children[1].cell_adapter_digest
        );
        assert_ne!(
            value.inheritance.children[0].head_digest,
            value.inheritance.children[1].head_digest
        );
        value.validate_plan().expect("valid non-shared plan");
        value.validate().expect("valid non-shared split");
    }
}

#[test]
fn typed_split_binds_to_generic_runtime_delta() {
    let value = split();
    let deltas = value
        .runtime_topology_deltas(
            id("organ.module"),
            digest(/*seed*/ 150),
            digest(/*seed*/ 151),
        )
        .expect("runtime deltas");
    assert_eq!(deltas.len(), 3);
    assert_eq!(deltas[0].operation, RuntimeTopologyOperationV1::Split);
    assert_eq!(
        deltas[0].related_module_ids,
        vec![id("cell.a"), id("cell.b")]
    );
    assert_eq!(
        deltas[0].evidence_digest,
        value.content_digest().expect("digest")
    );
    assert!(
        deltas[1..]
            .iter()
            .all(|delta| delta.operation == RuntimeTopologyOperationV1::Add)
    );

    let candidate = value
        .runtime_topology_candidate(
            digest(/*seed*/ 152),
            id("candidate.cell-split"),
            id("organ.module"),
            digest(/*seed*/ 150),
            digest(/*seed*/ 151),
        )
        .expect("runtime candidate");
    candidate.validate().expect("validated runtime candidate");
}

#[test]
fn copy_transform_requires_matching_schema_and_no_mapping() {
    let mut value = split();
    value.state.recurrent = transform(/*seed*/ 120, CellStateTransformKindV1::Copy);
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::StateSchemaMismatch(
            "recurrent state"
        ))
    );
    value.state.recurrent.target_schema_digest = value.state.recurrent.source_schema_digest;
    value.validate_plan().expect("same-schema copy");
    value.state.recurrent.mapping_digest = digest(/*seed*/ 200);
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::UnexpectedTransformDigest(
            "recurrent state"
        ))
    );
}

#[test]
fn shared_cell_adapters_require_one_digest() {
    let mut value = split();
    value.validate_plan().expect("distinct mutable adapters");
    value.inheritance.cell_adapter_mode = CellBundleModeV1::SharedImmutable;
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch(
            "cell adapter"
        ))
    );
    value.inheritance.children[1].cell_adapter_digest =
        value.inheritance.children[0].cell_adapter_digest;
    value.validate_plan().expect("shared adapter identity");
}

#[test]
fn shared_heads_require_one_digest() {
    let mut value = split();
    value.validate_plan().expect("distinct mutable heads");
    value.inheritance.head_mode = CellBundleModeV1::SharedImmutable;
    assert_eq!(
        value.validate_plan(),
        Err(CellSplitContractErrorV1::InheritanceModeMismatch("head"))
    );
    value.inheritance.children[1].head_digest = value.inheritance.children[0].head_digest;
    value.validate_plan().expect("shared head identity");
}
