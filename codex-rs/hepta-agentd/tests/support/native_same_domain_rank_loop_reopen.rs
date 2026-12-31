//! Qualification of the normal public Agentd restart path, not an inspect host.
//! The existing Cognitive/Automation/App Server owners reopen after retirement.
//! No learning sink, effect host, Observer, registry writer or model turn is added.
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveRetrievalMode;
use codex_hepta_agentd::CurrentCognitiveSelectionTrust;
use codex_hepta_agentd::CurrentMemoryRetrievalContext;
use codex_hepta_agentd::PinnedCognitiveRanker;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::TestResult;
use super::evaluation;
use super::registry;
use super::wire;
use super::wire::Wire;

// These assertions return through the original runtime-retirement path. A
// panic would otherwise drop a live JoinHandle before its owner lock is joined.
macro_rules! check {
    ($condition:expr) => {
        if !$condition {
            return Err(
                concat!("cold public-context check failed: ", stringify!($condition)).into(),
            );
        }
    };
}

pub(super) struct SelectionCurrent {
    pub path: PathBuf,
    pub expected: Digest32,
    pub root: LearningTrustRootV1,
}

impl CurrentCognitiveSelectionTrust for SelectionCurrent {
    fn current(&self) -> Result<ActivatedLearningTrustV1, String> {
        let claim =
            wire::read_pinned(&self.path, self.expected).map_err(|error| error.to_string())?;
        let distribution =
            SignedLearningTrustDistributionV1::read(&claim).map_err(|error| error.to_string())?;
        let now = evaluation::clock().map_err(|error| error.to_string())?;
        activate_learning_trust(&self.root, distribution, None, now.evidence_unix_micros())
            .map_err(|error| error.to_string())
    }
}

struct RetainedRetrievalCurrent {
    owner: AgentId,
    generation: u64,
    context: RetrievalExecutionContextV1,
}

impl CurrentMemoryRetrievalContext for RetainedRetrievalCurrent {
    fn current(
        &self,
        owner: &AgentId,
        generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || generation != self.generation {
            return Err("retained retrieval context belongs to another admitted host".into());
        }
        self.context.validate().map_err(|error| error.to_string())?;
        Ok(self.context.clone())
    }
}

fn config(root: &Path, record: &AgentRecord, generation: u64) -> TestResult<AgentdConfig> {
    Ok(AgentdConfig::load(
        root.join("fleet"),
        record.manifest.agent_id.clone(),
        generation,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        record.manifest.workspace.as_path().to_path_buf(),
    )?)
}

fn load(
    config: &AgentdConfig,
    root: &Path,
    publication: &registry::Published,
    selected: &VerifiedSelfEvolutionSelectionV1,
    selection_current: Arc<dyn CurrentCognitiveSelectionTrust>,
) -> TestResult<Arc<PinnedCognitiveRanker>> {
    Ok(config.load_evaluated_cognitive_ranker(
        File::open(publication.snapshot(root))?,
        File::open(publication.payload(root))?,
        PinnedCandidateSpec {
            registry_receipt: publication.receipt,
            manifest: publication.manifest.clone(),
        },
        publication.pin.clone(),
        registry::current_view(root, publication)?,
        selected.clone(),
        selection_current,
    )?)
}

fn executable() -> TestResult<PathBuf> {
    let executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(Some("codex-rs/cli"), Path::new("codex"))?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    if !executable.is_absolute() || !executable.is_file() {
        return Err(
            "cold qualification requires the same actual source-built Codex executable".into(),
        );
    }
    Ok(executable)
}

