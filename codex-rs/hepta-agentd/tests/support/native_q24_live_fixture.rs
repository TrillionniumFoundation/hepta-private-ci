//! One real source-built Native turn and actual Memory purpose-grant owner.
use std::collections::BTreeMap;
use std::sync::Arc;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::TrajectoryActionMapV1;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;
use crate::{TestResult, effect, host};
use crate::cell_support::{digest, id};
use crate::q24_publication::milliseconds;

#[path = "native_q24_next_turn.rs"]
mod next_turn;
#[path = "native_q24_mcp_live_fixture.rs"]
mod mcp_turn;
pub use mcp_turn::McpScenario;

pub struct Live {
    pub host: host::DriverHost,
    pub control: DurableInferenceControl,
    pub store: CognitiveStore,
    pub owner: CognitiveAccess,
    pub consumer: FederationConsumerAccess,
    pub observed: NativeObservedTurnV1,
    pub saved: NativeStoredTurnV1,
    pub server: wiremock::MockServer,
    issuer: tokio::task::JoinHandle<TestResult<()>>,
    capture: Arc<NativeTurnObservationOwnerV1>,
}

impl Live {
    pub async fn start() -> TestResult<Self> {
        Self::start_with_turns(/*maximum_turns*/ 1).await
    }

    pub async fn start_pair() -> TestResult<Self> {
        Self::start_with_turns(/*maximum_turns*/ 2).await
    }

    async fn start_with_turns(maximum_turns: u8) -> TestResult<Self> {
        let server = responses::start_mock_server().await;
        let mut host = host::DriverHost::start(&server.uri()).await?;
        let root = host.root.path().canonicalize()?;
        let capture = Arc::new(NativeTurnObservationOwnerV1::new(
            host.identity.agent_id.clone(), host.identity.spawn_generation, "mock-model".into(),
            NativeTurnCaptureCapacityV1 { maximum_records: maximum_turns.into(), maximum_payload_bytes: 1024 * 1024 })?);
        let (authorizer, issuer) = effect::start(&root.join("q24-effect"),
            host.identity.agent_id.to_string(), maximum_turns).await?;
        host.driver = host.driver.with_turn_start_authorizer(Arc::new(authorizer))
            .with_observation_owner(Arc::clone(&capture))?;
        let mut control = DurableInferenceControl::open(root.join("q24-original-native.journal"), /*capacity*/ 8)?;
        let request_id = "native-q24.actual";
        let response = responses::mount_sse_once(&server, responses::sse(vec![
            responses::ev_response_created(request_id), responses::ev_message_item_added(request_id, ""),
            responses::ev_output_text_delta("left"), responses::ev_assistant_message(request_id, "left"),
            responses::ev_completed(request_id),
        ])).await;
        let output = host.driver.run(&mut control,
            NativeAdmission { request_id: request_id.into(), maximum_in_flight: 1 },
            "Return left.".into(), /*context_query*/ None, &CancellationToken::new()).await?;
        assert!(output.succeeded(), "{output:?}");
        std::assert_eq!(response.requests().len(), 1);
        std::assert_eq!(output.output, "left");
        let observed = capture.get(request_id)?.ok_or("missing actual Native capture")?;
        std::assert_eq!(serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?, output);
        let store = CognitiveStore::open(&host.identity.layout).await?;
        let owner = CognitiveAccess::agent_private(host.identity.agent_id.clone());
        let saved = observed.save_for_replay(&store, &owner, seconds()?).await?;
        let consumer = FederationConsumerAccess::new(
            AgentId::parse("00000000-0000-4000-8000-000000000031")?,
            workspace_binding_digest(&root.join("q24-consumer")));
        Ok(Self { host, control, store, owner, consumer, observed, saved, server, issuer, capture })
    }

    pub async fn grant(&self, scope: &str, expires: i64)
        -> TestResult<(NativeReplayTurnV1, SharedExperienceUseV1, NativeCellReplayProfileV1)>
    {
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: scope.into(), artifact_consumer: self.consumer.agent_id().clone(),
        };
        let granted = self.store.grant_shared_experience(&self.owner, &SharedExperienceGrantV1 {
            memory_id: self.saved.memory().id.memory_id.clone(), memory_revision: self.saved.memory().id.revision,
            consumer: self.consumer.clone(), purpose: purpose.clone(), expires_at_unix_seconds: expires,
        }, /*expected_revision*/ 0).await?;
        let replay = self.saved.admit_replay(&self.store, &self.consumer, granted.policy_id(), &purpose).await?;
        let profile = NativeCellReplayProfileV1::new(self.consumer.clone(), scope.into(),
            digest("fixture:q24-capture"), digest("fixture:q24-declared-teacher"),
            TrajectoryActionMapV1 { source_schema_digest: native_cell_observation_schema_v1(),
                label_to_action: BTreeMap::from([("left".into(), id("left")), ("right".into(), id("right"))]) })?;
        Ok((replay, granted, profile))
    }

    pub async fn shutdown(self) {
        self.store.close().await;
        self.host.shutdown().await;
        self.issuer.abort();
        let _ = self.issuer.await;
    }
}

pub fn seconds() -> TestResult<i64> { Ok(i64::try_from(milliseconds()? / 1000)?) }
