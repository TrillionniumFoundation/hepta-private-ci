//! Trace the existing signed admission into native terminal capture. The action,
//! Memory content, physical report and Observer are test-only.
use super::digest;
use super::id;
use super::policy::TerminalRecord;
use crate::AgentdMethod;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalPhysicalStatusV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedNativeTerminalOutcomeV1;
use crate::authbus_ingress::now_ms;
use crate::intuition_policy::shared_terminal_runtime_tests::support::artifact_owner;
use crate::native_terminal_outcome_relation_payload_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

#[path = "objective_published_bank_tests.rs"]
mod bank;
#[path = "objective_published_use_tests.rs"]
mod consumption;
#[path = "objective_published_learning_tests.rs"]
mod learning;

async fn control(state: &Arc<AgentdState>, method: AgentdMethod) -> crate::AgentRunReceipt {
    let reply = state
        .response(1, state.identity().spawn_generation, method)
        .await
        .unwrap();
    let crate::AgentdPayload::RunReceipt(receipt) = reply.payload else {
        panic!("missing lifecycle receipt");
    };
    receipt
}

struct Captured {
    capture: crate::NativeTerminalCaptureAcknowledgementV1,
    signed: TerminalRecord,
    handle: crate::SharedTerminalRuntimeHandleV1,
    policy: codex_hepta_contracts::Sha256Digest,
    cancellation: CancellationToken,
    actor: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
    head: Digest32,
}