#[allow(clippy::too_many_arguments)]
pub(super) async fn query(
    original_root: &Path,
    owner: &AgentId,
    publication: &registry::Published,
    selected: &VerifiedSelfEvolutionSelectionV1,
    selection_current: Arc<SelectionCurrent>,
    context: RetrievalExecutionContextV1,
    original_body: u64,
    query: &str,
    expected: &[CognitiveContextItem],
) -> TestResult<Value> {
    let fleet = FleetRegistry::open_existing(HeptaFleetRoot::parse(original_root.join("fleet"))?)?;
    let record = fleet.load_agent(owner)?;
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Stopped);
    let before_generation = record.lifecycle.generation;
    let model_generation = selected.receipt().candidate_generation.get();
    let artifacts = original_root.join("evaluated-ranker");
    let starting =
        fleet.compare_and_transition(owner, before_generation, AgentLifecycle::Starting)?;
    let first = config(original_root, &record, starting.generation)?;
    // A second daemon cannot acquire the same domain while the admitted config
    // holds its original owner lock; no second runtime or store is started.
    assert!(config(original_root, &record, starting.generation).is_err());
    assert!(config(original_root, &record, original_body).is_err());
    assert!(config(original_root, &record, model_generation).is_err());
    let mut wrong_pin = publication.pin.clone();
    wrong_pin.generation = Generation::new(starting.generation)?;
    assert!(
        first
            .load_evaluated_cognitive_ranker(
                File::open(publication.snapshot(&artifacts))?,
                File::open(publication.payload(&artifacts))?,
                PinnedCandidateSpec {
                    registry_receipt: publication.receipt,
                    manifest: publication.manifest.clone()
                },
                wrong_pin,
                registry::current_view(&artifacts, publication)?,
                selected.clone(),
                selection_current.clone(),
            )
            .is_err()
    );
    // Real Fleet cancellation, not an invented host/model number. The original
    // config keeps its lock but must reject its now-stale Starting admission.
    let cancelled =
        fleet.compare_and_transition(owner, starting.generation, AgentLifecycle::Stopped)?;
    assert!(
        load(
            &first,
            &artifacts,
            publication,
            selected,
            selection_current.clone()
        )
        .is_err()
    );
    drop(first);
    let restarted =
        fleet.compare_and_transition(owner, cancelled.generation, AgentLifecycle::Starting)?;
    let config = config(original_root, &record, restarted.generation)?;
    let identity = config.identity().clone();
    assert_ne!(identity.spawn_generation, model_generation);
    // The compatibility loader still enforces its old combined identity.
    assert!(
        registry::load(
            &artifacts,
            publication,
            owner.clone(),
            identity.spawn_generation,
            selected
        )
        .is_err()
    );
    let ranker = load(
        &config,
        &artifacts,
        publication,
        selected,
        selection_current.clone(),
    )?;
    assert_eq!(ranker.metrics(), Default::default());
    let current: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(RetainedRetrievalCurrent {
        owner: owner.clone(),
        generation: identity.spawn_generation,
        context,
    });
    let config = config
        .with_cognitive_ranker(Arc::clone(&ranker))?
        .with_cognitive_retrieval_mode(CognitiveRetrievalMode::HnmfRequired)
        .with_cognitive_retrieval_context(current)?;
    // The original config.toml remains untouched. No inference request is sent.
    codex_utils_home_dir::set_process_codex_home_override(AbsolutePathBuf::from_absolute_path(
        identity.home_root.clone(),
    )?)?;
    let mut runtime = tokio::task::spawn_local(codex_hepta_agentd::run(
        config,
        Arg0DispatchPaths {
            codex_self_exe: Some(executable()?),
            ..Arg0DispatchPaths::default()
        },
    ));
    let client = AgentdClient::new(
        identity.control_socket.clone(),
        owner.clone(),
        identity.spawn_generation,
    )?;
    let result: TestResult<Value> = async {
        let mut promoted = false;
        let mut last_health = None;
        let mut last_error = None;
        tokio::time::timeout(Duration::from_secs(10), async {
            loop {
                if runtime.is_finished() { return Err("cold original runtime exited before readiness".into()); }
                match client.health().await {
                    Ok(health) => {
                        last_health = Some(health.clone());
                        last_error = None;
                        if health.promotion_ready && !promoted {
                            fleet.compare_and_transition(owner, identity.spawn_generation, AgentLifecycle::Running)?;
                            promoted = true;
                        }
                        if health.ready { return Ok::<_,Box<dyn std::error::Error+Send+Sync>>(()); }
                    }
                    Err(error) => last_error = Some(error.to_string()),
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }).await.map_err(|error| format!("cold original 10s readiness failed: {error}; {last_health:?}; {last_error:?}"))??;
        let observed = client.cognitive_context(query.to_owned(), 2).await?;
        check!(observed.items == expected);
        check!(observed.omitted_records == 0);
        check!(observed.plan.as_ref().is_some_and(|plan| plan.read_allowed));
        let revalidated = client.revalidate_cognitive_context(&observed).await?;
        check!(revalidated.verified_item_count == 2);
        check!(revalidated.snapshot_digest == observed.snapshot_digest);
        check!(revalidated.read_digest == observed.read_digest);
        let positive_metrics = ranker.metrics();
        check!(positive_metrics.rankings_applied > 0);
        check!(positive_metrics.unsupported_abstentions == 0);
        check!(positive_metrics.current_view_failures == 0);
        check!(positive_metrics.revalidation_failures == 0);
        check!(positive_metrics.prediction_failures == 0);
        check!(positive_metrics.ranker_unavailable == 0);
        check!(positive_metrics.identity_rejections == 0);
        check!(positive_metrics.input_rejections == 0);
        let mut changed = observed.clone();
        changed.items[0].revision = changed.items[0].revision.checked_add(1).ok_or("revision overflow")?;
        check!(client.revalidate_cognitive_context(&changed).await.is_err());
        check!(AgentdClient::new(identity.control_socket.clone(), owner.clone(), original_body)?.cognitive_context(query.to_owned(), 2).await.is_err());
        check!(AgentdClient::new(identity.control_socket.clone(), owner.clone(), model_generation)?.cognitive_context(query.to_owned(), 2).await.is_err());
        let wrong_owner = AgentId::parse("00000000-0000-4000-8000-000000000099")?;
        check!(AgentdClient::new(identity.control_socket.clone(), wrong_owner, identity.spawn_generation)?.cognitive_context(query.to_owned(), 2).await.is_err());
        // Only the independently supplied host-trust fixture changes. The
        // model/Artifacts/Ledgers/CAS remain byte-identical. Restore its bytes
        // to prove that the failed ranker cache cannot revive via its old Arc.
        let current_bytes = std::fs::read(&selection_current.path)?;
        std::fs::write(&selection_current.path, b"host-current-trust-revoked\n")?;
        let rejected = client.cognitive_context(query.to_owned(), 2).await.is_err();
        std::fs::write(&selection_current.path, current_bytes)?;
        check!(rejected);
        check!(client.cognitive_context(query.to_owned(), 2).await.is_err());
        check!(ranker.metrics().revalidation_failures >= 1);
        check!(ranker.metrics().ranker_unavailable >= 1);
        Ok(json!({"body_generation":identity.spawn_generation,"model_generation":model_generation,
            "observed_items":observed.items,"snapshot_digest":observed.snapshot_digest,"read_digest":observed.read_digest,
            "positive_rank_calls":positive_metrics.rankings_applied,"exact_memory_context_revalidated":true,
            "same_domain_parallel_writer_rejected":true,"stale_config_rejected":true,"wrong_model_pin_rejected":true,
            "legacy_loader_preserved":true,"old_body_rejected":true,"model_as_body_rejected":true,
            "wrong_owner_client_rejected":true,"changed_revision_rejected":true,
            "changed_current_trust_rejected":true,"old_ranker_arc_not_revived":true,
            "cancelled_prelaunch_generation":starting.generation,"fleet_before":before_generation}))
    }.await;
    // The original runtime task host owns cancellation and joining. No new
    // abort/kill policy is introduced, and no unobserved provider work exists.
    let retirement: TestResult<()> = async {
        let current = fleet.load_agent(owner)?.lifecycle;
        let ending = match current.lifecycle {
            AgentLifecycle::Running => {
                fleet.compare_and_transition(owner, current.generation, AgentLifecycle::Draining)?
            }
            AgentLifecycle::Starting | AgentLifecycle::Draining => current,
            other => {
                return Err(
                    format!("unexpected cold lifecycle before retirement: {other:?}").into(),
                );
            }
        };
        if ending.lifecycle == AgentLifecycle::Draining {
            super::host::drain_current_runtime(&identity).await?;
        }
        fleet.compare_and_transition(owner, ending.generation, AgentLifecycle::Stopped)?;
        match (&mut runtime).await? {
            Err(AgentdError::GenerationFenced(_)) => {}
            other => {
                return Err(format!(
                    "cold runtime retirement was not the original generation fence: {other:?}"
                )
                .into());
            }
        }
        Ok(())
    }
    .await;
    if let Err(error) = retirement {
        return Err(
            format!("cold owner retirement failed: {error}; query outcome: {result:?}").into(),
        );
    }
    let final_state = fleet.load_agent(owner)?.lifecycle;
    assert_eq!(final_state.lifecycle, AgentLifecycle::Stopped);
    super::host::require_runtime_owner_locks_released(&identity)?;
    let mut result = result?;
    result["fleet_after"] = json!(final_state.generation);
    result["original_owner_lock_released"] = json!(true);
    result["normal_owner_domains_reopened"] = json!([
        "Fleet lifecycle",
        "Cognitive SQLite",
        "Automation SQLite",
        "App Server home"
    ]);
    Ok(result)
}
