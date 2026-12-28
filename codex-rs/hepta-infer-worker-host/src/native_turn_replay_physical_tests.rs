//! Extension of the original real Agentd + source-built CLI + HTTP-SSE fixture.
use super::*;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

pub(super) async fn exercise_physical_replay(
    driver: &AppServerModelDriver,
    durable: &mut DurableInferenceControl,
    capture: &NativeTurnObservationOwnerV1,
    context_observation: &NativeObservedTurnV1,
    host_root: &std::path::Path,
) -> Result<()> {
    let fleet = HeptaFleetRoot::parse(host_root.canonicalize()?.join("fleet"))?;
    let layout = fleet.layout().agent(context_observation.owner());
    let store = CognitiveStore::open(&layout).await?;
    let owner = CognitiveAccess::agent_private(context_observation.owner().clone());
    let now = i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?;
    let Err(refusal) = context_observation
        .save_for_replay(&store, &owner, now)
        .await
    else {
        return Err("inference-authorized context has no inherited Replay grant".into());
    };
    assert!(
        refusal
            .to_string()
            .contains("without inherited context fields")
    );
    let context_request = context_observation
        .binding()
        .app_server_binding
        .as_ref()
        .ok_or("physical capture binding")?
        .client_user_message_id
        .as_str();
    let removed = capture
        .take(context_request)?
        .ok_or("physical cached context")?;
    assert_eq!(removed.digest(), context_observation.digest());

    const REQUEST: &str = "native-plain-replay-source";
    let output = driver
        .run(
            durable,
            NativeAdmission {
                request_id: REQUEST.into(),
                maximum_in_flight: 1,
            },
            "explicit owner-local plain-text replay fixture".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(output.succeeded());
    assert_eq!(
        output.output,
        "observed response without a correctness claim"
    );
    let observed = capture
        .get(REQUEST)?
        .ok_or("physical plain-text observation")?;
    let submitted: TurnStartParams = serde_json::from_slice(observed.request_payload())?;
    assert!(submitted.additional_context.is_none());
    assert_eq!(submitted.environments, Some(Vec::new()));
    assert_eq!(
        submitted.input,
        vec![UserInput::Text {
            text: "explicit owner-local plain-text replay fixture".into(),
            text_elements: Vec::new(),
        }]
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?,
        output
    );
    super::replay_tests::exercise_current_replay(&observed, &store).await?;
    assert_eq!(capture.capacity_refusals()?, 1);
    store.close().await;
    Ok(())
}
