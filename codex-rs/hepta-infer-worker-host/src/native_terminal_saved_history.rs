//! Read-only reconciliation for an existing successful capture.
//! No preparation, observer Submit/Query, journal writes or model invocation.
use super::Digest32;
use super::DurableInferenceControl;
use super::Instant;
use super::NativeDurableTerminalLearningV1;
use super::NativeObserverPayloadV1;
use super::Result;
use super::SharedTerminalRuntimeRecoveryV1 as Recovery;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use super::SharedTerminalRuntimeRequestV1 as Request;
use super::signed_response;
use super::timeout_at;
use tokio_util::sync::CancellationToken;

impl NativeDurableTerminalLearningV1 {
    /// Read the ledger-local event digest of a saved, witnessed historical Outcome.
    ///
    /// The original physical request, Decision and signed Outcome must still match.
    /// Returns None when a saved response or either historical receipt is absent.
    /// An append ahead of the witness is an error. Use saved_history_pair to
    /// inspect the original receipt states. This reference carries no rating,
    /// proof of capture admission, disclosure permission or current authority.
    pub async fn saved_outcome_event_digest(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> Result<Option<Digest32>> {
        let Some(pair) = self
            .saved_history_pair(control, request_id, cancellation)
            .await?
        else {
            return Ok(None);
        };
        let [
            Recovery::HistoricalAppend(decision),
            Recovery::HistoricalAppend(outcome),
        ] = pair
        else {
            return Err("unexpected saved history pair".into());
        };
        // The pair already proves a single witness frontier and strict event order.
        // The ledger acknowledges an append exactly when its sequence is covered.
        if decision.state != outcome.state
            || outcome.append.sequence.get() > outcome.witness.anchor.sequence
        {
            return Err("saved Outcome is not witness-acknowledged".into());
        }
        Ok(Some(outcome.append.event_digest))
    }

    /// Read the original Decision followed by the signed Outcome of one physical request.
    /// Returns None if the local attempt, saved response or either receipt is absent.
    /// Preserves each original witness status. These records grant no current access
    /// and do not establish independent usefulness or acceptance of a capture relation.
    pub async fn saved_history_pair(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> Result<Option<[Recovery; 2]>> {
        // The existing accessor validates the attempt against its physical journal row.
        let Some(record) = control.native_capture_record(request_id)? else {
            return Ok(None);
        };
        if record.response.is_none() {
            return Ok(None);
        }
        let signed = signed_response(record, &self.recovery.observer)?;
        let payload: NativeObserverPayloadV1 = serde_json::from_str(&record.request.request_json)?;
        let binding = payload.binding()?;
        let physical = control
            .native_record(request_id)
            .and_then(|native| native.observation.as_ref())
            .ok_or("missing physical terminal observation")?;
        let observation = &binding.observation;
        let original = &self.decision.decision;
        let correlation = observation.correlation_digest.to_string();
        if !physical.succeeded()
            || observation.operation_id.as_str() != request_id
            || observation.run_id != original.episode_id
            || observation.output_digest != Digest32::of_bytes(physical.output.as_bytes())
            || physical.codex_terminal_correlation_digest.as_deref() != Some(correlation.as_str())
            || signed.outcome.episode_id != original.episode_id
            || binding.decision_record_id != original.record_id
            || binding.decision_snapshot_digest != original.run_snapshot_digest
            || binding.decision_support_digest != original.support_digest
            || binding.source_policy_id != self.policy_id.as_str().parse::<Digest32>()?
        {
            return Err("physical capture and original Decision differ".into());
        }
        let ledger: Digest32 = record.request.ledger_binding_digest.parse()?;
        let read = async {
            let decision = self
                .recovery
                .runtime
                .call(Request::HistoricalDecision {
                    predecessor: self.decision.predecessor,
                    decision: Box::new(original.clone()),
                    evidence: Box::new(self.decision.evidence.clone()),
                })
                .await?;
            let Reply::HistoricalAppend(decision) = decision else {
                return Err("unexpected Decision history reply".into());
            };
            let Some(decision) = decision else {
                return Ok(None);
            };
            if decision.ledger_binding_digest != ledger
                || decision.append.event_digest != binding.decision_event_digest
            {
                return Err("original Decision event or ledger differs".into());
            }
            let outcome = self
                .recovery
                .runtime
                .call(Request::HistoricalOutcome {
                    predecessor: record.request.expected_predecessor.parse()?,
                    outcome: Box::new(signed.outcome),
                    evidence: Box::new(signed.outcome_evidence),
                })
                .await?;
            let Reply::HistoricalAppend(outcome) = outcome else {
                return Err("unexpected Outcome history reply".into());
            };
            let Some(outcome) = outcome else {
                return Ok(None);
            };
            if outcome.ledger_binding_digest != ledger
                || decision.witness != outcome.witness
                || decision.append.sequence.get() >= outcome.append.sequence.get()
            {
                return Err("capture ledger, witness frontier or event order differs".into());
            }
            Ok(Some([
                Recovery::HistoricalAppend(*decision),
                Recovery::HistoricalAppend(*outcome),
            ]))
        };
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => Err("saved history read cancelled".into()),
            result = timeout_at(Instant::now() + self.recovery.timeout, read) => {
                result.map_err(|_| "saved history read timed out")?
            }
        }
    }
}
