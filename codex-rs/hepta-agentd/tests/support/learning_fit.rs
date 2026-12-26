//! A local qualification host. Two actual terminal observations train a
//! tabular head. A disjoint pair chooses between it and the constant parent.
//! The final task consumes the test host's persisted decision. No release.
use super::*;
use codex_hepta_agentd::AgentdTerminalDatasetV1;
use codex_hepta_agentd::AgentdTerminalFitV1;
use codex_hepta_agentd::AgentdTerminalHeadV1;
use codex_hepta_agentd::AgentdTerminalPairV1;
use codex_hepta_agentd::AgentdTerminalParentV1;
use codex_hepta_agentd::AgentdTerminalProbeV1;
use codex_hepta_agentd::DecisionReplayBindingV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedDecisionReplayBindingV1;
use codex_hepta_agentd::decision_replay_binding_payload_v1;
use codex_hepta_agentd::terminal_fit_rule_v1;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::path::Path;

#[derive(Clone, Copy)]
#[repr(u8)]
enum ScoreUse {
    Predict = 1,
    Evaluate = 2,
    Recover = 3,
}

// The external numeric implementation is opt-in for this fixture only.
// No identifiers, model payload, journal entries, keys or labels cross the socket.
// A configured peer must answer and must agree with the strict host contract.
fn strictly_better(stage: ScoreUse, incumbent: FixedQ32, proposed: FixedQ32) -> TestResult<bool> {
    let expected = proposed > incumbent;
    let Some(path) = std::env::var_os("HEPTA_TEST_HIA_SCORE_SOCKET") else {
        return Ok(expected);
    };
    let mut peer = UnixStream::connect(path)?;
    let timeout = Some(Duration::from_secs(3));
    peer.set_read_timeout(timeout)?;
    peer.set_write_timeout(timeout)?;
    let mut frame = [0_u8; 17];
    frame[0] = stage as u8;
    frame[1..9].copy_from_slice(&incumbent.raw().to_le_bytes());
    frame[9..].copy_from_slice(&proposed.raw().to_le_bytes());
    peer.write_all(&frame)?;
    peer.shutdown(std::net::Shutdown::Write)?;
    let mut reply = [0_u8; 2];
    peer.read_exact(&mut reply)?;
    if reply[0] != frame[0] || reply[1] > 1 || (reply[1] == 1) != expected {
        return Err("numeric score contract mismatch".into());
    }
    Ok(reply[1] == 1)
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Scenario {
    Stable,
    Retain,
    Delayed,
    Shift,
    Matched,
}

impl Scenario {
    fn first(self) -> &'static str {
        match self {
            Self::Retain | Self::Delayed => "abstain",
            _ => "read",
        }
    }

    fn first_use_key(self) -> &'static str {
        match self {
            Self::Shift | Self::Matched | Self::Retain => "abstain",
            _ => "read",
        }
    }

    fn second_key(self) -> &'static str {
        match self {
            Self::Shift | Self::Matched => "abstain",
            _ => "read",
        }
    }

    fn final_action(self) -> &'static str {
        match self {
            Self::Shift | Self::Retain => "abstain",
            _ => "read",
        }
    }

    fn probes(self) -> &'static [&'static str] {
        match self {
            Self::Shift => &["abstain", "abstain"],
            Self::Matched => &["read", "abstain"],
            _ => &[],
        }
    }

    fn case(self) -> &'static str {
        match self {
            Self::Stable => "learning_fit::owner_fit_qualified_then_use",
            Self::Retain => "learning_fit::owner_fit_distribution_change_retains_parent",
            Self::Delayed => "learning_fit::adopt_after_retention",
            Self::Shift => "learning_fit::adopt_two_successive_generations",
            Self::Matched => "learning_fit::retain_on_equal_budget_mixed_probes",
        }
    }
}

struct Fit {
    handle: SharedTerminalRuntimeHandleV1,
    keys: Arc<owners::Signing>,
    policy: Sha256Digest,
    profile: TerminalCellProfileV1,
    captures: Vec<Capture>,
    frozen: Option<AgentdTerminalDatasetV1>,
    fitted: Option<AgentdTerminalFitV1>,
    pending: Option<Snapshot>,
    evaluation: Option<(LearningEvaluationDispositionV1, Digest32)>,
    used: Option<Capture>,
    storage: tempfile::TempDir,
    dispatched: Vec<Stage>,
}

