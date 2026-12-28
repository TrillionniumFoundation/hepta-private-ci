//! Real signed control, publication, committed Sparse state and Decision append.
//! All credentials, learned scores and evaluator observations are test fixtures.
use super::*;
use crate::intelligence_product::published_committed;
use crate::intelligence_run_binding::InvocationSource;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::admit_and_compile_objective_v1;

#[path = "objective_published_sample_tests.rs"]
mod sample;
#[path = "objective_published_terminal_tests.rs"]
mod terminal;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Case {
    Good,
    Valued,
    Forecast,
    Improve,
    Retain,
    UseCandidate,
    UseParent,
    Sample(sample::Sample),
    Censored,
    Substituted,
    Unverified,
}

impl Case {
    fn compare(self) -> bool {
        matches!(self, Self::Improve | Self::Retain) || self.consume()
    }
    fn consume(self) -> bool {
        matches!(self, Self::UseCandidate | Self::UseParent | Self::Sample(_))
    }
    fn forecast(self) -> bool {
        self == Self::Forecast || self.compare()
    }
}

struct Active {
    fixture: Fixture,
    sink: Arc<crate::IntuitionPolicyLearningSink>,
    retained: policy::TerminalRecord,
    status: crate::AgentRunReceipt,
    event: Digest32,
    client: AgentdClient,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
}

fn published_state(
    state: &std::sync::Weak<crate::AgentdState>,
) -> Result<Arc<crate::AgentdState>, crate::AgentdError> {
    state
        .upgrade()
        .ok_or_else(|| crate::AgentdError::Invalid("published fixture closed".to_string()))
}

