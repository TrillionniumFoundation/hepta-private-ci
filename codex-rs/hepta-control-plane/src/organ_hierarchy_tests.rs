use super::*;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_types::AuthorityPosture;

use crate::BodyGraphBindingV1;
use crate::CompiledOrganAdmissionV2;
use crate::DataflowTiming;
use crate::FailureDomainV1;
use crate::FallbackTerminal;
use crate::InputPort;
use crate::MAX_ORGAN_MESSAGE_BYTES;
use crate::NativeHandoffProtocolAdmissionV1;
use crate::NativeHandoffProtocolRegistryV1;
use crate::OrganEdge;
use crate::OrganFaultRecordV1;
use crate::OrganHandlerFaultV1;
use crate::OrganManifestBindingV1;
use crate::OrganNodeV1;
use crate::OrganRole;
use crate::OutputPort;
use crate::RuntimeLinkV1;
use crate::TrustedReadOnlyOrganV1;
use crate::admit_compiled_body_graph_v2;
use crate::compiled_body_graph_digest_v2;
use crate::encode_compiled_body_graph_v2;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid test identity")
}

#[derive(Debug)]
struct Driver {
    id: StableId,
    events: Arc<Mutex<Vec<String>>>,
    marker: u8,
    fail: bool,
}

impl TrustedReadOnlyOrganV1 for Driver {
    fn id(&self) -> &StableId {
        &self.id
    }

    fn start(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.events
            .lock()
            .unwrap()
            .push(format!("start:{}", self.id));
        Ok(())
    }

    fn handle(&mut self, port: usize, payload: &[u8]) -> Result<Vec<u8>, OrganHandlerFaultV1> {
        self.events
            .lock()
            .unwrap()
            .push(format!("handle:{}", self.id));
        if self.fail || port != 0 {
            return Err(OrganHandlerFaultV1::new(id("driver.failed")));
        }
        let mut output = vec![self.marker];
        output.extend_from_slice(payload);
        Ok(output)
    }

    fn stop(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.events
            .lock()
            .unwrap()
            .push(format!("stop:{}", self.id));
        Ok(())
    }
}

struct Fixture {
    body: BodyGraphBindingV1,
    graph: OrganGraphsV1,
    hierarchy: CnsHierarchyV1,
    catalog: Vec<CompiledOrganDriverV1>,
    events: Arc<Mutex<Vec<String>>>,
}

impl Fixture {
    fn host(self) -> Result<CnsOrganHostV1, CnsHierarchyError> {
        let bytes = encode_compiled_body_graph_v2(&self.body, &self.graph)
            .map_err(CnsHierarchyError::Wire)?;
        let admission = CompiledOrganAdmissionV2 {
            expected_digest: compiled_body_graph_digest_v2(&bytes)
                .map_err(CnsHierarchyError::Wire)?,
            generation: self.graph.generation,
            process: id("test.process"),
            host: id("test.host"),
        };
        let (verified, _) = admit_compiled_body_graph_v2(
            &bytes,
            &admission,
            &NativeHandoffProtocolAdmissionV1::canonical().unwrap(),
            &NativeHandoffProtocolRegistryV1::canonical().unwrap(),
        )
        .map_err(CnsHierarchyError::Wire)?;
        verified.into_hierarchical_host(self.hierarchy, self.catalog)
    }

    fn rebind_graph(&mut self) {
        self.body.generation = self.graph.generation;
        self.hierarchy.generation = self.graph.generation;
        self.hierarchy.body_graph_digest = compiled_body_graph_digest_v2(
            &encode_compiled_body_graph_v2(&self.body, &self.graph).unwrap(),
        )
        .unwrap();
    }
}

