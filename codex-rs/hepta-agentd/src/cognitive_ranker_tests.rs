use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_bellman_operator::TabularOperatorPlanV1;
use codex_hepta_bellman_operator::TabularOperatorSampleV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_tabular_operator_strict_v2;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::CreateOnlyArtifactFile;
use codex_hepta_learning_artifacts::StateChange;
use codex_hepta_learning_artifacts::write_candidate_payload;
use codex_hepta_learning_artifacts::write_registry_snapshot;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

use pretty_assertions::assert_eq;

use super::*;

fn hash(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000119").unwrap()
}
fn item(name: &str) -> CognitiveContextItem {
    CognitiveContextItem {
        memory_id: name.to_string(),
        revision: 1,
        content: format!("lemon {name}"),
        content_sha256: hash(name).to_string(),
    }
}

struct View(
    Mutex<Option<(PathBuf, RegistrySnapshotReceipt, Digest32)>>,
    std::sync::atomic::AtomicBool,
    std::sync::atomic::AtomicU64,
);
impl CurrentCognitiveRegistry for View {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        let delay = self.2.load(std::sync::atomic::Ordering::SeqCst);
        if delay != 0 {
            std::thread::sleep(std::time::Duration::from_micros(delay));
        }
        let view = self.0.lock().unwrap();
        let (path, receipt, predecessor_head) =
            view.as_ref().ok_or("independent witness unavailable")?;
        if self.1.load(std::sync::atomic::Ordering::SeqCst) {
            return verified_fixture_current_view_with_signer(
                File::open(path).map_err(|error| error.to_string())?,
                *receipt,
                *predecessor_head,
                ed25519_dalek::SigningKey::from_bytes(&[24_u8; 32]),
            );
        }
        verified_fixture_current_view(
            File::open(path).map_err(|error| error.to_string())?,
            *receipt,
            *predecessor_head,
        )
    }
}

struct Fixture {
    directory: tempfile::TempDir,
    registry: ArtifactRegistry,
    view: Arc<View>,
    ranker: Arc<PinnedCognitiveRanker>,
    selected: PinnedCandidateSpec,
    model_pin: TabularPayloadPinV1,
}

fn fixture(items: &[CognitiveContextItem], scores: &[i64]) -> Fixture {
    fixture_with_lineage(items, scores, FixtureLineage::Root)
}

enum FixtureLineage {
    Root,
    Candidate {
        parent: Box<ArtifactManifest>,
        dataset: Digest32,
        generation: Generation,
    },
}

fn fixture_with_lineage(
    items: &[CognitiveContextItem],
    scores: &[i64],
    lineage: FixtureLineage,
) -> Fixture {
    let (generation, dataset_digest, parent) = match lineage {
        FixtureLineage::Root => (Generation::new(1).unwrap(), hash("fixture-dataset"), None),
        FixtureLineage::Candidate {
            parent,
            dataset,
            generation,
        } => (generation, dataset, Some(*parent)),
    };
    let directory = tempfile::tempdir().unwrap();
    let sensor = cognitive_sensor_id("lemon").unwrap();
    let actions: Vec<_> = items
        .iter()
        .map(|value| cognitive_action_id(value).unwrap())
        .collect();
    // Measured task benefits are deliberately not claimed: these bounded samples
    // test whether a fitted, stored model reaches the actual read consumer.
    let model = fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
        artifact_id: id("read-ranker"),
        producer_id: id("fixture-trainer"),
        generation,
        objective_digest: hash("read-ranking-task"),
        dataset_digest,
        sensor_core_digest: hash("exact-query-revision-v1"),
        training_profile_digest: hash("strict-table-v1"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![sensor.clone()],
        action_ids: actions.clone(),
        samples: actions
            .iter()
            .zip(scores)
            .enumerate()
            .flat_map(|(index, (action, score))| {
                let sensor = sensor.clone();
                [0, 1].map(move |replicate| TabularOperatorSampleV1 {
                    sample_id: id(&format!("sample-{index}-{replicate}")),
                    sensor_id: sensor.clone(),
                    action_id: action.clone(),
                    target: FixedQ32::from_raw(*score),
                    evidence_digest: hash(&format!("observed-{index}-{replicate}")),
                })
            })
            .collect(),
    })
    .unwrap();
    let bytes = encode_tabular_payload_v1(&model).unwrap();
    let model_pin = TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&bytes),
        artifact_digest: model.artifact_digest,
        objective_digest: model.objective_digest,
        dataset_digest: model.dataset_digest,
        sensor_core_digest: model.sensor_core_digest,
        training_profile_digest: model.training_profile_digest,
        generation: model.generation,
    };
    let manifest = ArtifactManifest {
        artifact_id: model.artifact_id,
        kind: ArtifactKind::Policy,
        generation: model.generation,
        predecessor_id: parent.as_ref().map(|value| value.artifact_id.clone()),
        content_digest: model_pin.payload_digest,
        objective_digest: model_pin.objective_digest,
        support_digest: model_pin.dataset_digest,
        producer_id: id("fixture-trainer"),
        compatibility_digest: hash("ranker-consumer-v1"),
        encoded_size_bytes: bytes.len() as u64,
    };
    let mut registry = ArtifactRegistry::new();
    if let Some(parent) = parent {
        registry
            .append(ArtifactEvent::Register {
                event_id: id("register-parent"),
                manifest: parent,
            })
            .unwrap();
    }
    registry
        .append(ArtifactEvent::Register {
            event_id: id("register"),
            manifest: manifest.clone(),
        })
        .unwrap();
    let payload = directory.path().join("payload");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&payload).unwrap(),
        &registry,
        &manifest.artifact_id,
        &bytes,
    )
    .unwrap();
    let snapshot = directory.path().join("snapshot");
    let registry_receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot).unwrap(),
        &registry,
        hash("fixture-host-binding"),
    )
    .unwrap();
    let view = Arc::new(View(
        Mutex::new(Some((snapshot.clone(), registry_receipt, Digest32::ZERO))),
        std::sync::atomic::AtomicBool::new(false),
        std::sync::atomic::AtomicU64::new(0),
    ));
    let selected = PinnedCandidateSpec {
        registry_receipt,
        manifest,
    };
    let ranker = Arc::new(
        PinnedCognitiveRanker::load(
            owner(),
            1,
            File::open(snapshot).unwrap(),
            File::open(payload).unwrap(),
            selected.clone(),
            model_pin.clone(),
            view.clone(),
        )
        .unwrap(),
    );
    Fixture {
        directory,
        registry,
        view,
        ranker,
        selected,
        model_pin,
    }
}

