use super::*;
use crate::daemon_protocol::SUPERVISORD_CONTROL_SCHEMA_VERSION;
use crate::daemon_protocol::SupervisordMethod;
use crate::daemon_protocol::SupervisordRequest;
use crate::daemon_roster_codec::test_support::epoch;
use crate::daemon_roster_codec::test_support::statuses;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn response(payload: SupervisordPayload, request_id: u64) -> SupervisordResponse {
    SupervisordResponse {
        schema_version: SUPERVISORD_CONTROL_SCHEMA_VERSION,
        request_id,
        payload,
    }
}

#[test]
fn legacy_roster_request_and_small_response_bytes_are_unchanged() -> TestResult {
    let request = SupervisordRequest::new(
        /*request_id*/ 9,
        SupervisordMethod::Roster { limit: 1 },
    );
    assert_eq!(
        serde_json::to_string(&request)?,
        r#"{"schema_version":2,"request_id":9,"method":{"type":"roster","limit":1}}"#
    );
    let empty = response(
        SupervisordPayload::Roster { agents: Vec::new() },
        /*request_id*/ 9,
    );
    assert_eq!(encode_response(&empty)?,
        b"{\"schema_version\":2,\"request_id\":9,\"payload\":{\"type\":\"roster\",\"agents\":[]}}\n");
    let small = response(
        SupervisordPayload::Roster {
            agents: statuses(/*count*/ 1)?,
        },
        /*request_id*/ 10,
    );
    let mut previous_encoding = serde_json::to_vec(&small)?;
    previous_encoding.push(b'\n');
    assert_eq!(encode_response(&small)?, previous_encoding);
    Ok(())
}

#[test]
fn ordinary_256_roster_pages_preserve_every_item_and_the_real_frame_bound() -> TestResult {
    let original = statuses(/*count*/ 256)?;
    let legacy = response(
        SupervisordPayload::Roster {
            agents: original.clone(),
        },
        /*request_id*/ 10,
    );
    let wire = encode_response(&legacy)?;
    let decoded: SupervisordResponse = serde_json::from_slice(&wire)?;
    assert!(
        matches!(decoded.payload, SupervisordPayload::Error { code, .. }
        if code == "roster_requires_pagination")
    );
    let mut cursor = None;
    let mut collected = Vec::new();
    let mut pages = 0;
    let mut received = wire.len();
    loop {
        pages += 1;
        assert!(pages <= crate::daemon_protocol::MAX_SUPERVISORD_ROSTER_PAGE_REQUESTS);
        let payload = page_from_statuses(
            &epoch()?,
            /*limit*/ 256,
            cursor.as_ref(),
            original.clone(),
        )?;
        let expected = payload.clone();
        let wire = encode_response(&response(payload, 10 + pages as u64))?;
        assert!(wire.len() as u64 <= MAX_SUPERVISORD_CONTROL_FRAME_BYTES);
        assert!(wire.ends_with(b"\n"));
        received += wire.len();
        assert!(received <= crate::daemon_protocol::MAX_SUPERVISORD_ROSTER_BYTES);
        let decoded: SupervisordResponse = serde_json::from_slice(&wire)?;
        let SupervisordPayload::RosterPage {
            snapshot,
            agents,
            next_cursor,
        } = decoded.payload
        else {
            return Err(std::io::Error::other("ordinary page was not a roster page").into());
        };
        assert!(!agents.is_empty());
        if let SupervisordPayload::RosterPage {
            snapshot: identity, ..
        } = expected
        {
            assert_eq!(snapshot, identity);
        }
        collected.extend(agents);
        cursor = next_cursor;
        if cursor.is_none() {
            break;
        }
    }
    assert!(pages > 1);
    assert_eq!(collected, original);
    Ok(())
}

#[test]
fn stable_snapshot_can_continue_but_a_real_status_change_cannot() -> TestResult {
    let original = statuses(/*count*/ 5)?;
    let payload = page_from_statuses(
        &epoch()?,
        /*limit*/ 5,
        /*cursor*/ None,
        original.clone(),
    )?;
    let wire = encode_with_limit(
        &response(payload, /*request_id*/ 1),
        /*frame_limit*/ 2_500,
    )?;
    let page: SupervisordResponse = serde_json::from_slice(&wire)?;
    let SupervisordPayload::RosterPage {
        next_cursor: Some(cursor),
        ..
    } = page.payload
    else {
        return Err(std::io::Error::other("fixture expected a continuation").into());
    };
    assert!(matches!(
        page_from_statuses(&epoch()?, /*limit*/ 5, Some(&cursor), original.clone())?,
        SupervisordPayload::RosterPage { .. }
    ));
    let mut changed = original;
    changed[4].lifecycle_generation = 2;
    changed[4].control_fence.lifecycle_generation = 2;
    let result = page_from_statuses(&epoch()?, /*limit*/ 5, Some(&cursor), changed)?;
    assert!(matches!(result, SupervisordPayload::Error { code, .. } if code == "roster_changed"));
    Ok(())
}

#[test]
fn one_item_that_cannot_fit_has_a_bounded_explicit_error() -> TestResult {
    let payload = page_from_statuses(
        &epoch()?,
        /*limit*/ 1,
        /*cursor*/ None,
        statuses(/*count*/ 1)?,
    )?;
    let wire = encode_with_limit(
        &response(payload, /*request_id*/ 1),
        /*frame_limit*/ 512,
    )?;
    assert!(wire.len() <= 512);
    let decoded: SupervisordResponse = serde_json::from_slice(&wire)?;
    assert!(
        matches!(decoded.payload, SupervisordPayload::Error { code, .. }
        if code == "roster_item_too_large")
    );
    Ok(())
}