fn fixture() -> Fixture {
    let generation = Generation::new(/*value*/ 7).unwrap();
    let names = ["ingress", "status", "health"];
    let graph = OrganGraphsV1 {
        generation,
        organs: names
            .iter()
            .enumerate()
            .map(|(index, name)| OrganNodeV1 {
                id: id(name),
                owner: id("test.owner"),
                role: OrganRole::Other,
                inputs: if index == 0 {
                    vec![]
                } else {
                    vec![id("status.v1")]
                },
                outputs: if index == 0 {
                    vec![id("status.v1")]
                } else {
                    vec![]
                },
                effect_scope: BTreeSet::new(),
                terminal: FallbackTerminal::SafeState(Digest32::of_bytes(b"unavailable")),
            })
            .collect(),
        initialization: vec![OrganEdge { from: 0, to: 1 }, OrganEdge { from: 0, to: 2 }],
        runtime: (1..3)
            .map(|organ| RuntimeLinkV1 {
                output: OutputPort { organ: 0, port: 0 },
                input: InputPort { organ, port: 0 },
                timing: DataflowTiming::Buffered,
            })
            .collect(),
        feedback: vec![],
        fallback: vec![],
        failure_domains: (0..3)
            .map(|organ| FailureDomainV1 {
                organ,
                process: id("test.process"),
                host: id("test.host"),
            })
            .collect(),
    };
    let body = BodyGraphBindingV1 {
        generation,
        organ_manifests: graph
            .organs
            .iter()
            .map(|node| OrganManifestBindingV1 {
                organ_id: node.id.clone(),
                manifest_digest: Digest32::of_bytes(node.id.as_str().as_bytes()),
                organ_class: node.role,
                input_ports: node.inputs.clone(),
                output_ports: node.outputs.clone(),
            })
            .collect(),
        dependency_edges: graph.initialization.clone(),
        fallback_edges: graph.fallback.clone(),
        topological_order: graph.validate().unwrap().initialization_order,
        snapshot_digest: Digest32::of_bytes(b"test.body.provenance"),
    };
    let bindings: Vec<_> = names
        .iter()
        .map(|name| OrganDriverBindingV1 {
            organ: id(name),
            driver: id(&format!("driver.{name}")),
            implementation_digest: Digest32::of_bytes(format!("implementation:{name}").as_bytes()),
        })
        .collect();
    let events = Arc::new(Mutex::new(Vec::new()));
    let catalog = bindings
        .iter()
        .enumerate()
        .map(|(index, binding)| CompiledOrganDriverV1 {
            binding: binding.clone(),
            compiled: CompiledOrganHandlerV2 {
                manifest_digest: body.organ_manifests[index].manifest_digest,
                handler: Box::new(Driver {
                    id: binding.organ.clone(),
                    events: Arc::clone(&events),
                    marker: index as u8,
                    fail: false,
                }),
            },
        })
        .collect();
    let hierarchy = CnsHierarchyV1 {
        cns: id("test.cns"),
        generation,
        body_graph_digest: compiled_body_graph_digest_v2(
            &encode_compiled_body_graph_v2(&body, &graph).unwrap(),
        )
        .unwrap(),
        systems: vec![
            OrganSystemV1 {
                id: id("control"),
                organs: vec![id("ingress")],
            },
            OrganSystemV1 {
                id: id("observation"),
                organs: vec![id("status"), id("health")],
            },
        ],
        drivers: bindings,
    };
    Fixture {
        body,
        graph,
        hierarchy,
        catalog,
        events,
    }
}

fn route(host: &CnsOrganHostV1) -> CnsRouteV1 {
    host.route(&id("control"), &id("ingress"), /*output_port*/ 0)
        .unwrap()
}

#[test]
fn actual_dispatch_preserves_all_levels_and_driver_outputs() {
    let fixture = fixture();
    let events = Arc::clone(&fixture.events);
    let mut host = fixture.host().unwrap();
    let route = route(&host);
    assert!(host.dispatch_once(&route, b"request").is_err());
    assert!(events.lock().unwrap().is_empty());
    host.start_all().unwrap();
    let expected: Vec<_> = ["status", "health"]
        .iter()
        .enumerate()
        .map(|(index, name)| {
            let mut output = vec![(index + 1) as u8];
            output.extend_from_slice(b"request");
            CnsDeliveryV1 {
                cns: route.cns.clone(),
                generation: route.generation,
                hierarchy_digest: route.hierarchy_digest,
                source: route.source.clone(),
                target: OrganPathV1 {
                    system: id("observation"),
                    organ: id(name),
                    driver: id(&format!("driver.{name}")),
                },
                execution: OrganDeliveryV1 {
                    source: id("ingress"),
                    target: id(name),
                    input_port: 0,
                    output,
                    authority: AuthorityPosture::DENY_ALL,
                },
            }
        })
        .collect();
    assert_eq!(host.dispatch_once(&route, b"request").unwrap(), expected);
    host.stop_all().unwrap();
    assert_eq!(
        *events.lock().unwrap(),
        vec![
            "start:ingress",
            "start:status",
            "start:health",
            "handle:status",
            "handle:health",
            "stop:health",
            "stop:status",
            "stop:ingress",
        ]
    );
}

