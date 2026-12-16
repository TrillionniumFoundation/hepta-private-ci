//! Executes HIA-selected effects while Rust owns asynchronous payloads and I/O.

use super::ResponsesWebsocketTimingLogContext;
use super::WrappedWebsocketErrorEvent;
use super::WsStream;
use super::X_MODELS_ETAG_HEADER;
use super::emit_responses_websocket_timing_event;
use super::error_payload::mapped_error;
use super::hia_websocket_state::Action;
use super::hia_websocket_state::Evidence;
use super::hia_websocket_state::Observation;
use super::hia_websocket_state::Phase;
use super::hia_websocket_state::WrappedFields;
use super::hia_websocket_state::transition;
use super::json_headers_to_http_headers;
use super::safety_buffering_for_event;
use super::send_websocket_request;
use crate::common::ResponseEvent;
use crate::common::SafetyBufferingTreatment;
use crate::error::ApiError;
use crate::rate_limits::parse_rate_limit_event;
use crate::sse::ResponsesStreamEvent;
use crate::sse::process_responses_event;
use crate::sse::responses::ResponsesEventError;
use crate::telemetry::WebsocketTelemetry;
use serde_json::Value;
use std::any::Any;
use std::sync::Arc;
use std::sync::OnceLock;
use std::time::Duration;
use tokio::sync::mpsc;
use tokio::time::Instant;
use tokio_tungstenite::tungstenite::Message;
use tracing::debug;

#[derive(Debug)]
pub(super) enum RunFailure {
    Payload(ApiError),
    Boundary(&'static str),
}

pub(super) enum WorkerResult {
    Finished(Result<(), RunFailure>),
    ConsumerClosed,
}

pub(super) enum Outcome {
    Keep,
    Retire(ApiError),
}

#[derive(Default)]
pub(super) struct Machine {
    phase: Phase,
    pending_send: Option<()>,
}

fn boundary(message: &'static str) -> ApiError {
    ApiError::Stream(format!("websocket lifecycle boundary: {message}"))
}

fn require(action: Action, expected: Action) -> Result<(), RunFailure> {
    if action != expected {
        return Err(RunFailure::Boundary(
            "unexpected effect at the host boundary",
        ));
    }
    Ok(())
}

impl Machine {
    fn observe(
        &mut self,
        observation: Observation,
        input: Option<&dyn Any>,
        wrapped: Option<WrappedFields<'_>>,
    ) -> Result<Action, RunFailure> {
        let evidence = Evidence {
            input: input.is_some(),
            pending_send: self.pending_send.is_some(),
        };
        let reply =
            transition(self.phase, observation, evidence, wrapped).map_err(RunFailure::Boundary)?;
        // Commit only after complete checked decoding. The ticket remains
        // live while the transport/channel future owns the pending payload.
        self.phase = reply.phase;
        self.pending_send = reply.pending.then_some(());
        Ok(reply.action)
    }

    pub(super) fn finish(&mut self, result: WorkerResult) -> Outcome {
        let (observation, error) = match result {
            WorkerResult::Finished(Ok(())) => (Observation::RunSucceeded, None),
            WorkerResult::Finished(Err(RunFailure::Payload(error))) => {
                (Observation::RunFailed, Some(error))
            }
            WorkerResult::Finished(Err(RunFailure::Boundary(message))) => {
                // A refused or malformed native reply never resumes the old
                // Rust policy. Fail closed and invalidate this connection.
                return Outcome::Retire(boundary(message));
            }
            WorkerResult::ConsumerClosed => (Observation::ConsumerClosed, None),
        };
        let input = error.as_ref().map(|error| error as &dyn Any);
        let action = match self.observe(observation, input, /*wrapped*/ None) {
            Ok(action) => action,
            Err(RunFailure::Boundary(message)) => return Outcome::Retire(boundary(message)),
            Err(RunFailure::Payload(error)) => return Outcome::Retire(error),
        };
        match (action, observation, error) {
            (Action::KeepConnection, Observation::RunSucceeded, None) => Outcome::Keep,
            (Action::RetireConnection, Observation::RunFailed, Some(error)) => {
                Outcome::Retire(error)
            }
            (Action::RetireConnection, Observation::ConsumerClosed, None) => Outcome::Retire(
                ApiError::Stream("response event consumer dropped".to_string()),
            ),
            _ => Outcome::Retire(boundary("terminal effect contradicts its owned error")),
        }
    }

    async fn send(
        &mut self,
        sender: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
        event: ResponseEvent,
        observation: Observation,
    ) -> Result<Action, RunFailure> {
        let action = self.observe(observation, Some(&event), /*wrapped*/ None)?;
        if !matches!(
            action,
            Action::SendIgnoredMetadata
                | Action::SendCheckedMetadata
                | Action::SendEvent
                | Action::SendCompleted
        ) {
            return Err(RunFailure::Boundary("send payload was not admitted"));
        }
        let result = sender.send(Ok(event)).await;
        let acknowledgement = match result {
            Ok(()) => Observation::SendSucceeded,
            Err(_) => Observation::SendFailed,
        };
        self.observe(acknowledgement, /*input*/ None, /*wrapped*/ None)
    }

