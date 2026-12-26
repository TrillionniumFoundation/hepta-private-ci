//! Execute opaque SSE payload effects selected by the lifecycle owner.

use super::ResponsesEventError;
use super::ResponsesStreamEvent;
use super::hia_stream_state::Action;
use super::hia_stream_state::Evidence;
use super::hia_stream_state::Observation;
use super::hia_stream_state::State;
use super::hia_stream_state::transition;
use crate::common::ResponseEvent;
use crate::common::SafetyBufferingTreatment;
use crate::error::ApiError;
use crate::telemetry::SseTelemetry;
use codex_client::ByteStream;
use eventsource_stream::Eventsource;
use futures::StreamExt;
use std::sync::Arc;
use std::time::Duration;
use tokio::sync::mpsc;
use tokio::time::Instant;
use tokio::time::timeout;
use tracing::debug;
use tracing::trace;

#[derive(Default)]
struct Machine {
    state: State,
    saved_error: Option<ApiError>,
    // This ticket is created only by an admitted send command. It remains
    // live while Sender::send owns the payload and is consumed by its ack.
    pending_send: Option<()>,
}

fn invalid(message: &'static str) -> ApiError {
    ApiError::Stream(message.to_string())
}

impl Machine {
    fn step(&mut self, observation: Observation, input: bool) -> Result<Action, ApiError> {
        let reply = transition(
            self.state,
            observation,
            Evidence {
                saved_error: self.saved_error.is_some(),
                input,
                pending_send: self.pending_send.is_some(),
            },
        )
        .map_err(invalid)?;
        if matches!(
            reply.action,
            Action::SendTransportError
                | Action::SendSavedError
                | Action::SendMissingCompleted
                | Action::SendIdleTimeout
                | Action::SendMetadata
                | Action::SendEvent
                | Action::SendCompleted
        ) && self.pending_send.replace(()).is_some()
        {
            return Err(invalid("response stream has an unacknowledged send"));
        }
        self.state = reply.state;
        Ok(reply.action)
    }

    async fn send(
        &mut self,
        sender: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
        payload: Option<Result<ResponseEvent, ApiError>>,
    ) -> Result<Action, ApiError> {
        self.pending_send
            .as_ref()
            .ok_or_else(|| invalid("response stream send has no native command ticket"))?;
        let payload = payload.ok_or_else(|| invalid("response stream send has no payload"))?;
        let observation = match sender.send(payload).await {
            Ok(()) => Observation::SendSucceeded,
            Err(_) => Observation::SendFailed,
        };
        let action = self.step(observation, /*input*/ false)?;
        self.pending_send
            .take()
            .ok_or_else(|| invalid("response stream acknowledgement has no send ticket"))?;
        if action == Action::Stop {
            self.saved_error = None;
        }
        Ok(action)
    }

    async fn metadata(
        &mut self,
        sender: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
        event: ResponseEvent,
    ) -> Result<bool, ApiError> {
        let payload = Some(Ok(event));
        if self.step(Observation::SendMetadata, payload.is_some())? != Action::SendMetadata {
            return Err(invalid(
                "response stream metadata command has no matching payload",
            ));
        }
        match self.send(sender, payload).await? {
            Action::ResumeFrame => Ok(true),
            Action::Stop => Ok(false),
            _ => Err(invalid(
                "response stream metadata acknowledgement has an invalid command",
            )),
        }
    }

    fn skip(&mut self) -> Result<(), ApiError> {
        if self.step(Observation::SkipFrame, /*input*/ false)? != Action::PollNext {
            return Err(invalid("response stream skip has an invalid command"));
        }
        Ok(())
    }
}