#[test]
fn edited_routes_are_rejected_before_any_driver_callback() {
    let fixture = fixture();
    let events = Arc::clone(&fixture.events);
    let mut host = fixture.host().unwrap();
    host.start_all().unwrap();
    let current = route(&host);
    for case in 0..10 {
        let mut changed = current.clone();
        match case {
            0 => changed.cns = id("other.cns"),
            1 => changed.generation = changed.generation.next().unwrap(),
            2 => changed.hierarchy_digest = Digest32::of_bytes(b"other"),
            3 => changed.source.system = id("other.system"),
            4 => changed.source.organ = id("other.organ"),
            5 => changed.source.driver = id("other.driver"),
            6 => changed.output_port = 1,
            7 => changed.targets.reverse(),
            8 => {
                changed.targets.pop();
            }
            9 => changed.targets[0].driver = id("other.target.driver"),
            _ => unreachable!(),
        }
        let before = events.lock().unwrap().clone();
        assert!(
            host.dispatch_once(&changed, b"request").is_err(),
            "case {case}"
        );
        assert_eq!(*events.lock().unwrap(), before);
    }
    assert!(
        host.route(&id("wrong"), &id("ingress"), /*output_port*/ 0)
            .is_err()
    );
    assert_eq!(host.dispatch_once(&current, b"valid").unwrap().len(), 2);
}

#[test]
fn invalid_system_memberships_never_start_handlers() {
    for case in 0..5 {
        let mut fixture = fixture();
        let events = Arc::clone(&fixture.events);
        match case {
            0 => fixture.hierarchy.systems[1].id = id("control"),
            1 => fixture.hierarchy.systems[1].organs[0] = id("ingress"),
            2 => {
                fixture.hierarchy.systems[1].organs.pop();
            }
            3 => fixture.hierarchy.systems[1].organs[0] = id("unknown"),
            4 => fixture.hierarchy.systems[1].organs.clear(),
            _ => unreachable!(),
        }
        assert!(fixture.host().is_err(), "case {case}");
        assert!(events.lock().unwrap().is_empty());
    }
}

#[test]
fn independent_driver_catalog_and_manifest_are_required() {
    for case in 0..6 {
        let mut fixture = fixture();
        let events = Arc::clone(&fixture.events);
        match case {
            0 => fixture.hierarchy.drivers[1].driver = id("unregistered.driver"),
            1 => {
                fixture.hierarchy.drivers[1].implementation_digest = Digest32::of_bytes(b"changed");
            }
            2 => fixture.hierarchy.drivers[1].driver = fixture.hierarchy.drivers[0].driver.clone(),
            3 => {
                fixture.catalog.pop();
            }
            4 => fixture.catalog[1].binding = fixture.catalog[0].binding.clone(),
            5 => {
                fixture.catalog[1].compiled.manifest_digest = Digest32::of_bytes(b"wrong.manifest");
            }
            _ => unreachable!(),
        }
        assert!(fixture.host().is_err(), "case {case}");
        assert!(events.lock().unwrap().is_empty());
    }
}

