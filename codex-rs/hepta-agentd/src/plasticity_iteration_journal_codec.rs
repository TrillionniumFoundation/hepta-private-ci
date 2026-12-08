use super::*;

pub(super) struct DecodedFrameV1 {
    pub(super) sequence: u64,
    pub(super) generation: u64,
    pub(super) predecessor_frame_digest: Digest32,
    pub(super) record: TerminalRecordV1,
    pub(super) frame_digest: Digest32,
}

pub(super) fn encode_header(
    scope_digest: Digest32,
    maximum_records: usize,
) -> Result<Vec<u8>, SelfIterationTerminalJournalErrorV1> {
    let maximum_records = u32::try_from(maximum_records)
        .map_err(|_| SelfIterationTerminalJournalErrorV1::InvalidLimit)?;
    let mut bytes = Vec::with_capacity(HEADER_SIZE);
    bytes.extend_from_slice(MAGIC);
    bytes.extend_from_slice(&FORMAT_VERSION.to_be_bytes());
    bytes.extend_from_slice(&maximum_records.to_be_bytes());
    bytes.extend_from_slice(scope_digest.as_array());
    let mut material = HEADER_DOMAIN.to_vec();
    material.extend_from_slice(&bytes);
    bytes.extend_from_slice(Digest32::of_bytes(&material).as_array());
    Ok(bytes)
}

pub(super) fn validate_header(bytes: &[u8]) -> Result<(), SelfIterationTerminalJournalErrorV1> {
    if bytes.len() != HEADER_SIZE
        || &bytes[..8] != MAGIC
        || u16::from_be_bytes(
            bytes[8..10]
                .try_into()
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
        ) != FORMAT_VERSION
    {
        return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
    }
    let expected = Digest32::from_array(
        bytes[HEADER_PREFIX_SIZE..]
            .try_into()
            .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
    );
    let mut material = HEADER_DOMAIN.to_vec();
    material.extend_from_slice(&bytes[..HEADER_PREFIX_SIZE]);
    if expected != Digest32::of_bytes(&material) {
        return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
    }
    Ok(())
}

pub(super) fn encode_frame(
    sequence: u64,
    generation: u64,
    predecessor_frame_digest: Digest32,
    record: &TerminalRecordV1,
) -> Result<Vec<u8>, SelfIterationTerminalJournalErrorV1> {
    let mut payload = Vec::new();
    payload.extend_from_slice(&sequence.to_be_bytes());
    payload.extend_from_slice(&generation.to_be_bytes());
    payload.extend_from_slice(predecessor_frame_digest.as_array());
    payload.push(record.kind.tag());
    payload.extend_from_slice(record.envelope_digest.as_array());
    match record.coverage_receipt_digest {
        Some(digest) => {
            payload.push(/*value*/ 1);
            payload.extend_from_slice(digest.as_array());
        }
        None => payload.push(/*value*/ 0),
    }
    push_id(&mut payload, &record.proposal_id)?;
    for digest in [
        record.proposal_digest,
        record.registry_frame_digest,
        record.committed_anchor_frame_digest,
        record.product_composition_digest,
    ] {
        payload.extend_from_slice(digest.as_array());
    }
    payload.extend_from_slice(&record.registry_sequence.to_be_bytes());
    payload.push(terminal_tag(record.terminal));
    payload.extend_from_slice(record.terminal_receipt_digest.as_array());
    let mut material = FRAME_DOMAIN.to_vec();
    material.extend_from_slice(&payload);
    payload.extend_from_slice(Digest32::of_bytes(&material).as_array());
    if payload.len() > MAX_FRAME_BYTES {
        return Err(SelfIterationTerminalJournalErrorV1::Capacity);
    }
    Ok(payload)
}

pub(super) fn decode_frame(
    bytes: &[u8],
) -> Result<DecodedFrameV1, SelfIterationTerminalJournalErrorV1> {
    let payload_end = bytes
        .len()
        .checked_sub(/*rhs*/ 32)
        .ok_or(SelfIterationTerminalJournalErrorV1::Corrupt)?;
    let expected = Digest32::from_array(
        bytes[payload_end..]
            .try_into()
            .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
    );
    let mut material = FRAME_DOMAIN.to_vec();
    material.extend_from_slice(&bytes[..payload_end]);
    if expected != Digest32::of_bytes(&material) {
        return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
    }
    let mut decoder = DecoderV1::new(&bytes[..payload_end]);
    let sequence = decoder.u64()?;
    let generation = decoder.u64()?;
    let predecessor_frame_digest = decoder.digest()?;
    let kind = TerminalKindV1::decode(decoder.u8()?)?;
    let envelope_digest = decoder.digest()?;
    let coverage_receipt_digest = match decoder.u8()? {
        0 => None,
        1 => Some(decoder.digest()?),
        _ => return Err(SelfIterationTerminalJournalErrorV1::Corrupt),
    };
    let record = TerminalRecordV1 {
        kind,
        envelope_digest,
        coverage_receipt_digest,
        proposal_id: decoder.id()?,
        proposal_digest: decoder.digest()?,
        registry_frame_digest: decoder.digest()?,
        committed_anchor_frame_digest: decoder.digest()?,
        product_composition_digest: decoder.digest()?,
        registry_sequence: decoder.u64()?,
        terminal: terminal_from_tag(decoder.u8()?)?,
        terminal_receipt_digest: decoder.digest()?,
    };
    if !decoder.is_empty() || sequence == 0 || generation == 0 {
        return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
    }
    validate_record(&record)?;
    Ok(DecodedFrameV1 {
        sequence,
        generation,
        predecessor_frame_digest,
        record,
        frame_digest: expected,
    })
}

