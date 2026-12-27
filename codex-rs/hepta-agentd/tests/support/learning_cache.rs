//! Optional qualification with externally assigned cache questions. The local
//! endpoint predicts at request time on B/C. A uses controlled probes.
#[path = "learning_deferred.rs"]
mod deferred;
#[path = "learning_inference.rs"]
mod inference;
use super::*;
use codex_hepta_agentd::AgentdTerminalUseV1 as PendingUse;
const HISTORY: &str = "HEPTA_TEST_CACHE_TERMINAL_HISTORY";
const PENDING: &str = "HEPTA_TEST_CACHE_PENDING_REVIEW";
use codex_hepta_agentd::AgentdTerminalComparisonV1 as Item;
use codex_hepta_agentd::AgentdTerminalPanelV1 as Panel;
use std::io::BufRead;
use std::io::BufReader;

const COLD: &str = "HEPTA_TEST_CACHE_RESTART";
const SLOT: &str = "HEPTA_TEST_CACHE_SLOT";
const PEER: &str = "HEPTA_TEST_CACHE_SOCKET";
const TEST: &str = "learning_fit::cache::calendar_refresh_with_external_questions";

#[derive(Clone)]
struct Questions(Arc<std::sync::Mutex<BufReader<UnixStream>>>);

impl Questions {
    fn connect() -> TestResult<Self> {
        let peer = UnixStream::connect(std::env::var_os(PEER).ok_or("missing task owner")?)?;
        Self::from_stream(peer)
    }

    fn from_stream(peer: UnixStream) -> TestResult<Self> {
        let timeout = Some(Duration::from_secs(10));
        peer.set_read_timeout(timeout)?;
        peer.set_write_timeout(timeout)?;
        Ok(Self(Arc::new(std::sync::Mutex::new(BufReader::new(peer)))))
    }

    fn ask<const N: usize>(&self, data: &str) -> TestResult<[String; N]> {
        let mut stream = self.0.lock().map_err(|_| "task stream")?;
        writeln!(stream.get_mut(), "{data}")?;
        let mut response = String::new();
        (&mut *stream).take(1025).read_line(&mut response)?;
        if response.len() > 1024 || !response.ends_with('\n') {
            return Err("unterminated question".into());
        }
        Ok(serde_json::from_str::<Vec<String>>(&response)?
            .try_into()
            .map_err(|_| "wrong reply width")?)
    }
}

fn key(word: &str) -> TestResult<&'static str> {
    match word {
        "read" => Ok("read"),
        "abstain" => Ok("abstain"),
        _ => Err("invalid label".into()),
    }
}

fn request_for_panel(evaluation: Digest32) -> LearningIterationRequestV1 {
    let mut request = test_request(Scenario::Stable);
    request.budget.maximum_dataset_rows = 12;
    request.evaluation_profile = evaluation;
    request
}

// Aborting the driver does not join every terminal worker. In this isolated
// test there is one writer and no new admissions after shutdown. Make its
// release of *both* original files observable before starting the reader.
fn terminal_released(root: &Path) -> std::io::Result<bool> {
    let witness = File::open(root.join("witness"))?;
    let ledger = File::open(root.join("ledger"))?;
    for file in [&witness, &ledger] {
        match file.try_lock() {
            Ok(()) => {}
            Err(std::fs::TryLockError::WouldBlock) => return Ok(false),
            Err(std::fs::TryLockError::Error(error)) => return Err(error),
        }
    }
    Ok(true)
}

async fn wait_for_terminal_release(root: &Path, budget: Duration) -> std::io::Result<()> {
    let start = std::time::Instant::now();
    while !terminal_released(root)? {
        let left = budget.saturating_sub(start.elapsed());
        if left.is_zero() {
            return Err(std::io::Error::new(
                std::io::ErrorKind::TimedOut,
                "terminal owner still holds history",
            ));
        }
        tokio::time::sleep(left.min(Duration::from_millis(2))).await;
    }
    Ok(())
}