#[test]
fn hierarchy_binds_full_graph_and_generation_not_just_source_provenance() {
    for case in 0..3 {
        let mut fixture = fixture();
        let events = Arc::clone(&fixture.events);
        match case {
            0 => fixture.hierarchy.generation = fixture.hierarchy.generation.next().unwrap(),
            1 => fixture.hierarchy.body_graph_digest = fixture.body.snapshot_digest,
            2 => fixture.graph.runtime[0].timing = DataflowTiming::Synchronous,
            _ => unreachable!(),
        }
        assert_eq!(fixture.host().unwrap_err(), CnsHierarchyError::GraphBinding);
        assert!(events.lock().unwrap().is_empty());
    }
}

#[test]
fn declaration_order_does_not_change_route_identity() {
    let first = fixture().host().unwrap();
    let mut reordered = fixture();
    reordered.hierarchy.systems.reverse();
    reordered.hierarchy.systems[0].organs.reverse();
    reordered.hierarchy.drivers.reverse();
    reordered.catalog.reverse();
    let second = reordered.host().unwrap();
    assert_eq!(route(&first), route(&second));
}

#[test]
fn system_or_driver_replacement_invalidates_old_routes() {
    let first = fixture().host().unwrap();
    let previous = route(&first);
    for case in 0..3 {
        let mut fixture = fixture();
        match case {
            0 => fixture.hierarchy.systems[1].id = id("new.observation"),
            1 => {
                let binding = &mut fixture.hierarchy.drivers[1];
                binding.driver = id("replacement.driver");
                binding.implementation_digest = Digest32::of_bytes(b"replacement.implementation");
                fixture.catalog[1].binding = binding.clone();
                fixture.catalog[1].compiled.handler = Box::new(Driver {
                    id: id("status"),
                    events: Arc::clone(&fixture.events),
                    marker: 9,
                    fail: false,
                });
            }
            2 => {
                fixture.graph.generation = fixture.graph.generation.next().unwrap();
                fixture.rebind_graph();
            }
            _ => unreachable!(),
        }
        let mut host = fixture.host().unwrap();
        host.start_all().unwrap();
        assert_eq!(
            host.dispatch_once(&previous, b"old"),
            Err(CnsHierarchyError::RouteMismatch)
        );
        let current = route(&host);
        assert_ne!(current.hierarchy_digest, previous.hierarchy_digest);
        let delivered = host.dispatch_once(&current, b"new").unwrap();
        if case == 1 {
            assert_eq!(delivered[0].execution.output, b"\x09new");
        }
    }
}

#[test]
fn partial_failure_retains_host_quarantine_and_never_uses_direct_fallback() {
    let mut fixture = fixture();
    let events = Arc::clone(&fixture.events);
    fixture.catalog[2].compiled.handler = Box::new(Driver {
        id: id("health"),
        events: Arc::clone(&events),
        marker: 2,
        fail: true,
    });
    let mut host = fixture.host().unwrap();
    host.start_all().unwrap();
    let route = route(&host);
    assert_eq!(
        host.dispatch_once(&route, b"request"),
        Err(CnsHierarchyError::Runtime(
            OrganRuntimeError::HandleFailed {
                fault: OrganFaultRecordV1 {
                    organ: id("health"),
                    code: id("driver.failed"),
                },
                delivered: 1,
            }
        ))
    );
    let before = events.lock().unwrap().clone();
    assert!(host.dispatch_once(&route, b"retry").is_err());
    assert_eq!(*events.lock().unwrap(), before);
}

#[test]
fn stopped_and_oversized_requests_preserve_existing_host_checks() {
    let fixture = fixture();
    let events = Arc::clone(&fixture.events);
    let mut host = fixture.host().unwrap();
    host.start_all().unwrap();
    let route = route(&host);
    let before = events.lock().unwrap().clone();
    assert!(
        host.dispatch_once(&route, &vec![0; MAX_ORGAN_MESSAGE_BYTES + 1])
            .is_err()
    );
    assert_eq!(*events.lock().unwrap(), before);
    host.stop_all().unwrap();
    let stopped = events.lock().unwrap().clone();
    assert!(host.dispatch_once(&route, b"after.stop").is_err());
    assert_eq!(*events.lock().unwrap(), stopped);
}

#[derive(Debug)]
struct LifecycleDriver {
    inner: Driver,
    fail_start: bool,
    fail_stop: bool,
}