async fn compare(
    frozen: &codex_hepta_learning_artifacts::LearningIterationSnapshotV1,
    profile: &codex_hepta_bellman_operator::TerminalCellProfileV1,
    fit: &crate::AgentdSelectedForecastV1,
    case: super::Case,
    storage: &std::path::Path,
) -> (
    codex_hepta_learning_artifacts::LearningIterationObservationV1,
    Digest32,
) {
    use crate::AgentdForecastTrialV1;
    use codex_hepta_learning_artifacts::LearningEvaluationDispositionV1 as Disposition;
    use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Obs;
    let run = crate::selected_forecast_probe_v1(frozen).unwrap();
    assert_ne!(run, frozen.request.source_run_id);
    let super::Active {
        fixture,
        sink,
        retained,
        status,
        event,
        client,
        owner,
        cancellation,
        server,
    } = super::begin(case, Some(&run))
        .await
        .expect("dedicated signed trial");
    assert_eq!(status.run_id, run.as_str());
    let decision = retained.prepared.production_decision().unwrap();
    let (reference_model, before) = retained.prepared.selected_forecast_reference().unwrap();
    let request = &frozen.request;
    let training = frozen.receipts.last().unwrap();
    let ledger = sink.with_writer(|w| w.snapshot()).unwrap().unwrap();
    let [first] = ledger.records() else {
        panic!("expected one committed decision")
    };
    let LedgerEvent::AuthenticatedDecisionV2(actual) = &first.event else {
        panic!("missing original decision")
    };
    let mut actions = profile.action_ids.clone();
    actions.sort();
    let mut offered = decision.candidate_ids.clone();
    offered.sort();
    assert_eq!(run, decision.episode_id);
    assert!(
        reference_model == request.selected_bundle.components.heads,
        "scoring model"
    );
    assert!(
        decision.objective_digest == request.envelope.objective_digest,
        "objective"
    );
    assert!(
        decision.run_snapshot_digest == profile.run_snapshot_digest,
        "run snapshot"
    );
    assert!(
        profile.unit_profile_digest == crate::selected_success_unit_v1(),
        "unit"
    );
    assert!(fit.observation == training.observation, "training");
    assert!(
        training.evidence_digest == fit.artifact.artifact_digest,
        "artifact"
    );
    assert_eq!(actions, offered);
    assert!(before <= 1u64 << 32, "range");
    assert!(actual.record_id == decision.record_id, "id");
    assert!(
        actual.support_digest == decision.support_digest,
        "decision support"
    );
    assert!(
        actual.selected_candidate_id == decision.selected_candidate_id,
        "chosen"
    );
    // The writer normalizes order. The original signing request appends the abstention sentinel last.
    assert_ne!(actual.candidate_ids, decision.candidate_ids);
    assert_eq!(actual.candidate_ids, offered);
    assert!(actual.policy_digest == decision.policy_digest, "policy");
    let mut other = profile.clone();
    other.action_ids[0] = id("substitute");
    assert!(AgentdForecastTrialV1::open(frozen, &other, fit, &retained.prepared, &sink).is_err());
    let mut other = profile.clone();
    other.unit_profile_digest = digest("unspecified.utility");
    assert!(AgentdForecastTrialV1::open(frozen, &other, fit, &retained.prepared, &sink).is_err());
    let trial = AgentdForecastTrialV1::open(frozen, profile, fit, &retained.prepared, &sink)
        .expect("before output");
    let (proposed, parent) = trial.forecasts();
    assert_eq!(
        proposed,
        u64::try_from(case.training_value().raw()).unwrap()
    );
    assert!(parent > 0 && parent < (1u64 << 32), "confidence {parent}");
    let path = storage.join("before-observation");
    let mut file = std::fs::File::create_new(&path).unwrap();
    std::io::Write::write_all(&mut file, trial.commitment().as_array()).unwrap();
    file.sync_all().unwrap();
    std::fs::File::open(storage).unwrap().sync_all().unwrap();
    assert_eq!(std::fs::read(&path).unwrap(), trial.commitment().as_array());
    let shadow = Box::pin(bank::prepare(
        case,
        frozen,
        profile,
        fit,
        (&retained.prepared, &sink),
        storage,
    ))
    .await;
    let (label, expected) = match case {
        super::Case::Improve | super::Case::UseCandidate => (FixedQ32::ONE, Disposition::Qualified),
        super::Case::Retain | super::Case::UseParent => (FixedQ32::ZERO, Disposition::NoUpdate),
        super::Case::Sample(sample) => {
            let label = sample.outcome(
                "B",
                run.as_str(),
                trial.commitment(),
                proposed,
                parent,
                false,
            );
            let result = if label == case.training_value() {
                Disposition::Qualified
            } else {
                Disposition::NoUpdate
            };
            (label, result)
        }
        _ => panic!("unexpected independent trial"),
    };
    let observed = observe(
        &fixture.state,
        &sink,
        retained,
        status,
        event,
        case,
        (label, None),
    )
    .await;
    assert!(
        AgentdForecastTrialV1::open(frozen, profile, fit, &observed.signed.prepared, &sink)
            .is_err()
    );
    let mut wrong = observed.capture.clone();
    wrong.intent.outcome.episode_id = frozen.request.source_run_id.clone();
    assert!(trial.read_back(&observed.handle, &wrong).await.is_err());
    let judged = trial
        .read_back(&observed.handle, &observed.capture)
        .await
        .unwrap();
    assert_eq!(
        trial
            .read_back(&observed.handle, &observed.capture)
            .await
            .unwrap(),
        judged
    );
    let Obs::Evaluation { disposition, .. } = &judged.0 else {
        panic!("missing comparison")
    };
    assert_eq!(*disposition, expected);
    assert!(!judged.1.is_zero());
    assert_eq!(std::fs::read(path).unwrap(), trial.commitment().as_array());
    if let Some(pending) = shadow {
        Box::pin(pending.verify(
            case,
            &observed,
            label,
            parent,
            &fixture.state.identity().home_root,
            storage,
        ))
        .await;
    }
    observed.cancellation.cancel();
    observed.actor.await.unwrap().unwrap();
    cancellation.cancel();
    server.await.unwrap().unwrap();
    drop((client, owner));
    judged
}

