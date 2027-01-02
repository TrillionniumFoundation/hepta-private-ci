//! Same-domain qualification through the existing physical product and owners.
//! Controlled fixture labels are not evidence of measured user usefulness.
//! The existing public integration case remains a separate, unchanged gate.
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::ffi::OsStr;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSupportedCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableCaptureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio_util::sync::CancellationToken;

use codex_hepta_agentd::CognitiveRankEvaluationContextV1;
use codex_hepta_agentd::CognitiveRankerMetricsV1;
use codex_hepta_agentd::DecisionReplayBindingV1;
use codex_hepta_agentd::SharedRetrievalDatasetEvidenceV1;
use codex_hepta_agentd::SharedRetrievalDatasetV1;
use codex_hepta_agentd::SharedRetrievalOutcomeRelationV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedDecisionReplayBindingV1;
use codex_hepta_agentd::cognitive_action_id;
use codex_hepta_agentd::cognitive_rank_context_digest_v1;
use codex_hepta_agentd::cognitive_sensor_id;
use codex_hepta_agentd::decision_replay_binding_payload_v1;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "native_same_domain_rank_loop_cold.rs"]
mod cold;
#[path = "native_capture_effect.rs"]
mod effect;
#[path = "native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "native_same_domain_rank_loop_evaluation.rs"]
mod evaluation;
use codex_hepta_agentd as rank_product;
#[path = "native_capture_ranker_evaluation_owner.rs"]
mod evaluation_owners;
#[path = "native_capture_driver_host.rs"]
mod host;
#[path = "native_objective_product_evaluation.rs"]
mod objective_evaluation;
#[path = "native_objective_product_inputs.rs"]
mod objective_inputs;
#[path = "native_objective_product_memory.rs"]
mod objective_memory;
#[path = "native_objective_product_owner.rs"]
mod objective_owner;
#[path = "native_objective_product_policy.rs"]
mod objective_policy;
#[path = "native_objective_product_source.rs"]
mod objective_source;
#[path = "native_capture_observer.rs"]
mod observer;
#[path = "../../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "native_same_domain_rank_loop_registry.rs"]
mod registry;
#[path = "native_same_domain_rank_loop_reopen.rs"]
mod reopen;
#[path = "native_capture_durable_response.rs"]
mod response;
#[path = "native_same_domain_rank_loop_seed.rs"]
mod seed;
#[path = "native_same_domain_rank_loop_wire.rs"]
mod wire;

fn ledger_bytes(host: &host::DriverHost) -> TestResult<Vec<Vec<u8>>> {
    [
        "learning/ledger",
        "learning/witness",
        "retrieval-learning/ledger",
        "retrieval-learning/witness",
    ]
    .into_iter()
    .map(|name| std::fs::read(host.root.path().join(name)).map_err(Into::into))
    .collect()
}
fn artifact_bytes(root: &Path) -> TestResult<BTreeMap<String, Vec<u8>>> {
    fn walk(base: &Path, path: &Path, out: &mut BTreeMap<String, Vec<u8>>) -> TestResult<()> {
        for entry in std::fs::read_dir(path)? {
            let entry = entry?;
            let kind = entry.file_type()?;
            if kind.is_dir() {
                walk(base, &entry.path(), out)?;
            } else if kind.is_file() {
                out.insert(
                    entry
                        .path()
                        .strip_prefix(base)?
                        .to_string_lossy()
                        .into_owned(),
                    std::fs::read(entry.path())?,
                );
            } else {
                return Err("unexpected fixture entry".into());
            }
        }
        Ok(())
    }
    let mut out = BTreeMap::new();
    walk(root, root, &mut out)?;
    Ok(out)
}

#[derive(Debug, Eq, PartialEq)]
enum RetainedEntry {
    File { mode: u32, bytes: Vec<u8> },
    Directory { mode: u32 },
    Symlink { mode: u32, target: Vec<u8> },
    Socket { mode: u32 },
}