fn persist(path: &Path, bytes: &[u8]) -> TestResult<Digest32> {
    let mut file = File::create_new(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    assert_eq!(std::fs::read(path)?, bytes);
    Ok(Digest32::of_bytes(bytes))
}

impl Fit {
    async fn begin_models(
        &self,
        previous: Option<&Fit>,
        runs: [&str; 2],
        payload: &[u8],
    ) -> TestResult<AgentdTerminalPairV1> {
        let bytes;
        let baseline = match previous {
            None => AgentdTerminalParentV1::Constant(fixture::id("abstain")),
            Some(fit) => {
                bytes = std::fs::read(fit.storage.path().join("candidate"))?;
                AgentdTerminalParentV1::Learned(AgentdTerminalHeadV1 {
                    fitted: fit.fitted.as_ref().ok_or("parent")?,
                    profile: &fit.profile,
                    payload: &bytes,
                })
            }
        };
        Ok(AgentdTerminalPairV1::open_models(
            &self.handle,
            self.pending.as_ref().ok_or("evaluation not dispatched")?,
            AgentdTerminalHeadV1 {
                fitted: self.fitted.as_ref().ok_or("candidate")?,
                profile: &self.profile,
                payload,
            },
            baseline,
            runs.map(|name| fixture::id(&format!("{name}.episode"))),
        )
        .await?)
    }

    async fn begin_pair(
        &self,
        left: (&str, &str),
        right: (&str, &str),
    ) -> TestResult<AgentdTerminalPairV1> {
        let probe = |(name, action): (&str, &str)| AgentdTerminalProbeV1 {
            run: fixture::id(&format!("{name}.episode")),
            action: fixture::id(action),
        };
        Ok(AgentdTerminalPairV1::open(
            &self.handle,
            self.pending.as_ref().ok_or("evaluation not dispatched")?,
            &self.profile,
            probe(left),
            probe(right),
        )
        .await?)
    }

    async fn freeze(&mut self, snapshot: &Snapshot) -> TestResult<Obs> {
        let Reply::Snapshot(ledger) = self.handle.call(Request::Snapshot).await? else {
            return Err("snapshot".into());
        };
        let plan = DatasetFreezePlanV2 {
            snapshot_id: fixture::id("terminal.training"),
            objective_digest: snapshot.request.envelope.objective_digest,
            inclusion_policy_digest: fixture::digest("all-scored-terminal-events"),
        };
        let signed = self.keys.sign(
            LearningEvidenceRoleV1::Evaluator,
            &dataset_freeze_signing_payload_v2(&ledger, &plan)?,
        )?;
        let frozen = AgentdTerminalDatasetV1::freeze(&self.handle, snapshot, plan, signed).await?;
        assert_eq!(
            frozen.receipt().snapshot.source_record_digests.len(),
            2 * self.captures.len()
        );
        let output = frozen.observation().clone();
        self.frozen = Some(frozen);
        Ok(output)
    }

    async fn fit(&mut self, snapshot: &Snapshot) -> TestResult<Obs> {
        let frozen = self.frozen.take().ok_or("freeze missing")?;
        let mut signatures = Vec::new();
        for item in &self.captures {
            let source = &item.binding;
            let binding = DecisionReplayBindingV1 {
                dataset_digest: frozen.receipt().snapshot.dataset_digest,
                decision_record_id: source.decision_record_id.clone(),
                decision_event_digest: source.decision_event_digest,
                decision_support_digest: source.decision_support_digest,
                source_owner: source.source_owner.clone(),
                source_policy_id: source.source_policy_id,
                source_policy_revision: source.source_policy_revision,
                source_support_digest: source.source_support_digest,
                consumer: source.consumer.clone(),
                consumer_workspace_digest: source.consumer_workspace_digest,
                parameter_scope: source.parameter_scope.clone(),
                artifact_consumer: source.artifact_consumer.clone(),
            };
            let evidence = self.keys.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_replay_binding_payload_v1(&binding)?,
            )?;
            signatures.push(SignedDecisionReplayBindingV1 { binding, evidence });
        }
        let fitted = frozen
            .fit(
                &self.handle,
                snapshot,
                self.policy.clone(),
                self.profile.clone(),
                signatures,
            )
            .await?;
        let bytes = encode_tabular_payload_v1(fitted.trained.artifact())?;
        let digest = persist(&self.storage.path().join("candidate"), &bytes)?;
        let Obs::Training {
            candidate,
            artifact_bytes,
            ..
        } = &fitted.observation
        else {
            return Err("fit observation".into());
        };
        assert_eq!(candidate.components.heads, digest);
        assert_eq!(*artifact_bytes, bytes.len() as u64);
        let result = fitted.observation.clone();
        self.fitted = Some(fitted);
        Ok(result)
    }

    fn read_candidate(&self) -> TestResult<&'static str> {
        let fitted = self.fitted.as_ref().ok_or("missing candidate")?;
        let artifact = fitted.trained.artifact();
        let Obs::Training { candidate, .. } = &fitted.observation else {
            return Err("training".into());
        };
        let bytes = std::fs::read(self.storage.path().join("candidate"))?;
        let model = LoadedTabularOperatorV1::from_pinned_payload(
            &bytes,
            &TabularPayloadPinV1 {
                payload_digest: candidate.components.heads,
                artifact_digest: artifact.artifact_digest,
                objective_digest: artifact.objective_digest,
                dataset_digest: artifact.dataset_digest,
                sensor_core_digest: artifact.sensor_core_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: artifact.generation,
            },
        )?;
        let read = model.predict(&self.profile.sensor_id, &fixture::id("read"))?;
        let abstain = model.predict(&self.profile.sensor_id, &fixture::id("abstain"))?;
        if self.captures.len() == 2 {
            assert_eq!(read.value, FixedQ32::ONE);
            assert_eq!(abstain.value, FixedQ32::ZERO);
        }
        Ok(
            if strictly_better(ScoreUse::Predict, abstain.value, read.value)? {
                "read"
            } else {
                "abstain"
            },
        )
    }

    fn source(&self, snapshot: &Snapshot) -> TestResult<&Capture> {
        self.captures
            .iter()
            .find(|item| item.append.event_digest == snapshot.request.completed_task_receipt)
            .ok_or_else(|| "missing operation source".into())
    }

    async fn respond(&mut self, stage: Stage, snapshot: &Snapshot) -> TestResult<Option<Receipt>> {
        let coordinator = LearningIterationCoordinatorV1::from_snapshot(snapshot.clone())?;
        assert_eq!(coordinator.next_stage(), Some(stage));
        let mut receipt = fixture::receipt(&coordinator);
        let observation = match stage {
            Stage::Experience => Obs::Experience {
                episode_digest: self.source(snapshot)?.binding.outcome_support_digest()?,
                completed_task_receipt: self.source(snapshot)?.append.event_digest,
            },
            Stage::Dataset => self.freeze(snapshot).await?,
            Stage::Training => self.fit(snapshot).await?,
            Stage::Evaluation => {
                let Some((disposition, _)) = self.evaluation else {
                    return Ok(None);
                };
                Obs::Evaluation {
                    candidate_bundle: coordinator.candidate().ok_or("candidate")?.digest()?,
                    evaluation_profile: snapshot.request.evaluation_profile,
                    disposition,
                }
            }
            Stage::Proposal => Obs::Proposal {
                candidate_bundle: coordinator.candidate().ok_or("candidate")?.digest()?,
                proposal_id: snapshot.request.operation_id.clone(),
                composition_digest: self
                    .fitted
                    .as_ref()
                    .ok_or("fit")?
                    .trained
                    .source_use_digest(),
                disposition: LearningProposalDispositionV1::UpdateCandidates,
            },
            Stage::Selection => {
                let selected = coordinator
                    .next_task_bundle()
                    .ok_or("selection")?
                    .digest()?;
                let decision =
                    persist(&self.storage.path().join("selection"), selected.as_array())?;
                Obs::Selection {
                    candidate_bundle: selected,
                    selection_digest: decision,
                }
            }
            Stage::NextUse => {
                let Some(next) = &self.used else {
                    return Ok(None);
                };
                let selected = coordinator.next_task_bundle().ok_or("choice")?;
                let selection = std::fs::read(self.storage.path().join("selection"))?;
                assert_eq!(selection, selected.digest()?.as_array());
                let selection_digest = Digest32::of_bytes(&selection);
                let mut checkpoint = selection;
                checkpoint.extend_from_slice(next.append.event_digest.as_array());
                assert_eq!(
                    std::fs::read(self.storage.path().join("checkpoint"))?,
                    checkpoint
                );
                let checkpoint_digest = Digest32::of_bytes(&checkpoint);
                let state_partition = CellStatePartitionV1 {
                    principal_id: snapshot.request.principal_id.clone(),
                    agent_id: snapshot.request.agent_id.clone(),
                    cell_id: snapshot.request.cell_id.clone(),
                    run_id: next.binding.observation.run_id.clone(),
                };
                if selected == &snapshot.request.selected_bundle {
                    Obs::RetainedModelNextUse {
                        retained_bundle: selected.digest()?,
                        state_partition,
                        checkpoint_digest,
                        selection_digest,
                        committed_step_receipt: next.append.event_digest,
                        task_owner_publication: next.append.chain_digest,
                    }
                } else {
                    // The tabular head has no recurrent state. Record the
                    // test owner's exact old and new bundle handoff.
                    let mut transition = snapshot
                        .request
                        .selected_bundle
                        .digest()?
                        .as_array()
                        .to_vec();
                    transition.extend_from_slice(selected.digest()?.as_array());
                    let cutover = std::fs::read(self.storage.path().join("cutover"))?;
                    assert_eq!(transition, cutover);
                    Obs::NextUse {
                        candidate_bundle: selected.digest()?,
                        state_partition,
                        checkpoint_digest,
                        selection_digest,
                        committed_step_receipt: next.append.event_digest,
                        state_cutover_receipt: Digest32::of_bytes(&cutover),
                    }
                }
            }
        };
        receipt.evidence_digest = match stage {
            Stage::Experience => self.source(snapshot)?.append.chain_digest,
            Stage::Dataset => {
                self.frozen
                    .as_ref()
                    .ok_or("dataset")?
                    .receipt()
                    .snapshot
                    .dataset_digest
            }
            Stage::Training => {
                self.fitted
                    .as_ref()
                    .ok_or("fit")?
                    .trained
                    .artifact()
                    .artifact_digest
            }
            Stage::Evaluation => self.evaluation.ok_or("evaluation")?.1,
            Stage::Proposal => self
                .fitted
                .as_ref()
                .ok_or("fit")?
                .trained
                .source_use_digest(),
            Stage::Selection => {
                Digest32::of_bytes(&std::fs::read(self.storage.path().join("selection"))?)
            }
            Stage::NextUse => self.used.as_ref().ok_or("use")?.append.chain_digest,
        };
        receipt.observation = observation;
        receipt.observed_unix_seconds = owners::now_ms()? / 1000;
        Ok(Some(receipt))
    }
}