async fn observe(
    state: &Arc<AgentdState>,
    sink: &Arc<IntuitionPolicyLearningSink>,
    signed: TerminalRecord,
    attached: crate::AgentRunReceipt,
    event: Digest32,
    case: super::Case,
    (label, answer): (FixedQ32, Option<Digest32>),
) -> Captured {
    super::sample::account("label");
    let censored = case == super::Case::Censored;
    let identity = state.identity();
    let run = id(&attached.run_id);
    let read = |r: &codex_hepta_types::StableId,
                parent,
                sig: &codex_hepta_learning_ledger::SignedLearningEvidenceV1| {
        sink.witnessed_native_decision_v1(r, parent, &signed.prepared, sig)
    };
    assert!(read(&id("wrong.episode"), signed.predecessor, &signed.evidence).is_err());
    assert!(read(&run, digest("different.previous"), &signed.evidence).is_err());
    let mut wrong = signed.evidence.clone();
    wrong.signature[0] ^= 1;
    assert!(read(&run, signed.predecessor, &wrong).is_err());
    let original =
        read(&run, signed.predecessor, &signed.evidence).expect("service ledger witness");
    assert_eq!(original.decision.episode_id, run);
    let dispatched = control(
        state,
        AgentdMethod::RunMarkDispatched {
            run_id: attached.run_id.clone(),
            expected_revision: attached.revision,
        },
    )
    .await;
    let terminal = control(
        state,
        AgentdMethod::RunObserveTerminal {
            run_id: attached.run_id.clone(),
            expected_revision: dispatched.revision,
            phase: crate::AgentRunPhase::Succeeded,
            terminal_observed: true,
        },
    )
    .await;
    assert!(terminal.terminal_observed);
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(identity.fleet_root.clone()).unwrap();
    let owner_id = AgentId::parse("00000000-0000-4000-8000-000000000031").unwrap();
    super::sample::account("dispatched");
    crate::authbus_dispatch::tests::empty_schema::memory(
        fleet.layout().agent(&owner_id).cognitive_root(),
    );
    let memory_owner = Arc::new(
        CognitiveStore::open(&fleet.layout().agent(&owner_id))
            .await
            .unwrap(),
    );
    let access = CognitiveAccess::agent_private(memory_owner.owner_agent_id().clone());
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let seconds = i64::try_from(now / 1_000).expect("Unix seconds");
    let citation = memory_owner
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "signed.publication.observations".into(),
                content: b"read action completed under the published request".to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await
        .expect("source");
    let memory = memory_owner
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "signed.publication.replay".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "read action completed under the published request".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .expect("Memory");
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&identity.workspace),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "native.terminal".into(),
            artifact_consumer: identity.agent_id.clone(),
        },
        expires_at_unix_seconds: seconds + 3_600,
    };
    let first_revision = 0;
    let source = memory_owner
        .grant_shared_experience(&access, &grant, first_revision)
        .await
        .expect("explicit fixture Replay grant");

    super::sample::account("memory");
    let replay = crate::AgentdSharedReplayHostV1::new(
        Arc::clone(&memory_owner),
        grant.consumer.clone(),
        "native.terminal".into(),
        identity.agent_id.clone(),
    )
    .unwrap();
    let (bootstrap, handle) = crate::SharedTerminalRuntimeBootstrapV1::new(
        identity.agent_id.clone(),
        identity.spawn_generation,
        replay,
        Arc::clone(sink),
        artifact_owner(&identity.home_root.join("terminal-artifacts"), now),
        1,
    )
    .unwrap();
    bootstrap
        .require_policy_host(state.intuition_policy.get().unwrap())
        .unwrap();
    let cancellation = CancellationToken::new();
    let actor = tokio::spawn(
        bootstrap
            .into_owner()
            .run(Arc::clone(state), cancellation.clone()),
    );
    let observation = NativeTerminalObservationV1 {
        agent_id: identity.agent_id.clone(),
        spawn_generation: identity.spawn_generation,
        run_id: run.clone(),
        handoff_revision: attached.revision,
        context_digest: attached.context_digest.as_ref().unwrap().parse().unwrap(),
        envelope_digest: attached
            .compilation_receipt_digest
            .as_ref()
            .unwrap()
            .parse()
            .unwrap(),
        operation_id: id("signed.read"),
        native_payload_digest: digest("test payload read"),
        thread_id: id("signed.thread"),
        turn_id: id("signed.turn"),
        model: "fixture-model".into(),
        model_provider: "fixture-provider".into(),
        codex_request_digest: digest("signed.fixture.request"),
        source_admission_digest: digest("signed.fixture.source"),
        correlation_digest: digest("signed.fixture.correlation"),
        output_digest: answer
            .unwrap_or_else(|| digest("read action completed under the published request")),
        output_tokens: Some(7),
        physical_status: NativeTerminalPhysicalStatusV1::Completed,
        boundary: NativeTerminalBoundaryV1::Succeeded,
    };
    let request = |obs| Request::PrepareNativeTerminal {
        policy_id: source.policy_id().clone(),
        observation: Box::new(obs),
        decision: Box::new(original.clone()),
    };
    let mut bad = observation.clone();
    bad.context_digest = digest("unrelated.context");
    assert!(handle.call(request(bad)).await.is_err());
    let Reply::NativeTerminalPrepared(prepared) = handle
        .call(request(observation))
        .await
        .expect("published action")
    else {
        panic!("no terminal binding");
    };
    let binding = prepared.binding();
    assert_eq!(binding.run.terminal_revision, terminal.revision);
    assert_eq!(binding.decision_event_digest, event);
    assert_eq!(binding.decision_record_id, original.decision.record_id);
    let time = now_ms().unwrap();
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("published.outcome.record"),
        outcome_id: id("published.outcome"),
        episode_id: run.clone(),
        observer: signed.observer.clone(),
        observed_at: (!censored).then_some(time),
        value: (!censored).then_some(label),
        unit_profile_digest: if case.compare() {
            crate::selected_success_unit_v1()
        } else {
            digest("published.utility")
        },
        support_digest: binding.outcome_support_digest().unwrap(),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: time,
            expected_delay_profile_digest: digest("published.delay"),
            terminality: if censored {
                OutcomeTerminalityV1::Censored
            } else {
                OutcomeTerminalityV1::Terminal
            },
            censoring_reason: censored.then(|| id("no.label")),
            correction_predecessor: None,
            finalized_at: Some(time),
        },
    };
    let packet = SignedNativeTerminalOutcomeV1 {
        outcome_evidence: signed.observe("published.value", &outcome_signing_payload_v2(&outcome)),
        relation_evidence: signed.observe(
            "published.relation",
            &native_terminal_outcome_relation_payload_v1(binding, &outcome).unwrap(),
        ),
        outcome: outcome.clone(),
    };
    let mut altered = packet.clone();
    altered.relation_evidence.signature[0] ^= 1;
    assert!(
        handle
            .call(Request::CommitNativeTerminal {
                prepared: prepared.clone(),
                signed: Box::new(altered),
            })
            .await
            .is_err()
    );
    assert_eq!(
        sink.with_writer(|w| w.snapshot())
            .unwrap()
            .unwrap()
            .records()
            .len(),
        1
    );
    let bound = binding.clone();
    let intent = crate::NativeTerminalAppendIntentV1 {
        predecessor: prepared.expected_predecessor(),
        outcome: packet.outcome.clone(),
        evidence: packet.outcome_evidence.clone(),
    };
    let relation_evidence = packet.relation_evidence.clone();
    let Reply::Append(ack) = handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(packet),
        })
        .await
        .expect("witnessed outcome")
    else {
        panic!("missing append")
    };
    let snapshot = sink.with_writer(|w| w.snapshot()).unwrap().unwrap();
    let records = snapshot.records();
    assert_eq!(records.len(), 2);
    assert_eq!(records[0].event_digest, event);
    assert_eq!(records[1].event_digest, ack.event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(value) = &records[1].event else {
        panic!("expected acknowledged outcome");
    };
    assert_eq!(value.episode_id, outcome.episode_id);
    assert_eq!(value.record_id, outcome.record_id);
    assert_eq!(value.outcome_id, outcome.outcome_id);
    assert_eq!(value.observer_id, outcome.observer.principal_id);
    assert_eq!(value.value, outcome.value);
    assert_eq!(value.observed_at, outcome.observed_at);
    assert_eq!(value.censoring_reason, outcome.watermark.censoring_reason);
    assert_eq!(value.support_digest, outcome.support_digest);
    assert!(!value.authentication_digest.is_zero());
    let anchor = sink
        .with_writer(|w| w.witness_frontier())
        .unwrap()
        .unwrap()
        .anchor;
    assert_eq!(anchor.sequence, 2);
    assert_eq!(anchor.chain_digest, snapshot.head_digest);
    assert_eq!(
        original.decision.candidate_ids,
        [id("action.read"), id("abstain")]
    );
    super::sample::account("observed");
    let capture = crate::NativeTerminalCaptureAcknowledgementV1 {
        binding: bound,
        intent,
        relation_evidence,
        append: *ack,
    };

    Captured {
        capture,
        signed,
        handle,
        policy: source.policy_id().clone(),
        cancellation,
        actor,
        head: anchor.chain_digest,
    }
}

