//! Actual typed owner chain; all identities and records remain test fixtures.

use std::fs::File;

use codex_hepta_bellman_operator::LearnedOperatorError;
use codex_hepta_bellman_operator::StrictLearnedOperatorError;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::predict_tabular_operator;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::DecisionReplayBindingV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::id;

#[tokio::test]
async fn native_original_sink_to_bound_training_publication_load_and_current_use() {
    qualify_layout(Layout::Pooled).await;
}

#[tokio::test]
async fn native_two_states_bound_replay_round_trip() {
    qualify_layout(Layout::Partitioned).await;
}

#[path = "../tests/support/terminal_kernel_worker.rs"]
mod worker;

#[tokio::test]
#[ignore = "needs explicit HEPTA_R9_WORKER to qualify native HIA kernels under the typed queue"]
async fn native_hia_bound_replay_round_trip() {
    qualify_layout(Layout::Hia).await;
}

#[path = "shared_terminal_product_test_support.rs"]
mod product;

#[tokio::test]
async fn native_v4_agentd_selected_to_bound_replay_round_trip() {
    qualify_layout(Layout::Product).await;
}

#[tokio::test]
async fn native_v4_missing_executable_cell_refuses_fit() {
    qualify_layout(Layout::Sparse).await;
}

#[tokio::test]
#[ignore = "needs explicit HEPTA_R9_WORKER for the product Selected path"]
async fn native_v4_hia_agentd_selected_to_bound_replay_round_trip() {
    qualify_layout(Layout::ProductHia).await;
}

#[path = "shared_terminal_product_event_tests.rs"]
mod events;

#[tokio::test]
#[ignore = "requires HEPTA_R9_WORKER with the per-event training protocol"]
async fn native_v4_hia_192_signed_agentd_events_round_trip() {
    qualify_layout(Layout::ProductEvents).await;
}

#[derive(Clone, Copy)]
enum Layout {
    Pooled,
    Partitioned,
    Hia,
    Product,
    Sparse,
    ProductHia,
    ProductEvents,
}

