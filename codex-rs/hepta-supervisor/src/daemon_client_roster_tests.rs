use super::*;
use crate::daemon_roster_codec::test_support::epoch;
use crate::daemon_roster_codec::test_support::statuses;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn identity(
    agents: &[SupervisordAgentStatus],
    limit: u16,
) -> TestResult<SupervisordRosterSnapshot> {
    crate::daemon_roster_codec::snapshot(&epoch()?, limit, agents)?
        .ok_or_else(|| std::io::Error::other("fixture snapshot too large").into())
}

#[test]
fn complete_pages_validate_the_snapshot_digest_and_order() -> TestResult {
    let original = statuses(/*count*/ 2)?;
    let snapshot = identity(&original, /*limit*/ 2)?;
    let cursor = SupervisordRosterCursor {
        snapshot: snapshot.clone(),
        after_agent_id: original[0].agent_id.clone(),
    };
    let mut assembly = Assembly::new(/*limit*/ 2);
    assert_eq!(
        assembly.append(
            snapshot.clone(),
            original[..1].to_vec(),
            Some(cursor.clone())
        )?,
        Some(cursor)
    );
    assert_eq!(
        assembly.append(snapshot, original[1..].to_vec(), /*next_cursor*/ None)?,
        None
    );
    assert_eq!(assembly.finish()?, original);
    Ok(())
}

#[test]
fn duplicate_or_incomplete_pages_never_yield_a_partial_roster() -> TestResult {
    let original = statuses(/*count*/ 2)?;
    let snapshot = identity(&original, /*limit*/ 2)?;
    let cursor = SupervisordRosterCursor {
        snapshot: snapshot.clone(),
        after_agent_id: original[0].agent_id.clone(),
    };
    let mut assembly = Assembly::new(/*limit*/ 2);
    assembly.append(snapshot.clone(), original[..1].to_vec(), Some(cursor))?;
    assert!(
        assembly
            .append(
                snapshot.clone(),
                original[..1].to_vec(),
                /*next_cursor*/ None
            )
            .is_err()
    );
    let mut fresh = Assembly::new(/*limit*/ 2);
    assert!(
        fresh
            .append(snapshot, original[..1].to_vec(), /*next_cursor*/ None)
            .is_err()
    );
    Ok(())
}

#[test]
fn changed_payload_and_nonadvancing_cursor_are_rejected() -> TestResult {
    let original = statuses(/*count*/ 2)?;
    let snapshot = identity(&original, /*limit*/ 2)?;
    let cursor = SupervisordRosterCursor {
        snapshot: snapshot.clone(),
        after_agent_id: original[1].agent_id.clone(),
    };
    assert!(
        Assembly::new(/*limit*/ 2)
            .append(snapshot.clone(), original[..1].to_vec(), Some(cursor),)
            .is_err()
    );
    let mut changed = original;
    changed[1].lifecycle_generation = 2;
    changed[1].control_fence.lifecycle_generation = 2;
    let mut assembly = Assembly::new(/*limit*/ 2);
    assembly.append(snapshot, changed, /*next_cursor*/ None)?;
    assert!(assembly.finish().is_err());
    Ok(())
}

#[test]
fn received_byte_accounting_admits_only_the_original_aggregate_bound() -> TestResult {
    assert_eq!(
        checked_total(MAX_SUPERVISORD_ROSTER_BYTES - 1, /*frame*/ 1)?,
        MAX_SUPERVISORD_ROSTER_BYTES
    );
    assert!(checked_total(MAX_SUPERVISORD_ROSTER_BYTES, /*frame*/ 1).is_err());
    assert!(checked_total(usize::MAX, /*frame*/ 1).is_err());
    Ok(())
}

#[cfg(unix)]
mod socket {
    use super::*;
    use crate::daemon_protocol::SUPERVISORD_CONTROL_SCHEMA_VERSION;
    use crate::daemon_protocol::SupervisordRequest;
    use crate::daemon_protocol::SupervisordResponse;
    use pretty_assertions::assert_eq;
    use std::time::Duration;
    use tokio::io::AsyncBufReadExt;
    use tokio::io::AsyncWriteExt;
    use tokio::io::BufReader;
    use tokio::net::UnixListener;

