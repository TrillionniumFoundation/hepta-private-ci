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

use super::*;
use pretty_assertions::assert_eq;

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
        FixtureLineage::Root => (
            Generation::new(/*value*/ 1).unwrap(),
            hash("fixture-dataset"),
            None,
        ),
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
        std::sync::atomic::AtomicBool::new(/*v*/ false),
        std::sync::atomic::AtomicU64::new(/*v*/ 0),
    ));
    let selected = PinnedCandidateSpec {
        registry_receipt,
        manifest,
    };
    let ranker = Arc::new(
        PinnedCognitiveRanker::load(
            owner(),
            /*body_generation*/ 1,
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
            let call = self
                .calls
                .fetch_add(/*val*/ 1, std::sync::atomic::Ordering::SeqCst);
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
        calls: std::sync::atomic::AtomicU64::new(/*v*/ 0),
        restore: std::sync::atomic::AtomicBool::new(/*v*/ false),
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
    let error = ranker
        .rank(&owner(), /*generation*/ 1, "lemon", &mut records)
        .unwrap_err();
    assert!(
        error.contains("not eligible"),
        "actual CURRENT lineage must refuse: {error}"
    );
    assert_eq!(records, original);
    current
        .restore
        .store(/*val*/ true, std::sync::atomic::Ordering::SeqCst);
    assert!(
        ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut records)
            .is_err()
    );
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
        .store(/*val*/ true, std::sync::atomic::Ordering::SeqCst);
    assert!(
        fixture
            .ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
            .is_err()
    );
    assert_eq!(ranked, original);
    fixture
        .view
        .1
        .store(/*val*/ false, std::sync::atomic::Ordering::SeqCst);
    assert!(
        fixture
            .ranker
            .rank(&owner(), /*generation*/ 1, "lemon", &mut ranked)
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
    drop(codex_utils_path::create_private_state_directory(&fleet).unwrap());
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
    let root = {
        // Keep this positive owner fixture independent of the runner's inherited ACL.
        let private = root.join("private-fixture");
        drop(
            codex_utils_path::open_private_state_directory(&private)
                .expect("new private fixture root"),
        );
        private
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
