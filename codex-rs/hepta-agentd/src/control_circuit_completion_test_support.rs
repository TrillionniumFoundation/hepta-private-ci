//! Preserve the original delayed-Circuit fixture on the current supervised
//! control handler. The delay is private to this test server and is applied
//! only before the installed Circuit ObjectiveStart response is polled.

use std::future::Future;

use super::*;

tokio::task_local! {
    static ORIGINAL_CIRCUIT_RESPONSE_DELAY: Option<Duration>;
}

pub(super) async fn with_original_circuit_delay<F: Future>(
    delay: Option<Duration>,
    response: F,
) -> F::Output {
    ORIGINAL_CIRCUIT_RESPONSE_DELAY.scope(delay, response).await
}

pub(super) async fn delay_original_circuit_response() {
    if let Ok(Some(delay)) = ORIGINAL_CIRCUIT_RESPONSE_DELAY.try_with(|delay| *delay) {
        tokio::time::sleep(delay).await;
    }
}

impl AgentdControlServer {
    pub(crate) async fn run_delayed_original_circuit_for_test(mut self) -> Result<(), AgentdError> {
        self.original_circuit_response_delay =
            Some(IO_TIMEOUT + Duration::from_millis(/* millis */ 100));
        self.run().await
    }
}
