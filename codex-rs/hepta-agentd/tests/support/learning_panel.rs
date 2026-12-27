//! Use a real daemon lane and signed terminal history. Model output and task
//! labels are controlled by this test host, not independent external benchmarks.
use super::*;
use codex_hepta_agentd::AgentdTerminalComparisonV1 as Item;
use codex_hepta_agentd::AgentdTerminalPanelV1 as Panel;
use codex_hepta_agentd::AgentdTerminalUseV1 as PendingUse;

#[path = "learning_routed.rs"]
pub(super) mod routed;

pub(super) fn closed_result(
    root: &Path,
    snapshot: &Snapshot,
    selected: &[u8],
    ticket: &[u8],
) -> TestResult<(
    codex_hepta_types::StableId,
    codex_hepta_types::StableId,
    FixedQ32,
)> {
    use codex_hepta_learning_ledger::LedgerWitnessStore;
    let binding = owners::digest("native-ledger-binding");
    let witness = LedgerWitnessStore::recover(File::open(root.join("witness"))?, binding)?;
    let pin = witness.frontier()?.anchor;
    let inspect = |anchor| -> TestResult<_> {
        Ok(PendingUse::inspect_terminal_result(
            snapshot,
            selected,
            ticket,
            File::open(root.join("ledger"))?,
            binding,
            64,
            anchor,
        )?)
    };
    let mut wrong = pin;
    wrong.chain_digest = Digest32::ZERO;
    assert!(inspect(wrong).is_err());
    inspect(pin)
}

pub(super) fn copy_ledger(host: &host::DriverHost, root: &Path) -> TestResult<()> {
    std::fs::create_dir(root)?;
    for name in ["ledger", "witness"] {
        let bytes = std::fs::read(host.root.path().join("learning").join(name))?;
        persist(&root.join(name), &bytes)?;
    }
    Ok(())
}

fn assignment(count: usize) -> Vec<Item> {
    (0..count)
        .map(|i| Item {
            task_digest: fixture::digest(&format!("holdout.{i}")),
            candidate_run: fixture::id(&format!("panel-left-{i}.episode")),
            parent_run: fixture::id(&format!("panel-right-{i}.episode")),
        })
        .collect()
}

#[test]
fn plan_binds_every_pair_and_task_in_order() -> TestResult<()> {
    let plan = assignment(3);
    let expected = Panel::evaluation_profile(&plan)?;
    for n in [0, 1, 2, 17] {
        assert!(Panel::evaluation_profile(&assignment(n)).is_err());
    }
    Panel::evaluation_profile(&assignment(16))?;
    let mut changed = plan.clone();
    changed.swap(0, 2);
    assert_ne!(Panel::evaluation_profile(&changed)?, expected);
    changed = plan.clone();
    changed[2].task_digest = fixture::digest("reassigned");
    assert_ne!(Panel::evaluation_profile(&changed)?, expected);
    changed[2].task_digest = changed[0].task_digest;
    assert!(Panel::evaluation_profile(&changed).is_err());
    changed[2].task_digest = Digest32::ZERO;
    assert!(Panel::evaluation_profile(&changed).is_err());
    changed = plan.clone();
    changed[2].candidate_run = plan[0].parent_run.clone();
    assert!(Panel::evaluation_profile(&changed).is_err());
    changed[2].candidate_run = plan[2].parent_run.clone();
    assert!(Panel::evaluation_profile(&changed).is_err());
    Ok(())
}

async fn open(ports: &Fit, plan: Vec<Item>, bytes: &[u8]) -> TestResult<Panel> {
    Ok(Panel::open_models(
        &ports.handle,
        ports.pending.as_ref().ok_or("frozen evaluation")?,
        AgentdTerminalHeadV1 {
            fitted: ports.fitted.as_ref().ok_or("fit")?,
            profile: &ports.profile,
            payload: bytes,
        },
        AgentdTerminalParentV1::Constant(fixture::id("abstain")),
        plan,
    )
    .await?)
}

