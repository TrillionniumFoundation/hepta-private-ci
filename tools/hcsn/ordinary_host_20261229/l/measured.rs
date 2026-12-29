
#[test]
#[ignore = "only the bounded sub-process invoked by the actor test"]
fn int02_kernel_child() {
    let input = std::env::var("INT02_INPUT").expect("one bounded word");
    let mode = std::env::var("INT02_READOUT").expect("readout");
    let index = match mode.as_str() { "normal" => 0, "swapped" => 1, _ => panic!("readout") };
    let actual = int02_model(input.as_bytes()).expect("valid word");
    println!("INT02_OUTPUT={}", ["EVEN", "ODD"][actual ^ index]);
}

fn int02_run_child(word: u8, inverted: bool) -> String {
    let result = std::process::Command::new(std::env::current_exe().expect("test executable"))
        .args(["--ignored", "--exact", "--test-threads=1", "--nocapture",
            "intuition_policy::shared_terminal_runtime_tests::capture::int02_kernel_child"])
        .env_clear()
        .env("INT02_INPUT", format!("{word:08b}"))
        .env("INT02_READOUT", if inverted { "swapped" } else { "normal" })
        .output().expect("run bounded CPU kernel");
    assert!(result.status.success());
    let text = String::from_utf8(result.stdout).expect("typed output");
    assert!(text.contains("1 passed; 0 failed;"));
    assert_eq!(text.matches("INT02_OUTPUT=").count(), 1);
    let value = text.split_once("INT02_OUTPUT=").expect("marker").1.lines().next().expect("line");
    assert!(matches!(value, "EVEN" | "ODD"));
    value.to_string()
}

#[tokio::test]
async fn int02_measured_commit() {
    use codex_hepta_types::Digest32;
    use codex_hepta_learning_ledger::{AppendDisposition, AuthenticatedOutcomeTerminality};
    for word in [166u8, 167] {
        for inverted in [false, true] {
            let mut capture = measured_support::Capture::new(word, inverted).await;
            let task = capture.fixture.start();
            let prepared = capture.prepare().await;
            let binding = prepared.binding();
            let expected = if word.count_ones() % 2 == 0 { b"EVEN".as_slice() } else { b"ODD".as_slice() };
            let correct = binding.observation.output_digest == Digest32::of_bytes(expected);
            assert_eq!(correct, !inverted);
            let input = Digest32::of_parts(&[b"int02.fixture.input", &[word]]);
            assert_eq!(binding.decision_support_digest, input);
            assert_eq!(binding.observation.native_payload_digest, input);
            let signed = capture.signed(binding, correct, capture.fixture.signing.now + 30_000);
            let wire = crate::NativeTerminalSignedOutcomeWireV1::from_signed(&signed);
            let packet = serde_json::to_vec(&wire).expect("encode");
            let back: crate::NativeTerminalSignedOutcomeWireV1 = serde_json::from_slice(&packet).expect("decode");
            let verified_shape = back.into_signed().expect("shape");
            assert_eq!(verified_shape, signed);
            let before = capture.records();
            assert_eq!(before.len(), 1);
            let mut unrelated = signed.clone();
            unrelated.relation_evidence = signed.outcome_evidence.clone();
            let bad = capture.fixture.handle.call(Request::CommitNativeTerminal {
                prepared: prepared.clone(),
                signed: Box::new(unrelated),
            }).await;
            assert!(matches!(bad, Err(Error::CaptureRefused(_))));
            assert_eq!(capture.records(), before);
            let mut altered = signed.clone();
            altered.outcome.value = Some(if correct { FixedQ32::ZERO } else { FixedQ32::ONE });
            let bad = capture.fixture.handle.call(Request::CommitNativeTerminal {
                prepared: prepared.clone(), signed: Box::new(altered),
            }).await;
            assert!(matches!(bad, Err(Error::CaptureRefused(_))));
            assert_eq!(capture.records(), before);
            let Reply::Append(receipt) = capture.fixture.handle.call(Request::CommitNativeTerminal {
                prepared: prepared.clone(), signed: Box::new(verified_shape),
            }).await.expect("fresh outcome") else { panic!("wrong reply"); };
            assert_eq!(receipt.disposition, AppendDisposition::Appended);
            let records = capture.records();
            assert_eq!(records.len(), 2);
            let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else { panic!("outcome"); };
            assert_eq!(receipt.event_digest, records[1].event_digest);
            assert_eq!(outcome.terminality, AuthenticatedOutcomeTerminality::Terminal);
            assert_eq!(outcome.value, Some(if correct { FixedQ32::ONE } else { FixedQ32::ZERO }));
            assert_eq!(outcome.support_digest, binding.outcome_support_digest().expect("typed"));
            let Reply::HistoricalAppend(Some(history)) = capture.fixture.handle.call(Request::HistoricalOutcome {
                predecessor: prepared.expected_predecessor(),
                outcome: Box::new(signed.outcome),
                evidence: Box::new(signed.outcome_evidence),
            }).await.expect("historical") else { panic!("no history"); };
            assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(history.append.event_digest, receipt.event_digest);
            assert_eq!(history.ledger_binding_digest, prepared.ledger_binding_digest());
            assert_eq!(capture.records(), records);
            capture.fixture.cancellation.cancel();
            task.await.expect("join").expect("shutdown");
        }
    }
}
