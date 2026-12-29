//! Candidate test for a private, isolated a09f6a4 checkout.
//! The test caller uses one explicitly selected tabular Cell as a read-only
//! input to a real Agentd turn. The local Responses server and keys are fixtures.
//! No selection or prediction is an effect grant.
#![cfg(unix)]

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use app_test_support::MockResponsesConfig;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::PublishedSharedTerminalModelV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_learning_artifacts as art;
use codex_hepta_learning_ledger as log;
use codex_hepta_memory as memory;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use core_test_support::responses;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio_util::sync::CancellationToken;

#[path = "support/terminal_cell_owner.rs"]
mod cell;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/fleet.rs"]
mod fleet;
#[path = "support/b04_local_task_tests.rs"]
mod local_task;
#[path = "support/b04_observed_tests.rs"]
mod observed_turns;
#[allow(
    dead_code,
    reason = "the shared test issuer uses the clock from this module"
)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/b04_pon_stage_tests.rs"]
mod pon_stage;
#[path = "support/terminal_publication_owner.rs"]
mod publication;
#[path = "support/b04_probe.rs"]
mod reopen;
#[path = "support/b04_history_read.rs"]
mod retained;
#[path = "support/b04_route.rs"]
mod route;

use cell::digest;
use cell::id;
use owners::TestResult;

// Owner fixture time is separate from the Unix clock of Memory and FinalUse.
const OWNER_TIME: u64 = 50;
const SCOPE: &str = "b04.terminal";
const FIRST: &str = "b04-first";
const NEXT: &str = "b04-next";
const STOP: &str = "b04-stopped";

// This is a single, fixed fixture profile. Reconstruct the signing fields
// from authenticated CURRENT and external policy, never from a payload.
fn selection_fields(
    head: &art::VerifiedCurrentRegistryViewV1,
    trust: &art::ArtifactOwnerTrustV1,
    trusted: &art::TrustedArtifactSelectorV1,
) -> TestResult<art::SignedArtifactSelectionV1> {
    let manifest = head
        .registry()
        .manifest(&id("b04.cell"))
        .ok_or("missing fixture manifest")?;
    Ok(art::SignedArtifactSelectionV1 {
        selection_id: id("b04.selection"),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        registry_head_digest: head.receipt().head_digest,
        current_witness_digest: head.witness_digest(),
        current_trust_digest: head.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: trusted.selector_id.clone(),
        selector_credential_digest: digest("b04.selector-credential"),
        signing_key_digest: Digest32::of_bytes(&trusted.verifying_key),
        authority_epoch: 1,
        issued_at: OWNER_TIME,
        expires_at: 80,
        signature: [0; 64],
    })
}

// Keep only the already signed public record. The test's private TempDir
// starts empty and the file is synced before stopping the supervised child.
fn persist_ticket(
    directory: &std::path::Path,
    ticket: &art::SignedArtifactSelectionV1,
) -> TestResult<()> {
    use std::io::Write;
    let mut file = std::fs::File::create_new(directory.join("selection.v1"))?;
    file.write_all(&ticket.signing_bytes())?;
    file.write_all(&ticket.signature)?;
    file.sync_all()?;
    std::fs::File::open(directory)?.sync_all()?;
    Ok(())
}

fn reload_ticket(
    directory: &std::path::Path,
    head: &art::VerifiedCurrentRegistryViewV1,
    trust: &art::ArtifactOwnerTrustV1,
    trusted: &art::TrustedArtifactSelectorV1,
    policy: &art::ArtifactSelectionVerifierV1,
    expected: Digest32,
) -> TestResult<art::SignedArtifactSelectionV1> {
    use std::io::Read;
    let mut ticket = selection_fields(head, trust, trusted)?;
    let expected_body = ticket.signing_bytes();
    let mut body = vec![0; expected_body.len()];
    let mut file = std::fs::File::open(directory.join("selection.v1"))?;
    file.read_exact(&mut body)?;
    assert_eq!(body, expected_body);
    file.read_exact(&mut ticket.signature)?;
    assert_eq!(file.read(&mut [0_u8; 1])?, 0);
    let verified = policy.verify(&ticket, head, OWNER_TIME)?;
    assert_eq!(verified.selection_digest(), expected);
    assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
    Ok(ticket)
}

struct SelectedInput<'a> {
    policy: &'a art::ArtifactSelectionVerifierV1,
    ticket: &'a art::SignedArtifactSelectionV1,
    pin: &'a TabularPayloadPinV1,
    owner: &'a art::LearningArtifactOwnerService,
    ledger: &'a log::LedgerWriter,
    host: &'a AgentdSharedReplayHostV1,
    model: PublishedSharedTerminalModelV1,
    selected: art::RevalidatingCandidate,
}