    async fn serve(
        listener: UnixListener,
        original: Vec<SupervisordAgentStatus>,
        delay: Duration,
        change_after_first: bool,
        page_cap: usize,
    ) -> Result<usize, std::io::Error> {
        let limit = u16::try_from(original.len()).map_err(std::io::Error::other)?;
        let snapshot =
            identity(&original, limit).map_err(|error| std::io::Error::other(error.to_string()))?;
        let mut calls = 0;
        for page in 0..=page_cap {
            let connection = tokio::time::timeout(Duration::from_secs(2), listener.accept()).await;
            let (stream, _) = match connection {
                Ok(result) => result?,
                Err(_) => break,
            };
            calls += 1;
            let (reader, mut writer) = stream.into_split();
            let mut bytes = Vec::new();
            BufReader::new(reader).read_until(b'\n', &mut bytes).await?;
            let request: SupervisordRequest = serde_json::from_slice(&bytes)?;
            request
                .validate()
                .map_err(|_| std::io::Error::other("invalid fixture request"))?;
            let payload = if page == 0 {
                assert!(
                    matches!(request.method, SupervisordMethod::Roster { limit: actual } if actual == limit)
                );
                SupervisordPayload::Error {
                    code: "roster_requires_pagination".to_string(),
                    message: "roster requires bounded snapshot pages".to_string(),
                    actual: None,
                }
            } else {
                let SupervisordMethod::RosterPage {
                    limit: actual,
                    cursor,
                } = request.method
                else {
                    return Err(std::io::Error::other("fixture expected roster page"));
                };
                assert_eq!(actual, limit);
                if page == 1 {
                    assert_eq!(cursor, None);
                } else {
                    assert_eq!(
                        cursor,
                        Some(SupervisordRosterCursor {
                            snapshot: snapshot.clone(),
                            after_agent_id: original[page - 2].agent_id.clone(),
                        })
                    );
                }
                if change_after_first && page == 2 {
                    SupervisordPayload::Error {
                        code: "roster_changed".to_string(),
                        message: "roster changed during the bounded read".to_string(),
                        actual: None,
                    }
                } else {
                    let status = original[page - 1].clone();
                    let next_cursor = (page < original.len()).then(|| SupervisordRosterCursor {
                        snapshot: snapshot.clone(),
                        after_agent_id: status.agent_id.clone(),
                    });
                    SupervisordPayload::RosterPage {
                        snapshot: snapshot.clone(),
                        agents: vec![status],
                        next_cursor,
                    }
                }
            };
            tokio::time::sleep(delay).await;
            let mut encoded = serde_json::to_vec(&SupervisordResponse {
                schema_version: SUPERVISORD_CONTROL_SCHEMA_VERSION,
                request_id: request.request_id,
                payload,
            })?;
            encoded.push(b'\n');
            if writer.write_all(&encoded).await.is_err() {
                break;
            }
            if change_after_first && page == 2 {
                break;
            }
        }
        Ok(calls)
    }

    #[tokio::test]
    async fn normal_socket_read_assembles_one_complete_snapshot() -> TestResult {
        let temporary = tempfile::tempdir()?;
        let socket_path = temporary.path().join("roster.sock");
        let listener = UnixListener::bind(&socket_path)?;
        let original = statuses(/*count*/ 2)?;
        let server = tokio::spawn(serve(
            listener,
            original.clone(),
            Duration::ZERO,
            /*change_after_first*/ false,
            /*page_cap*/ 2,
        ));
        let client = SupervisordClient::new(socket_path)?;
        assert_eq!(client.roster(/*limit*/ 2).await?, original);
        assert_eq!(server.await??, 3);
        Ok(())
    }

    #[tokio::test]
    async fn page_reads_share_one_absolute_deadline() -> TestResult {
        let temporary = tempfile::tempdir()?;
        let socket_path = temporary.path().join("roster.sock");
        let listener = UnixListener::bind(&socket_path)?;
        let server = tokio::spawn(serve(
            listener,
            statuses(/*count*/ 2)?,
            Duration::from_millis(150),
            /*change_after_first*/ false,
            /*page_cap*/ 2,
        ));
        let mut client = SupervisordClient::new(socket_path)?;
        client.timeout = Duration::from_millis(250);
        let error = client
            .roster(/*limit*/ 2)
            .await
            .err()
            .ok_or_else(|| std::io::Error::other("shared deadline did not expire"))?;
        assert!(error.to_string().contains("timed out"));
        assert_eq!(server.await??, 2);
        Ok(())
    }

    #[tokio::test]
    async fn changed_snapshot_is_returned_once_without_retry_or_partial_success() -> TestResult {
        let temporary = tempfile::tempdir()?;
        let socket_path = temporary.path().join("roster.sock");
        let listener = UnixListener::bind(&socket_path)?;
        let server = tokio::spawn(serve(
            listener,
            statuses(/*count*/ 2)?,
            Duration::ZERO,
            /*change_after_first*/ true,
            /*page_cap*/ 2,
        ));
        let client = SupervisordClient::new(socket_path)?;
        let error = client
            .roster(/*limit*/ 2)
            .await
            .err()
            .ok_or_else(|| std::io::Error::other("changed snapshot unexpectedly succeeded"))?;
        assert!(error.to_string().contains("roster_changed"));
        assert_eq!(server.await??, 3);
        Ok(())
    }

    #[tokio::test]
    async fn logical_read_stops_after_sixteen_page_requests() -> TestResult {
        let temporary = tempfile::tempdir()?;
        let socket_path = temporary.path().join("roster.sock");
        let listener = UnixListener::bind(&socket_path)?;
        let server = tokio::spawn(serve(
            listener,
            statuses(/*count*/ 18)?,
            Duration::ZERO,
            /*change_after_first*/ false,
            /*page_cap*/ 16,
        ));
        let client = SupervisordClient::new(socket_path)?;
        let error = client
            .roster(/*limit*/ 18)
            .await
            .err()
            .ok_or_else(|| std::io::Error::other("page request bound was not enforced"))?;
        assert!(error.to_string().contains("page request count"));
        assert_eq!(server.await??, 17);
        Ok(())
    }
}
