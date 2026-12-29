// Illustrative two-state integer transition table, evaluated on actual local POST data.
// The observer computes the reference by counting bits independently.
const TASK: &str = "PARITY8 10100110";
const WORD: u8 = 0b1010_0110;

fn model(word: &[u8]) -> Option<usize> {
    if word.len() != 8 { return None; }
    let matrices = [
        [[1u8, 0], [0, 1]],
        [[0u8, 1], [1, 0]],
    ];
    let mut state = [1u8, 0];
    for symbol in word {
        let index = match *symbol { b'0' => 0, b'1' => 1, _ => return None };
        let w = matrices[index];
        state = [
            w[0][0] * state[0] + w[0][1] * state[1],
            w[1][0] * state[0] + w[1][1] * state[1],
        ];
    }
    Some(usize::from(state[1]))
}

fn select_input(req: &wiremock::Request) -> Option<usize> {
    if req.body.len() > 2 * 1024 * 1024 || req.headers.get("content-encoding").is_some() {
        return None;
    }
    let json: serde_json::Value = serde_json::from_slice(&req.body).ok()?;
    let mut selected = None;
    for item in json.get("input")?.as_array()? {
        if item.get("role").and_then(|v| v.as_str()) != Some("user") { continue; }
        for block in item.get("content")?.as_array()? {
            let Some(text) = block.get("text").and_then(|v| v.as_str()) else { continue; };
            if !text.starts_with("PARITY8 ") { continue; }
            if text != TASK || selected.is_some() { return None; }
            selected = Some(model(text.strip_prefix("PARITY8 ")?.as_bytes())?);
        }
    }
    selected
}

struct LocalResponse {
    calls: Arc<std::sync::atomic::AtomicUsize>,
    complement: bool,
}

impl wiremock::Respond for LocalResponse {
    fn respond(&self, req: &wiremock::Request) -> wiremock::ResponseTemplate {
        let Some(bit) = select_input(req) else {
            return wiremock::ResponseTemplate::new(422);
        };
        self.calls.fetch_add(1, Ordering::SeqCst);
        let label = if self.complement { "counterfactual" } else { "baseline" };
        let answer = ["EVEN", "ODD"][bit ^ usize::from(self.complement)];
        responses::sse_response(responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta(answer),
            responses::ev_assistant_message(label, answer),
            responses::ev_completed(label),
        ]))
    }
}

#[test]
fn int02_all_words_and_malformed_input() {
    for word in 0u16..=255 {
        let bits = format!("{word:08b}");
        assert_eq!(model(bits.as_bytes()), Some((word.count_ones() & 1) as usize));
    }
    assert_eq!(model(b"0111010"), None);
    assert_eq!(model(b"10001010x"), None);
    assert_eq!(model(b"0111010x"), None);
}

#[tokio::test(flavor="current_thread")]
async fn int02_local_two_observations() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(paired()).await
}