#[tokio::test]
async fn cold_reader_waits_for_both_terminal_files() -> TestResult<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path();
    assert_eq!(
        terminal_released(root).unwrap_err().kind(),
        std::io::ErrorKind::NotFound
    );
    for name in ["witness", "ledger"] {
        std::fs::write(root.join(name), name.as_bytes())?;
    }
    for name in ["witness", "ledger"] {
        let writer = File::open(root.join(name))?;
        writer.try_lock()?;
        assert!(!terminal_released(root)?);
        assert_eq!(
            wait_for_terminal_release(root, Duration::ZERO)
                .await
                .unwrap_err()
                .kind(),
            std::io::ErrorKind::TimedOut
        );
        let release = async move {
            tokio::task::yield_now().await;
            drop(writer);
        };
        let (ready, ()) = tokio::join!(
            wait_for_terminal_release(root, Duration::from_secs(1)),
            release
        );
        ready?;
        assert!(terminal_released(root)?);
        assert_eq!(std::fs::read(root.join(name))?, name.as_bytes());
    }
    Ok(())
}

// A fixed panel may be booked between terminal actions. Never hold an
// observer callback or the runtime thread while waiting for the remote owner.
async fn panel_exchange(peer: &Questions, question: String, expected: &str) -> TestResult<()> {
    let peer = peer.clone();
    let (question, [echo, status]) = tokio::task::spawn_blocking(move || -> TestResult<_> {
        let reply = peer.ask::<2>(&question)?;
        Ok((question, reply))
    })
    .await??;
    if echo != question || status != expected {
        return Err("wrong frozen panel acknowledgement".into());
    }
    Ok(())
}

