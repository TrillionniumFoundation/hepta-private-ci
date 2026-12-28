//! Canonical bounded companion wire; old journal/result encodings are unchanged.
use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::JournalAnchor;
use crate::cell_mem_credit_materials::BlobRef;
use crate::cell_mem_credit_materials::MAX_MATERIAL_BYTES;
use crate::cell_mem_credit_parameters::CellMemCreditParameterV1;
use crate::cell_mem_credit_types::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(crate) struct Encoder {
    bytes: Vec<u8>,
    limit: usize,
}
impl Encoder {
    pub(crate) fn new(limit: usize) -> Self {
        Self {
            bytes: Vec::new(),
            limit,
        }
    }
    pub(crate) fn put(&mut self, bytes: &[u8]) -> Result<(), CellExecutionError> {
        if self
            .bytes
            .len()
            .checked_add(bytes.len())
            .is_none_or(|n| n > self.limit)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        self.bytes.extend_from_slice(bytes);
        Ok(())
    }
    pub(crate) fn byte(&mut self, n: u8) -> Result<(), CellExecutionError> {
        self.put(&[n])
    }
    pub(crate) fn u64(&mut self, n: u64) -> Result<(), CellExecutionError> {
        self.put(&n.to_be_bytes())
    }
    pub(crate) fn i128(&mut self, n: i128) -> Result<(), CellExecutionError> {
        self.put(&n.to_be_bytes())
    }
    pub(crate) fn digest(&mut self, d: Digest32) -> Result<(), CellExecutionError> {
        self.put(d.as_array())
    }
    pub(crate) fn raw(&mut self, bytes: &[u8]) -> Result<(), CellExecutionError> {
        let n = u32::try_from(bytes.len()).map_err(|_| CellExecutionError::CapacityExceeded)?;
        self.put(&n.to_be_bytes())?;
        self.put(bytes)
    }
    pub(crate) fn id(&mut self, id: &StableId) -> Result<(), CellExecutionError> {
        check_id(id)?;
        self.raw(id.as_str().as_bytes())
    }
    pub(crate) fn blob(&mut self, b: BlobRef) -> Result<(), CellExecutionError> {
        self.put(&b.digest)?;
        self.put(&b.bytes.to_be_bytes())
    }
    pub(crate) fn anchor(&mut self, a: Option<JournalAnchor>) -> Result<(), CellExecutionError> {
        match a {
            Some(a) => {
                self.byte(1)?;
                self.u64(a.sequence)?;
                self.digest(a.checkpoint_digest)
            }
            None => self.byte(0),
        }
    }
    pub(crate) fn scope(&mut self, s: &CellScopeV1) -> Result<(), CellExecutionError> {
        self.id(&s.agent_id)?;
        self.id(&s.cell_id)?;
        self.id(&s.run_id)?;
        self.digest(s.principal_digest)
    }
    pub(crate) fn window(&mut self, w: CellMemCreditWindowV1) -> Result<(), CellExecutionError> {
        self.digest(w.epoch)?;
        self.u64(w.not_before)?;
        self.u64(w.deadline)
    }
    pub(crate) fn operation(
        &mut self,
        o: &CellMemCreditOperationV1,
    ) -> Result<(), CellExecutionError> {
        self.id(&o.id)?;
        self.u64(o.sequence)?;
        self.window(o.window)
    }
    pub(crate) fn finish(self) -> Vec<u8> {
        self.bytes
    }
}

