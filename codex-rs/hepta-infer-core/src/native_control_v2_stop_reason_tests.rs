//! Authorized stop metadata is content, while old replay remains unchanged.

use super::*;
use pretty_assertions::assert_eq;

const PROVIDER_REASON: &str = "private-provider-reason-sentinel-not-for-the-journal";
const WITHHELD_REASON: &str = "native execution stop reason withheld by output policy";

#[test]
fn authorized_stop_reason_uses_fixed_classification_and_retries_do_not_append() {
    for storage in [
        OutputStorageMode::DigestOnly,
        OutputStorageMode::ExternalEncrypted,
    ] {
        for text in ["", "private-output-body"] {
            let paths = TestPaths::new("protected-stop-reason");
            let fixture = authority_with_output_policy("request-1", storage, NOW + 1_000);
            let mut control =
                DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
            start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
            let mut raw = terminal_output("thread-1", "turn-1", text);
            raw.stop_reason = Some(PROVIDER_REASON.to_string());
            let protected = if !text.is_empty() && storage == OutputStorageMode::ExternalEncrypted {
                Some(
                    ProtectedOutput::external_encrypted(
                        NOW,
                        fixture.plan.output_policy(),
                        text.as_bytes(),
                        "vault-output/ciphertext-1".to_string(),
                        "a".repeat(64),
                    )
                    .unwrap(),
                )
            } else {
                None
            };
            let settled = control
                .settle_native_authorized(
                    "request-1",
                    &fixture.plan,
                    NOW,
                    raw.clone(),
                    protected.clone(),
                )
                .unwrap();
            let mut expected = raw.clone();
            expected.stop_reason = Some(WITHHELD_REASON.to_string());
            expected.output = settled
                .protected_output
                .as_ref()
                .map(|value| value.journal_marker().unwrap())
                .unwrap_or_default();
            assert_eq!(settled.observation, Some(expected));
            assert_eq!(settled.state, NativeReservationState::Released);
            assert!(!settled.observation.as_ref().unwrap().succeeded());
            assert_eq!(settled.protected_output.is_some(), !text.is_empty());
            let bytes = owned_bytes(&mut control.file).unwrap();
            let encoded = serde_json::to_string(&settled).unwrap();
            assert!(!encoded.contains(PROVIDER_REASON));
            assert!(!String::from_utf8_lossy(&bytes).contains(PROVIDER_REASON));
            let mut recovered = raw.clone();
            recovered.stop_reason = Some(format!(
                "{PROVIDER_REASON}; {}",
                settled
                    .observation
                    .as_ref()
                    .unwrap()
                    .stop_reason
                    .as_ref()
                    .unwrap(),
            ));
            for repeated in [raw, recovered] {
                assert_eq!(
                    control
                        .settle_native_authorized(
                            "request-1",
                            &fixture.plan,
                            NOW,
                            repeated,
                            protected.clone(),
                        )
                        .unwrap(),
                    settled,
                );
                assert_eq!(owned_bytes(&mut control.file).unwrap(), bytes);
            }
            drop(control);
            let mut reopened =
                DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
            assert_eq!(reopened.native_record("request-1"), Some(&settled));
            assert_eq!(owned_bytes(&mut reopened.file).unwrap(), bytes);
        }
    }
}

#[test]
fn authorized_empty_reason_remains_some_and_absent_reason_remains_none() {
    for reason in [None, Some(String::new())] {
        let paths = TestPaths::new("stop-reason-presence");
        let fixture = authority_fixture("request-1");
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
        let mut raw = terminal_output("thread-1", "turn-1", "");
        raw.stop_reason = reason.clone();
        let settled = control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                NOW,
                raw.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        let mut expected = raw;
        expected.stop_reason = reason.as_ref().map(|_| WITHHELD_REASON.to_string());
        assert_eq!(settled.observation, Some(expected));
        assert_eq!(
            settled.observation.as_ref().unwrap().succeeded(),
            reason.is_none()
        );
        assert!(settled.protected_output.is_none());
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&settled));
    }
}

#[test]
fn authorized_raw_reason_byte_limit_and_expired_classification_are_preserved() {
    for now in [NOW, NOW + 1_000] {
        let paths = TestPaths::new("stop-reason-byte-limit");
        let fixture = authority_fixture("request-1");
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
        let original = control.native_record("request-1").unwrap().clone();
        let original_bytes = owned_bytes(&mut control.file).unwrap();
        for oversized in ["x".repeat(4097), "é".repeat(2049)] {
            let mut raw = terminal_output("thread-1", "turn-1", "");
            raw.stop_reason = Some(oversized);
            assert_eq!(
                control.settle_native_authorized(
                    "request-1",
                    &fixture.plan,
                    now,
                    raw,
                    /*protected_output*/ None,
                ),
                Err(Error::CapacityExceeded),
            );
            assert_eq!(control.native_record("request-1"), Some(&original));
            assert_eq!(owned_bytes(&mut control.file).unwrap(), original_bytes);
        }
        let at_limit = "é".repeat(2048);
        assert_eq!(at_limit.len(), 4096);
        let mut raw = terminal_output("thread-1", "turn-1", "");
        raw.stop_reason = Some(at_limit.clone());
        let settled = control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                now,
                raw.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        let mut expected = raw;
        if now == NOW {
            expected.stop_reason = Some(WITHHELD_REASON.to_string());
        } else {
            expected.boundary_status = NativeBoundaryStatus::Quarantined;
            expected.stop_reason = Some(
                "output data policy expired; execution facts retained without output authority"
                    .to_string(),
            );
        }
        assert_eq!(settled.observation, Some(expected));
        assert!(!settled.observation.as_ref().unwrap().succeeded());
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&settled));
    }
}

#[test]
fn direct_stop_reason_and_existing_journal_replay_remain_unchanged() {
    let paths = TestPaths::new("direct-stop-reason-replay");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control
        .dispatch_native("request-1", dispatch("thread-1"))
        .unwrap();
    control
        .native_started("request-1", "turn-1".to_string())
        .unwrap();
    let mut observed = terminal_output("thread-1", "turn-1", "");
    observed.stop_reason = Some(PROVIDER_REASON.to_string());
    let settled = control
        .settle_native("request-1", observed.clone())
        .unwrap();
    assert_eq!(settled.observation, Some(observed.clone()));
    let bytes = owned_bytes(&mut control.file).unwrap();
    assert!(String::from_utf8_lossy(&bytes).contains(PROVIDER_REASON));
    drop(control);
    let mut reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&settled));
    assert_eq!(
        reopened.settle_native("request-1", observed).unwrap(),
        settled
    );
    assert_eq!(owned_bytes(&mut reopened.file).unwrap(), bytes);
}