#[path = "cognitive_ranker_selection_tests.rs"]
mod evaluated_selection;

#[path = "cognitive_three_generation_tests.rs"]
mod three_generation_learning;

#[test]
fn current_revoked_during_read_rejects_before_permutation_is_visible() {
    struct InterleavedCurrent {
        normal: Arc<View>,
        revoked: (PathBuf, RegistrySnapshotReceipt, Digest32),
        calls: std::sync::atomic::AtomicU64,
        restore: std::sync::atomic::AtomicBool,
    }
    impl CurrentCognitiveRegistry for InterleavedCurrent {
        fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
            let call = self.calls.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            if call < 2 || self.restore.load(std::sync::atomic::Ordering::SeqCst) {
                return self.normal.current();
            }
            verified_fixture_current_view(
                File::open(&self.revoked.0).map_err(|error| error.to_string())?,
                self.revoked.1,
                self.revoked.2,
            )
        }
    }
    let original = [item("one"), item("two")];
    let mut fixture = fixture(&original, &[0, 10]);
    let predecessor = fixture.registry.snapshot().head_digest;
    fixture
        .registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("during-read-revoke"),
            artifact_id: id("read-ranker"),
            evaluator_id: id("independent-evaluator"),
            reason_digest: hash("read-withdrawn"),
        }))
        .unwrap();
    let revoked_path = fixture.directory.path().join("during-read-revoked");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&revoked_path).unwrap(),
        &fixture.registry,
        hash("fixture-host-binding"),
    )
    .unwrap();
    let current = Arc::new(InterleavedCurrent {
        normal: fixture.view.clone(),
        revoked: (revoked_path, receipt, predecessor),
        calls: std::sync::atomic::AtomicU64::new(0),
        restore: std::sync::atomic::AtomicBool::new(false),
    });
    let ranker = PinnedCognitiveRanker::load(
        owner(),
        /*body_generation*/ 1,
        File::open(fixture.directory.path().join("snapshot")).unwrap(),
        File::open(fixture.directory.path().join("payload")).unwrap(),
        fixture.selected.clone(),
        fixture.model_pin.clone(),
        current.clone(),
    )
    .unwrap();
    let mut records = original.clone();
    let error = ranker.rank(&owner(), 1, "lemon", &mut records).unwrap_err();
    assert!(
        error.contains("not eligible"),
        "actual CURRENT lineage must refuse: {error}"
    );
    assert_eq!(records, original);
    current
        .restore
        .store(true, std::sync::atomic::Ordering::SeqCst);
    assert!(ranker.rank(&owner(), 1, "lemon", &mut records).is_err());
    assert_eq!(records, original);
}

#[test]
fn a_past_authenticated_current_cannot_load_at_the_consumer_wall_clock() {
    struct PastCurrent(Arc<View>);
    impl CurrentCognitiveRegistry for PastCurrent {
        fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
            let (path, receipt, predecessor) = self.0.0.lock().unwrap().clone().unwrap();
            let now = current_unix_micros()? / 1_000_000;
            verified_fixture_current_view_with_window(
                File::open(path).map_err(|error| error.to_string())?,
                receipt,
                predecessor,
                ed25519_dalek::SigningKey::from_bytes(&[23_u8; 32]),
                now - 10,
                now - 1,
            )
        }
    }
    let original = [item("one"), item("two")];
    let fixture = fixture(&original, &[0, 10]);
    let result = PinnedCognitiveRanker::load(
        owner(),
        /*body_generation*/ 1,
        File::open(fixture.directory.path().join("snapshot")).unwrap(),
        File::open(fixture.directory.path().join("payload")).unwrap(),
        fixture.selected.clone(),
        fixture.model_pin.clone(),
        Arc::new(PastCurrent(fixture.view.clone())),
    );
    assert!(matches!(result, Err(error) if error.contains("CURRENT validity ended")));
}