pub(crate) struct Decoder<'a> {
    bytes: &'a [u8],
    offset: usize,
}
impl<'a> Decoder<'a> {
    pub(crate) fn new(bytes: &'a [u8]) -> Self {
        Self { bytes, offset: 0 }
    }
    pub(crate) fn take(&mut self, n: usize) -> Result<&'a [u8], CellExecutionError> {
        let end = self
            .offset
            .checked_add(n)
            .ok_or(CellExecutionError::JournalCorrupt)?;
        let slice = self
            .bytes
            .get(self.offset..end)
            .ok_or(CellExecutionError::JournalCorrupt)?;
        self.offset = end;
        Ok(slice)
    }
    pub(crate) fn array<const N: usize>(&mut self) -> Result<[u8; N], CellExecutionError> {
        self.take(N)?
            .try_into()
            .map_err(|_| CellExecutionError::JournalCorrupt)
    }
    pub(crate) fn byte(&mut self) -> Result<u8, CellExecutionError> {
        Ok(self.array::<1>()?[0])
    }
    pub(crate) fn u64(&mut self) -> Result<u64, CellExecutionError> {
        Ok(u64::from_be_bytes(self.array()?))
    }
    pub(crate) fn i128(&mut self) -> Result<i128, CellExecutionError> {
        Ok(i128::from_be_bytes(self.array()?))
    }
    pub(crate) fn digest(&mut self) -> Result<Digest32, CellExecutionError> {
        Ok(Digest32::from_array(self.array()?))
    }
    pub(crate) fn raw(&mut self, max: usize) -> Result<&'a [u8], CellExecutionError> {
        let n = u32::from_be_bytes(self.array()?) as usize;
        if n > max {
            return Err(CellExecutionError::JournalCorrupt);
        }
        self.take(n)
    }
    pub(crate) fn id(&mut self) -> Result<StableId, CellExecutionError> {
        let text =
            std::str::from_utf8(self.raw(256)?).map_err(|_| CellExecutionError::JournalCorrupt)?;
        StableId::new(text).map_err(|_| CellExecutionError::JournalCorrupt)
    }
    pub(crate) fn blob(&mut self) -> Result<BlobRef, CellExecutionError> {
        let digest = self.array()?;
        let bytes = u32::from_be_bytes(self.array()?);
        if bytes == 0 || bytes as usize > MAX_MATERIAL_BYTES {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(BlobRef { digest, bytes })
    }
    pub(crate) fn anchor(&mut self) -> Result<Option<JournalAnchor>, CellExecutionError> {
        match self.byte()? {
            0 => Ok(None),
            1 => {
                let sequence = self.u64()?;
                let checkpoint_digest = self.digest()?;
                if sequence == 0 || checkpoint_digest.is_zero() {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                Ok(Some(JournalAnchor {
                    sequence,
                    checkpoint_digest,
                }))
            }
            _ => Err(CellExecutionError::JournalCorrupt),
        }
    }
    pub(crate) fn scope(&mut self) -> Result<CellScopeV1, CellExecutionError> {
        Ok(CellScopeV1 {
            agent_id: self.id()?,
            cell_id: self.id()?,
            run_id: self.id()?,
            principal_digest: self.digest()?,
        })
    }
    pub(crate) fn window(&mut self) -> Result<CellMemCreditWindowV1, CellExecutionError> {
        CellMemCreditWindowV1::new(self.digest()?, self.u64()?, self.u64()?)
            .map_err(|_| CellExecutionError::JournalCorrupt)
    }
    pub(crate) fn operation(&mut self) -> Result<CellMemCreditOperationV1, CellExecutionError> {
        CellMemCreditOperationV1::new(self.id()?, self.u64()?, self.window()?)
            .map_err(|_| CellExecutionError::JournalCorrupt)
    }
    pub(crate) fn finish(self) -> Result<(), CellExecutionError> {
        if self.offset != self.bytes.len() {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(())
    }
}

pub(crate) fn encode_parameters(
    p: &CellMemCreditParameterV1,
) -> Result<Vec<u8>, CellExecutionError> {
    let mut e = Encoder::new(MAX_MATERIAL_BYTES);
    e.put(b"HPTAMCP1")?;
    e.scope(p.parameter_scope())?;
    for d in [
        p.definition_digest(),
        p.compatibility_digest(),
        p.bundle_digest(),
        p.head_content_digest(),
    ] {
        e.digest(d)?;
    }
    e.put(&p.bias_q24().to_be_bytes())?;
    e.raw(p.source_material())?;
    e.raw(p.head_bytes())?;
    Ok(e.finish())
}
pub(crate) fn decode_parameters(
    bytes: &[u8],
) -> Result<CellMemCreditParameterV1, CellExecutionError> {
    if bytes.len() > MAX_MATERIAL_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut d = Decoder::new(bytes);
    if d.take(8)? != b"HPTAMCP1" {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let scope = d.scope()?;
    let definition = d.digest()?;
    let compatibility = d.digest()?;
    let bundle = d.digest()?;
    let head_digest = d.digest()?;
    let bias = i32::from_be_bytes(d.array()?);
    let source = d.raw(crate::CELL_MEM_CREDIT_SOURCE_MAX_BYTES_V1)?.to_vec();
    let head = d.raw(crate::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1)?.to_vec();
    d.finish()?;
    CellMemCreditParameterV1::new(
        scope,
        definition,
        compatibility,
        bundle,
        head_digest,
        source,
        head,
        bias,
    )
    .map_err(|_| CellExecutionError::JournalCorrupt)
}
impl Encoder {
    pub(crate) fn read_request(
        &mut self,
        r: &CellMemCreditReadRequestV1,
    ) -> Result<(), CellExecutionError> {
        self.operation(&r.operation)?;
        self.byte(r.slot as u8)?;
        self.id(&r.use_id)?;
        self.digest(r.consumer)?;
        self.digest(r.context)?;
        self.id(&r.loss_id)?;
        self.digest(r.outcome_source)
    }
    pub(crate) fn outcome(&mut self, o: &CellMemCreditOutcomeV1) -> Result<(), CellExecutionError> {
        self.id(&o.use_id)?;
        self.id(&o.loss_id)?;
        self.digest(o.source)?;
        self.u64(o.observed_at)?;
        self.put(&o.target.to_be_bytes())
    }
}
impl Decoder<'_> {
    pub(crate) fn read_request(
        &mut self,
    ) -> Result<CellMemCreditReadRequestV1, CellExecutionError> {
        CellMemCreditReadRequestV1::new(
            self.operation()?,
            usize::from(self.byte()?),
            self.id()?,
            self.digest()?,
            self.digest()?,
            self.id()?,
            self.digest()?,
        )
        .map_err(|_| CellExecutionError::JournalCorrupt)
    }
    pub(crate) fn outcome(&mut self) -> Result<CellMemCreditOutcomeV1, CellExecutionError> {
        CellMemCreditOutcomeV1::new(
            self.id()?,
            self.id()?,
            self.digest()?,
            self.u64()?,
            i32::from_be_bytes(self.array()?),
        )
        .map_err(|_| CellExecutionError::JournalCorrupt)
    }
}
