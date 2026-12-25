use super::ElicitationPauseState;
use super::active_time_timeout;
use pretty_assertions::assert_eq;
use std::time::Duration;
use tokio::time;

#[tokio::test(start_paused = true)]
async fn active_time_timeout_preserves_budget_across_multiple_pauses() {
    let pause_state = ElicitationPauseState::new();
    let controller = pause_state.clone();
    tokio::spawn(async move {
        time::sleep(Duration::from_millis(/*millis*/ 20)).await;
        let first_pause = controller.enter();
        time::sleep(Duration::from_millis(/*millis*/ 75)).await;
        drop(first_pause);
        time::sleep(Duration::from_millis(/*millis*/ 20)).await;
        let second_pause = controller.enter();
        time::sleep(Duration::from_millis(/*millis*/ 75)).await;
        drop(second_pause);
    });

    let result = active_time_timeout(
        Duration::from_millis(/*millis*/ 50),
        pause_state.subscribe(),
        time::sleep(Duration::from_millis(/*millis*/ 205)),
    )
    .await;

    assert_eq!(Err(()), result);
}
