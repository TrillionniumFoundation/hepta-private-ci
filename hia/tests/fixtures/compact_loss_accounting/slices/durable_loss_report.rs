#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionLossReportV2 {
    pub source_current_heads: u64,
    pub live_source_heads: u64,
    pub retained_records: u64,
    pub omitted_live_records: u64,
    pub deleted_records: u64,
    pub protected_live_records: u64,
    pub protected_retained_records: u64,
    pub protected_deleted_records: u64,
    pub live_source_bytes: u64,
    pub retained_bytes: u64,
    pub omitted_live_bytes: u64,
    pub live_source_tokens: u64,
    pub retained_tokens: u64,
    pub omitted_live_tokens: u64,
    pub loss_report_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CompactionLossReportV2 {
    pub fn validate(&self) -> Result<(), QualifiedCompactionError> {
        if self.live_source_heads.checked_add(self.deleted_records)
            != Some(self.source_current_heads)
        {
            return Err(QualifiedCompactionError::InvalidLossAccounting);
        }
        if self.retained_records.checked_add(self.omitted_live_records)
            != Some(self.live_source_heads)
            || self.retained_bytes.checked_add(self.omitted_live_bytes)
                != Some(self.live_source_bytes)
            || self.retained_tokens.checked_add(self.omitted_live_tokens)
                != Some(self.live_source_tokens)
        {
            return Err(QualifiedCompactionError::InvalidLossAccounting);
        }
        if self.protected_retained_records != self.protected_live_records
            || self
                .protected_live_records
                .checked_add(self.protected_deleted_records)
                .is_none_or(|value| value > self.source_current_heads)
        {
            return Err(QualifiedCompactionError::ProtectedReferenceLost);
        }
        if self.authority.grants_any() {
            return Err(QualifiedCompactionError::AuthorityGranted);
        }
        if self.loss_report_digest != self.compute_digest() {
            return Err(QualifiedCompactionError::DigestMismatch("loss_report"));
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(LOSS_REPORT_DOMAIN);
        for value in [
            self.source_current_heads,
            self.live_source_heads,
            self.retained_records,
            self.omitted_live_records,
            self.deleted_records,
            self.protected_live_records,
            self.protected_retained_records,
            self.protected_deleted_records,
            self.live_source_bytes,
            self.retained_bytes,
            self.omitted_live_bytes,
            self.live_source_tokens,
            self.retained_tokens,
            self.omitted_live_tokens,
        ] {
            push_u64(&mut bytes, value);
        }
        Digest32::of_bytes(&bytes)
    }
}