impl TrustedReadOnlyOrganV1 for LifecycleDriver {
    fn id(&self) -> &StableId {
        self.inner.id()
    }

    fn start(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.inner.start()?;
        if self.fail_start {
            return Err(OrganHandlerFaultV1::new(id("lifecycle.start.failed")));
        }
        Ok(())
    }

    fn handle(&mut self, port: usize, payload: &[u8]) -> Result<Vec<u8>, OrganHandlerFaultV1> {
        self.inner.handle(port, payload)
    }

    fn stop(&mut self) -> Result<(), OrganHandlerFaultV1> {
        self.inner.stop()?;
        if self.fail_stop {
            return Err(OrganHandlerFaultV1::new(id("lifecycle.stop.failed")));
        }
        Ok(())
    }
}

fn lifecycle_driver(fixture: &mut Fixture, start_fails: bool, stop_fails: bool) {
    fixture.catalog[1].compiled.handler = Box::new(LifecycleDriver {
        inner: Driver {
            id: id("status"),
            events: Arc::clone(&fixture.events),
            marker: 1,
            fail: false,
        },
        fail_start: start_fails,
        fail_stop: stop_fails,
    });
}

fn next_fixture(generation: Generation, retire_health: bool) -> Fixture {
    let mut next = fixture();
    next.graph.generation = generation;
    if retire_health {
        next.graph.organs.pop();
        next.graph.initialization.pop();
        next.graph.runtime.pop();
        next.graph.failure_domains.pop();
        next.body.organ_manifests.pop();
        next.body.dependency_edges = next.graph.initialization.clone();
        next.body.topological_order = next.graph.validate().unwrap().initialization_order;
        next.hierarchy.systems[1].organs.pop();
        next.hierarchy.drivers.pop();
        next.catalog.pop();
    }
    next.rebind_graph();
    next
}

#[test]
fn live_hierarchy_replacement_adds_retires_and_fences_routes() {
    let mut host = fixture().host().unwrap();
    host.start_all().unwrap();
    for number in 8..18 {
        let previous = route(&host);
        let generation = Generation::new(number).unwrap();
        let retired = number % 2 == 0;
        let mut next = next_fixture(generation, retired);
        let binding = &mut next.hierarchy.drivers[1];
        binding.driver = id(&format!("driver.status.g{number}"));
        binding.implementation_digest = Digest32::of_bytes(&number.to_be_bytes());
        next.catalog[1].binding = binding.clone();
        next.catalog[1].compiled.handler = Box::new(Driver {
            id: id("status"),
            events: Arc::clone(&next.events),
            marker: u8::try_from(number).unwrap(),
            fail: false,
        });
        let events = Arc::clone(&next.events);
        host.replace_read_only_generation(previous.generation, next.host().unwrap())
            .unwrap();
        assert_eq!(host.generation(), generation);
        let current = route(&host);
        assert_eq!(current.generation, generation);
        assert_ne!(current.hierarchy_digest, previous.hierarchy_digest);
        assert_eq!(current.targets.len(), if retired { 1 } else { 2 });
        let before = events.lock().unwrap().clone();
        assert_eq!(
            host.dispatch_once(&previous, b"stale"),
            Err(CnsHierarchyError::RouteMismatch)
        );
        assert_eq!(*events.lock().unwrap(), before);
        let result = host.dispatch_once(&current, b"current").unwrap();
        assert_eq!(result.len(), current.targets.len());
        let mut output = vec![u8::try_from(number).unwrap()];
        output.extend_from_slice(b"current");
        assert_eq!(
            result[0],
            CnsDeliveryV1 {
                cns: id("test.cns"),
                generation,
                hierarchy_digest: current.hierarchy_digest,
                source: current.source.clone(),
                target: OrganPathV1 {
                    system: id("observation"),
                    organ: id("status"),
                    driver: id(&format!("driver.status.g{number}")),
                },
                execution: OrganDeliveryV1 {
                    source: id("ingress"),
                    target: id("status"),
                    input_port: 0,
                    output,
                    authority: AuthorityPosture::DENY_ALL,
                },
            }
        );
    }
    host.stop_all().unwrap();
}