pub(super) async fn finish(
    state: &Arc<AgentdState>,
    sink: &Arc<IntuitionPolicyLearningSink>,
    signed: TerminalRecord,
    attached: crate::AgentRunReceipt,
    event: Digest32,
    case: super::Case,
) -> (Digest32, String) {
    let Captured {
        capture,
        signed,
        handle,
        policy,
        cancellation,
        actor,
        head,
    } = observe(
        state,
        sink,
        signed,
        attached,
        event,
        case,
        (case.training_value(), None),
    )
    .await;
    let training = learning::exercise(
        state,
        handle,
        policy,
        signed,
        capture,
        Arc::new(sink.with_writer(|w| w.verifier().clone()).unwrap()),
        case,
    )
    .await;
    cancellation.cancel();
    actor.await.unwrap().unwrap();
    (head, training)
}

// Run the same native test binary as a separate reader after the writer drops.
// Only the expected binding and acknowledged frontier are supplied by the parent.
pub(super) fn inspect_child() -> bool {
    let Some(path) = std::env::var_os("HEPTA_PUBLISHED_TEST_LEDGER") else {
        return false;
    };
    let head: Digest32 = std::env::var("HEPTA_PUBLISHED_TEST_HEAD")
        .unwrap()
        .parse()
        .unwrap();
    let expected = std::env::var("HEPTA_PUBLISHED_TEST_EPISODE").unwrap();
    let censored = std::env::var("HEPTA_PUBLISHED_TEST_CENSORED").unwrap() == "yes";
    let inspect = |anchor| {
        codex_hepta_learning_ledger::inspect_ledger(
            std::fs::File::open(&path).unwrap(),
            digest("binding:state-admission-lock"),
            64,
            codex_hepta_learning_ledger::LedgerAnchor {
                sequence: 2,
                chain_digest: anchor,
            },
        )
    };
    assert!(inspect(digest("different.frontier")).is_err());
    let snapshot = inspect(head).unwrap();
    assert_eq!(snapshot.head_digest, head);
    let records = snapshot.records();
    assert_eq!(records.len(), 2);
    let LedgerEvent::AuthenticatedDecisionV2(decision) = &records[0].event else {
        panic!("no original signed action");
    };
    let LedgerEvent::AuthenticatedOutcomeV2(result) = &records[1].event else {
        panic!("missing Observation");
    };
    assert_eq!(decision.episode_id, id(&expected));
    assert_eq!(decision.episode_id, result.episode_id);
    if expected.starts_with("sample.") {
        assert!(!censored);
        let a = result.value.unwrap();
        assert!(a == FixedQ32::ONE || a == FixedQ32::ZERO);
    } else {
        assert_eq!(result.value, (!censored).then_some(FixedQ32::ONE));
    }
    assert_eq!(result.observed_at.is_none(), censored);
    assert_eq!(result.censoring_reason.is_some(), censored);
    learning::recover(
        std::path::Path::new(&path).parent().unwrap(),
        id(&expected),
        records[1].event_digest,
        censored,
        result.value,
    );
    println!("witnessed terminal read {head}");
    true
}