#[test]
fn a_different_signed_current_owner_cannot_reopen_the_loaded_consumer() {
    let original = vec![item("one"), item("two")];
    let fixture = fixture(&original, &[0, 10]);
    let mut ranked = original.clone();
    // The snapshot, registry namespace and manifest remain byte-for-byte equal;
    // only the independently authenticated owner trust snapshot changes.
    fixture
        .view
        .1
        .store(true, std::sync::atomic::Ordering::SeqCst);
    assert!(
        fixture
            .ranker
            .rank(&owner(), 1, "lemon", &mut ranked)
            .is_err()
    );
    assert_eq!(ranked, original);
    fixture
        .view
        .1
        .store(false, std::sync::atomic::Ordering::SeqCst);
    assert!(
        fixture
            .ranker
            .rank(&owner(), 1, "lemon", &mut ranked)
            .is_err()
    );
    assert_eq!(ranked, original);
}

#[test]
fn current_loaded_model_changes_read_order_and_abstains_on_unseen_or_corrected_records() {
    let original = vec![item("one"), item("two")];
    let fixture = fixture(&original, &[0, 10]);
    let mut ranked = original.clone();
    fixture
        .ranker
        .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
        .unwrap();
    assert_eq!(ranked, vec![original[1].clone(), original[0].clone()]);
    for query in ["unseen", "lemon"] {
        let mut unknown = original.clone();
        if query == "lemon" {
            unknown[0].revision = 2;
        }
        let before = unknown.clone();
        fixture
            .ranker
            .rank(&owner(), /*generation*/ 1, query, &mut unknown)
            .unwrap();
        assert_eq!(unknown, before);
    }
    assert!(
        fixture
            .ranker
            .rank(&owner(), /*generation*/ 2, "lemon", &mut ranked)
            .is_err()
    );
    let foreign = AgentId::parse("00000000-0000-4000-8000-000000000120").unwrap();
    assert!(
        fixture
            .ranker
            .rank(&foreign, /*generation*/ 1, "lemon", &mut ranked)
            .is_err()
    );
}

#[test]
fn missing_or_revoked_current_witness_closes_ranker_without_baseline_fallback() {
    for revoked in [false, true] {
        let mut items = vec![item("one"), item("two")];
        let mut fixture = fixture(&items, &[0, 10]);
        let original_view = fixture.view.0.lock().unwrap().clone();
        if revoked {
            let predecessor_head = fixture.registry.snapshot().head_digest;
            fixture
                .registry
                .append(ArtifactEvent::Revoke(StateChange {
                    event_id: id("revoke"),
                    artifact_id: id("read-ranker"),
                    evaluator_id: id("independent-fixture-evaluator"),
                    reason_digest: hash("withdrawn"),
                }))
                .unwrap();
            let path = fixture.directory.path().join("revoked");
            let receipt = write_registry_snapshot(
                CreateOnlyArtifactFile::create(&path).unwrap(),
                &fixture.registry,
                hash("fixture-host-binding"),
            )
            .unwrap();
            *fixture.view.0.lock().unwrap() = Some((path, receipt, predecessor_head));
        } else {
            *fixture.view.0.lock().unwrap() = None;
        }
        let original = items.clone();
        assert!(
            fixture
                .ranker
                .rank(&owner(), /*generation*/ 1, "lemon", &mut items)
                .is_err()
        );
        assert_eq!(items, original);
        *fixture.view.0.lock().unwrap() = original_view;
        assert!(
            fixture
                .ranker
                .rank(&owner(), /*generation*/ 1, "lemon", &mut items)
                .is_err()
        );
    }
}

#[test]
fn new_generation_candidate_changes_behavior_and_explicit_predecessor_reload_restores_it() {
    let original = vec![item("one"), item("two")];

    let mut candidate = fixture(&original, &[0, 10]);
    let mut ranked = original.clone();
    candidate
        .ranker
        .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
        .unwrap();
    assert_eq!(ranked, vec![original[1].clone(), original[0].clone()]);

    let predecessor_head = candidate.registry.snapshot().head_digest;
    candidate
        .registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("rollback-revoke"),
            artifact_id: id("read-ranker"),
            evaluator_id: id("independent-rollback-evaluator"),
            reason_digest: hash("candidate-regressed"),
        }))
        .unwrap();
    let revoked = candidate.directory.path().join("rollback-revoked");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&revoked).unwrap(),
        &candidate.registry,
        hash("fixture-host-binding"),
    )
    .unwrap();
    *candidate.view.0.lock().unwrap() = Some((revoked, receipt, predecessor_head));

    assert!(
        candidate
            .ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
            .is_err(),
        "a revoked candidate must close rather than silently remain current"
    );

    // Rollback is an explicit new host/configuration using independently
    // selected predecessor bytes; the failed candidate cannot reactivate itself.
    let predecessor = fixture(&original, &[10, 0]);
    let mut restored = original.clone();
    predecessor
        .ranker
        .rank(&owner(), /*generation*/ 1, "lemon", &mut restored)
        .unwrap();
    assert_eq!(restored, original);
}

