//! Endpoint adaptation for the existing durable capture protocol. The local
//! constructor keeps its behavior; the process branch requires preflight.

use codex_hepta_agentd::NativeCapturePreflightReceiptV1;
use codex_hepta_agentd::NativeCaptureProcessClientV1;
use codex_hepta_agentd::NativeTerminalCaptureBindingV1;
use codex_hepta_agentd::NativeTerminalObservationV1;
use codex_hepta_agentd::PreparedNativeCaptureProcessV1;
use codex_hepta_agentd::SharedTerminalRuntimeErrorV1;

use super::*;

pub(super) enum CaptureEndpointV1 {
    Local(SharedTerminalRuntimeHandleV1),
    Process(NativeCaptureProcessClientV1),
}

pub(super) enum PreparedCaptureV1 {
    Local(Box<PreparedNativeTerminalCaptureV1>),
    Process(PreparedNativeCaptureProcessV1),
}

impl PreparedCaptureV1 {
    pub(super) fn binding(&self) -> &NativeTerminalCaptureBindingV1 {
        match self {
            Self::Local(value) => value.binding(),
            Self::Process(value) => value.binding(),
        }
    }
    pub(super) fn ledger_binding_digest(&self) -> Digest32 {
        match self {
            Self::Local(value) => value.ledger_binding_digest(),
            Self::Process(value) => value.ledger_binding_digest(),
        }
    }
    pub(super) fn expected_predecessor(&self) -> Digest32 {
        match self {
            Self::Local(value) => value.expected_predecessor(),
            Self::Process(value) => value.expected_predecessor(),
        }
    }
}

impl CaptureEndpointV1 {
    pub(super) async fn prepare(
        &self,
        policy_id: Sha256Digest,
        decision: NativeTerminalDecisionV1,
        observation: NativeTerminalObservationV1,
        admission: Option<NativeCapturePreflightReceiptV1>,
    ) -> Result<PreparedCaptureV1> {
        match self {
            Self::Local(runtime) => match runtime
                .call(SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
                    policy_id,
                    observation: Box::new(observation),
                    decision: Box::new(decision),
                })
                .await?
            {
                SharedTerminalRuntimeReplyV1::NativeTerminalPrepared(value) => {
                    Ok(PreparedCaptureV1::Local(value))
                }
                _ => Err("unexpected capture preparation reply".into()),
            },
            Self::Process(client) => Ok(PreparedCaptureV1::Process(
                client
                    .prepare(
                        admission.ok_or("capture requires the original pre-dispatch admission")?,
                        observation,
                    )
                    .await?,
            )),
        }
    }

    pub(super) async fn commit(
        &self,
        prepared: PreparedCaptureV1,
        signed: SignedNativeTerminalOutcomeV1,
    ) -> std::result::Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        match (self, prepared) {
            (Self::Local(runtime), PreparedCaptureV1::Local(prepared)) => {
                runtime
                    .call(SharedTerminalRuntimeRequestV1::CommitNativeTerminal {
                        prepared,
                        signed: Box::new(signed),
                    })
                    .await
            }
            (Self::Process(client), PreparedCaptureV1::Process(prepared)) => {
                client.commit(prepared, signed).await
            }
            _ => Err(SharedTerminalRuntimeErrorV1::Binding(
                "capture endpoint changed",
            )),
        }
    }

    pub(super) async fn historical(
        &self,
        ledger_binding: Digest32,
        predecessor: Digest32,
        signed: SignedNativeTerminalOutcomeV1,
    ) -> std::result::Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        match self {
            Self::Local(runtime) => {
                runtime
                    .call(SharedTerminalRuntimeRequestV1::HistoricalOutcome {
                        predecessor,
                        outcome: Box::new(signed.outcome),
                        evidence: Box::new(signed.outcome_evidence),
                    })
                    .await
            }
            Self::Process(client) => client.historical(ledger_binding, predecessor, signed).await,
        }
    }
}