async fn run_slot(peer: &Questions, slot: u8) -> TestResult<()> {
    let (assignment, labels, tasks) = if std::env::var_os(deferred::DEFERRED).is_some() {
        let assignment = deferred::Assignment::open(peer, slot)?;
        let tasks = assignment.tasks[3..8].to_vec();
        (Some(assignment), None, tasks)
    } else {
        let [a, b, c, t0, t1, t2, t3, t4] = peer.ask(&format!("A {slot}"))?;
        (
            None,
            Some([key(&a)?, key(&b)?, key(&c)?]),
            vec![t0, t1, t2, t3, t4],
        )
    };
    let mut plan = Vec::new();
    let mut names = Vec::new();
    for (i, digest) in tasks.iter().enumerate() {
        let id = if assignment.is_some() {
            digest.clone()
        } else {
            i.to_string()
        };
        let left = format!("cache-left-{id}");
        let right = format!("cache-right-{id}");
        plan.push(Item {
            task_digest: digest.parse()?,
            candidate_run: fixture::id(&format!("{left}.episode")),
            parent_run: fixture::id(&format!("{right}.episode")),
        });
        names.push((left, right));
    }
    let use_name = assignment.as_ref().map_or_else(
        || "c-cache-use".to_owned(),
        |a| format!("c-use-{}", a.tasks[8]),
    );
    let use_id = fixture::id(&format!("{use_name}.episode"));
    let prepaid = std::env::var_os("HEPTA_TEST_CACHE_PREPAID").is_some();
    let observe = std::env::var_os("HEPTA_TEST_CACHE_OBSERVED").is_some();
    if observe && (prepaid || assignment.is_none()) {
        return Err("observed mode requires separate deferred scoring".into());
    }
    let turns = if observe { 27 } else { 17 };
    let request = request_for_panel(Panel::evaluation_profile(&plan)?);
    let setup::Trained {
        server,
        mut host,
        lane: (mut lane, mut inbox),
        mut control,
        binding,
        mut ports,
    } = if let Some(a) = &assignment {
        panel::routed::train_scored(request, turns, 3, |j, action| a.after(j, "train", action))
            .await?
    } else {
        let labels = labels.ok_or("missing labels")?;
        panel::routed::train_scored(request, turns, labels.len(), |j, _| {
            observer::ObserverMode::ExactMatch(labels[j])
        })
        .await?
    };
    let dir = ports.storage.path().to_path_buf();
    let payload = std::fs::read(dir.join("candidate"))?;
    let (challenger, incumbent) = inference::Head::pair(&ports, &binding)?;
    challenger.negative_controls()?;
    if observe {
        let proposed = ports.read_candidate()?;
        // Record actual terminal outputs without a label. The evaluation suffix
        // starts only after all ten acknowledgements have been submitted.
        let mut seen = std::collections::BTreeSet::new();
        for (j, task) in tasks.iter().enumerate() {
            let i = j + 3;
            for (role, word, model) in [
                ("candidate", proposed, &challenger),
                ("parent", "abstain", &incumbent),
            ] {
                let name = format!("observe-{role}-{task}");
                let sample = inference::invoke(
                    &mut host,
                    &mut control,
                    &server,
                    &name,
                    word,
                    observer::ObserverMode::Censored,
                    model.clone(),
                )
                .await?;
                let receipt = sample.append.event_digest;
                if receipt == Digest32::ZERO || !seen.insert(receipt.to_string()) {
                    return Err("repeated observation".into());
                }
                let message = format!("O {slot} {i} {task} {role} {word} {receipt}");
                panel_exchange(peer, message, "observed").await?;
            }
        }
        assert_eq!(seen.len(), 10);
        assert_eq!(host.records().await?.len(), 32);
    }
    let window = Panel::open_models(
        &ports.handle,
        ports.pending.as_ref().ok_or("no evaluation reservation")?,
        AgentdTerminalHeadV1 {
            fitted: ports.fitted.as_ref().ok_or("fit")?,
            profile: &ports.profile,
            payload: &payload,
        },
        AgentdTerminalParentV1::Constant(fixture::id("abstain")),
        plan,
    )
    .await?;
    let (proposal, parent) = window.actions();
    let action = key(proposal.as_str())?;
    assert_eq!(action, ports.read_candidate()?);
    assert_eq!(parent.as_str(), "abstain");
    if prepaid {
        let a = assignment
            .as_ref()
            .ok_or("prepaid requires assigned tasks")?;
        let question = format!("P {slot} {} {} {action} abstain", a.tasks[3], a.tasks[7]);
        panel_exchange(peer, question, "booked").await?;
    }
    let mut pairs = Vec::new();
    for (i, (left_name, right_name)) in names.iter().enumerate() {
        let (test, control_score) = if let Some(a) = &assignment {
            (
                a.after(i + 3, "candidate", action),
                a.after(i + 3, "parent", "abstain"),
            )
        } else {
            let [target] = peer.ask(&format!("B {slot} {i} {action} abstain"))?;
            let correct = key(&target)?;
            (
                observer::ObserverMode::ExactMatch(correct),
                observer::ObserverMode::ExactMatch(correct),
            )
        };
        let left = inference::invoke(
            &mut host,
            &mut control,
            &server,
            left_name,
            action,
            test,
            challenger.clone(),
        )
        .await?;
        let right = inference::invoke(
            &mut host,
            &mut control,
            &server,
            right_name,
            "abstain",
            control_score,
            incumbent.clone(),
        )
        .await?;
        pairs.push([left, right]);
    }
    if prepaid || observe {
        let a = assignment.as_ref().ok_or("missing panel assignment")?;
        let question = format!("V {slot} {} {} {action} abstain", a.tasks[3], a.tasks[7]);
        panel_exchange(peer, question, "verified").await?;
    }
    let decision = window.read_back(&pairs).await?;
    let update = decision.0 == LearningEvaluationDispositionV1::Qualified;
    let (reservation, seal) = window.prepare_next_use(&pairs, use_id.clone()).await?;
    persist(&dir.join("reservation"), &reservation)?;
    ports.selection_evidence = Some(seal);
    let expected = decision.0;
    ports.evaluation = Some(decision);
    let frozen = panel::routed::select(&mut lane, &mut inbox, &mut ports, expected).await?;
    let selected = std::fs::read(dir.join("selection"))?;
    let parent = binding.request.selected_bundle.digest()?;
    let chosen = if selected == parent.as_array() {
        assert!(!update);
        "abstain"
    } else {
        assert!(update);
        let Obs::Training { candidate, .. } = &ports.fitted.as_ref().ok_or("fit")?.observation
        else {
            return Err("no trained head".into());
        };
        assert_eq!(candidate.digest()?.as_array(), selected.as_slice());
        let mut cut = parent.as_array().to_vec();
        cut.extend_from_slice(&selected);
        persist(&dir.join("cutover"), &cut)?;
        ports.read_candidate()?
    };
    let use_window = window
        .open_next_use(&frozen, &pairs, use_id.clone(), &selected)
        .await?;
    assert_eq!(use_window.action().as_str(), chosen);
    drop(window);
    drop(pairs);
    let scoring = if let Some(a) = &assignment {
        a.after(8, "use", chosen)
    } else {
        let [next] = peer.ask(&format!("C {slot} {chosen}"))?;
        observer::ObserverMode::ExactMatch(key(&next)?)
    };
    let used = inference::invoke(
        &mut host,
        &mut control,
        &server,
        &use_name,
        chosen,
        scoring,
        (if update { challenger } else { incumbent }).selected(&dir),
    )
    .await?;
    let mut checkpoint = selected.clone();
    checkpoint.extend_from_slice(used.append.event_digest.as_array());
    persist(&dir.join("checkpoint"), &checkpoint)?;
    ports.used = Some(used.clone());
    let receipt = ports
        .respond(Stage::NextUse, &frozen)
        .await?
        .ok_or("missing observer receipt")?;
    let saved = std::fs::read(dir.join("checkpoint"))?;
    let change = if update {
        Some(std::fs::read(dir.join("cutover"))?)
    } else {
        None
    };
    let selected_bundle = if update {
        let Obs::Training { candidate, .. } = &ports.fitted.as_ref().ok_or("fit")?.observation
        else {
            return Err("no candidate".into());
        };
        candidate.as_ref().clone()
    } else {
        binding.request.selected_bundle.clone()
    };
    // The child has a read-only role. It never opens the live terminal or sends a request.
    let copy = tempfile::tempdir()?;
    for name in ["payload", "witness", "selection", "reservation"] {
        persist(&copy.path().join(name), &std::fs::read(dir.join(name))?)?;
    }
    panel::copy_ledger(&host, &copy.path().join("terminal"))?;
    let start = restart_input(
        &ports,
        &binding,
        frozen.head_digest,
        &selected_bundle,
        use_id.as_str(),
    )?;
    let cold = std::process::Command::new(std::env::current_exe()?)
        .current_dir(copy.path())
        .env(COLD, start)
        .env(PENDING, "1")
        .env(HISTORY, copy.path().join("terminal"))
        .env_remove(PEER)
        .env_remove(SLOT)
        .args(["--ignored", "--exact", TEST])
        .status()?;
    assert!(cold.success());
    assert_eq!(
        std::fs::read(copy.path().join("pending-action"))?,
        chosen.as_bytes()
    );
    let observed_bit = [u8::from(used.intent.outcome.value == Some(FixedQ32::ONE))];
    assert_eq!(
        std::fs::read(copy.path().join("observed-score"))?,
        observed_bit
    );
    let saved_intent = std::fs::read(dir.join("reservation"))?;
    let resumed =
        PendingUse::resume_observed(&ports.handle, &frozen, &selected, &saved_intent).await?;
    assert_eq!(resumed.action().as_str(), chosen);
    lane.confirm_panel_use(&resumed, &used, &saved, change.as_deref(), receipt)
        .await
        .map_err(|e| format!("panel use {e:?}"))?;
    let Ok(Progress::Complete(done)) = lane.drive().await else {
        return Err("next use did not complete".into());
    };
    assert_eq!(done.receipts.len(), if update { 7 } else { 6 });
    // C is consumed only by the independent observer, never via a stage inbox.
    assert!(lane.take_pending_use().is_none());
    assert!(!ports.dispatched.contains(&Stage::NextUse));
    assert_eq!(ports.dispatched.len() + 1, done.receipts.len());
    let records = usize::from(turns) * 2;
    assert_eq!(host.records().await?.len(), records);
    // Keep the original terminal ledger and its separate witness after shutdown.
    let retained_root = std::mem::replace(&mut host.root, tempfile::tempdir()?);
    host.shutdown().await;
    drop(lane);
    let history = retained_root.path().join("learning");
    wait_for_terminal_release(&history, Duration::from_secs(3)).await?;
    let head = done.head_digest;
    let restart = restart_input(&ports, &binding, head, &selected_bundle, use_id.as_str())?;
    let status = std::process::Command::new(std::env::current_exe()?)
        .current_dir(&dir)
        .env(COLD, restart)
        .env_remove(PENDING)
        .env(HISTORY, history)
        .env_remove(PEER)
        .env_remove(SLOT)
        .args(["--ignored", "--exact", TEST])
        .status()?;
    assert!(status.success());
    assert_eq!(std::fs::read(dir.join("observed-score"))?, observed_bit);
    assert_eq!(std::fs::read(dir.join("cache-action"))?, chosen.as_bytes());
    let mut message = format!("R {slot} {chosen} {} {records}", done.receipts.len());
    if assignment.is_some() {
        message.push_str(&format!(" {}", observed_bit[0]));
    }
    let [accepted] = peer.ask(&message)?;
    assert_eq!(accepted, "recorded");
    Ok(())
}

