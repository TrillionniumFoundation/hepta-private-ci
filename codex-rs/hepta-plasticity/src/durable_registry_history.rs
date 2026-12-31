//! Read-only, complete-prefix history for one already owned proposal registry.
//!
//! This does not replay admission or reconstruct the signed product receipt.
//! The caller retains the expected proposal digest and original predecessor.
//! A historical fact grants no current evaluation, selection or model-use right.

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterProposalHistoryQueryV1 {
    pub registry_scope_digest: Digest32,
    pub writer_fence: u64,
    pub proposal_id: StableId,
    pub proposal_digest: Digest32,
    pub predecessor_frame_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HistoricalParameterProposalV1 {
    pub proposal: ParameterProposalV2,
    pub original_append: DurableProposalAppendReceiptV1,
    pub checked_current_anchor: DurableRegistryAnchorV1,
}

impl DurableProposalRegistry {
    /// Re-read every bounded frame without repair or append. The independently
    /// retained anchor must equal this owner's complete current prefix.
    ///
    /// The digest identifies an expected canonical proposal. Original request
    /// bodies and attestation nonces are not stored in this journal and are not
    /// reconstructed or re-authorized by this operation.
    pub fn historical_parameter_v1(
        &mut self,
        query: &ParameterProposalHistoryQueryV1,
        independent_anchor: Option<DurableRegistryAnchorV1>,
    ) -> Result<Option<HistoricalParameterProposalV1>, DurableProposalRegistryError> {
        use DurableProposalRegistryError as E;
        if self.poisoned {
            return Err(E::Poisoned);
        }
        if query.registry_scope_digest != self.registry_scope_digest
            || query.writer_fence != self.writer_fence
            || query.proposal_digest.is_zero()
        {
            return Err(E::ContextMismatch);
        }
        let current = self.current_anchor()?;
        if independent_anchor != current {
            return Err(E::AnchorMismatch);
        }

        // The mutable owner borrow serializes the shared file cursor. Every
        // writer operation seeks explicitly; no bytes or anchor are changed.
        let mut file = &*self.file;
        let physical_len = file.metadata()?.len();
        if physical_len > MAX_FILE_BYTES {
            return Err(E::Capacity);
        }
        if physical_len < HEADER_SIZE as u64 {
            return Err(E::Corrupt);
        }
        file.seek(SeekFrom::Start(0))?;
        let mut header = vec![0_u8; HEADER_SIZE];
        file.read_exact(&mut header)?;
        if header
            != encode_header(
                self.registry_scope_digest,
                self.writer_fence,
                self.maximum_records,
            )?
        {
            return Err(E::ContextMismatch);
        }

        let mut offset = HEADER_SIZE as u64;
        let mut count = 0_usize;
        let mut predecessor = Digest32::ZERO;
        let mut found = None;
        while offset < physical_len {
            let remaining = physical_len - offset;
            if remaining < 4 || count >= self.maximum_records {
                return Err(E::Corrupt);
            }
            let mut length = [0_u8; 4];
            file.read_exact(&mut length)?;
            let frame_len = u32::from_be_bytes(length) as usize;
            if !(8 + 32 + 4 + 32..=MAX_FRAME_BYTES).contains(&frame_len) {
                return Err(E::Corrupt);
            }
            let total = 4_u64 + frame_len as u64;
            if remaining < total {
                return Err(E::Corrupt);
            }
            let mut frame = vec![0_u8; frame_len];
            file.read_exact(&mut frame)?;
            let decoded = decode_frame(&frame)?;
            if decoded.sequence != count as u64 + 1
                || decoded.predecessor_frame_digest != predecessor
                || self.frame_digests.get(count) != Some(&decoded.frame_digest)
                || self
                    .registry
                    .get_v2_by_proposal_id(&decoded.proposal.proposal_id)
                    != Some(&decoded.proposal)
            {
                return Err(E::Corrupt);
            }
            if decoded.proposal.proposal_id == query.proposal_id {
                if found.is_some() {
                    return Err(E::Corrupt);
                }
                let original_append = self
                    .receipts
                    .get(&query.proposal_id)
                    .ok_or(E::Corrupt)?
                    .clone();
                if original_append.sequence != decoded.sequence
                    || original_append.predecessor_frame_digest != predecessor
                    || original_append.frame_digest != decoded.frame_digest
                    || original_append.proposal_digest != decoded.proposal.proposal_digest
                {
                    return Err(E::Corrupt);
                }
                found = Some((decoded.proposal, original_append));
            }
            predecessor = decoded.frame_digest;
            count += 1;
            offset += total;
        }
        if count != self.frame_digests.len() || file.metadata()?.len() != physical_len {
            return Err(E::Corrupt);
        }
        match found {
            Some((proposal, original_append)) => {
                if proposal.proposal_digest != query.proposal_digest
                    || original_append.predecessor_frame_digest != query.predecessor_frame_digest
                {
                    return Err(E::Conflict);
                }
                Ok(Some(HistoricalParameterProposalV1 {
                    proposal,
                    original_append,
                    checked_current_anchor: independent_anchor.ok_or(E::AnchorMismatch)?,
                }))
            }
            None => Ok(None),
        }
    }
}
