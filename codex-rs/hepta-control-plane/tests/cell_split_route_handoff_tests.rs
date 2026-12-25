// This integration target links the production library, where cfg(test) is false.
use codex_hepta_control_plane::*;
use pretty_assertions::assert_eq;

use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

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
use codex_hepta_types::CellStateSplitPlanV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::CellStateTransformV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use codex_hepta_control_plane::BodyGraphBindingV1;
use codex_hepta_control_plane::CnsHierarchyV1;
use codex_hepta_control_plane::CnsOrganHostV1;
use codex_hepta_control_plane::CompiledOrganAdmissionV2;
use codex_hepta_control_plane::CompiledOrganDriverV1;
use codex_hepta_control_plane::CompiledOrganHandlerV2;
use codex_hepta_control_plane::DataflowTiming;
use codex_hepta_control_plane::FailureDomainV1;
use codex_hepta_control_plane::FallbackTerminal;
use codex_hepta_control_plane::InputPort;
use codex_hepta_control_plane::NativeHandoffProtocolAdmissionV1;
use codex_hepta_control_plane::NativeHandoffProtocolRegistryV1;
use codex_hepta_control_plane::OrganEdge;
use codex_hepta_control_plane::OrganHandlerFaultV1;
use codex_hepta_control_plane::OrganManifestBindingV1;
use codex_hepta_control_plane::OrganNodeV1;
use codex_hepta_control_plane::OrganRole;
use codex_hepta_control_plane::OrganSystemV1;
use codex_hepta_control_plane::OutputPort;
use codex_hepta_control_plane::RuntimeLinkV1;
use codex_hepta_control_plane::TrustedReadOnlyOrganV1;
use codex_hepta_control_plane::admit_compiled_body_graph_v2;
use codex_hepta_control_plane::cns_child_port_compatibility_digest_v1;
use codex_hepta_control_plane::cns_circuit_route_digest_v1;
use codex_hepta_control_plane::cns_organ_abi_set_digest_v1;
use codex_hepta_control_plane::cns_organ_input_port_digest_v1;
use codex_hepta_control_plane::cns_organ_termination_port_digest_v1;
use codex_hepta_control_plane::cns_route_port_binding_digest_v1;
use codex_hepta_control_plane::compiled_body_graph_digest_v2;
use codex_hepta_control_plane::encode_compiled_body_graph_v2;

type TestResult<T = ()> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Debug, Default)]
struct Calls {
    starts: AtomicUsize,
    stops: AtomicUsize,
    handles: AtomicUsize,
}

fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value)?)
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Debug)]
struct Driver {
    id: StableId,
    calls: Arc<Calls>,
}

impl TrustedReadOnlyOrganV1 for Driver {
    fn id(&self) -> &StableId {
        &self.id
    }

    fn start(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.calls.starts.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(())
    }

    fn handle(
        &mut self,
        _input_port: usize,
        payload: &[u8],
    ) -> Result<Vec<u8>, OrganHandlerFaultV1> {
        self.calls.handles.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(payload.to_vec())
    }

    fn stop(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.calls.stops.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(())
    }
}

