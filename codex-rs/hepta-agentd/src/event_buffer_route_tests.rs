use pretty_assertions::assert_eq;

use super::fixture;
use crate::AgentdMethod;
use crate::AgentdPayload;

#[tokio::test]
async fn events_control_route_returns_the_original_complete_batch() -> anyhow::Result<()> {
    let (_temp, _registry, state) = fixture()?;
    for (after_cursor, limit) in [(0, 1), (0, 256), (1, 2), (99, 256), (u64::MAX, 1)] {
        let expected = state
            .events
            .lock()
            .map_err(super::super::poisoned_state)?
            .batch(after_cursor, usize::from(limit));
        let response = state
            .response(
                /*request_id*/ 17,
                /*spawn_generation*/ 1,
                AgentdMethod::Events {
                    after_cursor,
                    limit,
                },
            )
            .await?;
        assert_eq!(
            serde_json::to_value(response.payload)?,
            serde_json::to_value(AgentdPayload::Events(expected))?
        );
    }
    for limit in [0, 257] {
        let response = state
            .response(
                /*request_id*/ 18,
                /*spawn_generation*/ 1,
                AgentdMethod::Events {
                    after_cursor: 0,
                    limit,
                },
            )
            .await?;
        assert_eq!(
            serde_json::to_value(response.payload)?,
            serde_json::to_value(AgentdPayload::Error {
                code: "invalid_limit".to_string(),
                message: "event limit must be between 1 and 256".to_string(),
            })?
        );
    }
    Ok(())
}