#[tokio::test]
async fn sqlite_read_consumer_uses_fitted_order_before_limit_and_rechecks_deletion() {
    use codex_hepta_memory::CognitiveAccess;
    use codex_hepta_memory::CognitiveScope;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::ForgetMemoryDraft;
    use codex_hepta_memory::LedgerSourceKind;
    use codex_hepta_memory::MemoryDraft;
    use codex_hepta_memory::MemoryLifecycleState;
    use codex_hepta_memory::MemoryRevisionDraft;
    use codex_hepta_memory::MemoryVerification;
    use codex_hepta_memory::SourceDraft;
    use codex_hepta_paths::HeptaFleetRoot;

    let directory = tempfile::tempdir().unwrap();
    let fleet = directory.path().join("fleet");
    #[cfg(windows)]
    let _fleet_directory =
        codex_utils_path::open_private_state_directory(&fleet).expect("private fixture fleet root");
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet).unwrap();
    let fleet = std::fs::canonicalize(&fleet).unwrap();
    let layout = HeptaFleetRoot::parse(fleet)
        .unwrap()
        .layout()
        .agent(&owner());
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner());
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: scope.clone(),
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "ranking-source".to_string(),
                content: b"verified lemon orchard descriptions".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let mut memory_ids = Vec::new();
    for name in ["alpha", "beta"] {
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: name.to_string(),
                    revision: MemoryRevisionDraft {
                        scope: scope.clone(),
                        content: format!("verified lemon orchard {name}"),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await
            .unwrap();
        memory_ids.push(memory.id.memory_id);
    }
    let baseline = crate::cognitive_context::read(
        &store,
        &owner(),
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
    )
    .await
    .unwrap();
    assert_eq!(baseline.items.len(), 2);
    let fixture = fixture(&baseline.items, &[0, 10]);
    let ranked = crate::cognitive_context::read(
        &store,
        &owner(),
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 1,
        Some(&fixture.ranker),
    )
    .await
    .unwrap();
    assert_eq!(ranked.items, vec![baseline.items[1].clone()]);
    assert!(ranked.plan.as_ref().unwrap().read_allowed);
    // The read owner, not the learned ranker, remains authoritative on deletion.
    let selected_id = memory_ids
        .into_iter()
        .find(|value| value.as_str() == ranked.items[0].memory_id)
        .unwrap();
    store
        .forget_memory(
            &access,
            &selected_id,
            /*expected_revision*/ 1,
            &ForgetMemoryDraft {
                scope,
                reason: "withdrawn".to_string(),
                valid_from_unix_seconds: 200,
                citations: vec![citation],
            },
        )
        .await
        .unwrap();
    let after = crate::cognitive_context::read(
        &store,
        &owner(),
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 1,
        Some(&fixture.ranker),
    )
    .await
    .unwrap();
    assert_eq!(after.items, vec![baseline.items[0].clone()]);
}

