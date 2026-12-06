use super::*;

impl<W: CellSplitCnsKernelWitnessV1> CellSplitCnsRuntimePortV1
    for CellSplitCnsKernelRuntimePortV1<W>
{
    type Error = String;

    fn verify_preconditions(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        self.verify_pin(plan, intent)?;
        self.witness
            .verify_preconditions(plan, intent)
            .map_err(|e| e.to_string())
    }

    fn inspect_live(
        &mut self,
        cns_id: &str,
        scope_digest: &str,
        challenge_nonce: &str,
    ) -> Result<CellSplitCnsLiveRouteV1, Self::Error> {
        if cns_id != self.binding.cns_id || scope_digest != self.plan.scope_digest {
            return Err("unexpected CNS scope or identity".into());
        }
        self.signed_route(challenge_nonce)
    }

    fn verify_live(&mut self, observed: &CellSplitCnsLiveRouteV1) -> Result<(), Self::Error> {
        self.verify_route_signature(observed)?;
        if self.signed_route(&observed.challenge_nonce)? != *observed {
            return Err("CNS serving route changed before verification".into());
        }
        Ok(())
    }

    fn publish_once(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        binding: &CellSplitCnsRouteBindingV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        // A non-test serving build has no original same-owner Control
        // Begin -> physical CNS effect -> Control Commit capability. Merely
        // populating atomic_control_cutover_owner in a future constructor
        // cannot enable this dangerous path without a separately reviewed
        // product transaction. Deny before preflight, Final-use or dispatch.
        if !cfg!(test) {
            return Err(
                "CNS mutation denied: original same-owner Control B/effect/C is not production-composed"
                    .into(),
            );
        }
        // No live CNS generation replacement may happen under an unrelated
        // route owner. A signed route observation, signed Final-use grant and
        // digest-only predecessor are NOT a linearization transaction.
        //
        // This slot cannot be populated by any public API. It must remain
        // unavailable until a reviewed, durable pre-effect Prepare / post-
        // effect Commit protocol holds the SAME Control owner as Neuron CAS,
        // and recovery quarantines a crash between the two writes.
        self.atomic_control_cutover_owner
            .as_ref()
            .ok_or("CNS mutation denied: no shared durable Control/Neuron cutover transaction")?;
        self.verify_pin(plan, intent)?;
        if binding != &self.binding {
            return Err("CNS cutover binding changed".into());
        }
        self.verify_preconditions(plan, intent)?;
        // A direct kernel caller must enforce the same fresh independent
        // old-writer fence as the outer CellSplit RPC owner.
        let pinned_predecessor = self.signed_route(&secure_cns_nonce()?)?;
        let before = self.live_runtime()?;
        if pinned_predecessor.generation != plan.parent_generation
            || before.generation().get() != plan.parent_generation
            || before.hierarchy_digest().to_string() != binding.predecessor_route_digest
        {
            return Err("predecessor CNS host no longer serves the frozen route".into());
        }
        if self
            .witness
            .read_original_commit(&intent.idempotency_key)
            .map_err(|e| e.to_string())?
            .is_some()
        {
            return Err("already committed CNS cutover cannot run again".into());
        }
        let (grant, request) = self
            .witness
            .take_admitted_successor(plan, binding, intent)
            .map_err(|e| e.to_string())?;
        let selected = request
            .governed
            .proposal
            .candidates
            .iter()
            .find(|candidate| candidate.candidate_id == request.candidate_id)
            .ok_or("admitted topology omits selected CellSplit candidate")?;
        if !is_typed_cell_split_candidate_v1(selected) {
            return Err("CellSplit CNS requires exactly one typed Split operation".into());
        }
        let expected = request.successor.snapshot();
        // Match the actual predecessor/successor graph identities before
        // consuming the one-shot final-use grant. The generic Update envelope
        // alone is not proof that a CellSplit operation was selected.
        let change = &selected.changes[0];
        if change.predecessor_digest != Some(before.hierarchy_digest())
            || change.candidate_digest != Some(expected.hierarchy_digest())
        {
            return Err("typed CellSplit graph transition differs from CNS host".into());
        }
        if expected.generation().get() != plan.child_generation
            || expected.hierarchy_digest().to_string() != binding.successor_route_digest
            || expected.cns_id() != before.cns_id()
        {
            return Err("CNS successor differs from admitted routing plan".into());
        }
        // An admitted request can be prepared before revocation or another
        // concurrent route writer changes the runtime. Recheck both sources
        // immediately before consuming the signed final-use grant.
        self.verify_preconditions(plan, intent)?;
        let refreshed = self.signed_route(&secure_cns_nonce()?)?;
        if refreshed.generation != plan.parent_generation || self.live_runtime()? != before {
            return Err("CNS route changed after admitted successor preparation".into());
        }
        let actual = self
            .runtime
            .apply_governed_topology(&self.authority, &grant, request)
            .map_err(|e| e.to_string())?;
        // This is the genuine live runtime operation receipt, *not* a digest
        // fixture. It must describe precisely the transition just observed.
        if actual.authority != AuthorityPosture::DENY_ALL
            || actual.predecessor_generation.get() != plan.parent_generation
            || actual.successor_generation.get() != plan.child_generation
            || actual.predecessor_hierarchy_digest != before.hierarchy_digest()
            || actual.successor_hierarchy_digest.to_string() != binding.successor_route_digest
        {
            return Err("runtime reported a different topology effect".into());
        }
        let observed_successor = self.signed_route(&secure_cns_nonce()?)?;
        let after = self.live_runtime()?;
        if observed_successor.generation != plan.child_generation
            || after.generation().get() != plan.child_generation
            || after.hierarchy_digest().to_string() != binding.successor_route_digest
        {
            return Err("runtime cutover is not serving the admitted successor".into());
        }
        // If this externally owned durable fsync fails after runtime mutation,
        // the effect is ambiguous; no second cutover or positive receipt.
        self.witness
            .persist_actual_runtime_receipt(plan, binding, intent, &actual)
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn read_original_commit(
        &mut self,
        key: &str,
    ) -> Result<Option<CellSplitCnsRuntimeCommitV1>, Self::Error> {
        if key != self.intent.idempotency_key {
            return Err("unexpected CNS original idempotency key".into());
        }
        self.witness
            .read_original_commit(key)
            .map_err(|e| e.to_string())
    }

    fn verify_original_commit(
        &mut self,
        commit: &CellSplitCnsRuntimeCommitV1,
    ) -> Result<(), Self::Error> {
        CellSplitCnsRuntimeAttestationV1::verify_original_bytes(&self.plan, commit)
            .map_err(str::to_string)?;
        if commit.idempotency_key != self.intent.idempotency_key
            || commit.cns_id != self.binding.cns_id
            || commit.predecessor_route_digest != self.binding.predecessor_route_digest
            || commit.successor_route_digest != self.binding.successor_route_digest
            || commit.authority_epoch != self.binding.authority_epoch
            || commit.original_runtime_signature_bytes.len() != 64
        {
            return Err("original CNS runtime commit is not bound to the split".into());
        }
        let signature = Signature::from_slice(&commit.original_runtime_signature_bytes)
            .map_err(|e| e.to_string())?;
        self.runtime_key
            .verify_strict(&commit.original_runtime_receipt_bytes, &signature)
            .map_err(|_| "original CNS runtime commit signature invalid".to_string())?;
        let readback = self
            .witness
            .read_original_commit(&self.intent.idempotency_key)
            .map_err(|e| e.to_string())?;
        if readback.as_ref() != Some(commit) {
            return Err("original CNS commit no longer exists in durable owner".into());
        }
        let frontier = self
            .witness
            .current_durable_sequence(&self.binding.cns_id)
            .map_err(|e| e.to_string())?;
        // Read-only direct callers require the same current revision as the
        // durable CNS effect adapter. A valid old signature and unchanged
        // route digest cannot hide an intervening CNS WAL revision / ABA.
        if frontier != commit.committed_sequence {
            return Err("signed CNS receipt is not the current durable frontier".into());
        }
        // Original commit bytes and the independently durable CNS revision
        // must survive a second read: the first valid signed response is not
        // a linearizable snapshot if the writer advances during the RPC.
        let repeated = self
            .witness
            .read_original_commit(&self.intent.idempotency_key)
            .map_err(|e| e.to_string())?;
        let final_frontier = self
            .witness
            .current_durable_sequence(&self.binding.cns_id)
            .map_err(|e| e.to_string())?;
        if repeated.as_ref() != Some(commit) || final_frontier != frontier {
            return Err("original CNS commitment changed during signed readback".into());
        }
        Ok(())
    }

    fn committed_sequence(&mut self, cns_id: &str) -> Result<u64, Self::Error> {
        if cns_id != self.binding.cns_id {
            return Err("CNS sequence owner changed".into());
        }
        self.witness
            .current_durable_sequence(cns_id)
            .map_err(|e| e.to_string())
    }
}
