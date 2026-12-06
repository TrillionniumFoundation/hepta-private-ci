use super::CellSplitCnsCutoverErrorV1;
use super::CellSplitCnsCutoverOwnerV1;
use super::CellSplitCnsLiveRouteV1;
use super::CellSplitCnsRuntimeAttestationV1;
use super::CellSplitCnsRuntimeCommitV1;
use super::CellSplitCnsRuntimePortV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitExecutionStepV1;
use super::CellSplitOwnedEffectV1;
use super::FROZEN;
use super::MAX_RUNTIME_PROOF;
use super::RECEIPT_MAX_BYTES;
use super::canonical_json;
use super::digest_shape;
use super::secure_read;
use super::sha256;

impl<P: CellSplitCnsRuntimePortV1> CellSplitCnsCutoverOwnerV1<P> {
    fn check_intent(
        &self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), CellSplitCnsCutoverErrorV1> {
        let expected_key = sha256(
            format!(
                "hepta.learning.cell-split.execution-owner.v1\0{}\0{}\0{}",
                self.plan_digest,
                CellSplitExecutionStepV1::CnsRouteCutover.index(),
                intent.previous_receipt_digest,
            )
            .as_bytes(),
        );
        if intent.schema != "hepta.learning.cell-split.execution-owner.v1"
            || intent.step != CellSplitExecutionStepV1::CnsRouteCutover
            || intent.owner_id != self.plan.owner_ids[2]
            || intent.plan_digest != self.plan_digest
            || !digest_shape(&intent.previous_receipt_digest)
            || !digest_shape(&intent.idempotency_key)
            || intent.idempotency_key != expected_key
            || secure_read(&self.root.join(FROZEN), RECEIPT_MAX_BYTES)?
                != canonical_json(&(self.plan.clone(), self.binding.clone()))?
        {
            return Err(CellSplitCnsCutoverErrorV1::Invalid);
        }
        Ok(())
    }

    pub(super) fn checked_live(
        &mut self,
    ) -> Result<CellSplitCnsLiveRouteV1, CellSplitCnsCutoverErrorV1> {
        let nonce = rand::random::<[u8; 32]>()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let live = self
            .port
            .inspect_live(&self.binding.cns_id, &self.plan.scope_digest, &nonce)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if live.cns_id != self.binding.cns_id
            || live.scope_digest != self.plan.scope_digest
            || live.authority_epoch != self.binding.authority_epoch
            || live.challenge_nonce != nonce
            || live.unknown_effect_count != 0
            || !live.old_writer_fenced
            || live.live_runtime_proof_bytes.is_empty()
            || live.live_runtime_proof_bytes.len() > MAX_RUNTIME_PROOF
        {
            return Err(CellSplitCnsCutoverErrorV1::Invalid);
        }
        self.port
            .verify_live(&live)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        Ok(live)
    }

    pub(super) fn is_parent(&self, live: &CellSplitCnsLiveRouteV1) -> bool {
        live.generation == self.plan.parent_generation
            && live.artifact_digest == self.plan.parent_artifact_digest
            && live.route_digest == self.binding.predecessor_route_digest
    }

    fn is_child(&self, live: &CellSplitCnsLiveRouteV1) -> bool {
        live.generation == self.plan.child_generation
            && live.artifact_digest == self.plan.child_artifact_digest
            && live.route_digest == self.binding.successor_route_digest
            && live.route_fence_digest == self.plan.route_fence_digest
    }

    fn checked_original(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitCnsRuntimeCommitV1>, CellSplitCnsCutoverErrorV1> {
        let result = self
            .port
            .read_original_commit(&intent.idempotency_key)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if let Some(ref record) = result {
            if record.idempotency_key != intent.idempotency_key
                || record.cns_id != self.binding.cns_id
                || record.predecessor_route_digest != self.binding.predecessor_route_digest
                || record.successor_route_digest != self.binding.successor_route_digest
                || record.predecessor_generation != self.plan.parent_generation
                || record.successor_generation != self.plan.child_generation
                || record.authority_epoch != self.binding.authority_epoch
                || record.committed_sequence == 0
                || record.original_runtime_receipt_bytes.is_empty()
                || record.original_runtime_receipt_bytes.len() > MAX_RUNTIME_PROOF
                || record.original_runtime_signature_bytes.len() != 64
            {
                return Err(CellSplitCnsCutoverErrorV1::Invalid);
            }
            // An independently signed but unrelated runtime message must
            // never be laundered by the outer CNS effect-owner envelope.
            CellSplitCnsRuntimeAttestationV1::verify_original_bytes(&self.plan, record)
                .map_err(|_| CellSplitCnsCutoverErrorV1::Invalid)?;
            self.port
                .verify_original_commit(record)
                .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
            // Direct backend consumers must get the same anti-rollback check
            // as the outer RPC service. A valid old signature cannot prove
            // a committed cutover if the CNS durable frontier has regressed.
            let current_sequence = self
                .port
                .committed_sequence(&self.binding.cns_id)
                .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
            // A later CNS journal revision is not evidence that this older
            // signed cutover remains the currently committed route. Even
            // when the serving route's digest happens to match again, an
            // advanced frontier may conceal rollback / ABA replacement.
            // Demand the exact original runtime commitment revision.
            if current_sequence != record.committed_sequence {
                return Err(CellSplitCnsCutoverErrorV1::Invalid);
            }
        }
        Ok(result)
    }

    pub(super) fn verified_effect(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitOwnedEffectV1>, CellSplitCnsCutoverErrorV1> {
        self.check_intent(intent)?;
        self.port
            .verify_preconditions(&self.plan, intent)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        let original = self.checked_original(intent)?;
        let before_sequence = self
            .port
            .committed_sequence(&self.binding.cns_id)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if before_sequence == 0 {
            return Err(CellSplitCnsCutoverErrorV1::Invalid);
        }
        let live = self.checked_live()?;
        // The signed route lookup can race a separately committed CNS
        // revision. It must not launder an old signed effect after a newer
        // journal high-water, even when the route digest appears unchanged.
        let after_sequence = self
            .port
            .committed_sequence(&self.binding.cns_id)
            .map_err(|e| CellSplitCnsCutoverErrorV1::External(e.to_string()))?;
        if after_sequence != before_sequence
            || original
                .as_ref()
                .is_some_and(|record| record.committed_sequence != after_sequence)
            || self.checked_original(intent)? != original
        {
            return Err(CellSplitCnsCutoverErrorV1::Invalid);
        }
        match original {
            Some(record) if self.is_child(&live) => Ok(Some(CellSplitOwnedEffectV1 {
                owner_sequence: record.committed_sequence,
                owner_receipt_bytes: canonical_json(&record)?,
            })),
            Some(_) => Err(CellSplitCnsCutoverErrorV1::Invalid),
            None if self.is_parent(&live) => Ok(None),
            None => Err(CellSplitCnsCutoverErrorV1::Ambiguous),
        }
    }
}
