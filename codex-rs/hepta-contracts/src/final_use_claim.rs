//! One nonce claim implementation for legacy and mandatory-control owners.

use super::*;

impl FinalUseAuthority {
    /// Legacy single-issuer admission. A mandatory-control owner refuses this
    /// method before any nonce or revocation mutation; there is no fallback.
    pub fn claim(
        &self,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
    ) -> Result<VerifiedUseToken, FinalUseError> {
        if self.0.control_profile.is_some() {
            return Err(FinalUseError::ControlRequired);
        }
        let input = self.verify_exact_grant(signed, expected)?;
        self.claim_verified(signed, input, /*control*/ None)
    }

    /// Verify all three roles and consume one nonce in this same original
    /// owner. Feed/head/time are checked under its state lock again after feed
    /// application and after persistence. No request supplies trust or a clock.
    pub fn claim_controlled(
        &self,
        envelope: &FinalUseControlEnvelopeV1,
        expected: &FinalUseBinding,
    ) -> Result<VerifiedUseToken, FinalUseError> {
        let profile = self
            .0
            .control_profile
            .as_ref()
            .ok_or(FinalUseError::ControlProfileMismatch)?;
        let input = self.verify_exact_grant(&envelope.grant, expected)?;
        let control = profile.verify_control(envelope, self.now_unix_ms()?)?;
        self.claim_verified(&envelope.grant, input, Some(control))
    }

    /// Read-only readiness check against this original owner's current issuer,
    /// clock, revocation head and nonce state. It grants no capability and does
    /// not reserve a nonce: callers still must claim and recheck at final entry.
    /// Mandatory-control owners require their complete envelope and refuse this
    /// grant-only query; it cannot replace approval or fresh pinned feed evidence.
    pub fn check_unclaimed_grant(
        &self,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
    ) -> Result<(), FinalUseError> {
        if self.0.control_profile.is_some() {
            return Err(FinalUseError::ControlRequired);
        }
        self.verify_exact_grant(signed, expected)?;
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_live_state(state)?;
        self.0.validate_grant_live(
            &signed.grant,
            /*control*/ None,
            &state.head,
            self.now_unix_ms()?,
        )?;
        if state.used_nonces.contains(&signed.grant.nonce) {
            return Err(FinalUseError::AlreadyClaimed);
        }
        if state.used_nonces.len() >= MAX_CLAIMS {
            return Err(FinalUseError::CapacityExceeded);
        }
        Ok(())
    }

    fn verify_exact_grant(
        &self,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
    ) -> Result<Vec<u8>, FinalUseError> {
        if signed.grant.schema_version != self.0.profile.grant_schema() {
            return Err(FinalUseError::InvalidGrant);
        }
        let input = signed.grant.signing_bytes()?;
        if signed.grant.signer_id != self.0.signer_id || &signed.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let verified = self.0.issuer_keys.iter().any(|candidate| {
            signed.grant.authority_epoch >= candidate.not_before_authority_epoch
                && signed.grant.authority_epoch <= candidate.not_after_authority_epoch
                && candidate.key.verify(&input, &signed.signature)
        });
        if !verified {
            return Err(FinalUseError::InvalidSignature);
        }
        Ok(input)
    }

    fn claim_verified(
        &self,
        signed: &SignedFinalUseGrant,
        input: Vec<u8>,
        control: Option<VerifiedControlV1>,
    ) -> Result<VerifiedUseToken, FinalUseError> {
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let mut state = self.0.ensure_live_state(state)?;
        if let Some(control) = &control {
            // Keep a newly authenticated, monotonic head even if that head
            // refuses this grant. Publication and claim share this state lock;
            // there is no later interval to substitute a different head.
            self.apply_controlled_feed_locked(&mut state, &control.feed)?;
        }
        self.0.validate_grant_live(
            &signed.grant,
            control.as_ref(),
            &state.head,
            self.now_unix_ms()?,
        )?;
        if state.used_nonces.contains(&signed.grant.nonce) {
            return Err(FinalUseError::AlreadyClaimed);
        }
        if state.used_nonces.len() >= MAX_CLAIMS {
            return Err(FinalUseError::CapacityExceeded);
        }
        // The original ordering remains external CAS, then local durable burn.
        // Uncertain persistence fences the owner; no nonce is rolled back.
        let expected_frontier = self
            .0
            .frontier_store
            .as_ref()
            .map(|_| self.0.frontier_for_state(&state));
        state.used_nonces.insert(signed.grant.nonce);
        if let (Some(frontier_store), Some(expected_frontier)) =
            (&self.0.frontier_store, expected_frontier)
            && let Err(error) = frontier_store.compare_and_set(
                &self.0.signer_id,
                &expected_frontier,
                &self.0.frontier_for_state(&state),
            )
        {
            state.failed = true;
            return Err(map_trust_error(error));
        }
        if self
            .0
            .store
            .append_claim(state.head.authority_epoch, signed.grant.nonce)
            .is_err()
        {
            state.failed = true;
            return Err(FinalUseError::Unavailable);
        }
        // Both grant and feed can expire during persistence. Their nonce stays
        // consumed even when this last live check refuses a usable token.
        self.0.validate_grant_live(
            &signed.grant,
            control.as_ref(),
            &state.head,
            self.now_unix_ms()?,
        )?;
        let claimed_head = state.head.clone();
        let claimed_head_bytes =
            serde_json::to_vec(&claimed_head).map_err(|_| FinalUseError::InvalidTrust)?;
        let mut head_witness = b"hepta.kernel.authority.revocation-head.v1\0".to_vec();
        head_witness.extend_from_slice(&claimed_head_bytes);
        let claimed_head_sha256: [u8; 32] = Sha256::digest(&head_witness).into();
        // Preserve the complete legacy witness bytes. Controlled claims use a
        // separate domain and also bind the exact verified control evidence.
        let mut witness = match &control {
            Some(control) => {
                let mut bytes =
                    b"hepta.kernel.authority.final-use-controlled-witness.v1\0".to_vec();
                control.append_witness(&mut bytes);
                bytes
            }
            None => b"hepta.kernel.authority.final-use-witness.v2\0".to_vec(),
        };
        witness.extend_from_slice(&input);
        witness.extend_from_slice(&signed.signature);
        witness.extend_from_slice(&claimed_head_bytes);
        let witness_sha256: [u8; 32] = Sha256::digest(&witness).into();
        Ok(VerifiedUseToken {
            owner: Arc::clone(&self.0),
            grant: signed.grant.clone(),
            claimed_head,
            claimed_head_sha256,
            witness_sha256,
            control,
        })
    }