pub(super) fn check_child(
    path: &std::path::Path,
    head: Digest32,
    training: &str,
    run: &str,
    censored: bool,
    test: &str,
) {
    let before = || {
        let dir = path.parent().unwrap();
        [
            "ledger",
            "witness",
            "training",
            "training-witness",
            "candidate",
            "before-observation",
            "chosen",
            "handoff",
            "answer",
            "use-ledger",
            "bank-plan",
            "bank-observation",
            "bank-first",
            "bank-replica",
        ]
        .map(|name| match std::fs::read(dir.join(name)) {
            Ok(data) => Some(data),
            Err(error)
                if matches!(
                    name,
                    "candidate"
                        | "before-observation"
                        | "chosen"
                        | "handoff"
                        | "answer"
                        | "use-ledger"
                        | "bank-plan"
                        | "bank-observation"
                        | "bank-first"
                        | "bank-replica"
                ) && error.kind() == std::io::ErrorKind::NotFound =>
            {
                None
            }
            Err(error) => panic!("failed to read {name}: {error}"),
        })
    };
    let original = before();
    let child = std::process::Command::new(std::env::current_exe().unwrap())
        .arg("--exact")
        .arg(test)
        .arg("--nocapture")
        .env("HEPTA_PUBLISHED_TEST_LEDGER", path)
        .env("HEPTA_PUBLISHED_TEST_HEAD", head.to_string())
        .env("HEPTA_PUBLISHED_TEST_EPISODE", run)
        .env("HEPTA_PUBLISHED_TEST_TRAINING", training)
        .env(
            "HEPTA_PUBLISHED_TEST_CENSORED",
            if censored { "yes" } else { "no" },
        )
        .output()
        .expect("read-only process");
    assert!(
        child.status.success(),
        "{}",
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        String::from_utf8_lossy(&child.stdout).contains(&format!("witnessed terminal read {head}"))
    );
    if run.starts_with("sample.") {
        let stdout = String::from_utf8(child.stdout).unwrap();
        let lines = stdout
            .lines()
            .filter(|s| s.starts_with("FROZEN "))
            .collect::<Vec<_>>();
        assert_eq!(lines.len(), 1);
        println!("{}", lines[0]);
        let reports: Vec<_> = stdout
            .lines()
            .filter(|s| s.starts_with("SHADOW "))
            .collect();
        if path
            .parent()
            .unwrap()
            .join("bank-plan")
            .try_exists()
            .unwrap()
        {
            assert_eq!(reports.len(), 1);
            println!("{}", reports[0]);
        } else {
            assert!(reports.is_empty());
        }
    }
    assert_eq!(before(), original);
}