/// Exercises the actual control socket and lifecycle transition. This is not a
/// provider/App Server startup test or an independent task-benefit experiment.
#[tokio::test]
async fn running_socket_uses_launch_bound_model_and_isolates_ranker_revocation() {
    use codex_hepta_fleet::AgentLifecycle;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_memory::CognitiveAccess;
    use codex_hepta_memory::CognitiveScope;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::ForgetMemoryDraft;
    use codex_hepta_memory::LedgerSourceKind;
    use codex_hepta_memory::MemoryDraft;
    use codex_hepta_memory::MemoryLifecycleState;
    use codex_hepta_memory::MemoryRevisionDraft;
    use codex_hepta_memory::MemoryVerification;
    use codex_hepta_memory::SourceDraft;
    use codex_hepta_paths::HeptaFleetRoot;
    use tokio_util::sync::CancellationToken;

    // AF_UNIX control sockets include fleet/run plus a stable agent suffix.
    // Use a short, private macOS fixture parent without relaxing socket validation.
    #[cfg(target_os = "macos")]
    let directory = tempfile::Builder::new()
        .prefix("hepta-ranker-")
        .tempdir_in("/tmp")
        .unwrap();
    #[cfg(not(target_os = "macos"))]
    let directory = tempfile::tempdir().unwrap();
    let root = directory.path().canonicalize().unwrap();
    #[cfg(windows)]
    let (root, _private_root) = {
        // Keep this positive owner fixture independent of the runner's inherited ACL.
        let private = root.join("private-fixture");
        let guard = codex_utils_path::open_private_state_directory(&private)
            .expect("new private fixture root");
        (private, guard)
    };
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).unwrap();
    let lifecycle = FleetRegistry::initialize(fleet_root.clone()).unwrap();
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).unwrap();
    let record = lifecycle
        .register(
            AgentManifest::new(
                owner(),
                WorkspaceBinding::new(workspace.clone(), &fleet_root).unwrap(),
                ResourceBudget::local_default(),
            )
            .unwrap(),
        )
        .unwrap();
    lifecycle
        .compare_and_transition(
            &owner(),
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .unwrap();
    let config = crate::AgentdConfig::load(
        fleet_path,
        owner(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )
    .unwrap();
    let store = Arc::new(CognitiveStore::open(&record.layout).await.unwrap());
    let access = CognitiveAccess::agent_private(owner());
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: scope.clone(),
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "socket-ranking-source".to_string(),
                content: b"verified lemon orchard descriptions".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let mut memories = Vec::new();
    for name in ["alpha", "beta"] {
        memories.push(
            store
                .remember_memory(
                    &access,
                    &MemoryDraft {
                        stable_key: name.to_string(),
                        revision: MemoryRevisionDraft {
                            scope: scope.clone(),
                            content: format!("verified lemon orchard {name}"),
                            verification: MemoryVerification::Verified,
                            lifecycle: MemoryLifecycleState::Active,
                            valid_from_unix_seconds: 100,
                            valid_to_unix_seconds: None,
                            citations: vec![citation.clone()],
                        },
                    },
                )
                .await
                .unwrap(),
        );
    }
    let baseline = crate::cognitive_context::read(
        &store,
        &owner(),
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
    )
    .await
    .unwrap();
    assert_eq!(baseline.items.len(), 2);
    let retained = crate::cognitive_context::read(
        &store,
        &owner(),
        /*body_generation*/ 1,
        "orchard",
        /*limit*/ 4,
        /*ranker*/ None,
    )
    .await
    .unwrap();
    let mut fixture = fixture(&baseline.items, &[0, 10]);
    let config = config
        .with_cognitive_ranker(Arc::clone(&fixture.ranker))
        .unwrap();
    let attached_ranker = config.cognitive_ranker().unwrap();
    let (identity, registry, _writer_lock) = config.into_parts();
    let socket = identity.control_socket.clone();
    let state =
        Arc::new(crate::AgentdState::new(identity, registry, /*event_capacity*/ 16).unwrap());
    state.attach_cognitive_store(Arc::clone(&store)).unwrap();
    state.mark_runtime_prerequisites_ready().unwrap();
    assert!(state.cognitive_ranker.set(attached_ranker).is_ok());
    // Running is lifecycle generation 2, while this body's identity is still 1.
    lifecycle
        .compare_and_transition(
            &owner(),
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )
        .unwrap();
    state.mark_app_server_ready().unwrap();
    let cancellation = CancellationToken::new();
    let _cancel_on_drop = cancellation.clone().drop_guard();
    let server =
        crate::AgentdControlServer::bind(socket.clone(), Arc::clone(&state), cancellation.clone())
            .await
            .unwrap();
    let task = tokio::spawn(server.run());
    let client = crate::AgentdClient::new(socket.clone(), owner(), /*spawn_generation*/ 1).unwrap();
    assert!(
        crate::AgentdClient::new(socket, owner(), /*spawn_generation*/ 2)
            .unwrap()
            .cognitive_context("lemon".to_string(), /*limit*/ 1)
            .await
            .is_err(),
        "lifecycle epoch must not become a substitute launch identity"
    );
    assert!(client.health().await.unwrap().ready);
    let capabilities = client.capabilities().await.unwrap();
    assert!(capabilities.capabilities.iter().any(|capability| {
        capability.id == crate::COGNITIVE_CONTEXT_REVALIDATION_CAPABILITY && capability.major == 1
    }));
    let ranked = client
        .cognitive_context("lemon".to_string(), /*limit*/ 1)
        .await
        .unwrap();
    assert_eq!(ranked.items, vec![baseline.items[1].clone()]);
    assert!(ranked.plan.as_ref().unwrap().read_allowed);
    assert_eq!(
        client
            .cognitive_context("orchard".to_string(), /*limit*/ 4)
            .await
            .unwrap()
            .items,
        retained.items,
        "unsupported query keeps its previous admitted order"
    );
    let selected = memories
        .iter()
        .find(|memory| memory.id.memory_id.as_str() == ranked.items[0].memory_id)
        .unwrap();
    store
        .forget_memory(
            &access,
            &selected.id.memory_id,
            /*expected_revision*/ 1,
            &ForgetMemoryDraft {
                scope,
                reason: "withdrawn".to_string(),
                valid_from_unix_seconds: 200,
                citations: vec![citation],
            },
        )
        .await
        .unwrap();
    assert!(
        client.revalidate_cognitive_context(&ranked).await.is_err(),
        "a committed tombstone must invalidate final-use context bindings"
    );
    let after_tombstone = client
        .cognitive_context("lemon".to_string(), /*limit*/ 1)
        .await
        .unwrap();
    assert_eq!(after_tombstone.items, vec![baseline.items[0].clone()]);
    let predecessor_head = fixture.registry.snapshot().head_digest;
    fixture
        .registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("socket-revoke"),
            artifact_id: id("read-ranker"),
            evaluator_id: id("independent-fixture-evaluator"),
            reason_digest: hash("withdrawn-model-support"),
        }))
        .unwrap();
    let revoked = fixture.directory.path().join("socket-revoked");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&revoked).unwrap(),
        &fixture.registry,
        hash("fixture-host-binding"),
    )
    .unwrap();
    *fixture.view.0.lock().unwrap() = Some((revoked, receipt, predecessor_head));
    assert!(
        client
            .revalidate_cognitive_context(&after_tombstone)
            .await
            .is_err(),
        "ranker revocation between context publication and final use must fail closed"
    );
    for _ in 0..2 {
        assert!(
            client
                .cognitive_context("lemon".to_string(), /*limit*/ 1)
                .await
                .is_err(),
            "revocation closes the ranked read without baseline fallback"
        );
    }
    let other_port = state
        .response(
            /*request_id*/ 100,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::MemoryFederationList { limit: 4 },
        )
        .await
        .unwrap();
    assert_eq!(other_port.spawn_generation, 1);
    assert_eq!(other_port.current_generation, 2);
    assert_eq!(
        other_port.payload,
        crate::AgentdPayload::MemoryFederationCapabilities {
            capabilities: Vec::new(),
        },
        "an optional ranker failure must not detach the canonical SQLite store"
    );
    cancellation.cancel();
    tokio::time::timeout(std::time::Duration::from_secs(2), task)
        .await
        .unwrap()
        .unwrap()
        .unwrap();
}

