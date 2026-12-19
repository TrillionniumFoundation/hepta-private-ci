use super::*;
use pretty_assertions::assert_eq;

#[test]
fn preparation_budget_is_capped_by_the_original_deadline() {
    assert_eq!(
        remaining_preparation_budget(
            /*now_ms*/ 100, /*original_deadline_ms*/ 105,
            /*requested_micros*/ 70_000_000
        )
        .unwrap(),
        5_000
    );
    assert_eq!(
        remaining_preparation_budget(
            /*now_ms*/ 100, /*original_deadline_ms*/ 1_000,
            /*requested_micros*/ 2_000
        )
        .unwrap(),
        2_000
    );
    for original_deadline in [99, 100] {
        assert!(matches!(
            remaining_preparation_budget(
                /*now_ms*/ 100,
                original_deadline,
                /*requested_micros*/ 70_000_000
            ),
            Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::InvalidDeadline
            ))
        ));
    }
}
