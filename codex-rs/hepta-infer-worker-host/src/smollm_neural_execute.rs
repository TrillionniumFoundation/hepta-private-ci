//! Bounded physical exchange through the original inference owner.
use super::*;

impl SmolLmNeuralReadPortV1 {
    pub(super) fn execute_physical(
        &self,
        query: &str,
        action_ids: &[StableId],
        payload: Digest32,
        scope: Digest32,
        execution: &codex_hepta_agentd::NeuralCognitiveExecutionV1,
    ) -> Result<(Option<Vec<i64>>, Digest32), String> {
        execution.check()?;
        if self.admission_closed.load(Ordering::SeqCst) {
            return Err(
                "neural session has unresolved physical execution; unload required".to_owned(),
            );
        }
        if query.is_empty() || query.len() > 2048 || action_ids.is_empty() || action_ids.len() > 128
        {
            return Err("neural query exceeds its original registered bounds".to_owned());
        }
        // Queueing behind another call could outlive the ordinary read request
        // and then execute after its caller had already timed out.
        let mut worker = self
            .worker
            .try_lock()
            .map_err(|_| "original neural worker is active or poisoned")?;
        // Keep the original read admission cap even for a direct host caller
        // supplying a longer startup/evaluation window. This can only shorten
        // the original caller's remaining window, never renew it.
        let remaining_ms = u64::try_from(execution.remaining()?.as_millis())
            .map_err(|error| error.to_string())?
            .min(2_000);
        if remaining_ms == 0 {
            return Err("neural read execution deadline".to_owned());
        }
        let admitted = self.context.admit(payload, remaining_ms)?;
        let entered = match self.context.enter(&admitted, scope, execution) {
            Ok(token) => token,
            Err(error) => {
                self.context.settle(&admitted, None, true, 0)?;
                return Err(error);
            }
        };
        let mut mailbox = self
            .mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?;
        mailbox.measurements.clear_forward();
        mailbox.exchange = Some(Exchange {
            query: query.to_owned(),
            execution: execution.clone(),
            request_id: admitted.request_id.clone(),
            payload_digest: admitted.payload_digest.clone(),
            response: None,
        });
        drop(mailbox);
        if let Err(error) = execution.check() {
            self.mailbox
                .lock()
                .map_err(|_| "neural exchange poisoned")?
                .exchange
                .take();
            self.context.settle(&admitted, None, true, 0)?;
            return Err(error);
        }
        let observed = worker.run(
            now_ms()?,
            &self.model_id,
            WorkerRequest {
                request_id: admitted.request_id.clone(),
                reservation_id: admitted.reservation_id.clone(),
                model_digest: self.context.model_digest.clone(),
                payload_digest: admitted.payload_digest.clone(),
                maximum_tokens: 1,
                deadline_ms: admitted.deadline_ms,
                lease_payload_digest: admitted.payload_digest.clone(),
                reservation_model_digest: self.context.model_digest.clone(),
                reservation_maximum_tokens: 1,
                cancelled: false,
            },
        );
        drop(entered);
        let observed = match observed {
            Ok(value) => value,
            Err(error) => {
                self.admission_closed.store(true, Ordering::SeqCst);
                self.mailbox
                    .lock()
                    .map_err(|_| "neural exchange poisoned")?
                    .exchange
                    .take();
                self.context.settle(&admitted, None, false, 0)?;
                return Err(error.to_string());
            }
        };
        let exchange = self
            .mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?
            .exchange
            .take()
            .ok_or("neural observation missing")?;
        let (response, receipt, raw_response) = exchange
            .response
            .ok_or("neural terminal response missing")?;
        if execution.check().is_err()
            || observed.status != ExecutionStatus::Succeeded
            || !observed.terminal_observed
            || observed.output_digest != Some(receipt.to_string())
            || now_ms()? > admitted.deadline_ms
        {
            self.admission_closed.store(true, Ordering::SeqCst);
            self.context.settle(
                &admitted,
                None,
                observed.terminal_observed,
                observed.consumed_tokens,
            )?;
            return Err(
                "neural operation did not complete within its original admission".to_owned(),
            );
        }
        self.context
            .settle(&admitted, Some(receipt), true, observed.consumed_tokens)?;
        let mut mailbox = self
            .mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?;
        mailbox
            .measurements
            .retain_forward(&admitted, &raw_response, receipt)?;
        if let Err(error) = execution.check() {
            mailbox.measurements.clear_forward();
            return Err(error);
        }
        drop(mailbox);
        let scores = action_ids
            .iter()
            .map(|action| {
                response
                    .action_ids
                    .iter()
                    .position(|value| value == action.as_str())
                    .map(|index| response.scores_q32[index])
            })
            .collect::<Option<Vec<_>>>();
        Ok((scores, receipt))
    }
}