pub(super) fn validate_record(
    record: &TerminalRecordV1,
) -> Result<(), SelfIterationTerminalJournalErrorV1> {
    let terminal_shape = match record.kind {
        TerminalKindV1::Parameter => {
            record.coverage_receipt_digest.is_some()
                && record.terminal != SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended
        }
        TerminalKindV1::Topology => {
            record.coverage_receipt_digest.is_none()
                && record.terminal == SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended
        }
    };
    if !terminal_shape
        || record.registry_sequence == 0
        || record.envelope_digest.is_zero()
        || record
            .coverage_receipt_digest
            .is_some_and(Digest32::is_zero)
        || record.proposal_digest.is_zero()
        || record.registry_frame_digest.is_zero()
        || record.committed_anchor_frame_digest.is_zero()
        || record.product_composition_digest.is_zero()
        || record.terminal_receipt_digest.is_zero()
        || record.terminal_receipt_digest != terminal_receipt_digest(record)
    {
        return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
    }
    Ok(())
}

pub(super) fn terminal_receipt_digest(record: &TerminalRecordV1) -> Digest32 {
    let mut bytes = match record.kind {
        TerminalKindV1::Parameter => {
            b"hepta.control-engineering.parameter-iteration-receipt.v1\0".to_vec()
        }
        TerminalKindV1::Topology => {
            b"hepta.control-engineering.topology-iteration-receipt.v1\0".to_vec()
        }
    };
    bytes.extend_from_slice(record.envelope_digest.as_array());
    if let Some(coverage) = record.coverage_receipt_digest {
        bytes.extend_from_slice(coverage.as_array());
    }
    for digest in [
        record.proposal_digest,
        record.registry_frame_digest,
        record.committed_anchor_frame_digest,
        record.product_composition_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(record.proposal_id.as_str().as_bytes());
    bytes.extend_from_slice(&record.registry_sequence.to_be_bytes());
    bytes.push(terminal_tag(record.terminal));
    Digest32::of_bytes(&bytes)
}

const fn terminal_tag(value: SelfIterationPlasticityTerminalV1) -> u8 {
    match value {
        SelfIterationPlasticityTerminalV1::ParameterCandidatesAppended => 0,
        SelfIterationPlasticityTerminalV1::NoAdmissibleParameterUpdate => 1,
        SelfIterationPlasticityTerminalV1::ZeroEligibleSignals => 2,
        SelfIterationPlasticityTerminalV1::PolicyDisabledUpdates => 3,
        SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended => 4,
    }
}
fn terminal_from_tag(
    value: u8,
) -> Result<SelfIterationPlasticityTerminalV1, SelfIterationTerminalJournalErrorV1> {
    match value {
        0 => Ok(SelfIterationPlasticityTerminalV1::ParameterCandidatesAppended),
        1 => Ok(SelfIterationPlasticityTerminalV1::NoAdmissibleParameterUpdate),
        2 => Ok(SelfIterationPlasticityTerminalV1::ZeroEligibleSignals),
        3 => Ok(SelfIterationPlasticityTerminalV1::PolicyDisabledUpdates),
        4 => Ok(SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended),
        _ => Err(SelfIterationTerminalJournalErrorV1::Corrupt),
    }
}

fn push_id(
    bytes: &mut Vec<u8>,
    value: &StableId,
) -> Result<(), SelfIterationTerminalJournalErrorV1> {
    let raw = value.as_str().as_bytes();
    if raw.is_empty() || raw.len() > MAX_ID_BYTES {
        return Err(SelfIterationTerminalJournalErrorV1::Capacity);
    }
    let length =
        u32::try_from(raw.len()).map_err(|_| SelfIterationTerminalJournalErrorV1::Capacity)?;
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(raw);
    Ok(())
}

struct DecoderV1<'a> {
    bytes: &'a [u8],
    offset: usize,
}
impl<'a> DecoderV1<'a> {
    const fn new(bytes: &'a [u8]) -> Self {
        Self { bytes, offset: 0 }
    }
    fn take(&mut self, length: usize) -> Result<&'a [u8], SelfIterationTerminalJournalErrorV1> {
        let end = self
            .offset
            .checked_add(length)
            .ok_or(SelfIterationTerminalJournalErrorV1::Corrupt)?;
        let value = self
            .bytes
            .get(self.offset..end)
            .ok_or(SelfIterationTerminalJournalErrorV1::Corrupt)?;
        self.offset = end;
        Ok(value)
    }
    fn u8(&mut self) -> Result<u8, SelfIterationTerminalJournalErrorV1> {
        self.take(/*length*/ 1)?
            .first()
            .copied()
            .ok_or(SelfIterationTerminalJournalErrorV1::Corrupt)
    }
    fn u64(&mut self) -> Result<u64, SelfIterationTerminalJournalErrorV1> {
        Ok(u64::from_be_bytes(
            self.take(/*length*/ 8)?
                .try_into()
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
        ))
    }
    fn digest(&mut self) -> Result<Digest32, SelfIterationTerminalJournalErrorV1> {
        Ok(Digest32::from_array(
            self.take(/*length*/ 32)?
                .try_into()
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
        ))
    }
    fn id(&mut self) -> Result<StableId, SelfIterationTerminalJournalErrorV1> {
        let length = u32::from_be_bytes(
            self.take(/*length*/ 4)?
                .try_into()
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
        ) as usize;
        if length == 0 || length > MAX_ID_BYTES {
            return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
        }
        let value = std::str::from_utf8(self.take(length)?)
            .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?;
        StableId::new(value).map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)
    }
    fn is_empty(&self) -> bool {
        self.offset == self.bytes.len()
    }
}