async fn qualify_layout(layout: Layout) {
    let partitioned = !matches!(layout, Layout::Pooled);
    let per_event = matches!(layout, Layout::ProductEvents);
    let executable = per_event
        || matches!(
            layout,
            Layout::Product | Layout::Sparse | Layout::ProductHia
        );
    let mut kernel = (per_event || matches!(layout, Layout::Hia | Layout::ProductHia))
        .then(worker::KernelWorker::new);
    let cases = include_str!("../tests/support/terminal_replay_v2.tsv");
    let origin = if kernel.is_some() {
        let paired = cases
            .lines()
            .filter(|s| s.starts_with("fit "))
            .collect::<Vec<_>>()
            .join("\n");
        let kind = if per_event { "events" } else { "means" };
        format!(
            "paired terminal {kind} {}",
            Digest32::of_bytes(paired.as_bytes())
        )
    } else {
        "qualification observations for fixed terminal actions".to_string()
    };
    let cheap_action = if executable { "fast" } else { "abstain" };
    let mut rows = vec![
        ("native-read", "read", FixedQ32::ONE),
        (
            if executable {
                "native-fast"
            } else {
                "native-abstain"
            },
            cheap_action,
            FixedQ32::ZERO,
        ),
    ];
    if partitioned {
        rows.push(("easy-read", "read", FixedQ32::ZERO));
        if !matches!(layout, Layout::Sparse) {
            rows.push((
                if executable {
                    "easy-fast"
                } else {
                    "easy-abstain"
                },
                cheap_action,
                FixedQ32::ONE,
            ));
        }
    }
    // Aggregate HIA starts a compiler subprocess. Complete its offline inputs
    // before issuing time-limited test evidence. Per-event HIA stays online.
    if let Some(w) = kernel.as_mut().filter(|_| !per_event) {
        // The older HIA paths exercise four aggregate outcomes.
        let mut sums = [[0_i64; 2]; 2];
        let mut n = [0_i64; 2];
        for entry in cases.lines().filter(|s| s.starts_with("fit ")) {
            let r = entry.split_ascii_whitespace().collect::<Vec<_>>();
            let label = r[3].parse::<i64>().expect("target");
            let mut xs = vec![r[4].parse().expect("gap"), label];
            xs.extend(r[5..].iter().map(|s| s.parse::<i64>().expect("facts")));
            let [k, other, cheap, slow] = w.call("train", &xs);
            assert_eq!(k, i64::from(r[2] == "hard"));
            assert_eq!(
                slow,
                (i64::from(other == label) * 50 - 1) * (FixedQ32::ONE.raw() / 50)
            );
            let a = usize::try_from(k).expect("state");
            n[a] += 1;
            sums[a][0] += cheap;
            sums[a][1] += slow;
        }
        assert_eq!(n, [48, 48]);
        for (name, action, value) in &mut rows {
            let state = usize::from(!name.starts_with("easy"));
            let arm = usize::from(*action == "read");
            // Match the production estimator's nearest-even rule including negative credits.
            let units = sums[state][arm].div_euclid(48);
            let rem = sums[state][arm].rem_euclid(48);
            let carry = rem > 24 || (rem == 24 && units.rem_euclid(2) != 0);
            *value = FixedQ32::from_raw(units + i64::from(carry));
        }
    }
    let mut fixture = if per_event {
        Fixture::for_paired_replay(product::pins()).await
    } else if executable {
        Fixture::with_pins(WitnessMode::Writable, product::pins()).await
    } else {
        Fixture::new(WitnessMode::Writable).await
    };
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let seconds = i64::try_from(now / 1_000).expect("Unix seconds");
    let citation = fixture
        .source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "native.qualification.observations".into(),
                content: origin.as_bytes().to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await
        .expect("source");
    let memory = fixture
        .source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.qualification.replay".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: origin,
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
            fixture.identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "native.terminal".into(),
            artifact_consumer: fixture.identity.agent_id.clone(),
        },
        expires_at_unix_seconds: seconds + 3_600,
    };
    let first_revision = 0;
    let source = fixture
        .source
        .grant_shared_experience(&access, &grant, first_revision)
        .await
        .expect("explicit fixture Replay grant");
    let mut states = Vec::new();
    let mut event_means = None;
    let mut predecessor = Digest32::ZERO;
    if per_event {
        let events = events::collect(&fixture, kernel.as_mut().expect("worker"), cases).await;
        states = events.receipts;
        event_means = Some(events.means);
        rows.clear();
    }
    let (expected_hard, expected_easy) = if let Some(means) = event_means {
        (means[1][1], Some(means[0][1]))
    } else {
        (rows[0].2, rows.get(2).map(|r| r.2))
    };
    for (index, (name, selected, value)) in rows.into_iter().enumerate() {
        let sequence = u64::try_from(index).expect("bounded row") + 1;
        let (request, appended) = if executable {
            let result = product::commit(&fixture, name, sequence, predecessor);
            assert_eq!(result.0.selected_candidate_id, id(selected));
            assert_eq!(result.1.sequence.get(), sequence * 2 - 1);
            result
        } else {
            let mut request = decision(name);
            if partitioned {
                request.completeness.state_digest = digest(if name.starts_with("easy") {
                    "easy"
                } else {
                    "hard"
                });
            }
            request.selected_candidate_id = id(selected);
            let evidence = fixture.signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&request).expect("payload"),
            );
            let appended = fixture
                .learning
                .append_decision(
                    predecessor,
                    request.clone(),
                    evidence,
                    crate::authbus_ingress::now_ms().expect("clock"),
                )
                .expect("original production sink");
            (request, appended)
        };
        if partitioned {
            states.push(request.completeness.clone());
        }
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id(&format!("{name}.outcome-record")),
            outcome_id: id(&format!("{name}.outcome")),
            episode_id: request.episode_id,
            observer: fixture.signing.principals[1].clone(),
            observed_at: Some(now - 20),
            value: Some(value),
            unit_profile_digest: digest("native-reward-units"),
            support_digest: digest("native-observation-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now - 10,
                expected_delay_profile_digest: digest("native-delay-profile"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(now - 5),
            },
        };
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        );
        let Reply::Append(receipt) = fixture
            .handle
            .call(Request::Outcome {
                predecessor: appended.chain_digest,
                outcome: Box::new(outcome),
                evidence: Box::new(evidence),
            })
            .await
            .expect("native Outcome")
        else {
            panic!("expected append")
        };
        assert_eq!(receipt.sequence.get(), sequence * 2);
        predecessor = receipt.chain_digest;
    }
    let Reply::Snapshot(snapshot) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    if per_event {
        assert_eq!(snapshot.records().len(), 384);
    }
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("native-frozen-dataset"),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("native-qualified-terminal-episodes"),
    };
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze payload"),
    );
    let freeze_evidence = evidence.clone();
    let Reply::Dataset(dataset) = fixture
        .handle
        .call(Request::Freeze {
            plan: plan.clone(),
            evidence: Box::new(evidence),
        })
        .await
        .expect("native freeze")
    else {
        panic!("expected dataset")
    };
    let bindings = fixture
        .learning
        .with_writer(|writer| {
            writer
                .read_dataset_records(&dataset, crate::authbus_ingress::now_ms().expect("clock"))
                .expect("current records")
                .into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
                .map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(
                        &source,
                        dataset.snapshot.dataset_digest,
                        record,
                    )
                    .expect("exact original relation");
                    assert_ne!(
                        binding.decision_support_digest,
                        binding.source_support_digest
                    );
                    let evidence = fixture.signing.sign(
                        LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding).expect("relation payload"),
                    );
                    SignedDecisionReplayBindingV1 { binding, evidence }
                })
                .collect::<Vec<_>>()
        })
        .expect("one shared owner");
    let prepared = if executable {
        let mut changed = freeze_evidence.clone();
        changed.signature[0] ^= 1;
        assert!(matches!(
            fixture
                .handle
                .prepare_executable_replay_v4(source.policy_id().clone(), plan.clone(), changed,)
                .await,
            Err(Error::Ledger(
                codex_hepta_learning_ledger::ProductionLedgerError::Evidence(_)
            ))
        ));
        let prepared = fixture
            .handle
            .prepare_executable_replay_v4(
                source.policy_id().clone(),
                plan.clone(),
                freeze_evidence.clone(),
            )
            .await
            .expect("owner-derived Replay relations");
        // The independent writer projection above is only a test oracle.
        assert_eq!(prepared.dataset(), dataset.as_ref());
        assert_eq!(
            prepared.bindings(),
            bindings
                .iter()
                .map(|item| item.binding.clone())
                .collect::<Vec<_>>()
        );
        Some(prepared)
    } else {
        None
    };
    let profile = TerminalCellProfileV1 {
        artifact_id: id("native-trained-terminal"),
        producer_id: id("native-cell-producer"),
        generation: Generation::new(1).expect("generation"),
        sensor_id: id("native-qualified-state"),
        objective_digest: digest("native-objective"),
        run_snapshot_digest: digest("native-run-snapshot"),
        unit_profile_digest: digest("native-reward-units"),
        action_ids: vec![id("read"), id(cheap_action)],
        minimum_samples_per_action: if per_event { 48 } else { 1 },
    };
    let mut full = profile.clone();
    if executable {
        full.action_ids.push(id("abstain"));
    }
    assert!(matches!(
        fixture
            .handle
            .call(Request::Train {
                policy_id: source.policy_id().clone(),
                dataset: dataset.clone(),
                profile: full.clone(),
            })
            .await,
        Err(Error::Cell(SharedTerminalCellError::Binding(
            "decision source support"
        )))
    ));
    let trained = if executable {
        // The unchanged V3 estimator requires a label for the reserved option.
        assert!(matches!(
            fixture.handle.train_partitioned_bound_v3(
                source.policy_id().clone(),dataset.clone(),full,bindings.clone(),states.clone()
            ).await,
            Err(Error::Cell(SharedTerminalCellError::Cell(TerminalCellError::Fit(
                StrictLearnedOperatorError::Learned(LearnedOperatorError::MissingCell {action,..})
            )))) if action == "abstain"
        ));
        if matches!(layout, Layout::Sparse) {
            assert!(matches!(
                fixture.handle.train_executable_bound_v4(
                    source.policy_id().clone(),dataset,profile,bindings,states,freeze_evidence.clone()
                ).await,
                Err(Error::Cell(SharedTerminalCellError::Cell(TerminalCellError::Fit(
                    StrictLearnedOperatorError::Learned(LearnedOperatorError::MissingCell {action,sensor})
                )))) if action == "fast" && sensor == digest("easy").to_string()
            ));
            fixture.cancellation.cancel();
            task.await.expect("join").expect("shutdown");
            return;
        }
        for axis in [
            vec![id("read")],
            vec![id("read"), id("fast"), id("abstain")],
            vec![id("read"), id("fast"), id("extra")],
            vec![id("read"), id("read")],
        ] {
            let mut invalid = profile.clone();
            invalid.action_ids = axis;
            assert!(matches!(
                fixture
                    .handle
                    .train_executable_bound_v4(
                        source.policy_id().clone(),
                        dataset.clone(),
                        invalid,
                        bindings.clone(),
                        states.clone(),
                        freeze_evidence.clone()
                    )
                    .await,
                Err(Error::Cell(SharedTerminalCellError::Cell(
                    TerminalCellError::Unsupported(_)
                )))
            ));
        }
        let mut too_few = profile.clone();
        too_few.minimum_samples_per_action += 1;
        assert!(matches!(
            fixture
                .handle
                .train_executable_bound_v4(
                    source.policy_id().clone(),
                    dataset.clone(),
                    too_few,
                    bindings.clone(),
                    states.clone(),
                    freeze_evidence.clone()
                )
                .await,
            Err(Error::Cell(SharedTerminalCellError::Cell(
                TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                    LearnedOperatorError::InsufficientCellSamples { .. }
                ))
            )))
        ));
        let mut wrong = states.clone();
        wrong[0].state_digest = digest("changed-state");
        let mut repeated = states.clone();
        let different = states
            .iter()
            .position(|r| r.state_digest != states[0].state_digest)
            .expect("two states");
        repeated[different].set_id = states[0].set_id.clone();
        let mut duplicate = states.clone();
        duplicate[1] = states[0].clone();
        for invalid in [wrong, repeated, duplicate] {
            assert!(matches!(
                fixture
                    .handle
                    .train_executable_bound_v4(
                        source.policy_id().clone(),
                        dataset.clone(),
                        profile.clone(),
                        bindings.clone(),
                        invalid,
                        freeze_evidence.clone()
                    )
                    .await,
                Err(Error::Cell(SharedTerminalCellError::Cell(
                    TerminalCellError::Unsupported(_)
                )))
            ));
        }
        let mut observer_as_evaluator = freeze_evidence.clone();
        observer_as_evaluator.role = LearningEvidenceRoleV1::Observer;
        let mut bad_signature = freeze_evidence.clone();
        bad_signature.signature[0] ^= 1;
        for invalid in [bad_signature, observer_as_evaluator] {
            assert!(matches!(
                fixture
                    .handle
                    .train_executable_bound_v4(
                        source.policy_id().clone(),
                        dataset.clone(),
                        profile.clone(),
                        bindings.clone(),
                        states.clone(),
                        invalid
                    )
                    .await,
                Err(Error::Cell(SharedTerminalCellError::Cell(
                    TerminalCellError::Ledger(
                        codex_hepta_learning_ledger::ProductionLedgerError::Evidence(_)
                    )
                )))
            ));
        }
        let mut incorrect = bindings.clone();
        incorrect[0].evidence.signature[0] ^= 1;
        let mut duplicate = bindings.clone();
        duplicate[1] = bindings[0].clone();
        for invalid in [incorrect, duplicate] {
            assert!(matches!(
                fixture
                    .handle
                    .train_executable_bound_v4(
                        source.policy_id().clone(),
                        dataset.clone(),
                        profile.clone(),
                        invalid,
                        states.clone(),
                        freeze_evidence.clone()
                    )
                    .await,
                Err(Error::Cell(SharedTerminalCellError::SourceRelation(_)))
            ));
        }
        let mut omitted = states.clone();
        omitted.pop();
        assert!(matches!(
            fixture
                .handle
                .train_executable_bound_v4(
                    source.policy_id().clone(),
                    dataset.clone(),
                    profile.clone(),
                    bindings.clone(),
                    omitted,
                    freeze_evidence.clone()
                )
                .await,
            Err(Error::Binding("executable cohort bounds"))
        ));
        states.reverse();
        let prepared = prepared.as_ref().expect("executable projection");
        let signatures = prepared
            .bindings()
            .iter()
            .map(|binding| {
                fixture.signing.sign(
                    LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(binding).expect("owner relation"),
                )
            })
            .collect::<Vec<_>>();
        assert!(matches!(
            prepared
                .train(profile.clone(), states.clone(), Vec::new())
                .await,
            Err(Error::Binding("Replay signature or receipt count"))
        ));
        let mut reordered = signatures.clone();
        reordered.swap(0, 1);
        assert!(matches!(
            prepared
                .train(profile.clone(), states.clone(), reordered)
                .await,
            Err(Error::Cell(SharedTerminalCellError::SourceRelation(_)))
        ));
        prepared.train(profile, states, signatures).await
    } else if partitioned {
        let mut executable_only = profile.clone();
        executable_only.action_ids = vec![id("read")];
        // V4 refuses a signed legacy row with a selected reserved disposition.
        assert!(matches!(
            fixture
                .handle
                .train_executable_bound_v4(
                    source.policy_id().clone(),
                    dataset.clone(),
                    executable_only,
                    bindings.clone(),
                    states.clone(),
                    freeze_evidence.clone()
                )
                .await,
            Err(Error::Cell(SharedTerminalCellError::Cell(
                TerminalCellError::Unsupported("reserved disposition")
            )))
        ));

        for count in [0, 1, 4097] {
            let bad = vec![states[0].clone(); count];
            assert!(matches!(
                fixture
                    .handle
                    .train_partitioned_bound_v3(
                        source.policy_id().clone(),
                        dataset.clone(),
                        profile.clone(),
                        bindings.clone(),
                        bad
                    )
                    .await,
                Err(Error::Binding("partition count"))
            ));
        }
        let mut mixed = states.clone();
        mixed[2].grammar_digest = digest("different grammar");
        let mut extra = states.clone();
        let mut other = extra[0].clone();
        other.set_id = id("unused.receipt");
        extra.push(other);
        let mut omitted = states.clone();
        omitted.pop();
        let mut wrong = states.clone();
        wrong[1].state_digest = digest("easy");
        let mut repeated = states.clone();
        repeated[3] = repeated[2].clone();
        for invalid in [mixed, extra, omitted, wrong, repeated] {
            assert!(
                fixture
                    .handle
                    .train_partitioned_bound_v3(
                        source.policy_id().clone(),
                        dataset.clone(),
                        profile.clone(),
                        bindings.clone(),
                        invalid
                    )
                    .await
                    .is_err()
            );
        }
        let mut short = bindings.clone();
        short.pop();
        assert!(
            fixture
                .handle
                .train_partitioned_bound_v3(
                    source.policy_id().clone(),
                    dataset.clone(),
                    profile.clone(),
                    short,
                    states.clone()
                )
                .await
                .is_err()
        );
        fixture
            .handle
            .train_partitioned_bound_v3(
                source.policy_id().clone(),
                dataset,
                profile,
                bindings,
                states,
            )
            .await
    } else {
        fixture
            .handle
            .call(Request::TrainBound {
                policy_id: source.policy_id().clone(),
                dataset,
                profile,
                source_bindings: bindings,
            })
            .await
    };
    let Reply::Candidate(candidate) = trained.expect("native bound training") else {
        panic!("expected candidate")
    };
    if executable {
        assert_eq!(candidate.artifact().cells.len(), 4);
        assert!(
            candidate
                .artifact()
                .cells
                .iter()
                .all(|cell| cell.sample_count == (if per_event { 48 } else { 1 })
                    && matches!(cell.action_id.as_str(), "fast" | "read"))
        );
        assert_eq!(
            predict_tabular_operator(
                candidate.artifact(),
                &id(&digest("hard").to_string()),
                &id("abstain")
            ),
            Err(LearnedOperatorError::UnsupportedCell)
        );
    }
    if let Some(means) = event_means {
        for (i, state) in ["easy", "hard"].into_iter().enumerate() {
            for (j, action) in ["fast", "read"].into_iter().enumerate() {
                let prediction = predict_tabular_operator(
                    candidate.artifact(),
                    &id(&digest(state).to_string()),
                    &id(action),
                )
                .expect("exact grid coverage");
                assert_eq!(prediction.value, means[i][j]);
            }
        }
    }
    let request = publication_request(&candidate, crate::authbus_ingress::now_ms().expect("clock"));
    let Reply::Publication(published) = fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(request.clone()),
        })
        .await
        .expect("actual durable publication")
    else {
        panic!("expected publication")
    };
    let acknowledged = published.receipt().clone();
    let root = fixture.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registry directory")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("registry file")
                .to_string_lossy()
                .starts_with(&format!("{}-", acknowledged.registry_head_digest))
        })
        .expect("published registry bytes");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact().artifact_id,
        Digest32::of_bytes(&encode_tabular_payload_v1(candidate.artifact()).expect("payload"))
    ));
    let Reply::Loaded(model) = fixture
        .handle
        .call(Request::Load {
            publication: published,
            snapshot: File::open(snapshot).expect("snapshot"),
            payload: File::open(payload).expect("payload"),
        })
        .await
        .expect("owner-pinned native load")
    else {
        panic!("expected loaded model")
    };
    let hard = if partitioned {
        id(&digest("hard").to_string())
    } else {
        id("native-qualified-state")
    };
    if partitioned {
        let Reply::Prediction(easy) = fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id(&digest("easy").to_string()),
                action: id("read"),
            })
            .await
            .expect("easy prediction")
        else {
            panic!("expected a second state")
        };
        assert_eq!(Some(easy.value), expected_easy);
        assert!(!easy.authority.grants_any());
    }
    let Reply::Prediction(prediction) = fixture
        .handle
        .call(Request::Predict {
            model: model.clone(),
            sensor: hard.clone(),
            action: id("read"),
        })
        .await
        .expect("native prediction")
    else {
        panic!("expected prediction")
    };
    assert_eq!(prediction.value, expected_hard);
    assert_eq!(
        prediction.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    if executable {
        let Reply::Prediction(fast) = fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id(&digest("easy").to_string()),
                action: id("fast"),
            })
            .await
            .expect("real fast candidate")
        else {
            panic!("expected fast prediction")
        };
        assert!(!fast.authority.grants_any());
        if kernel.is_none() {
            assert_eq!(fast.value, FixedQ32::ONE);
        }
    }
    if let Some(mut w) = kernel.take() {
        let mut trace = String::new();
        let mut hits = 0;
        let mut visits = 0;
        for line in cases.lines().filter(|s| s.starts_with("test ")) {
            use std::fmt::Write;
            let r = line.split_ascii_whitespace().collect::<Vec<_>>();
            let gap = r[4].parse::<i64>().expect("gap");
            let [key] = w.call("sense", &[gap]);
            let state = match key {
                0 => "easy",
                1 => "hard",
                _ => panic!("invalid state"),
            };
            let mut values = Vec::new();
            for name in [cheap_action, "read"] {
                let Reply::Prediction(value) = fixture
                    .handle
                    .call(Request::Predict {
                        model: model.clone(),
                        sensor: id(&digest(state).to_string()),
                        action: id(name),
                    })
                    .await
                    .expect("owner prediction")
                else {
                    panic!("expected prediction")
                };
                assert!(!value.authority.grants_any());
                values.push(value.value.raw());
            }
            let [arm] = w.call("decide", &values);
            assert_eq!(arm, i64::from(state == "hard"));
            let answer = if arm == 1 {
                visits += 1;
                let xs = r[5..]
                    .iter()
                    .map(|s| s.parse::<i64>().expect("paid channel"))
                    .collect::<Vec<_>>();
                w.call::<1>("run", &xs)[0]
            } else {
                r[5].parse::<i64>().expect("cheap")
            };
            let target = r[3].parse::<i64>().expect("target after reply");
            hits += i64::from(answer == target);
            let [value] = w.call("observe", &[answer, target]);
            assert_eq!(
                value,
                (i64::from(answer == target) * 50 - arm) * (FixedQ32::ONE.raw() / 50)
            );
            writeln!(
                trace,
                "{} {state} {gap} {} {} {arm} {answer} {target}",
                r[1], values[0], values[1]
            )
            .expect("trace");
        }
        assert_eq!((visits, hits), (12, 16));
        assert_eq!(w.call("end", &[]), [1]);
        assert!(w.child.wait().expect("worker exit").success());
        if let Some(file) = std::env::var_os("HEPTA_R9_QUEUE_TRACE") {
            std::fs::write(file, trace).expect("persist trace");
        }
    }
    let mut other = Fixture::new(WitnessMode::Writable).await;
    other.state.mark_app_server_ready().expect("other ready");
    let other_task = other.start();
    assert!(matches!(
        other
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: hard.clone(),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    other.cancellation.cancel();
    other_task
        .await
        .expect("other join")
        .expect("other shutdown");
    fixture
        .source
        .revoke_shared_experience(&access, &source)
        .await
        .expect("source owner revocation");
    if prepared.is_some() {
        assert!(matches!(
            fixture
                .handle
                .prepare_executable_replay_v4(source.policy_id().clone(), plan, freeze_evidence)
                .await,
            Err(Error::Cell(SharedTerminalCellError::Source(_)))
        ));
    }
    assert!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: hard.clone(),
                action: id("read"),
            })
            .await
            .is_err()
    );
    // A failed current-use check destroys the owner-resident model. A clone of
    // the opaque handle cannot retain or revive the invalidated cache.
    assert!(matches!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: hard.clone(),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let error = fixture
        .handle
        .call(Request::Publish {
            candidate,
            request: Box::new(request),
        })
        .await
        .err()
        .expect("revoked source cannot issue a new usable handle");
    let Some(Recovery::PublicationAcknowledged(receipt)) = error.recovery() else {
        panic!("lost reply retains historical ACK after source revocation")
    };
    assert_eq!(receipt, acknowledged);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    assert!(matches!(
        fixture
            .handle
            .call(Request::Predict {
                model,
                sensor: hard.clone(),
                action: id("read"),
            })
            .await,
        Err(Error::Closed)
    ));
}