// Compare the original fixture's actual filesystem after its owners stop.
// A retained Unix socket is an endpoint inode, not a regular-file substitute.
// Symlinks retain their exact link bytes and are never followed by this walk.
fn retained_entries(root: &Path) -> TestResult<BTreeMap<Vec<u8>, RetainedEntry>> {
    fn walk(
        base: &Path,
        path: &Path,
        entries: &mut BTreeMap<Vec<u8>, RetainedEntry>,
    ) -> TestResult<()> {
        for entry in std::fs::read_dir(path)? {
            let path = entry?.path();
            let metadata = std::fs::symlink_metadata(&path)?;
            let mode = metadata.permissions().mode();
            let kind = metadata.file_type();
            let value = if kind.is_dir() {
                walk(base, &path, entries)?;
                RetainedEntry::Directory { mode }
            } else if kind.is_file() {
                RetainedEntry::File {
                    mode,
                    bytes: std::fs::read(&path)?,
                }
            } else if kind.is_symlink() {
                RetainedEntry::Symlink {
                    mode,
                    target: std::fs::read_link(&path)?.as_os_str().as_bytes().to_vec(),
                }
            } else if kind.is_socket() {
                RetainedEntry::Socket { mode }
            } else {
                return Err("unexpected retained fixture entry type".into());
            };
            entries.insert(
                path.strip_prefix(base)?.as_os_str().as_bytes().to_vec(),
                value,
            );
        }
        Ok(())
    }
    let mut entries = BTreeMap::new();
    walk(root, root, &mut entries)?;
    Ok(entries)
}

fn entry_identity(entry: Option<&RetainedEntry>) -> Value {
    match entry {
        None => Value::Null,
        Some(RetainedEntry::File { mode, bytes }) => {
            json!({"kind":"file","mode":mode,"bytes":bytes.len(),"sha256":Digest32::of_bytes(bytes).to_string()})
        }
        Some(RetainedEntry::Directory { mode }) => json!({"kind":"directory","mode":mode}),
        Some(RetainedEntry::Symlink { mode, target }) => {
            json!({"kind":"symlink","mode":mode,"target_bytes":target})
        }
        Some(RetainedEntry::Socket { mode }) => json!({"kind":"socket","mode":mode}),
    }
}

// Reopening a real Agentd is not an inspect-only host: the existing Fleet,
// Cognitive, Automation and App Server owners may write their original roots.
// Every other path, including both Ledgers, witnesses, physical journal,
// Artifacts and holdout CAS, is compared byte-for-byte with no exception.
fn original_owner_write_set(
    root: &Path,
    layout: &codex_hepta_paths::HeptaAgentLayout,
    before: &BTreeMap<Vec<u8>, RetainedEntry>,
    after: &BTreeMap<Vec<u8>, RetainedEntry>,
) -> TestResult<Value> {
    let domains: Vec<(&str, PathBuf)> = [
        ("Fleet lifecycle and process lease", layout.run_root()),
        ("Cognitive SQLite owner", layout.cognitive_root()),
        ("Automation SQLite owner", layout.automation_root()),
        ("App Server home", layout.home_root()),
        ("Agentd and App Server logs", layout.logs_root()),
    ]
    .into_iter()
    .map(|(name, path)| Ok((name, path.strip_prefix(root)?.to_path_buf())))
    .collect::<TestResult<_>>()?;
    let sockets: Vec<PathBuf> = [layout.agentd_control_socket(), layout.app_server_socket()]
        .into_iter()
        .map(|path| path.strip_prefix(root).map(Path::to_path_buf))
        .collect::<Result<_, _>>()?;
    let config = layout
        .home_root()
        .join("config.toml")
        .strip_prefix(root)?
        .as_os_str()
        .as_bytes()
        .to_vec();
    if before.get(&config) != after.get(&config) {
        return Err("original provider configuration was rewritten".into());
    }
    let mut changes = Vec::new();
    let paths: BTreeSet<_> = before.keys().chain(after.keys()).collect();
    for path in paths {
        if before.get(path) == after.get(path) {
            continue;
        }
        let relative = Path::new(OsStr::from_bytes(path));
        let domain = domains
            .iter()
            .find(|(_, base)| relative.starts_with(base))
            .map(|(name, _)| *name)
            .or_else(|| {
                sockets
                    .iter()
                    .any(|socket| relative == socket)
                    .then_some("original control sockets")
            })
            .ok_or_else(|| {
                format!(
                    "cold normal owner wrote outside its declared domains: {}",
                    relative.display()
                )
            })?;
        changes.push(json!({"path_bytes":path,"domain":domain,"before":entry_identity(before.get(path)),"after":entry_identity(after.get(path))}));
    }
    Ok(
        json!({"schema":"qualification.same-domain-cold-observed-write-set.v1",
        "declared_domains":domains.iter().map(|(domain,path)|json!({"domain":domain,"path_bytes":path.as_os_str().as_bytes()})).collect::<Vec<_>>(),
        "observed_changes":changes,"all_other_paths_bytes_modes_equal":true,"provider_configuration_unchanged":true,
        "new_writer_domains":0,"existing_owner_domains_reopened":true}),
    )
}