fn restart_input(
    ports: &Fit,
    binding: &Binding,
    head: Digest32,
    chosen: &CellCompatibilityBundleV1,
    use_id: &str,
) -> TestResult<String> {
    let fit = ports.fitted.as_ref().ok_or("training")?;
    let model = fit.trained.artifact();
    let request = &binding.request;
    Ok(serde_json::to_string(&[
        request.agent_id.to_string(),
        request.source_run_id.to_string(),
        request.completed_task_receipt.to_string(),
        request.envelope.objective_digest.to_string(),
        request.envelope.expiry_unix_seconds.to_string(),
        binding.owners.evidence_trust_digest.to_string(),
        terminal_fit_rule_v1(&ports.profile)?.to_string(),
        head.to_string(),
        chosen.digest()?.to_string(),
        model.artifact_digest.to_string(),
        model.dataset_digest.to_string(),
        model.sensor_core_digest.to_string(),
        model.training_profile_digest.to_string(),
        request.evaluation_profile.to_string(),
        use_id.to_owned(),
    ])?)
}

fn cold(input: &str) -> TestResult<()> {
    let tokens: Vec<String> = serde_json::from_str(input)?;
    let [
        agent,
        source,
        task,
        objective,
        expiry,
        trust,
        rule,
        head,
        selection,
        artifact,
        dataset,
        sensor,
        profile,
        evaluation,
        expected_use,
    ] = tokens.as_slice()
    else {
        return Err("restart evidence".into());
    };
    let mut request = request_for_panel(evaluation.parse()?);
    request.agent_id = fixture::id(agent);
    request.source_run_id = fixture::id(source);
    request.completed_task_receipt = task.parse()?;
    request.envelope.objective_digest = objective.parse()?;
    request.envelope.expiry_unix_seconds = expiry.parse()?;
    let mut owners = fixture::owners();
    owners.evidence_trust_digest = trust.parse()?;
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        rule.parse()?,
    )?;
    let here = Path::new(".");
    let binding = Binding {
        request,
        owners,
        scope,
    };
    let deadline = std::time::Instant::now() + Duration::from_secs(3);
    let mut owner = loop {
        match Owner::recover(rw(here, "payload")?, rw(here, "witness")?, binding.clone()) {
            Ok(o) => break o,
            Err(Error::Unavailable) if std::time::Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(10));
            }
            Err(e) => return Err(format!("failed resume {e:?}").into()),
        }
    };
    let terminal = std::path::PathBuf::from(std::env::var_os(HISTORY).ok_or("missing history")?);
    let ticket = std::fs::read("reservation")?;
    let bytes = std::fs::read("selection")?;
    let frozen = owner.snapshot().map_err(|e| format!("reader {e:?}"))?;
    let (observed_run, observed_action, score) =
        panel::closed_result(&terminal, frozen, &bytes, &ticket)?;
    assert_eq!(observed_run.as_str(), expected_use);
    persist(
        Path::new("observed-score"),
        &[u8::from(score == FixedQ32::ONE)],
    )?;
    if std::env::var_os(PENDING).is_some() {
        assert_eq!(
            owner.reserve(u64::MAX),
            Ok(codex_hepta_agentd::AgentdLearningActionV1::ReadBack(
                Stage::NextUse
            ))
        );
        let pending = owner
            .snapshot()
            .map_err(|e| format!("pending snapshot {e:?}"))?;
        assert_eq!(pending.head_digest.to_string(), *head);

        let (run, action) = PendingUse::expected_use(pending, &bytes, &ticket)?;
        assert_eq!(run, observed_run);
        assert_eq!(action, observed_action);
        persist(Path::new("pending-action"), action.as_str().as_bytes())?;
        return Ok(());
    }
    assert_eq!(
        owner.reserve(u64::MAX),
        Ok(codex_hepta_agentd::AgentdLearningActionV1::Complete)
    );
    let snapshot = owner
        .snapshot()
        .map_err(|err| format!("recovered state {err:?}"))?;
    assert_eq!(snapshot.head_digest.to_string(), *head);
    let chosen = owner
        .selected()
        .map_err(|err| format!("valid state {err:?}"))?
        .ok_or("missing model")?;
    assert_eq!(chosen.digest()?.to_string(), *selection);
    restart::verify_files(here, snapshot, chosen)?;
    let action = if chosen == &binding.request.selected_bundle {
        assert_eq!(chosen.components.heads, fixture::digest("constant-abstain"));
        "abstain"
    } else {
        let pin = TabularPayloadPinV1 {
            payload_digest: chosen.components.heads,
            artifact_digest: artifact.parse()?,
            objective_digest: objective.parse()?,
            dataset_digest: dataset.parse()?,
            sensor_core_digest: sensor.parse()?,
            training_profile_digest: profile.parse()?,
            generation: chosen.generation,
        };
        assert_eq!(
            chosen.training_lineage.as_ref().ok_or("lineage")?.dataset,
            pin.dataset_digest
        );
        let payload = std::fs::read("candidate")?;
        let model = LoadedTabularOperatorV1::from_pinned_payload(&payload, &pin)?;
        let input = fixture::id("terminal");
        let r = model.predict(&input, &fixture::id("read"))?;
        let a = model.predict(&input, &fixture::id("abstain"))?;
        if r.value > a.value { "read" } else { "abstain" }
    };
    assert_eq!(observed_action.as_str(), action);
    persist(Path::new("cache-action"), action.as_bytes())?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires the independent calendar refresh task server"]
async fn calendar_refresh_with_external_questions() -> TestResult<()> {
    if let Ok(input) = std::env::var(COLD) {
        return cold(&input);
    }
    if let Ok(text) = std::env::var(SLOT) {
        let slot = text.parse::<u8>()?;
        assert!(slot < 8);
        let peer = Questions::connect()?;
        return tokio::task::LocalSet::new()
            .run_until(run_slot(&peer, slot))
            .await;
    }
    // Each daemon owns one process-wide Codex home. Start fresh for every
    // clock group, then recover that one selection in a separate child.
    for slot in 0..8 {
        let child = std::process::Command::new(std::env::current_exe()?)
            .env(SLOT, slot.to_string())
            .args(["--ignored", "--exact", TEST])
            .status()?;
        assert!(child.success());
    }
    Ok(())
}