// Independent fixture head authority computes the declared genesis projection.
// The real service must verify this request against its own durable registry.
fn publication_request(
    candidate: &SharedTerminalCandidateV1,
    now: u64,
) -> artifacts::LearningArtifactPublishRequestV1 {
    let artifact = candidate.artifact();
    let window_ms = if artifact.cells.iter().any(|c| c.sample_count >= 48) {
        600_000
    } else {
        10_000
    };
    let payload = encode_tabular_payload_v1(artifact).expect("payload");
    let withdrawals =
        artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
            authority_domain_id: id("native-dataset-authority"),
            registry_id: id("native-withdrawals"),
            scope_id: id("native-scope"),
        });
    let registry = artifacts::ArtifactRegistry::new();
    let predecessor = registry.snapshot().head_digest;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        artifacts::LearningArtifactManifestV2 {
            artifact_id: artifact.artifact_id.clone(),
            kind: artifacts::ArtifactKind::Policy,
            generation: artifact.generation,
            provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![artifact.dataset_digest],
            lineage_digests: vec![
                artifact.artifact_digest,
                artifact.sensor_core_digest,
                artifact.training_profile_digest,
                candidate.source_use_digest(),
            ],
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("native-test-terminal-code"),
            runtime_tuple_digest: digest("native-test-runtime"),
            device_profile_digest: digest("native-test-host"),
            objective_class_digest: artifact.objective_digest,
            compatibility_digest: artifact.training_profile_digest,
            schema_profile_digest: digest("tabular-payload-v1"),
            normalization_digest: digest("q32-units"),
            producer_id: artifact.producer_id.clone(),
            created_at: now,
            expires_at: now + window_ms,
        },
        now,
    )
    .expect("manifest admission");
    let operation_id = id("native-publish-terminal");
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        &withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("preview");
    let value = &admission.validated_manifest.manifest;
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: None,
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })
        .expect("independent registry projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + window_ms,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    artifacts::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: head,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}