    async fn metadata(
        &mut self,
        sender: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
        event: ResponseEvent,
        observation: Observation,
    ) -> Result<(), RunFailure> {
        match self.send(sender, event, observation).await? {
            Action::ResumeFrame => Ok(()),
            Action::ReturnConsumerDropped => Err(RunFailure::Payload(ApiError::Stream(
                "response event consumer dropped".to_string(),
            ))),
            _ => Err(RunFailure::Boundary(
                "metadata acknowledgement has an invalid effect",
            )),
        }
    }
}

#[allow(clippy::too_many_arguments)]
pub(super) async fn run(
    machine: &mut Machine,
    ws_stream: &mut WsStream,
    tx_event: mpsc::Sender<Result<ResponseEvent, ApiError>>,
    request_text: String,
    idle_timeout: Duration,
    telemetry: Option<Arc<dyn WebsocketTelemetry>>,
    turn_state: Option<&OnceLock<String>>,
    timing_log_context: &ResponsesWebsocketTimingLogContext,
) -> Result<(), RunFailure> {
    let mut last_server_model: Option<String> = None;
    let mut safety_buffering_treatment = SafetyBufferingTreatment::default();
    require(
        machine.observe(
            Observation::BeginRequest,
            Some(&request_text),
            /*wrapped*/ None,
        )?,
        Action::SendRequest,
    )?;
    let send_result = send_websocket_request(
        ws_stream,
        request_text,
        idle_timeout,
        telemetry.as_ref(),
        timing_log_context.connection_reused,
    )
    .await;
    match send_result {
        Ok(()) => require(
            machine.observe(
                Observation::RequestSent,
                /*input*/ None,
                /*wrapped*/ None,
            )?,
            Action::PollNext,
        )?,
        Err(error) => {
            require(
                machine.observe(
                    Observation::RequestFailed,
                    Some(&error),
                    /*wrapped*/ None,
                )?,
                Action::ReturnError,
            )?;
            return Err(RunFailure::Payload(error));
        }
    }

    loop {
        let poll_start = Instant::now();
        let response = tokio::time::timeout(idle_timeout, ws_stream.next())
            .await
            .map_err(|_| ApiError::Stream("idle timeout waiting for websocket".into()));
        if let Some(t) = telemetry.as_ref() {
            t.on_ws_event(&response, poll_start.elapsed());
        }
        let message = match response {
            Ok(Some(Ok(message))) => message,
            Ok(Some(Err(error))) => {
                require(
                    machine.observe(
                        Observation::PollTransportError,
                        Some(&error),
                        /*wrapped*/ None,
                    )?,
                    Action::ReturnError,
                )?;
                return Err(RunFailure::Payload(ApiError::Stream(error.to_string())));
            }
            Ok(None) => {
                require(
                    machine.observe(
                        Observation::PollEof,
                        /*input*/ None,
                        /*wrapped*/ None,
                    )?,
                    Action::ReturnMissingCompleted,
                )?;
                return Err(RunFailure::Payload(ApiError::Stream(
                    "stream closed before response.completed".into(),
                )));
            }
            Err(error) => {
                require(
                    machine.observe(
                        Observation::PollTimeout,
                        Some(&error),
                        /*wrapped*/ None,
                    )?,
                    Action::ReturnError,
                )?;
                return Err(RunFailure::Payload(error));
            }
        };

        match message {
            Message::Text(text) => {
                require(
                    machine.observe(Observation::PollText, Some(&text), /*wrapped*/ None)?,
                    Action::ProcessText,
                )?;
                let action = process_text(
                    machine,
                    &text,
                    &tx_event,
                    turn_state,
                    timing_log_context,
                    &mut last_server_model,
                    &mut safety_buffering_treatment,
                )
                .await?;
                match action {
                    Action::PollNext => {}
                    Action::RunSuccess => return Ok(()),
                    _ => {
                        return Err(RunFailure::Boundary(
                            "text frame returned an invalid effect",
                        ));
                    }
                }
            }
            Message::Binary(bytes) => {
                require(
                    machine.observe(
                        Observation::PollBinary,
                        Some(&bytes),
                        /*wrapped*/ None,
                    )?,
                    Action::ReturnBinary,
                )?;
                return Err(RunFailure::Payload(ApiError::Stream(
                    "unexpected binary websocket event".into(),
                )));
            }
            Message::Close(frame) => {
                require(
                    machine.observe(Observation::PollClose, Some(&frame), /*wrapped*/ None)?,
                    Action::ReturnClose,
                )?;
                return Err(RunFailure::Payload(ApiError::Stream(
                    "websocket closed by server before response.completed".into(),
                )));
            }
            Message::Frame(frame) => {
                require(
                    machine.observe(Observation::PollFrame, Some(&frame), /*wrapped*/ None)?,
                    Action::PollNext,
                )?;
            }
            Message::Ping(bytes) => {
                require(
                    machine.observe(Observation::PollPing, Some(&bytes), /*wrapped*/ None)?,
                    Action::PollNext,
                )?;
            }
            Message::Pong(bytes) => {
                require(
                    machine.observe(Observation::PollPong, Some(&bytes), /*wrapped*/ None)?,
                    Action::PollNext,
                )?;
            }
        }
    }
}

async fn process_text(
    machine: &mut Machine,
    text: &str,
    sender: &mpsc::Sender<Result<ResponseEvent, ApiError>>,
    turn_state: Option<&OnceLock<String>>,
    timing_log_context: &ResponsesWebsocketTimingLogContext,
    last_server_model: &mut Option<String>,
    safety_buffering_treatment: &mut SafetyBufferingTreatment,
) -> Result<Action, RunFailure> {
    match serde_json::from_str::<WrappedWebsocketErrorEvent>(text) {
        Ok(wrapped) => {
            let action = machine.observe(
                Observation::WrappedDecoded,
                Some(&wrapped),
                Some(WrappedFields::from(&wrapped)),
            )?;
            if let Some(error) = mapped_error(action, wrapped, text)? {
                return Err(RunFailure::Payload(error));
            }
        }
        Err(_) => require(
            machine.observe(
                Observation::WrappedUndecodable,
                /*input*/ None,
                /*wrapped*/ None,
            )?,
            Action::DecodeResponse,
        )?,
    }

    let event = match serde_json::from_str::<ResponsesStreamEvent>(text) {
        Ok(event) => event,
        Err(error) => {
            debug!("failed to parse websocket event: {error}, data: {text}");
            return machine.observe(
                Observation::ResponseUndecodable,
                /*input*/ None,
                /*wrapped*/ None,
            );
        }
    };
    require(
        machine.observe(
            Observation::ResponseDecoded,
            Some(&event),
            /*wrapped*/ None,
        )?,
        Action::ProcessFrame,
    )?;
    emit_responses_websocket_timing_event(event.kind(), text, timing_log_context);
    if event.kind() == "codex.response.metadata"
        && let Some(etag) = event
            .headers
            .as_ref()
            .and_then(Value::as_object)
            .and_then(|headers| {
                json_headers_to_http_headers(headers)
                    .get(X_MODELS_ETAG_HEADER)
                    .and_then(|value| value.to_str().ok())
                    .map(str::to_string)
            })
    {
        machine
            .metadata(
                sender,
                ResponseEvent::ModelsEtag(etag),
                Observation::SendIgnoredMetadata,
            )
            .await?;
    }
    if let Some(response_turn_state) = event.turn_state()
        && let Some(turn_state) = turn_state
    {
        let _ = turn_state.set(response_turn_state);
    }
    let model_verifications = event.model_verifications();
    let turn_moderation_metadata = event.turn_moderation_metadata();
    let safety_buffering = safety_buffering_for_event(&event, safety_buffering_treatment);
    if event.kind() == "codex.rate_limits" {
        if let Some(snapshot) = parse_rate_limit_event(text) {
            machine
                .metadata(
                    sender,
                    ResponseEvent::RateLimits(snapshot),
                    Observation::SendIgnoredMetadata,
                )
                .await?;
        }
        return machine.observe(
            Observation::SkipFrame,
            /*input*/ None,
            /*wrapped*/ None,
        );
    }
    if let Some(model) = event.response_model()
        && last_server_model.as_deref() != Some(model.as_str())
    {
        machine
            .metadata(
                sender,
                ResponseEvent::ServerModel(model.clone()),
                Observation::SendIgnoredMetadata,
            )
            .await?;
        *last_server_model = Some(model);
    }
    if let Some(verifications) = model_verifications {
        machine
            .metadata(
                sender,
                ResponseEvent::ModelVerifications(verifications),
                Observation::SendCheckedMetadata,
            )
            .await?;
    }
    if let Some(metadata) = turn_moderation_metadata {
        machine
            .metadata(
                sender,
                ResponseEvent::TurnModerationMetadata(metadata),
                Observation::SendCheckedMetadata,
            )
            .await?;
    }
    if let Some(buffering) = safety_buffering {
        machine
            .metadata(
                sender,
                ResponseEvent::SafetyBuffering(buffering),
                Observation::SendCheckedMetadata,
            )
            .await?;
    }
    match process_responses_event(event) {
        Ok(Some(event)) => {
            let observation = match &event {
                ResponseEvent::Completed { .. } => Observation::SendCompleted,
                _ => Observation::SendEvent,
            };
            machine.send(sender, event, observation).await
        }
        Ok(None) => machine.observe(
            Observation::SkipFrame,
            /*input*/ None,
            /*wrapped*/ None,
        ),
        Err(ResponsesEventError::Boundary(message)) => Err(RunFailure::Boundary(message)),
        Err(ResponsesEventError::Api(error)) => {
            require(
                machine.observe(
                    Observation::ResponseError,
                    Some(&error),
                    /*wrapped*/ None,
                )?,
                Action::ReturnError,
            )?;
            Err(RunFailure::Payload(error))
        }
    }
}