impl AgentdLearningPortsV1 for Fit {
    async fn start(
        &mut self,
        stage: Stage,
        generation: u64,
        snapshot: &Snapshot,
    ) -> Option<Receipt> {
        assert_eq!(generation, 2);
        assert!(!self.dispatched.contains(&stage));
        self.dispatched.push(stage);
        if stage == Stage::Evaluation {
            self.pending = Some(snapshot.clone());
        }
        self.respond(stage, snapshot).await.expect("real owner")
    }

    async fn read_back(
        &mut self,
        stage: Stage,
        generation: u64,
        snapshot: &Snapshot,
    ) -> Option<Receipt> {
        assert_eq!(generation, 2);
        assert!(matches!(stage, Stage::Evaluation | Stage::NextUse));
        self.respond(stage, snapshot)
            .await
            .expect("observation readback")
    }
}

async fn trial(
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    name: &str,
    action: &'static str,
    key: &'static str,
) -> TestResult<Capture> {
    let capture = observed_trial(
        host,
        control,
        server,
        name,
        action,
        observer::ObserverMode::ExactMatch(key),
    )
    .await?;
    assert_eq!(
        capture.intent.outcome.value,
        Some(FixedQ32::from_raw(i64::from(action == key) << 32))
    );
    Ok(capture)
}