async fn paired() -> TestResult<()> {
    use codex_hepta_agentd::{NativeAppendDispositionV1, NativeObserverTerminalityV1};
    use codex_hepta_types::FixedQ32;
    use wiremock::Mock;
    use wiremock::matchers::{method, path_regex};
    let server = responses::start_mock_server().await;
    assert!(server.uri().starts_with("http://127.0.0.1:"));
    let mut host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("paired.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    for index in 0usize..2 {
        let flip = index == 1;
        if flip { host.admit_next().await?; }
        let calls = Arc::new(std::sync::atomic::AtomicUsize::new(0));
        Mock::given(method("POST"))
            .and(path_regex(".*/responses$"))
            .respond_with(LocalResponse { calls: Arc::clone(&calls), complement: flip })
            .up_to_n_times(1)
            .mount(&server).await;
        let mut request = host.request();
        request.prompt = TASK.to_owned();
        let request_id = request.admission.request_id.clone();
        let episode = host.original.decision.episode_id.clone();
        let observer = observer::Observer::new(Arc::clone(&host.signing),
            observer::ObserverMode::Parity { episode: episode.clone(), word: WORD });
        let endpoint = endpoint::Endpoint::start(
            &host.root.path().join(format!("pair-{index}")),
            Arc::clone(&observer),
            endpoint::ReplyMode::Immediate,
        ).await?;
        let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
        let learning = NativeDurableTerminalLearningV1::new(
            host.handle.clone(), host.policy.clone(), host.original.clone(),
            client, Duration::from_secs(5),
        )?;
        let (result, trace) = host.driver.run_intelligence_with_durable_learning_detailed(
            &mut control, request, Some(&learning), &CancellationToken::new(),
        ).await?;
        assert!(result.output.succeeded());
        assert_eq!(result.output.output, if flip { "ODD" } else { "EVEN" });
        assert_eq!(trace.stage(), NativeAppendStageV1::AcknowledgedAfterChecks);
        assert_eq!(trace.disposition(), Some(NativeAppendDispositionV1::Appended));
        let join = trace.observation().ok_or("absent fresh observation")?;
        assert_eq!(join.terminality, NativeObserverTerminalityV1::Terminal);
        assert_eq!(join.run_id, episode);
        assert_eq!(join.decision_record_id, host.original.decision.record_id);
        assert!(join.correction_predecessor.is_none());
        let NativeDurableCaptureV1::KnownCommit { attempt_id, recovery } = result.capture else {
            return Err("known commit missing".into());
        };
        let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append) = *recovery else {
            return Err("witness not acknowledged".into());
        };
        let saved = control.native_capture_record(&request_id)?.ok_or("journal missing")?.clone();
        assert_eq!(join.attempt_id, attempt_id);
        assert_eq!(saved.request.attempt_id, attempt_id);
        assert!(saved.response.is_some());
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        assert!(observer.signed.load(Ordering::SeqCst));
        let before = host.records().await?;
        assert_eq!(before.len(), 2 * (index + 1));
        let last = before.last().ok_or("ledger empty")?;
        assert_eq!(append.event_digest, last.event_digest);
        let LedgerEvent::AuthenticatedOutcomeV2(value) = &last.event else {
            return Err("wrong ledger event".into());
        };
        assert_eq!(value.record_id, join.outcome_record_id);
        assert_eq!(value.outcome_id, join.outcome_id);
        assert_eq!(value.support_digest, join.outcome_support_digest);
        assert_eq!(value.value, Some(if flip { FixedQ32::ZERO } else { FixedQ32::ONE }));
        let mut mismatched: NativeObserverPayloadV1 = serde_json::from_str(&saved.request.request_json)?;
        mismatched.output.output.push('!');
        assert!(mismatched.binding().is_err());
        let wrong = NativeDurableTerminalLearningV1::new(
            host.handle.clone(), host.policy.clone(), host.original.clone(),
            endpoint.client(owners::id("another-observer")?)?, Duration::from_secs(5),
        )?;
        let rejected = wrong.reconcile_capture(&mut control, &request_id, &CancellationToken::new()).await;
        assert!(matches!(rejected, NativeDurableCaptureV1::SignedIntentStored { .. }));
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
        assert_eq!(host.records().await?, before);
        endpoint.stop().await?;
        drop(control);
        child_read(&journal, &request_id, &saved)?;
        control = DurableInferenceControl::open(&journal, 8)?;
        assert_eq!(control.native_capture_record(&request_id)?, Some(&saved));
        let history = learning.reconcile_capture(&mut control, &request_id, &CancellationToken::new()).await;
        let NativeDurableCaptureV1::HistoricalOutcomeReceipt { recovery, .. } = history else {
            return Err("cold outcome not found".into());
        };
        let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(receipt) = *recovery else {
            return Err("cold receipt missing".into());
        };
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(receipt.append.event_digest, append.event_digest);
        assert_eq!(host.records().await?, before);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }
    host.shutdown().await;
    Ok(())
}
