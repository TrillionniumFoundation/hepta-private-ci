//! Physical cohort execution behind the signed batch owner's group boundary.

use super::*;

impl<D: ModelDriver + NeuronFeatureDriver> AuthenticatedNeuronMicrobatchWorkerV1<D> {
    /// One physical model-driver call for the entire homogeneous batch. If
    /// any member cannot be authenticated/fenced, none crosses the model
    /// boundary. All dequeued identities are terminal, even after unknown
    /// backend outcomes: replay requires external reconciliation.
    pub(super) fn execute_native_batch(
        &mut self,
        now_ms: u64,
        key: &MicrobatchKeyV1,
        intents: Vec<InferenceIntentV1>,
    ) -> Vec<BatchWorkerItemOutcomeV1> {
        let started = Instant::now();
        let mut items = Vec::with_capacity(intents.len());
        for intent in intents {
            self.retired.insert(retired_identity(&intent.request_id));
            let pending = self.pending.remove(&intent.request_id);
            items.push((intent, pending));
        }

        let executed = (|| -> Result<Vec<NeuronFeatureReceiptV1>, BatchWorkerErrorV1> {
            let mut model_id: Option<&str> = None;
            for (intent, pending) in &items {
                let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                if pending.feature.digest() != intent.feature_digest
                    || !intent.key.physical_compatible_with(key)
                    || pending.signed.grant.authority_epoch != intent.key.authority_epoch
                    || pending.request.authorization.request_id != intent.request_id.as_str()
                {
                    return Err(BatchWorkerErrorV1::InvalidBinding);
                }
                if let Some(previous) = model_id {
                    if previous != pending.model_id {
                        return Err(BatchWorkerErrorV1::InvalidBinding);
                    }
                } else {
                    // Reject unsupported batches before allocating or
                    // hashing any re-materialized feature vector, and before
                    // any signed nonce can be consumed.
                    if self.batch_executor.is_none() {
                        return Err(BatchWorkerErrorV1::BatchUnsupported);
                    }
                    model_id = Some(&pending.model_id);
                }
                if neuron_batch_final_use_binding_with_slice_v1(
                    self.worker.worker_id(),
                    &intent.key,
                    &pending.request,
                    pending.feature.as_slice(),
                )? != pending.binding
                {
                    return Err(BatchWorkerErrorV1::InvalidBinding);
                }
            }
            let model_id = model_id.ok_or(BatchWorkerErrorV1::NoAdmission)?.to_owned();
            // Prevalidate all members before one durable nonce-group claim.
            // A denied member never causes a partially dispatched model batch.
            let entries = items
                .iter()
                .map(|(_, pending)| {
                    let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    Ok((&pending.signed, &pending.binding))
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            let tokens = self
                .authority
                .claim_batch(&entries)
                .map_err(|_| BatchWorkerErrorV1::Authority)?;
            let claimed = tokens
                .into_iter()
                .zip(items.iter())
                .map(|(token, (_, pending))| {
                    let pending = pending.as_ref().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    Ok((token, pending.binding.clone()))
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            // All signed bindings were checked before the group claim. Move
            // each owned request exactly once instead of cloning its identity
            // strings and rebuilding a second request just for final-use.
            let requests = items
                .iter_mut()
                .map(|(_, pending)| {
                    let pending = pending.take().ok_or(BatchWorkerErrorV1::NoAdmission)?;
                    let mut request = pending.request;
                    request.feature_vector_q24 = pending.feature.as_slice().to_vec();
                    Ok(request)
                })
                .collect::<Result<Vec<_>, BatchWorkerErrorV1>>()?;
            let execute = self
                .batch_executor
                .ok_or(BatchWorkerErrorV1::BatchUnsupported)?;
            FinalUseAuthority::with_verified_effect_batch(&self.authority, claimed, || {
                execute(&mut self.worker, now_ms, &model_id, requests)
            })
            .map_err(|_| BatchWorkerErrorV1::Authority)?
            .map_err(|_| BatchWorkerErrorV1::Worker)
        })();

        let mut results = match executed {
            Ok(receipts) if receipts.len() == items.len() => {
                receipts.into_iter().map(Ok).collect::<Vec<_>>()
            }
            Ok(_) => vec![Err(BatchWorkerErrorV1::Worker); items.len()],
            Err(error) => vec![Err(error); items.len()],
        };
        items
            .into_iter()
            .zip(results.drain(..))
            .map(|((intent, _), result)| {
                if let Some(sink) = &self.metric_sink {
                    let metric_result = sink.record(PhaseMetricEventV1 {
                        scope_digest: Digest32::of_bytes(intent.key.scope_id.as_str().as_bytes()),
                        operation_digest: Digest32::of_bytes(intent.request_id.as_str().as_bytes()),
                        phase: PhaseMetricKindV1::NeuronFeature,
                        latency_micros: u64::try_from(started.elapsed().as_micros())
                            .unwrap_or(u64::MAX),
                        succeeded: matches!(
                            &result,
                            Ok(receipt) if receipt.status
                                == NeuronFeatureTerminalStatusV1::Succeeded
                        ),
                    });
                    if metric_result.is_err() {
                        self.failed_metrics.fetch_add(/*val*/ 1, Ordering::Release);
                    }
                }
                BatchWorkerItemOutcomeV1 {
                    request_id: intent.request_id,
                    result,
                }
            })
            .collect()
    }
}