pub(super) async fn run(
    stream: ByteStream,
    tx_event: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
    idle_timeout: Duration,
    telemetry: Option<Arc<dyn SseTelemetry>>,
    safety_buffering_treatment: SafetyBufferingTreatment,
    redact_provider_diagnostics: bool,
    mut process_event: impl FnMut(
        ResponsesStreamEvent,
        bool,
    ) -> Result<Option<ResponseEvent>, ResponsesEventError>,
) -> Result<(), ApiError> {
    let mut stream = stream.eventsource();
    let mut machine = Machine::default();
    let mut last_server_model: Option<String> = None;

    loop {
        let start = Instant::now();
        let response = timeout(idle_timeout, stream.next()).await;
        if let Some(t) = telemetry.as_ref() {
            t.on_sse_poll(&response, start.elapsed());
        }
        let (observation, mut frame, mut transport_error) = match response {
            Ok(Some(Ok(sse))) => (Observation::PollFrame, Some(sse), None),
            Ok(Some(Err(e))) => {
                let message = if redact_provider_diagnostics {
                    debug!("redacted provider SSE transport error");
                    "provider SSE transport error".to_string()
                } else {
                    debug!("SSE Error: {e:#}");
                    e.to_string()
                };
                (
                    Observation::PollTransportError,
                    None,
                    Some(ApiError::Stream(message)),
                )
            }
            Ok(None) => (Observation::PollEof, None, None),
            Err(_) => (Observation::PollTimeout, None, None),
        };
        let action = machine.step(observation, frame.is_some() || transport_error.is_some())?;
        let sse = if action == Action::ProcessFrame {
            frame
                .take()
                .ok_or_else(|| invalid("response stream frame command has no payload"))?
        } else {
            let error = match action {
                Action::SendTransportError => transport_error.take().ok_or_else(|| {
                    invalid("response stream transport error command has no payload")
                })?,
                Action::SendSavedError => machine
                    .saved_error
                    .take()
                    .ok_or_else(|| invalid("response stream saved error command has no payload"))?,
                Action::SendMissingCompleted => {
                    ApiError::Stream("stream closed before response.completed".into())
                }
                Action::SendIdleTimeout => ApiError::Stream("idle timeout waiting for SSE".into()),
                _ => {
                    return Err(invalid(
                        "response stream poll command has an invalid payload domain",
                    ));
                }
            };
            // Every terminal send command discards the previous error slot.
            // Taking the saved error above preserves its original payload.
            machine.saved_error = None;
            if machine.send(tx_event, Some(Err(error))).await? != Action::Stop {
                return Err(invalid("response stream terminal send did not stop"));
            }
            return Ok(());
        };

        if redact_provider_diagnostics {
            trace!("redacted provider SSE event received");
        } else {
            trace!("SSE event: {}", &sse.data);
        }
        let event: ResponsesStreamEvent = match serde_json::from_str(&sse.data) {
            Ok(event) => event,
            Err(e) => {
                if redact_provider_diagnostics {
                    debug!("failed to parse redacted provider SSE event");
                } else {
                    debug!(
                        error_category = ?e.classify(),
                        error_line = e.line(),
                        error_column = e.column(),
                        payload_bytes = sse.data.len(),
                        "Failed to parse SSE event"
                    );
                }
                machine.skip()?;
                continue;
            }
        };
        let model_verifications = event.model_verifications();
        let turn_moderation_metadata = event.turn_moderation_metadata();
        let safety_buffering = event.safety_buffering(&safety_buffering_treatment);
        if let Some(model) = event.response_model()
            && last_server_model.as_deref() != Some(model.as_str())
        {
            if !machine
                .metadata(tx_event, ResponseEvent::ServerModel(model.clone()))
                .await?
            {
                return Ok(());
            }
            last_server_model = Some(model);
        }
        if let Some(verifications) = model_verifications
            && !machine
                .metadata(tx_event, ResponseEvent::ModelVerifications(verifications))
                .await?
        {
            return Ok(());
        }
        if let Some(metadata) = turn_moderation_metadata
            && !machine
                .metadata(tx_event, ResponseEvent::TurnModerationMetadata(metadata))
                .await?
        {
            return Ok(());
        }
        if let Some(buffering) = safety_buffering
            && !machine
                .metadata(tx_event, ResponseEvent::SafetyBuffering(buffering))
                .await?
        {
            return Ok(());
        }

        match process_event(event, redact_provider_diagnostics) {
            Ok(Some(event)) => {
                let observation = if matches!(&event, ResponseEvent::Completed { .. }) {
                    Observation::SendCompleted
                } else {
                    Observation::SendEvent
                };
                let payload = Some(Ok(event));
                match machine.step(observation, payload.is_some())? {
                    Action::SendEvent => {}
                    Action::SendCompleted => machine.saved_error = None,
                    _ => {
                        return Err(invalid(
                            "response stream event command has no matching payload",
                        ));
                    }
                }
                match machine.send(tx_event, payload).await? {
                    Action::PollNext => {}
                    Action::Stop => return Ok(()),
                    _ => {
                        return Err(invalid(
                            "response stream event acknowledgement has an invalid command",
                        ));
                    }
                }
            }
            Ok(None) => machine.skip()?,
            Err(error @ ResponsesEventError::Boundary(_)) => {
                return Err(error.into_api_error());
            }
            Err(ResponsesEventError::Api(error)) => {
                let mut payload = Some(error);
                if machine.step(Observation::SaveError, payload.is_some())?
                    != Action::StoreLatestError
                {
                    return Err(invalid(
                        "response stream error command has no matching payload",
                    ));
                }
                machine.saved_error = Some(
                    payload
                        .take()
                        .ok_or_else(|| invalid("response stream error store has no payload"))?,
                );
            }
        }
    }
}
