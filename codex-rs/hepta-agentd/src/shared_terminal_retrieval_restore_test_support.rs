//! Close the original Ledger and source Memory owners before reopening them.
//! Source Memory reopens its registered source-agent database after the old
//! connection pool has closed. Dataset-only callers keep a fresh unused artifact
//! fixture; publication recovery separately anchors the original artifacts.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::CognitiveRetrievalLearningSink;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::cognitive_retrieval_learning::tests::activated_trust;
use crate::intuition_policy::shared_terminal_runtime_tests::capture::support::Capture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::artifact_owner;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;

use super::super::RetrievalCapture;

fn directory(path: &Path) -> File {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
            .expect("directory")
    }
    #[cfg(not(windows))]
    {
        File::open(path).expect("directory")
    }
}

pub(super) fn recover_writer(
    root: &Path,
    ledger_name: &str,
    witness_name: &str,
    binding: Digest32,
    trust: ActivatedLearningTrustV1,
) -> LedgerWriter {
    let open = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join(name))
            .expect("open original durable file without creation")
    };
    let witness = LedgerWitnessStore::recover(open(witness_name), binding)
        .expect("recover original witness history");
    let frontier = witness.frontier().expect("actual recovered acknowledgment");
    let recovery = if frontier.anchor.sequence == 0 {
        LedgerRecovery::Unacknowledged
    } else {
        LedgerRecovery::Acknowledged(frontier.anchor)
    };
    let ledger = DurableLedger::recover(open(ledger_name), binding, 64, recovery)
        .expect("recover original durable records at witnessed anchor");
    let parent = directory(root);
    LedgerWriter::from_durable(ledger, witness, trust, &parent, &parent)
        .expect("fresh sole owner of the original ledger and witness")
}

pub(super) async fn cold_reopen(
    fixture: RetrievalCapture,
    task: JoinHandle<Result<(), AgentdError>>,
    attach_retrieval: bool,
) -> RetrievalCapture {
    cold_reopen_with_artifacts(fixture, task, attach_retrieval, |root, at| {
        artifact_owner(&root.join("cold-dataset-only-artifacts"), at)
    })
    .await
}