    /// Claim one bounded group before a single native effect. Every member is
    /// checked by the Current profile verifier and live owner before any nonce
    /// is consumed. Mandatory-control owners refuse grant-only batching.
    pub fn claim_batch(
        &self,
        entries: &[(&SignedFinalUseGrant, &FinalUseBinding)],
    ) -> Result<Vec<VerifiedUseToken>, FinalUseError> {
        if self.0.control_profile.is_some() {
            return Err(FinalUseError::ControlRequired);
        }
        if entries.is_empty() || entries.len() > 256 {
            return Err(FinalUseError::CapacityExceeded);
        }
        let mut inputs = Vec::with_capacity(entries.len());
        let mut distinct_nonces = BTreeSet::new();
        for (signed, expected) in entries.iter().copied() {
            inputs.push(self.verify_exact_grant(signed, expected)?);
            if !distinct_nonces.insert(signed.grant.nonce) {
                return Err(FinalUseError::AlreadyClaimed);
            }
        }

        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let mut state = self.0.ensure_live_state(state)?;
        let now = self.now_unix_ms()?;
        for (signed, _) in entries.iter().copied() {
            self.0
                .validate_grant_live(&signed.grant, None, &state.head, now)?;
            if state.used_nonces.contains(&signed.grant.nonce) {
                return Err(FinalUseError::AlreadyClaimed);
            }
        }
        if state
            .used_nonces
            .len()
            .checked_add(distinct_nonces.len())
            .is_none_or(|count| count > MAX_CLAIMS)
        {
            return Err(FinalUseError::CapacityExceeded);
        }
        let expected_frontier = self
            .0
            .frontier_store
            .as_ref()
            .map(|_| self.0.frontier_for_state(&state));
        let nonce_list = distinct_nonces.into_iter().collect::<Vec<_>>();
        state.used_nonces.extend(nonce_list.iter().copied());
        if let (Some(frontier_store), Some(expected_frontier)) =
            (&self.0.frontier_store, expected_frontier)
            && let Err(error) = frontier_store.compare_and_set(
                &self.0.signer_id,
                &expected_frontier,
                &self.0.frontier_for_state(&state),
            )
        {
            state.failed = true;
            return Err(map_trust_error(error));
        }
        if self
            .0
            .store
            .append_claims(state.head.authority_epoch, &nonce_list)
            .is_err()
        {
            state.failed = true;
            return Err(FinalUseError::Unavailable);
        }
        // A durable burn is never refunded when a member expires during I/O.
        let committed_at = self.now_unix_ms()?;
        for (signed, _) in entries.iter().copied() {
            self.0
                .validate_grant_live(&signed.grant, None, &state.head, committed_at)?;
        }

        let claimed_head = state.head.clone();
        let claimed_head_bytes =
            serde_json::to_vec(&claimed_head).map_err(|_| FinalUseError::InvalidTrust)?;
        let mut head_witness = b"hepta.kernel.authority.revocation-head.v1\0".to_vec();
        head_witness.extend_from_slice(&claimed_head_bytes);
        let claimed_head_sha256: [u8; 32] = Sha256::digest(&head_witness).into();
        Ok(entries
            .iter()
            .copied()
            .zip(inputs)
            .map(|((signed, _), input)| {
                let mut witness = b"hepta.kernel.authority.final-use-witness.v2\0".to_vec();
                witness.extend_from_slice(&input);
                witness.extend_from_slice(&signed.signature);
                witness.extend_from_slice(&claimed_head_bytes);
                VerifiedUseToken {
                    owner: Arc::clone(&self.0),
                    grant: signed.grant.clone(),
                    claimed_head: claimed_head.clone(),
                    claimed_head_sha256,
                    witness_sha256: Sha256::digest(&witness).into(),
                    control: None,
                }
            })
            .collect())
    }
}
