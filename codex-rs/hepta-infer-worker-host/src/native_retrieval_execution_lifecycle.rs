//! Route original lifecycle commits through the same journal owner.
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_agentd::CognitiveContextSnapshot;
use codex_hepta_infer_core::durable_control::NativeRetrievalDispatchInputV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalPreparedV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalSendProofV1;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;

use super::super::AgentdClient;
use super::super::NativeRetrievalReplyV1;
use super::super::NativeRunControl;
use super::super::NativeRunOutput;
use super::super::Result;
use super::super::retrieval_selector;
use super::profile::RunProfile;
use super::profile::custody_error;
use super::profile::direct_control;
use super::profile::direct_control_mut;

pub(in super::super) enum PreEffect {
    Legacy(NativePreEffectAbortToken),
    Retrieval(NativeRetrievalSendProofV1),
}

impl RunProfile<'_> {
    pub(in super::super) async fn acknowledge_context(
        &self,
        owner: &AgentdClient,
        control: &mut NativeRunControl<'_>,
        proof: PreEffect,
        snapshot: &CognitiveContextSnapshot,
    ) -> Result<(PreEffect, Result<()>)> {
        if let Err(error) = self.require_window() {
            return Ok((proof, Err(error)));
        }
        match (self, proof) {
            (Self::Legacy, PreEffect::Legacy(token)) => {
                // The actor owns this exact token during its operation. A lost
                // reply cannot reconstruct it or authorize a physical send.
                let (token, result) = retrieval_selector::retain_acknowledged_selector(
                    owner, control, token, snapshot,
                )
                .await?;
                Ok((PreEffect::Legacy(token), result.map(|_| ())))
            }
            (Self::Retrieval { observation, .. }, proof @ PreEffect::Retrieval(_)) => {
                let result = async {
                    observation
                        .revalidate_fresh_context_custody_v1(direct_control(control)?)
                        .map_err(custody_error)?;
                    self.before_effect(retrieval_selector::acknowledge_typed_context(
                        owner, snapshot,
                    ))
                    .await
                }
                .await;
                // A known refusal still returns the original local proof for
                // its original abort route; no proof is cloned or minted.
                Ok((proof, result))
            }
            _ => Err("native final-use context profile mismatch".into()),
        }
    }

    pub(in super::super) async fn prepare(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        dispatch: NativeDispatch,
        context: Option<&CognitiveContextSnapshot>,
        additional_context: &[u8],
        turn_payload: &[u8],
    ) -> Result<PreEffect> {
        self.require_window()?;
        match self {
            Self::Legacy => {
                let (_, proof) = control
                    .dispatch_native_with_pre_effect_abort(request_id, dispatch)
                    .await?;
                Ok(PreEffect::Legacy(proof))
            }
            Self::Retrieval {
                observation, facts, ..
            } => {
                let control = direct_control_mut(control)?;
                observation
                    .revalidate_fresh_context_custody_v1(control)
                    .map_err(custody_error)?;
                if request_id != observation.intent().request().request_id
                    || additional_context.len() > 64 * 1024
                    || turn_payload.len() > 512 * 1024
                {
                    return Err("retrieval preparation identity or byte bound mismatch".into());
                }
                let context = context.ok_or("retrieval preparation omitted original Context")?;
                let context = serde_json::to_vec(context)?;
                if context.is_empty() || context.len() > super::super::MAX_COGNITIVE_CONTEXT_BYTES {
                    return Err("retrieval preparation Context byte bound exceeded".into());
                }
                let input = NativeRetrievalDispatchInputV1 {
                    dispatch,
                    context,
                    additional_context: additional_context.to_vec(),
                    turn_payload: turn_payload.to_vec(),
                };
                let request = serde_json::to_vec(observation.request())?;
                let reply = match observation.reply() {
                    NativeRetrievalReplyV1::Initial(value) => serde_json::to_vec(value)?,
                    NativeRetrievalReplyV1::History(_) => {
                        return Err("history cannot prepare a new Context delivery".into());
                    }
                };
                let (receipt, _, _) = observation
                    .continuation_custody_v1()
                    .map_err(custody_error)?;
                // Recheck after bounded serialization, immediately before fsync.
                observation
                    .revalidate_fresh_context_custody_v1(control)
                    .map_err(custody_error)?;
                let prepared = control.prepare_native_retrieval_dispatch_v1(
                    receipt,
                    observation.intent(),
                    &request,
                    &reply,
                    &input,
                )?;
                match prepared {
                    NativeRetrievalPreparedV1::Fresh { record, proof } => {
                        facts.native_acknowledged = Some(record.current().clone());
                        facts.prepared = Some(record);
                        Ok(PreEffect::Retrieval(proof))
                    }
                    NativeRetrievalPreparedV1::Existing(record) => {
                        facts.native_acknowledged = Some(record.current().clone());
                        facts.prepared = Some(record);
                        Err(
                            "existing retrieval preparation is observation only; no send proof"
                                .into(),
                        )
                    }
                }
            }
        }
    }

    pub(in super::super) async fn abort(
        &mut self,
        control: &mut NativeRunControl<'_>,
        proof: PreEffect,
        reason: String,
    ) -> Result<NativeRunRecord> {
        let record = match (self.is_retrieval(), proof) {
            (false, PreEffect::Legacy(proof)) => {
                control.abort_native_before_effect(proof, reason).await?
            }
            (true, PreEffect::Retrieval(proof)) => direct_control_mut(control)?
                .abort_native_retrieval_before_effect_v1(proof, reason)?,
            _ => return Err("native pre-effect profile mismatch".into()),
        };
        self.native_ack(&record);
        Ok(record)
    }

    /// Consume only at the existing FinalUse-to-send boundary. The proof is
    /// intentionally lost on every refusal; no error can reconstruct it.
    pub(in super::super) fn consume_send(
        &mut self,
        control: &NativeRunControl<'_>,
        proof: PreEffect,
    ) -> Result<()> {
        self.require_window()?;
        match (self, proof) {
            (Self::Legacy, PreEffect::Legacy(proof)) => drop(proof),
            (
                Self::Retrieval {
                    observation, facts, ..
                },
                PreEffect::Retrieval(proof),
            ) => {
                let control = direct_control(control)?;
                observation
                    .revalidate_fresh_context_custody_v1(control)
                    .map_err(custody_error)?;
                let prepared = facts
                    .prepared
                    .as_ref()
                    .ok_or("original retrieval preparation is unavailable")?;
                let record = control.consume_native_retrieval_send_v1(proof, prepared.input())?;
                facts.native_acknowledged = Some(record);
                facts.send_handoff_consumed = true;
            }
            _ => return Err("native send profile mismatch".into()),
        }
        Ok(())
    }

    pub(in super::super) async fn started(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        turn_id: String,
    ) -> Result<NativeRunRecord> {
        let record = if self.is_retrieval() {
            direct_control_mut(control)?.native_retrieval_started_v1(request_id, turn_id)?
        } else {
            control.native_started(request_id, turn_id).await?
        };
        self.native_ack(&record);
        Ok(record)
    }

    pub(in super::super) async fn reject(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        rejection: NativeDispatchRejection,
    ) -> Result<NativeRunRecord> {
        let record = if self.is_retrieval() {
            direct_control_mut(control)?
                .reject_native_retrieval_before_start_v1(request_id, rejection)?
        } else {
            control
                .reject_native_before_start(request_id, rejection)
                .await?
        };
        self.native_ack(&record);
        Ok(record)
    }

    pub(in super::super) async fn cancel(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
    ) -> Result<NativeRunRecord> {
        let record = if self.is_retrieval() {
            direct_control_mut(control)?.cancel_native_retrieval_v1(request_id)?
        } else {
            control.cancel_native(request_id).await?
        };
        self.native_ack(&record);
        Ok(record)
    }

    pub(in super::super) async fn settle(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        output: NativeRunOutput,
    ) -> Result<NativeRunRecord> {
        self.observe_output(&output);
        let record = if self.is_retrieval() {
            direct_control_mut(control)?.settle_native_retrieval_v1(request_id, output)?
        } else {
            control.settle_native(request_id, output).await?
        };
        self.native_ack(&record);
        Ok(record)
    }

    /// Preserve candidate sticky owner loss without exposing authorized output.
    pub(in super::super) async fn settle_owner_loss(
        &mut self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
        output: NativeRunOutput,
    ) -> Result<NativeRunRecord> {
        self.observe_output(&output);
        let record = if self.is_retrieval() {
            direct_control_mut(control)?.settle_native_retrieval_v1(request_id, output)?
        } else {
            control.settle_owner_loss(request_id, output).await?
        };
        self.native_ack(&record);
        Ok(record)
    }

    fn native_ack(&mut self, record: &NativeRunRecord) {
        if let Self::Retrieval { facts, .. } = self {
            facts.native_acknowledged = Some(record.clone());
        }
    }

    pub(in super::super) fn observe_output(&mut self, output: &NativeRunOutput) {
        if let Self::Retrieval { facts, .. } = self {
            facts.observed_output = Some(output.clone());
        }
    }

    pub(in super::super) fn created_thread(&mut self, thread_id: &str) {
        if let Self::Retrieval { facts, .. } = self {
            facts.created_thread_id = Some(thread_id.to_string());
        }
    }

    pub(in super::super) fn agentd_dispatch_ack(&mut self, receipt: &AgentRunReceipt) {
        if let Self::Retrieval { facts, .. } = self {
            facts.agentd_dispatch = Some(receipt.clone());
            facts.agentd_latest = Some(receipt.clone());
        }
    }

    pub(in super::super) fn agentd_ack(&mut self, receipt: &AgentRunReceipt) {
        if let Self::Retrieval { facts, .. } = self {
            facts.agentd_latest = Some(receipt.clone());
        }
    }
}