#[test]
fn loaded_model_preserves_negative_values_and_original_order_for_ties() {
    let original = vec![
        item("negative"),
        item("tie-first"),
        item("tie-second"),
        item("zero"),
    ];
    let fixture = fixture(&original, &[-10, 5, 5, 0]);
    let payload_before = std::fs::read(fixture.directory.path().join("payload")).unwrap();
    let snapshot_before = std::fs::read(fixture.directory.path().join("snapshot")).unwrap();
    let mut ranked = original.clone();
    let observation = fixture
        .ranker
        .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
        .unwrap();
    assert_eq!(
        observation,
        CognitiveRankObservation {
            policy_digest: fixture.ranker.policy_digest,
            propensity: ProbabilityQ32::ONE,
            applied: true,
        }
    );
    assert_eq!(
        ranked,
        vec![
            original[1].clone(),
            original[2].clone(),
            original[3].clone(),
            original[0].clone()
        ]
    );
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 1,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    assert_eq!(
        std::fs::read(fixture.directory.path().join("payload")).unwrap(),
        payload_before
    );
    assert_eq!(
        std::fs::read(fixture.directory.path().join("snapshot")).unwrap(),
        snapshot_before
    );
}

#[path = "cognitive_rank_grid_owner_tests.rs"]
mod grid_owner_tests;

#[cfg(all(test, feature = "hia-native"))]
#[derive(Clone, Copy)]
enum MalformedLearnedOrderReply {
    Duplicate,
    OutOfRange,
    InvalidOrder,
}

#[cfg(all(test, feature = "hia-native"))]
impl MalformedLearnedOrderReply {
    fn expected_error(self) -> &'static str {
        match self {
            Self::Duplicate => "native learned ordering returned a duplicate index",
            Self::OutOfRange => "native learned ordering returned an out-of-range index",
            Self::InvalidOrder => {
                "native learned ordering violated signed score or stable tie order"
            }
        }
    }
}

#[cfg(all(test, feature = "hia-native"))]
fn install_malformed_order_reply(
    fixture: &mut Fixture,
    malformed: MalformedLearnedOrderReply,
) -> Arc<AtomicU64> {
    let calls = Arc::new(AtomicU64::new(/*v*/ 0));
    let invocation_count = Arc::clone(&calls);
    let invoke: learned_order_native::TestOrderingInvoker =
        Arc::new(move |source, output, workspace| {
            invocation_count.fetch_add(/*val*/ 1, Ordering::Relaxed);
            // Real fitted predictions must pass through the existing encoder.
            assert_eq!(source.len(), 32);
            assert_eq!(&source[0..8], &1_u64.to_le_bytes());
            assert_eq!(&source[8..16], &2_u64.to_le_bytes());
            assert_eq!(&source[16..24], &0_i64.to_le_bytes());
            assert_eq!(&source[24..32], &10_i64.to_le_bytes());
            assert_eq!(output.len(), 32);
            assert_eq!(workspace.len(), 16);
            output.fill(/*value*/ 0);
            output[0..8].copy_from_slice(&1_u64.to_le_bytes());
            output[8..16].copy_from_slice(&2_u64.to_le_bytes());
            // A valid first index would move item two if the caller mutated
            // before the complete permutation had passed the real decoder.
            let first = if matches!(malformed, MalformedLearnedOrderReply::InvalidOrder) {
                0_u64
            } else {
                1_u64
            };
            output[16..24].copy_from_slice(&first.to_le_bytes());
            let second = match malformed {
                MalformedLearnedOrderReply::Duplicate => 1_u64,
                MalformedLearnedOrderReply::OutOfRange => 2_u64,
                MalformedLearnedOrderReply::InvalidOrder => 1_u64,
            };
            output[24..32].copy_from_slice(&second.to_le_bytes());
            let written = 32;
            Ok(written)
        });
    Arc::get_mut(&mut fixture.ranker)
        .unwrap()
        .ordering_test_invoke = Some(invoke);
    calls
}