async fn begin(case: Case, assigned: Option<&StableId>) -> Option<Active> {
    sample::account("start");
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    sample::account("fixture");
    let owner = input_owner(&fixture);
    let mut submission = request(&fixture, /*sequence*/ 1, &["read"]);
    submission.body.authority_epoch = 11;
    if let Some(run) = assigned {
        submission.body.run_id = run.to_string();
    } else if let Case::Sample(sample) = case {
        submission.body.run_id = format!("sample.{}", sample.ticket);
    }
    let mut source: serde_json::Value =
        serde_json::from_str(&submission.body.source_envelope_json).unwrap();
    source["structuredIntent"]["softDimensions"] = serde_json::json!([{
        "dimensionId": "quality", "unit": "ratio", "direction": "maximize",
        "minimumWeightQ32": 0, "maximumWeightQ32": 4294967296_i64
    }]);
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
    source["intentDigest"] = serde_json::json!(
        canonical_objective_intent_digest_v1(&parsed)
            .unwrap()
            .to_string()
    );
    submission.body.source_envelope_json = serde_json::to_string(&source).unwrap();
    sign_request(&fixture, &mut submission);

    let activation = now_ms().expect("host clock");
    let profile = decode_admission_profile_json_v1(&profile_json()).expect("profile");
    let envelope =
        decode_source_envelope_json_v1(submission.body.source_envelope_json.as_bytes()).unwrap();
    let context = ObjectiveAdmissionContextV1 {
        revision: Revision::new(submission.body.objective_revision).unwrap(),
        now_unix_micros: activation * 1000,
        selected_profile_digest: profile.digest().unwrap(),
        source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: id(&submission.issuer_id),
            source_digest: envelope.structured_intent.provenance.source_digest,
        },
    };
    let objective = admit_and_compile_objective_v1(&envelope, &profile, &context)
        .expect("preflight")
        .compile_result
        .expect("compiled")
        .objective
        .semantic_digest;
    let state = &fixture.state;
    let home = &state.identity().home_root;
    let runner = published_committed::runner(home, objective, activation);
    assert!(state.intelligence_product.set(runner).is_ok());
    let evaluated = Arc::new(Mutex::new(Vec::new()));
    let ledger = Arc::new(Mutex::new(None));
    let seen = Arc::new(Mutex::new(Vec::new()));
    let weak = Arc::downgrade(state);
    let observations = Arc::clone(&evaluated);
    let append = Arc::clone(&ledger);
    let opened = Arc::clone(&seen);
    // Dispatch can outlive a timed-out control connection. Keep only the directory
    // alive with the provider, never a strong reference back to AgentdState.
    let directory = Arc::clone(&fixture.temp);
    let source = InvocationSource::PublishedCommitted(Arc::new(move |identity, record, value| {
        let _keep_directory = &directory;
        let state = published_state(&weak)?;
        value.require_record(record)?;
        assert_eq!(value.objective_envelope(), &envelope);
        assert_eq!(value.objective_profile(), &profile);
        assert_eq!(record.snapshot.objective_digest, objective);
        opened
            .lock()
            .unwrap()
            .push(value.publication().publication.record_digest);
        let durable = record.clone();
        let sink = Arc::clone(&append);
        let mut run = published_committed::open(
            identity,
            record,
            value,
            activation,
            Arc::clone(&observations),
            Box::new(move |request, snapshot, features| {
                let (mut policy, writer, retained) = policy::sign_for_terminal(
                    &state,
                    &durable,
                    request,
                    snapshot,
                    &state.identity().home_root.join("committed-decision"),
                    features,
                );
                assert!(
                    writer
                        .witnessed_native_decision_v1(
                            &durable.snapshot.run_id,
                            retained.predecessor,
                            &retained.prepared,
                            &retained.evidence
                        )
                        .is_err()
                );
                assert!(sink.lock().unwrap().replace((writer, retained)).is_none());
                if case == Case::Unverified {
                    policy.decision_evidence.as_mut().unwrap().signature[0] ^= 1;
                }
                policy
            }),
        );
        if case == Case::Substituted {
            run.inputs.objective_envelope.locale = "unadmitted".to_string();
        }
        Ok(run)
    }));
    assert!(state.intelligence_invocation.set(source).is_ok());
    let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
    let run = submission.body.run_id.clone();
    sample::account("attached");
    let result = client.objective_start(submission).await;
    // Report the control error first. A request that timed out can still have
    // background work, so its ledger and observation list are not final.
    if !matches!(case, Case::Substituted | Case::Unverified)
        && let Err(error) = &result
    {
        panic!("admission: {error}");
    }
    let published = owner.get(&id(&run)).unwrap().expect("published run");
    let publications = seen.lock().unwrap().clone();
    assert_eq!(publications, vec![published.record_digest()]);
    let status = client.run_status(run.clone()).await.unwrap();
    let sink = ledger.lock().unwrap().take();

    if case == Case::Substituted {
        let failure = result.unwrap_err();
        assert!(
            failure
                .to_string()
                .contains("substituted host-admitted objective inputs"),
            "{failure}"
        );
        assert!(sink.is_none());
        assert!(evaluated.lock().unwrap().is_empty());
        assert!(status.is_none());
        assert_eq!(state.active_run_count().unwrap(), 0);
    } else {
        let (sink, retained) = sink.expect("signed checkpoint reached");
        let snapshot = sink
            .with_writer(|writer| writer.snapshot())
            .unwrap()
            .unwrap();
        let observed = evaluated.lock().unwrap().clone();
        assert_eq!(observed.len(), 1);
        assert_eq!(observed[0].run_id, id(&run));
        assert_eq!(observed[0].objective_digest, objective);
        assert_eq!(observed[0].selected_candidate_id, id("action.read"));
        assert!(
            home.join("committed-cell/journal")
                .metadata()
                .unwrap()
                .len()
                > 0
        );
        if matches!(
            case,
            Case::Good
                | Case::Valued
                | Case::Censored
                | Case::Forecast
                | Case::Improve
                | Case::Retain
                | Case::UseCandidate
                | Case::UseParent
                | Case::Sample(_)
        ) {
            let ObjectiveStartOutcome::Admitted { receipt } = result.expect("admission") else {
                panic!("expected a durable canonical admission");
            };
            assert_eq!(receipt.disposition, "canonical_ready");
            assert!(status.is_some());
            assert_eq!(state.active_run_count().unwrap(), 1);
            assert_eq!(snapshot.records().len(), 1);
            assert!(!snapshot.records()[0].event_digest.is_zero());
            if case != Case::Good {
                sample::account("decision");
                return Some(Active {
                    fixture,
                    sink,
                    retained,
                    status: status.unwrap(),
                    event: snapshot.records()[0].event_digest,
                    client,
                    owner,
                    cancellation,
                    server,
                });
            }
        } else {
            let failure = result.unwrap_err();
            assert!(status.is_none(), "{failure}");
            assert_eq!(state.active_run_count().unwrap(), 0);
            assert!(snapshot.records().is_empty(), "{failure}");
        }
    }
    cancellation.cancel();
    server.await.unwrap().unwrap();
    None
}