async fn exercise_panel(
    labels: &[&'static str],
    expected: LearningEvaluationDispositionV1,
) -> TestResult<()> {
    exercise_use(labels, expected, false).await
}

async fn exercise_use(
    labels: &[&'static str],
    expected: LearningEvaluationDispositionV1,
    mismatch: bool,
) -> TestResult<()> {
    let plan = assignment(labels.len());
    let mut request = test_request(Scenario::Stable);
    request.evaluation_profile = Panel::evaluation_profile(&plan)?;
    let turns = 3 + 2 * u8::try_from(labels.len())?;
    let setup::Trained {
        server,
        mut host,
        lane: (mut lane, mut inbox),
        mut control,
        binding,
        mut ports,
    } = routed::through_training(request, turns).await?;
    let directory = ports.storage.path().to_path_buf();
    let bytes = std::fs::read(directory.join("candidate"))?;
    assert!(open(&ports, plan.clone(), &bytes[1..]).await.is_err());
    let mut wrong = plan.clone();
    wrong.swap(0, 1);
    assert!(open(&ports, wrong, &bytes).await.is_err());
    assert!(
        ports
            .begin_models(None, ["panel-left-0", "panel-right-0"], &bytes)
            .await
            .is_err()
    );
    let window = open(&ports, plan.clone(), &bytes).await?;
    let (proposal, parent) = window.actions();
    assert_eq!((proposal.as_str(), parent.as_str()), ("read", "abstain"));

    let mut pairs = Vec::new();
    for (i, key) in labels.iter().enumerate() {
        let proposed = trial(
            &mut host,
            &mut control,
            &server,
            &format!("panel-left-{i}"),
            "read",
            key,
        )
        .await?;
        let baseline = trial(
            &mut host,
            &mut control,
            &server,
            &format!("panel-right-{i}"),
            "abstain",
            key,
        )
        .await?;
        pairs.push([proposed, baseline]);
        if pairs.len() != plan.len() {
            assert!(window.read_back(&pairs).await.is_err());
        }
    }
    let mut changed = pairs.clone();
    changed.swap(0, 1);
    assert!(window.read_back(&changed).await.is_err());
    changed = pairs.clone();
    changed[1].swap(0, 1);
    assert!(window.read_back(&changed).await.is_err());
    changed[1] = pairs[0].clone();
    assert!(window.read_back(&changed).await.is_err());
    let mut trailing = pairs.clone();
    trailing.push(pairs[0].clone());
    assert!(window.read_back(&trailing).await.is_err());
    changed = pairs.clone();
    changed[0][0].intent.outcome.value = Some(FixedQ32::from_raw(19));
    assert!(window.read_back(&changed).await.is_err());
    let decision = window.read_back(&pairs).await?;
    assert_eq!(decision.0, expected);
    assert_eq!(window.read_back(&pairs).await?, decision);
    assert_eq!(host.records().await?.len(), 4 + 4 * pairs.len());
    let run = fixture::id("c-next-use.episode");
    assert!(
        window
            .prepare_next_use(&pairs, plan[0].candidate_run.clone())
            .await
            .is_err()
    );
    let (ticket, pin) = window.prepare_next_use(&pairs, run.clone()).await?;
    persist(&directory.join("reservation"), &ticket)?;
    ports.selection_evidence = Some(pin);
    ports.evaluation = Some(decision);
    let next = routed::select(&mut lane, &mut inbox, &mut ports, expected).await?;

    let update = expected == LearningEvaluationDispositionV1::Qualified;
    let selected = std::fs::read(directory.join("selection"))?;
    let parent = binding.request.selected_bundle.digest()?;
    let action = if selected == parent.as_array() {
        "abstain"
    } else {
        let Obs::Training { candidate, .. } = &ports.fitted.as_ref().ok_or("fit")?.observation
        else {
            return Err("training observation".into());
        };
        assert_eq!(selected, candidate.digest()?.as_array());
        let mut handoff = parent.as_array().to_vec();
        handoff.extend_from_slice(&selected);
        persist(&directory.join("cutover"), &handoff)?;
        ports.read_candidate()?
    };
    assert_eq!(action, if update { "read" } else { "abstain" });
    let ticket = std::fs::read(directory.join("reservation"))?;
    let (reserved, expected_action) = PendingUse::expected_use(&next, &selected, &ticket)?;
    assert_eq!(reserved, run);
    assert_eq!(expected_action.as_str(), action);
    let mut changed_record = ticket.clone();
    changed_record[0] ^= 1;
    assert!(PendingUse::expected_use(&next, &selected, &changed_record).is_err());
    assert!(PendingUse::expected_use(&next, &selected[1..], &ticket).is_err());
    assert!(PendingUse::expected_use(&next, &selected, &[0; 2049]).is_err());
    assert!(
        PendingUse::resume_observed(&ports.handle, &next, &selected, &ticket)
            .await
            .is_err()
    );
    assert!(
        window
            .open_next_use(&next, &pairs, run.clone(), &selected[1..])
            .await
            .is_err()
    );
    assert!(
        window
            .open_next_use(&next, &pairs, plan[0].parent_run.clone(), &selected)
            .await
            .is_err()
    );
    assert!(
        window
            .open_next_use(
                &next,
                &pairs,
                binding.request.source_run_id.clone(),
                &selected
            )
            .await
            .is_err()
    );
    assert!(
        window
            .open_next_use(&next, &changed, run.clone(), &selected)
            .await
            .is_err()
    );
    let use_window = window.open_next_use(&next, &pairs, run, &selected).await?;
    assert_eq!(use_window.action().as_str(), action);
    let executed = if mismatch {
        if action == "abstain" {
            "read"
        } else {
            "abstain"
        }
    } else {
        action
    };
    let c = trial(
        &mut host,
        &mut control,
        &server,
        "c-next-use",
        executed,
        "read",
    )
    .await?;
    let mut checkpoint = selected.clone();
    checkpoint.extend_from_slice(c.append.event_digest.as_array());
    persist(&directory.join("checkpoint"), &checkpoint)?;
    ports.used = Some(c.clone());
    let observed = ports
        .respond(Stage::NextUse, &next)
        .await?
        .ok_or("missing observer")?;
    let bytes = std::fs::read(directory.join("checkpoint"))?;
    let transition = if update {
        Some(std::fs::read(directory.join("cutover"))?)
    } else {
        None
    };
    let proof = transition.as_deref();
    let prior = std::fs::metadata(directory.join("payload"))?.len();
    let mut bad = observed.clone();
    bad.evidence_digest = fixture::digest("other-event");
    assert!(
        lane.confirm_panel_use(&use_window, &c, &bytes, proof, bad)
            .await
            .is_err()
    );
    assert!(
        lane.confirm_panel_use(&use_window, &c, &bytes[1..], proof, observed.clone())
            .await
            .is_err()
    );
    assert!(
        lane.confirm_panel_use(&use_window, &pairs[0][0], &bytes, proof, observed.clone())
            .await
            .is_err()
    );
    let other = if update { None } else { Some(bytes.as_slice()) };
    assert!(
        lane.confirm_panel_use(&use_window, &c, &bytes, other, observed.clone())
            .await
            .is_err()
    );
    assert_eq!(std::fs::metadata(directory.join("payload"))?.len(), prior);
    let history = directory.join("closed");
    copy_ledger(&host, &history)?;
    let historical = closed_result(&history, &next, &selected, &ticket);
    let resumed = PendingUse::resume_observed(&ports.handle, &next, &selected, &ticket).await;
    if mismatch {
        assert!(historical.is_err());
        assert!(resumed.is_err());
        assert!(
            lane.confirm_panel_use(&use_window, &c, &bytes, proof, observed)
                .await
                .is_err()
        );
        assert_eq!(std::fs::metadata(directory.join("payload"))?.len(), prior);
        ports.used = None;
        assert_eq!(lane.drive().await, Ok(Progress::Pending(Stage::NextUse)));
        assert_eq!(
            lane.take_pending_use(),
            Some((
                codex_hepta_agentd::AgentdLearningActionV1::ReadBack(Stage::NextUse),
                &next
            ))
        );
        assert_eq!(host.records().await?.len(), usize::from(turns) * 2);
        host.shutdown().await;
        return Ok(());
    }
    let checked = historical?;
    assert_eq!(checked.0, fixture::id("c-next-use.episode"));
    assert_eq!(checked.1.as_str(), action);
    assert_eq!(
        checked.2,
        if action == "read" {
            FixedQ32::ONE
        } else {
            FixedQ32::ZERO
        }
    );
    assert!(closed_result(&history, &next, &selected, &changed_record).is_err());
    let resumed = resumed?;
    assert_eq!(resumed.action(), use_window.action());
    resumed.verify_receipt(&c, &bytes, proof, &observed).await?;
    use_window
        .verify_receipt(&c, &bytes, proof, &observed)
        .await?;
    assert_eq!(
        lane.confirm_panel_use(&use_window, &c, &bytes, proof, observed.clone())
            .await,
        Ok(())
    );
    assert!(
        lane.confirm_panel_use(&use_window, &c, &bytes, proof, observed)
            .await
            .is_err()
    );
    let Ok(Progress::Complete(done)) = lane.drive().await else {
        return Err("missing durable use".into());
    };
    assert_eq!(done.receipts.len(), if update { 7 } else { 6 });
    let stages: Vec<_> = next
        .receipts
        .iter()
        .map(|r| r.observation.stage())
        .collect();
    assert_eq!(ports.dispatched, stages);
    assert_eq!(next.receipts, done.receipts[..done.receipts.len() - 1]);
    assert!(lane.take_pending_use().is_none());
    assert_eq!(host.records().await?.len(), usize::from(turns) * 2);
    assert!(window.read_back(&pairs).await.is_err());
    drop(window);
    host.shutdown().await;
    drop(lane);
    let recovered = tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match Owner::recover(
                rw(&directory, "payload")?,
                rw(&directory, "witness")?,
                binding.clone(),
            ) {
                Ok(owner) => return Ok::<_, std::io::Error>(owner),
                Err(Error::Unavailable) => tokio::time::sleep(Duration::from_millis(10)).await,
                Err(error) => panic!("failed recovery {error:?}"),
            }
        }
    })
    .await??;
    assert_eq!(recovered.snapshot(), Ok(done.as_ref()));
    assert_eq!(closed_result(&history, &done, &selected, &ticket)?, checked);
    let ledger = history.join("ledger");
    let len = std::fs::metadata(&ledger)?.len();
    let file = std::fs::OpenOptions::new().write(true).open(ledger)?;
    file.set_len(len - 1)?;
    file.sync_all()?;
    drop(file);
    assert!(closed_result(&history, &done, &selected, &ticket).is_err());
    let chosen = recovered
        .selected()
        .map_err(|err| format!("read {err:?}"))?
        .ok_or("selected")?
        .clone();
    assert_eq!(chosen.digest()?.as_array(), selected.as_slice());
    drop(recovered);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn unanimous_panel_qualifies_and_recovers_candidate() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_panel(
            &["read", "read", "read"],
            LearningEvaluationDispositionV1::Qualified,
        ))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn single_margin_keeps_parent_despite_winning_the_first_pair() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_panel(
            &["read", "read", "abstain"],
            LearningEvaluationDispositionV1::NoUpdate,
        ))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn losing_panel_retains_parent_after_initial_win() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_panel(
            &["read", "abstain", "abstain"],
            LearningEvaluationDispositionV1::NoUpdate,
        ))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn tied_panel_retains_parent_after_initial_wins() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_panel(
            &["read", "read", "abstain", "abstain"],
            LearningEvaluationDispositionV1::NoUpdate,
        ))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_next_use_of_another_action_keeps_the_journal_pending() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise_use(
            &["read", "read", "read"],
            LearningEvaluationDispositionV1::Qualified,
            true,
        ))
        .await
}