#[test]
fn invalid_replacement_identity_leaves_predecessor_routes_and_callbacks_unchanged() {
    for case in 0..4 {
        let original = fixture();
        let events = Arc::clone(&original.events);
        let mut host = original.host().unwrap();
        host.start_all().unwrap();
        let previous = route(&host);
        let before = events.lock().unwrap().clone();
        let mut next = next_fixture(
            previous.generation.next().unwrap(),
            /*retire_health*/ false,
        );
        let mut expected = previous.generation;
        match case {
            0 => expected = expected.next().unwrap(),
            1 => next.hierarchy.cns = id("another.cns"),
            2 => {
                next.graph.generation = previous.generation;
                next.rebind_graph();
            }
            3 => {
                next.graph.generation = next.graph.generation.next().unwrap();
                next.rebind_graph();
            }
            _ => unreachable!(),
        }
        let candidate_events = Arc::clone(&next.events);
        assert!(
            host.replace_read_only_generation(expected, next.host().unwrap())
                .is_err(),
            "case {case}"
        );
        assert_eq!(*events.lock().unwrap(), before);
        assert!(candidate_events.lock().unwrap().is_empty());
        assert_eq!(route(&host), previous);
        assert_eq!(host.generation(), previous.generation);
        assert!(host.dispatch_once(&previous, b"still.valid").is_ok());
    }
}

#[test]
fn candidate_start_failure_does_not_publish_new_routes() {
    for cleanup_fails in [false, true] {
        let original = fixture();
        let original_events = Arc::clone(&original.events);
        let mut host = original.host().unwrap();
        host.start_all().unwrap();
        let previous = route(&host);
        let before = original_events.lock().unwrap().clone();
        let mut next = next_fixture(
            previous.generation.next().unwrap(),
            /*retire_health*/ false,
        );
        lifecycle_driver(&mut next, /*start_fails*/ true, cleanup_fails);
        let events = Arc::clone(&next.events);
        assert_eq!(
            host.replace_read_only_generation(previous.generation, next.host().unwrap()),
            Err(CnsHierarchyError::Runtime(OrganRuntimeError::StartFailed {
                fault: OrganFaultRecordV1 {
                    organ: id("status"),
                    code: id("lifecycle.start.failed"),
                },
                cleanup_faults: if cleanup_fails {
                    vec![OrganFaultRecordV1 {
                        organ: id("status"),
                        code: id("lifecycle.stop.failed"),
                    }]
                } else {
                    vec![]
                },
            }))
        );
        assert_eq!(
            *events.lock().unwrap(),
            vec![
                "start:ingress",
                "start:status",
                "stop:status",
                "stop:ingress"
            ]
        );
        assert_eq!(*original_events.lock().unwrap(), before);
        assert_eq!(route(&host), previous);
        assert_eq!(host.generation(), previous.generation);
        assert!(host.dispatch_once(&previous, b"retained").is_ok());
    }
}

#[test]
fn predecessor_stop_failure_keeps_old_identity_and_denies_dispatch() {
    for cleanup_fails in [false, true] {
        let mut original = fixture();
        lifecycle_driver(
            &mut original,
            /*start_fails*/ false,
            /*stop_fails*/ true,
        );
        let original_events = Arc::clone(&original.events);
        let mut host = original.host().unwrap();
        host.start_all().unwrap();
        let previous = route(&host);
        let mut next = next_fixture(
            previous.generation.next().unwrap(),
            /*retire_health*/ false,
        );
        lifecycle_driver(&mut next, /*start_fails*/ false, cleanup_fails);
        let candidate_events = Arc::clone(&next.events);
        let fault = OrganFaultRecordV1 {
            organ: id("status"),
            code: id("lifecycle.stop.failed"),
        };
        assert_eq!(
            host.replace_read_only_generation(previous.generation, next.host().unwrap()),
            Err(CnsHierarchyError::Runtime(
                OrganRuntimeError::ReplacementStopFailed {
                    predecessor_faults: vec![fault.clone()],
                    candidate_cleanup_faults: if cleanup_fails { vec![fault] } else { vec![] },
                }
            ))
        );
        assert_eq!(route(&host), previous);
        assert_eq!(host.generation(), previous.generation);
        assert_eq!(
            host.statuses().iter().map(|s| s.state).collect::<Vec<_>>(),
            vec![
                crate::HostedOrganStateV1::Stopped,
                crate::HostedOrganStateV1::Quarantined,
                crate::HostedOrganStateV1::Stopped,
            ]
        );
        let before = original_events.lock().unwrap().clone();
        assert!(host.dispatch_once(&previous, b"must.not.run").is_err());
        assert_eq!(*original_events.lock().unwrap(), before);
        assert_eq!(
            *candidate_events.lock().unwrap(),
            vec![
                "start:ingress",
                "start:status",
                "start:health",
                "stop:health",
                "stop:status",
                "stop:ingress",
            ]
        );
        drop(host);
        assert_eq!(*original_events.lock().unwrap(), before);
        assert_eq!(candidate_events.lock().unwrap().len(), 6);
    }
}