pub(super) async fn cold_reopen_with_artifacts(
    fixture: RetrievalCapture,
    task: JoinHandle<Result<(), AgentdError>>,
    attach_retrieval: bool,
    artifacts: impl FnOnce(&Path, u64) -> codex_hepta_learning_artifacts::LearningArtifactOwnerService,
) -> RetrievalCapture {
    fixture.capture.fixture.cancellation.cancel();
    task.await
        .expect("old actor join")
        .expect("old actor closed");
    let physical = fixture.bytes();
    let RetrievalCapture {
        capture,
        retrieval_root,
        sink,
        input,
    } = fixture;
    let Capture {
        fixture,
        source: source_use,
        access,
        grant,
        original,
        observation,
    } = capture;
    let Fixture {
        root,
        registry,
        identity,
        config,
        state,
        learning,
        signing,
        source,
        handle,
        cancellation,
        owner,
    } = fixture;
    let source_agent_id = source.owner_agent_id().clone();
    let source_record = registry
        .load_agent(&source_agent_id)
        .expect("original registered source Memory owner");
    let source_path = source.path().to_path_buf();
    let old_source = Arc::downgrade(&source);
    let old_learning = Arc::downgrade(&learning);
    let old_retrieval = Arc::downgrade(&sink);
    let old_state = Arc::downgrade(&state);
    assert!(
        owner.is_none(),
        "the original actor actually ran and shut down"
    );
    drop((config, state, learning, sink, handle, cancellation, owner));
    assert!(
        old_learning.upgrade().is_none(),
        "old learning writer is fully closed"
    );
    assert!(
        old_retrieval.upgrade().is_none(),
        "old retrieval writer is fully closed"
    );
    assert!(
        old_state.upgrade().is_none(),
        "no old state grants currentness"
    );

    let source = Arc::try_unwrap(source)
        .unwrap_or_else(|_| panic!("all old source Memory handles are released"));
    source.close().await;
    assert!(
        old_source.upgrade().is_none(),
        "no old source Memory Arc survives the closed pool"
    );
    assert!(
        source_path.is_file(),
        "recovery opens the existing source database without replacing it"
    );
    let source = Arc::new(
        CognitiveStore::open(&source_record.layout)
            .await
            .expect("reopen the original source Memory after pool closure"),
    );
    assert_eq!(source.owner_agent_id(), &source_agent_id);
    assert_eq!(source.path(), source_path.as_path());

    let learning = Arc::new(IntuitionPolicyLearningSink::new(recover_writer(
        &root.path().join("learning"),
        "ledger",
        "witness",
        digest("native-ledger-binding"),
        signing.activated_trust.clone(),
    )));
    let sink = Arc::new(CognitiveRetrievalLearningSink::new(recover_writer(
        retrieval_root.path(),
        "learning.ledger",
        "learning.witness",
        digest("retrieval-ledger-distinct-from-learning"),
        activated_trust(),
    )));
    let mut lifecycle = registry
        .load_agent(&identity.agent_id)
        .expect("original registered consumer")
        .lifecycle;
    assert_eq!(lifecycle.lifecycle, AgentLifecycle::Running);
    for requested in [
        AgentLifecycle::Draining,
        AgentLifecycle::Stopped,
        AgentLifecycle::Starting,
    ] {
        lifecycle = registry
            .compare_and_transition(&identity.agent_id, lifecycle.generation, requested)
            .expect("supervisor-owned durable restart transition");
    }
    let generation = lifecycle.generation;
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            generation,
            Arc::clone(&signing.verifier),
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: digest("native-policy-profile"),
                policy_digest: digest("native-policy"),
                policy_generation: codex_hepta_intuition::PolicyGeneration::new(1)
                    .expect("original generation"),
                objective_class_digest: digest("native-objective-class"),
                model_artifact_digest: digest("native-model"),
                scorer_contract_digest: digest("native-scorer"),
                calibration_artifact_digest: digest("native-calibration"),
                ood_artifact_digest: digest("native-ood"),
                risk_rule_digest: digest("native-risk-rule"),
                rng_owner_digest: None,
            },
            Arc::clone(&learning),
        )
        .expect("reattach the same product learning owner"),
    );
    let replay = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        FederationConsumerAccess::new(
            identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&identity.workspace),
        ),
        "native.terminal".into(),
        identity.agent_id.clone(),
    )
    .expect("fresh current owner of the original source Memory");
    let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
        identity.agent_id.clone(),
        generation,
        replay,
        Arc::clone(&learning),
        artifacts(root.path(), signing.now),
        1,
    )
    .expect("fresh actor, not a restored candidate or model");
    let mut config = AgentdConfig::load(
        identity.fleet_root.clone(),
        identity.agent_id.clone(),
        generation,
        identity.layout.home_root().to_path_buf(),
        identity.layout.run_root().to_path_buf(),
        identity.layout.home_root().to_path_buf(),
        identity.workspace.clone(),
    )
    .expect("original native configuration")
    .with_intuition_policy_host(Arc::clone(&host))
    .expect("product host")
    .with_shared_terminal_runtime(bootstrap)
    .expect("same fresh owner");
    let identity = config.identity().clone();
    let owner = config
        .take_shared_terminal_runtime()
        .expect("single transfer");
    let state = Arc::new(
        AgentdState::new(identity.clone(), registry.clone(), 16).expect("new actual Agentd state"),
    );
    state
        .intuition_policy
        .set(host)
        .map_err(|_| ())
        .expect("one product host");
    if attach_retrieval {
        state
            .cognitive_retrieval_learning
            .set(Arc::clone(&sink))
            .map_err(|_| ())
            .expect("one configured retrieval owner");
    }
    state
        .attach_cognitive_store(Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("current consumer Memory"),
        ))
        .expect("Memory attachment");
    state
        .mark_runtime_prerequisites_ready()
        .expect("actual runtime stores");
    state
        .mark_app_server_ready()
        .expect("fixture readiness notification");
    registry
        .compare_and_transition(&identity.agent_id, generation, AgentLifecycle::Running)
        .expect("restarted consumer is running");
    state
        .refresh_generation()
        .expect("new current Fleet generation");
    let restored = RetrievalCapture {
        capture: Capture {
            fixture: Fixture {
                root,
                registry,
                identity,
                config,
                state,
                learning,
                signing,
                source,
                handle,
                cancellation: CancellationToken::new(),
                owner: Some(owner),
            },
            source: source_use,
            access,
            grant,
            original,
            observation,
        },
        retrieval_root,
        sink,
        input,
    };
    assert_eq!(
        restored.bytes(),
        physical,
        "cold recovery did not repair or append a file"
    );
    restored
}
