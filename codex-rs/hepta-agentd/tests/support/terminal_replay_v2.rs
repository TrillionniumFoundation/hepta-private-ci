//! Small replay integration. Only the harness sees labels and signs actions.
use super::terminal_partition::collect_state;
use super::terminal_partition::state_receipt;
use super::*;
use std::io::Write;

fn rerank(facts: &[i64]) -> i64 {
    assert_eq!(facts.len(), 160);
    let mut best = (i64::MIN, 0);
    for row in facts.chunks_exact(5) {
        let score = row[1] + 2 * row[2] + row[3] + row[4] / 3;
        if score > best.0 {
            best = (score, row[0]);
        }
    }
    best.1
}

#[tokio::test]
async fn partitioned_replay_published_recovery_and_revocation() {
    exercise_replay(None).await;
}

#[tokio::test]
#[ignore = "requires explicit HEPTA_R9_WORKER path to the seven native HIA qualification kernels"]
async fn partitioned_replay_hia() {
    exercise_replay(Some(KernelWorker::new())).await;
}

#[path = "terminal_kernel_worker.rs"]
mod worker;
use worker::KernelWorker;

async fn exercise_replay(mut worker: Option<KernelWorker>) {
    use codex_hepta_agentd::AgentdSharedReplayHostV1;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_contracts::Sha256Digest;
    use codex_hepta_memory::CognitiveAccess;
    use codex_hepta_memory::CognitiveScope;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::FederationConsumerAccess;
    use codex_hepta_memory::LedgerSourceKind;
    use codex_hepta_memory::MemoryDraft;
    use codex_hepta_memory::MemoryLifecycleState;
    use codex_hepta_memory::MemoryRevisionDraft;
    use codex_hepta_memory::MemoryVerification;
    use codex_hepta_memory::SharedExperienceGrantV1;
    use codex_hepta_memory::SharedExperiencePurposeV1;
    use codex_hepta_memory::SourceDraft;
    use codex_hepta_paths::HeptaFleetRoot;
    use std::sync::Arc;

    let temp = tempfile::tempdir().unwrap();
    let fleet = HeptaFleetRoot::parse(temp.path().to_path_buf())
        .unwrap()
        .layout();
    let owner_id = AgentId::parse("00000000-0000-4000-8000-000000000011").unwrap();
    let receiver_id = AgentId::parse("00000000-0000-4000-8000-000000000012").unwrap();
    let source = Arc::new(CognitiveStore::open(&fleet.agent(&owner_id)).await.unwrap());
    let _receiver = CognitiveStore::open(&fleet.agent(&receiver_id))
        .await
        .unwrap();
    let access = CognitiveAccess::agent_private(owner_id.clone());
    let consumer = FederationConsumerAccess::new(
        receiver_id.clone(),
        Sha256Digest::for_bytes(b"clean-workspace"),
    );

    let cases = include_str!("terminal_replay_v2.tsv");
    let training = cases
        .lines()
        .filter(|x| x.starts_with("fit "))
        .collect::<Vec<_>>()
        .join("\n");
    let binding = format!(
        "paired observations {}",
        Sha256Digest::for_bytes(training.as_bytes()).as_str()
    );
    let citation = source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "tool.verified.training.support".into(),
                content: binding.as_bytes().to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let memory = source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "training.support".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: binding,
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
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs() as i64;
    let initial_grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id.clone(),
        memory_revision: memory.id.revision,
        consumer: consumer.clone(),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "domain.terminal".into(),
            artifact_consumer: receiver_id.clone(),
        },
        expires_at_unix_seconds: now + 3600,
    };
    let initial_use = source
        .grant_shared_experience(&access, &initial_grant, 0)
        .await
        .unwrap();
    let support: Digest32 = initial_use
        .source_support_digest()
        .as_str()
        .parse()
        .unwrap();

    let replay = initial_use;
    let host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer.clone(),
        "domain.terminal".into(),
        receiver_id.clone(),
    )
    .unwrap();
    let fixture = Fixture::new();
    let mut ledger = fixture.writer_with_limit(4096);
    let states = [state_receipt("easy"), state_receipt("hard")];
    let mut seen = 0;
    for (i, line) in training.lines().enumerate() {
        let row = line.split_ascii_whitespace().collect::<Vec<_>>();
        let y = row[3].parse::<i64>().unwrap();
        let facts = row[5..]
            .iter()
            .map(|s| s.parse::<i64>().unwrap())
            .collect::<Vec<_>>();
        let trained = worker.as_mut().map(|w| {
            let mut args = vec![row[4].parse().unwrap(), y];
            args.extend(&facts);
            let [st, paid, cheap_reward, paid_reward] = w.call("train", &args);
            assert_eq!(st, i64::from(row[2] == "hard"));
            assert_eq!(paid, rerank(&facts));
            [cheap_reward, paid_reward]
        });
        for (action, doc, fee) in [("abstain", facts[0], 0), ("read", rerank(&facts), 1)] {
            let value = (i64::from(doc == y) * 50 - fee) * (FixedQ32::ONE.raw() / 50);
            let reward = trained.map_or(value, |x| x[usize::from(fee == 1)]);
            assert_eq!(reward, value);
            collect_state(
                &mut ledger,
                &format!("q{i}-{action}"),
                action,
                reward,
                row[2],
                support,
            );
        }
        seen += 1;
    }
    assert_eq!(seen, 96);
    let data = freeze(&ledger, "qa.complete");
    let cut = ledger.witness_frontier().unwrap();
    drop(ledger);
    let ledger = fixture.recover_writer(4096, cut);
    let mut plan = profile(1);
    plan.sensor_id = id("tfidf-margin-100000");
    assert!(
        host.train_partitioned_v2(
            replay.policy_id(),
            &ledger,
            &data,
            plan.clone(),
            &states[..1],
            50
        )
        .await
        .is_err()
    );
    let candidate = host
        .train_partitioned_v2(
            replay.policy_id(),
            &ledger,
            &data,
            plan.clone(),
            &states,
            50,
        )
        .await
        .unwrap();
    let publication_fixture =
        publication_support::PublicationFixture::new(candidate.artifact().producer_id.clone());
    let mut artifact_owner =
        artifacts::LearningArtifactOwnerService::open(publication_fixture.config.clone()).unwrap();
    let publication_request = publication_fixture.request(
        &artifact_owner,
        candidate.artifact(),
        candidate.source_use_digest(),
    );
    let publication = host
        .publish(
            candidate.clone(),
            &ledger,
            &mut artifact_owner,
            publication_request.clone(),
        )
        .await
        .unwrap();
    let repeated = host
        .publish(
            candidate.clone(),
            &ledger,
            &mut artifact_owner,
            publication_request.clone(),
        )
        .await
        .unwrap();
    assert_eq!(publication.receipt(), repeated.receipt());

    assert_eq!(artifact_owner.status(50).terminal_replays, 1);
    let mut reopened_config = publication_fixture.config.clone();
    reopened_config.required_current_head = Some(publication_request.signed_current_head.clone());
    drop(artifact_owner);
    let artifact_owner = artifacts::LearningArtifactOwnerService::open(reopened_config).unwrap();
    let (published_snapshot, published_payload) =
        publication_fixture.files(&artifact_owner, candidate.artifact());
    let mut published_model = host
        .load_published(
            publication,
            &ledger,
            published_snapshot,
            published_payload,
            &artifact_owner,
            50,
        )
        .await
        .unwrap();

    let mut trace = Vec::new();
    let (mut total, mut buys, mut hits) = (0, 0, 0);
    for line in cases.lines().filter(|x| x.starts_with("test ")) {
        let row = line.split_ascii_whitespace().collect::<Vec<_>>();
        let gap = row[4].parse::<i64>().unwrap();
        let hard = worker.as_mut().map_or(i64::from(gap <= 100_000), |w| {
            w.call::<1>("sense", &[gap])[0]
        });
        assert!(matches!(hard, 0 | 1));
        let key = if hard == 1 { "hard" } else { "easy" };
        assert_eq!(row[2], key);
        let state = id(&digest(key).to_string());
        let fast = host
            .predict_published(
                &mut published_model,
                &ledger,
                &artifact_owner,
                &state,
                &id("abstain"),
                50,
            )
            .await
            .unwrap();
        let slow = host
            .predict_published(
                &mut published_model,
                &ledger,
                &artifact_owner,
                &state,
                &id("read"),
                50,
            )
            .await
            .unwrap();
        assert!(!fast.authority.grants_any() && !slow.authority.grants_any());
        let delta = slow.value.raw() - fast.value.raw();
        let expect_buy = 48 * delta > 2 * FixedQ32::ONE.raw();
        let arm = worker.as_mut().map_or(i64::from(expect_buy), |w| {
            w.call::<1>("decide", &[fast.value.raw(), slow.value.raw()])[0]
        });
        assert_eq!(arm, i64::from(expect_buy));
        let buy = arm == 1;
        assert_eq!(buy, key == "hard");
        let doc = if buy {
            buys += 1;
            let facts = row[5..]
                .iter()
                .map(|s| s.parse::<i64>().unwrap())
                .collect::<Vec<_>>();
            let doc = worker
                .as_mut()
                .map_or_else(|| rerank(&facts), |w| w.call::<1>("run", &facts)[0]);
            assert_eq!(doc, rerank(&facts));
            doc
        } else {
            row[5].parse::<i64>().unwrap()
        };
        let y = row[3].parse::<i64>().unwrap();
        if let Some(w) = worker.as_mut() {
            let [credit] = w.call("observe", &[doc, y]);
            assert_eq!(
                credit,
                (i64::from(doc == y) * 50 - arm) * (FixedQ32::ONE.raw() / 50)
            );
        }
        hits += i32::from(doc == y);
        total += 1;
        writeln!(
            trace,
            "{} {key} {gap} {} {} {} {doc} {y}",
            row[1],
            fast.value.raw(),
            slow.value.raw(),
            i32::from(buy)
        )
        .unwrap();
    }
    assert_eq!((total, buys, hits), (24, 12, 16));
    if let Some(mut w) = worker {
        assert_eq!(w.call("end", &[]), [1]);
        assert!(w.child.wait().unwrap().success());
    }
    source
        .revoke_shared_experience(&access, &replay)
        .await
        .unwrap();
    let state = id(&digest("hard").to_string());
    assert!(
        host.predict_published(
            &mut published_model,
            &ledger,
            &artifact_owner,
            &state,
            &id("read"),
            50
        )
        .await
        .is_err()
    );
    assert!(
        host.train_partitioned_v2(replay.policy_id(), &ledger, &data, plan, &states, 50)
            .await
            .is_err()
    );
    if let Some(path) = std::env::var_os("HEPTA_R9_TRACE") {
        std::fs::write(path, trace).unwrap();
    }
}
