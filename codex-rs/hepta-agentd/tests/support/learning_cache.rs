//! Optional qualification with externally assigned cache questions. The local
//! endpoint predicts at request time on B/C. A uses controlled probes.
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

struct Questions(BufReader<UnixStream>);

impl Questions {
    fn connect() -> TestResult<Self> {
        let peer = UnixStream::connect(std::env::var_os(PEER).ok_or("missing task owner")?)?;
        let timeout = Some(Duration::from_secs(10));
        peer.set_read_timeout(timeout)?;
        peer.set_write_timeout(timeout)?;
        Ok(Self(BufReader::new(peer)))
    }

    fn ask<const N: usize>(&mut self, data: &str) -> TestResult<[String; N]> {
        writeln!(self.0.get_mut(), "{data}")?;
        let mut response = String::new();
        (&mut self.0).take(1025).read_line(&mut response)?;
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

async fn run_slot(peer: &mut Questions, slot: u8) -> TestResult<()> {
    let [a, b, c, t0, t1, t2, t3, t4] = peer.ask(&format!("A {slot}"))?;
    let mut plan = Vec::new();
    for (i, digest) in [t0, t1, t2, t3, t4].iter().enumerate() {
        plan.push(Item {
            task_digest: digest.parse()?,
            candidate_run: fixture::id(&format!("cache-left-{i}.episode")),
            parent_run: fixture::id(&format!("cache-right-{i}.episode")),
        });
    }
    let request = request_for_panel(Panel::evaluation_profile(&plan)?);
    let labels = [key(&a)?, key(&b)?, key(&c)?];
    let setup::Trained {
        server,
        mut host,
        mut lane,
        mut control,
        binding,
        mut ports,
    } = setup::train_questions(request, 17, &labels).await?;
    let dir = ports.storage.path().to_path_buf();
    let payload = std::fs::read(dir.join("candidate"))?;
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
    let (challenger, incumbent) = inference::Head::pair(&ports, &binding)?;
    challenger.negative_controls()?;
    let mut pairs = Vec::new();
    for i in 0..5 {
        let [target] = peer.ask(&format!("B {slot} {i} {action} abstain"))?;
        let correct = key(&target)?;
        let left = inference::invoke(
            &mut host,
            &mut control,
            &server,
            &format!("cache-left-{i}"),
            action,
            correct,
            challenger.clone(),
        )
        .await?;
        let right = inference::invoke(
            &mut host,
            &mut control,
            &server,
            &format!("cache-right-{i}"),
            "abstain",
            correct,
            incumbent.clone(),
        )
        .await?;
        pairs.push([left, right]);
    }
    let decision = window.read_back(&pairs).await?;
    let update = decision.0 == LearningEvaluationDispositionV1::Qualified;
    let (reservation, seal) = window
        .prepare_next_use(&pairs, fixture::id("c-cache-use.episode"))
        .await?;
    persist(&dir.join("reservation"), &reservation)?;
    ports.selection_evidence = Some(seal);
    ports.evaluation = Some(decision);
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::NextUse))
    );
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
    let frozen = ports.pending.clone().ok_or("missing pending use")?;
    let use_window = window
        .open_next_use(
            &frozen,
            &pairs,
            fixture::id("c-cache-use.episode"),
            &selected,
        )
        .await?;
    assert_eq!(use_window.action().as_str(), chosen);
    drop(window);
    drop(pairs);
    let [next] = peer.ask(&format!("C {slot} {chosen}"))?;
    let used = inference::invoke(
        &mut host,
        &mut control,
        &server,
        "c-cache-use",
        chosen,
        key(&next)?,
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
    let start = restart_input(&ports, &binding, frozen.head_digest, &selected_bundle)?;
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
    let observed_bit = [u8::from(next == chosen)];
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
    let Ok(Progress::Complete(done)) = lane.drive(&mut ports).await else {
        return Err("next use did not complete".into());
    };
    assert_eq!(done.receipts.len(), if update { 7 } else { 6 });
    assert_eq!(ports.dispatched.len(), done.receipts.len());
    assert_eq!(host.records().await?.len(), 34);
    // Keep the original terminal ledger and its separate witness after shutdown.
    let retained_root = std::mem::replace(&mut host.root, tempfile::tempdir()?);
    host.shutdown().await;
    drop(lane);
    let head = done.head_digest;
    let restart = restart_input(&ports, &binding, head, &selected_bundle)?;
    let status = std::process::Command::new(std::env::current_exe()?)
        .current_dir(&dir)
        .env(COLD, restart)
        .env_remove(PENDING)
        .env(HISTORY, retained_root.path().join("learning"))
        .env_remove(PEER)
        .env_remove(SLOT)
        .args(["--ignored", "--exact", TEST])
        .status()?;
    assert!(status.success());
    assert_eq!(std::fs::read(dir.join("observed-score"))?, observed_bit);
    assert_eq!(std::fs::read(dir.join("cache-action"))?, chosen.as_bytes());
    let [accepted] = peer.ask(&format!("R {slot} {chosen} {} 34", done.receipts.len()))?;
    assert_eq!(accepted, "recorded");
    Ok(())
}

fn restart_input(
    ports: &Fit,
    binding: &Binding,
    head: Digest32,
    chosen: &CellCompatibilityBundleV1,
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
    assert_eq!(observed_run, fixture::id("c-cache-use.episode"));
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
    let snapshot = owner.snapshot().expect("recovered state");
    assert_eq!(snapshot.head_digest.to_string(), *head);
    let chosen = owner
        .selected()
        .expect("valid state")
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
        let mut peer = Questions::connect()?;
        return tokio::task::LocalSet::new()
            .run_until(run_slot(&mut peer, slot))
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