#[cfg(all(test, feature = "hia-native"))]
fn assert_order_failure_state(fixture: &Fixture, calls: &AtomicU64, failures: u64) {
    assert!(fixture.ranker.cache.lock().unwrap().is_none());
    assert_eq!(calls.load(Ordering::Relaxed), 1);
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            ranker_unavailable: failures,
            ..CognitiveRankerMetricsV1::default()
        }
    );
}

#[cfg(all(test, feature = "hia-native"))]
#[test]
fn malformed_native_order_consumes_cache_without_partial_reorder_or_automatic_reload() {
    for malformed in [
        MalformedLearnedOrderReply::Duplicate,
        MalformedLearnedOrderReply::OutOfRange,
        MalformedLearnedOrderReply::InvalidOrder,
    ] {
        let original = vec![item("one"), item("two")];
        let mut fixture = fixture(&original, &[0, 10]);
        let payload_before = std::fs::read(fixture.directory.path().join("payload")).unwrap();
        let snapshot_before = std::fs::read(fixture.directory.path().join("snapshot")).unwrap();
        let calls = install_malformed_order_reply(&mut fixture, malformed);
        let mut ranked = original.clone();
        let error = fixture
            .ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
            .unwrap_err();
        assert_eq!(error, malformed.expected_error());
        assert_eq!(ranked, original);
        assert_order_failure_state(&fixture, &calls, /*failures*/ 1);

        // Removing the injected reply does not restore the consumed candidate.
        Arc::get_mut(&mut fixture.ranker)
            .unwrap()
            .ordering_test_invoke = None;
        let error = fixture
            .ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
            .unwrap_err();
        assert_eq!(error, "ranker unavailable; explicit reload required");
        assert_eq!(ranked, original);
        assert_order_failure_state(&fixture, &calls, /*failures*/ 2);
        assert_eq!(
            std::fs::read(fixture.directory.path().join("payload")).unwrap(),
            payload_before
        );
        assert_eq!(
            std::fs::read(fixture.directory.path().join("snapshot")).unwrap(),
            snapshot_before
        );
    }
}

#[cfg(all(test, feature = "hia-native"))]
#[test]
fn native_order_failure_hook_preserves_identity_input_and_unsupported_precedence() {
    let original = vec![item("one"), item("two")];
    let mut fixture = fixture(&original, &[0, 10]);
    let calls = install_malformed_order_reply(&mut fixture, MalformedLearnedOrderReply::Duplicate);
    let foreign = AgentId::parse("00000000-0000-4000-8000-000000000120").unwrap();
    let mut oversized = vec![original[0].clone(); 1025];
    let oversized_before = oversized.clone();
    let error = fixture
        .ranker
        .rank(&foreign, /*generation*/ 2, "", &mut oversized)
        .unwrap_err();
    assert_eq!(error, "ranking host belongs to another agent generation");
    assert_eq!(oversized, oversized_before);
    let error = fixture
        .ranker
        .rank(&owner(), /*generation*/ 1, "", &mut oversized)
        .unwrap_err();
    assert_eq!(error, "ranking candidates exceed cognitive read bound");
    assert_eq!(oversized, oversized_before);

    let mut ranked = original.clone();
    let error = fixture
        .ranker
        .rank(&owner(), /*generation*/ 1, "", &mut ranked)
        .unwrap_err();
    assert_eq!(error, "ranking query outside bounded read profile");
    let observation = fixture
        .ranker
        .rank(&owner(), /*generation*/ 1, "unseen", &mut ranked)
        .unwrap();
    assert!(!observation.applied);
    assert_eq!(ranked, original);
    assert_eq!(calls.load(Ordering::Relaxed), 0);
    assert!(fixture.ranker.cache.lock().unwrap().is_some());
    assert_eq!(
        fixture.ranker.metrics(),
        CognitiveRankerMetricsV1 {
            unsupported_abstentions: 1,
            identity_rejections: 1,
            input_rejections: 2,
            ..CognitiveRankerMetricsV1::default()
        }
    );
}