async fn freeze_request(
    host: &host::DriverHost,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
) -> TestResult<Request> {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: owners::id("physical-memory-context-dataset")?,
        objective_digest: owners::digest("native-objective"),
        inclusion_policy_digest: owners::digest("actual-query-memory-original-terminal-episodes"),
    };
    let Reply::Snapshot(snapshot) = host.handle.call(Request::Snapshot).await? else {
        return Err("original Snapshot reply".into());
    };
    let evaluator = host.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan)?,
    )?;
    Ok(Request::FreezeRetrieval {
        plan,
        evidence: Box::new(SharedRetrievalDatasetEvidenceV1::new(evaluator, relations)?),
    })
}

async fn train_request(
    host: &host::DriverHost,
    dataset: Box<SharedRetrievalDatasetV1>,
) -> TestResult<Request> {
    let mut bindings = Vec::new();
    for record in host.records().await? {
        if !matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)) {
            continue;
        }
        let binding = DecisionReplayBindingV1::for_decision(
            &host.replay_source_use,
            dataset.dataset().snapshot.dataset_digest,
            &record,
        )?;
        let evidence = host.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_replay_binding_payload_v1(&binding)?,
        )?;
        bindings.push(SignedDecisionReplayBindingV1 { binding, evidence });
    }
    assert_eq!(bindings.len(), 2);
    Ok(Request::TrainRetrievalSupportedBound {
        policy_id: host.policy.clone(),
        dataset,
        profile: TerminalSupportedCellProfileV1 {
            cells: TerminalCellProfileV1 {
                artifact_id: owners::id("same-domain-next-physical-ranker")?,
                producer_id: owners::id("native-cell-producer")?,
                generation: Generation::new(4)?,
                sensor_id: cognitive_sensor_id("kumquat")?,
                objective_digest: owners::digest("native-objective"),
                run_snapshot_digest: owners::digest("native-run-snapshot"),
                unit_profile_digest: owners::digest("capture.units"),
                action_ids: host
                    .initial_recall_order
                    .iter()
                    .map(cognitive_action_id)
                    .collect::<Result<Vec<_>, _>>()?,
                minimum_samples_per_action: 1,
            },
            candidate_ids: {
                let mut ids = host
                    .initial_recall_order
                    .iter()
                    .map(cognitive_action_id)
                    .collect::<Result<Vec<_>, _>>()?;
                ids.push(owners::id("abstain")?);
                ids
            },
        },
        source_bindings: bindings,
    })
}