async fn exercise(case: Case) {
    if let Some(Active {
        fixture,
        sink,
        retained,
        status,
        event,
        client,
        owner,
        cancellation,
        server,
    }) = begin(case, None).await
    {
        let state = &fixture.state;
        let location = state.identity().home_root.join("committed-decision/ledger");
        let run = status.run_id.clone();
        let (head, training) = terminal::finish(state, &sink, retained, status, event, case).await;
        drop(sink);
        assert_eq!(state.active_run_count().unwrap(), 0);
        cancellation.cancel();
        server.await.unwrap().unwrap();
        drop(client);
        drop(owner);
        drop(fixture.state);
        let name = if matches!(case, Case::Sample(_)) {
            "published_terminal_scored_sample_survives_restart"
        } else if case == Case::Censored {
            "published_terminal_missing_label_survives_restart"
        } else if case == Case::UseCandidate {
            "published_terminal_uses_selected_forecast_after_selection"
        } else if case == Case::UseParent {
            "published_terminal_uses_original_confidence_after_no_update"
        } else if case == Case::Improve {
            "published_terminal_forecast_improves_on_independent_episode"
        } else if case == Case::Retain {
            "published_terminal_forecast_retains_on_independent_episode"
        } else if case == Case::Forecast {
            "published_terminal_selected_forecast_survives_restart"
        } else {
            "published_terminal_value_survives_restart"
        };
        let path = module_path!().split_once("::").unwrap().1;
        sample::account("closed");
        terminal::check_child(
            &location,
            head,
            &training,
            &run,
            case == Case::Censored,
            &format!("{path}::{name}"),
        );
        if let Case::Sample(data) = case {
            sample::account("recovered");
            println!(
                "RECOVERED {} {head} {}",
                data.ticket,
                training.split_ascii_whitespace().last().unwrap()
            );
        }
    } else {
        assert!(matches!(
            case,
            Case::Good | Case::Substituted | Case::Unverified
        ));
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_cell_enters_signed_control_and_appends_one_decision() {
    exercise(Case::Good).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_cell_refuses_substituted_inputs_before_scoring() {
    exercise(Case::Substituted).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_cell_without_authenticated_decision_cannot_admit() {
    exercise(Case::Unverified).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_value_survives_restart() {
    if !terminal::inspect_child() {
        exercise(Case::Valued).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_missing_label_survives_restart() {
    if !terminal::inspect_child() {
        exercise(Case::Censored).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_selected_forecast_survives_restart() {
    if !terminal::inspect_child() {
        exercise(Case::Forecast).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_forecast_improves_on_independent_episode() {
    if !terminal::inspect_child() {
        exercise(Case::Improve).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_forecast_retains_on_independent_episode() {
    if !terminal::inspect_child() {
        exercise(Case::Retain).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_uses_selected_forecast_after_selection() {
    if !terminal::inspect_child() {
        exercise(Case::UseCandidate).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_uses_original_confidence_after_no_update() {
    if !terminal::inspect_child() {
        exercise(Case::UseParent).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_scored_sample_survives_restart() {
    if !terminal::inspect_child() {
        for data in sample::Sample::inputs() {
            // Both task-local scopes wrap the same large three-stage future.
            // Keep one allocation across the two arms, including on libtest's default stack.
            let run = Box::pin(exercise(Case::Sample(data)));
            codex_state::SqliteConfig::with_serial_evidence_pools(async {
                match std::env::var("HEPTA_PUBLISHED_TEST_BLANKS") {
                    Ok(value) if value == "1" => {
                        sample::account("preparing");
                        crate::authbus_dispatch::tests::empty_schema::run(async {
                            sample::account("prepared");
                            run.await;
                        })
                        .await;
                    }
                    Err(std::env::VarError::NotPresent) => run.await,
                    _ => panic!("invalid blank schema option"),
                }
            })
            .await;
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_orders_two_shadow_probes_before_observation() {
    for data in sample::Sample::pairs() {
        let run = Box::pin(exercise(Case::Sample(data)));
        codex_state::SqliteConfig::with_serial_evidence_pools(run).await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_provider_keeps_its_workspace_until_the_last_handle_drops() {
    let Active {
        fixture,
        sink,
        retained,
        status,
        event,
        client,
        owner,
        cancellation,
        server,
    } = begin(Case::Valued, None).await.expect("admitted");
    let directory = fixture.temp.path().to_owned();
    let home = fixture.state.identity().home_root.clone();
    let weak = Arc::downgrade(&fixture.state);
    let pending = fixture.state.intelligence_invocation.get().unwrap().clone();
    let _ = terminal::finish(&fixture.state, &sink, retained, status, event, Case::Valued).await;
    cancellation.cancel();
    server.await.unwrap().unwrap();
    drop((client, owner, sink, fixture));
    assert!(home.is_dir());
    assert!(matches!(
        published_state(&weak),
        Err(crate::AgentdError::Invalid(reason)) if reason == "published fixture closed"
    ));
    drop(pending);
    assert!(!directory.try_exists().unwrap());
}