impl SelectedInput<'_> {
    fn into_model(self) -> PublishedSharedTerminalModelV1 {
        self.model
    }

    // Same entry for both successful requests and the post-revocation attempt.
    async fn submit(
        &mut self,
        request_id: &str,
        local_observation: Option<&local_task::Observation>,
        public_route: bool,
        successor: bool,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
    ) -> TestResult<Option<TabularOperatorPredictionV1>> {
        let current = self.owner.current_registry_view(OWNER_TIME)?;
        let verified = self.policy.verify(self.ticket, &current, OWNER_TIME)?;
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(
            verified.artifact_id(),
            &self.selected.spec().manifest.artifact_id
        );
        let sensor = id("b04-state");
        let action = id("read");
        let prediction = match self
            .host
            .predict_published(
                &mut self.model,
                self.ledger,
                self.owner,
                &sensor,
                &action,
                OWNER_TIME,
            )
            .await
        {
            Ok(value) => value,
            Err(SharedTerminalCellError::Source(memory::CognitiveStoreError::AccessDenied(_))) => {
                return Ok(None);
            }
            Err(error) => return Err(error.into()),
        };
        // Decode the independently selected files, compare the entire observed
        // prediction and only pass the synthetic action and value to localhost.
        let from_selection = self.selected.with_current(
            self.owner.current_registry_view(OWNER_TIME)?,
            |bytes| {
                let decoded = LoadedTabularOperatorV1::from_pinned_payload(bytes, self.pin)?;
                decoded.predict(&sensor, &action)
            },
        )??;
        assert_eq!(prediction, from_selection);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(prediction.artifact_id, self.ticket.artifact_id);
        assert!(prediction.learned && prediction.synthetic);
        let action = prediction.action_id.as_str();
        let value = prediction.value.raw();
        let mut prompt = format!("Report the fixture observation {request_id} {action} {value}.");
        if let Some(observation) = local_observation {
            assert_eq!(request_id, NEXT);
            prompt.push_str(&observation.suffix);
        }
        if public_route {
            route::append(&mut prompt, successor);
        }
        let output = driver
            .run(
                control,
                NativeAdmission {
                    request_id: request_id.to_owned(),
                    maximum_in_flight: 1,
                },
                prompt,
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await?;
        assert!(output.succeeded());
        let durable = control
            .native_record(request_id)
            .ok_or("missing dispatch record")?;
        assert_eq!(durable.observation.as_ref(), Some(&output));
        let dispatch = durable.dispatch.as_ref().ok_or("missing dispatch")?;
        assert!(
            dispatch
                .codex_authority_witness_sha256
                .as_ref()
                .is_some_and(|s| s.len() == 64)
        );
        assert_eq!(dispatch.codex_authority_epoch, Some(9));
        assert_eq!(dispatch.codex_revocation_revision, Some(1));
        Ok(Some(prediction))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn selected_input_reopens_for_next_turn_then_replay_revocation_stops_use() -> TestResult<()> {
    run_selected_turns(false, None, false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn ordinary_turn_stages_one_authorized_local_reference_after_restart() -> TestResult<()> {
    run_selected_turns(true, None, false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires an explicit, local, disposable NPQ6 receiver harness"]
async fn ordinary_turn_binds_verified_local_packet_to_next_and_stop() -> TestResult<()> {
    let exchange = local_task::Exchange::open()?;
    run_selected_turns(true, Some(exchange), false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires an explicit, local, disposable NPQ6 receiver harness"]
async fn ordinary_turn_reopens_revoked_replay_before_stop() -> TestResult<()> {
    let exchange = local_task::Exchange::open()?;
    run_selected_turns(true, Some(exchange), true).await
}

async fn stop_worker(
    fleet: &mut fleet::FleetHarness,
    agent: &fleet::AgentFixture,
) -> TestResult<()> {
    fleet.supervisor.stop(&agent.agent_id, Instant::now())?;
    tokio::time::timeout(Duration::from_secs(20), async {
        loop {
            let report = fleet.supervisor.tick(Instant::now());
            assert!(report.faults.is_empty(), "{:?}", report.faults);
            if fleet
                .supervisor
                .snapshot(&agent.agent_id)
                .is_some_and(|s| !s.active)
                && fleet
                    .registry
                    .load()?
                    .agent(&agent.agent_id)
                    .is_some_and(|record| record.lifecycle.lifecycle == AgentLifecycle::Stopped)
            {
                return Ok::<(), anyhow::Error>(());
            }
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await??;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires an explicit, local, disposable NPQ6 receiver harness"]
async fn ordinary_turn_cold_revocation_plain_and_regrant() -> TestResult<()> {
    let exchange = local_task::Exchange::open()?;
    run_ordinary(true, Some(exchange), true, true).await
}

fn freeze_plan() -> log::DatasetFreezePlanV2 {
    log::DatasetFreezePlanV2 {
        snapshot_id: id("b04.frozen"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("b04.observations"),
    }
}

fn cell_profile() -> TerminalCellProfileV1 {
    TerminalCellProfileV1 {
        artifact_id: id("b04.cell"),
        producer_id: id("b04.producer"),
        generation: match Generation::new(1) {
            Ok(value) => value,
            Err(error) => panic!("non-zero fixture generation: {error:?}"),
        },
        sensor_id: id("b04-state"),
        objective_digest: digest("objective"),
        run_snapshot_digest: digest("run-snapshot"),
        unit_profile_digest: digest("reward-units"),
        action_ids: vec![id("abstain"), id("read")],
        minimum_samples_per_action: 1,
    }
}

async fn run_selected_turns(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
) -> TestResult<()> {
    run_ordinary(stage_reference, exchange, restart_after_revoke, false).await
}

async fn run_ordinary(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
) -> TestResult<()> {
    run_with_renewal(
        stage_reference,
        exchange,
        restart_after_revoke,
        cold_rebuild,
        false,
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires an explicit, local, disposable NPQ6 receiver and renewal harness"]
async fn ordinary_turn_consumes_regranted_revision_in_fresh_process() -> TestResult<()> {
    let exchange = local_task::Exchange::open()?;
    run_with_renewal(true, Some(exchange), true, true, true).await
}

async fn run_with_renewal(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
    consume_renewed: bool,
) -> TestResult<()> {
    run_bound_ordinary(
        stage_reference,
        exchange,
        restart_after_revoke,
        cold_rebuild,
        consume_renewed,
        None,
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the fixed sibling worker and an explicit local renewal exchange"]
async fn ordinary_turn_consumes_regranted_revision_through_worker_cli() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let exchange = local_task::Exchange::open()?;
    run_bound_ordinary(true, Some(exchange), true, true, true, Some(pin)).await
}

async fn run_bound_ordinary(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
    consume_renewed: bool,
    worker_pin: Option<reopen::WorkerPin>,
) -> TestResult<()> {
    run_fixture(
        stage_reference,
        exchange,
        restart_after_revoke,
        cold_rebuild,
        consume_renewed,
        worker_pin,
        false,
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the pinned local host and a disposable seven-step exchange"]
async fn ordinary_turn_routes_fixed_weights_through_worker_cli() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let exchange = local_task::Exchange::open()?;
    run_fixture(true, Some(exchange), true, true, true, Some(pin), true).await
}

async fn run_fixture(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
    consume_renewed: bool,
    worker_pin: Option<reopen::WorkerPin>,
    public_route: bool,
) -> TestResult<()> {
    run_routed(
        stage_reference,
        exchange,
        restart_after_revoke,
        cold_rebuild,
        consume_renewed,
        worker_pin,
        public_route,
        None,
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the recovered public weight file, pinned local host and disposable exchange"]
async fn ordinary_turn_routes_recovered_weights_through_worker_cli() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let recovered = route::Recovered::open()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the native population binary and recovered public weight file, pinned local host and disposable exchange"]
async fn ordinary_turn_routes_native_population_through_worker_cli() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let recovered = route::Recovered::with_native()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the grouped population binary and recovered public weight file, pinned local host and disposable exchange"]
async fn ordinary_turn_routes_grouped_successor_through_worker_cli() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let recovered = route::Recovered::with_group()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the grouped population binary and recovered public weight file, pinned local host and disposable exchange"]
async fn ordinary_turn_recovers_lost_worker_reply_after_restart() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let recovered = route::Recovered::with_recovery()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the grouped population binary and recovered public weight file, pinned local host and disposable exchange"]
async fn ordinary_turn_checks_reconciliation_from_live_dispatch_copy() -> TestResult<()> {
    let pin = reopen::WorkerPin::verify_build()?;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the separate pinned fixture worker and test-only disposable history"]
async fn ordinary_turn_recovers_dispatch_copy_with_disposable_history() -> TestResult<()> {
    let pin = reopen::WorkerPin::with_temporary_history()?;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the separate pinned fixture worker and test-only disposable history"]
async fn ordinary_turn_reads_retained_history_after_agent_restart() -> TestResult<()> {
    let mut pin = reopen::WorkerPin::with_temporary_history()?;
    pin.inspect_after_restart = true;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the separate pinned fixture worker and test-only disposable history"]
async fn ordinary_turn_checks_retained_permission_after_each_restart() -> TestResult<()> {
    let mut pin = reopen::WorkerPin::with_temporary_history()?;
    pin.inspect_after_restart = true;
    pin.audit_revocation = true;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the separate pinned fixture worker and test-only disposable history"]
async fn ordinary_turn_executes_fifth_task_after_explicit_regrant() -> TestResult<()> {
    let mut pin = reopen::WorkerPin::with_temporary_history()?;
    pin.inspect_after_restart = true;
    pin.audit_revocation = true;
    pin.fifth = true;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    run_routed(
        true,
        Some(exchange),
        true,
        true,
        true,
        Some(pin),
        true,
        Some(recovered),
    )
    .await
}
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the disposable B04 owner, local receiver and pinned fixture workers"]
async fn ordinary_turn_denies_saved_fifth_replay_after_revocation() -> TestResult<()> {
    let mut pin = reopen::WorkerPin::with_temporary_history()?;
    pin.inspect_after_restart = true;
    pin.audit_revocation = true;
    pin.fifth = true;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    Box::pin(run_case(
        observed_turns::Case::Existing {
            stage_reference: true,
        },
        Some(exchange),
        /*restart_after_revoke*/ true,
        /*cold_rebuild*/ true,
        /*consume_renewed*/ true,
        Some(pin),
        RouteOptions {
            public_route: true,
            recovered: Some(recovered),
            revoke_saved_fifth: true,
            fourth_delivery: FourthDelivery::Discard,
        },
    ))
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the disposable B04 owner, local receiver and pinned stock worker"]
async fn ordinary_turn_denies_saved_fifth_after_stock_fourth_reopen() -> TestResult<()> {
    Box::pin(run_stock_case(FourthDelivery::Discard)).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the disposable B04 owner, local receiver and pinned stock worker"]
async fn ordinary_turn_denies_saved_fifth_after_normal_stock_delivery() -> TestResult<()> {
    Box::pin(run_stock_case(FourthDelivery::Normal)).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the disposable B04 owner, local receiver and pinned stock worker"]
async fn ordinary_turn_denies_both_saved_requests_after_final_revoke() -> TestResult<()> {
    Box::pin(run_stock_case(FourthDelivery::RecheckDenied)).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "requires the disposable B04 owner, local receiver and pinned stock worker"]
async fn ordinary_turn_reopens_completed_checkpoint_after_dispatch_hold() -> TestResult<()> {
    Box::pin(run_stock_case(FourthDelivery::Checkpoint)).await
}

#[derive(Clone, Copy, Default, Eq, PartialEq)]
enum FourthDelivery {
    #[default]
    Discard,
    Normal,
    RecheckDenied,
    Checkpoint,
}

async fn run_stock_case(fourth_delivery: FourthDelivery) -> TestResult<()> {
    assert!(std::env::var_os("HEPTA_B04_RETAINED_SHA256").is_none());
    let mut pin = reopen::WorkerPin::verify_build()?;
    pin.inspect_after_restart = true;
    pin.audit_revocation = true;
    pin.fifth = true;
    let recovered = route::Recovered::with_snapshot()?;
    let exchange = local_task::Exchange::open()?;
    Box::pin(run_case(
        observed_turns::Case::Existing {
            stage_reference: true,
        },
        Some(exchange),
        /*restart_after_revoke*/ true,
        /*cold_rebuild*/ true,
        /*consume_renewed*/ true,
        Some(pin),
        RouteOptions {
            public_route: true,
            recovered: Some(recovered),
            revoke_saved_fifth: true,
            fourth_delivery,
        },
    ))
    .await
}

// Read only the disposable test agent's existing restart journal.
// The supervisor owns all writes, including window transitions.
fn inspect_window(agent: &fleet::AgentFixture, attempts: u64) -> TestResult<(u64, bool)> {
    let bytes = std::fs::read(
        agent
            .layout
            .run_root()
            .join("supervisor-restart-budget.json"),
    )?;
    assert!(bytes.len() <= 4096);
    let record: serde_json::Value = serde_json::from_slice(&bytes)?;
    assert_eq!(record["schema_version"].as_u64(), Some(2));
    let main = &record["main"];
    assert_eq!(main["schema_version"].as_u64(), Some(1));
    assert_eq!(main["attempts"].as_u64(), Some(attempts));
    let pending = main["pending"].as_bool().ok_or("no pending flag")?;
    let started = main["window_started_unix_ms"]
        .as_u64()
        .ok_or("no restart window")?;
    assert!(started > 0);
    Ok((started, pending))
}

fn budget_clock_ms() -> TestResult<u64> {
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?;
    Ok(u64::try_from(now.as_millis())?)
}

async fn restart_retained(
    fleet: &mut fleet::FleetHarness,
    agent: &fleet::AgentFixture,
    previous: u64,
    attempt: u64,
) -> TestResult<u64> {
    assert!(matches!(attempt, 1 | 2));
    restart_checked(fleet, agent, previous, attempt).await
}

async fn restart_checked(
    fleet: &mut fleet::FleetHarness,
    agent: &fleet::AgentFixture,
    previous: u64,
    attempt: u64,
) -> TestResult<u64> {
    let policy = codex_hepta_supervisor::SupervisorConfig::local_default();
    assert_eq!(policy.restart_max_attempts, 3);
    assert_eq!(policy.restart_window, Duration::from_secs(300));
    assert_eq!(policy.restart_backoff_base, Duration::from_millis(250));
    let window = u64::try_from(policy.restart_window.as_millis())?;
    assert!((1..=3).contains(&attempt));
    let initial = if attempt == 1 { 3 } else { attempt - 1 };
    let old = fleet.control_client(agent, previous)?.health().await?;
    assert!(old.ready && !old.fenced);
    let prior_peer = retained::listener_pid(agent.layout.app_server_socket()).await?;
    stop_worker(fleet, agent).await?;
    assert!(matches!(
        std::os::unix::net::UnixStream::connect(agent.layout.app_server_socket()),
        Err(e) if matches!(e.kind(), std::io::ErrorKind::NotFound | std::io::ErrorKind::ConnectionRefused)
    ));
    let (started, pending) = inspect_window(agent, initial)?;
    assert!(!pending);
    let end = started
        .checked_add(window)
        .ok_or("restart window overflow")?;
    let now = budget_clock_ms()?;
    assert!(now >= started);
    if attempt == 1 {
        // Stop first. Both clocks must pass the remaining real cooldown.
        let rest = end
            .checked_sub(now)
            .ok_or("expected a full restart budget")?;
        assert!(rest > 0);
        let clock = Instant::now();
        tokio::time::sleep(Duration::from_millis(rest + 50)).await;
        assert!(clock.elapsed() >= Duration::from_millis(rest));
        assert!(budget_clock_ms()? >= end);
        assert_eq!(inspect_window(agent, initial)?, (started, false));
        eprintln!(
            "B04_WINDOW maximum=3 window_ms={window} prior=3 pending=false elapsed=true remaining_ms={rest}"
        );
    } else {
        assert!(now < end);
    }
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (_, next) = fleet.wait_new_spawn(agent, previous).await?;
    let current = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|s| s.spawn_generation)
        .ok_or("new spawn not found")?;
    assert!(next.ready && !next.fenced && next.process_id != old.process_id);
    assert!(next.workspace == old.workspace && next.home_root == old.home_root);
    assert!(current > previous);
    let new_peer = retained::listener_pid(agent.layout.app_server_socket()).await?;
    assert!(new_peer != prior_peer);
    // The socket can report ready just before completion is recorded by tick.
    let deadline = Instant::now() + Duration::from_secs(2);
    let observed = loop {
        let (observed, pending) = inspect_window(agent, attempt)?;
        if !pending {
            break observed;
        }
        assert!(Instant::now() < deadline);
        let report = fleet.supervisor.tick(Instant::now());
        assert!(report.faults.is_empty());
        tokio::time::sleep(Duration::from_millis(25)).await;
    };
    if attempt == 1 {
        assert!(observed >= end);
    } else {
        assert_eq!(observed, started);
    }
    eprintln!(
        "B04_WINDOW attempt={attempt} pending=false ready=true new_window={}",
        attempt == 1
    );
    Ok(current)
}

fn run_routed(
    stage_reference: bool,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
    consume_renewed: bool,
    worker_pin: Option<reopen::WorkerPin>,
    public_route: bool,
    recovered: Option<route::Recovered>,
) -> impl std::future::Future<Output = TestResult<()>> {
    run_case(
        observed_turns::Case::Existing { stage_reference },
        exchange,
        restart_after_revoke,
        cold_rebuild,
        consume_renewed,
        worker_pin,
        RouteOptions {
            public_route,
            recovered,
            revoke_saved_fifth: false,
            fourth_delivery: FourthDelivery::Discard,
        },
    )
}

#[derive(Default)]
struct RouteOptions {
    public_route: bool,
    recovered: Option<route::Recovered>,
    revoke_saved_fifth: bool,
    fourth_delivery: FourthDelivery,
}

async fn run_case(
    case: observed_turns::Case<'_>,
    exchange: Option<local_task::Exchange>,
    restart_after_revoke: bool,
    cold_rebuild: bool,
    consume_renewed: bool,
    worker_pin: Option<reopen::WorkerPin>,
    route: RouteOptions,
) -> TestResult<()> {
    let RouteOptions {
        public_route,
        recovered,
        revoke_saved_fifth,
        fourth_delivery,
    } = route;
    let normal_fourth = fourth_delivery != FourthDelivery::Discard;
    let (stage_reference, mut live) = match case {
        observed_turns::Case::Existing { stage_reference } => (stage_reference, None),
        observed_turns::Case::Inspect(probe) => {
            assert!(exchange.is_none() && worker_pin.is_none() && recovered.is_none());
            assert!(!restart_after_revoke && !cold_rebuild && !consume_renewed && !public_route);
            (false, Some(probe))
        }
        observed_turns::Case::InspectRestart(probe) => {
            assert!(exchange.is_none() && worker_pin.is_none() && recovered.is_none());
            assert!(restart_after_revoke && !cold_rebuild && !consume_renewed && !public_route);
            (true, Some(probe))
        }
    };
    const PLAIN: &str = "b04-independent";
    let grouped = recovered.as_ref().filter(|source| source.grouped());
    let successor = grouped.is_some();
    let audit_revocation = worker_pin.as_ref().is_some_and(|pin| pin.audit_revocation);
    let fifth = worker_pin.as_ref().is_some_and(|p| p.fifth);
    assert!(!fifth || audit_revocation);
    assert!(!revoke_saved_fifth || fifth);
    let (permit, gate) = tokio::sync::oneshot::channel();
    let inspect_after_restart = worker_pin
        .as_ref()
        .is_some_and(|pin| pin.inspect_after_restart);
    assert!(!audit_revocation || inspect_after_restart);
    let temporary = worker_pin
        .as_ref()
        .is_some_and(|pin| pin.temporary_history());
    let stock = worker_pin
        .as_ref()
        .is_some_and(reopen::WorkerPin::stock_reopen);
    assert!(!normal_fourth || stock);
    if stock {
        assert!(revoke_saved_fifth && public_route && successor);
    }
    use std::os::unix::net::SocketAddr;

    let identity = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    let agent_id = AgentId::parse(identity).map_err(|error| error.to_string())?;
    let mut fleet = fleet::FleetHarness::with_socket_budget(Some(&agent_id))?;
    let agent = fleet.register(identity, "b04-consumer")?;
    SocketAddr::from_pathname(agent.layout.agentd_control_socket())?;
    SocketAddr::from_pathname(agent.layout.app_server_socket())?;
    SocketAddr::from_pathname(agent.layout.matrixd_control_socket())?;
    let provider = responses::start_mock_server().await;
    MockResponsesConfig::new(&provider.uri()).write(agent.layout.home_root())?;
    let mut labels = vec![FIRST, NEXT];
    if cold_rebuild {
        labels.push(PLAIN);
    }
    if consume_renewed {
        labels.push(reopen::RENEWED);
    }
    let expected_claims = u8::try_from(labels.len())?;
    let replies: Vec<_> = labels
        .into_iter()
        .map(|label| {
            responses::sse(vec![
                responses::ev_assistant_message(label, "observed"),
                responses::ev_completed(label),
            ])
        })
        .collect();
    let observed = if public_route {
        assert!(worker_pin.is_some() && consume_renewed && cold_rebuild && restart_after_revoke);
        assert_eq!(expected_claims, 4);
        route::observe(&provider, recovered.clone()).await
    } else {
        responses::mount_sse_sequence(&provider, replies).await
    };

    let root = tempfile::tempdir()?;
    let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(root.path().join("source-fleet"))?
        .layout()
        .agent(&source_id);
    let access = memory::CognitiveAccess::agent_private(source_id);
    let source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    let now = i64::try_from(owners::now_ms()? / 1_000)?;
    let citation = source
        .append_source(
            &access,
            &memory::SourceDraft {
                scope: memory::CognitiveScope::AgentPrivate,
                kind: memory::LedgerSourceKind::PersistedToolResult,
                event_key: "b04.observed".into(),
                content: b"two synthetic observations".to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await?;
    let fact = source
        .remember_memory(
            &access,
            &memory::MemoryDraft {
                stable_key: "b04.observed".into(),
                revision: memory::MemoryRevisionDraft {
                    scope: memory::CognitiveScope::AgentPrivate,
                    content: "two synthetic observations".into(),
                    verification: memory::MemoryVerification::Verified,
                    lifecycle: memory::MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let consumer = memory::FederationConsumerAccess::new(
        agent.agent_id.clone(),
        memory::workspace_binding_digest(&agent.workspace),
    );
    let grant = memory::SharedExperienceGrantV1 {
        memory_id: fact.id.memory_id.clone(),
        memory_revision: fact.id.revision,
        consumer: consumer.clone(),
        purpose: memory::SharedExperiencePurposeV1::Replay {
            parameter_scope: SCOPE.into(),
            artifact_consumer: agent.agent_id.clone(),
        },
        expires_at_unix_seconds: now + 3_600,
    };
    let replay = source
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await?;
    let fixture = cell::Fixture::new();
    let mut ledger = fixture.writer();
    let support: Digest32 = replay
        .source_support_digest()
        .as_str()
        .parse()
        .map_err(|_| "invalid fixture support digest")?;
    for (action, reward) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let mut decision = cell::decision();
        decision.record_id = id(&format!("b04.{action}.decision"));
        decision.episode_id = id(&format!("b04.{action}.episode"));
        decision.selected_candidate_id = id(action);
        decision.support_digest = support;
        let mut outcome = cell::outcome(
            &format!("b04.{action}.observed"),
            &format!("b04.{action}.outcome"),
            /*predecessor*/ None,
            reward.raw(),
        );
        outcome.episode_id = decision.episode_id.clone();
        let generator = cell::sign(
            ledger.verifier(),
            "generator",
            log::LearningEvidenceRoleV1::Generator,
            &log::decision_signing_payload_v2(&decision)?,
        );
        let observer = cell::sign(
            ledger.verifier(),
            "observer",
            log::LearningEvidenceRoleV1::Observer,
            &log::outcome_signing_payload_v2(&outcome),
        );
        let head = ledger.witness_frontier()?.anchor.chain_digest;
        let result = ledger.append_decision(head, decision, &generator, OWNER_TIME)?;
        ledger.append_outcome(result.chain_digest, outcome, &observer, OWNER_TIME)?;
    }
    let plan = freeze_plan();
    let evaluation = cell::sign(
        ledger.verifier(),
        "evaluator",
        log::LearningEvidenceRoleV1::Evaluator,
        &log::dataset_freeze_signing_payload_v2(&ledger.snapshot()?, &plan)?,
    );
    let data = ledger.freeze_dataset(plan.clone(), &evaluation, OWNER_TIME)?;
    let profile = cell_profile();
    let host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer.clone(),
        SCOPE.into(),
        agent.agent_id.clone(),
    )?;
    let candidate = host
        .train(
            replay.policy_id(),
            &ledger,
            &data,
            profile.clone(),
            OWNER_TIME,
        )
        .await?;
    let artifact = candidate.artifact();
    let files = publication::PublicationFixture::new(artifact.producer_id.clone());
    let mut owner = art::LearningArtifactOwnerService::open(files.config.clone())?;
    let mut publish = files.request(&owner, artifact, candidate.source_use_digest());
    let publication = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
    let ack = publication.receipt().clone();
    let head = owner.current_registry_view(OWNER_TIME)?;
    assert_eq!(head.receipt().head_digest, ack.registry_head_digest);
    let manifest = head
        .registry()
        .manifest(&artifact.artifact_id)
        .ok_or("no current manifest")?;
    let pin = TabularPayloadPinV1 {
        payload_digest: manifest.content_digest,
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    };
    let test_key = SigningKey::from_bytes(&[67; 32]);
    let trusted = art::TrustedArtifactSelectorV1 {
        selector_id: id("b04.selector"),
        verifying_key: test_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 100,
        revoked_at: None,
    };
    let trust = &files.config.trust;
    let mut ticket = selection_fields(&head, trust, &trusted)?;
    ticket.signature = test_key.sign(&ticket.signing_bytes()).to_bytes();
    let policy = art::ArtifactSelectionVerifierV1::new(
        art::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![trusted.clone()],
        },
        trust,
    )?;
    let verified = policy.verify(&ticket, &head, OWNER_TIME)?;
    let selection_digest = verified.selection_digest();
    persist_ticket(root.path(), &ticket)?;
    drop(test_key);
    let (snapshot, payload) = files.files(&owner, artifact);
    let selected = art::load_selected_candidate(snapshot, payload, verified)?;
    let (snapshot, payload) = files.files(&owner, artifact);
    let model = host
        .load_published(publication, &ledger, snapshot, payload, &owner, OWNER_TIME)
        .await?;
    let mut input = SelectedInput {
        policy: &policy,
        ticket: &ticket,
        pin: &pin,
        owner: &owner,
        ledger: &ledger,
        host: &host,
        model,
        selected,
    };

    let stage = if stage_reference {
        Some(pon_stage::Stage::start(&mut fleet, &agent, root.path()).await?)
    } else {
        fleet.start(&agent)?;
        None
    };
    let (_, before) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
    assert!(before.ready && !before.fenced);
    let effect_root = root.path().join("effect");
    let issuer_temp = if SocketAddr::from_pathname(effect_root.join("issuer.sock")).is_err() {
        Some(fleet::private_socket_temp(root.path())?)
    } else {
        None
    };
    let mut public_config = None;
    let (authorizer, issuer) = if consume_renewed {
        let socket_directory = issuer_temp
            .as_ref()
            .map_or(effect_root.as_path(), |temp| temp.path());
        SocketAddr::from_pathname(socket_directory.join("issuer.sock"))?;
        let (active, task, verifier) = effect::start_gated(
            &effect_root,
            socket_directory,
            agent.agent_id.to_string(),
            expected_claims,
            fifth.then_some(gate),
        )
        .await?;
        public_config = Some(verifier);
        (active, task)
    } else if let Some(temp) = &issuer_temp {
        SocketAddr::from_pathname(temp.path().join("issuer.sock"))?;
        effect::start_with_socket_directory(
            &effect_root,
            temp.path(),
            agent.agent_id.to_string(),
            expected_claims,
        )
        .await?
    } else {
        effect::start(&effect_root, agent.agent_id.to_string(), expected_claims).await?
    };
    let authorizer = Arc::new(authorizer);
    let make_driver = |generation| -> TestResult<AppServerModelDriver> {
        Ok(AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: agent.layout.agentd_control_socket().to_path_buf(),
            agent_id: agent.agent_id.clone(),
            generation,
            model: "gpt-5.2".to_owned(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(authorizer.clone()))
    };
    let first_driver = make_driver(1)?;
    let first_driver = if let Some(probe) = live.as_deref_mut() {
        probe.attach(first_driver, &agent.agent_id, /*generation*/ 1)?
    } else {
        first_driver
    };
    let journal = root.path().join("ordinary.journal");
    if let Some(recovery) = grouped {
        recovery.arm_dispatch(&journal)?;
    }
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    let first = input
        .submit(
            FIRST,
            None,
            public_route,
            false,
            &first_driver,
            &mut control,
        )
        .await?
        .ok_or("first denied")?;
    assert_eq!(first.value, FixedQ32::ONE);
    let saved = control.native_record(FIRST).ok_or("first missing")?.clone();
    if let Some(probe) = live.as_deref_mut() {
        probe.read_once(&control, FIRST, first.value, &input)?;
    }
    assert_eq!(observed.requests().len(), 1);
    drop(first_driver);
    drop(control);
    drop(input);
    drop(owner);
    drop(host);
    drop(source);
    let frontier = ledger.witness_frontier()?;
    drop(ledger);

    // A fresh call to train must recover the exact previously published
    // artifact. No candidate, dataset receipt, selection ticket or encoded
    // model survives this boundary as an input to the second request.
    drop(candidate);
    drop(data);
    drop(ticket);
    drop(head);
    drop(std::mem::take(&mut publish.payload));
    let policy_id = replay.policy_id().clone();
    let policy_revision = replay.policy_revision();
    drop(replay);
    drop(fact);

    // Restart the real supervised Agentd child. The caller retains the
    // independent policy/trust, original publication context and ledger pins.
    stop_worker(&mut fleet, &agent).await?;
    let pending = if let Some(stage) = &stage {
        Some(stage.prepare(&agent, &saved).await?)
    } else {
        None
    };
    fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
    let (_, after) = fleet
        .wait_new_spawn(&agent, /*previous_generation*/ 1)
        .await?;
    assert_ne!(before.process_id, after.process_id);
    assert!(after.ready && !after.fenced);
    let generation = fleet
        .supervisor
        .snapshot(&agent.agent_id)
        .and_then(|s| s.spawn_generation)
        .ok_or("no successor generation")?;
    assert!(generation > 1);
    let mut driver = make_driver(generation)?;
    if let Some(probe) = live.as_deref_mut() {
        driver = probe.attach(driver, &agent.agent_id, generation)?;
    }
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    if let Some(delivery) = pending {
        let stage = stage.as_ref().ok_or("missing reference fixture")?;
        let reopened = control
            .native_record(FIRST)
            .ok_or("first absent after restart")?;
        let client = fleet.control_client(&agent, generation)?;
        stage.deliver(&client, delivery, reopened).await?;
        if let Some(ex) = &exchange {
            ex.publish(stage).await?;
        }
    }
    // Request an independent read after the supervised Agentd restart.
    // This private pipe conveys public caller pins only. The child must
    // fetch its own signed ticket, verified CURRENT, Replay and model bytes.
    let floor = &publish.signed_current_head;
    let probe = reopen::Probe {
        root: root.path().to_path_buf(),
        owner: files.config.root.clone(),
        workspace: agent.workspace.clone(),
        consumer: agent.agent_id.to_string(),
        policy: policy_id.clone(),
        revision: policy_revision,
        support: support.into_array(),
        selection: selection_digest.into_array(),
        selector_key: trusted.verifying_key,
        owner_key: trust
            .head_signers
            .first()
            .ok_or("no head key")?
            .verifying_key,
        scope: trust.withdrawal_scope_digest.into_array(),
        binding: files.config.storage_binding.into_array(),
        floor: floor.witness.head_digest.into_array(),
        predecessor: floor.witness.predecessor_head_digest.into_array(),
        floor_signature: floor.signature.to_vec(),
        payload: pin.payload_digest.into_array(),
        artifact: pin.artifact_digest.into_array(),
        objective: pin.objective_digest.into_array(),
        dataset: pin.dataset_digest.into_array(),
        sensor: pin.sensor_core_digest.into_array(),
        profile: pin.training_profile_digest.into_array(),
    };
    let cold = if cold_rebuild {
        let pins = reopen::ColdPins::checkpoint(root.path(), &fixture, frontier, &evaluation)?;
        let initial = pins.fresh(&probe)?;
        assert_eq!(
            initial.outcome,
            reopen::ColdUse::Observed {
                revision: 1,
                value: first.value.raw()
            }
        );
        eprintln!(
            "B04_COLD fresh=true selected=true ledger_recovered=true rebuilt=true revision=1"
        );
        Some((pins, initial.pid))
    } else {
        None
    };
    let independent = probe.launch()?;
    assert_eq!(independent.value, Some(first.value.raw()));
    let mut source = Arc::new(memory::CognitiveStore::open(&layout).await?);
    let replay = source
        .read_shared_experience(&consumer, &policy_id, &grant.purpose)
        .await?;
    assert_eq!(replay.policy_revision(), policy_revision);
    assert_eq!(replay.source_support_digest().as_str(), support.to_string());
    source.revalidate_shared_experience(&replay).await?;
    let mut host = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        consumer,
        SCOPE.into(),
        agent.agent_id.clone(),
    )?;
    let mut ledger = fixture.recover_writer(/*limit*/ 64, frontier);
    let mut config = files.config.clone();
    config.required_current_head = Some(publish.signed_current_head.clone());
    // The independently retained owner floor, not the ticket, establishes CURRENT.
    let reader = art::ArtifactOwnerCurrentReaderV1::open_existing(
        &config.root,
        config.trust.clone(),
        publish.signed_current_head.clone(),
        OWNER_TIME,
    )?;
    let mut ticket = reload_ticket(
        root.path(),
        &reader.current_registry_view(OWNER_TIME)?,
        trust,
        &trusted,
        &policy,
        selection_digest,
    )?;
    drop(reader);
    // Verify the original evaluator evidence against the reopened ledger.
    // This does not append a second event or issue new evaluator credentials.
    let data = ledger.freeze_dataset(plan, &evaluation, OWNER_TIME)?;
    let candidate = host
        .train(replay.policy_id(), &ledger, &data, profile, OWNER_TIME)
        .await?;
    let artifact = candidate.artifact();
    assert_eq!(artifact.artifact_digest, pin.artifact_digest);
    assert_eq!(artifact.dataset_digest, pin.dataset_digest);
    publish.payload = codex_hepta_bellman_operator::encode_tabular_payload_v1(artifact)?;
    assert_eq!(Digest32::of_bytes(&publish.payload), pin.payload_digest);
    let mut owner = art::LearningArtifactOwnerService::open(config.clone())?;
    assert_eq!(
        owner.acknowledged_publication_receipt(&publish)?.as_ref(),
        Some(&ack)
    );
    let publication = host
        .publish(candidate.clone(), &ledger, &mut owner, publish.clone())
        .await?;
    assert_eq!(publication.receipt(), &ack);
    let verified = policy.verify(
        &ticket,
        &owner.current_registry_view(OWNER_TIME)?,
        OWNER_TIME,
    )?;
    assert_eq!(verified.selection_digest(), selection_digest);
    let (snapshot, payload) = files.files(&owner, artifact);
    let selected = art::load_selected_candidate(snapshot, payload, verified)?;
    let (snapshot, payload) = files.files(&owner, artifact);
    let model = host
        .load_published(publication, &ledger, snapshot, payload, &owner, OWNER_TIME)
        .await?;
    let mut input = SelectedInput {
        policy: &policy,
        ticket: &ticket,
        pin: &pin,
        owner: &owner,
        ledger: &ledger,
        host: &host,
        model,
        selected,
    };

    let observation = if let Some(ex) = &exchange {
        Some(ex.before_next().await?)
    } else {
        None
    };
    let next = input
        .submit(
            NEXT,
            observation.as_ref(),
            public_route,
            successor,
            &driver,
            &mut control,
        )
        .await?
        .ok_or("next denied")?;
    assert_eq!(next, first);
    assert_eq!(independent.value, Some(next.value.raw()));
    assert_eq!(control.native_record(FIRST), Some(&saved));
    let second = control.native_record(NEXT).ok_or("next missing")?.clone();
    if let Some(probe) = live.as_deref_mut() {
        probe.read_once(&control, NEXT, next.value, &input)?;
    }
    let capture_state = |id: &str| -> TestResult<&'static str> {
        Ok(match control.native_capture_record(id)? {
            None => "absent",
            Some(row) if row.response.is_some() => "response",
            Some(_) => "pending",
        })
    };
    eprintln!(
        "B04_ORDINARY_HISTORY physical=2 first_capture={} next_capture={}",
        capture_state(FIRST)?,
        capture_state(NEXT)?,
    );
    assert_eq!(second.request.worker_generation, generation);
    assert_ne!(
        saved.request.worker_generation,
        second.request.worker_generation
    );
    let plain_issuer = if cold_rebuild {
        Some(issuer)
    } else {
        issuer.await??;
        None
    };
    let requests = observed.requests();
    assert_eq!(requests.len(), 2);
    for (request, label) in requests.iter().zip([FIRST, NEXT]) {
        let raw = first.value.raw();
        let expected = format!("Report the fixture observation {label} read {raw}.");
        assert!(
            request
                .message_input_texts("user")
                .iter()
                .any(|part| part.contains(&expected))
        );
    }

    if let Some(status) = &observation {
        let expected = format!(
            "Report the fixture observation {NEXT} read {}.{}",
            first.value.raw(),
            status.suffix
        );
        assert!(
            requests[1]
                .message_input_texts("user")
                .iter()
                .any(|part| part.contains(&expected))
        );
        assert!(
            requests[0]
                .message_input_texts("user")
                .iter()
                .all(|part| !part.contains(&status.suffix))
        );
        eprintln!("B04_CHAIN next_bound=true first_unbound=true");
    }
    // The signed selection and original ACK still verify. Only Replay changes.
    let sealed = grouped
        .map(|source| source.checkpoint("before_revoke"))
        .transpose()?;
    source.revoke_shared_experience(&access, &replay).await?;
    if restart_after_revoke {
        // Retain the still-open model used by NEXT, never a previously denied
        // model. Its prior authorization must be checked against a fresh store.
        let model = input.into_model();
        let old_source = Arc::downgrade(&source);
        drop(host);
        drop(source);
        assert!(old_source.upgrade().is_none());
        drop(driver);
        drop(control);
        drop(owner);
        drop(ticket);
        let next_frontier = ledger.witness_frontier()?;
        drop(ledger);
        eprintln!("B04_RESTART old_store_released=true");

        stop_worker(&mut fleet, &agent).await?;
        fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
        let (_, resumed) = fleet.wait_new_spawn(&agent, generation).await?;
        assert_ne!(after.process_id, resumed.process_id);
        assert!(resumed.ready && !resumed.fenced);
        let resumed_generation = fleet
            .supervisor
            .snapshot(&agent.agent_id)
            .and_then(|s| s.spawn_generation)
            .ok_or("missing generation after Replay revocation")?;
        assert!(resumed_generation > generation);
        driver = make_driver(resumed_generation)?;
        if let Some(probe) = live.as_deref_mut() {
            driver = probe.attach(driver, &agent.agent_id, resumed_generation)?;
        }
        control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
        assert_eq!(control.native_record(FIRST), Some(&saved));
        assert_eq!(control.native_record(NEXT), Some(&second));
        assert!(control.native_record(STOP).is_none());

        source = Arc::new(memory::CognitiveStore::open(&layout).await?);
        let resumed_consumer = memory::FederationConsumerAccess::new(
            agent.agent_id.clone(),
            memory::workspace_binding_digest(&agent.workspace),
        );
        assert_eq!(replay.consumer(), &resumed_consumer);
        assert_eq!(replay.purpose(), &grant.purpose);
        replay.revalidate_time_window(i64::try_from(owners::now_ms()? / 1_000)?)?;
        assert!(matches!(
            source
                .read_shared_experience(&resumed_consumer, &policy_id, &grant.purpose)
                .await,
            Err(memory::CognitiveStoreError::AccessDenied(_))
        ));
        host = AgentdSharedReplayHostV1::new(
            Arc::clone(&source),
            resumed_consumer,
            SCOPE.into(),
            agent.agent_id.clone(),
        )?;
        ledger = fixture.recover_writer(/*limit*/ 64, next_frontier);
        owner = art::LearningArtifactOwnerService::open(config.clone())?;
        assert_eq!(
            owner.acknowledged_publication_receipt(&publish)?.as_ref(),
            Some(&ack)
        );
        let current = owner.current_registry_view(OWNER_TIME)?;
        ticket = reload_ticket(
            root.path(),
            &current,
            trust,
            &trusted,
            &policy,
            selection_digest,
        )?;
        let verified = policy.verify(&ticket, &current, OWNER_TIME)?;
        assert_eq!(verified.selection_digest(), selection_digest);
        let (snapshot, payload) = files.files(&owner, artifact);
        let selected = art::load_selected_candidate(snapshot, payload, verified)?;
        input = SelectedInput {
            policy: &policy,
            ticket: &ticket,
            pin: &pin,
            owner: &owner,
            ledger: &ledger,
            host: &host,
            model,
            selected,
        };
        eprintln!(
            "B04_RESTART new_worker=true fresh_journal=true valid_ticket=true read_denied=true"
        );
    }
    assert_eq!(
        input
            .submit(STOP, None, public_route, false, &driver, &mut control)
            .await?,
        None
    );
    if restart_after_revoke {
        replay.revalidate_time_window(i64::try_from(owners::now_ms()? / 1_000)?)?;
        eprintln!("B04_RESTART source_denied=true");
    }
    assert!(control.native_record(STOP).is_none());
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    drop(input);
    drop(host);
    drop(source);
    drop(owner);
    drop(control);
    // Repeat with identical input, in a new process, after revocation.
    let stopped = probe.launch()?;
    assert_ne!(independent.pid, stopped.pid);
    assert_eq!(stopped.value, None);
    let source = memory::CognitiveStore::open(&layout).await?;
    assert!(matches!(
        source.revalidate_shared_experience(&replay).await,
        Err(memory::CognitiveStoreError::AccessDenied(_))
    ));
    drop(ticket);
    drop(candidate);
    drop(data);
    drop(ledger);
    // Replay denial survives reopening even though the original selection
    // remains valid. A valid ticket alone must not cause inference or dispatch.
    let reader = art::ArtifactOwnerCurrentReaderV1::open_existing(
        &config.root,
        config.trust.clone(),
        publish.signed_current_head.clone(),
        OWNER_TIME,
    )?;
    let reloaded = reload_ticket(
        root.path(),
        &reader.current_registry_view(OWNER_TIME)?,
        trust,
        &trusted,
        &policy,
        selection_digest,
    )?;
    assert_eq!(reloaded.content_digest, pin.payload_digest);
    drop(reader);
    let restored = art::LearningArtifactOwnerService::open(config)?;
    assert_eq!(
        restored
            .acknowledged_publication_receipt(&publish)?
            .as_ref(),
        Some(&ack)
    );
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
    assert_eq!(control.native_record(FIRST), Some(&saved));
    assert_eq!(control.native_record(NEXT), Some(&second));
    assert!(control.native_record(STOP).is_none());
    let sends = provider
        .received_requests()
        .await
        .ok_or("capture is disabled")?
        .into_iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .count();
    assert_eq!(sends, 2);
    if let Some(probe) = live {
        probe.verify_reopened(&control, &reloaded, selection_digest)?;
    }
    if let Some(stage) = &stage {
        stage.check().await?;
        eprintln!("B04_LOCAL_REFERENCE next=true stop_denied=true deliveries=1");
    }
    if let Some(ex) = &exchange {
        let obs = observation.as_ref().ok_or("missing local observation")?;
        let delivery = stage.as_ref().ok_or("missing local delivery")?;
        ex.after_stop(obs, delivery).await?;
    }
    if restart_after_revoke {
        eprintln!("B04_RESTART independent_denied=true stop_dispatched=false provider_requests=2");
    }
    if let Some((pins, initial_pid)) = cold {
        drop(restored);
        drop(reloaded);
        drop(control);
        drop(source);
        // No original model or previous selection handle goes to these new processes.
        let denied = pins.fresh(&probe)?;
        assert_ne!(denied.pid, initial_pid);
        assert_ne!(denied.pid, stopped.pid);
        assert_eq!(denied.outcome, reopen::ColdUse::SourceDenied);
        assert_eq!(
            sealed,
            grouped
                .map(|source| source.checkpoint("cold_denied"))
                .transpose()?
        );
        eprintln!(
            "B04_COLD fresh=true selected=true ledger_recovered=true train_source_denied=true"
        );

        // An independent, ordinary prompt still goes through real admission and
        // the local FinalUse issuer. Neither Replay nor a selected Cell is input.
        let mut plain_control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
        assert!(plain_control.native_record(PLAIN).is_none());
        assert!(plain_control.native_record(STOP).is_none());
        let plain_prompt = "Respond to this independent plain fixture request.";
        let output = driver
            .run(
                &mut plain_control,
                NativeAdmission {
                    request_id: PLAIN.to_owned(),
                    maximum_in_flight: 1,
                },
                plain_prompt.to_owned(),
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await?;
        assert!(output.succeeded());
        let remaining_issuer = if consume_renewed {
            plain_issuer
        } else {
            plain_issuer.ok_or("missing ordinary issuer")?.await??;
            None
        };
        let record = plain_control
            .native_record(PLAIN)
            .ok_or("plain turn absent")?
            .clone();
        assert_eq!(record.observation.as_ref(), Some(&output));
        let plain_generation = fleet
            .supervisor
            .snapshot(&agent.agent_id)
            .and_then(|s| s.spawn_generation)
            .ok_or("missing plain worker generation")?;
        assert_eq!(record.request.worker_generation, plain_generation);
        assert!(plain_generation > generation);
        let dispatch = record.dispatch.as_ref().ok_or("missing plain dispatch")?;
        assert!(
            dispatch
                .codex_authority_witness_sha256
                .as_ref()
                .is_some_and(|s| s.len() == 64)
        );
        assert_eq!(dispatch.codex_authority_epoch, Some(9));
        assert_eq!(dispatch.codex_revocation_revision, Some(1));
        let seen = observed.requests();
        assert_eq!(seen.len(), 3);
        let parts = seen[2].message_input_texts("user");
        assert!(parts.iter().any(|s| s.contains(plain_prompt)));
        let status = observation.as_ref().ok_or("missing prior observation")?;
        assert!(
            parts
                .iter()
                .all(|s| !s.contains("Report the fixture observation")
                    && !s.contains(&status.suffix))
        );
        drop(plain_control);
        eprintln!("B04_COLD plain_succeeded=true final_use=true selected_input=false");

        // A successful unrelated request cannot restore the revoked dependency.
        let still_denied = pins.fresh(&probe)?;
        assert_ne!(still_denied.pid, denied.pid);
        assert_eq!(still_denied.outcome, reopen::ColdUse::SourceDenied);
        assert_eq!(
            sealed,
            grouped
                .map(|source| source.checkpoint("plain_denied"))
                .transpose()?
        );
        let source = memory::CognitiveStore::open(&layout).await?;
        replay.revalidate_time_window(i64::try_from(owners::now_ms()? / 1_000)?)?;
        assert!(matches!(
            source.revalidate_shared_experience(&replay).await,
            Err(memory::CognitiveStoreError::AccessDenied(_))
        ));
        assert_eq!(policy_revision, 1);
        eprintln!("B04_COLD plain_did_not_restore=true source_denied=true");

        // This is the original synthetic source owner, explicitly issuing a
        // new revision in the same test store. It confers no effect authority.
        let renewed = source
            .grant_shared_experience(&access, &grant, /*expected_revision*/ 2)
            .await?;
        assert_eq!(renewed.policy_id(), &policy_id);
        assert_eq!(renewed.policy_revision(), 3);
        assert_eq!(
            renewed.source_support_digest(),
            replay.source_support_digest()
        );
        source.revalidate_shared_experience(&renewed).await?;
        assert!(matches!(
            source.revalidate_shared_experience(&replay).await,
            Err(memory::CognitiveStoreError::Conflict(_))
        ));
        drop(source);
        let restored = pins.fresh(&probe)?;
        assert_ne!(restored.pid, still_denied.pid);
        assert_eq!(
            restored.outcome,
            reopen::ColdUse::Observed {
                revision: 3,
                value: first.value.raw()
            }
        );
        let source = memory::CognitiveStore::open(&layout).await?;
        source.revalidate_shared_experience(&renewed).await?;
        assert!(matches!(
            source.revalidate_shared_experience(&replay).await,
            Err(memory::CognitiveStoreError::Conflict(_))
        ));
        eprintln!(
            "B04_COLD explicit_fixture_regrant=true revision=3 rebuilt=true old_receipt_invalid=true"
        );
        let final_control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
        assert_eq!(final_control.native_record(FIRST), Some(&saved));
        assert_eq!(final_control.native_record(NEXT), Some(&second));
        assert_eq!(final_control.native_record(PLAIN), Some(&record));
        assert!(final_control.native_record(STOP).is_none());
        assert_eq!(
            provider
                .received_requests()
                .await
                .ok_or("capture disabled")?
                .into_iter()
                .filter(|request| request.url.path().ends_with("/responses"))
                .count(),
            3
        );
        stage
            .as_ref()
            .ok_or("missing delivery fixture")?
            .check()
            .await?;
        eprintln!("B04_COLD fresh_processes=4 responses=3 stop_dispatched=false deliveries=1");
        if consume_renewed {
            let ex = exchange.as_ref().ok_or("missing local exchange")?;
            let stage = stage.as_ref().ok_or("missing local stage")?;
            let renewed_status = ex.before_renewed(status).await?;
            assert_eq!(
                sealed,
                grouped
                    .map(|source| source.checkpoint("regranted"))
                    .transpose()?
            );
            assert!(final_control.native_record(reopen::RENEWED).is_none());
            drop(final_control);
            drop(driver);
            drop(authorizer);
            drop(source);
            if temporary {
                use std::io::Write;
                use std::os::unix::fs::OpenOptionsExt;
                // Only this fixture can request retention for the synthetic
                // fourth turn. Never pass a path or a key to the scratch CLI.
                assert!(grouped.is_some_and(|source| source.recover));
                let home = agent.layout.home_root();
                assert!(home.is_dir() && home.canonicalize()? == home);
                let name = home.to_str().ok_or("non-UTF8 test home")?;
                let marker = root.path().join("b04-temporary-history");
                let mut file = std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .mode(0o600)
                    .open(marker)?;
                write!(file, "{}", Digest32::of_bytes(name.as_bytes()))?;
                file.sync_all()?;
                eprintln!("B04_HISTORY fixture_home=true one_turn=true temporary=true");
            }
            let through_cli = worker_pin.is_some();
            let template = reopen::RenewedRequest {
                phase: reopen::ResponsePhase::Normal,
                public_route,
                successor,
                control_socket: agent.layout.agentd_control_socket().to_path_buf(),
                generation: plain_generation,
                verifier: public_config.ok_or("missing verifier")?,
                worker_pin,
            };
            // Keep the same live snapshot observer. Only the new case uses the
            // ordinary reply path instead of the disposable lost-receipt exercise.
            let recovery = grouped.filter(|s| s.recover && !normal_fourth);
            let result = pins.consume(&probe, recovery, template.clone()).await?;
            let mut completion = remaining_issuer;
            if !fifth {
                completion.take().ok_or("missing fourth claim")?.await??;
            }
            assert_ne!(result.pid, restored.pid);
            assert_eq!(result.revision, 3);
            assert_eq!(result.value, first.value.raw());
            assert_eq!(result.generation, plain_generation);
            let normal_receipt = if normal_fourth {
                assert!(through_cli && recovery.is_none());
                let path = root.path().join(format!("renewed-{}.json", result.pid));
                let bytes = std::fs::read(&path)?;
                assert!(!bytes.is_empty());
                assert!(!root.path().join("dispatch-copy.journal").try_exists()?);
                eprintln!(
                    "B04_NORMAL fourth_receipt=true revision=3 lost_reply=false prefix_replayed=false"
                );
                Some((path, bytes))
            } else {
                None
            };
            if through_cli {
                eprintln!("B04_HOST cli_exit=0 terminal_success=true output_equals_journal=true");
            }
            let captured = observed.requests();
            assert_eq!(captured.len(), 4);
            let expected = reopen::renewed_prompt(result.value, &renewed_status.suffix);
            assert!(
                captured[3]
                    .message_input_texts("user")
                    .iter()
                    .any(|p| p.contains(&expected))
            );
            for earlier in &captured[..3] {
                assert!(
                    earlier
                        .message_input_texts("user")
                        .iter()
                        .all(|part| !part.contains(&renewed_status.suffix))
                );
            }
            eprintln!(
                "B04_RENEW fifth_process=true revision=3 rebuilt_value_used=true current_read_used=true"
            );
            let journal_after = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
            assert_eq!(journal_after.native_record(FIRST), Some(&saved));
            assert_eq!(journal_after.native_record(NEXT), Some(&second));
            assert_eq!(journal_after.native_record(PLAIN), Some(&record));
            assert!(journal_after.native_record(STOP).is_none());
            let last = journal_after
                .native_record(reopen::RENEWED)
                .ok_or("fourth missing")?;
            assert_eq!(last.request.worker_generation, plain_generation);
            assert!(
                last.observation
                    .as_ref()
                    .is_some_and(|output| output.succeeded())
            );
            if let Some(source) = recovered.as_ref() {
                let answers = source.observed()?;
                for (item, expected) in [&saved, &second, &record, last].into_iter().zip(answers) {
                    let result = item
                        .observation
                        .as_ref()
                        .ok_or("missing recovered route result")?;
                    assert!(result.succeeded());
                    assert!(
                        result.output == expected,
                        "recovered route journal mismatch"
                    );
                }
                eprintln!(
                    "B04_ROUTE persisted=true first={} next={} plain={} renewed={} stop=false",
                    answers[0], answers[1], answers[2], answers[3]
                );
            } else if public_route {
                for (item, expected) in [
                    (&saved, "M10"),
                    (&second, "M04"),
                    (&record, "observed"),
                    (last, "M04"),
                ] {
                    let result = item.observation.as_ref().ok_or("missing route result")?;
                    assert!(result.succeeded());
                    assert!(
                        result.output == expected,
                        "independent route output mismatch"
                    );
                }
                eprintln!(
                    "B04_ROUTE persisted=true first=M10 next=M04 plain=observed renewed=M04 stop=false"
                );
            }
            let claim = last.dispatch.as_ref().ok_or("fourth claim missing")?;
            assert_eq!(claim.codex_authority_epoch, Some(9));
            assert_eq!(claim.codex_revocation_revision, Some(1));
            let witness = claim
                .codex_authority_witness_sha256
                .as_ref()
                .ok_or("missing witness")?;
            assert_eq!(witness.len(), 64);
            for prior in [&saved, &second, &record] {
                let previous = prior.dispatch.as_ref().ok_or("earlier claim missing")?;
                assert_ne!(
                    previous.codex_authority_witness_sha256.as_ref(),
                    Some(witness)
                );
            }
            let source = memory::CognitiveStore::open(&layout).await?;
            source.revalidate_shared_experience(&renewed).await?;
            assert!(matches!(
                source.revalidate_shared_experience(&replay).await,
                Err(memory::CognitiveStoreError::Conflict(_))
            ));
            assert_eq!(
                provider
                    .received_requests()
                    .await
                    .ok_or("capture disabled")?
                    .into_iter()
                    .filter(|r| r.url.path().ends_with("/responses"))
                    .count(),
                4
            );
            eprintln!(
                "B04_RENEW fourth_response=true final_use_distinct=true old_receipt_invalid=true stop_dispatched=false"
            );
            ex.after_response(&renewed_status, stage).await?;
            if inspect_after_restart {
                assert!(temporary || stock);
                let route = grouped.ok_or("missing grouping")?;
                let prefix = route.dispatch_copy()?.ok_or("missing live prefix")?;
                let route_state = route.terminal_checkpoint()?;
                let terminal = last
                    .observation
                    .as_ref()
                    .ok_or("expected completed turn")?
                    .clone();
                let fourth = last.clone();
                let original = std::fs::read(&journal)?;
                assert!(original.len() > prefix.len() && original.starts_with(prefix));
                source.revalidate_shared_experience(&renewed).await?;
                drop(source);
                drop(journal_after);
                let held = if fourth_delivery == FourthDelivery::Checkpoint {
                    assert!(stock && normal_receipt.is_some());
                    let held = Box::pin(pins.hold_stock_prefix(&probe, &template, prefix)).await?;
                    assert!(std::fs::read(&journal)? == original);
                    assert_eq!(observed.requests().len(), 4);
                    assert_eq!(route.terminal_checkpoint()?, route_state);
                    Some(held)
                } else {
                    None
                };
                let old = fleet
                    .control_client(&agent, plain_generation)?
                    .health()
                    .await?;
                assert!(old.ready && !old.fenced);
                let prior_peer = retained::listener_pid(agent.layout.app_server_socket()).await?;
                stop_worker(&mut fleet, &agent).await?;
                assert!(matches!(
                    std::os::unix::net::UnixStream::connect(agent.layout.app_server_socket()),
                    Err(e) if matches!(e.kind(), std::io::ErrorKind::NotFound | std::io::ErrorKind::ConnectionRefused)
                ));
                eprintln!("B04_REHOST inactive=true stopped=true old_listener_closed=true");
                fleet.supervisor.restart(&agent.agent_id, Instant::now())?;
                let (_, next) = fleet.wait_new_spawn(&agent, plain_generation).await?;
                let current = fleet
                    .supervisor
                    .snapshot(&agent.agent_id)
                    .and_then(|s| s.spawn_generation)
                    .ok_or("new spawn not found")?;
                assert!(next.ready && !next.fenced && next.process_id != old.process_id);
                assert!(next.workspace == old.workspace && next.home_root == old.home_root);
                assert!(current > plain_generation);
                let new_peer = retained::listener_pid(agent.layout.app_server_socket()).await?;
                assert!(new_peer != prior_peer);
                eprintln!(
                    "B04_REHOST ready=true generation_advanced=true agent_changed=true peer_changed=true home_equal=true"
                );
                if stock {
                    if let Some(held) = held {
                        let restored =
                            Box::pin(pins.read_stock_checkpoint(
                                &probe, &template, current, &original, &held,
                            ))
                            .await?;
                        assert_eq!(restored.value, result.value);
                        assert_ne!(restored.pid, result.pid);
                        assert!(std::fs::read(&journal)? == original);
                        assert_eq!(observed.requests().len(), 4);
                        assert_eq!(route.terminal_checkpoint()?, route_state);
                    }
                    let replayed = pins
                        .read_stock_fourth(&probe, &template, current, 3)
                        .await?;
                    assert_eq!(replayed.value, result.value);
                    assert_ne!(replayed.pid, result.pid);
                    eprintln!(
                        "B04_STOCK revision=3 fresh=true completed_journal=true prefix_only=false output_equal=true"
                    );
                } else {
                    retained::check_history(
                        &probe,
                        agent.layout.agentd_control_socket(),
                        plain_generation,
                        current,
                        prefix,
                        Some((3, &terminal)),
                    )?;
                    eprintln!(
                        "B04_REHOST reader=fresh revision=3 prefix_only=true turn_equal=true output_equal=true"
                    );
                }
                let source = memory::CognitiveStore::open(&layout).await?;
                source.revalidate_shared_experience(&renewed).await?;
                assert!(std::fs::read(&journal)? == original);
                assert_eq!(route.terminal_checkpoint()?, route_state);
                assert_eq!(observed.requests().len(), 4);
                assert_eq!(
                    provider
                        .received_requests()
                        .await
                        .ok_or("capture disabled")?
                        .into_iter()
                        .filter(|r| r.url.path().ends_with("/responses"))
                        .count(),
                    4
                );
                eprintln!(
                    "B04_REHOST provider_requests=4 primary_unchanged=true calls=8 frames=3 journal={route_state}"
                );
                if audit_revocation {
                    // Only the disposable source owner can change Replay here.
                    // The reader gets no source receipt, dispatch or answer on denial.
                    source.revoke_shared_experience(&access, &renewed).await?;
                    drop(source);
                    let denied = restart_retained(&mut fleet, &agent, current, 1).await?;
                    retained::check_history(
                        &probe,
                        agent.layout.agentd_control_socket(),
                        plain_generation,
                        denied,
                        &[],
                        None,
                    )?;
                    if fifth {
                        assert!(
                            pins.fifth(&probe, &template, denied, false)
                                .await?
                                .is_none()
                        );
                        assert!(std::fs::read(&journal)? == original);
                        eprintln!("B04_FIFTH fresh_denied=true worker=false unchanged=true");
                    }
                    let source = memory::CognitiveStore::open(&layout).await?;
                    renewed.revalidate_time_window(i64::try_from(owners::now_ms()? / 1_000)?)?;
                    assert!(matches!(
                        source.revalidate_shared_experience(&renewed).await,
                        Err(memory::CognitiveStoreError::AccessDenied(_))
                    ));
                    assert!(std::fs::read(&journal)? == original);
                    assert_eq!(route.terminal_checkpoint()?, route_state);
                    assert_eq!(observed.requests().len(), 4);
                    assert_eq!(
                        provider
                            .received_requests()
                            .await
                            .ok_or("capture disabled")?
                            .into_iter()
                            .filter(|r| r.url.path().ends_with("/responses"))
                            .count(),
                        4
                    );
                    eprintln!(
                        "B04_PERMISSION revoked=true restart=true fresh=true access_denied=true prefix=false thread_read=false provider_requests=4 primary_unchanged=true"
                    );

                    // This explicit new fixture grant is independent of restart.
                    // It never permits another dispatch or external effect.
                    let restored = source
                        .grant_shared_experience(&access, &grant, /*expected_revision*/ 4)
                        .await?;
                    assert_eq!(restored.policy_id(), &policy_id);
                    assert_eq!(restored.policy_revision(), 5);
                    assert_eq!(
                        restored.source_support_digest(),
                        renewed.source_support_digest()
                    );
                    source.revalidate_shared_experience(&restored).await?;
                    assert!(matches!(
                        source.revalidate_shared_experience(&renewed).await,
                        Err(memory::CognitiveStoreError::Conflict(_))
                    ));
                    drop(source);
                    let active = restart_retained(&mut fleet, &agent, denied, 2).await?;
                    if stock {
                        let replayed = pins.read_stock_fourth(&probe, &template, active, 5).await?;
                        assert_eq!(replayed.value, result.value);
                        assert_ne!(replayed.pid, result.pid);
                    } else {
                        retained::check_history(
                            &probe,
                            agent.layout.agentd_control_socket(),
                            plain_generation,
                            active,
                            prefix,
                            Some((5, &terminal)),
                        )?;
                    }
                    let source = memory::CognitiveStore::open(&layout).await?;
                    source.revalidate_shared_experience(&restored).await?;
                    for expired in [&replay, &renewed] {
                        assert!(matches!(
                            source.revalidate_shared_experience(expired).await,
                            Err(memory::CognitiveStoreError::Conflict(_))
                        ));
                    }
                    if stock {
                        eprintln!(
                            "B04_STOCK revision=5 fresh=true completed_journal=true prefix_only=false output_equal=true grant=explicit old_invalid=true"
                        );
                    } else {
                        eprintln!(
                            "B04_PERMISSION grant=explicit revision=5 restart=true fresh=true old_invalid=true prefix_only=true turn_equal=true output_equal=true"
                        );
                    }
                    assert!(std::fs::read(&journal)? == original);
                    assert_eq!(route.terminal_checkpoint()?, route_state);
                    assert_eq!(observed.requests().len(), 4);
                    assert_eq!(
                        provider
                            .received_requests()
                            .await
                            .ok_or("capture disabled")?
                            .into_iter()
                            .filter(|r| r.url.path().ends_with("/responses"))
                            .count(),
                        4
                    );
                    stage.check().await?;
                    eprintln!(
                        "B04_PERMISSION provider_requests=4 primary_unchanged=true deliveries=1 calls=8 frames=3 journal={route_state}"
                    );
                    if fifth {
                        drop(source);
                        let mock = responses::mount_generated_sse(&provider, 1, |r| {
                            let Some(x) = r.message_input_texts("user").iter().find_map(|s| {
                                s.split_once("square-plus-one[")?
                                    .1
                                    .split_once(']')?
                                    .0
                                    .parse::<i64>()
                                    .ok()
                            }) else {
                                panic!("synthetic fifth input");
                            };
                            let answer = (i128::from(x).pow(2) + 1).to_string();
                            let id = reopen::FIFTH;
                            responses::sse(vec![
                                responses::ev_message_item_added(id, ""),
                                responses::ev_output_text_delta(&answer),
                                responses::ev_assistant_message(id, &answer),
                                responses::ev_completed(id),
                            ])
                        })
                        .await;
                        permit.send(()).map_err(|_| "inactive test issuer")?;
                        let result5 = pins
                            .fifth(&probe, &template, active, false)
                            .await?
                            .ok_or("missing fifth result")?;
                        completion.take().ok_or("missing fifth issuer")?.await??;
                        assert_eq!(result5.value, first.value.raw());
                        assert_ne!(result.pid, result5.pid);
                        let prompt = reopen::fifth_prompt(result5.value, &renewed_status.suffix);
                        assert!(
                            mock.single_request()
                                .message_input_texts("user")
                                .iter()
                                .any(|s| s.contains(&prompt))
                        );
                        let done = std::fs::read(&journal)?;
                        assert!(done.len() > original.len() && done.starts_with(&original));
                        let saved5 = {
                            let j = DurableInferenceControl::open(&journal, 32)?;
                            assert!(j.native_record(STOP).is_none());
                            let fresh = j.native_record(reopen::FIFTH).ok_or("no fifth record")?;
                            assert_eq!(fresh.request.worker_generation, active);
                            let out = fresh.observation.as_ref().ok_or("no fifth answer")?;
                            assert!(
                                out.terminal_observed
                                    && out.succeeded()
                                    && out.thread_id != terminal.thread_id
                                    && out.turn_id != terminal.turn_id
                            );
                            assert!(
                                out.output == (i128::from(result5.value).pow(2) + 1).to_string()
                            );
                            let auth = fresh.dispatch.as_ref().ok_or("no fresh final use")?;
                            assert_eq!(auth.codex_authority_epoch, Some(9));
                            assert_eq!(auth.codex_revocation_revision, Some(1));
                            let w = auth
                                .codex_authority_witness_sha256
                                .as_ref()
                                .ok_or("no new witness")?;
                            assert_eq!(w.len(), 64);
                            for (key, row) in [
                                (FIRST, &saved),
                                (NEXT, &second),
                                (PLAIN, &record),
                                (reopen::RENEWED, &fourth),
                            ] {
                                assert_eq!(j.native_record(key), Some(row));
                                assert!(
                                    row.dispatch
                                        .as_ref()
                                        .ok_or("prior claim")?
                                        .codex_authority_witness_sha256
                                        .as_ref()
                                        .is_some_and(|old| old != w)
                                );
                            }
                            fresh.clone()
                        };
                        eprintln!(
                            "B04_FIFTH stock=true rebuilt=true revision=5 previous_h2=true new_claim=true computed=true"
                        );
                        if normal_fourth {
                            // The fifth request is now the newest record. The fourth
                            // must still resolve by its original generation and key.
                            let earlier =
                                pins.read_stock_fourth(&probe, &template, active, 5).await?;
                            assert_eq!(earlier.value, result.value);
                            assert_eq!(earlier.generation, plain_generation);
                            assert!(earlier.generation < active);
                            assert_ne!(earlier.pid, result.pid);
                            assert_ne!(earlier.pid, result5.pid);
                            assert!(std::fs::read(&journal)? == done);
                            eprintln!(
                                "B04_NORMAL fourth_after_fifth=true revision=5 original_generation=true journal_unchanged=true"
                            );
                        }
                        let read = pins
                            .fifth(&probe, &template, active, true)
                            .await?
                            .ok_or("missing fifth replay")?;
                        assert_ne!(read.pid, result5.pid);
                        assert_eq!(read.value, result5.value);
                        assert!(std::fs::read(&journal)? == done);
                        let reopened = DurableInferenceControl::open(&journal, 32)?;
                        assert_eq!(reopened.native_record(reopen::FIFTH), Some(&saved5));
                        assert!(reopened.native_record(STOP).is_none());
                        drop(reopened);
                        let source = memory::CognitiveStore::open(&layout).await?;
                        source.revalidate_shared_experience(&restored).await?;
                        assert_eq!(mock.requests().len(), 1);
                        assert_eq!(
                            provider
                                .received_requests()
                                .await
                                .ok_or("capture disabled")?
                                .into_iter()
                                .filter(|r| r.url.path().ends_with("/responses"))
                                .count(),
                            5
                        );
                        assert_eq!(route.terminal_checkpoint()?, route_state);
                        stage.check().await?;
                        eprintln!(
                            "B04_FIFTH terminal_reopen=true unchanged=true provider_requests=5 deliveries=1 calls=8 frames=3"
                        );
                        if revoke_saved_fifth {
                            // Keep the completed journal. Only the local Replay owner revokes.
                            assert_eq!(restored.policy_revision(), 5);
                            source.revoke_shared_experience(&access, &restored).await?;
                            drop(source);
                            let post =
                                restart_checked(&mut fleet, &agent, active, /*attempt*/ 3).await?;
                            retained::check_history(
                                &probe,
                                agent.layout.agentd_control_socket(),
                                plain_generation,
                                post,
                                &[],
                                None,
                            )?;
                            // Retry the same saved request, including its original worker generation.
                            // The child must hit source denial before consulting the journal or worker.
                            let rejected =
                                pins.denied_fifth_replay(&probe, &template, active).await?;
                            assert_ne!(rejected, result5.pid);
                            assert_ne!(rejected, read.pid);
                            if matches!(
                                fourth_delivery,
                                FourthDelivery::RecheckDenied | FourthDelivery::Checkpoint
                            ) {
                                assert!(post > active && active > template.generation);
                                assert_eq!(fourth.request.worker_generation, template.generation);
                                assert!(std::fs::read(&journal)? == done);
                                let fourth_denied =
                                    pins.denied_stock_fourth(&probe, &template, post).await?;
                                assert_ne!(fourth_denied, rejected);
                                assert_ne!(fourth_denied, result.pid);
                                assert!(std::fs::read(&journal)? == done);
                                eprintln!(
                                    "B04_FOURTH_REVOKED prior_revision=5 restarted=true original_generation=true source_denied=true caller_receipt=false journal_unchanged=true"
                                );
                            }
                            let source = memory::CognitiveStore::open(&layout).await?;
                            restored.revalidate_time_window(i64::try_from(
                                owners::now_ms()? / 1_000,
                            )?)?;
                            assert!(matches!(
                                source.revalidate_shared_experience(&restored).await,
                                Err(memory::CognitiveStoreError::AccessDenied(_))
                            ));
                            let owner_view = DurableInferenceControl::open(&journal, 32)?;
                            assert_eq!(owner_view.native_record(reopen::FIFTH), Some(&saved5));
                            if fourth_delivery == FourthDelivery::Checkpoint
                                && std::env::var("HEPTA_B04_LOCAL_RECHECK").as_deref() == Ok("v1")
                            {
                                inspect_saved_local_turns(
                                    &owner_view,
                                    [
                                        (FIRST, &saved),
                                        (NEXT, &second),
                                        (PLAIN, &record),
                                        (reopen::RENEWED, &fourth),
                                        (reopen::FIFTH, &saved5),
                                    ],
                                )?;
                                eprintln!(
                                    "B04_LOCAL_RECHECK saved=5 distinct_claims=5 distinct_requests=5 distinct_turns=5 distinct_terminals=5 same_principal=true same_model=true stop_absent=true external=false"
                                );
                            }
                            if let Some((path, bytes)) = normal_receipt {
                                assert_eq!(
                                    owner_view.native_record(reopen::RENEWED),
                                    Some(&fourth)
                                );
                                assert!(std::fs::read(path)? == bytes);
                                assert!(!root.path().join("dispatch-copy.journal").try_exists()?);
                                assert!(post > active && !inspect_window(&agent, 3)?.1);
                                eprintln!(
                                    "B04_NORMAL post_revoke=true prior_receipt_unchanged=true both_saved=true pending=false"
                                );
                            }
                            assert!(owner_view.native_record(STOP).is_none());
                            drop(owner_view);
                            assert!(std::fs::read(&journal)? == done);
                            assert_eq!(mock.requests().len(), 1);
                            assert_eq!(
                                provider
                                    .received_requests()
                                    .await
                                    .ok_or("capture disabled")?
                                    .into_iter()
                                    .filter(|r| r.url.path().ends_with("/responses"))
                                    .count(),
                                5
                            );
                            assert_eq!(route.terminal_checkpoint()?, route_state);
                            stage.check().await?;
                            eprintln!(
                                "B04_FIFTH_REVOKED prior_revision=5 restarted=true same_replay=true source_denied=true time_valid=true caller_receipt=false history_denied=true saved_unchanged=true provider_requests=5 deliveries=1"
                            );
                        }
                    }
                }
            }
        }
    }
    if temporary || stock {
        let home = agent.layout.home_root().to_path_buf();
        assert!(home.is_dir());
        drop(fleet);
        assert!(!home.try_exists()?);
        if stock {
            eprintln!("B04_STOCK fixture_closed=true home_removed=true retained_worker=false");
        } else {
            eprintln!("B04_HISTORY fixture_closed=true home_removed=true");
        }
    }
    Ok(())
}

// Inspect only this disposable owner's immutable records after the final denial.
// These are physical turns, not learning observations or external adoption.
fn inspect_saved_local_turns(
    control: &DurableInferenceControl,
    expected: [(
        &str,
        &codex_hepta_infer_core::durable_control::native::NativeRunRecord,
    ); 5],
) -> TestResult<()> {
    let [(_, first), (_, next), (_, plain), (_, fourth), (_, fifth)] = expected;
    assert!(first.request.worker_generation < next.request.worker_generation);
    assert!(next.request.worker_generation < plain.request.worker_generation);
    assert!(plain.request.worker_generation == fourth.request.worker_generation);
    assert!(fourth.request.worker_generation < fifth.request.worker_generation);
    let mut grants = std::collections::BTreeSet::new();
    let mut requests = std::collections::BTreeSet::new();
    let mut turns = std::collections::BTreeSet::new();
    let mut correlations = std::collections::BTreeSet::new();
    for (key, original) in expected {
        let row = control.native_record(key).ok_or("missing saved turn")?;
        assert!(row == original && row.request.request_id == key);
        assert!(row.request.principal_id == first.request.principal_id);
        assert!(row.request.model == first.request.model);
        assert!(row.pre_dispatch_stop.is_none() && row.dispatch_rejection.is_none());
        let claim = row.dispatch.as_ref().ok_or("missing saved dispatch")?;
        let answer = row.observation.as_ref().ok_or("missing saved response")?;
        assert!(answer.succeeded() && answer.thread_id == claim.thread_id);
        assert!(answer.model_provider == claim.model_provider);
        assert!(!answer.thread_id.is_empty() && !answer.turn_id.is_empty());
        assert!(turns.insert((answer.thread_id.as_str(), answer.turn_id.as_str())));
        let grant = claim
            .codex_authority_witness_sha256
            .as_deref()
            .ok_or("missing saved claim")?;
        let request = claim
            .codex_request_digest
            .as_deref()
            .ok_or("missing saved request")?;
        let correlation = answer
            .codex_terminal_correlation_digest
            .as_deref()
            .ok_or("missing saved terminal")?;
        assert!(claim.codex_authority_epoch == Some(9));
        assert!(claim.codex_revocation_revision == Some(1));
        assert!(!grant.is_empty() && grants.insert(grant));
        assert!(!request.is_empty() && requests.insert(request));
        assert!(!correlation.is_empty() && correlations.insert(correlation));
    }
    assert!(control.native_record(STOP).is_none());
    Ok(())
}