fn host(
    generation: u64,
    children: &[(&str, &str)],
    calls: &Arc<Calls>,
) -> TestResult<CnsOrganHostV1> {
    let generation = Generation::new(generation)?;
    let process_id = id("test.process")?;
    let host_id = id("test.host")?;
    let cns_id = id("test.cns")?;
    let system_id = id("system")?;
    let mut names = Vec::new();
    let mut organs = Vec::new();
    let mut initialization = Vec::new();
    let mut runtime = Vec::new();
    if children.is_empty() {
        names.extend(["parent", "sink"]);
        organs.push(node("parent", vec![], vec!["bus"])?);
        organs.push(node("sink", vec!["bus"], vec![])?);
        initialization.push(OrganEdge { from: 0, to: 1 });
        runtime.push(RuntimeLinkV1 {
            output: OutputPort { organ: 0, port: 0 },
            input: InputPort { organ: 1, port: 0 },
            timing: DataflowTiming::Buffered,
        });
    } else {
        for (index, (child, sink)) in children.iter().enumerate() {
            names.push(*child);
            names.push(*sink);
            let child_index = index * 2;
            organs.push(node(child, vec![], vec![&format!("bus.{index}")])?);
            organs.push(node(sink, vec![&format!("bus.{index}")], vec![])?);
            initialization.push(OrganEdge {
                from: child_index,
                to: child_index + 1,
            });
            runtime.push(RuntimeLinkV1 {
                output: OutputPort {
                    organ: child_index,
                    port: 0,
                },
                input: InputPort {
                    organ: child_index + 1,
                    port: 0,
                },
                timing: DataflowTiming::Buffered,
            });
        }
    }
    let graph = codex_hepta_control_plane::OrganGraphsV1 {
        generation,
        organs,
        initialization: initialization.clone(),
        runtime,
        feedback: vec![],
        fallback: vec![],
        failure_domains: (0..names.len())
            .map(|organ| FailureDomainV1 {
                organ,
                process: process_id.clone(),
                host: host_id.clone(),
            })
            .collect(),
    };
    let body = BodyGraphBindingV1 {
        generation,
        organ_manifests: graph
            .organs
            .iter()
            .map(|organ| OrganManifestBindingV1 {
                organ_id: organ.id.clone(),
                manifest_digest: digest(organ.id.as_str()),
                organ_class: organ.role,
                input_ports: organ.inputs.clone(),
                output_ports: organ.outputs.clone(),
            })
            .collect(),
        dependency_edges: initialization,
        fallback_edges: graph.fallback.clone(),
        topological_order: graph
            .validate()
            .map_err(|error| format!("{error:?}"))?
            .initialization_order,
        snapshot_digest: digest("snapshot"),
    };
    let bindings: Vec<_> = names
        .iter()
        .map(|name| {
            Ok(codex_hepta_control_plane::OrganDriverBindingV1 {
                organ: id(name)?,
                driver: id(&format!("driver.{name}"))?,
                implementation_digest: digest(&format!("implementation:{name}")),
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    let catalog = bindings
        .iter()
        .map(|binding| CompiledOrganDriverV1 {
            binding: binding.clone(),
            compiled: CompiledOrganHandlerV2 {
                manifest_digest: digest(binding.organ.as_str()),
                handler: Box::new(Driver {
                    id: binding.organ.clone(),
                    calls: Arc::clone(calls),
                }),
            },
        })
        .collect();
    let bytes = encode_compiled_body_graph_v2(&body, &graph)?;
    let graph_digest = compiled_body_graph_digest_v2(&bytes)?;
    let hierarchy = CnsHierarchyV1 {
        cns: cns_id.clone(),
        generation,
        body_graph_digest: graph_digest,
        systems: vec![OrganSystemV1 {
            id: system_id.clone(),
            organs: names
                .iter()
                .map(|name| id(name))
                .collect::<TestResult<Vec<_>>>()?,
        }],
        drivers: bindings,
    };
    let admission = CompiledOrganAdmissionV2 {
        expected_digest: graph_digest,
        generation,
        process: process_id.clone(),
        host: host_id.clone(),
    };
    let (verified, _) = admit_compiled_body_graph_v2(
        &bytes,
        &admission,
        &NativeHandoffProtocolAdmissionV1::canonical()?,
        &NativeHandoffProtocolRegistryV1::canonical()?,
    )?;
    Ok(verified.into_hierarchical_host(hierarchy, catalog)?)
}

fn node(id_value: &str, inputs: Vec<&str>, outputs: Vec<&str>) -> TestResult<OrganNodeV1> {
    Ok(OrganNodeV1 {
        id: id(id_value)?,
        owner: id("owner")?,
        role: OrganRole::Other,
        inputs: inputs.into_iter().map(id).collect::<TestResult<Vec<_>>>()?,
        outputs: outputs
            .into_iter()
            .map(id)
            .collect::<TestResult<Vec<_>>>()?,
        effect_scope: BTreeSet::new(),
        terminal: FallbackTerminal::SafeState(digest("safe")),
    })
}

fn split(
    parent_host: &CnsOrganHostV1,
    parent_route: &CnsRouteV1,
    child_host: &CnsOrganHostV1,
    child_routes: &[CnsRouteV1],
) -> TestResult<CellSplitV1> {
    let parent_port_digest = cns_route_port_binding_digest_v1(parent_host, parent_route)?;
    let parent_input_digest =
        cns_organ_input_port_digest_v1(parent_host, &parent_route.source.organ)?;
    let child_ids = child_routes
        .iter()
        .map(|route| route.source.organ.clone())
        .collect::<Vec<_>>();
    let abi_digest = cns_organ_abi_set_digest_v1(child_host, &child_ids)?;
    let circuit_route_digest = cns_circuit_route_digest_v1(child_host, child_routes)?;
    let parent_generation = parent_route.generation;
    let successor_generation = Generation::new(parent_generation.get() + 1)?;
    let children = child_routes
        .iter()
        .map(|route| {
            let child = route.source.organ.clone();
            CellChildV1 {
                child_cell_id: child.clone(),
                child_generation: successor_generation,
                child_scope_digest: digest(&format!("scope:{child}")),
                lineage_digest: digest(&format!("lineage:{child}")),
                child_definition_digest: digest(&format!("definition:{child}")),
                child_bundle_digest: digest(&format!("bundle:{child}")),
                dataset_partition_digest: digest(&format!("dataset:{child}")),
                task_objective_digest: digest(&format!("objective:{child}")),
                route_predicate_digest: digest(&format!("predicate:{child}")),
                fallback_route_digest: digest(&format!("fallback:{child}")),
                route_mode: CellRouteModeV1::Exclusive,
            }
        })
        .collect::<Vec<_>>();
    let bindings = children
        .iter()
        .map(|child| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: digest("base"),
            organ_adapter_digest: digest("organ-adapter"),
            cell_adapter_digest: digest("cell-adapter"),
            head_digest: digest("head"),
            compatibility_digest: digest("bundle-compatibility"),
        })
        .collect();
    let ports = children
        .iter()
        .zip(child_routes)
        .map(|(child, route)| {
            Ok(CellChildPortBindingV1 {
                child_cell_id: child.child_cell_id.clone(),
                input_port_digest: cns_organ_input_port_digest_v1(
                    child_host,
                    &child.child_cell_id,
                )?,
                output_port_digest: cns_route_port_binding_digest_v1(child_host, route)?,
                termination_port_digest: cns_organ_termination_port_digest_v1(
                    child_host,
                    &child.child_cell_id,
                )?,
                compatibility_digest: cns_child_port_compatibility_digest_v1(child_host, route)?,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    Ok(CellSplitV1 {
        split_id: id("split-1")?,
        proposer_id: id("proposer")?,
        evaluator_id: id("evaluator")?,
        parent_cell_id: id("parent-cell")?,
        organ_id: parent_route.source.organ.clone(),
        parent_scope_digest: digest("parent-scope"),
        predecessor_generation: parent_generation,
        successor_generation,
        parent_definition_digest: digest("parent-definition"),
        parent_bundle_digest: digest("parent-bundle"),
        children,
        inheritance: CellBundleInheritanceV1 {
            base_mode: CellBundleModeV1::SharedImmutable,
            organ_adapter_mode: CellBundleModeV1::CloneMutable,
            cell_adapter_mode: CellBundleModeV1::Reset,
            head_mode: CellBundleModeV1::Distill,
            compatibility_digest: digest("bundle-compatibility"),
            children: bindings,
        },
        state: CellStateSplitPlanV1 {
            recurrent: CellStateTransformV1 {
                kind: CellStateTransformKindV1::Partition,
                source_schema_digest: digest("recurrent-source"),
                target_schema_digest: digest("recurrent-target"),
                mapping_digest: digest("recurrent-mapping"),
            },
            eligibility: CellStateTransformV1 {
                kind: CellStateTransformKindV1::Partition,
                source_schema_digest: digest("eligibility-source"),
                target_schema_digest: digest("eligibility-target"),
                mapping_digest: digest("eligibility-mapping"),
            },
            optimizer: CellStateTransformV1 {
                kind: CellStateTransformKindV1::Reset,
                source_schema_digest: digest("optimizer-source"),
                target_schema_digest: digest("optimizer-target"),
                mapping_digest: Digest32::ZERO,
            },
            cache_policy: CellCachePolicyV1::Drop,
            in_flight_policy: CellInFlightPolicyV1::Drain,
            state_evidence_digest: digest("state-evidence"),
        },
        ports: CellPortCompatibilityV1 {
            parent_input_port_digest: parent_input_digest,
            parent_output_port_digest: parent_port_digest,
            circuit_route_digest,
            abi_digest,
            children: ports,
        },
        resources: CellResourceDeltaV1 {
            inference_latency_micros: 1,
            training_steps: 1,
            communication_bytes: 1,
            migration_bytes: 1,
            evaluation_steps: 1,
            resident_bytes: 1,
            checkpoint_bytes: 1,
        },
        retirement: CellParentRetirementPlanV1 {
            disposition: CellParentDispositionV1::Retire,
            drain_watermark_digest: digest("drain"),
            tombstone_digest: digest("tombstone"),
            deletion_lineage_digest: digest("deletion"),
            rollback_digest: digest("rollback"),
        },
        evaluation: CellSplitEvaluationBindingV1 {
            no_change_baseline_id: id("baseline")?,
            evaluation_id: id("evaluation")?,
            evaluator_id: id("evaluator")?,
            evaluation_receipt_digest: digest("evaluation-receipt"),
            retention_receipt_digest: digest("retention-receipt"),
            negative_transfer_receipt_digest: digest("negative-transfer"),
            cost_receipt_digest: digest("cost"),
        },
        rollback_predecessor_digest: digest("rollback-predecessor"),
        evidence_digest: digest("evidence"),
    })
}

struct Fixture {
    controller: CellSplitRouteControllerV1,
    successor: CnsOrganHostV1,
    child_routes: Vec<CnsRouteV1>,
    calls: Arc<Calls>,
}

fn fixture() -> TestResult<Fixture> {
    let calls = Arc::new(Calls::default());
    let predecessor = host(/*generation*/ 1, &[], &calls)?;
    let parent_route = predecessor.route(&id("system")?, &id("parent")?, /*output_port*/ 0)?;
    let successor = host(
        /*generation*/ 2,
        &[("child-a", "sink-a"), ("child-b", "sink-b")],
        &calls,
    )?;
    let child_routes = vec![
        successor.route(&id("system")?, &id("child-a")?, /*output_port*/ 0)?,
        successor.route(&id("system")?, &id("child-b")?, /*output_port*/ 0)?,
    ];
    let plan = split(&predecessor, &parent_route, &successor, &child_routes)?;
    let mut controller = CellSplitRouteControllerV1::new(predecessor, plan, parent_route)?;
    controller.start_all()?;
    calls.starts.store(/*val*/ 0, Ordering::SeqCst);
    Ok(Fixture {
        controller,
        successor,
        child_routes,
        calls,
    })
}

fn assert_parent_unchanged(
    controller: &CellSplitRouteControllerV1,
    calls: &Calls,
) -> TestResult<()> {
    assert_eq!(controller.generation(), Generation::new(/*value*/ 1)?);
    assert_eq!(controller.phase(), CellSplitRoutePhaseV1::ParentActive);
    assert!(controller.route_fence_receipt().is_none());
    assert!(controller.child_route(&id("child-a")?).is_none());
    assert!(controller.child_route(&id("child-b")?).is_none());
    assert_eq!(controller.cns_latency_observations().observations, 0);
    assert_eq!(controller.cns_latency_observations().failures, 0);
    assert_eq!(calls.starts.load(Ordering::SeqCst), 0);
    assert_eq!(calls.stops.load(Ordering::SeqCst), 0);
    assert_eq!(calls.handles.load(Ordering::SeqCst), 0);
    Ok(())
}

#[test]
fn production_reference_cutover_requires_control_handoff_before_host_mutation() -> TestResult<()> {
    let Fixture {
        mut controller,
        successor,
        child_routes,
        calls,
    } = fixture()?;
    assert_eq!(
        controller.activate_children(Generation::new(/*value*/ 1)?, successor, child_routes,),
        Err(CellSplitRouteErrorV1::ControlHandoffRequired),
    );
    assert_parent_unchanged(&controller, &calls)?;
    Ok(())
}

#[derive(Default)]
struct UnexpectedMigration {
    calls: usize,
}

impl OrganStateMigrationV1 for UnexpectedMigration {
    fn snapshot(&mut self, _predecessor: Generation) -> Result<Vec<u8>, OrganMigrationError> {
        self.calls += 1;
        Err(OrganMigrationError::Rejected)
    }

    fn migrate(
        &mut self,
        _snapshot: &[u8],
        _predecessor: Generation,
        _candidate: Generation,
    ) -> Result<(), OrganMigrationError> {
        self.calls += 1;
        Err(OrganMigrationError::Rejected)
    }

    fn rollback(
        &mut self,
        _snapshot: &[u8],
        _predecessor: Generation,
        _candidate: Generation,
    ) -> Result<(), OrganMigrationError> {
        self.calls += 1;
        Err(OrganMigrationError::Rejected)
    }
}

#[test]
fn production_reference_migration_requires_control_handoff_before_callbacks() -> TestResult<()> {
    let Fixture {
        mut controller,
        successor,
        child_routes,
        calls,
    } = fixture()?;
    let mut migration = UnexpectedMigration::default();
    assert_eq!(
        controller.activate_children_with_migration(
            Generation::new(/*value*/ 1)?,
            successor,
            child_routes,
            &mut migration,
        ),
        Err(CellSplitRouteErrorV1::ControlHandoffRequired),
    );
    assert_eq!(migration.calls, 0);
    assert_parent_unchanged(&controller, &calls)?;
    Ok(())
}
