//! Opt-in, local, synthetic observation only. Never serialize an observation
//! or promote it to a task-owner receipt, a ledger outcome or an effect grant.
use std::sync::Arc;

use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;

use super::AgentId;
use super::AppServerModelDriver;
use super::AuthorityPosture;
use super::Digest32;
use super::DurableInferenceControl;
use super::FIRST;
use super::FixedQ32;
use super::NEXT;
use super::STOP;
use super::TestResult;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
#[ignore = "opt in to one local synthetic observation per worker generation"]
async fn ordinary_observations_match_reopened_dispatches_and_stop() -> TestResult<()> {
    let mut probe = Probe::default();
    Box::pin(super::run_case(
        Case::Inspect(&mut probe),
        /*exchange*/ None,
        /*restart_after_revoke*/ false,
        /*cold_rebuild*/ false,
        /*consume_renewed*/ false,
        /*worker_pin*/ None,
        super::RouteOptions::default(),
    ))
    .await?;
    assert!(probe.verified);
    eprintln!(
        "B04_OBSERVED live=2 generations=2 exact_inputs=2 terminals=2 distinct_witnesses=2 reopened=2 stop_absent=true learning_rows=0"
    );
    Ok(())
}

pub(super) enum Case<'a> {
    Existing { stage_reference: bool },
    Inspect(&'a mut Probe),
}

#[derive(Default)]
pub(super) struct Probe {
    owner: Option<Arc<NativeTurnObservationOwnerV1>>,
    pins: Vec<Pin>,
    verified: bool,
}

struct Pin {
    physical: Digest32,
    live: Digest32,
    witness: String,
}

impl Probe {
    pub(super) fn attach(
        &mut self,
        driver: AppServerModelDriver,
        agent: &AgentId,
        generation: u64,
    ) -> TestResult<AppServerModelDriver> {
        if let Some(previous) = self.owner.take() {
            // FIRST must have released all its observed payloads before restart.
            assert!(previous.get(FIRST)?.is_none());
            assert_eq!(previous.capacity_refusals()?, 0);
        }
        let owner = Arc::new(NativeTurnObservationOwnerV1::new(
            agent.clone(),
            generation,
            "gpt-5.2".to_owned(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: 2 * 1024 * 1024,
            },
        )?);
        let driver = driver.with_observation_owner(Arc::clone(&owner))?;
        self.owner = Some(owner);
        Ok(driver)
    }

    pub(super) fn read_once(
        &mut self,
        control: &DurableInferenceControl,
        id: &str,
        value: FixedQ32,
    ) -> TestResult<()> {
        let owner = self.owner.as_ref().ok_or("missing live owner")?;
        let captured = owner.take(id)?.ok_or("missing live observation")?;
        assert!(owner.get(id)?.is_none());
        assert_eq!(owner.capacity_refusals()?, 0);
        assert_eq!(captured.authority(), AuthorityPosture::DENY_ALL);
        assert!(control.native_capture_record(id)?.is_none());
        let row = control.native_record(id).ok_or("missing physical record")?;
        let dispatch = row.dispatch.as_ref().ok_or("missing live dispatch")?;
        let output = row.observation.as_ref().ok_or("missing terminal result")?;
        assert_eq!(row.state, NativeReservationState::Released);
        assert!(output.succeeded());
        assert!(row.request.request_id == id);
        assert!(row.request.principal_id == captured.owner().as_str());
        assert_eq!(row.request.worker_generation, captured.generation());
        let intent = captured.binding();
        let binding = intent
            .app_server_binding
            .as_ref()
            .ok_or("missing app server binding")?;
        assert_eq!(binding.agent_generation.get(), captured.generation());
        assert!(binding.client_user_message_id.as_str() == id);
        assert!(binding.source_admission_digest.to_string() == row.request.payload_digest);
        assert!(dispatch.codex_request_digest == Some(request_digest(intent).to_string()));
        assert_eq!(
            Digest32::of_bytes(captured.request_payload()),
            intent.payload_digest
        );
        assert!(dispatch.codex_payload_digest == Some(intent.payload_digest.to_string()));
        let submitted: TurnStartParams = serde_json::from_slice(captured.request_payload())?;
        assert!(submitted.client_user_message_id.as_deref() == Some(id));
        assert!(submitted.thread_id == output.thread_id);
        let raw = value.raw();
        let expected = format!("Report the fixture observation {id} read {raw}.");
        assert!(
            submitted.input
                == vec![UserInput::Text {
                    text: expected,
                    text_elements: Vec::new()
                }]
        );
        assert_eq!(
            binding.user_input_digest,
            Digest32::of_bytes(&serde_json::to_vec(&submitted.input)?)
        );
        let completed: TurnCompletedNotification =
            serde_json::from_slice(captured.terminal_payload())?;
        assert!(completed.thread_id == output.thread_id);
        assert!(completed.turn.id == output.turn_id);
        assert_eq!(completed.turn.status, TurnStatus::Completed);
        assert!(captured.output_payload() == serde_json::to_vec(output)?.as_slice());
        let witness = dispatch
            .codex_authority_witness_sha256
            .as_ref()
            .ok_or("missing FinalUse witness")?;
        self.pins.push(Pin {
            physical: native_capture_record_digest_v1(row)?,
            live: captured.digest(),
            witness: witness.clone(),
        });
        Ok(())
    }

    pub(super) fn verify_reopened(&mut self, control: &DurableInferenceControl) -> TestResult<()> {
        let [first, next] = self.pins.as_slice() else {
            return Err("expected two live observations".into());
        };
        assert_ne!(first.live, next.live);
        assert!(first.witness != next.witness);
        let owner = self.owner.take().ok_or("missing successor owner")?;
        assert_eq!(owner.capacity_refusals()?, 0);
        for id in [FIRST, NEXT, STOP] {
            assert!(owner.get(id)?.is_none());
            assert!(control.native_capture_record(id)?.is_none());
        }
        assert!(control.native_record(STOP).is_none());
        for (id, pin) in [(FIRST, first), (NEXT, next)] {
            let reopened = control
                .native_record(id)
                .ok_or("missing reopened dispatch")?;
            assert_eq!(native_capture_record_digest_v1(reopened)?, pin.physical);
        }
        self.verified = true;
        Ok(())
    }
}