#[cfg(all(test, feature = "hia-native"))]
#[tokio::test]
async fn sqlite_context_native_order_failure_closes_ranker_without_registering_lease() {
    use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
    use codex_hepta_cognitive_store::DurableCognitiveStoreError as CognitiveStoreError;
    use codex_hepta_memory::CognitiveAccess;
    use codex_hepta_memory::CognitiveScope;
    use codex_hepta_memory::LedgerSourceKind;
    use codex_hepta_memory::MemoryDraft;
    use codex_hepta_memory::MemoryLifecycleState;
    use codex_hepta_memory::MemoryRevisionDraft;
    use codex_hepta_memory::MemoryVerification;
    use codex_hepta_memory::SourceDraft;
    use codex_hepta_paths::HeptaFleetRoot;

    use crate::cognitive_context::CognitiveContextError;
    use crate::cognitive_context::ContextPlanningHostV1;
    use crate::cognitive_context::read_with_retrieval_context_and_learning;

    for malformed in [
        MalformedLearnedOrderReply::Duplicate,
        MalformedLearnedOrderReply::OutOfRange,
        MalformedLearnedOrderReply::InvalidOrder,
    ] {
        let directory = tempfile::tempdir().unwrap();
        let fleet = directory.path().join("fleet");
        std::fs::create_dir(&fleet).unwrap();
        let fleet = std::fs::canonicalize(&fleet).unwrap();
        let layout = HeptaFleetRoot::parse(fleet)
            .unwrap()
            .layout()
            .agent(&owner());
        let store = CognitiveStore::open(&layout).await.unwrap();
        let access = CognitiveAccess::agent_private(owner());
        let scope = CognitiveScope::AgentPrivate;
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: scope.clone(),
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "native-order-failure-source".to_string(),
                    content: b"verified lemon orchard descriptions".to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await
            .unwrap();
        for name in ["alpha", "beta"] {
            store
                .remember_memory(
                    &access,
                    &MemoryDraft {
                        stable_key: name.to_string(),
                        revision: MemoryRevisionDraft {
                            scope: scope.clone(),
                            content: format!("verified lemon orchard {name}"),
                            verification: MemoryVerification::Verified,
                            lifecycle: MemoryLifecycleState::Active,
                            valid_from_unix_seconds: 100,
                            valid_to_unix_seconds: None,
                            citations: vec![citation.clone()],
                        },
                    },
                )
                .await
                .unwrap();
        }

        let baseline_plans = ContextPlanningHostV1::default();
        let baseline = read_with_retrieval_context_and_learning(
            &baseline_plans,
            &store,
            &owner(),
            /*body_generation*/ 1,
            "lemon",
            /*limit*/ 4,
            /*ranker*/ None,
            /*current_retrieval*/ None,
            /*learning_sink*/ None,
            /*request_id*/ None,
        )
        .await
        .unwrap();
        assert_eq!(baseline.items.len(), 2);
        // Positive control: the observer sees a real successful registration.
        assert_eq!(baseline_plans.test_registered_lease_count().unwrap(), 1);
        let mut fixture = fixture(&baseline.items, &[0, 10]);
        let payload_before = std::fs::read(fixture.directory.path().join("payload")).unwrap();
        let snapshot_before = std::fs::read(fixture.directory.path().join("snapshot")).unwrap();
        let calls = install_malformed_order_reply(&mut fixture, malformed);
        let failed_plans = ContextPlanningHostV1::default();
        assert_eq!(failed_plans.test_registered_lease_count().unwrap(), 0);

        // The existing Context input check still wins over ranker identity.
        let invalid = read_with_retrieval_context_and_learning(
            &failed_plans,
            &store,
            &owner(),
            /*body_generation*/ 2,
            "",
            /*limit*/ 1,
            Some(&fixture.ranker),
            /*current_retrieval*/ None,
            /*learning_sink*/ None,
            /*request_id*/ None,
        )
        .await;
        assert!(matches!(
            invalid,
            Err(CognitiveContextError::Store(CognitiveStoreError::Invalid(message)))
                if message == "context requires a 1..2048 byte query and a 1..4 result limit"
        ));
        assert_eq!(calls.load(Ordering::Relaxed), 0);
        assert_eq!(
            fixture.ranker.metrics(),
            CognitiveRankerMetricsV1::default()
        );
        assert!(fixture.ranker.cache.lock().unwrap().is_some());
        assert_eq!(failed_plans.test_registered_lease_count().unwrap(), 0);

        for failures in [1, 2] {
            let failed = read_with_retrieval_context_and_learning(
                &failed_plans,
                &store,
                &owner(),
                /*body_generation*/ 1,
                "lemon",
                /*limit*/ 1,
                Some(&fixture.ranker),
                /*current_retrieval*/ None,
                /*learning_sink*/ None,
                /*request_id*/ None,
            )
            .await;
            assert!(matches!(
                failed,
                Err(CognitiveContextError::RankerUnavailable)
            ));
            assert_order_failure_state(&fixture, &calls, failures);
            assert_eq!(failed_plans.test_registered_lease_count().unwrap(), 0);
        }

        // A separate explicit unranked request remains available. The failed
        // ranked request above returned an error and published no context lease.
        let after = read_with_retrieval_context_and_learning(
            &baseline_plans,
            &store,
            &owner(),
            /*body_generation*/ 1,
            "lemon",
            /*limit*/ 4,
            /*ranker*/ None,
            /*current_retrieval*/ None,
            /*learning_sink*/ None,
            /*request_id*/ None,
        )
        .await
        .unwrap();
        assert_eq!(after.items, baseline.items);
        assert_eq!(failed_plans.test_registered_lease_count().unwrap(), 0);
        assert_order_failure_state(&fixture, &calls, /*failures*/ 2);
        assert_eq!(
            std::fs::read(fixture.directory.path().join("payload")).unwrap(),
            payload_before
        );
        assert_eq!(
            std::fs::read(fixture.directory.path().join("snapshot")).unwrap(),
            snapshot_before
        );
    }
}
