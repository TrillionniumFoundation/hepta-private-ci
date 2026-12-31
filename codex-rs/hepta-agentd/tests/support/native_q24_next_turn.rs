//! A genuinely second original App Server turn, using the same configured
//! Native host/control and a separate stored Memory revision and Replay grant.
use core_test_support::responses;
use codex_hepta_infer_worker_host::native_app_server::{NativeAdmission, NativeRunOutput};
use tokio_util::sync::CancellationToken;
use crate::TestResult;
use super::{Live, seconds};

impl Live {
    pub async fn next_independent_turn(&mut self) -> TestResult<()> {
        let request_id = "native-q24.next-independent";
        assert!(self.control.native_record(request_id).is_none());
        let response = responses::mount_sse_once(&self.server, responses::sse(vec![
            responses::ev_response_created(request_id), responses::ev_message_item_added(request_id, ""),
            responses::ev_output_text_delta("right"), responses::ev_assistant_message(request_id, "right"),
            responses::ev_completed(request_id),
        ])).await;
        let output = self.host.driver.run(&mut self.control,
            NativeAdmission { request_id: request_id.into(), maximum_in_flight: 1 },
            "For this independent request return right.".into(),
            /*context_query*/ None, &CancellationToken::new()).await?;
        assert!(output.succeeded(), "{output:?}");
        std::assert_eq!(response.requests().len(), 1);
        std::assert_eq!(output.output, "right");
        let observed = self.capture.get(request_id)?.ok_or("missing next actual Native capture")?;
        std::assert_eq!(serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?, output);
        let saved = observed.save_for_replay(&self.store, &self.owner, seconds()?).await?;
        std::assert_ne!(saved.memory().id, self.saved.memory().id);
        std::assert_ne!(observed.request_payload(), self.observed.request_payload());
        self.saved = saved;
        self.observed = observed;
        Ok(())
    }
}
