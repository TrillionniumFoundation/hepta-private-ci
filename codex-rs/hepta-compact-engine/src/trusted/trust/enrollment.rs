//! Trust enrollment.

use super::*;

impl CompactionTrustRoleV1 {
    pub(super) fn tag(self) -> &'static [u8] {
        match self {
            Self::RetentionSelector => b"retention-selector",
            Self::SemanticGenerator => b"semantic-generator",
            Self::Tokenizer => b"tokenizer",
            Self::Evaluator => b"evaluator",
        }
    }
}

impl TrustEnrollmentV1 {
    pub fn validate(&self) -> Result<(), TrustedCompactionError> {
        if self.schema_version != COMPACTION_TRUST_SCHEMA_VERSION {
            return Err(TrustedCompactionError::InvalidSchemaVersion);
        }
        if self.trust_epoch == 0 || self.valid_until_unix_seconds <= self.valid_from_unix_seconds {
            return Err(TrustedCompactionError::InvalidTrustInterval);
        }
        ensure_digest("trust implementation", self.implementation_digest)?;
        ensure_digest("trust attestation", self.attestation_digest)?;
        if let Some(predecessor) = self.predecessor_key_digest {
            ensure_digest("predecessor key", predecessor)?;
        }
        if self
            .revoked_at_unix_seconds
            .is_some_and(|value| value < self.valid_from_unix_seconds)
        {
            return Err(TrustedCompactionError::InvalidTrustInterval);
        }
        let key = VerifyingKey::from_bytes(&self.verifying_key)
            .map_err(|_| TrustedCompactionError::InvalidTrustKey)?;
        if key.is_weak() {
            return Err(TrustedCompactionError::InvalidTrustKey);
        }
        Ok(())
    }

    #[must_use]
    pub fn key_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.verifying_key)
    }

    #[must_use]
    pub fn identity_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(TRUST_ENROLLMENT_DOMAIN);
        push_u32(&mut bytes, self.schema_version);
        bytes.extend_from_slice(self.role.tag());
        push_id(&mut bytes, &self.key_id);
        push_u64(&mut bytes, self.trust_epoch);
        push_u64(&mut bytes, self.valid_from_unix_seconds);
        push_u64(&mut bytes, self.valid_until_unix_seconds);
        match self.revoked_at_unix_seconds {
            Some(value) => {
                bytes.push(1);
                push_u64(&mut bytes, value);
            }
            None => bytes.push(0),
        }
        match self.predecessor_key_digest {
            Some(value) => {
                bytes.push(1);
                push_digest(&mut bytes, value);
            }
            None => bytes.push(0),
        }
        push_digest(&mut bytes, self.implementation_digest);
        push_digest(&mut bytes, self.attestation_digest);
        bytes.extend_from_slice(&self.verifying_key);
        Digest32::of_bytes(&bytes)
    }

    pub fn validate_current_at(&self, now: u64) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        if now < self.valid_from_unix_seconds {
            return Err(TrustedCompactionError::TrustNotYetValid);
        }
        if now >= self.valid_until_unix_seconds {
            return Err(TrustedCompactionError::TrustExpired);
        }
        if self
            .revoked_at_unix_seconds
            .is_some_and(|revoked_at| revoked_at <= now)
        {
            return Err(TrustedCompactionError::TrustRevoked);
        }
        Ok(())
    }

    pub fn validate_historical_at(&self, accepted_at: u64) -> Result<(), TrustedCompactionError> {
        self.validate_current_at(accepted_at)
    }

    pub fn validate_rotation_from(&self, predecessor: &Self) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        predecessor.validate()?;
        if self.role != predecessor.role
            || self.trust_epoch <= predecessor.trust_epoch
            || self.predecessor_key_digest != Some(predecessor.key_digest())
            || self.key_digest() == predecessor.key_digest()
        {
            return Err(TrustedCompactionError::InvalidTrustRotation);
        }
        Ok(())
    }

    pub(super) fn validate_role(
        &self,
        expected: CompactionTrustRoleV1,
    ) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        if self.role != expected {
            return Err(TrustedCompactionError::WrongTrustRole);
        }
        Ok(())
    }

    pub(super) fn validate_current_receipt(
        &self,
        issued_at: u64,
        expires_at: u64,
        verification_time: u64,
    ) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        if issued_at < self.valid_from_unix_seconds
            || issued_at >= self.valid_until_unix_seconds
            || expires_at <= issued_at
            || expires_at > self.valid_until_unix_seconds
            || verification_time < issued_at
        {
            return Err(TrustedCompactionError::InvalidReceiptInterval);
        }
        if verification_time >= expires_at {
            return Err(TrustedCompactionError::ReceiptExpired);
        }
        if self
            .revoked_at_unix_seconds
            .is_some_and(|revoked_at| revoked_at <= verification_time)
        {
            return Err(TrustedCompactionError::TrustRevoked);
        }
        Ok(())
    }

    pub(super) fn validate_historical_receipt(
        &self,
        issued_at: u64,
        expires_at: u64,
        accepted_at: u64,
    ) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        if issued_at < self.valid_from_unix_seconds
            || issued_at >= self.valid_until_unix_seconds
            || expires_at <= issued_at
            || expires_at > self.valid_until_unix_seconds
            || accepted_at < issued_at
            || accepted_at >= expires_at
        {
            return Err(TrustedCompactionError::InvalidReceiptInterval);
        }
        if self
            .revoked_at_unix_seconds
            .is_some_and(|revoked_at| revoked_at <= accepted_at)
        {
            return Err(TrustedCompactionError::TrustRevoked);
        }
        Ok(())
    }
}

impl TrustedRetentionSelectorV1 {
    pub fn validate(&self) -> Result<(), TrustedCompactionError> {
        self.enrollment
            .validate_role(CompactionTrustRoleV1::RetentionSelector)
    }
}

impl TrustedSemanticGeneratorV1 {
    pub fn validate(&self) -> Result<(), TrustedCompactionError> {
        self.enrollment
            .validate_role(CompactionTrustRoleV1::SemanticGenerator)
    }
}

impl TrustedTokenizerV1 {
    pub fn validate(&self) -> Result<(), TrustedCompactionError> {
        self.enrollment
            .validate_role(CompactionTrustRoleV1::Tokenizer)?;
        ensure_digest("trusted tokenizer", self.tokenizer_digest)
    }

    pub fn validate_current_at(&self, now: u64) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        self.enrollment.validate_current_at(now)
    }

    pub fn validate_historical_at(&self, accepted_at: u64) -> Result<(), TrustedCompactionError> {
        self.validate()?;
        self.enrollment.validate_historical_at(accepted_at)
    }

    pub(super) fn kernel(&self) -> qualified::TrustedTokenizerV1 {
        qualified::TrustedTokenizerV1 {
            tokenizer_digest: self.tokenizer_digest,
            implementation_digest: self.enrollment.implementation_digest,
            attestation_digest: self.enrollment.attestation_digest,
            verifying_key: self.enrollment.verifying_key,
        }
    }
}

impl TrustedCompactionEvaluatorV1 {
    pub fn validate(&self) -> Result<(), TrustedCompactionError> {
        self.enrollment
            .validate_role(CompactionTrustRoleV1::Evaluator)
    }

    pub(super) fn kernel(&self) -> qualified::TrustedCompactionEvaluatorV1 {
        qualified::TrustedCompactionEvaluatorV1 {
            evaluator_id: self.evaluator_id.clone(),
            implementation_digest: self.enrollment.implementation_digest,
            attestation_digest: self.enrollment.attestation_digest,
            verifying_key: self.enrollment.verifying_key,
        }
    }
}