async fn mount_choice(
    server: &wiremock::MockServer,
    label: &str,
    output: &str,
) -> responses::ResponseMock {
    responses::mount_sse_once(
        server,
        responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta(output),
            responses::ev_assistant_message(label, output),
            responses::ev_completed(label),
        ]),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn same_query_memory_choices_reach_physical_learning_actual_evaluation_and_cold_selected_rank()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host =
        host::DriverHost::start_with_context_action_ranker(&server.uri(), seed::prepare).await?;
    assert_eq!(host.identity.spawn_generation, 3);
    assert_eq!(host.initial_recall_order.len(), 2);
    let items = host.initial_recall_order.clone();
    assert_eq!(
        host.learned_context_order,
        vec![items[1].clone(), items[0].clone()]
    );
    let actions = items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    let mut expected_candidates = actions.clone();
    expected_candidates.push(owners::id("abstain")?);
    let sensor = cognitive_sensor_id("kumquat")?;
    let ranker = Arc::clone(
        host.evaluated_ranker
            .as_ref()
            .ok_or("evaluated ranker missing")?,
    );
    let seed_root = host.root.path().join("evaluated-ranker");
    let (seed_model, seed_publication) = seed::read_seed(&seed_root)?;
    assert_eq!(
        host.ranker_payload_digest,
        Some(seed_publication.pin.payload_digest)
    );
    let seed_before = artifact_bytes(&seed_root)?;
    let artifacts_before = artifact_bytes(&host.root.path().join("artifacts"))?;
    let journal = host.root.path().join("same-domain-physical.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let cancellation = CancellationToken::new();
    let mut relations = Vec::new();
    let mut originals = Vec::new();
    let mut endpoints = Vec::new();
    let mut observers = Vec::new();
    let mut physical = Vec::new();
    for (index, target) in [(0, FixedQ32::ONE), (1, FixedQ32::ZERO)] {
        if index != 0 {
            host.admit_named_context_action("same-domain-second-original-decision", index)
                .await?;
        }
        let original = &host.original.decision;
        assert_eq!(original.candidate_ids, expected_candidates);
        assert_eq!(original.selected_candidate_id, actions[index]);
        assert_eq!(
            original.completeness.state_digest,
            Digest32::of_bytes(sensor.as_str().as_bytes())
        );
        assert_eq!(
            original.support_digest,
            cognitive_rank_context_digest_v1(&[CognitiveRankEvaluationContextV1 {
                decision_id: original.record_id.clone(),
                query: "kumquat".into(),
                items: items.clone()
            }])?
        );
        // This deterministic provider exposes the selected exact Memory action
        // in its actual output. Its independent Observer supplies fixture labels;
        // completion is not silently relabelled as measured usefulness.
        let expected = format!(
            "Original memory choice {}: {}",
            actions[index], items[index].content
        );
        let response =
            mount_choice(&server, &format!("same-domain-physical-{index}"), &expected).await;
        let observer = observer::Observer::new(
            Arc::clone(&host.signing),
            observer::ObserverMode::ExactContextChoiceFixture {
                expected: expected.clone(),
                decision_record_id: original.record_id.clone(),
                decision_support_digest: original.support_digest,
                value: target,
            },
        );
        let endpoint = endpoint::Endpoint::start(
            &host
                .root
                .path()
                .join(format!("same-domain-observer-{index}")),
            Arc::clone(&observer),
            endpoint::ReplyMode::Immediate,
        )
        .await?;
        let learning = NativeDurableTerminalLearningV1::new(
            host.handle.clone(),
            host.policy.clone(),
            host.original.clone(),
            endpoint.client(host.signing.principals[1].principal_id.clone())?,
            Duration::from_secs(5),
        )?;
        let mut request = host.request();
        request.prompt = format!(
            "Return the original admitted Memory choice {}.",
            actions[index]
        );
        assert_eq!(request.context_query.as_deref(), Some("kumquat"));
        let request_id = request.admission.request_id.clone();
        let result = host
            .driver
            .run_intelligence_with_retrieval_durable_learning(
                &mut control,
                request,
                Some(&learning),
                &cancellation,
            )
            .await?;
        assert!(result.output.succeeded());
        assert_eq!(result.output.output, expected);
        assert!(
            matches!(result.capture, NativeDurableCaptureV1::KnownCommit { .. }),
            "{}",
            response::capture_reason(&result.capture)
        );
        let before = ledger_bytes(&host)?;
        let journal_before = std::fs::read(&journal)?;
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, &request_id, &cancellation)
            .await?;
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(ledger_bytes(&host)?, before);
        assert_eq!(std::fs::read(&journal)?, journal_before);
        assert_eq!(response.requests().len(), 1);
        relations.push(relation);
        originals.push((learning, request_id, receipt));
        endpoints.push(endpoint);
        observers.push(observer);
        physical.push(response);
    }
    assert_eq!(
        ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 2,
            ..Default::default()
        }
    );
    let requests = server.received_requests().await.unwrap_or_default();
    let requests = requests
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .collect::<Vec<_>>();
    assert_eq!(requests.len(), 2);
    for request in requests {
        let body = std::str::from_utf8(&request.body)?;
        let positions = host
            .learned_context_order
            .iter()
            .map(|item| {
                body.match_indices(&item.content)
                    .map(|(offset, _)| offset)
                    .collect::<Vec<_>>()
            })
            .collect::<Vec<_>>();
        assert!(positions.iter().all(|positions| positions.len() == 1));
        assert!(positions[0][0] < positions[1][0]);
    }
    let records_before = host.records().await?;
    assert_eq!(records_before.len(), 4);
    let last = &originals.last().ok_or("final original ACK missing")?.2;
    assert_eq!(last.append.sequence.get(), 4);
    assert_eq!(last.witness.anchor.sequence, 4);
    assert_eq!(last.append.chain_digest, last.witness.anchor.chain_digest);
    let ledger_binding = last.ledger_binding_digest;
    let ledger_anchor = LedgerAnchor {
        sequence: last.witness.anchor.sequence,
        chain_digest: last.witness.anchor.chain_digest,
    };
    let expected_witness = last.witness;
    let ledger_before = ledger_bytes(&host)?;
    let journal_before = std::fs::read(&journal)?;
    let Reply::RetrievalDataset(dataset) = host
        .handle
        .call(freeze_request(&host, relations).await?)
        .await?
    else {
        return Err("real same-domain Freeze reply".into());
    };
    let history = dataset.export_history()?;
    drop(control);
    let control = DurableInferenceControl::open(&journal, 8)?;
    let mut cold_relations = Vec::new();
    for (learning, request_id, original) in &originals {
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, request_id, &cancellation)
            .await?;
        let mut expected = original.clone();
        expected.witness = expected_witness;
        assert_eq!(receipt, expected);
        cold_relations.push(relation);
    }
    let Reply::RetrievalDataset(cold_dataset) = host
        .handle
        .call(freeze_request(&host, cold_relations).await?)
        .await?
    else {
        return Err("cold original-owner Freeze reply".into());
    };
    assert_eq!(cold_dataset.export_history()?, history);
    let dataset_receipt = cold_dataset.dataset().clone();
    let Reply::Candidate(candidate) = host
        .handle
        .call(train_request(&host, cold_dataset).await?)
        .await?
    else {
        return Err("same-domain explicit supported-profile training reply".into());
    };
    let artifact = candidate.artifact().clone();
    assert_eq!(artifact.generation, Generation::new(4)?);
    assert_eq!(
        artifact.dataset_digest,
        dataset_receipt.snapshot.dataset_digest
    );
    assert_ne!(candidate.source_use_digest(), Digest32::ZERO);
    let payload = encode_tabular_payload_v1(&artifact)?;
    let loaded =
        LoadedTabularOperatorV1::from_pinned_payload(&payload, &evaluation::pin(&artifact)?)?;
    for (index, value) in [(0, FixedQ32::ONE), (1, FixedQ32::ZERO)] {
        let prediction = loaded.predict(&sensor, &actions[index])?;
        assert_eq!(
            (prediction.value, prediction.authority),
            (value, AuthorityPosture::DENY_ALL)
        );
    }
    // Mandatory abstain remains in every admitted Decision. No abstain
    // outcome was observed, so neither a cell nor a prediction is invented.
    assert!(loaded.predict(&sensor, &owners::id("abstain")?).is_err());
    // The learned table cannot silently inherit a different revision/content.
    let mut changed = items[0].clone();
    changed.revision += 1;
    assert!(
        loaded
            .predict(&sensor, &cognitive_action_id(&changed)?)
            .is_err()
    );
    assert!(
        loaded
            .predict(&cognitive_sensor_id("a different query")?, &actions[0])
            .is_err()
    );
    assert_eq!(host.records().await?, records_before);
    assert_eq!(ledger_bytes(&host)?, ledger_before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(
        artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );
    assert_eq!(artifact_bytes(&seed_root)?, seed_before);
    let Reply::Snapshot(snapshot) = host.handle.call(Request::Snapshot).await? else {
        return Err("original complete snapshot".into());
    };
    let (_, evaluation_signing) =
        evaluation_owners::signing(evaluation::clock()?.evidence_unix_micros(), 1_000);
    let evaluated = evaluation::qualify(
        &host.root.path().join("next-independent-evaluation"),
        &artifact,
        &seed_model,
        &dataset_receipt,
        &snapshot,
        "kumquat",
        &items,
        0,
        &evaluation_signing,
        true,
    )?;
    evaluated.selected.revalidate_current(
        &evaluation_signing.verifier,
        evaluation::clock()?.evidence_unix_micros(),
    )?;
    let publication = registry::publish_next(&seed_root, &seed_publication, &artifact)?;
    assert_eq!(publication.receipt.records, 3); // Registry events are not model/Fleet generations.
    let transport = tempfile::tempdir()?;
    let handoff = cold::persist(
        &transport.path().join("cold-input"),
        &evaluated,
        &dataset_receipt,
        &evaluation_signing,
        &publication,
        &host.identity.agent_id,
        "kumquat",
        &items,
        ledger_binding,
        ledger_anchor,
        host.retained_retrieval_context
            .as_ref()
            .ok_or("original retrieval context missing")?,
        host.identity.spawn_generation,
    )?;
    assert_eq!(host.records().await?, records_before);
    assert_eq!(ledger_bytes(&host)?, ledger_before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(
        artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );
    for ((endpoint, observer), response) in endpoints.into_iter().zip(observers).zip(physical) {
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        assert_eq!(response.requests().len(), 1);
        endpoint.stop().await?;
    }
    let original_layout = host.identity.layout.clone();
    let provider_requests_before_cold = server
        .received_requests()
        .await
        .ok_or("provider requests unavailable")?
        .len();
    assert_eq!(provider_requests_before_cold, 2);
    drop(control);
    drop(originals);
    drop(candidate);
    drop(dataset);
    drop(ranker);
    let original_root = host.shutdown_preserving_files().await?;
    let original_files = retained_entries(&original_root)?;
    let child = cold::run(&original_root, &handoff)?;
    assert_ne!(child["process_id"], std::process::id());
    assert_eq!(child["model_generation"], 4);
    assert!(
        child["public_context"]["positive_rank_calls"]
            .as_u64()
            .is_some_and(|n| n > 0)
    );
    assert_ne!(
        child["public_context"]["body_generation"],
        child["model_generation"]
    );
    assert_eq!(
        child["public_context"]["exact_memory_context_revalidated"],
        true
    );
    assert_eq!(
        child["public_context"]["original_owner_lock_released"],
        true
    );
    assert_eq!(child["first_action"], actions[0].as_str());
    assert_eq!(
        child["model_payload_digest"],
        Digest32::of_bytes(&payload).to_string()
    );
    assert_eq!(child["physical_requests_replayed"], 0);
    assert_eq!(child["ledger_and_holdout_bytes_unchanged"], true);
    assert_eq!(
        server
            .received_requests()
            .await
            .ok_or("provider requests unavailable")?
            .len(),
        provider_requests_before_cold
    );
    let write_set = original_owner_write_set(
        &original_root,
        &original_layout,
        &original_files,
        &retained_entries(&original_root)?,
    )?;
    wire::save(
        &transport.path().join("observed-owner-write-set.json"),
        &write_set,
    )?;
    std::fs::remove_dir_all(original_root)?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "spawned exactly by the physical same-domain parent with host-owned pins"]
async fn cold_child_reopens_admitted_host_and_revalidates_original_selection() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(cold::child()).await
}