async fn observed_trial(
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    name: &str,
    action: &'static str,
    mode: observer::ObserverMode,
) -> TestResult<Capture> {
    if name != "capture-first" {
        host.admit_action(name, action).await?;
    }
    let physical = responses::mount_sse_once(
        server,
        responses::sse(vec![
            responses::ev_response_created(name),
            responses::ev_message_item_added(name, ""),
            responses::ev_output_text_delta(action),
            responses::ev_assistant_message(name, action),
            responses::ev_completed(name),
        ]),
    )
    .await;
    assert_eq!(
        host.original.decision.selected_candidate_id.as_str(),
        action
    );
    let observer = observer::Observer::new(Arc::clone(&host.signing), mode);
    let monitor = host.learning(observer, Duration::from_secs(5))?;
    let mut request = host.request();
    request.prompt = format!("Return this qualification action verbatim: {action}");
    let result = host
        .driver
        .run_intelligence_with_learning(control, request, Some(&monitor), &CancellationToken::new())
        .await?;
    let NativeLearningCaptureV1::Acknowledged(capture) = result.capture else {
        return Err("missing terminal observation".into());
    };
    assert_eq!(physical.requests().len(), 1);
    Ok(*capture)
}

fn rw(dir: &Path, name: &str) -> std::io::Result<File> {
    File::options().read(true).write(true).open(dir.join(name))
}