#[test]
fn already_started_candidate_is_not_a_registered_successor() {
    let mut host = fixture().host().unwrap();
    host.start_all().unwrap();
    let previous = route(&host);
    let mut next = next_fixture(
        previous.generation.next().unwrap(),
        /*retire_health*/ false,
    )
    .host()
    .unwrap();
    next.start_all().unwrap();
    assert!(matches!(
        host.replace_read_only_generation(previous.generation, next),
        Err(CnsHierarchyError::Runtime(
            OrganRuntimeError::InvalidStartState { .. }
        ))
    ));
    assert_eq!(route(&host), previous);
    assert!(host.dispatch_once(&previous, b"still.valid").is_ok());
}

#[test]
fn recovery_requires_inactive_predecessor_and_publishes_exact_successor() {
    let mut host = fixture().host().unwrap();
    host.start_all().unwrap();
    let previous = route(&host);

    let active_candidate = next_fixture(
        previous.generation.next().unwrap(),
        /*retire_health*/ false,
    );
    let active_events = Arc::clone(&active_candidate.events);
    assert!(matches!(
        host.recover_read_only_generation(previous.generation, active_candidate.host().unwrap()),
        Err(CnsHierarchyError::Runtime(
            OrganRuntimeError::RecoveryPredecessorActive { .. }
        ))
    ));
    assert!(active_events.lock().unwrap().is_empty());
    assert_eq!(route(&host), previous);

    host.stop_all().unwrap();
    let next_generation = previous.generation.next().unwrap();
    let candidate = next_fixture(next_generation, /*retire_health*/ false);
    let candidate_events = Arc::clone(&candidate.events);
    host.recover_read_only_generation(previous.generation, candidate.host().unwrap())
        .unwrap();

    let recovered = route(&host);
    assert_eq!(host.generation(), next_generation);
    assert_eq!(recovered.generation, next_generation);
    assert_ne!(recovered.hierarchy_digest, previous.hierarchy_digest);
    assert_eq!(
        *candidate_events.lock().unwrap(),
        vec!["start:ingress", "start:status", "start:health"]
    );
    assert!(host.dispatch_once(&previous, b"stale").is_err());
    assert!(host.dispatch_once(&recovered, b"recovered").is_ok());
}

#[test]
fn stopped_predecessor_does_not_start_a_candidate() {
    let mut host = fixture().host().unwrap();
    host.start_all().unwrap();
    let previous = route(&host);
    host.stop_all().unwrap();
    let next = next_fixture(
        previous.generation.next().unwrap(),
        /*retire_health*/ false,
    );
    let events = Arc::clone(&next.events);
    assert!(matches!(
        host.replace_read_only_generation(previous.generation, next.host().unwrap()),
        Err(CnsHierarchyError::Runtime(
            OrganRuntimeError::OrganNotReady { .. }
        ))
    ));
    assert!(events.lock().unwrap().is_empty());
    assert_eq!(route(&host), previous);
    assert!(host.dispatch_once(&previous, b"stopped").is_err());
}
