//! One nonce claim implementation for legacy and mandatory-control owners.

use super::*;

impl FinalUseAuthority {
    /// Read-only readiness check against this original owner's current issuer,
    /// clock, revocation head and nonce state. It grants no capability and does
    /// not reserve a nonce: callers still must claim and recheck at final entry.
    ///
    /// Mandatory-control owners refuse a grant-only readiness request. The
    /// retained journal and independent frontier must still match this owner;
    /// uncertain ownership fences the shared owner without consuming a nonce.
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
        let state = self.0.ensure_current_effect_state(state)?;
        let state = self.0.ensure_persisted_state(state)?;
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
        let mut state = self.0.ensure_current_effect_state(state)?;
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
}