#[path = "learning_continuation.rs"]
mod continuation;

#[path = "learning_restart.rs"]
mod restart;

fn test_request(scenario: Scenario) -> LearningIterationRequestV1 {
    let mut request = fixture::request();
    if !scenario.probes().is_empty() {
        // Four additional probe tasks, two signed records per task.
        request.budget.maximum_dataset_rows = 18;
    }
    request.budget.maximum_dataset_bytes = 65_536;
    request.budget.maximum_artifact_bytes = 65_536;
    request.budget.maximum_training_milliseconds = 5_000;
    request.evaluation_profile = if matches!(scenario, Scenario::Stable) {
        fixture::digest("paired-exact-score-strict-win-v1")
    } else {
        AgentdTerminalPairV1::model_evaluation_profile()
    };
    request.selected_bundle.components.heads = fixture::digest("constant-abstain");
    request.selected_artifact_digest = request.selected_bundle.components.heads;
    request
}

async fn exercise(scenario: Scenario) -> TestResult<()> {
    let key = scenario.first();
    if let Ok(control) = std::env::var(restart::CONTROL) {
        return restart::resume(scenario, &control);
    }
    let server = responses::start_mock_server().await;
    let mut handle = None;
    let mut host = host::DriverHost::start_configured(
        &server.uri(),
        8 + 2 * u8::try_from(scenario.probes().len())?,
        |mut config, _, _| {
            handle = Some(config.install_terminal_learning()?);
            assert!(matches!(
                config.install_terminal_learning(),
                Err(codex_hepta_agentd::AgentdError::Invalid(_))
            ));
            Ok(config)
        },
    )
    .await?;
    let mut lane = handle.ok_or("host lane")?;
    let mut control = DurableInferenceControl::open(host.root.path().join("driver"), 16)?;
    let a1 = trial(
        &mut host,
        &mut control,
        &server,
        "capture-first",
        "read",
        "read",
    )
    .await?;
    let a2 = trial(
        &mut host,
        &mut control,
        &server,
        "a-abstain",
        "abstain",
        "read",
    )
    .await?;
    let mut request = test_request(scenario);
    request.agent_id = fixture::id(host.identity.agent_id.as_str());
    request.source_run_id = a2.binding.observation.run_id.clone();
    request.completed_task_receipt = a2.append.event_digest;
    request.envelope.objective_digest = host.signing.verifier.objective_digest();
    request.envelope.expiry_unix_seconds = owners::now_ms()? / 1000 + 120;
    let mut owners = fixture::owners();
    owners.evidence_trust_digest = host.signing.verifier.trust_digest();
    let profile = TerminalCellProfileV1 {
        artifact_id: fixture::id("read-or-abstain"),
        producer_id: owners.trainer.clone(),
        generation: request.selected_bundle.generation.next()?,
        sensor_id: fixture::id("terminal"),
        objective_digest: request.envelope.objective_digest,
        run_snapshot_digest: host.original.decision.run_snapshot_digest,
        unit_profile_digest: a2.intent.outcome.unit_profile_digest,
        action_ids: host.original.decision.candidate_ids.clone(),
        minimum_samples_per_action: 1,
    };
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        terminal_fit_rule_v1(&profile)?,
    )?;
    let binding = Binding {
        request,
        owners,
        scope,
    };
    let mut ports = Fit {
        handle: host.handle.clone(),
        keys: Arc::clone(&host.signing),
        policy: host.policy.clone(),
        profile,
        captures: vec![a1, a2.clone()],
        frozen: None,
        fitted: None,
        pending: None,
        evaluation: None,
        used: None,
        storage: tempfile::tempdir()?,
        dispatched: Vec::new(),
    };
    let directory = ports.storage.path().to_path_buf();
    let owner = Owner::initialize(
        File::create_new(directory.join("payload"))?,
        File::create_new(directory.join("witness"))?,
        binding.clone(),
    )
    .expect("initialize");
    assert_eq!(lane.bind(owner, a2).await, Ok(()));
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::Evaluation))
    );
    let candidate_action = ports.read_candidate()?;
    let left = ("b-proposal", candidate_action);
    let right = ("b-parent", "abstain");
    assert!(ports.begin_pair(left, left).await.is_err());
    assert!(
        ports
            .begin_pair(("b-proposal", "other"), right)
            .await
            .is_err()
    );
    let window = if matches!(scenario, Scenario::Stable) {
        let window = ports.begin_pair(left, right).await?;
        let wrong = ports.begin_pair(("b-proposal", "abstain"), right).await?;
        (window, Some(wrong))
    } else {
        let bytes = std::fs::read(ports.storage.path().join("candidate"))?;
        let runs = [left.0, right.0];
        assert!(ports.begin_pair(left, right).await.is_err());
        assert!(ports.begin_models(None, runs, &bytes[1..]).await.is_err());
        assert!(
            ports
                .begin_models(Some(&ports), runs, &bytes)
                .await
                .is_err()
        );
        assert!(
            ports
                .begin_models(None, [left.0, left.0], &bytes)
                .await
                .is_err()
        );
        let bound = ports.begin_models(None, runs, &bytes).await?;
        let (a, b) = bound.actions();
        assert_eq!((a.as_str(), b.as_str()), (candidate_action, "abstain"));
        (bound, None)
    };
    let (window, wrong_action) = window;
    let b1 = trial(
        &mut host,
        &mut control,
        &server,
        "b-proposal",
        candidate_action,
        key,
    )
    .await?;
    let b2 = trial(&mut host, &mut control, &server, "b-parent", "abstain", key).await?;
    assert!(window.read_back(&b2, &b1).await.is_err());
    assert!(window.read_back(&b1, &b1).await.is_err());
    if let Some(wrong_action) = wrong_action {
        assert!(wrong_action.read_back(&b1, &b2).await.is_err());
        let late = ports.begin_pair(left, right).await?;
        assert!(late.read_back(&b1, &b2).await.is_err());
    }
    let mut changed = b1.clone();
    changed.intent.outcome.value = Some(FixedQ32::from_raw(7));
    assert!(window.read_back(&changed, &b2).await.is_err());
    let update = strictly_better(
        ScoreUse::Evaluate,
        b2.intent.outcome.value.ok_or("baseline")?,
        b1.intent.outcome.value.ok_or("candidate score")?,
    )?;
    let disposition = if update {
        LearningEvaluationDispositionV1::Qualified
    } else {
        LearningEvaluationDispositionV1::NoUpdate
    };
    let decision = window.read_back(&b1, &b2).await?;
    assert_eq!(decision.0, disposition);
    assert_eq!(window.read_back(&b1, &b2).await?, decision);
    ports.evaluation = Some(decision);
    assert_eq!(
        lane.drive(&mut ports).await,
        Ok(Progress::Pending(Stage::NextUse))
    );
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
    assert_eq!(action, key);
    let c = trial(
        &mut host,
        &mut control,
        &server,
        "c-next-use",
        action,
        scenario.first_use_key(),
    )
    .await?;
    let mut checkpoint = selected.clone();
    checkpoint.extend_from_slice(c.append.event_digest.as_array());
    persist(&directory.join("checkpoint"), &checkpoint)?;
    ports.used = Some(c);
    let Ok(Progress::Complete(done)) = lane.drive(&mut ports).await else {
        return Err("missing durable use".into());
    };
    assert_eq!(done.receipts.len(), if update { 7 } else { 6 });
    assert_eq!(ports.dispatched.len(), done.receipts.len());
    assert_eq!(host.records().await?.len(), 10);
    let mut history = ports.captures.clone();
    history.extend([b1, b2, ports.used.clone().ok_or("C")?]);
    let second = continuation::second_round(
        &mut lane,
        &mut host,
        &mut control,
        &server,
        &ports,
        &done,
        history,
        scenario,
    )
    .await?;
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
    let chosen = recovered
        .selected()
        .expect("read")
        .ok_or("selected")?
        .clone();
    assert_eq!(chosen.digest()?.as_array(), selected.as_slice());
    drop(recovered);
    restart::confirm(scenario, &ports, &binding, &done, &chosen, &second)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owner_fit_qualified_then_use() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise(Scenario::Stable))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn owner_fit_distribution_change_retains_parent() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise(Scenario::Retain))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn adopt_after_retention() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise(Scenario::Delayed))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn adopt_two_successive_generations() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise(Scenario::Shift))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retain_on_equal_budget_mixed_probes() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(exercise(Scenario::Matched))
        .await
}

#[path = "learning_orders.rs"]
mod orders;

#[path = "learning_stream.rs"]
mod stream;

#[path = "learning_priced.rs"]
mod priced;
